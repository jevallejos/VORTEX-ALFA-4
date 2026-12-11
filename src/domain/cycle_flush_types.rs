use serde::{Deserialize, Serialize};

use crate::domain::signals::ablation_types::ExitReason;

pub const NS_PER_SEC: i64 = 1_000_000_000;
pub const NS_PER_MIN: i64 = 60 * NS_PER_SEC;
pub const NS_PER_HOUR: i64 = 3_600 * NS_PER_SEC;
pub const LOCKED_24H_NS: i64 = 24 * NS_PER_HOUR;
pub const THETA_CAP_BPS: i64 = 3_500;
pub const THETA_V1_PLATEAU_BPS: i64 = 1_500;
pub const THETA_V2_START_BPS: i64 = 1_000;
pub const THETA_V3_START_BPS: i64 = 1_000;
pub const THETA_V3_EARLY_BPS: i64 = 800;
/// Divisible by 60 (mins/hr) and `10_000` bps -> zero integer rounding drift in V3 ramp.
pub const THETA_V3_UNIT_PER_BPS: i128 = 600_000;
pub const V3_CLEAN_BOOK_BPS: i64 = 300;
pub const V3_REBOUND_BPS: i64 = 150;
pub const V3_IMPROVE_BPS: i64 = 10;
pub const V3_DISARM_BUFFER_BPS: i64 = 500;
pub const V3_ARMED_TIMEOUT_NS: i64 = 30 * NS_PER_MIN;
pub const V3_MAKER_WINDOW_NS: i64 = 30 * NS_PER_SEC;

#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum CycleFlushVariant {
    V1,
    V2,
    V3,
}

impl CycleFlushVariant {
    /// Canonical string identifier for telemetry and serialization.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::V1 => "V1",
            Self::V2 => "V2",
            Self::V3 => "V3",
        }
    }

    /// Maps each cycle-flush variant to its corresponding domain `ExitReason`.
    #[must_use]
    pub const fn exit_reason(self) -> ExitReason {
        match self {
            Self::V1 => ExitReason::CycleFlushV1,
            Self::V2 => ExitReason::CycleFlushV2,
            Self::V3 => ExitReason::CycleFlushV3,
        }
    }
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum CyclePhase {
    #[default]
    #[serde(rename = "LOCKED_24H")]
    Locked24h,
    #[serde(rename = "WATCHING")]
    Watching,
    #[serde(rename = "ARMED")]
    Armed,
    #[serde(rename = "EXECUTING_MAKER")]
    ExecutingMaker,
}

