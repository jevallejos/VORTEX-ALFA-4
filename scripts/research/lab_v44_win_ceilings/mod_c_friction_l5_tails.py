"""Module C: L5 multi-tier liquidity audit, F-07 zombie tails, H43-09 sub-1s ablation, LOSO & UTC."""

from __future__ import annotations

import math
from typing import Any

from . import CANONICAL_ARMS, TIER_CLIP_USD, TIERS

_DIST_USD_SPECS = (
    ("min", 0.0), ("p10", 0.10), ("p25", 0.25), ("p50", 0.50), ("p75", 0.75), ("p90", 0.90), ("max", 1.0),
)
_DIST_SPREAD_SPECS = (("min", 0.0), ("p10", 0.10), ("p50", 0.50), ("p90", 0.90), ("max", 1.0))
_DIST_MAE_SPECS = (("min", 0.0), ("p05", 0.05), ("p10", 0.10), ("p25", 0.25), ("p50", 0.50))
_SUB1S_CELLS = ("run_10_20", "run_8_15", "run_5_15", "tp_p8", "tp_p12")
_TOXIC_SPECS = (
    ("ALL", frozenset()),
    ("EX_EDENUSDT", frozenset({"EDENUSDT"})),
    ("EX_STRKUSDT", frozenset({"STRKUSDT"})),
    ("EX_1000PEPEUSDT", frozenset({"1000PEPEUSDT"})),
    ("EX_TOXIC3", frozenset({"EDENUSDT", "STRKUSDT", "1000PEPEUSDT"})),
)


def _r(val: float, ndigits: int = 4) -> float:
    """Round finite float cleanly with no NaN/Inf and no negative zero."""
    if not math.isfinite(val):
        return 0.0
    out = round(val, ndigits)
    return 0.0 if out == 0.0 else out


def _pct(num: int, den: int, ndigits: int = 2) -> float:
    """Return 100*num/den rounded cleanly, or 0.0 when den <= 0."""
    return _r(100.0 * num / den, ndigits) if den > 0 else 0.0


def _mean(vals: list[float], ndigits: int = 4) -> float:
    """Return finite arithmetic mean or 0.0 when empty."""
    return _r(sum(vals) / len(vals), ndigits) if vals else 0.0


def _quantile(sorted_vals: list[float], q: float) -> float:
    """Return linear-interpolated quantile on a pre-sorted list, or 0.0."""
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = lo + 1 if lo + 1 < n else n - 1
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _finite_sorted(rows: list[dict[str, Any]], key: str, positive: bool = False) -> list[float]:
    """Extract sorted finite floats for key across rows (optionally strictly positive)."""
    out = [
        float(r[key]) for r in rows
        if r.get(key) is not None and math.isfinite(float(r[key])) and (not positive or float(r[key]) > 0.0)
    ]
    out.sort()
    return out


def _dist(vals: list[float], specs: tuple[tuple[str, float], ...], ndigits: int = 4) -> dict[str, float]:
    """Compute deterministic distribution summary with finite values only."""
    clean = sorted(float(v) for v in vals if v is not None and math.isfinite(float(v)))
    if not clean:
        return {**{k: 0.0 for k, _ in specs}, "mean": 0.0}
    return {**{k: _r(_quantile(clean, q), ndigits) for k, q in specs}, "mean": _r(sum(clean) / len(clean), ndigits)}


def _e1_mean(rows: list[dict[str, Any]], cell_name: str, sym_med: dict[str, float], glob_med: float) -> float:
    """Compute SSOT E1 measured-timeout mean DeltaR via lazy import of Module A."""
    if not rows:
        return 0.0
    from .mod_a_unconditional_bbo import cell_delta_r_series

    series = cell_delta_r_series(rows, cell_name, sym_med, glob_med, model="E1", to_mode="measured")
    return _mean(series, 4)


def _tier_l5_metrics(rows: list[dict[str, Any]], l5_key: str) -> dict[str, dict[str, Any]]:
    """Compute clip-to-L5 impact and threshold breach rates across all capital tiers."""
    pairs = [
        (float(r[l5_key]), str(r["symbol"]))
        for r in rows
        if r.get(l5_key) is not None and math.isfinite(float(r[l5_key])) and float(r[l5_key]) > 0.0
    ]
    n_eval = len(pairs)
    worst_sym = min(pairs, key=lambda p: (p[0], p[1]))[1] if pairs else ""
    by_tier: dict[str, dict[str, Any]] = {}
    for tier in TIERS:
        clip_usd = float(TIER_CLIP_USD[tier])
        ratios = sorted((100.0 * clip_usd / l5) for l5, _ in pairs)
        gt20 = sum(1 for l5, _ in pairs if 5.0 * clip_usd > l5)
        gt100 = sum(1 for l5, _ in pairs if clip_usd > l5)
        by_tier[tier] = {
            "clip_usd": _r(clip_usd, 4), "n_eval": n_eval,
            "gt_20pct_l5_count": gt20, "gt_20pct_l5_pct": _pct(gt20, n_eval, 2),
            "gt_100pct_l5_count": gt100, "gt_100pct_l5_pct": _pct(gt100, n_eval, 2),
            "p95_clip_to_l5_pct": _r(_quantile(ratios, 0.95), 4),
            "max_clip_to_l5_pct": _r(ratios[-1], 4) if ratios else 0.0,
            "worst_symbol": worst_sym,
        }
    return by_tier


