"""Gate 8 Garman-Klass volatility profile and pure-stdlib Jacobi N_eff geometry."""

from __future__ import annotations

import math
import statistics
import sys
from typing import Any

from . import (
    G8_MAX_ABS_RET_24H_PCT,
    G8_SIGMA_HIGH_MULT,
    G8_SIGMA_LOW_MULT,
    KLINE_LIMIT_1H,
    MAX_TRACKED_SYMS,
    ORACLE_SYMBOL,
)

sys.dont_write_bytecode = True


def _f(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _r(val: float | None, digits: int = 6) -> float | None:
    return round(val, digits) if val is not None else None


def garman_klass_var_bar(open_px: float, high_px: float, low_px: float, close_px: float) -> float:
    """Per-bar Garman-Klass variance matching src/domain/volatility.rs."""
    if min(open_px, high_px, low_px, close_px) <= 0.0:
        raise ValueError("OHLC prices must be positive")
    if high_px < max(open_px, close_px) or low_px > min(open_px, close_px):
        raise ValueError("OHLC bounds violated")
    if open_px == high_px == low_px == close_px:
        return 0.0
    hl = math.log(high_px / low_px)
    co = math.log(close_px / open_px)
    coeff = 2.0 * math.log(2.0) - 1.0
    return max(0.0, 0.5 * hl * hl - coeff * co * co)


def parse_klines_1h_metrics(raw_klines: list[list[Any]]) -> dict[str, Any]:
    """Sort Bybit 1h klines ascending by timestamp and compute GK sigma & 24h jump."""
    by_ts: dict[int, tuple[float, float, float, float]] = {}
    for row in raw_klines:
        if not isinstance(row, (list, tuple)) or len(row) < 5:
            continue
        try:
            ts = int(row[0])
        except (TypeError, ValueError):
            continue
        o, h, l, c = _f(row[1]), _f(row[2]), _f(row[3]), _f(row[4])
        if o and h and l and c and min(o, h, l, c) > 0.0:
            by_ts[ts] = (o, max(h, o, c), min(l, o, c), c)
    ordered_ts = sorted(by_ts)[-KLINE_LIMIT_1H:]
    bars = [(ts, *by_ts[ts]) for ts in ordered_ts]
    if len(bars) < 26:
        return {
            "klines_count": len(bars),
            "klines_complete": False,
            "gk_sigma_1h_med_bps": None,
            "std_ret_1h_bps": None,
            "max_abs_ret_24h_7d_pct": None,
            "returns_by_ts": {},
        }
    gk_bps = [math.sqrt(garman_klass_var_bar(o, h, l, c)) * 10_000.0 for _, o, h, l, c in bars]
    rets = {bars[i][0]: math.log(bars[i][4] / bars[i - 1][4]) for i in range(1, len(bars))}
    ret_vals = list(rets.values())
    max_24h = max(abs(bars[i][4] / bars[i - 24][4] - 1.0) * 100.0 for i in range(24, len(bars)))
    return {
        "klines_count": len(bars),
        "klines_complete": len(bars) == KLINE_LIMIT_1H,
        "gk_sigma_1h_med_bps": _r(float(statistics.median(gk_bps)), 4),
        "std_ret_1h_bps": _r(statistics.stdev(ret_vals) * 10_000.0, 4) if len(ret_vals) >= 2 else None,
        "max_abs_ret_24h_7d_pct": _r(float(max_24h), 4),
        "returns_by_ts": rets,
    }


def aligned_corr_and_ols(
    x_by_ts: dict[int, float], y_by_ts: dict[int, float]
) -> tuple[float | None, float | None, float | None]:
    """Compute (pearson_corr, ols_beta_y_on_x, r2) on aligned timestamps."""
    common = sorted(set(x_by_ts) & set(y_by_ts))
    if len(common) < 24:
        return None, None, None
    xs = [x_by_ts[t] for t in common]
    ys = [y_by_ts[t] for t in common]
    mx, my = math.fsum(xs) / len(xs), math.fsum(ys) / len(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    syy = math.fsum((y - my) ** 2 for y in ys)
    sxy = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx <= 1e-18 or syy <= 1e-18:
        return None, None, None
    corr = max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy)))
    return corr, sxy / sxx, corr * corr


