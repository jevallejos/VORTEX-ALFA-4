"""CycleFlush, M3 longitudinal, and K=0 realism module for 96.0h audit."""

from __future__ import annotations

from collections import Counter, defaultdict
import math
from typing import Iterable

from scripts.research.lab_v421_96h import ARM_W0_E8, COHORT_ARMS, TIERS_ORDER, T_CRIT_LIVE, e8_to_usd

THETA_CYCLE_PCT: float = 35.0
OPEN_EPOCH_SPLIT_PULSE: int = 1440


def _pct(num: float, den: float) -> float:
    """Return finite percentage 100 * num / den with zero guard."""
    val = (100.0 * num / den) if den != 0.0 else 0.0
    return val if math.isfinite(val) else 0.0


def _quantile(vals: list[float], p: float) -> float:
    """Linear-interpolated finite quantile on non-empty list."""
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = p * (len(s) - 1)
    lo, hi = int(math.floor(idx)), int(math.ceil(idx))
    val = s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (idx - lo)
    return val if math.isfinite(val) else 0.0


def compute_newey_west_tstat(series: list[float]) -> dict:
    """Compute Bartlett-kernel Newey-West HAC t-stat on a 1D series."""
    n = len(series)
    if n < 2:
        m1 = float(series[0]) if n == 1 and math.isfinite(series[0]) else 0.0
        return {"n": n, "lag": 0, "mean": m1, "se_nw": 0.0, "t_nw": 0.0, "t_stat": 0.0}
    vals = [float(x) for x in series]
    mean = sum(vals) / n
    lag = max(1, int(4 * (n / 100.0) ** (2.0 / 9.0)))
    if all(v == vals[0] for v in vals):
        return {"n": n, "lag": lag, "mean": mean, "se_nw": 0.0, "t_nw": 0.0, "t_stat": 0.0}
    c = [v - mean for v in vals]
    lrv = sum(x * x for x in c) / n
    for k in range(1, min(lag + 1, n)):
        w = 1.0 - k / (lag + 1.0)
        lrv += 2.0 * w * (sum(c[t] * c[t - k] for t in range(k, n)) / n)
    if not math.isfinite(lrv) or lrv <= 0.0:
        return {"n": n, "lag": lag, "mean": mean, "se_nw": 0.0, "t_nw": 0.0, "t_stat": 0.0}
    se = math.sqrt(lrv / n)
    t_val = (mean / se) if (se > 0.0 and math.isfinite(se)) else 0.0
    t_val = t_val if math.isfinite(t_val) else 0.0
    return {"n": n, "lag": lag, "mean": mean, "se_nw": se, "t_nw": t_val, "t_stat": t_val}


def compute_mae_ladder_manski(
    trades: list[dict], portfolios: dict[tuple[str, str], dict],
    cohort_arms: str | Iterable[str], level_bps: int | float,
) -> dict:
    """Compute MAE crossing census and Manski liquidation bounds at level_bps."""
    arms = set(COHORT_ARMS[cohort_arms] if isinstance(cohort_arms, str) else cohort_arms)
    lvl = int(level_bps)
    key = f"sec_to_mae_{lvl}_bp"
    c_tr = [t for t in trades if t["arm"] in arms and t.get(key) is not None]
    c_op = [op for (a, _), p in portfolios.items() if a in arms for op in p["open_positions"] if op["mae_bps"] >= level_bps]
    n_cl, n_op = len(c_tr), len(c_op)
    crossings = n_cl + n_op
    liq = sum(1 for t in c_tr if t["close_reason"] == "IsolatedLiquidation")
    tp = sum(1 for t in c_tr if t["close_reason"].startswith("TakeProfit"))
    t2liq = [(float(t["hold_secs"]) - float(t[key])) / 60.0 for t in c_tr if t["close_reason"] == "IsolatedLiquidation"]
    return {
        "level_bps": lvl, "crossings": crossings, "closed_cross": n_cl, "open_cross": n_op,
        "liq": liq, "tp": tp, "other_closed": n_cl - liq - tp,
        "manski_lo": (liq / crossings) if crossings else 0.0,
        "manski_hi": ((liq + n_op) / crossings) if crossings else 0.0,
        "t2liq_p50_min": _quantile(t2liq, 0.5),
    }


