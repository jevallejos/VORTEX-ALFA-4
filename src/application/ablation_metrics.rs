use std::collections::{BTreeMap, VecDeque};

use serde::{Deserialize, Serialize};

use crate::application::ablation_cycle_counters::CycleCurrentView;
use crate::application::ablation_ledger::PortfolioLedger;
use crate::application::ablation_manual_reserve::manual_reserve_usd_f64;
pub use crate::application::ablation_metrics_diffs::{
    build_ablation_summary, diff_pair, AblationSummary, DifferentialMetrics,
};
use crate::application::ablation_telemetry::OpenPositionView;
pub use crate::application::ablation_vault_accums::{FillRatioAccum, SymbolTradeAccum};
use crate::domain::cycle_flush::CycleFlushTelemetry;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ArmMetricsSnapshot, CapitalTier, CLIP_DEN, CLIP_NUM};
use crate::domain::treasury::TreasurySnapshot;
use crate::domain::types::{Side, BPS_PER_UNIT, SCALE_E8};

const RING_CAP: usize = 4096;
const MARKOUT_CAP: usize = 2048;
const MK_HORIZONS_NS: [i64; 3] = [1_000_000_000, 5_000_000_000, 15_000_000_000];

fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}

/// Bounded O(1)-RAM quantile ring buffer for MAE and hold-time telemetry.
#[derive(Clone, Debug, Default)]
pub struct RingQuantileBuffer(VecDeque<f64>);

impl RingQuantileBuffer {
    #[must_use]
    pub fn new() -> Self {
        Self(VecDeque::new())
    }

    pub fn push(&mut self, v: f64) {
        if v.is_finite() {
            if self.0.len() >= RING_CAP {
                self.0.pop_front();
            }
            self.0.push_back(v);
        }
    }

    #[must_use]
    pub fn quantile(&self, q: f64) -> f64 {
        if self.0.is_empty() || !q.is_finite() {
            return 0.0;
        }
        let mut sorted: Vec<f64> = self.0.iter().copied().collect();
        sorted.sort_by(f64::total_cmp);
        let idx = q.clamp(0.0, 1.0) * ((sorted.len() - 1) as f64);
        let lo = idx.floor() as usize;
        let hi = (idx.ceil() as usize).min(sorted.len() - 1);
        fin(sorted[lo] + (idx - (lo as f64)) * (sorted[hi] - sorted[lo]))
    }
}

/// Bounded streaming markout tracker for 1s / 5s / 15s post-fill horizons.
#[derive(Clone, Debug, Default)]
pub struct MarkoutTracker {
    queue: VecDeque<(usize, i64, Side, i64, u8)>,
    stats: [(u64, f64); 3],
}

impl MarkoutTracker {
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    pub fn push(&mut self, sym_idx: usize, fill_ts_ns: i64, side: Side, fill_px_e8: i64) {
        if self.queue.len() >= MARKOUT_CAP {
            self.queue.pop_front();
        }
        self.queue
            .push_back((sym_idx, fill_ts_ns, side, fill_px_e8, 0));
    }

    pub fn update(&mut self, sym_idx: usize, mid_e8: i64, now_ns: i64) {
        if mid_e8 <= 0 {
            return;
        }
        for (idx, ts, side, px, mask) in &mut self.queue {
            if *idx != sym_idx || *mask == 7 || *px <= 0 {
                continue;
            }
            let mk = side.sign_f64() * ((mid_e8 - *px) as f64 / (*px as f64)) * BPS_PER_UNIT;
            if mk.is_finite() {
                for (h, &win) in MK_HORIZONS_NS.iter().enumerate() {
                    if now_ns.saturating_sub(*ts) >= win && (*mask & (1 << h)) == 0 {
                        *mask |= 1 << h;
                        let st = &mut self.stats[h];
                        st.0 += 1;
                        st.1 += (mk - st.1) / (st.0 as f64);
                    }
                }
            }
        }
        while self
            .queue
            .front()
            .is_some_and(|x| x.4 == 7 || now_ns.saturating_sub(x.1) > 60_000_000_000)
        {
            self.queue.pop_front();
        }
    }

