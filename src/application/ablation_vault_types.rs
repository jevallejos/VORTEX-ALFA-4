use serde::{Deserialize, Serialize};

use crate::application::ablation_hooks::ClosedTradeBundle;
use crate::application::ablation_metrics::extract_tier_vault_fields;
pub use crate::application::ablation_vault_events::*;
pub use crate::application::ablation_vault_summary::*;
use crate::domain::cycle_flush::CycleFlushTelemetry;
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
    pub symbols: Vec<VaultSymbolRegime>,
}