def evaluate_g8(
    kline_metrics: dict[str, Any] | None,
    m3_11_med_sigma: float | None,
    btc_returns: dict[int, float],
    m3_returns_map: dict[str, dict[int, float]],
    symbol: str,
) -> dict[str, Any]:
    """Evaluate Gate 8 heavy-coin volatility/shock profile & M3_11 correlation."""
    if not kline_metrics or not kline_metrics.get("returns_by_ts"):
        return {
            "klines_count": 0,
            "gk_sigma_1h_med_bps": None,
            "std_ret_1h_bps": None,
            "max_abs_ret_24h_7d_pct": None,
            "beta_vs_btc_1h": None,
            "r2_vs_btc_1h": None,
            "mean_corr_with_m3_11": None,
            "g8_pass": False,
            "g8_fail_reasons": ["g8_klines_incomplete_168h"],
        }
    rets = kline_metrics["returns_by_ts"]
    _, beta_btc, r2_btc = aligned_corr_and_ols(btc_returns, rets)
    m3_corrs = []
    for m_sym, m_rets in m3_returns_map.items():
        if m_sym == symbol or not m_rets:
            continue
        c, _, _ = aligned_corr_and_ols(m_rets, rets)
        if c is not None:
            m3_corrs.append(c)
    mean_corr_m3 = (math.fsum(m3_corrs) / len(m3_corrs)) if m3_corrs else None
    gk_med = kline_metrics.get("gk_sigma_1h_med_bps")
    max_24h = kline_metrics.get("max_abs_ret_24h_7d_pct")
    reasons: list[str] = []
    if not kline_metrics.get("klines_complete"):
        reasons.append("g8_klines_incomplete_168h")
    if gk_med is None or m3_11_med_sigma is None or m3_11_med_sigma <= 0.0:
        reasons.append("g8_missing_sigma_baseline")
    else:
        if gk_med < G8_SIGMA_LOW_MULT * m3_11_med_sigma:
            reasons.append("g8_gk_sigma_lt_0.45x_m3_med")
        if gk_med > G8_SIGMA_HIGH_MULT * m3_11_med_sigma:
            reasons.append("g8_gk_sigma_gt_1.50x_m3_med")
    if max_24h is None or max_24h >= G8_MAX_ABS_RET_24H_PCT:
        reasons.append("g8_max_24h_ret_ge_15pct")
    return {
        "klines_count": kline_metrics["klines_count"],
        "gk_sigma_1h_med_bps": gk_med,
        "std_ret_1h_bps": kline_metrics.get("std_ret_1h_bps"),
        "max_abs_ret_24h_7d_pct": max_24h,
        "beta_vs_btc_1h": _r(beta_btc, 4),
        "r2_vs_btc_1h": _r(r2_btc, 4),
        "mean_corr_with_m3_11": _r(mean_corr_m3, 4),
        "g8_pass": len(reasons) == 0,
        "g8_fail_reasons": reasons,
    }


