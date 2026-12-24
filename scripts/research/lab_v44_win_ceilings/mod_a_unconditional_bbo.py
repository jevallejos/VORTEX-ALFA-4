"""Module A: TP distribution diagnostics (BG-03) and unconditional BBO Matrix A/B evaluation."""

from __future__ import annotations

import math
from typing import Any

from . import CANONICAL_ARMS, INCR_TAKER_FEE_BPS, MATRIX_A_SPECS, MATRIX_B_SPECS, TIER_CLIP_USD, TIERS

_MODELS = ("E0", "E1", "E2")
_TO_MODES = ("measured", "pessimistic", "neutral", "optimistic")
_FAMILIES = ("M3_11", "M5_HEAVY_17", "UNIVERSE_18")
_Q_KEYS = (("p10", 0.10), ("p25", 0.25), ("p50", 0.50), ("p75", 0.75), ("p90", 0.90), ("p95", 0.95))
_CELL_SPECS: dict[str, tuple[bool, str, str, str, str, float, float]] = {
    **{n: (True, hc, mc, "hit_up", "hit_entry", 0.0, b) for n, hc, mc, b in MATRIX_A_SPECS},
    **{n: (False, hc, mc, "plus_b", "minus_a", a, b) for n, hc, mc, a, b in MATRIX_B_SPECS},
}


def _r(val: float, ndigits: int = 4) -> float:
    """Round finite float cleanly (never NaN/Inf or -0.0)."""
    if not math.isfinite(val):
        return 0.0
    out = round(val, ndigits)
    return 0.0 if out == 0.0 else out


def _fin(val: Any, default: float = 0.0) -> float:
    """Coerce numeric value to finite float or default."""
    if val is None or isinstance(val, bool):
        return default
    out = float(val)
    return out if math.isfinite(out) else default


def _mean(vals: list[float]) -> float:
    """Return arithmetic mean or 0.0 when empty."""
    return (sum(vals) / len(vals)) if vals else 0.0


def _pct(num: int, den: int, ndigits: int = 2) -> float:
    """Return 100*num/den rounded cleanly, or 0.0 when den <= 0."""
    return _r(100.0 * num / den, ndigits) if den > 0 else 0.0


def _taker_slip(spread_bps: float, model: str) -> float:
    """Return extra Taker slippage in bps for friction model E0/E1/E2."""
    s = spread_bps if math.isfinite(spread_bps) and spread_bps > 0.0 else 0.0
    if model == "E0":
        return 0.0
    if model == "E1":
        return 0.5 * s
    if model == "E2":
        return s + 1.5
    raise ValueError(f"Unknown friction model: {model!r}")


def quantiles_summary(vals: list[float]) -> dict[str, float | int]:
    """Return deterministic summary quantiles (linear interpolation) with finite values only."""
    clean = sorted(float(v) for v in vals if v is not None and not isinstance(v, bool) and math.isfinite(float(v)))
    n = len(clean)
    if n == 0:
        return {"n": 0, "mean": 0.0, "p10": 0.0, "p25": 0.0, "p50": 0.0, "p75": 0.0, "p90": 0.0, "p95": 0.0}
    out: dict[str, float | int] = {"n": n, "mean": _r(sum(clean) / n)}
    last = n - 1
    for label, q in _Q_KEYS:
        pos = q * last
        lo = int(math.floor(pos))
        hi = lo + 1 if lo < last else last
        out[label] = _r(clean[lo] + (pos - lo) * (clean[hi] - clean[lo]))
    return out


def trade_spread_bps(row: dict[str, Any], sym_med: dict[str, float], glob_med: float) -> float:
    """Resolve stop-hit spread: measured stop10 (>=0) -> symbol median (>0) -> exit spread (>0) -> global median."""
    s10 = row.get("stop10_hit_spread_bps")
    if s10 is not None and not isinstance(s10, bool) and math.isfinite(float(s10)) and float(s10) >= 0.0:
        return float(s10)
    sm = sym_med.get(str(row.get("symbol") or ""))
    if sm is not None and math.isfinite(float(sm)) and float(sm) > 0.0:
        return float(sm)
    es = row.get("exit_spread_byb_bps")
    if es is not None and not isinstance(es, bool) and math.isfinite(float(es)) and float(es) > 0.0:
        return float(es)
    return _fin(glob_med, 0.0)