def _duel_arms(
    portfolios: dict[tuple[str, str], dict], pairs: list[tuple[str, str, str]],
    chal_k: str, base_k: str, win_k: str,
) -> dict:
    """Compare challenger vs baseline arm portfolios across universes and total."""
    fields = (
        ("equity_mtm_e8", "equity_mtm_e8"), ("delta_equity_mtm_e8", "delta_equity_mtm_e8"),
        ("vault_locked_e8", "vault_locked_e8"), ("liqs", "liqs_count"), ("cycle_flushes", "cycle_flushes"),
    )
    out, tot = {}, defaultdict(int)
    for uni, c_arm, b_arm in pairs:
        c_ps, b_ps = [portfolios[(c_arm, t)] for t in TIERS_ORDER], [portfolios[(b_arm, t)] for t in TIERS_ORDER]
        wins = sum(1 for c, b in zip(c_ps, b_ps) if c["equity_mtm_e8"] > b["equity_mtm_e8"])
        ties = sum(1 for c, b in zip(c_ps, b_ps) if c["equity_mtm_e8"] == b["equity_mtm_e8"])
        row: dict[str, int] = {win_k: wins, "tier_ties": ties}
        for out_sfx, p_fld in fields:
            cv, bv = sum(p[p_fld] for p in c_ps), sum(p[p_fld] for p in b_ps)
            row[f"{chal_k}_{out_sfx}"], row[f"{base_k}_{out_sfx}"] = cv, bv
            tot[f"{chal_k}_{out_sfx}"] += cv
            tot[f"{base_k}_{out_sfx}"] += bv
        row["diff_equity_mtm_e8"] = row[f"{chal_k}_equity_mtm_e8"] - row[f"{base_k}_equity_mtm_e8"]
        tot[win_k], tot["tier_ties"] = tot[win_k] + wins, tot["tier_ties"] + ties
        out[uni] = row
    out["Total"] = {**tot, "diff_equity_mtm_e8": tot[f"{chal_k}_equity_mtm_e8"] - tot[f"{base_k}_equity_mtm_e8"]}
    return out


