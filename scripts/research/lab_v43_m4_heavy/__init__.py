"""Ex-ante 8-gate physical universe audit constants for LAB_V43_M4_HEAVY_SCAN.

Zero-touch on Rust/Web/Telegram/Deploy; K = 0 (M_cum_research = 413 intact).
No manual symbol blacklists or whitelists are used in G1..G8 gate logic;
named cohorts exist strictly for diagnostic reporting and autopsy grouping.
"""

from __future__ import annotations

import re
import sys

sys.dont_write_bytecode = True

ORACLE_SYMBOL = "BTCUSDT"

M3_11: tuple[str, ...] = (
    "ADAUSDT",
    "AVAXUSDT",
    "DOGEUSDT",
    "DOTUSDT",
    "LINKUSDT",
    "NEARUSDT",
    "SOLUSDT",
    "SUIUSDT",
    "UNIUSDT",
    "XLMUSDT",
    "XRPUSDT",
)

STANDARD_12: tuple[str, ...] = (
    "ADAUSDT",
    "AVAXUSDT",
    "DOGEUSDT",
    "DOTUSDT",
    "LINKUSDT",
    "NEARUSDT",
    "PENDLEUSDT",
    "SOLUSDT",
    "SUIUSDT",
    "UNIUSDT",
    "XLMUSDT",
    "XRPUSDT",
)

EXTRA_6: tuple[str, ...] = (
    "EDENUSDT",
    "ENAUSDT",
    "STRKUSDT",
    "1000PEPEUSDT",
    "AAVEUSDT",
    "ALGOUSDT",
)

HIVOL_12: tuple[str, ...] = (
    "ZETAUSDT",
    "IOTXUSDT",
    "STRKUSDT",
    "RIVERUSDT",
    "EDENUSDT",
    "ALGOUSDT",
    "NMRUSDT",
    "ENAUSDT",
    "1000PEPEUSDT",
    "FILUSDT",
    "UNIUSDT",
    "DOGEUSDT",
)

THIN_5: tuple[str, ...] = (
    "AAVEUSDT",
    "ALGOUSDT",
    "EDENUSDT",
    "ENAUSDT",
    "PENDLEUSDT",
)

FAMOUS_HEAVY_15: tuple[str, ...] = (
    "ETHUSDT",
    "BNBUSDT",
    "LTCUSDT",
    "BCHUSDT",
    "TRXUSDT",
    "ETCUSDT",
    "HBARUSDT",
    "ATOMUSDT",
    "TONUSDT",
    "APTUSDT",
    "ARBUSDT",
    "OPUSDT",
    "ICPUSDT",
    "POLUSDT",
    "VETUSDT",
)

DIAGNOSTIC_AUDIT_SYMBOLS: tuple[str, ...] = tuple(
    sorted(set(STANDARD_12) | set(EXTRA_6) | set(FAMOUS_HEAVY_15))
)

STABLECOIN_BASES: frozenset[str] = frozenset(
    {
        "USDT",
        "USDC",
        "USDE",
        "FDUSD",
        "TUSD",
        "USDP",
        "DAI",
        "BUSD",
        "USDD",
        "PYUSD",
        "USD1",
        "RLUSD",
        "EUR",
        "EURI",
        "AEUR",
        "FRAX",
        "CRVUSD",
        "GHO",
        "LUSD",
        "SUSD",
        "USDS",
        "USTC",
    }
)
STABLECOIN_BASE_RE = re.compile(r"^(?:1000)?(?:DAI[A-Z0-9]*|[A-Z]{0,3}USD[A-Z0-9]{0,2})$")

MIN_BIN_VOL24H_USDT = 50_000_000.0
MIN_BYB_VOL24H_USDT = 20_000_000.0
MAX_NOTIONAL_AND_STEP_USD = 5.50
MAX_SPREAD_BYB_BPS = 4.0
MAX_SPREAD_BIN_FLOOR_BPS = 2.0
MAX_SPREAD_BIN_HARD_CAP_BPS = 4.0
SPREAD_BIN_TICK_MULT = 1.05
MIN_TICK_BPS = 0.50
MAX_TICK_BPS = 4.00
STRICT_MAJOR_TICK_BPS = 2.00

MIN_MED_L5_USD = 5_000.0
DEEP_L5_USD = 20_000.0
T2000_CLIP_USD = 656.25
L5_MIN_VALID_ROUNDS = 3
L5_DEFAULT_ROUNDS = 5
L5_DEFAULT_INTERVAL_S = 10.0
L5_ORDERBOOK_LIMIT = 50

MAX_ABS_FUNDING_BPS = 10.0
MIN_FUNDING_INTERVAL_HOURS = 4.0

KLINE_LIMIT_1H = 168
G8_SIGMA_LOW_MULT = 0.45
G8_SIGMA_HIGH_MULT = 1.50
G8_MAX_ABS_RET_24H_PCT = 15.0

MAX_TRACKED_SYMS = 24
M_CUM_RESEARCH = 413
K_BUDGET_SPENT = 0
