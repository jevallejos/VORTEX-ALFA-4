use serde::{Deserialize, Serialize};

use crate::application::ablation_manual_state::{
    ManualCommandAckRecord, ManualCommandRejectedRecord,
};
use crate::domain::signals::ablation_types::{de_i128, de_opt_i128, ArmId, CapitalTier};
use crate::domain::types::{Side, SCALE_E8};

/// Zero-alloc fixed-layout Fondo 1/5 reserve state for manual arms (`M3Manual`, `M5Manual`, `M4Manual`) (`64 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct ManualReserveState {
    pub manual_reserve_e8: i128,
    pub manual_reserve_deposits_e8: i128,
    pub manual_reserve_used_e8: i128,
    pub manual_win_count: u64,
    pub manual_reserve_reimbursements: u64,
}
const _: () = assert!(std::mem::size_of::<ManualReserveState>() == 64);
const _: () = assert!(std::mem::size_of::<[ManualReserveState; 4]>() == 256);
const _: () = assert!(std::mem::size_of::<[[ManualReserveState; 4]; ArmId::MANUAL_COUNT]>() == 768);

impl ManualReserveState {
    #[must_use]
    pub const fn win_mod5(self) -> u8 {
        (self.manual_win_count % 5) as u8
    }
}

/// Checks whether a taker close at `net_close_taker_e8` is covered by `manual_reserve_e8`.
/// Returns `Ok(loss_e8)` when covered (`0` for green/breakeven), or `Err(shortfall_e8)` otherwise.
pub const fn check_close_covered(
    net_close_taker_e8: i128,
    manual_reserve_e8: i128,
) -> Result<i128, i128> {
    let loss_e8 = if net_close_taker_e8 < 0 {
        net_close_taker_e8.saturating_neg()
    } else {
        0
    };
    let avail = if manual_reserve_e8 > 0 {
        manual_reserve_e8
    } else {
        0
    };
    if loss_e8 <= avail {
        Ok(loss_e8)
    } else {
        Err(loss_e8.saturating_sub(avail))
    }
}

#[must_use]
pub fn manual_reserve_usd_f64(reserve_e8: i128) -> f64 {
    let v = (reserve_e8 as f64) / (SCALE_E8 as f64);
    [0.0, v][usize::from(v.is_finite())]
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ManualAckEvent {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub cmd_id: String,
    pub action: String,
    pub symbol: Option<String>,
    pub side: Option<Side>,
    pub trade_id: Option<u64>,
    pub closed_count: usize,
    pub exit_px_e8: Option<i64>,
    #[serde(deserialize_with = "de_i128")]
    pub realized_net_e8: i128,
    pub cooldown_until_ns: Option<i64>,
    pub cycles_completed: Option<u64>,
    #[serde(default, deserialize_with = "de_i128")]
    pub reserve_reimbursed_e8: i128,
    #[serde(default, deserialize_with = "de_i128")]
    pub manual_reserve_after_e8: i128,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub target_bps_after: Option<u32>,
}

impl ManualAckEvent {
    #[must_use]
    pub fn from_ack(
        base: ManualCommandAckRecord,
        reserve_reimbursed_e8: i128,
        manual_reserve_after_e8: i128,
    ) -> Self {
        Self {
            ts_ns: base.ts_ns,
            arm: base.arm,
            tier: base.tier,
            cmd_id: base.cmd_id,
            action: base.action,
            symbol: base.symbol,
            side: base.side,
            trade_id: base.trade_id,
            closed_count: base.closed_count,
            exit_px_e8: base.exit_px_e8,
            realized_net_e8: base.realized_net_e8,
            cooldown_until_ns: base.cooldown_until_ns,
            cycles_completed: base.cycles_completed,
            reserve_reimbursed_e8,
            manual_reserve_after_e8,
            target_bps_after: None,
        }
    }

    #[must_use]
    pub fn for_target(
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        cmd_id: String,
        cycles: u64,
        reserve_after_e8: i128,
        target_bps: u32,
    ) -> Self {
        Self {
            ts_ns,
            arm,
            tier,
            cmd_id,
            action: "SetManualTarget".into(),
            symbol: None,
            side: None,
            trade_id: None,
            closed_count: 0,
            exit_px_e8: None,
            realized_net_e8: 0,
            cooldown_until_ns: None,
            cycles_completed: Some(cycles),
            reserve_reimbursed_e8: 0,
            manual_reserve_after_e8: reserve_after_e8,
            target_bps_after: Some(target_bps),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ManualRejectEvent {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub requested_arm: String,
    pub tier: Option<String>,
    pub cmd_id: String,
    pub action: String,
    pub symbol: Option<String>,
    pub side: Option<String>,
    pub reason: String,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "de_opt_i128"
    )]
    pub required_reserve_e8: Option<i128>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "de_opt_i128"
    )]
    pub available_reserve_e8: Option<i128>,
}

impl ManualRejectEvent {
    #[must_use]
    pub fn from_reject(
        base: ManualCommandRejectedRecord,
        required_reserve_e8: Option<i128>,
        available_reserve_e8: Option<i128>,
    ) -> Self {
        Self {
            ts_ns: base.ts_ns,
            arm: base.arm,
            requested_arm: base.requested_arm,
            tier: base.tier,
            cmd_id: base.cmd_id,
            action: base.action,
            symbol: base.symbol,
            side: base.side,
            reason: base.reason,
            required_reserve_e8,
            available_reserve_e8,
        }
    }
}
