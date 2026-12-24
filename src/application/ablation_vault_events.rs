use serde::{Deserialize, Serialize};

use crate::application::ablation_bg01_tracker::PostTpFirstHit60sRecord;
use crate::application::ablation_flight_recorder::FlightBlackboxRecord;
use crate::application::ablation_manual_reserve::{ManualAckEvent, ManualRejectEvent};
use crate::application::ablation_post_abort::PostAbort15sRecord;
use crate::application::ablation_post_close::HitFirst;
use crate::application::ablation_pruning::PruneRule;
use crate::application::ablation_shield_veto::ShieldVetoRecord;
use crate::domain::cycle_flush::CycleFlushVariant;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier, QueueAbortReason};
use crate::domain::types::Side;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "event_type", rename_all = "snake_case")]
pub enum VaultEventRecord {
    QueueAbort {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        symbol: String,
        reason: QueueAbortReason,
        cancelled_orders: u64,
    },
    Liquidation {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        symbol: String,
        side: Side,
        qty_e8: i64,
        entry_px_e8: i64,
        mark_px_e8: i64,
        margin_lost_e8: i64,
        net_e8: i64,
        trade_id: u64,
    },
    FundingSettlement {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        #[serde(default)]
        trade_id: u64,
        symbol: String,
        funding_rate: f64,
        mark_price_e8: i64,
        funding_cost_e8: i64,
        cumulative_position_funding_e8: i64,
    },
    MarkoutUpdate {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        trade_id: u64,
        symbol: String,
        side: Side,
        ref_ts_ns: i64,
        ref_px_e8: i64,
        markout_1s_bps: Option<f64>,
        markout_5s_bps: Option<f64>,
        markout_15s_bps: Option<f64>,
        markout_60s_bps: Option<f64>,
        completed: bool,
    },
    PostCloseUpdate {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        trade_id: u64,
        symbol: String,
        side: Side,
        ref_ts_ns: i64,
        ref_px_e8: i64,
        post_mfe_bps: f64,
        post_mae_bps: f64,
        mo_15s_bps: Option<f64>,
        mo_30s_bps: Option<f64>,
        mo_60s_bps: Option<f64>,
        mo_180s_bps: Option<f64>,
        mo_300s_bps: Option<f64>,
        hit_maker_p8: Option<HitFirst>,
        hit_p8_ts_ms: Option<u64>,
        hit_corr_m5_p15: Option<HitFirst>,
        hit_corr_m8_p15: Option<HitFirst>,
        completed: bool,
    },
    FeederStatus {
        ts_ns: i64,
        arm: ArmId,
        status: String,
        detail: String,
        #[serde(default)]
        engine_rss_kib: u64,
        #[serde(default)]
        feeder_rss_kib: u64,
    },
    VaultSweep {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        amount_e8: i128,
        op_wallet_after_e8: i128,
        vault_pending_after_e8: i128,
        vault_locked_after_e8: i128,
        phase_after: String,
    },
    PruneAction {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        #[serde(default)]
        trade_id: u64,
        symbol: String,
        side: Side,
        rule: PruneRule,
        action: String,
        cost_e8: i128,
        fill_ratio: f64,
        age_secs: f64,
        mae_bps: f64,
        dist_liq_pct: f64,
        sinking_fund_e8: i128,
    },
    CycleFlush {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        variant: CycleFlushVariant,
        cycle_num: u64,
        cycle_elapsed_secs: f64,
        g_cycle_e8: i128,
        #[serde(default)]
        cycle_op_gain_e8: i128,
        actual_red_cost_e8: i128,
        net_post_e8: i128,
        #[serde(default)]
        liq_debt_e8: i128,
        #[serde(default)]
        debt_paid_e8: i128,
        vault_transfer_e8: i128,
        capital_retained_e8: i128,
        op_wallet_after_e8: i128,
        vault_locked_after_e8: i128,
        reds_closed: usize,
        #[serde(default)]
        babies_spared: usize,
        taker_fills: u64,
        theta_pct: f64,
        ratio_pct: f64,
        drift_e8: i128,
        #[serde(default)]
        target_bps: i64,
        #[serde(default)]
        cycle_start_w_op_e8: i128,
        #[serde(default)]
        realizable_equity_e8: i128,
        #[serde(default)]
        open_count_at_flush: usize,
        #[serde(default)]
        green_count_at_flush: usize,
        #[serde(default)]
        taker_fee_paid_at_flush_e8: i128,
        #[serde(default)]
        flush_gross_e8: i128,
        #[serde(default)]
        cycle_peak_realizable_gain_e8: i128,
        #[serde(default)]
        cycle_peak_ts_ns: i64,
        #[serde(default)]
        cycle_min_realizable_gain_e8: i128,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        cycle_min_ratio_post24h_bps: Option<u32>,
    },
    SlotVetoSignal {
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        symbol: String,
        side: Side,
        veto_kind: String,
        mid_e8: i64,
        sigma_60s_bps: f64,
        score_3f: f64,
        open_slots: usize,
        open_same_side: usize,
    },
    #[serde(rename = "flight_blackbox_60s")]
    FlightBlackbox60s(FlightBlackboxRecord),
    #[serde(rename = "shield_veto_signal")]
    ShieldVetoSignal(ShieldVetoRecord),
    #[serde(rename = "post_tp_first_hit_60s")]
    PostTpFirstHit60s(PostTpFirstHit60sRecord),
    #[serde(rename = "post_abort_15s")]
    PostAbort15s(PostAbort15sRecord),
    ManualCommandAck(ManualAckEvent),
    ManualCommandRejected(ManualRejectEvent),
    GlobalDrainModeChanged {
        ts_ns: i64,
        arm: ArmId,
        cmd_id: String,
        enabled: bool,
        total_open_positions: usize,
        pending_entries_cancelled: usize,
    },
}