    #[must_use]
    pub fn mean_bps(&self, idx: usize) -> f64 {
        fin([0.0, self.stats[idx.min(2)].1][usize::from(idx < 3 && self.stats[idx].0 > 0)])
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct AblationPulse {
    pub ts_ns: i64,
    pub events_processed: u64,
    pub snapshots: Vec<ArmMetricsSnapshot>,
    #[serde(default)]
    pub open_positions: Vec<OpenPositionView>,
}

pub fn build_arm_snapshot(
    l: &PortfolioLedger,
    resting_entries: usize,
    mae: &RingQuantileBuffer,
    hold: &RingQuantileBuffer,
    mk: &MarkoutTracker,
    books: &BTreeMap<String, (i64, i64)>,
    zombies_override: Option<usize>,
) -> Result<ArmMetricsSnapshot, DomainError> {
    let upnl = l.compute_unrealized_mtm_e8(books)?;
    let ov = || DomainError::ArithmeticOverflow("snapshot_mtm");
    let tw = l.total_wallet_e8()?;
    let eq = tw.checked_add(upnl).ok_or_else(ov)?;
    let net = tw.checked_sub(l.initial_wallet_e8).ok_or_else(ov)?;
    let (tot, nl, ns) = l.slot_counts();
    let (e8, usd) = (SCALE_E8 as f64, |s: i128, n: u64, e8: f64| {
        fin([0.0, (s as f64) / (n.max(1) as f64 * e8)][usize::from(n > 0)])
    });
    let wr =
        fin([0.0, (l.wins as f64) / (l.trades_closed.max(1) as f64)]
            [usize::from(l.trades_closed > 0)]);
    let mr = [0, l.manual_reserve_e8()][usize::from(l.arm.is_manual())];
    let wm = [0, l.manual_win_mod5()][usize::from(l.arm.is_manual())];
    let hist_mtm = fin(((eq.saturating_sub(l.initial_wallet_e8)) as f64
        / l.initial_wallet_e8.max(1) as f64)
        * 100.0);
    Ok(ArmMetricsSnapshot {
        arm: l.arm,
        tier: l.tier,
        wallet_e8: l.wallet_e8,
        equity_mtm_e8: eq,
        unrealized_pnl_e8: upnl,
        realized_net_e8: net,
        fees_e8: l.cumulative_fees_e8,
        funding_e8: l.cumulative_funding_e8,
        max_abs_drift_e8: l.max_abs_drift_e8,
        trades_closed: l.trades_closed,
        wins: l.wins,
        losses: l.losses,
        win_rate: wr,
        avg_win_usd: usd(l.sum_wins_e8, l.wins, e8),
        avg_loss_usd: usd(l.sum_losses_e8, l.losses, e8),
        active_slots: tot,
        active_longs: nl,
        active_shorts: ns,
        resting_entries,
        zombies_open: zombies_override.unwrap_or(tot),
        liquidations_count: l.liquidations_count,
        queue_aborts_count: l.queue_aborts_count,
        tranche_collapse_count: l.tranche_collapse_count,
        skipped_min_notional_count: l.skipped_min_notional_count,
        mae_p95_bps: mae.quantile(0.95),
        mae_p99_bps: mae.quantile(0.99),
        hold_median_secs: hold.quantile(0.50),
        hold_p95_secs: hold.quantile(0.95),
        markout_1s_bps: mk.mean_bps(0),
        markout_5s_bps: mk.mean_bps(1),
        markout_15s_bps: mk.mean_bps(2),
        veto_breakdown: l.veto_breakdown,
        manual_reserve_e8: mr,
        manual_reserve_usd: manual_reserve_usd_f64(mr),
        manual_win_mod5: wm,
        cycles_completed: 0,
        target_bps: 0,
        cycle_flush: None,
        cycle_start_w_op_e8: l.initial_wallet_e8,
        cycle_start_w_op_usd: fin((l.initial_wallet_e8 as f64) / e8),
        cycle_realized_net_e8: net,
        cycle_realized_net_usd: fin((net as f64) / e8),
        cycle_mtm_pct: hist_mtm,
        cycle_trades_closed: l.trades_closed,
        cycle_win_rate_pct: fin(wr * 100.0),
        cycle_liquidations: l.liquidations_count,
        cycle_a24_vetoes: l.veto_breakdown.storm_shield,
        cycle_dd_vetoes: l.veto_breakdown.dir_drift,
        stale_entry_cancels_count: l.stale_entry_cancels_count,
        post_only_rejects_count: l.post_only_rejects_count,
        cycle_peak_realizable_gain_e8: 0,
        cycle_peak_ts_ns: 0,
        cycle_min_realizable_gain_e8: 0,
        cycle_min_ratio_post24h_bps: None,
    })
}

pub(crate) fn build_arm_snap_cf(
    l: &PortfolioLedger,
    re: usize,
    qs: (&RingQuantileBuffer, &RingQuantileBuffer, &MarkoutTracker),
    bz: (&BTreeMap<String, (i64, i64)>, Option<usize>),
    cf: Option<CycleFlushTelemetry>,
    cv: CycleCurrentView,
) -> Result<ArmMetricsSnapshot, DomainError> {
    let mut s = build_arm_snapshot(l, re, qs.0, qs.1, qs.2, bz.0, bz.1)?;
    if let Some(c) = cf.as_ref() {
        s.cycles_completed = c.cycles_completed;
        s.target_bps = u32::try_from(c.target_bps.max(0)).unwrap_or(u32::MAX);
    }
    s.cycle_flush = cf;
    s.cycle_start_w_op_e8 = cv.cycle_start_w_op_e8;
    s.cycle_start_w_op_usd = cv.cycle_start_w_op_usd;
    s.cycle_realized_net_e8 = cv.cycle_realized_net_e8;
    s.cycle_realized_net_usd = cv.cycle_realized_net_usd;
    s.cycle_mtm_pct = cv.cycle_mtm_pct;
    s.cycle_trades_closed = cv.cycle_trades_closed;
    s.cycle_win_rate_pct = cv.cycle_win_rate_pct;
    s.cycle_liquidations = cv.cycle_liquidations;
    s.cycle_a24_vetoes = cv.cycle_a24_vetoes;
    s.cycle_dd_vetoes = cv.cycle_dd_vetoes;
    s.cycle_peak_realizable_gain_e8 = cv.cycle_peak_realizable_gain_e8;
    s.cycle_peak_ts_ns = cv.cycle_peak_ts_ns;
    s.cycle_min_realizable_gain_e8 = cv.cycle_min_realizable_gain_e8;
    s.cycle_min_ratio_post24h_bps = cv.cycle_min_ratio_post24h_bps;
    Ok(s)
}

pub(crate) fn extract_tier_vault_fields(
    t: CapitalTier,
    tr: Option<&TreasurySnapshot>,
    cf: Option<&CycleFlushTelemetry>,
) -> (i128, i128, i128, String, u64) {
    if let Some(x) = tr {
        return (
            x.vault_locked_e8,
            x.compound_e8,
            x.effective_clip_e8,
            x.phase.as_str().into(),
            x.sweeps_count,
        );
    }
    let Some(c) = cf else {
        return (0, 0, t.target_clip_e8(), "None".into(), 0);
    };
    let comp = c.w_op_e8.saturating_sub(t.initial_wallet_e8()).max(0);
    let clip = c.w_op_e8.saturating_mul(CLIP_NUM) / CLIP_DEN;
    (
        c.vault_locked_e8,
        comp,
        clip,
        c.cycle_state.clone(),
        c.cycles_completed,
    )
}
