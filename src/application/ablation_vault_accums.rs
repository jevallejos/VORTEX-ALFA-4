use serde::{Deserialize, Serialize};

use crate::application::ablation_metrics::{extract_tier_vault_fields, RingQuantileBuffer};
use crate::application::ablation_telemetry::ClosedTradeRecord;
use crate::domain::cycle_flush::CycleFlushTelemetry;
use crate::domain::signals::ablation_types::{ArmMetricsSnapshot, CapitalTier};
use crate::domain::treasury::TreasurySnapshot;

/// Streaming per-tier fill-ratio quantile & stub/full-fill accumulator.
#[derive(Clone, Debug, Default)]
pub struct FillRatioAccum {
    pub trades: u64,
    pub sum: f64,
    pub quantiles: RingQuantileBuffer,
    pub stub_fills_lt_15pct: u64,
    pub full_fills_ge_99pct: u64,
}

impl FillRatioAccum {
    pub fn record(&mut self, fill_ratio: f64) {
        let fr = if fill_ratio.is_finite() {
            fill_ratio
        } else {
            0.0
        };
        self.trades += 1;
        self.sum += fr;
        self.quantiles.push(fr);
        self.stub_fills_lt_15pct += u64::from(fr < 0.15);
        self.full_fills_ge_99pct += u64::from(fr >= 0.99);
    }

    #[must_use]
    pub fn mean(&self) -> f64 {
        if self.trades == 0 {
            0.0
        } else {
            self.sum / (self.trades as f64)
        }
    }
}

/// Streaming per-symbol realized PnL, fee, funding, and stub-fill accumulator.
#[derive(Clone, Debug, Default)]
pub struct SymbolTradeAccum {
    pub trades: u64,
    pub wins: u64,
    pub losses: u64,
    pub gross_e8: i128,
    pub fees_e8: i128,
    pub funding_e8: i128,
    pub net_e8: i128,
    pub stub_fills: u64,
    pub fill_sum: f64,
}

impl SymbolTradeAccum {
    pub fn record(&mut self, r: &ClosedTradeRecord, is_stub: bool, fill_ratio: f64) {
        self.trades += 1;
        self.wins += u64::from(r.net_e8 > 0);
        self.losses += u64::from(r.net_e8 <= 0);
        self.gross_e8 = self.gross_e8.saturating_add(r.gross_e8);
        self.fees_e8 = self.fees_e8.saturating_add(r.fees_e8);
        self.funding_e8 = self.funding_e8.saturating_add(r.funding_e8);
        self.net_e8 = self.net_e8.saturating_add(r.net_e8);
        self.stub_fills += u64::from(is_stub);
        if fill_ratio.is_finite() {
            self.fill_sum += fill_ratio;
        }
    }

    #[must_use]
    pub fn mean_fill_ratio(&self) -> f64 {
        if self.trades == 0 {
            0.0
        } else {
            self.fill_sum / (self.trades as f64)
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct TierFillRatioCurve {
    pub tier: CapitalTier,
    pub trades: u64,
    pub mean_fill_ratio: f64,
    pub p10_fill_ratio: f64,
    pub p50_fill_ratio: f64,
    pub p90_fill_ratio: f64,
    pub stub_fills_lt_15pct: u64,
    pub full_fills_ge_99pct: u64,
}

impl TierFillRatioCurve {
    pub fn from_acc(tier: CapitalTier, a: &FillRatioAccum) -> Self {
        Self {
            tier,
            trades: a.trades,
            mean_fill_ratio: a.mean(),
            p10_fill_ratio: a.quantiles.quantile(0.10),
            p50_fill_ratio: a.quantiles.quantile(0.50),
            p90_fill_ratio: a.quantiles.quantile(0.90),
            stub_fills_lt_15pct: a.stub_fills_lt_15pct,
            full_fills_ge_99pct: a.full_fills_ge_99pct,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultTreasuryTierSummary {
    pub tier: CapitalTier,
    pub sinking_fund_e8: i128,
    pub vault_pending_e8: i128,
    pub vault_locked_e8: i128,
    pub compound_e8: i128,
    pub deficit_e8: i128,
    pub effective_clip_e8: i128,
    pub treasury_phase: String,
    pub sweeps_count: u64,
    pub prunes_anti_stub: u64,
    pub prunes_breakeven_decay: u64,
    pub prunes_emergency: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cycle_flush: Option<CycleFlushTelemetry>,
}

impl VaultTreasuryTierSummary {
    pub fn from_snap(
        s: &ArmMetricsSnapshot,
        tr: Option<TreasurySnapshot>,
        prunes: [u64; 3],
    ) -> Self {
        let t = tr.as_ref();
        let (vl, comp, clip, phase, sweeps) =
            extract_tier_vault_fields(s.tier, t, s.cycle_flush.as_ref());
        Self {
            tier: s.tier,
            sinking_fund_e8: t.map_or(0, |x| x.sinking_fund_e8),
            vault_pending_e8: t.map_or(0, |x| x.vault_pending_e8),
            vault_locked_e8: vl,
            compound_e8: comp,
            deficit_e8: t.map_or(0, |x| x.deficit_e8),
            effective_clip_e8: clip,
            treasury_phase: phase,
            sweeps_count: sweeps,
            prunes_anti_stub: prunes[0],
            prunes_breakeven_decay: prunes[1],
            prunes_emergency: prunes[2],
            cycle_flush: s.cycle_flush.clone(),
        }
    }
}
