use serde::{Deserialize, Serialize};

use crate::domain::signals::ablation_types::{ArmId, ArmMetricsSnapshot, CapitalTier};
use crate::domain::types::SCALE_E8;

fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}

#[derive(Copy, Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct DifferentialMetrics {
    pub net_usd_diff: f64,
    pub equity_mtm_usd_diff: f64,
    pub mae_p95_diff_bps: f64,
    pub mae_p99_diff_bps: f64,
    pub liquidations_diff: i64,
    pub win_rate_diff: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct AblationSummary {
    pub classification: String,
    pub m_cum_ref: usize,
    pub rtt_ms: f64,
    pub events_total: u64,
    pub specs_loaded: usize,
    pub bybit_book_events: u64,
    pub bybit_trade_events: u64,
    pub bybit_funding_events: u64,
    pub binance_bbo_events: u64,
    pub binance_trade_events: u64,
    pub malformed_lines: u64,
    pub global_max_abs_drift_e8: i128,
    pub portfolios: Vec<ArmMetricsSnapshot>,
    #[serde(default)]
    pub m3_v2_minus_m3_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_v2_minus_m5_heavy_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_v2_minus_m3_v2: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_ref_minus_m3_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_fortress_v3_minus_m4_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_ref_minus_m3_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_fortress_v3_minus_m3_v2: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m3_v3_minus_m3_v2: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m3_v3_minus_m3_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_v3_minus_m5_heavy_v2: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_v3_minus_m5_heavy_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_v3_minus_m3_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_v3_minus_m4_fortress_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_v3_minus_m4_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_v4_minus_m4_fortress_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_v4_minus_m4_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_v4_minus_m4_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_manual_minus_m4_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_manual_minus_m4_fortress_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m3_manual_minus_m3_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m3_manual_minus_m3_v2: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_manual_minus_m5_heavy_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_manual_minus_m5_heavy_v2: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m3_t01_minus_m3_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m3_t01_minus_m3_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_t01_minus_m5_heavy_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m5_heavy_t01_minus_m5_heavy_v3: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_t01_minus_m4_ref: Vec<(CapitalTier, DifferentialMetrics)>,
    #[serde(default)]
    pub m4_t01_minus_m4_v3: Vec<(CapitalTier, DifferentialMetrics)>,
}

#[must_use]
pub fn diff_pair(
    snaps: &[ArmMetricsSnapshot],
    arm_a: ArmId,
    arm_b: ArmId,
) -> Vec<(CapitalTier, DifferentialMetrics)> {
    let mut tiers = Vec::new();
    for s in snaps {
        if !tiers.contains(&s.tier) {
            tiers.push(s.tier);
        }
    }
    let s8 = SCALE_E8 as f64;
    let mut out = Vec::with_capacity(tiers.len());
    for t in tiers {
        let find = |id| snaps.iter().find(|s| s.arm == id && s.tier == t);
        if let (Some(a), Some(b)) = (find(arm_a), find(arm_b)) {
            let liq_diff = i128::from(a.liquidations_count) - i128::from(b.liquidations_count);
            let d = DifferentialMetrics {
                net_usd_diff: fin((a.realized_net_e8.saturating_sub(b.realized_net_e8) as f64) / s8),
                equity_mtm_usd_diff: fin(
                    (a.equity_mtm_e8.saturating_sub(b.equity_mtm_e8) as f64) / s8
                ),
                mae_p95_diff_bps: fin(a.mae_p95_bps - b.mae_p95_bps),
                mae_p99_diff_bps: fin(a.mae_p99_bps - b.mae_p99_bps),
                liquidations_diff: i64::try_from(
                    liq_diff.clamp(i128::from(i64::MIN), i128::from(i64::MAX)),
                )
                .unwrap_or(0),
                win_rate_diff: fin(a.win_rate - b.win_rate),
            };
            out.push((t, d));
        }
    }
    out
}