def jacobi_eigenvalues_symmetric(
    matrix: list[list[float]], tol: float = 1e-12, max_sweeps: int = 50
) -> list[float]:
    """Pure-stdlib classical Jacobi eigensolver for a real symmetric n x n matrix."""
    n = len(matrix)
    if n == 0:
        return []
    if n == 1:
        val = float(matrix[0][0])
        return [0.0 if abs(val) < 1e-11 else max(0.0, val)]
    a = [[float(v) for v in row] for row in matrix]
    max_rotations = max(2000, max_sweeps * max(1, (n * (n - 1)) // 2))
    for _ in range(max_rotations):
        max_val, p, q = 0.0, 0, 1
        for i in range(n):
            row_i = a[i]
            for j in range(i + 1, n):
                v = abs(row_i[j])
                if v > max_val:
                    max_val, p, q = v, i, j
        if max_val <= tol:
            break
        app, aqq, apq = a[p][p], a[q][q], a[p][q]
        tau = (aqq - app) / (2.0 * apq)
        t = (
            (1.0 / (tau + math.sqrt(1.0 + tau * tau)))
            if tau >= 0.0
            else (-1.0 / (-tau + math.sqrt(1.0 + tau * tau)))
        )
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        a[p][p], a[q][q], a[p][q], a[q][p] = app - t * apq, aqq + t * apq, 0.0, 0.0
        for r in range(n):
            if r != p and r != q:
                arp, arq = a[r][p], a[r][q]
                a[r][p] = a[p][r] = c * arp - s * arq
                a[r][q] = a[q][r] = s * arp + c * arq
    eigs = [max(0.0, a[i][i]) if abs(a[i][i]) < 1e-11 else a[i][i] for i in range(n)]
    eigs.sort(reverse=True)
    return eigs


def effective_rank_neff_eigen(eigenvalues: list[float]) -> float:
    """Compute spectral effective rank exp(-sum p_i ln p_i) matching portfolio_metrics.rs."""
    pos = [lam for lam in eigenvalues if lam > 0.0]
    total = math.fsum(pos)
    if total <= 0.0:
        raise ValueError("Eigenvalues must have positive trace")
    entropy = -math.fsum((lam / total) * math.log(lam / total) for lam in pos)
    return math.exp(entropy)


def compute_portfolio_geometry(
    symbols: list[str], returns_map: dict[str, dict[int, float]]
) -> dict[str, Any]:
    """Compute pairwise mean correlation, N_eff_pairwise, Jacobi N_eff_eigen, and WS union size."""
    syms = list(dict.fromkeys(symbols))
    n = len(syms)
    ws_union = len({ORACLE_SYMBOL} | set(syms))
    missing = [s for s in syms if not returns_map.get(s)]
    base = {
        "n_symbols": n,
        "symbols": syms,
        "missing_symbols": missing,
        "ws_union_with_btc": ws_union,
        "fits_max_tracked_syms_24": ws_union <= MAX_TRACKED_SYMS,
    }
    if n < 2 or missing:
        return {
            **base,
            "common_bars": 0,
            "mean_pairwise_corr": None,
            "n_eff_pairwise": None,
            "n_eff_eigen": None,
            "eigenvalues": [],
        }
    common_ts = sorted(set.intersection(*(set(returns_map[s]) for s in syms)))
    if len(common_ts) < 24:
        return {
            **base,
            "common_bars": len(common_ts),
            "mean_pairwise_corr": None,
            "n_eff_pairwise": None,
            "n_eff_eigen": None,
            "eigenvalues": [],
        }

    mat = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    pair_corrs: list[float] = []
    for i in range(n):
        xi = {t: returns_map[syms[i]][t] for t in common_ts}
        for j in range(i + 1, n):
            yj = {t: returns_map[syms[j]][t] for t in common_ts}
            c, _, _ = aligned_corr_and_ols(xi, yj)
            val = c if c is not None else 0.0
            mat[i][j] = mat[j][i] = val
            pair_corrs.append(val)
    mean_rho = math.fsum(pair_corrs) / len(pair_corrs)
    neff_pair = n / max(1e-12, 1.0 + (n - 1.0) * mean_rho)
    eigs = jacobi_eigenvalues_symmetric(mat)
    neff_eig = effective_rank_neff_eigen(eigs)
    return {
        **base,
        "common_bars": len(common_ts),
        "mean_pairwise_corr": round(mean_rho, 4),
        "n_eff_pairwise": round(neff_pair, 4),
        "n_eff_eigen": round(neff_eig, 4),
        "eigenvalues": [round(v, 5) for v in eigs],
    }


def classify_verdict(n_new_pass: int) -> str:
    """Objective automatic verdict threshold from G1..G8 passing new candidates."""
    if n_new_pass >= 6:
        return "GO_M4_HEAVY_CANDIDATE"
    if n_new_pass >= 3:
        return "PARTIAL_SMALL_POOL"
    return "NO_GO_EXCHANGE_BOTTLENECK"