def compute_cycleflush_audit(snap96: dict, snap89: dict, snap72: dict) -> dict:
    """Audit CycleFlush counts, ratios, vault locks, liq debt, and V2/F3 vs V1 duels."""
    cf_arms = COHORT_ARMS["Cycle_Fortress"]
    p96, flushes = snap96["portfolios"], snap96["events"]["cycle_flushes"]
    p89_max = int(snap89["meta"]["max_pulse"])
    cyc0 = lambda s: sum(1 for a in cf_arms for t in TIERS_ORDER if s["portfolios"][(a, t)]["cycle_index"] == 0)
    exec_rows = [{
        "arm": f["arm"], "tier": f["tier"], "pulse": int(f["pulse"]), "variant": f["variant"],
        "cycle_idx": int(f["cycle_idx"]), "l_red_e8": int(f["l_red_e8"]), "g_c_e8": int(f["g_c_e8"]),
        "ratio_pct": float(f["ratio_r"]), "theta_pct": float(f["theta_pct"]),
        "vault_locked_delta_e8": int(f["vault_locked_delta_e8"]), "debt_paid_e8": int(f["debt_paid_e8"]),
        "liq_debt_e8": int(f["liq_debt_e8"]), "drift_e8": int(f["drift_e8"]),
    } for f in flushes]
    exec_ratios = [r["ratio_pct"] for r in exec_rows]

    open_rows, pos_ratios = [], []
    for arm in cf_arms:
        for tier in TIERS_ORDER:
            p = p96[(arm, tier)]
            l_red, g_c = int(p["l_red_e8"]), int(p["g_c_e8"])
            ratio = _pct(l_red, g_c) if g_c > 0 else 0.0
            if g_c > 0:
                pos_ratios.append(ratio)
            open_rows.append({
                "arm": arm, "tier": tier, "cycle_index": int(p["cycle_index"]),
                "l_red_e8": l_red, "g_c_e8": g_c, "has_pos_gc": g_c > 0, "ratio_pct": ratio,
            })

    cf_ports = [p96[(a, t)] for a in cf_arms for t in TIERS_ORDER]
    vl_by_arm = {a: sum(p96[(a, t)]["vault_locked_e8"] for t in TIERS_ORDER) for a in cf_arms}
    accum_e8 = sum(p["liq_debt_accum_e8"] for p in cf_ports)
    paid_e8, out_e8 = sum(p["liq_debt_paid_e8"] for p in cf_ports), sum(p["liq_debt_e8"] for p in cf_ports)
    cons_drift_e8 = sum(p["liq_debt_accum_e8"] - p["liq_debt_paid_e8"] - p["liq_debt_e8"] for p in cf_ports)
    return {
        "portfolios_count": len(cf_ports), "total_flushes_0_to_96h": len(flushes),
        "flushes_24_to_96h": sum(1 for f in flushes if int(f["pulse"]) > OPEN_EPOCH_SPLIT_PULSE),
        "flushes_89_to_96h": sum(1 for f in flushes if int(f["pulse"]) > p89_max),
        "max_flush_drift_e8": max((abs(int(f["drift_e8"])) for f in flushes), default=0),
        "cyc0_count_72h": cyc0(snap72), "cyc0_count_89h": cyc0(snap89), "cyc0_count_96h": cyc0(snap96),
        "theta_pct": THETA_CYCLE_PCT, "executed_flushes": exec_rows,
        "executed_summary": {"count": len(exec_rows), "min_ratio_pct": min(exec_ratios, default=0.0),
                             "max_ratio_pct": max(exec_ratios, default=0.0),
                             "above_theta_35_count": sum(1 for r in exec_ratios if r > THETA_CYCLE_PCT)},
        "open_cycle_ratios": {"n_portfolios": len(open_rows), "n_pos_gc": len(pos_ratios),
                              "min_ratio_pct": min(pos_ratios, default=0.0), "max_ratio_pct": max(pos_ratios, default=0.0),
                              "above_theta_count": sum(1 for r in pos_ratios if r > THETA_CYCLE_PCT), "portfolios": open_rows},
        "vault_locked_total_e8": sum(vl_by_arm.values()), "vault_locked_by_arm_e8": vl_by_arm,
        "liq_debt_summary": {"accum_e8": accum_e8, "paid_e8": paid_e8, "outstanding_e8": out_e8, "conservation_drift_e8": cons_drift_e8},
        "v2_vs_v1": _duel_arms(p96, [("M1", "M1_CycleV2", "M1_CycleV1"), ("M3", "M3_CycleV2", "M3_CycleV1"),
                                     ("M4", "M4_CycleV2", "M4_CycleV1")], "v2", "v1", "v2_tier_wins"),
        "f3_vs_v1": _duel_arms(p96, [("M1", "M1_FortressV3", "M1_CycleV1"), ("M4", "M4_FortressV3", "M4_CycleV1")],
                               "f3", "v1", "f3_tier_wins"),
    }


