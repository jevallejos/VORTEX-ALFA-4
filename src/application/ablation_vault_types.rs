use serde::{Deserialize, Serialize};

use crate::application::ablation_hooks::ClosedTradeBundle;
use crate::application::ablation_market_1m::OpenSnap15mPos;
use crate::application::ablation_metrics::extract_tier_vault_fields;
use crate::application::ablation_telemetry::OpenPosition;
pub use crate::application::ablation_vault_events::*;
pub use crate::application::ablation_vault_summary::*;
use crate::domain::arms::{common_layers::*, ArmPolicy, EntryVeto};
use crate::domain::cycle_flush::CycleFlushTelemetry;
use crate::domain::cycle_flush_types::{BABY_IMMUNITY_MAX_AGE_NS, BABY_IMMUNITY_MIN_UPNL_BPS};
use crate::domain::signals::ablation_types::*;
use crate::domain::treasury::TreasurySnapshot;
use crate::domain::types::Side;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultTradeRecord {
    pub run_id: String,
    pub trade_id: u64,
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub symbol: String,
    pub side: Side,
    pub qty_e8: i64,
    pub entry_px_e8: i64,
    pub exit_px_e8: i64,
    #[serde(default)]
    pub last_exit_px_e8: i128,
    pub signal_ts_ns: i64,
    pub order_sent_ts_ns: i64,
    pub first_fill_ts_ns: i64,
    pub last_fill_ts_ns: i64,
    pub tp_placed_ts_ns: Option<i64>,
    pub close_ts_ns: i64,
    pub hold_ns: i64,
    pub dual_clock_gap_ns: i64,
    pub score_3f: f64,
    pub u_bin_bps: f64,
    pub spread_bin_bps: f64,
    pub spread_byb_bps: f64,
    pub sigma_60s_bps: f64,
    pub tick_bps: f64,
    pub imbalance_nl_ns: i64,
    pub open_slots_before: usize,
    pub target_notional_e8: i128,
    pub filled_notional_e8: i128,
    pub fill_ratio: f64,
    pub partial_fills_count: u32,
    pub is_stub_fill: bool,
    pub mfe_bps: f64,
    pub mae_bps: f64,
    pub min_dist_liq_pct: f64,
    pub gross_e8: i128,
    pub fee_in_e8: i128,
    pub fee_out_e8: i128,
    pub funding_e8: i128,
    pub funding_cuts_count: u32,
    pub net_e8: i128,
    pub net_bps: f64,
    pub exit_reason: ExitReason,
    pub wallet_after_e8: i128,
    pub drift_e8: i128,
    pub sinking_fund_after_e8: i128,
    pub vault_pending_e8: i128,
    pub vault_locked_e8: i128,
    pub compound_e8: i128,
    #[serde(default)]
    pub effective_clip_e8: i128,
    #[serde(default)]
    pub treasury_phase: String,
    pub prune_rule: String,
    #[serde(default)]
    pub reached_non_stub_ts_ns: Option<i64>,
    #[serde(default)]
    pub fr_at_30m_bps: Option<i32>,
    #[serde(default)]
    pub upnl_at_30m_bps: Option<i32>,
    #[serde(default)]
    pub first_be_touch_ts_ns: Option<i64>,
    #[serde(default)]
    pub open_slots_same_side_at_entry: u16,
}