def cell_delta_r_series(
    rows: list[dict[str, Any]],
    cell_name: str,
    sym_med: dict[str, float],
    glob_med: float,
    model: str = "E1",
    to_mode: str = "measured",
) -> list[float]:
    """Compute per-trade incremental bps DeltaR vs Maker TP_0 for Matrix A or Matrix B."""
    if cell_name not in _CELL_SPECS:
        raise ValueError(f"Unknown BG-04 cell_name: {cell_name!r}")
    if model not in _MODELS:
        raise ValueError(f"Unknown friction model: {model!r}")
    if to_mode not in _TO_MODES:
        raise ValueError(f"Unknown timeout mode: {to_mode!r}")

    is_a, hit_col, _ms_col, up_tag, fail_tag, a_bps, b_bps = _CELL_SPECS[cell_name]
    out: list[float] = []
    for row in rows:
        hit = row[hit_col]
        if hit == up_tag:
            out.append(b_bps)
            continue
        s_stop = trade_spread_bps(row, sym_med, glob_med)
        if hit == fail_tag:
            loss_base = _fin(row.get("actual_gross_bps")) if is_a else a_bps
            out.append(-loss_base - INCR_TAKER_FEE_BPS - _taker_slip(s_stop, model))
        elif to_mode == "neutral":
            out.append(0.0)
        elif to_mode == "optimistic":
            out.append(b_bps / 3.0)
        else:
            es = _fin(row.get("exit_spread_byb_bps"))
            s_to = es if es > 0.0 else s_stop
            if to_mode == "pessimistic":
                out.append(-0.5 * a_bps - INCR_TAKER_FEE_BPS - _taker_slip(s_to, model))
            else:
                m60 = _fin(row.get("mo_60s_bps"))
                out.append(m60 - INCR_TAKER_FEE_BPS - _taker_slip(s_to, model))
    return out


def closed_form_breakeven(w_bps: float, loss_eff_bps: float, p_to: float = 0.0, v_to_bps: float = 0.0) -> dict[str, float]:
    """Compute closed-form breakeven upward hit probabilities (total and conditional on hit)."""
    denom = w_bps + loss_eff_bps
    if not (math.isfinite(denom) and denom > 0.0):
        return {"p_star_total": 0.0, "p_star_cond_hit": 0.0}
    p_cond = max(0.0, min(1.0, loss_eff_bps / denom))
    p_tot = max(0.0, min(1.0, ((1.0 - p_to) * loss_eff_bps - p_to * v_to_bps) / denom))
    return {"p_star_total": _r(p_tot), "p_star_cond_hit": _r(p_cond)}


