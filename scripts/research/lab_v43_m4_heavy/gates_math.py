"""Pure-stdlib G1..G7 gate evaluator and L5 depth metrics (re-exports G8 & geometry)."""

from __future__ import annotations

import math
import statistics
import sys
from typing import Any

from . import (
    DEEP_L5_USD, EXTRA_6, FAMOUS_HEAVY_15, HIVOL_12, L5_MIN_VALID_ROUNDS, M3_11,
    MAX_ABS_FUNDING_BPS, MAX_NOTIONAL_AND_STEP_USD, MAX_SPREAD_BIN_FLOOR_BPS,
    MAX_SPREAD_BIN_HARD_CAP_BPS, MAX_SPREAD_BYB_BPS, MAX_TICK_BPS, MIN_BIN_VOL24H_USDT,
    MIN_BYB_VOL24H_USDT, MIN_FUNDING_INTERVAL_HOURS, MIN_MED_L5_USD, MIN_TICK_BPS,
    ORACLE_SYMBOL, SPREAD_BIN_TICK_MULT, STABLECOIN_BASES, STABLECOIN_BASE_RE,
    STANDARD_12, STRICT_MAJOR_TICK_BPS, T2000_CLIP_USD, THIN_5,
)
from .g8_geometry import (
    aligned_corr_and_ols, classify_verdict, compute_portfolio_geometry,
    effective_rank_neff_eigen, evaluate_g8, garman_klass_var_bar,
    jacobi_eigenvalues_symmetric, parse_klines_1h_metrics,
)

__all__ = [
    "MIN_BIN_VOL24H_SOFT_USDT", "MIN_BYB_VOL24H_SOFT_USDT", "VALID_SCAN_MODES",
    "aligned_corr_and_ols", "classify_verdict", "compute_l5_metrics",
    "compute_portfolio_geometry", "diagnostic_tags", "effective_rank_neff_eigen",
    "evaluate_fast_gates", "evaluate_g8", "extract_binance_filters",
    "garman_klass_var_bar", "is_binance_eligible_inst", "is_bybit_eligible_inst",
    "is_stablecoin_base", "jacobi_eigenvalues_symmetric", "parse_klines_1h_metrics",
    "spread_bps",
]

sys.dont_write_bytecode = True

MIN_BIN_VOL24H_SOFT_USDT = 25_000_000.0
MIN_BYB_VOL24H_SOFT_USDT = 10_000_000.0
VALID_SCAN_MODES = ("legacy-dual", "m5-heavy-bybit")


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


def is_stablecoin_base(base: str) -> bool:
    """Return True if base asset is a known stablecoin or matches stablecoin regex."""
    b = base.strip().upper()
    return bool(b) and (b in STABLECOIN_BASES or bool(STABLECOIN_BASE_RE.match(b)))


def is_bybit_eligible_inst(inst: dict[str, Any]) -> bool:
    """Check Bybit Linear Perpetual USDT Trading status."""
    delivery = str(inst.get("deliveryTime") or "0").strip()
    return (
        inst.get("status") == "Trading"
        and inst.get("contractType") == "LinearPerpetual"
        and inst.get("quoteCoin") == "USDT"
        and inst.get("settleCoin") == "USDT"
        and not bool(inst.get("isPreListing"))
        and delivery in ("0", "")
    )


def is_binance_eligible_inst(inst: dict[str, Any]) -> bool:
    """Check Binance USDT-M Perpetual TRADING status."""
    return (
        inst.get("status") == "TRADING"
        and inst.get("contractType") == "PERPETUAL"
        and inst.get("quoteAsset") == "USDT"
        and inst.get("marginAsset") == "USDT"
    )


def extract_binance_filters(inst: dict[str, Any] | None) -> tuple[float | None, float | None, float | None]:
    """Return (tick_size, qty_step, min_notional) from Binance exchangeInfo filters."""
    tick_sz, qty_step, min_not = None, None, None
    for flt in (inst or {}).get("filters") or []:
        ft = flt.get("filterType")
        if ft == "PRICE_FILTER":
            tick_sz = _f(flt.get("tickSize"))
        elif ft == "LOT_SIZE":
            qty_step = _f(flt.get("stepSize"))
        elif ft == "MIN_NOTIONAL":
            min_not = _f(flt.get("notional"))
            if min_not is None:
                min_not = _f(flt.get("minNotional"))
    return tick_sz, qty_step, min_not


def spread_bps(bid: float | None, ask: float | None) -> float | None:
    """Compute BBO spread in bps."""
    if bid is None or ask is None or bid <= 0.0 or ask < bid:
        return None
    mid = 0.5 * (bid + ask)
    if mid <= 0.0:
        return None
    val = ((ask - bid) / mid) * 10_000.0
    return val if math.isfinite(val) else None