def _m3_arm_summary(arm: str, snap96: dict) -> dict:
    """Summarize tier/total MTM metrics and symbol concentration for one M3 arm."""
    arm_trades = [t for t in snap96["trades"] if t["arm"] == arm]
    by_tier = {}
    for tier in TIERS_ORDER:
        p = snap96["portfolios"][(arm, tier)]
        tts = [t for t in arm_trades if t["tier"] == tier]
        pe = [t for t in tts if t["close_reason"] == "PruneEmergency"]
        by_tier[tier] = {
            "w0_e8": p["w0_e8"], "realized_e8": p["realized_e8"], "upnl_e8": p["upnl_e8"],
            "equity_mtm_e8": p["equity_mtm_e8"], "delta_equity_mtm_e8": p["delta_equity_mtm_e8"],
            "delta_equity_mtm_pct": _pct(p["delta_equity_mtm_e8"], p["w0_e8"]),
            "vault_locked_e8": p["vault_locked_e8"], "trades": p["trades_count"], "liqs": p["liqs_count"],
            "prune_emergency_count": len(pe), "prune_emergency_net_e8": sum(t["net_e8"] for t in pe),
            "mean_fill_ratio": (sum(t["fill_ratio"] for t in tts) / len(tts)) if tts else 0.0,
        }
    sum_keys = (
        "w0_e8", "realized_e8", "upnl_e8", "equity_mtm_e8", "delta_equity_mtm_e8",
        "vault_locked_e8", "trades", "liqs", "prune_emergency_count", "prune_emergency_net_e8",
    )
    arm_tot = {k: sum(by_tier[t][k] for t in TIERS_ORDER) for k in sum_keys}
    arm_tot["delta_equity_mtm_pct"] = _pct(arm_tot["delta_equity_mtm_e8"], arm_tot["w0_e8"])
    arm_tot["mean_fill_ratio"] = (sum(t["fill_ratio"] for t in arm_trades) / len(arm_trades)) if arm_trades else 0.0

    real_sym, mtm_sym = defaultdict(int), defaultdict(int)
    for t in arm_trades:
        real_sym[t["symbol"]] += t["net_e8"]
        mtm_sym[t["symbol"]] += t["net_e8"]
    for tier in TIERS_ORDER:
        for op in snap96["portfolios"][(arm, tier)]["open_positions"]:
            real_sym[op["symbol"]] += op["open_realized_alloc_e8"]
            mtm_sym[op["symbol"]] += op["open_realized_alloc_e8"] + op["upnl_e8"]
    syms = sorted(set(real_sym) | set(mtm_sym))
    tot_abs_net = sum(abs(real_sym[s]) for s in syms)
    tot_mtm, tot_pos_mtm = arm_tot["delta_equity_mtm_e8"], sum(mtm_sym[s] for s in syms if mtm_sym[s] > 0)
    sym_rows = [{
        "symbol": s, "net_e8": real_sym[s], "mtm_pnl_e8": mtm_sym[s],
        "pct_of_abs_net": _pct(abs(real_sym[s]), tot_abs_net),
        "pct_of_total_mtm": _pct(mtm_sym[s], tot_mtm), "pct_of_pos_mtm": _pct(mtm_sym[s], tot_pos_mtm),
    } for s in syms]
    by_abs_real = sorted(sym_rows, key=lambda r: (-abs(r["net_e8"]), r["symbol"]))
    by_pos_mtm = sorted(sym_rows, key=lambda r: (-r["mtm_pnl_e8"], r["symbol"]))
    by_abs_mtm = sorted(sym_rows, key=lambda r: (-abs(r["mtm_pnl_e8"]), r["symbol"]))
    return {
        "by_tier": by_tier, "arm_total": arm_tot,
        "top1_concentration": {"by_abs_realized": by_abs_real[0], "by_pos_mtm": by_pos_mtm[0], "by_abs_mtm": by_abs_mtm[0]},
        "top3_concentration": {"by_abs_realized": by_abs_real[:3], "by_pos_mtm": by_pos_mtm[:3], "by_abs_mtm": by_abs_mtm[:3]},
    }