def evaluate_cell(rows: list[dict[str, Any]], cell_name: str, sym_med: dict[str, float], glob_med: float) -> dict[str, Any]:
    """Evaluate hit rates, timing, E0/E1/E2 DeltaEV & tier USD, breakevens, and timeout sensitivity."""
    if cell_name not in _CELL_SPECS:
        raise ValueError(f"Unknown BG-04 cell_name: {cell_name!r}")
    is_a, hit_col, ms_col, up_tag, fail_tag, a_bps, w_bps = _CELL_SPECS[cell_name]

    n = len(rows)
    up_ms, fail_ms, fail_idx, to_idx, mo60_on_to = [], [], [], [], []
    for idx, row in enumerate(rows):
        hit = row[hit_col]
        if hit == up_tag:
            up_ms.append(_fin(row.get(ms_col)))
        elif hit == fail_tag:
            fail_ms.append(_fin(row.get(ms_col)))
            fail_idx.append(idx)
        else:
            to_idx.append(idx)
            m60 = row.get("mo_60s_bps")
            if m60 is not None and not isinstance(m60, bool) and math.isfinite(float(m60)):
                mo60_on_to.append(float(m60))

    n_up, n_fail, n_to = len(up_ms), len(fail_idx), len(to_idx)
    p_to_raw = (n_to / n) if n > 0 else 0.0
    models: dict[str, dict[str, float]] = {}
    for m in _MODELS:
        series = cell_delta_r_series(rows, cell_name, sym_med, glob_med, model=m, to_mode="measured")
        fail_losses = [-series[i] for i in fail_idx]
        if fail_losses:
            avg_loss = _mean(fail_losses)
        elif n > 0:
            avg_loss = _mean([
                (_fin(r.get("actual_gross_bps")) if is_a else a_bps)
                + INCR_TAKER_FEE_BPS + _taker_slip(trade_spread_bps(r, sym_med, glob_med), m)
                for r in rows
            ])
        else:
            avg_loss = 0.0
        avg_to = _mean([series[i] for i in to_idx])
        be = closed_form_breakeven(w_bps, avg_loss, p_to_raw, avg_to)
        tot_bps = sum(series)
        models[m] = {
            "delta_ev_bps": _r(tot_bps / n if n > 0 else 0.0),
            "delta_usd_t100": _r(tot_bps * 1e-4 * TIER_CLIP_USD["Tier100"]),
            "delta_usd_t200": _r(tot_bps * 1e-4 * TIER_CLIP_USD["Tier200"]),
            "delta_usd_t1000": _r(tot_bps * 1e-4 * TIER_CLIP_USD["Tier1000"]),
            "delta_usd_t2000": _r(tot_bps * 1e-4 * TIER_CLIP_USD["Tier2000"]),
            "p_star_total": be["p_star_total"], "p_star_cond_hit": be["p_star_cond_hit"],
            "avg_loss_eff_bps": _r(avg_loss), "avg_to_bps": _r(avg_to),
        }

    to_sens = {
        "measured_e1": models["E1"]["delta_ev_bps"],
        "pessimistic_e1": _r(_mean(cell_delta_r_series(rows, cell_name, sym_med, glob_med, "E1", "pessimistic"))),
        "neutral_e1": _r(_mean(cell_delta_r_series(rows, cell_name, sym_med, glob_med, "E1", "neutral"))),
        "optimistic_e1": _r(_mean(cell_delta_r_series(rows, cell_name, sym_med, glob_med, "E1", "optimistic"))),
        "measured_e0": models["E0"]["delta_ev_bps"], "measured_e2": models["E2"]["delta_ev_bps"],
    }
    res: dict[str, Any] = {
        "n": n, "n_up": n_up, "n_fail": n_fail, "n_to": n_to,
        "p_up": _r(n_up / n if n > 0 else 0.0), "p_fail": _r(n_fail / n if n > 0 else 0.0), "p_to": _r(p_to_raw),
        "mean_ms_up": _r(_mean(up_ms), 2), "mean_ms_fail": _r(_mean(fail_ms), 2),
        "mean_mo60_on_to_bps": _r(_mean(mo60_on_to)), "measured_mo60_pct": _pct(len(mo60_on_to), n_to),
        "models": models, "timeout_sensitivity": to_sens,
    }
    if is_a:
        m_vals = [
            w_bps if r[hit_col] == "hit_up" else (
                -_fin(r.get("actual_gross_bps")) if r[hit_col] == "hit_entry"
                else _fin(r.get("mo_60s_bps")) - INCR_TAKER_FEE_BPS
            )
            for r in rows
        ]
        res["e0_maker_entry_delta_ev_bps"] = _r(_mean(m_vals))
    return res


def _family_tp_stats(grp: list[dict[str, Any]]) -> dict[str, Any]:
    """Build TP distribution quantiles and BG-03 cause shares for a family slice."""
    n = len(grp)
    sub1s = sum(1 for r in grp if r["is_sub1s"])
    return {
        "n": n,
        "net_bps": quantiles_summary([r["net_bps"] for r in grp]),
        "actual_gross_bps": quantiles_summary([r["actual_gross_bps"] for r in grp]),
        "tp_target_bps": quantiles_summary([r["tp_target_bps"] for r in grp]),
        "exit_overshoot_bps": quantiles_summary([r["exit_overshoot_bps"] for r in grp]),
        "hold_secs": quantiles_summary([r["hold_secs"] for r in grp]),
        "exit_queue_wait_ms": quantiles_summary([float(r["exit_queue_wait_ms"]) for r in grp]),
        "sub1s_count": sub1s,
        "sub1s_pct": _pct(sub1s, n),
        "bg03_causes": {
            "floor_10_pct": _pct(sum(1 for r in grp if r["tp_target_bps"] <= 10.001), n),
            "mid_vol_pct": _pct(sum(1 for r in grp if 10.001 < r["tp_target_bps"] < 15.999), n),
            "clamped_16_pct": _pct(sum(1 for r in grp if r["tp_clamped_16"] == 1), n),
            "overshoot_gt_1bp_pct": _pct(sum(1 for r in grp if r["exit_overshoot_bps"] > 1.0), n),
            "overshoot_gt_2bp_pct": _pct(sum(1 for r in grp if r["exit_overshoot_bps"] > 2.0), n),
            "mean_tick_bps": _r(_mean([r["tick_bps"] for r in grp])),
        },
    }