def diagnostic_tags(symbol: str) -> list[str]:
    """Assign purely descriptive reporting tags (never read by gate rules)."""
    tags = ["ORACLE"] if symbol == ORACLE_SYMBOL else []
    groups = (
        ("M3_11", M3_11), ("STANDARD_12", STANDARD_12), ("EXTRA_6", EXTRA_6),
        ("HIVOL_12", HIVOL_12), ("THIN_5", THIN_5), ("FAMOUS_HEAVY_15", FAMOUS_HEAVY_15),
    )
    tags.extend(name for name, group in groups if symbol in group)
    return tags


def evaluate_fast_gates(
    symbol: str,
    byb_inst: dict[str, Any] | None,
    byb_tick: dict[str, Any] | None,
    bin_inst: dict[str, Any] | None,
    bin_24h: dict[str, Any] | None,
    bin_bbo: dict[str, Any] | None,
    *,
    mode: str = "legacy-dual",
) -> dict[str, Any]:
    """Evaluate physical gates G1, G2, G3, G4, G5, and G7 on snapshot data."""
    if mode not in VALID_SCAN_MODES:
        raise ValueError(f"Unsupported scan mode {mode!r}; expected one of {VALID_SCAN_MODES}")
    fails: list[str] = []
    if symbol == ORACLE_SYMBOL:
        fails.append("g1_oracle_symbol_excluded")
    if byb_inst is None or not is_bybit_eligible_inst(byb_inst):
        fails.append("g1_bybit_not_trading_linear_usdt_perp")
    if bin_inst is None or not is_binance_eligible_inst(bin_inst):
        fails.append("g1_binance_not_trading_usdt_perp")
    base_byb = str((byb_inst or {}).get("baseCoin") or "")
    base_bin = str((bin_inst or {}).get("baseAsset") or "")
    if is_stablecoin_base(base_byb) or is_stablecoin_base(base_bin):
        fails.append("g1_stablecoin_excluded")
    g1_ok = len(fails) == 0

    vol_bin = _f((bin_24h or {}).get("quoteVolume"))
    vol_byb = _f((byb_tick or {}).get("turnover24h"))
    g2_bin_ok = vol_bin is not None and vol_bin >= MIN_BIN_VOL24H_USDT
    g2_byb_ok = vol_byb is not None and vol_byb >= MIN_BYB_VOL24H_USDT
    if not g2_bin_ok:
        fails.append("g2_vol24h_bin_lt_50m")
    if not g2_byb_ok:
        fails.append("g2_vol24h_byb_lt_20m")
    g2_ok = g2_bin_ok and g2_byb_ok
    g2_soft_ok = bool(
        vol_bin is not None and vol_bin >= MIN_BIN_VOL24H_SOFT_USDT
        and vol_byb is not None and vol_byb >= MIN_BYB_VOL24H_SOFT_USDT
    )
    g2_soft_only = bool(g2_soft_ok and not g2_ok)

    lot_byb = (byb_inst or {}).get("lotSizeFilter") or {}
    pf_byb = (byb_inst or {}).get("priceFilter") or {}
    mn_byb = _f(lot_byb.get("minNotionalValue"))
    qs_byb = _f(lot_byb.get("qtyStep"))
    tick_byb = _f(pf_byb.get("tickSize"))
    tick_bin, qs_bin, mn_bin = extract_binance_filters(bin_inst)

    bid_y, ask_y = _f((byb_tick or {}).get("bid1Price")), _f((byb_tick or {}).get("ask1Price"))
    mark_y = _f((byb_tick or {}).get("markPrice")) or _f((byb_tick or {}).get("lastPrice"))
    mid_y = (0.5 * (bid_y + ask_y)) if (bid_y and ask_y and bid_y > 0.0 and ask_y >= bid_y) else mark_y

    bid_b, ask_b = _f((bin_bbo or {}).get("bidPrice")), _f((bin_bbo or {}).get("askPrice"))
    last_b = _f((bin_24h or {}).get("lastPrice"))
    mid_b = (0.5 * (bid_b + ask_b)) if (bid_b and ask_b and bid_b > 0.0 and ask_b >= bid_b) else last_b

    qs_usd_byb = (qs_byb * mid_y) if (qs_byb and qs_byb > 0.0 and mid_y and mid_y > 0.0) else None
    qs_usd_bin = (qs_bin * mid_b) if (qs_bin and qs_bin > 0.0 and mid_b and mid_b > 0.0) else None
    mn_byb_ok = mn_byb is not None and 0.0 < mn_byb <= MAX_NOTIONAL_AND_STEP_USD
    mn_bin_ok = mn_bin is not None and 0.0 < mn_bin <= MAX_NOTIONAL_AND_STEP_USD
    qs_byb_ok = qs_usd_byb is not None and 0.0 < qs_usd_byb <= MAX_NOTIONAL_AND_STEP_USD
    qs_bin_ok = qs_usd_bin is not None and 0.0 < qs_usd_bin <= MAX_NOTIONAL_AND_STEP_USD
    g3_byb_ok = mn_byb_ok and qs_byb_ok
    g3_dual_ok = g3_byb_ok and mn_bin_ok and qs_bin_ok
    if not mn_byb_ok:
        fails.append("g3_min_notional_byb_gt_5.50")
    if mode == "legacy-dual" and not mn_bin_ok:
        fails.append("g3_min_notional_bin_gt_5.50")
    if not qs_byb_ok:
        fails.append("g3_qty_step_byb_usd_gt_5.50")
    if mode == "legacy-dual" and not qs_bin_ok:
        fails.append("g3_qty_step_bin_usd_gt_5.50")
    g3_ok = g3_dual_ok if mode == "legacy-dual" else g3_byb_ok

    ref_y = mark_y or mid_y
    tick_bps_byb = (tick_byb / ref_y) * 10_000.0 if (tick_byb and tick_byb > 0.0 and ref_y and ref_y > 0.0) else None
    tick_bps_bin = (tick_bin / mid_b) * 10_000.0 if (tick_bin and tick_bin > 0.0 and mid_b and mid_b > 0.0) else None
    eff_cap_bin = (
        min(MAX_SPREAD_BIN_HARD_CAP_BPS, max(MAX_SPREAD_BIN_FLOOR_BPS, SPREAD_BIN_TICK_MULT * tick_bps_bin))
        if tick_bps_bin is not None
        else None
    )
    sp_byb, sp_bin = spread_bps(bid_y, ask_y), spread_bps(bid_b, ask_b)
    sp_byb_ok = sp_byb is not None and sp_byb <= MAX_SPREAD_BYB_BPS
    sp_bin_ok = sp_bin is not None and eff_cap_bin is not None and sp_bin <= eff_cap_bin
    if not sp_byb_ok:
        fails.append("g4_spread_byb_gt_4.0bps")
    if not sp_bin_ok:
        fails.append("g4_spread_bin_gt_eff_cap")
    g4_ok = sp_byb_ok and sp_bin_ok

    t_byb_ok = tick_bps_byb is not None and MIN_TICK_BPS <= tick_bps_byb <= MAX_TICK_BPS
    if not t_byb_ok:
        fails.append("g5_tick_bps_byb_outside_0.5_4.0")
    if mode == "legacy-dual":
        t_bin_ok = tick_bps_bin is not None and MIN_TICK_BPS <= tick_bps_bin <= MAX_TICK_BPS
        if not t_bin_ok:
            fails.append("g5_tick_bps_bin_outside_0.5_4.0")
    else:
        t_bin_ok = tick_bps_bin is not None and 0.0 < tick_bps_bin <= MAX_TICK_BPS
        if not t_bin_ok:
            fails.append("g5_tick_bps_bin_oracle_gt_4.0")
    g5_ok = t_byb_ok and t_bin_ok
    g5_strict_major_2bp = bool(g5_ok and tick_bps_byb <= STRICT_MAJOR_TICK_BPS and tick_bps_bin <= STRICT_MAJOR_TICK_BPS)

    fr_raw = _f((byb_tick or {}).get("fundingRate"))
    fr_bps = fr_raw * 10_000.0 if fr_raw is not None else None
    fi_hr = _f((byb_tick or {}).get("fundingIntervalHour"))
    if fi_hr is None:
        fi_min = _f((byb_inst or {}).get("fundingInterval"))
        if fi_min is not None and fi_min > 0.0:
            fi_hr = fi_min / 60.0
    fr_ok = fr_bps is not None and abs(fr_bps) <= MAX_ABS_FUNDING_BPS
    fi_ok = fi_hr is not None and fi_hr >= MIN_FUNDING_INTERVAL_HOURS
    if not fr_ok:
        fails.append("g7_abs_funding_gt_10bps")
    if not fi_ok:
        fails.append("g7_funding_interval_lt_4h")
    g7_ok = fr_ok and fi_ok

    return {
        "symbol": symbol,
        "present_bybit": byb_inst is not None,
        "present_binance": bin_inst is not None,
        "diagnostic_tags": diagnostic_tags(symbol),
        "g1_pass": g1_ok,
        "g2_pass": g2_ok,
        "g2_soft_pass": g2_soft_ok,
        "g2_soft_only": g2_soft_only,
        "g3_pass": g3_ok,
        "g3_bybit_only_ok": g3_byb_ok,
        "g3_dual_ok": g3_dual_ok,
        "g4_pass": g4_ok,
        "g5_pass": g5_ok,
        "g5_bybit_only_ok": t_byb_ok,
        "g5_strict_major_2bp": g5_strict_major_2bp,
        "g6_pass": None,
        "g7_pass": g7_ok,
        "g8_pass": None,
        "passed_g1_to_g5": g1_ok and g2_ok and g3_ok and g4_ok and g5_ok,
        "passed_fast_g1_g5_g7": g1_ok and g2_ok and g3_ok and g4_ok and g5_ok and g7_ok,
        "passed_all_8": False,
        "failed_gates": fails,
        "vol24h_bin": _r(vol_bin, 2),
        "vol24h_byb": _r(vol_byb, 2),
        "mid_byb": _r(mid_y, 8),
        "mid_bin": _r(mid_b, 8),
        "min_notional_byb": mn_byb,
        "min_notional_bin": mn_bin,
        "qty_step_usd_byb": _r(qs_usd_byb, 6),
        "qty_step_usd_bin": _r(qs_usd_bin, 6),
        "tick_bps_byb": _r(tick_bps_byb, 6),
        "tick_bps_bin": _r(tick_bps_bin, 6),
        "spread_byb_bps": _r(sp_byb, 6),
        "spread_bin_bps": _r(sp_bin, 6),
        "g4_eff_max_spread_bin_bps": _r(eff_cap_bin, 6),
        "funding_rate_bps": _r(fr_bps, 6),
        "funding_interval_hours": _r(fi_hr, 2),
    }