def compute_m3_longitudinal(snap96: dict) -> dict:
    """Compute M3 longitudinal breakdown and descriptive K=0 Newey-West HAC t-stats."""
    arms = COHORT_ARMS["M3"]
    arm_data = {a: _m3_arm_summary(a, snap96) for a in arms}
    hourly = snap96["m3_hourly_equity"]
    diffs: dict[str, list[float]] = {}
    for arm in arms:
        pts = hourly[arm]
        eqs = ([ARM_W0_E8] if pts and pts[0][0] > 0 else []) + [eq for _, _, eq in pts]
        diffs[arm] = [e8_to_usd(eqs[i] - eqs[i - 1]) for i in range(1, len(eqs))]
    v1_m_ref_nw = compute_newey_west_tstat([a - b for a, b in zip(diffs["M3_CycleV1"], diffs["M3_Ref"])])
    return {
        "tag": "EMPIRICAL_REAL_96H", **arm_data,
        "newey_west": {
            "M3_Ref": compute_newey_west_tstat(diffs["M3_Ref"]),
            "M3_CycleV1": compute_newey_west_tstat(diffs["M3_CycleV1"]),
            "M3_CycleV2": compute_newey_west_tstat(diffs["M3_CycleV2"]),
            "v1_minus_ref": v1_m_ref_nw, "v1_minus_ref_t_nw": v1_m_ref_nw["t_nw"],
            "descriptive_only_k0": True, "no_significance_claim_vs_t_crit_4_1705": True, "t_crit_live": T_CRIT_LIVE,
        },
    }


def _summarize_blackbox(snap: dict) -> dict:
    """Match near_liq_10pct 1Hz triggers to closed trades or open positions."""
    tr_idx: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for t in snap["trades"]:
        tr_idx[(t["arm"], t["tier"], t["symbol"], t["side"])].append(t)
    op_idx: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for (arm, tier), p in snap["portfolios"].items():
        for op in p["open_positions"]:
            op_idx[(arm, tier, op["symbol"], op["side"])].append(op)
    outcomes = Counter({k: 0 for k in ("LED_TO_LIQ", "SURVIVED_TP", "OTHER_CLOSED", "STILL_OPEN")})
    unmatched, fb = 0, snap["events"]["flight_blackbox"]
    for ev in fb["near_liq_10pct"]:
        key, ts = (ev["arm"], ev["tier"], ev["symbol"], ev["side"]), int(ev["ts"])
        m_tr = [t for t in tr_idx.get(key, ()) if t["entry_ts"] <= ts <= t["close_ts"]]
        if m_tr:
            cr = m_tr[0]["close_reason"]
            outcomes["LED_TO_LIQ" if cr == "IsolatedLiquidation" else ("SURVIVED_TP" if cr.startswith("TakeProfit") else "OTHER_CLOSED")] += 1
        elif any(o["entry_ts"] <= ts for o in op_idx.get(key, ())):
            outcomes["STILL_OPEN"] += 1
        else:
            unmatched += 1
    return {
        "near_liq_10pct": len(fb["near_liq_10pct"]), "isolated_liquidation": len(fb["isolated_liquidation"]),
        "future_samples_dropped": int(fb["future_samples_dropped"]), "outcomes": dict(outcomes), "unmatched_count": unmatched,
    }


