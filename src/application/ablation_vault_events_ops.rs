use crate::application::ablation_market_1m::SlotVetoInfo;
use crate::application::ablation_pruning::PruneEvent;
use crate::application::ablation_vault_events::VaultEventRecord;
use crate::domain::cycle_flush::CycleFlushEvent;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier, EntrySignal, QueueAbortReason};
use crate::domain::treasury::TreasurySweepEvent;

impl VaultEventRecord {
    #[must_use]
    pub fn queue_abort(
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        symbol: &str,
        reason: QueueAbortReason,
        cancelled_orders: u64,
    ) -> Self {
        Self::QueueAbort {
            ts_ns,
            arm,
            tier,
            symbol: symbol.to_owned(),
            reason,
            cancelled_orders,
        }
    }

    #[must_use]
    pub fn funding(
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        trade_id: u64,
        symbol: &str,
        settlement: (f64, i64, i128, i128),
    ) -> Self {
        let clamp = |v: i128| v.clamp(i128::from(i64::MIN), i128::from(i64::MAX)) as i64;
        Self::FundingSettlement {
            ts_ns,
            arm,
            tier,
            trade_id,
            symbol: symbol.to_owned(),
            funding_rate: [0.0, settlement.0][usize::from(settlement.0.is_finite())],
            mark_price_e8: settlement.1,
            funding_cost_e8: clamp(settlement.2),
            cumulative_position_funding_e8: clamp(settlement.3),
        }
    }

    #[must_use]
    pub fn feeder(ts_ns: i64, arm: ArmId, status: &str, detail: &str) -> Self {
        Self::feeder_rss(ts_ns, arm, status, detail, 0, 0)
    }

    #[must_use]
    pub fn feeder_rss(
        ts_ns: i64,
        arm: ArmId,
        status: &str,
        detail: &str,
        engine_rss_kib: u64,
        feeder_rss_kib: u64,
    ) -> Self {
        Self::FeederStatus {
            ts_ns,
            arm,
            status: status.to_owned(),
            detail: detail.to_owned(),
            engine_rss_kib,
            feeder_rss_kib,
        }
    }

    pub fn from_sweep(arm: ArmId, tier: CapitalTier, ev: &TreasurySweepEvent) -> Self {
        Self::VaultSweep {
            ts_ns: ev.ts_ns,
            arm,
            tier,
            amount_e8: ev.amount_e8,
            op_wallet_after_e8: ev.op_wallet_after_e8,
            vault_pending_after_e8: ev.vault_pending_after_e8,
            vault_locked_after_e8: ev.vault_locked_after_e8,
            phase_after: ev.phase_after.as_str().to_string(),
        }
    }

    pub fn from_prune(arm: ArmId, tier: CapitalTier, ev: &PruneEvent) -> Self {
        Self::PruneAction {
            ts_ns: ev.ts_ns,
            arm,
            tier,
            trade_id: ev.trade_id,
            symbol: ev.symbol.clone(),
            side: ev.side,
            rule: ev.rule,
            action: ev.action.to_string(),
            cost_e8: ev.cost_e8,
            fill_ratio: ev.fill_ratio,
            age_secs: ev.age_secs,
            mae_bps: ev.mae_bps,
            dist_liq_pct: ev.dist_liq_pct,
            sinking_fund_e8: ev.sinking_fund_e8,
        }
    }

    pub fn from_cycle_flush(arm: ArmId, tier: CapitalTier, ev: &CycleFlushEvent) -> Self {
        Self::CycleFlush {
            ts_ns: ev.ts_ns,
            arm,
            tier,
            variant: ev.variant,
            cycle_num: ev.cycle_num,
            cycle_elapsed_secs: ev.cycle_elapsed_secs,
            g_cycle_e8: ev.g_cycle_e8,
            cycle_op_gain_e8: ev.cycle_op_gain_e8,
            actual_red_cost_e8: ev.actual_red_cost_e8,
            net_post_e8: ev.net_post_e8,
            liq_debt_e8: ev.liq_debt_e8,
            debt_paid_e8: ev.debt_paid_e8,
            vault_transfer_e8: ev.vault_transfer_e8,
            capital_retained_e8: ev.capital_retained_e8,
            op_wallet_after_e8: ev.op_wallet_after_e8,
            vault_locked_after_e8: ev.vault_locked_after_e8,
            reds_closed: ev.reds_closed,
            babies_spared: ev.babies_spared,
            taker_fills: ev.taker_fills,
            theta_pct: ev.theta_pct,
            ratio_pct: ev.ratio_pct,
            drift_e8: ev.drift_e8,
            target_bps: ev.target_bps,
            cycle_start_w_op_e8: ev.cycle_start_w_op_e8,
            realizable_equity_e8: ev.realizable_equity_e8,
            open_count_at_flush: ev.open_count_at_flush,
            green_count_at_flush: ev.green_count_at_flush,
            taker_fee_paid_at_flush_e8: ev.taker_fee_paid_at_flush_e8,
            flush_gross_e8: ev.flush_gross_e8,
            cycle_peak_realizable_gain_e8: ev.cycle_peak_realizable_gain_e8,
            cycle_peak_ts_ns: ev.cycle_peak_ts_ns,
            cycle_min_realizable_gain_e8: ev.cycle_min_realizable_gain_e8,
            cycle_min_ratio_post24h_bps: ev.cycle_min_ratio_post24h_bps,
        }
    }

    #[must_use]
    pub fn slot_veto(
        ts_ns: i64,
        arm: ArmId,
        tier: CapitalTier,
        sig: &EntrySignal,
        info: SlotVetoInfo,
    ) -> Self {
        Self::SlotVetoSignal {
            ts_ns,
            arm,
            tier,
            symbol: sig.symbol.clone(),
            side: sig.side,
            veto_kind: info.veto_kind.to_string(),
            mid_e8: info.mid_e8,
            sigma_60s_bps: info.sigma_60s_bps,
            score_3f: info.score_3f,
            open_slots: info.open_slots,
            open_same_side: info.open_same_side,
        }
    }
}