def _parse_book_side(rows: Any) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for row in rows or []:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            p, q = _f(row[0]), _f(row[1])
            if p and q and p > 0.0 and q > 0.0:
                out.append((p, q))
    return out


def compute_l5_metrics(orderbook_rounds: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Gate 6 real Bybit L5/L1 median depth across sampled rounds."""
    bid_l1s, ask_l1s, min_l1s = [], [], []
    bid_l5s, ask_l5s, min_l5s = [], [], []
    for ob in orderbook_rounds:
        bids, asks = _parse_book_side(ob.get("b")), _parse_book_side(ob.get("a"))
        if not bids or not asks:
            continue
        bids.sort(key=lambda x: -x[0])
        asks.sort(key=lambda x: x[0])
        bl1, al1 = bids[0][0] * bids[0][1], asks[0][0] * asks[0][1]
        bl5 = sum(p * q for p, q in bids[:5])
        al5 = sum(p * q for p, q in asks[:5])
        bid_l1s.append(bl1)
        ask_l1s.append(al1)
        min_l1s.append(min(bl1, al1))
        bid_l5s.append(bl5)
        ask_l5s.append(al5)
        min_l5s.append(min(bl5, al5))

    n_valid = len(min_l5s)
    if n_valid < L5_MIN_VALID_ROUNDS:
        return {
            "l5_rounds_valid": n_valid,
            "g6_pass": False,
            "g6_deep_20k": False,
            "med_min_l1_usd": _r(statistics.median(min_l1s), 2) if min_l1s else None,
            "med_bid_l5_usd": _r(statistics.median(bid_l5s), 2) if bid_l5s else None,
            "med_ask_l5_usd": _r(statistics.median(ask_l5s), 2) if ask_l5s else None,
            "med_min_l5_usd": _r(statistics.median(min_l5s), 2) if min_l5s else None,
            "l5_to_t2000_clip": None,
            "g6_fail_reason": "g6_orderbook_rounds_lt_3",
        }
    med_l5 = float(statistics.median(min_l5s))
    g6_ok = med_l5 >= MIN_MED_L5_USD
    return {
        "l5_rounds_valid": n_valid,
        "g6_pass": g6_ok,
        "g6_deep_20k": med_l5 >= DEEP_L5_USD,
        "med_min_l1_usd": _r(float(statistics.median(min_l1s)), 2),
        "med_bid_l5_usd": _r(float(statistics.median(bid_l5s)), 2),
        "med_ask_l5_usd": _r(float(statistics.median(ask_l5s)), 2),
        "med_min_l5_usd": _r(med_l5, 2),
        "l5_to_t2000_clip": _r(med_l5 / T2000_CLIP_USD, 3),
        "g6_fail_reason": None if g6_ok else "g6_med_min_l5_lt_5000",
    }