def compute_realism_snapshot(snap96: dict, snap89: dict) -> dict:
    """Compute descriptive K=0 realism metrics: <1s holds, L1 depth, MAE ladder, 1Hz blackbox."""
    trades96 = snap96["trades"]
    hold_lt_1s: dict[str, dict] = {}
    for scope in ("global", "ex_eden"):
        hold_lt_1s[scope] = {}
        for cname in ("F3", "M3", "All-11"):
            arms = set(COHORT_ARMS[cname])
            ts = [t for t in trades96 if t["arm"] in arms and (scope == "global" or t["symbol"] != "EDENUSDT")]
            lt1 = [t for t in ts if t["hold_secs"] < 1.0]
            tot_abs, lt1_abs = sum(abs(t["net_e8"]) for t in ts), sum(abs(t["net_e8"]) for t in lt1)
            tot_not, lt1_not = sum(t["notional_e8"] for t in ts), sum(t["notional_e8"] for t in lt1)
            hold_lt_1s[scope][cname] = {
                "trades_total": len(ts), "hold_lt_1s_count": len(lt1), "pct_trades": _pct(len(lt1), len(ts)),
                "abs_net_total_e8": tot_abs, "hold_lt_1s_abs_net_e8": lt1_abs, "pct_abs_net": _pct(lt1_abs, tot_abs),
                "hold_lt_1s_net_e8": sum(t["net_e8"] for t in lt1), "net_e8": sum(t["net_e8"] for t in ts),
                "notional_total_e8": tot_not, "hold_lt_1s_notional_e8": lt1_not, "pct_notional": _pct(lt1_not, tot_not),
            }

    l1_map = snap96["market_coverage"]["min_l1_by_pulse_sym"]
    clip_vs_min_l1: dict[str, dict] = {"tag": "BOUNDED_OHLC_1M_PROXY"}
    for cname in ("F3", "M3"):
        arms = set(COHORT_ARMS[cname])
        clip_vs_min_l1[cname] = {}
        for tlbl in ("All", *TIERS_ORDER):
            ts = [t for t in trades96 if t["arm"] in arms and (tlbl == "All" or t["tier"] == tlbl)]
            r_not, r_eff, missing, eff_diff = [], [], 0, 0
            for t in ts:
                eff_diff += int(t["effective_clip_e8"] != t["notional_e8"])
                ml1 = l1_map.get((t["entry_pulse"], t["symbol"]), 0)
                if ml1 <= 0:
                    missing += 1
                    continue
                r_not.append(t["notional_e8"] / float(ml1))
                r_eff.append(t["effective_clip_e8"] / float(ml1))
            n_ok = len(r_not)
            clip_vs_min_l1[cname][tlbl] = {
                "trades_count": len(ts), "valid_l1_count": n_ok, "missing_l1_count": missing,
                "gt_min_l1_pct": _pct(sum(1 for r in r_not if r > 1.0), n_ok),
                "p50_ratio": _quantile(r_not, 0.5), "p90_ratio": _quantile(r_not, 0.9),
                "effective_clip_gt_min_l1_pct": _pct(sum(1 for r in r_eff if r > 1.0), n_ok),
                "effective_clip_p50_ratio": _quantile(r_eff, 0.5),
                "effective_clip_p90_ratio": _quantile(r_eff, 0.9),
                "effective_clip_differs_count": eff_diff,
            }

    mae_ladder = {f"{c}_{lvl}": compute_mae_ladder_manski(trades96, snap96["portfolios"], COHORT_ARMS[c], lvl)
                  for c in ("F3", "Cycle_Fortress") for lvl in (500, 945)}
    bb96, bb89 = _summarize_blackbox(snap96), _summarize_blackbox(snap89)
    bb_delta = {
        "near_liq_10pct": bb96["near_liq_10pct"] - bb89["near_liq_10pct"],
        "isolated_liquidation": bb96["isolated_liquidation"] - bb89["isolated_liquidation"],
        "outcomes": {k: bb96["outcomes"][k] - bb89["outcomes"][k] for k in bb96["outcomes"]},
    }
    return {"hold_lt_1s": hold_lt_1s, "clip_vs_min_l1": clip_vs_min_l1, "mae_ladder": mae_ladder,
            "flight_blackbox_60s": {**bb96, "snap89": bb89, "delta_vs_89h": bb_delta}}


def compute_mod_c(snap96: dict, snap89: dict, snap72: dict) -> dict:
    """Compute full Mod C report: CycleFlush audit, M3 longitudinal, and K=0 realism."""
    return {"cycle_flush": compute_cycleflush_audit(snap96, snap89, snap72),
            "m3_longitudinal": compute_m3_longitudinal(snap96),
            "realism_k0": compute_realism_snapshot(snap96, snap89)}