def _audit_l5_tiers(dedup: list[dict[str, Any]], fam_canon: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Audit stop-10 same-side L5 liquidity and exit opposite-side L5 across tiers and families."""
    s10_rows = [r for r in dedup if r.get("stop10_hit_same_l5_usd") is not None]
    s10_l5 = _finite_sorted(s10_rows, "stop10_hit_same_l5_usd")
    s10_sp = _finite_sorted(s10_rows, "stop10_hit_spread_bps")
    clip_2k = float(TIER_CLIP_USD["Tier2000"])

    by_family_t2k: dict[str, dict[str, Any]] = {}
    for arm in CANONICAL_ARMS:
        arm_s10 = [r for r in fam_canon.get(arm, []) if r.get("stop10_hit_same_l5_usd") is not None]
        pos_l5 = _finite_sorted(arm_s10, "stop10_hit_same_l5_usd", positive=True)
        n_pos = len(pos_l5)
        by_family_t2k[arm] = {
            "n_stop10": len(arm_s10),
            "med_same_l5_usd": _r(_quantile(pos_l5, 0.50), 2),
            "gt_20pct_l5_pct_t2000": _pct(sum(1 for x in pos_l5 if 5.0 * clip_2k > x), n_pos, 2),
            "gt_100pct_l5_pct_t2000": _pct(sum(1 for x in pos_l5 if clip_2k > x), n_pos, 2),
        }

    opp_rows = [
        r for r in dedup
        if r.get("exit_opp_l5_usd") is not None and math.isfinite(float(r["exit_opp_l5_usd"])) and float(r["exit_opp_l5_usd"]) > 0.0
    ]
    opp_l5 = [float(r["exit_opp_l5_usd"]) for r in opp_rows]
    return {
        "stop10_same_l5": {
            "n_stop10": len(s10_rows),
            "pct_of_dedup": _pct(len(s10_rows), len(dedup), 2),
            "distribution_usd": _dist(s10_l5, _DIST_USD_SPECS, 2),
            "spread_bps_dist": _dist(s10_sp, _DIST_SPREAD_SPECS, 4),
            "by_tier": _tier_l5_metrics(s10_rows, "stop10_hit_same_l5_usd"),
            "by_family_tier2000": by_family_t2k,
        },
        "exit_opp_l5": {
            "n_eval": len(opp_rows),
            "distribution_usd": _dist(opp_l5, _DIST_USD_SPECS, 2),
            "by_tier": _tier_l5_metrics(opp_rows, "exit_opp_l5_usd"),
        },
    }


def _audit_zombie_cohort(rows: list[dict[str, Any]], sym_med: dict[str, float], glob_med: float) -> dict[str, Any]:
    """Quantify SCAR-LOCK F-07 zombie/reversion tail risk vs guaranteed Maker TP_0 win."""
    from .mod_a_unconditional_bbo import cell_delta_r_series

    n = len(rows)
    maes = [float(r["post_mae_60s_bps"]) for r in rows]
    to_rows = [r for r in rows if r["run_10_20_hit"] == "timeout"]
    to_valid = [r for r in to_rows if r.get("mo_60s_bps") is not None and math.isfinite(float(r["mo_60s_bps"]))]
    mo60 = sorted(float(r["mo_60s_bps"]) for r in to_valid)
    to_e1 = cell_delta_r_series(to_valid, "run_10_20", sym_med, glob_med, "E1", "measured") if to_valid else []
    n_valid = len(mo60)
    worst = sorted(
        rows,
        key=lambda r: (float(r["post_mae_60s_bps"]), int(r["close_ts_ns"]), str(r["symbol"]), int(r["trade_id"])),
    )[:5]
    return {
        "n": n,
        "mean_guaranteed_tp0_net_bps": _mean([float(r["net_bps"]) for r in rows], 4),
        "matrix_a_revert_to_entry_pct": {
            k: _pct(sum(1 for r in rows if r[f"{k}_hit"] == "hit_entry"), n, 2) for k in ("tp_p4", "tp_p8", "tp_p12")
        },
        "post_mae_60s_dist": _dist(maes, _DIST_MAE_SPECS, 4),
        "pct_mae_le_m20": _pct(sum(1 for x in maes if x <= -20.0), n, 2),
        "pct_mae_le_m50": _pct(sum(1 for x in maes if x <= -50.0), n, 2),
        "pct_mae_le_m100": _pct(sum(1 for x in maes if x <= -100.0), n, 2),
        "timeout_mo60_risk": {
            "n_to": len(to_rows), "mean_mo60_bps": _mean(mo60, 4),
            "p10_mo60_bps": _r(_quantile(mo60, 0.10), 4), "p50_mo60_bps": _r(_quantile(mo60, 0.50), 4),
            "min_mo60_bps": _r(mo60[0], 4) if mo60 else 0.0,
            "pct_negative_gross": _pct(sum(1 for x in mo60 if x < 0.0), n_valid, 2),
            "pct_negative_after_e1_taker": _pct(sum(1 for x in to_e1 if x < 0.0), n_valid, 2),
        },
        "worst_5_post_mae_trades": [
            {
                "symbol": str(r["symbol"]), "side": str(r["side"]), "arm_dir": str(r["arm_dir"]),
                "tp_target_bps": _r(float(r["tp_target_bps"]), 4),
                "post_mae_60s_bps": _r(float(r["post_mae_60s_bps"]), 4),
                "mo_60s_bps": _r(float(r["mo_60s_bps"]), 4) if r.get("mo_60s_bps") is not None else None,
                "run_10_20_hit": str(r["run_10_20_hit"]),
                "stop10_hit_same_l5_usd": (
                    _r(float(r["stop10_hit_same_l5_usd"]), 2) if r.get("stop10_hit_same_l5_usd") is not None else None
                ),
            }
            for r in worst
        ],
    }


def _audit_sub1s_ablation(
    dedup: list[dict[str, Any]],
    fam_canon: dict[str, list[dict[str, Any]]],
    sym_med: dict[str, float],
    glob_med: float,
) -> dict[str, Any]:
    """Compare ALL vs EX_SUB1S vs ONLY_SUB1S (H43-09 sub-1s ablation) across canonical cohorts."""
    from .mod_a_unconditional_bbo import evaluate_cell

    cohorts = [("DEDUP_PHYSICAL", dedup), *((arm, fam_canon.get(arm, [])) for arm in CANONICAL_ARMS)]
    out: dict[str, Any] = {}
    for label, rows in cohorts:
        ex_rows = [r for r in rows if not r["is_sub1s"]]
        only_rows = [r for r in rows if r["is_sub1s"]]
        cells: dict[str, dict[str, float]] = {}
        for cell in _SUB1S_CELLS:
            ev_all = evaluate_cell(rows, cell, sym_med, glob_med)
            ev_ex = evaluate_cell(ex_rows, cell, sym_med, glob_med)
            ev_only = evaluate_cell(only_rows, cell, sym_med, glob_med)
            all_e1 = float(ev_all["models"]["E1"]["delta_ev_bps"])
            ex_e1 = float(ev_ex["models"]["E1"]["delta_ev_bps"])
            only_e1 = float(ev_only["models"]["E1"]["delta_ev_bps"])
            cells[cell] = {
                "all_e1_bps": _r(all_e1, 4), "ex_sub1s_e1_bps": _r(ex_e1, 4),
                "only_sub1s_e1_bps": _r(only_e1, 4), "delta_ex_vs_all_bps": _r(ex_e1 - all_e1, 4),
                "all_p_up": _r(float(ev_all["p_up"]), 4), "ex_sub1s_p_up": _r(float(ev_ex["p_up"]), 4),
            }
        out[label] = {
            "n_all": len(rows), "n_sub1s": len(only_rows),
            "sub1s_pct": _pct(len(only_rows), len(rows), 2), "cells": cells,
        }
    return out


def _audit_symbol_loso(dedup: list[dict[str, Any]], sym_med: dict[str, float], glob_med: float) -> dict[str, Any]:
    """Compute per-symbol decomposition, leave-one-symbol-out E1, and toxic exclusion ablations."""
    n_tot = len(dedup)
    by_sym_map: dict[str, list[dict[str, Any]]] = {}
    for r in dedup:
        by_sym_map.setdefault(str(r["symbol"]), []).append(r)

    by_symbol: list[dict[str, Any]] = []
    for sym, srows in sorted(by_sym_map.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        ns = len(srows)
        loso_rows = [r for r in dedup if str(r["symbol"]) != sym]
        s10_sp = _finite_sorted(srows, "stop10_hit_spread_bps")
        s10_l5 = _finite_sorted(srows, "stop10_hit_same_l5_usd")
        by_symbol.append({
            "symbol": sym, "n": ns, "share_pct": _pct(ns, n_tot, 2),
            "mean_net_bps": _mean([float(r["net_bps"]) for r in srows], 4),
            "clamped16_pct": _pct(sum(int(r["tp_clamped_16"]) for r in srows), ns, 2),
            "r1020_plus_b_pct": _pct(sum(1 for r in srows if r["run_10_20_hit"] == "plus_b"), ns, 2),
            "r1020_e1_bps": _e1_mean(srows, "run_10_20", sym_med, glob_med),
            "tp_p8_e1_bps": _e1_mean(srows, "tp_p8", sym_med, glob_med),
            "med_stop10_spread_bps": _r(_quantile(s10_sp, 0.50), 4),
            "med_same_l5_usd": _r(_quantile(s10_l5, 0.50), 2),
            "loso_r1020_e1_bps": _e1_mean(loso_rows, "run_10_20", sym_med, glob_med),
            "loso_tp_p8_e1_bps": _e1_mean(loso_rows, "tp_p8", sym_med, glob_med),
        })

    toxic_exclusions: dict[str, dict[str, Any]] = {}
    for label, excl in _TOXIC_SPECS:
        sub = [r for r in dedup if str(r["symbol"]) not in excl] if excl else dedup
        ns = len(sub)
        toxic_exclusions[label] = {
            "n": ns,
            "r1020_plus_b_pct": _pct(sum(1 for r in sub if r["run_10_20_hit"] == "plus_b"), ns, 2),
            "r1020_e1_bps": _e1_mean(sub, "run_10_20", sym_med, glob_med),
            "run_8_15_e1_bps": _e1_mean(sub, "run_8_15", sym_med, glob_med),
            "tp_p8_e1_bps": _e1_mean(sub, "tp_p8", sym_med, glob_med),
            "tp_p12_e1_bps": _e1_mean(sub, "tp_p12", sym_med, glob_med),
        }
    return {"by_symbol": by_symbol, "toxic_exclusions": toxic_exclusions}


def _audit_utc_hours(dedup: list[dict[str, Any]], sym_med: dict[str, float], glob_med: float) -> dict[str, Any]:
    """Decompose performance and volatility concentration across active UTC hours."""
    n_tot = len(dedup)
    by_hr_map: dict[int, list[dict[str, Any]]] = {}
    for r in dedup:
        by_hr_map.setdefault(int(r["utc_hour"]), []).append(r)

    by_hour: list[dict[str, Any]] = []
    for hr in sorted(by_hr_map):
        hrows = by_hr_map[hr]
        nh = len(hrows)
        by_hour.append({
            "utc_hour": hr, "n": nh, "share_pct": _pct(nh, n_tot, 2),
            "r1020_plus_b_pct": _pct(sum(1 for r in hrows if r["run_10_20_hit"] == "plus_b"), nh, 2),
            "r1020_e1_bps": _e1_mean(hrows, "run_10_20", sym_med, glob_med),
            "tp_p8_e1_bps": _e1_mean(hrows, "tp_p8", sym_med, glob_med),
            "mean_exit_sigma_15m_bps": _mean([float(r["exit_sigma_15m_bps"]) for r in hrows], 4),
        })

    ranked = sorted(by_hour, key=lambda x: (-x["n"], x["utc_hour"]))
    concentration = {
        "active_hours": len(by_hour),
        "max_hour_utc": ranked[0]["utc_hour"] if ranked else 0,
        "max_hour_n": ranked[0]["n"] if ranked else 0,
        "max_hour_share_pct": _pct(ranked[0]["n"], n_tot, 2) if ranked else 0.0,
        "top3_hours_share_pct": _pct(sum(x["n"] for x in ranked[:3]), n_tot, 2) if ranked else 0.0,
    }
    return {"by_hour": by_hour, "concentration": concentration}


def run_mod_c(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Module C: L5 tier scaling, F-07 zombie tails, H43-09 sub-1s, LOSO, and UTC audit."""
    dedup = dataset["dedup_physical"]
    fam_canon = dataset["family_canonical"]
    sym_med = dataset["symbol_median_stop10_spread"]
    glob_med = float(dataset["global_median_stop10_spread"])

    zombie = {"dedup_physical": _audit_zombie_cohort(dedup, sym_med, glob_med)}
    for arm in CANONICAL_ARMS:
        zombie[arm] = _audit_zombie_cohort(fam_canon.get(arm, []), sym_med, glob_med)

    return {
        "l5_tier_audit": _audit_l5_tiers(dedup, fam_canon),
        "zombie_tail_f07_audit": zombie,
        "h43_09_sub1s_ablation": _audit_sub1s_ablation(dedup, fam_canon, sym_med, glob_med),
        "symbol_loso_decomposition": _audit_symbol_loso(dedup, sym_med, glob_med),
        "utc_hour_decomposition": _audit_utc_hours(dedup, sym_med, glob_med),
    }
