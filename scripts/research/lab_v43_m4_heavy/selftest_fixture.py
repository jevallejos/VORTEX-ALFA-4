"""Deterministic offline fixture builder for --self-test and unit tests."""

from __future__ import annotations

import math
import sys
from typing import Any

from . import EXTRA_6, FAMOUS_HEAVY_15, M3_11, ORACLE_SYMBOL

sys.dont_write_bytecode = True


def make_pair_records(
    symbol: str,
    *,
    base: str | None = None,
    byb_status: str = "Trading",
    byb_contract: str = "LinearPerpetual",
    byb_quote: str = "USDT",
    byb_settle: str = "USDT",
    byb_delivery: str = "0",
    byb_prelisting: bool = False,
    bin_status: str = "TRADING",
    bin_contract: str = "PERPETUAL",
    bin_quote: str = "USDT",
    bin_margin: str = "USDT",
    mark_px: float = 10.0,
    tick_byb: float = 0.001,
    tick_bin: float = 0.001,
    qty_step_byb: float = 0.1,
    qty_step_bin: float = 0.1,
    min_notional_byb: float = 5.0,
    min_notional_bin: float = 5.0,
    vol24h_bin: float = 150_000_000.0,
    vol24h_byb: float = 60_000_000.0,
    spread_bin_bps: float = 1.0,
    spread_byb_bps: float = 1.0,
    funding_rate: float = 0.0001,
    funding_interval_hour: float | None = 8.0,
    funding_interval_min: int = 480,
) -> dict[str, dict[str, Any]]:
    """Build synthetic Bybit + Binance instrument, ticker, and BBO records."""
    b_coin = base or symbol.replace("USDT", "")
    half_b = 0.5 * (spread_bin_bps / 10_000.0) * mark_px
    half_y = 0.5 * (spread_byb_bps / 10_000.0) * mark_px
    byb_tick: dict[str, Any] = {
        "symbol": symbol,
        "markPrice": f"{mark_px:.10f}",
        "lastPrice": f"{mark_px:.10f}",
        "turnover24h": f"{vol24h_byb:.2f}",
        "bid1Price": f"{mark_px - half_y:.10f}",
        "ask1Price": f"{mark_px + half_y:.10f}",
        "fundingRate": f"{funding_rate:.8f}",
    }
    if funding_interval_hour is not None:
        byb_tick["fundingIntervalHour"] = str(funding_interval_hour)
    return {
        "byb_inst": {
            "symbol": symbol,
            "baseCoin": b_coin,
            "quoteCoin": byb_quote,
            "settleCoin": byb_settle,
            "contractType": byb_contract,
            "status": byb_status,
            "deliveryTime": byb_delivery,
            "isPreListing": byb_prelisting,
            "fundingInterval": funding_interval_min,
            "priceFilter": {"tickSize": f"{tick_byb:.10f}"},
            "lotSizeFilter": {
                "qtyStep": f"{qty_step_byb:.10f}",
                "minOrderQty": f"{qty_step_byb:.10f}",
                "minNotionalValue": f"{min_notional_byb:.4f}",
            },
        },
        "byb_tick": byb_tick,
        "bin_inst": {
            "symbol": symbol,
            "baseAsset": b_coin,
            "quoteAsset": bin_quote,
            "marginAsset": bin_margin,
            "contractType": bin_contract,
            "status": bin_status,
            "filters": [
                {"filterType": "PRICE_FILTER", "tickSize": f"{tick_bin:.10f}"},
                {"filterType": "LOT_SIZE", "stepSize": f"{qty_step_bin:.10f}"},
                {"filterType": "MIN_NOTIONAL", "notional": f"{min_notional_bin:.4f}"},
            ],
        },
        "bin_24h": {"symbol": symbol, "quoteVolume": f"{vol24h_bin:.2f}", "lastPrice": f"{mark_px:.10f}"},
        "bin_bbo": {
            "symbol": symbol,
            "bidPrice": f"{mark_px - half_b:.10f}",
            "askPrice": f"{mark_px + half_b:.10f}",
        },
    }