impl CyclePhase {
    /// Canonical state name matching JSON serde serialization.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Locked24h => "LOCKED_24H",
            Self::Watching => "WATCHING",
            Self::Armed => "ARMED",
            Self::ExecutingMaker => "EXECUTING_MAKER",
        }
    }
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct CycleLedgerMeta {
    pub vault_locked_e8: i128,
    pub compound_e8: i128,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct CycleSettlement {
    pub g_cycle_e8: i128,
    pub actual_red_cost_e8: i128,
    pub net_post_e8: i128,
    pub vault_transfer_e8: i128,
    pub capital_retained_e8: i128,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CycleFlushTelemetry {
    pub variant: CycleFlushVariant,
    pub cycle_state: String,
    pub cycle_start_ts_ns: i64,
    pub cycle_elapsed_secs: f64,
    pub cycle_elapsed_h: f64,
    pub cycle_realized_net_e8: i128,
    pub g_min_e8: i128,
    pub red_positions_count: usize,
    pub red_close_cost_e8: i128,
    pub ratio_bps: Option<i64>,
    pub ratio_pct: f64,
    pub theta_bps: Option<i64>,
    pub theta_pct: f64,
    pub r_min_bps: Option<i64>,
    pub entry_freeze: bool,
    pub cycles_completed: u64,
    pub limbo_secs: f64,
    pub limbo_hours: f64,
    pub vault_locked_e8: i128,
    pub w_op_e8: i128,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CycleFlushEvent {
    pub ts_ns: i64,
    pub variant: CycleFlushVariant,
    pub cycle_num: u64,
    pub cycle_elapsed_secs: f64,
    pub g_cycle_e8: i128,
    pub actual_red_cost_e8: i128,
    pub net_post_e8: i128,
    pub vault_transfer_e8: i128,
    pub capital_retained_e8: i128,
    pub op_wallet_after_e8: i128,
    pub vault_locked_after_e8: i128,
    pub reds_closed: usize,
    pub maker_fills: u64,
    pub taker_fills: u64,
    pub theta_pct: f64,
    pub ratio_pct: f64,
    pub drift_e8: i128,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum CycleEvalAction {
    None,
    EnterArmed,
    DisarmToWatch,
    StartMakerExec,
    StartTakerExec,
}

/// Minimum gross profit `G_min = floor(W_op * bps / 10_000)` (`100` bps V1/V2, `150` bps V3).
#[must_use]
pub const fn g_min_e8(variant: CycleFlushVariant, w_op_e8: i128) -> i128 {
    if w_op_e8 <= 0 {
        return i128::MAX;
    }
    let bps = match variant {
        CycleFlushVariant::V1 | CycleFlushVariant::V2 => 100,
        CycleFlushVariant::V3 => 150,
    };
    w_op_e8.saturating_mul(bps) / 10_000
}

/// V3 early-surplus trigger floor before 24h: `floor(W_op * 1_000 / 10_000)` (`10.0%` of `W_op`).
#[must_use]
pub const fn v3_early_g_min_e8(w_op_e8: i128) -> i128 {
    if w_op_e8 <= 0 {
        i128::MAX
    } else {
        w_op_e8.saturating_mul(1_000) / 10_000
    }
}

/// Exact ceiling ratio `ceil(L * 10_000 / G)` in bps; `None` if `G <= 0`, `Some(0)` if `L <= 0`.
#[must_use]
pub fn ratio_bps_ceil(red_close_cost_e8: i128, g_cycle_e8: i128) -> Option<i64> {
    if g_cycle_e8 <= 0 {
        return None;
    }
    if red_close_cost_e8 <= 0 {
        return Some(0);
    }
    if let Some(num) = red_close_cost_e8
        .checked_mul(10_000)
        .and_then(|v| v.checked_add(g_cycle_e8 - 1))
    {
        return Some((num / g_cycle_e8).min(i128::from(i64::MAX)) as i64);
    }
    let raw = (((red_close_cost_e8 as f64) / (g_cycle_e8 as f64)) * 10_000.0).ceil();
    Some(if !raw.is_finite() || raw >= (i64::MAX as f64) {
        i64::MAX
    } else {
        (raw as i64).max(0)
    })
}

/// Finite display percentage `(L / G) * 100.0` clamped to `[0.0, 9999.99]`.
#[must_use]
pub fn ratio_pct_f64(red_close_cost_e8: i128, g_cycle_e8: i128) -> f64 {
    if g_cycle_e8 <= 0 || red_close_cost_e8 <= 0 {
        return 0.0;
    }
    let pct = ((red_close_cost_e8 as f64) / (g_cycle_e8 as f64)) * 100.0;
    if pct.is_finite() {
        pct.clamp(0.0, 9999.99)
    } else {
        9999.99
    }
}

const fn theta_hourly_schedule_bps(
    elapsed_ns: i64,
    start_bps: i64,
    ramp_start_h: i64,
) -> Option<i64> {
    if elapsed_ns < LOCKED_24H_NS {
        return None;
    }
    let extra_h = (elapsed_ns / NS_PER_HOUR) - ramp_start_h;
    let delta = if extra_h > 0 {
        100_i64.saturating_mul(extra_h)
    } else {
        0
    };
    let val = start_bps.saturating_add(delta);
    Some(if val > THETA_CAP_BPS {
        THETA_CAP_BPS
    } else {
        val
    })
}

/// V1 loss-tolerance schedule: locked `<24h`, `1500` bps `[24h, 36h)`, `+100` bps/h to `3500` at `56h`.
#[must_use]
pub const fn theta_v1_bps(elapsed_ns: i64) -> Option<i64> {
    theta_hourly_schedule_bps(elapsed_ns, THETA_V1_PLATEAU_BPS, 36)
}

/// V2 loss-tolerance schedule: locked `<24h`, `1000 + 100 * floor(h - 24)` bps capped at `3500` at `49h`.
#[must_use]
pub const fn theta_v2_bps(elapsed_ns: i64) -> Option<i64> {
    theta_hourly_schedule_bps(elapsed_ns, THETA_V2_START_BPS, 24)
}

/// V3 per-minute ramp increment in e6 units: `(40 + 15 * min(N_red, 10)) * 10_000` (`40+15*N` bps/h).
#[must_use]
pub const fn v3_ramp_step_e6(n_red: usize) -> i128 {
    let capped = if n_red > 10 { 10 } else { n_red } as i128;
    (40 + 15 * capped) * 10_000
}

fn ratio_within_scaled(l_e8: i128, g_e8: i128, lhs_scale: u128, rhs_theta: i128) -> bool {
    if g_e8 <= 0 || rhs_theta < 0 {
        return false;
    }
    if l_e8 <= 0 {
        return true;
    }
    if let (Some(a), Some(b)) = (
        (l_e8 as u128).checked_mul(lhs_scale),
        (g_e8 as u128).checked_mul(rhs_theta as u128),
    ) {
        a <= b
    } else {
        (l_e8 as f64) * (lhs_scale as f64) <= (g_e8 as f64) * (rhs_theta as f64)
    }
}

/// Exact inequality `L / G <= theta_bps / 10_000` via cross-multiplication `L * 10_000 <= G * theta_bps`.
#[must_use]
pub fn ratio_within_theta_bps(red_close_cost_e8: i128, g_cycle_e8: i128, theta_bps: i64) -> bool {
    ratio_within_scaled(red_close_cost_e8, g_cycle_e8, 10_000, i128::from(theta_bps))
}

/// Exact V3 inequality `L / G <= theta_e6 / 6_000_000_000` via `L * 6_000_000_000 <= G * theta_e6`.
#[must_use]
pub fn ratio_within_theta_e6(red_close_cost_e8: i128, g_cycle_e8: i128, theta_e6: i128) -> bool {
    ratio_within_scaled(
        red_close_cost_e8,
        g_cycle_e8,
        (THETA_V3_UNIT_PER_BPS as u128) * 10_000,
        theta_e6,
    )
}

/// Settles cycle cashflows: locks `min(G/2, max(0, op - W0), max(0, G + flush_cf))` into vault.
#[must_use]
pub fn compute_cycle_settlement(
    w0_e8: i128,
    op_after_flush_e8: i128,
    g_cycle_e8: i128,
    flush_exit_cashflow_e8: i128,
) -> CycleSettlement {
    let actual_red_cost_e8 = flush_exit_cashflow_e8.saturating_neg().max(0);
    let net_post_e8 = g_cycle_e8.saturating_add(flush_exit_cashflow_e8);
    let vault_transfer_e8 = if op_after_flush_e8 <= w0_e8 || g_cycle_e8 <= 0 {
        0
    } else {
        let safe_max = op_after_flush_e8
            .saturating_sub(w0_e8)
            .min(net_post_e8.max(0));
        (g_cycle_e8 / 2).min(safe_max).max(0)
    };
    CycleSettlement {
        g_cycle_e8,
        actual_red_cost_e8,
        net_post_e8,
        vault_transfer_e8,
        capital_retained_e8: net_post_e8.saturating_sub(vault_transfer_e8),
    }
}