impl VaultTradeRecord {
    pub fn from_bundle(run_id: String, trade_id: u64, b: &ClosedTradeBundle) -> Self {
        let (r, f, t) = (&b.record, &b.forensics, b.treasury.as_ref());
        Self {
            run_id,
            trade_id,
            arm: r.arm,
            tier: r.tier,
            symbol: r.symbol.clone(),
            side: r.side,
            qty_e8: r.qty_e8,
            entry_px_e8: r.entry_px_e8,
            exit_px_e8: r.exit_px_e8,
            last_exit_px_e8: r.last_exit_px_e8,
            signal_ts_ns: f.signal_ts_ns,
            order_sent_ts_ns: f.order_sent_ts_ns,
            first_fill_ts_ns: f.first_fill_ts_ns,
            last_fill_ts_ns: f.last_fill_ts_ns,
            tp_placed_ts_ns: f.tp_placed_ts_ns,
            close_ts_ns: f.close_ts_ns,
            hold_ns: f.hold_ns,
            dual_clock_gap_ns: f.dual_clock_gap_ns,
            score_3f: f.micro.score_3f,
            u_bin_bps: f.micro.u_bin_bps,
            spread_bin_bps: f.micro.spread_bin_bps,
            spread_byb_bps: f.micro.spread_byb_bps,
            sigma_60s_bps: f.micro.sigma_60s_bps,
            tick_bps: f.micro.tick_bps,
            imbalance_nl_ns: f.micro.imbalance_nl_ns,
            open_slots_before: f.micro.open_slots_before,
            target_notional_e8: f.target_notional_e8,
            filled_notional_e8: f.filled_notional_e8,
            fill_ratio: f.fill_ratio,
            partial_fills_count: f.partial_fills_count,
            is_stub_fill: f.is_stub_fill,
            mfe_bps: f.mfe_bps,
            mae_bps: f.mae_bps,
            min_dist_liq_pct: f.min_dist_liq_pct,
            gross_e8: r.gross_e8,
            fee_in_e8: f.fee_in_e8,
            fee_out_e8: f.fee_out_e8,
            funding_e8: r.funding_e8,
            funding_cuts_count: f.funding_cuts_count,
            net_e8: r.net_e8,
            net_bps: r.net_bps,
            exit_reason: r.exit_reason,
            wallet_after_e8: r.wallet_after_e8,
            drift_e8: r.drift_e8,
            sinking_fund_after_e8: t.map_or(0, |x| x.sinking_fund_e8),
            vault_pending_e8: t.map_or(0, |x| x.vault_pending_e8),
            vault_locked_e8: t.map_or(b.vault_locked_e8, |x| x.vault_locked_e8),
            compound_e8: t.map_or(b.compound_e8, |x| x.compound_e8),
            effective_clip_e8: t.map_or_else(
                || {
                    if b.effective_clip_e8 > 0 {
                        b.effective_clip_e8
                    } else {
                        r.tier.target_clip_e8()
                    }
                },
                |x| x.effective_clip_e8,
            ),
            treasury_phase: t.map_or_else(|| "None".to_string(), |x| x.phase.as_str().to_string()),
            prune_rule: b.prune_rule.as_str().to_string(),
            reached_non_stub_ts_ns: r.reached_non_stub_ts_ns,
            fr_at_30m_bps: r.fr_at_30m_bps,
            upnl_at_30m_bps: r.upnl_at_30m_bps,
            first_be_touch_ts_ns: r.first_be_touch_ts_ns,
            open_slots_same_side_at_entry: r.open_slots_same_side_at_entry,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultRegimeTier {
    pub tier: CapitalTier,
    pub wallet_e8: i128,
    pub equity_mtm_e8: i128,
    pub upnl_e8: i128,
    pub upnl_pct_cap: f64,
    pub trades_closed: u64,
    pub zombies_open: usize,
    pub max_abs_drift_e8: i128,
    pub sinking_fund_e8: i128,
    pub vault_pending_e8: i128,
    pub vault_locked_e8: i128,
    pub compound_e8: i128,
    #[serde(default)]
    pub effective_clip_e8: i128,
    #[serde(default)]
    pub treasury_phase: String,
    #[serde(default)]
    pub vol_cap_vetoes: u64,
    #[serde(default)]
    pub storm_shield_vetoes: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cycle_flush: Option<CycleFlushTelemetry>,
}

impl VaultRegimeTier {
    pub fn from_snapshot(s: &ArmMetricsSnapshot, tr: Option<TreasurySnapshot>) -> Self {
        let w0 = s.tier.initial_wallet_e8().max(1) as f64;
        let (pct, t) = ((s.unrealized_pnl_e8 as f64 / w0) * 100.0, tr.as_ref());
        let (vl, comp, clip, phase, _) =
            extract_tier_vault_fields(s.tier, t, s.cycle_flush.as_ref());
        Self {
            tier: s.tier,
            wallet_e8: s.wallet_e8,
            equity_mtm_e8: s.equity_mtm_e8,
            upnl_e8: s.unrealized_pnl_e8,
            upnl_pct_cap: [0.0, pct][usize::from(pct.is_finite())],
            trades_closed: s.trades_closed,
            zombies_open: s.zombies_open,
            max_abs_drift_e8: s.max_abs_drift_e8,
            sinking_fund_e8: t.map_or(0, |x| x.sinking_fund_e8),
            vault_pending_e8: t.map_or(0, |x| x.vault_pending_e8),
            vault_locked_e8: vl,
            compound_e8: comp,
            effective_clip_e8: clip,
            treasury_phase: phase,
            vol_cap_vetoes: s.veto_breakdown.vol_cap,
            storm_shield_vetoes: s.veto_breakdown.storm_shield,
            cycle_flush: s.cycle_flush.clone(),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultRegimeRecord {
    pub pulse_seq: u64,
    pub ts_ns: i64,
    pub arm: ArmId,
    pub tiers: Vec<VaultRegimeTier>,
    pub btc_u_bps: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultLatestState {
    pub run_id: String,
    pub pulse_seq: u64,
    pub ts_ns: i64,
    pub events_processed: u64,
    pub global_max_abs_drift_e8: i128,
    pub snapshots: Vec<ArmMetricsSnapshot>,
    pub open_positions: Vec<crate::application::ablation_telemetry::OpenPositionView>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultSummaryAll {
    pub run_id: String,
    pub global_max_abs_drift_e8: i128,
    pub arm_vaults: Vec<VaultArmSummary>,
    pub summary: crate::application::ablation_metrics::AblationSummary,
}

#[derive(Copy, Clone, Debug, PartialEq)]
pub struct SlotVetoInfo {
    pub veto_kind: &'static str,
    pub mid_e8: i64,
    pub sigma_60s_bps: f64,
    pub score_3f: f64,
    pub open_slots: usize,
    pub open_same_side: usize,
}

#[must_use]
pub fn build_open_snap_pos(
    tier: CapitalTier,
    trade_id: u64,
    p: &OpenPosition,
    (mark_px_e8, upnl_e8): (i64, i128),
    (now_ns, target_e8, w_op_e8): (i64, i128, i128),
) -> OpenSnap15mPos {
    let age_ns = now_ns.saturating_sub(p.entry_ts_ns).max(0);
    let tq = p.qty_e8.saturating_add(p.partial_exit.closed_qty_e8);
    let fn_e8 = InstrumentSpecE8::notional_e8(p.entry_px_e8, tq);
    let fill_ratio_bps = if target_e8 > 0 {
        (fn_e8.saturating_mul(10_000) / target_e8).clamp(0, i128::from(i32::MAX)) as i32
    } else {
        0
    };
    let enot = InstrumentSpecE8::notional_e8(p.entry_px_e8, p.qty_e8);
    let ubps = if enot > 0 {
        (upnl_e8 as f64 / enot as f64) * 10_000.0
    } else {
        f64::NAN
    };
    let is_baby =
        age_ns < BABY_IMMUNITY_MAX_AGE_NS && ubps.is_finite() && ubps > BABY_IMMUNITY_MIN_UPNL_BPS;
    OpenSnap15mPos {
        tier,
        trade_id,
        symbol: p.symbol.clone(),
        side: p.side,
        age_s: age_ns / 1_000_000_000,
        fill_ratio_bps,
        qty_e8: p.qty_e8,
        entry_px_e8: p.entry_px_e8,
        mark_px_e8,
        upnl_e8,
        open_fee_e8: p.entry_fees_e8,
        open_fund_e8: p.funding_cost_e8,
        w_op_e8,
        is_baby,
    }
}

#[must_use]
pub fn classify_slot_veto(
    pol: &dyn ArmPolicy,
    s: &EntrySignal,
    (nl, ns): (usize, usize),
    cool: bool,
    veto: EntryVeto,
) -> Option<SlotVetoInfo> {
    if cool || veto.layer != VetoLayer::SlotCap || veto.is_imbalance_penalty {
        return None;
    }
    if pol
        .max_entry_sigma_60s_bps()
        .is_some_and(|m| !s.sigma_60s_bps.is_finite() || s.sigma_60s_bps > m)
    {
        return None;
    }
    let (total, is_l, prune) = (
        nl + ns,
        s.side == Side::Long,
        pol.uses_surgical_pruning_v13(),
    );
    let (same, opp) = ([ns, nl][usize::from(is_l)], [nl, ns][usize::from(is_l)]);
    let max_s = if prune {
        V13_MAX_SAME_SIDE_SLOTS
    } else if is_l {
        MAX_LONG_SLOTS
    } else {
        MAX_SHORT_SLOTS
    };
    let imb_cap = prune && (same as isize) - (opp as isize) + 1 > V13_MAX_DIR_IMBALANCE;
    let veto_kind = if total >= MAX_TOTAL_SLOTS {
        "slot_cap"
    } else if same >= max_s || imb_cap {
        "side_cap"
    } else {
        return None;
    };
    let fin = |v: f64| [0.0, v][usize::from(v.is_finite())];
    Some(SlotVetoInfo {
        veto_kind,
        mid_e8: ((i128::from(s.bid_e8) + i128::from(s.ask_e8)) / 2) as i64,
        sigma_60s_bps: fin(s.sigma_60s_bps),
        score_3f: fin(s.score_3f),
        open_slots: total,
        open_same_side: same,
    })
}
