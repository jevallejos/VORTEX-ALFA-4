use serde::{Deserialize, Serialize};

use crate::domain::cycle_flush::CycleFlushTelemetry;
pub use crate::domain::signals::ablation_enums::*;
use crate::domain::types::{Side, SCALE_E8};

pub const VORTEX_ENGINE_VERSION: &str = "v4.3.1";
pub const OPERABLE_SYMBOLS: [&str; 11] = [
    "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT",
    "UNIUSDT", "XLMUSDT", "XRPUSDT",
];
pub const ORACLE_SYMBOL: &str = "BTCUSDT";
pub const MAX_TOTAL_SLOTS: usize = 10;
pub const MAX_LONG_SLOTS: usize = 6;
pub const MAX_SHORT_SLOTS: usize = 6;
pub const LEVERAGE_X: i128 = 5;
pub const CLIP_NUM: i128 = 21;
pub const CLIP_DEN: i128 = 64;
pub const LIQUIDATION_ADVERSE_BPS: f64 = -1944.5;
pub const NEAR_LIQ_10PCT_MAE_BPS: f64 = 944.5;
pub const PRUNE_EMERGENCY_MAE_BPS: f64 = NEAR_LIQ_10PCT_MAE_BPS;
pub fn operable_symbol_index(symbol: &str) -> Option<usize> {
    OPERABLE_SYMBOLS.iter().position(|&s| s == symbol)
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct InstrumentSpecE8 {
    pub symbol: String,
    pub tick_size_e8: i64,
    pub qty_step_e8: i64,
    pub min_order_qty_e8: i64,
    pub min_notional_e8: i128,
    pub funding_interval_mins: u32,
}
impl InstrumentSpecE8 {
    pub fn quantize_qty_floor(&self, raw: i64) -> i64 {
        let (s, m) = (self.qty_step_e8.max(1), self.min_order_qty_e8);
        let q = (raw.max(0) / s) * s;
        q * i64::from(self.qty_step_e8 > 0 && raw >= m && q >= m)
    }
    pub fn quantize_price(&self, raw: i64, up: bool) -> i64 {
        if self.tick_size_e8 <= 0 {
            return raw.max(1);
        }
        let t = i128::from(self.tick_size_e8);
        let ticks = (i128::from(raw) + i128::from(up) * (t - 1)) / t;
        (ticks * t).clamp(t, i128::from(i64::MAX)) as i64
    }
    pub fn notional_e8(price_e8: i64, qty_e8: i64) -> i128 {
        i128::from(price_e8).saturating_mul(i128::from(qty_e8)) / SCALE_E8
    }
    pub fn meets_min_notional(&self, p: i64, q: i64) -> bool {
        p > 0
            && q >= self.min_order_qty_e8.max(1)
            && Self::notional_e8(p, q) >= self.min_notional_e8
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum LiveEvent {
    Spec {
        recv_ns: i64,
        exch_ns: i64,
        symbol: String,
        tick_size_e8: i64,
        qty_step_e8: i64,
        min_order_qty_e8: i64,
        min_notional_e8: i64,
        funding_interval_mins: u32,
    },
    BookL2 {
        recv_ns: i64,
        exch_ns: i64,
        symbol: String,
        bids: Vec<[i64; 2]>,
        asks: Vec<[i64; 2]>,
        #[serde(default, deserialize_with = "de_i128")]
        bid_l5_e8: i128,
        #[serde(default, deserialize_with = "de_i128")]
        ask_l5_e8: i128,
    },
    Trade {
        recv_ns: i64,
        exch_ns: i64,
        symbol: String,
        side: Side,
        price_e8: i64,
        qty_e8: i64,
    },
    FundingTick {
        recv_ns: i64,
        exch_ns: i64,
        symbol: String,
        funding_rate: f64,
        next_funding_ns: i64,
        #[serde(alias = "mark_px_e8")]
        mark_price_e8: i64,
        #[serde(default, alias = "index_px_e8")]
        index_price_e8: i64,
        #[serde(default)]
        is_settlement: bool,
        #[serde(default, deserialize_with = "de_opt_i128")]
        open_interest_e8: Option<i128>,
    },
    OracleBbo {
        recv_ns: i64,
        exch_ns: i64,
        symbol: String,
        bid_e8: i64,
        ask_e8: i64,
        bid_qty_e8: i64,
        ask_qty_e8: i64,
    },
    OracleTrade {
        recv_ns: i64,
        exch_ns: i64,
        symbol: String,
        side: Side,
        price_e8: i64,
        qty_e8: i64,
    },
    #[serde(rename = "feeder_status", alias = "FeederStatus")]
    FeederStatus {
        recv_ns: i64,
        #[serde(default)]
        exch_ns: i64,
        status: String,
        #[serde(default)]
        detail: String,
        #[serde(default)]
        feeder_rss_kib: u64,
    },
}

impl LiveEvent {
    #[must_use]
    pub const fn recv_ns(&self) -> i64 {
        match self {
            Self::Spec { recv_ns, .. }
            | Self::BookL2 { recv_ns, .. }
            | Self::Trade { recv_ns, .. }
            | Self::FundingTick { recv_ns, .. }
            | Self::OracleBbo { recv_ns, .. }
            | Self::OracleTrade { recv_ns, .. }
            | Self::FeederStatus { recv_ns, .. } => *recv_ns,
        }
    }
    #[must_use]
    pub const fn exch_ns(&self) -> i64 {
        match self {
            Self::Spec { exch_ns, .. }
            | Self::BookL2 { exch_ns, .. }
            | Self::Trade { exch_ns, .. }
            | Self::FundingTick { exch_ns, .. }
            | Self::OracleBbo { exch_ns, .. }
            | Self::OracleTrade { exch_ns, .. } => *exch_ns,
            Self::FeederStatus {
                recv_ns: r,
                exch_ns: e,
                ..
            } => [*r, *e][(*e > 0) as usize],
        }
    }
    #[must_use]
    pub fn symbol(&self) -> &str {
        match self {
            Self::Spec { symbol, .. }
            | Self::BookL2 { symbol, .. }
            | Self::Trade { symbol, .. }
            | Self::FundingTick { symbol, .. }
            | Self::OracleBbo { symbol, .. }
            | Self::OracleTrade { symbol, .. } => symbol.as_str(),
            Self::FeederStatus { .. } => "",
        }
    }
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct EntrySignal {
    pub symbol: String,
    pub side: Side,
    pub score_3f: f64,
    pub ofi_l1: f64,
    pub tfi_5s: f64,
    pub l2_geom: f64,
    pub u_bps: f64,
    pub binance_tfi_5s: f64,
    pub eta_t: f64,
    pub deta_dt: f64,
    pub r_signed: f64,
    pub spread_bps: f64,
    pub sigma_60s_bps: f64,
    pub u_btc_10s_bps: f64,
    pub tfi_btc_5s: f64,
    pub bid_e8: i64,
    pub ask_e8: i64,
    pub bid_qty_e8: i64,
    pub ask_qty_e8: i64,
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ArmMetricsSnapshot {
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub wallet_e8: i128,
    pub equity_mtm_e8: i128,
    pub unrealized_pnl_e8: i128,
    pub realized_net_e8: i128,
    pub fees_e8: i128,
    pub funding_e8: i128,
    pub max_abs_drift_e8: i128,
    pub trades_closed: u64,
    pub wins: u64,
    pub losses: u64,
    pub win_rate: f64,
    pub avg_win_usd: f64,
    pub avg_loss_usd: f64,
    pub active_slots: usize,
    pub active_longs: usize,
    pub active_shorts: usize,
    pub resting_entries: usize,
    pub zombies_open: usize,
    pub liquidations_count: u64,
    pub queue_aborts_count: u64,
    pub tranche_collapse_count: u64,
    pub skipped_min_notional_count: u64,
    pub mae_p95_bps: f64,
    pub mae_p99_bps: f64,
    pub hold_median_secs: f64,
    pub hold_p95_secs: f64,
    pub markout_1s_bps: f64,
    pub markout_5s_bps: f64,
    pub markout_15s_bps: f64,
    pub veto_breakdown: VetoCounts,
    #[serde(default)]
    pub manual_reserve_e8: i128,
    #[serde(default)]
    pub manual_reserve_usd: f64,
    #[serde(default)]
    pub manual_win_mod5: u8,
    #[serde(default)]
    pub cycles_completed: u64,
    #[serde(default)]
    pub target_bps: u32,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cycle_flush: Option<CycleFlushTelemetry>,
    #[serde(default)]
    pub cycle_start_w_op_e8: i128,
    #[serde(default)]
    pub cycle_start_w_op_usd: f64,
    #[serde(default)]
    pub cycle_realized_net_e8: i128,
    #[serde(default)]
    pub cycle_realized_net_usd: f64,
    #[serde(default)]
    pub cycle_mtm_pct: f64,
    #[serde(default)]
    pub cycle_trades_closed: u64,
    #[serde(default)]
    pub cycle_win_rate_pct: f64,
    #[serde(default)]
    pub cycle_liquidations: u64,
    #[serde(default)]
    pub cycle_a24_vetoes: u64,
    #[serde(default)]
    pub cycle_dd_vetoes: u64,
    #[serde(default)]
    pub stale_entry_cancels_count: u64,
    #[serde(default)]
    pub post_only_rejects_count: u64,
    #[serde(default)]
    pub cycle_peak_realizable_gain_e8: i128,
    #[serde(default)]
    pub cycle_peak_ts_ns: i64,
    #[serde(default)]
    pub cycle_min_realizable_gain_e8: i128,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cycle_min_ratio_post24h_bps: Option<u32>,
}