def _tier_tp_stats(grp: list[dict[str, Any]]) -> dict[str, Any]:
    """Build per-tier TP summary statistics over all_tp_trades."""
    n = len(grp)
    net_q = quantiles_summary([r["net_bps"] for r in grp])
    return {
        "n": n, "mean_net_bps": net_q["mean"], "p50_net_bps": net_q["p50"],
        "mean_tp_target_bps": _r(_mean([r["tp_target_bps"] for r in grp])),
        "clamped_16_pct": _pct(sum(1 for r in grp if r["tp_clamped_16"] == 1), n),
        "p50_hold_secs": quantiles_summary([r["hold_secs"] for r in grp])["p50"],
        "sub1s_pct": _pct(sum(1 for r in grp if r["is_sub1s"]), n),
        "p50_exit_queue_wait_ms": quantiles_summary([float(r["exit_queue_wait_ms"]) for r in grp])["p50"],
    }


def _symbol_tp_stats(grp: list[dict[str, Any]]) -> dict[str, Any]:
    """Build per-symbol TP summary statistics over deduplicated physical trades."""
    n = len(grp)
    return {
        "n": n, "mean_net_bps": _r(_mean([r["net_bps"] for r in grp])),
        "mean_gross_bps": _r(_mean([r["actual_gross_bps"] for r in grp])),
        "mean_tp_target_bps": _r(_mean([r["tp_target_bps"] for r in grp])),
        "mean_overshoot_bps": _r(_mean([r["exit_overshoot_bps"] for r in grp])),
        "clamped_16_pct": _pct(sum(1 for r in grp if r["tp_clamped_16"] == 1), n),
        "p50_hold_secs": quantiles_summary([r["hold_secs"] for r in grp])["p50"],
        "sub1s_count": sum(1 for r in grp if r["is_sub1s"]),
        "mean_tick_bps": _r(_mean([r["tick_bps"] for r in grp])),
    }


def _eval_view(rows: list[dict[str, Any]], sym_med: dict[str, float], glob_med: float) -> dict[str, Any]:
    """Evaluate all Matrix A and Matrix B cells for a single cohort view."""
    return {
        "n": len(rows),
        "matrix_a": {name: evaluate_cell(rows, name, sym_med, glob_med) for name, *_ in MATRIX_A_SPECS},
        "matrix_b": {name: evaluate_cell(rows, name, sym_med, glob_med) for name, *_ in MATRIX_B_SPECS},
    }


def run_mod_a(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Module A: BG-03 TP distribution breakdown and unconditional BG-04 BBO matrix audit."""
    all_tp = dataset["all_tp_trades"]
    dedup = dataset["dedup_physical"]
    dedup_1s = dataset["dedup_physical_1s"]
    fam_canon = dataset["family_canonical"]
    sym_med = dataset["symbol_median_stop10_spread"]
    glob_med = _fin(dataset["global_median_stop10_spread"])

    by_family = {fam: _family_tp_stats([r for r in all_tp if r["family"] == fam]) for fam in _FAMILIES}
    by_family["ALL_TP"] = _family_tp_stats(all_tp)
    by_tier = {tier: _tier_tp_stats([r for r in all_tp if r["tier"] == tier]) for tier in TIERS}

    sym_groups: dict[str, list[dict[str, Any]]] = {}
    for row in dedup:
        sym_groups.setdefault(row["symbol"], []).append(row)
    by_symbol = {sym: _symbol_tp_stats(sym_groups[sym]) for sym in sorted(sym_groups)}

    views: dict[str, Any] = {"DEDUP_PHYSICAL": _eval_view(dedup, sym_med, glob_med)}
    for arm in CANONICAL_ARMS:
        views[arm] = _eval_view(fam_canon.get(arm, []), sym_med, glob_med)
    views["DEDUP_PHYSICAL_1S"] = _eval_view(dedup_1s, sym_med, glob_med)

    return {
        "tp_distribution": {"by_family": by_family, "by_tier": by_tier, "by_symbol": by_symbol},
        "unconditional_views": views,
    }