def make_orderbook_rounds(
    *,
    mid: float = 10.0,
    l1_usd: float = 3_000.0,
    l5_total_usd: float = 25_000.0,
    rounds: int = 5,
) -> list[dict[str, Any]]:
    """Build deterministic Bybit L50 orderbook rounds with specified L1 and L5 USD depth."""
    other_usd = max(100.0, (l5_total_usd - l1_usd) / 4.0)
    out: list[dict[str, Any]] = []
    for r in range(rounds):
        mult = 1.0 + (r - rounds // 2) * 0.05
        bids = [[f"{mid * (1.0 - 0.0001 * (i + 1)):.6f}", f"{((l1_usd if i == 0 else other_usd) * mult) / mid:.6f}"] for i in range(6)]
        asks = [[f"{mid * (1.0 + 0.0001 * (i + 1)):.6f}", f"{((l1_usd if i == 0 else other_usd) * mult) / mid:.6f}"] for i in range(6)]
        out.append({"b": bids, "a": asks})
    return out


def make_klines_bybit(
    *,
    n_bars: int = 168,
    base_px: float = 10.0,
    ret_amp: float = 0.004,
    phase: int = 0,
    freq: int = 1,
    reverse_order: bool = True,
    spike_pct: float = 0.0,
) -> list[list[str]]:
    """Build synthetic 1h OHLC klines in Bybit reverse-chronological format."""
    rows: list[list[str]] = []
    px = base_px
    t0 = 1_790_000_000_000
    for i in range(n_bars):
        o = px
        step = ret_amp * math.sin((i + phase) * 0.45 * freq + 0.2 * phase)
        if spike_pct > 0.0 and 120 <= i < 126:
            step += math.log(1.0 + spike_pct / 100.0) / 6.0
        c = o * math.exp(step)
        wick = abs(step) * 0.4 + ret_amp * 0.5
        h = max(o, c) * math.exp(wick)
        l = min(o, c) * math.exp(-wick)
        rows.append([str(t0 + i * 3_600_000), f"{o:.6f}", f"{h:.6f}", f"{l:.6f}", f"{c:.6f}", "10000", "100000"])
        px = c
    if reverse_order:
        rows.reverse()
    return rows


def build_selftest_fixture() -> dict[str, Any]:
    """Construct complete offline fixture exercising all 8 gates and GO verdict."""
    records: list[dict[str, Any]] = [
        make_pair_records(ORACLE_SYMBOL, mark_px=60000.0, tick_byb=0.1, tick_bin=0.1, qty_step_byb=0.001, qty_step_bin=0.001),
        make_pair_records("USDCUSDT", base="USDC", mark_px=1.0, tick_byb=0.0001, tick_bin=0.0001),
        make_pair_records("FDUSDUSDT", base="FDUSD", mark_px=1.0, tick_byb=0.0001, tick_bin=0.0001),
        make_pair_records("ZECUSDT", mark_px=400.0, tick_byb=0.05, tick_bin=0.05, qty_step_byb=0.1, qty_step_bin=0.01),
        make_pair_records("IOTXUSDT", mark_px=0.05, tick_byb=0.00001, tick_bin=0.00001, funding_interval_hour=1.0, funding_interval_min=60),
    ]
    ob_map: dict[str, list[dict[str, Any]]] = {}
    kl_map: dict[str, list[list[str]]] = {
        ORACLE_SYMBOL: make_klines_bybit(base_px=60000.0, ret_amp=0.003, phase=0, freq=1),
    }

    for idx, sym in enumerate(M3_11):
        records.append(make_pair_records(sym, mark_px=10.0, tick_byb=0.001, tick_bin=0.001, vol24h_bin=250e6, vol24h_byb=90e6))
        ob_map[sym] = make_orderbook_rounds(l5_total_usd=50_000.0 - idx * 2_000.0)
        kl_map[sym] = make_klines_bybit(ret_amp=0.004, phase=idx, freq=1)

    records.append(make_pair_records("PENDLEUSDT", mark_px=2.0, tick_byb=0.0002, tick_bin=0.0002))
    ob_map["PENDLEUSDT"] = make_orderbook_rounds(l1_usd=120.0, l5_total_usd=400.0)
    kl_map["PENDLEUSDT"] = make_klines_bybit(ret_amp=0.005, phase=3, freq=1)

    for idx, sym in enumerate(EXTRA_6):
        l5 = 65_000.0 if sym == "1000PEPEUSDT" else (6_000.0 if sym == "STRKUSDT" else 900.0)
        amp = 0.004 if sym != "EDENUSDT" else 0.011
        spk = 18.0 if sym in ("1000PEPEUSDT", "EDENUSDT") else 0.0
        records.append(make_pair_records(sym, mark_px=2.0, tick_byb=0.0002, tick_bin=0.0002))
        ob_map[sym] = make_orderbook_rounds(l1_usd=200.0, l5_total_usd=l5)
        kl_map[sym] = make_klines_bybit(ret_amp=amp, phase=20 + idx, freq=1, spike_pct=spk)

    for idx, sym in enumerate(FAMOUS_HEAVY_15):
        if sym == "ETHUSDT":
            rec = make_pair_records(sym, mark_px=2000.0, tick_byb=0.01, tick_bin=0.01, qty_step_byb=0.01, qty_step_bin=0.001, min_notional_bin=20.0)
        elif sym in ("BNBUSDT", "LTCUSDT", "BCHUSDT"):
            rec = make_pair_records(sym, mark_px=500.0, tick_byb=0.01, tick_bin=0.01, qty_step_byb=0.01, qty_step_bin=0.01, min_notional_bin=20.0)
        else:
            rec = make_pair_records(sym, mark_px=5.0, tick_byb=0.0005, tick_bin=0.0005, vol24h_byb=15_000_000.0)
        records.append(rec)
        ob_map[sym] = make_orderbook_rounds(l5_total_usd=120_000.0)
        kl_map[sym] = make_klines_bybit(ret_amp=0.0015, phase=40 + idx, freq=1)

    for idx in range(7):
        sym = f"HEAVY{idx + 1}USDT"
        records.append(make_pair_records(sym, mark_px=10.0, tick_byb=0.001, tick_bin=0.001, vol24h_bin=300e6, vol24h_byb=100e6 - idx * 5e6))
        ob_map[sym] = make_orderbook_rounds(l5_total_usd=80_000.0 - idx * 8_000.0)
        kl_map[sym] = make_klines_bybit(ret_amp=0.004, phase=100 + idx * 7, freq=idx + 2)

    return {
        "snapshots": {
            "bybit_instruments": [r["byb_inst"] for r in records],
            "bybit_tickers": [r["byb_tick"] for r in records],
            "binance_exchange_info": {"symbols": [r["bin_inst"] for r in records]},
            "binance_ticker_24hr": [r["bin_24h"] for r in records],
            "binance_book_ticker": [r["bin_bbo"] for r in records],
        },
        "orderbook_rounds_map": ob_map,
        "klines_map": kl_map,
    }
