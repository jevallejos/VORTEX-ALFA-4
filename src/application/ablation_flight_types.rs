use serde::{Deserialize, Serialize};

use crate::domain::signals::ablation_types::{ArmId, CapitalTier};
use crate::domain::types::Side;

pub const FLIGHT_RING_SECS: usize = 60;
pub const FLIGHT_DEDUP_WINDOW_NS: i64 = 300_000_000_000;
pub const FLIGHT_MAX_ARMS: usize = 16;
pub const FLIGHT_MAX_TIERS: usize = 10;
pub const FAST_DD_500BP_MAX_SECS: u32 = 600;

/// Compact 1-second market microstructure and volatility snapshot.
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct FlightSample1s {
    pub sec_epoch: i64,
    pub mid_e8: i64,
    pub mark_e8: i64,
    pub bid_l1_e8: i64,
    pub ask_l1_e8: i64,
    pub buy_vol_1s_e8: i64,
    pub sell_vol_1s_e8: i64,
    pub spread_bps: f32,
    pub sigma_60s_bps: f32,
    pub hawkes_rho: f32,
}
const _: () = assert!(std::mem::size_of::<FlightSample1s>() <= 96);

/// Trigger classification that emitted a flight blackbox record.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum FlightTrigger {
    #[serde(rename = "near_liq_10pct")]
    NearLiq10pct,
    #[serde(rename = "isolated_liquidation")]
    IsolatedLiquidation,
    #[serde(rename = "fast_dd_500bp")]
    FastDd500bp,
}

/// Complete forensic snapshot emitted when a near-liquidation, fast-drawdown, or liquidation fires.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct FlightBlackboxRecord {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub tier: CapitalTier,
    #[serde(default)]
    pub trade_id: u64,
    pub symbol: String,
    pub side: Side,
    pub trigger: FlightTrigger,
    pub entry_px_e8: i64,
    pub mark_px_e8: i64,
    pub mae_bps: f64,
    pub dist_liq_pct: f64,
    pub samples: Vec<FlightSample1s>,
}

/// Saturates an `i128` value to `[i64::MIN, i64::MAX]` without overflowing.
#[must_use]
pub const fn clamp_i128_to_i64(v: i128) -> i64 {
    if v > i64::MAX as i128 {
        i64::MAX
    } else if v < i64::MIN as i128 {
        i64::MIN
    } else {
        v as i64
    }
}