/// Builds the terminal [`AblationSummary`] with 29 cross-arm differential metrics.
/// `counters` is `(events_total, specs_loaded, counts, malformed_lines)`.
#[must_use]
pub fn build_ablation_summary(
    rtt_ms: f64,
    m_cum_ref: usize,
    counters: (u64, usize, [u64; 5], u64),
    global_max_abs_drift_e8: i128,
    portfolios: Vec<ArmMetricsSnapshot>,
) -> AblationSummary {
    let (events_total, specs_loaded, counts, malformed_lines) = counters;
    let df = |a, b| diff_pair(&portfolios, a, b);
    AblationSummary {
        classification: "DIAGNOSTIC_ABLATION_ONLY".to_string(),
        m_cum_ref,
        rtt_ms,
        events_total,
        specs_loaded,
        bybit_book_events: counts[0],
        bybit_trade_events: counts[1],
        bybit_funding_events: counts[2],
        binance_bbo_events: counts[3],
        binance_trade_events: counts[4],
        malformed_lines,
        global_max_abs_drift_e8,
        m3_v2_minus_m3_ref: df(ArmId::M3CycleV2, ArmId::M3Ref),
        m5_heavy_v2_minus_m5_heavy_ref: df(ArmId::M5HeavyCycleV2, ArmId::M5HeavyRef),
        m5_heavy_v2_minus_m3_v2: df(ArmId::M5HeavyCycleV2, ArmId::M3CycleV2),
        m5_heavy_ref_minus_m3_ref: df(ArmId::M5HeavyRef, ArmId::M3Ref),
        m4_fortress_v3_minus_m4_ref: df(ArmId::M4FortressV3, ArmId::M4Ref),
        m4_ref_minus_m3_ref: df(ArmId::M4Ref, ArmId::M3Ref),
        m4_fortress_v3_minus_m3_v2: df(ArmId::M4FortressV3, ArmId::M3CycleV2),
        m3_v3_minus_m3_v2: df(ArmId::M3TargetV3, ArmId::M3CycleV2),
        m3_v3_minus_m3_ref: df(ArmId::M3TargetV3, ArmId::M3Ref),
        m5_heavy_v3_minus_m5_heavy_v2: df(ArmId::M5HeavyTargetV3, ArmId::M5HeavyCycleV2),
        m5_heavy_v3_minus_m5_heavy_ref: df(ArmId::M5HeavyTargetV3, ArmId::M5HeavyRef),
        m5_heavy_v3_minus_m3_v3: df(ArmId::M5HeavyTargetV3, ArmId::M3TargetV3),
        m4_v3_minus_m4_fortress_v3: df(ArmId::M4TargetV3, ArmId::M4FortressV3),
        m4_v3_minus_m4_ref: df(ArmId::M4TargetV3, ArmId::M4Ref),
        m4_v4_minus_m4_fortress_v3: df(ArmId::M4TargetV4, ArmId::M4FortressV3),
        m4_v4_minus_m4_v3: df(ArmId::M4TargetV4, ArmId::M4TargetV3),
        m4_v4_minus_m4_ref: df(ArmId::M4TargetV4, ArmId::M4Ref),
        m4_manual_minus_m4_ref: df(ArmId::M4Manual, ArmId::M4Ref),
        m4_manual_minus_m4_fortress_v3: df(ArmId::M4Manual, ArmId::M4FortressV3),
        m3_manual_minus_m3_ref: df(ArmId::M3Manual, ArmId::M3Ref),
        m3_manual_minus_m3_v2: df(ArmId::M3Manual, ArmId::M3CycleV2),
        m5_manual_minus_m5_heavy_ref: df(ArmId::M5Manual, ArmId::M5HeavyRef),
        m5_manual_minus_m5_heavy_v2: df(ArmId::M5Manual, ArmId::M5HeavyCycleV2),
        m3_t01_minus_m3_ref: df(ArmId::M3Target01, ArmId::M3Ref),
        m3_t01_minus_m3_v3: df(ArmId::M3Target01, ArmId::M3TargetV3),
        m5_heavy_t01_minus_m5_heavy_ref: df(ArmId::M5HeavyTarget01, ArmId::M5HeavyRef),
        m5_heavy_t01_minus_m5_heavy_v3: df(ArmId::M5HeavyTarget01, ArmId::M5HeavyTargetV3),
        m4_t01_minus_m4_ref: df(ArmId::M4Target01, ArmId::M4Ref),
        m4_t01_minus_m4_v3: df(ArmId::M4Target01, ArmId::M4TargetV3),
        portfolios,
    }
}
