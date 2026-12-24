use crate::application::ablation_cycle_flush::CycleFlushController;
use crate::application::ablation_ledger::PortfolioLedger;
use crate::application::ablation_policy::BboMap;
use crate::domain::cycle_flush::*;
use crate::domain::error::DomainError;
use crate::domain::types::SCALE_E8;

const E8: f64 = SCALE_E8 as f64;
type Res<T> = Result<T, DomainError>;
type Ext = CycleExtremaState;
type CfEv = CycleFlushEvent;
type Ledger = PortfolioLedger;

fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}
fn ratio_u32(l_mat_e8: i128, g_e8: i128) -> Option<u32> {
    ratio_bps_ceil(l_mat_e8, g_e8).map(|r| u32::try_from(r.max(0)).unwrap_or(u32::MAX))
}
fn real_gain(l: &Ledger, b: &BboMap, wb: i128) -> Res<i128> {
    Ok(l.wallet_e8
        .saturating_add(l.compute_unrealized_mtm_e8(b)?)
        .saturating_sub(wb))
}

/// Zero-alloc fixed-layout baseline counters snapshotted at each cycle close (`64 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub struct CycleBaselineCounters {
    pub base_realized_net_e8: i128,
    pub base_trades_closed: u64,
    pub base_wins: u64,
    pub base_liquidations: u64,
    pub base_a24_vetoes: u64,
    pub base_dd_vetoes: u64,
    pub _pad: u64,
}
const _: () = assert!(std::mem::size_of::<CycleBaselineCounters>() <= 64);

/// Monotonic cumulative ledger totals used to compute exact per-cycle deltas.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub struct CycleTotalsSnapshot {
    pub trades_closed: u64,
    pub wins: u64,
    pub liquidations: u64,
    pub a24_vetoes: u64,
    pub dd_vetoes: u64,
    pub realized_net_e8: i128,
}

impl CycleTotalsSnapshot {
    pub fn from_ledger(ledger: &Ledger) -> Res<Self> {
        Ok(Self {
            trades_closed: ledger.trades_closed,
            wins: ledger.wins,
            liquidations: ledger.liquidations_count,
            a24_vetoes: ledger.veto_breakdown.storm_shield,
            dd_vetoes: ledger.veto_breakdown.dir_drift,
            realized_net_e8: ledger.realized_net_e8()?,
        })
    }
}

/// Zero-alloc fixed-layout 1 Hz per-cycle realizable gain & post-24h ratio extrema (`64 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct CycleExtremaState {
    pub cycle_peak_realizable_gain_e8: i128,
    pub cycle_min_realizable_gain_e8: i128,
    pub cycle_peak_ts_ns: i64,
    last_sample_sec: i64,
    pub cycle_min_ratio_post24h_bps: Option<u32>,
    initialized: bool,
}
const _: () = assert!(
    std::mem::size_of::<CycleExtremaState>() == 64
        && std::mem::size_of::<CycleExtremaState>() <= 64
);

impl Default for CycleExtremaState {
    fn default() -> Self {
        Self::new()
    }
}

impl CycleExtremaState {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            cycle_peak_realizable_gain_e8: 0,
            cycle_min_realizable_gain_e8: 0,
            cycle_peak_ts_ns: 0,
            last_sample_sec: i64::MIN,
            cycle_min_ratio_post24h_bps: None,
            initialized: false,
        }
    }
    #[must_use]
    pub const fn is_due_1hz(&self, ts_ns: i64) -> bool {
        ts_ns > 0 && (!self.initialized || (ts_ns / NS_PER_SEC) != self.last_sample_sec)
    }
    pub fn observe(&mut self, ts_ns: i64, gain_e8: i128, ratio_post24h_bps: Option<u32>) {
        if ts_ns <= 0 {
            return;
        }
        self.last_sample_sec = ts_ns / NS_PER_SEC;
        if !self.initialized {
            self.cycle_peak_realizable_gain_e8 = gain_e8;
            self.cycle_min_realizable_gain_e8 = gain_e8;
            (self.cycle_peak_ts_ns, self.initialized) = (ts_ns, true);
        } else {
            if gain_e8 > self.cycle_peak_realizable_gain_e8 {
                (self.cycle_peak_realizable_gain_e8, self.cycle_peak_ts_ns) = (gain_e8, ts_ns);
            }
            if gain_e8 < self.cycle_min_realizable_gain_e8 {
                self.cycle_min_realizable_gain_e8 = gain_e8;
            }
        }
        if let Some(r) = ratio_post24h_bps {
            let cur = self.cycle_min_ratio_post24h_bps;
            self.cycle_min_ratio_post24h_bps = Some(cur.map_or(r, |c| c.min(r)));
        }
    }
    pub fn reset_for_new_cycle(&mut self, ts_ns: i64, op_post_e8: i128, w_base_new_e8: i128) {
        let gp = op_post_e8.saturating_sub(w_base_new_e8).min(0);
        self.cycle_peak_realizable_gain_e8 = gp;
        self.cycle_min_realizable_gain_e8 = gp;
        (self.cycle_peak_ts_ns, self.last_sample_sec) = (ts_ns, ts_ns / NS_PER_SEC);
        (self.cycle_min_ratio_post24h_bps, self.initialized) = (None, true);
    }
    pub fn stamp_event_and_reset(&mut self, ev: &mut CfEv, op_post_e8: i128, w_base_new_e8: i128) {
        ev.cycle_peak_realizable_gain_e8 = self.cycle_peak_realizable_gain_e8;
        ev.cycle_peak_ts_ns = self.cycle_peak_ts_ns;
        ev.cycle_min_realizable_gain_e8 = self.cycle_min_realizable_gain_e8;
        ev.cycle_min_ratio_post24h_bps = self.cycle_min_ratio_post24h_bps;
        self.reset_for_new_cycle(ev.ts_ns, op_post_e8, w_base_new_e8);
    }
}

/// Active-cycle (or historical-for-Ref) metrics view emitted in `ArmMetricsSnapshot`.
#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct CycleCurrentView {
    pub cycle_start_w_op_e8: i128,
    pub cycle_start_w_op_usd: f64,
    pub cycle_realized_net_e8: i128,
    pub cycle_realized_net_usd: f64,
    pub cycle_mtm_pct: f64,
    pub cycle_trades_closed: u64,
    pub cycle_win_rate_pct: f64,
    pub cycle_liquidations: u64,
    pub cycle_a24_vetoes: u64,
    pub cycle_dd_vetoes: u64,
    pub cycle_peak_realizable_gain_e8: i128,
    pub cycle_peak_ts_ns: i64,
    pub cycle_min_realizable_gain_e8: i128,
    pub cycle_min_ratio_post24h_bps: Option<u32>,
}

impl CycleCurrentView {
    #[must_use]
    pub const fn with_extrema(mut self, ext: CycleExtremaState, is_cycle_arm: bool) -> Self {
        if is_cycle_arm {
            self.cycle_peak_realizable_gain_e8 = ext.cycle_peak_realizable_gain_e8;
            self.cycle_peak_ts_ns = ext.cycle_peak_ts_ns;
            self.cycle_min_realizable_gain_e8 = ext.cycle_min_realizable_gain_e8;
            self.cycle_min_ratio_post24h_bps = ext.cycle_min_ratio_post24h_bps;
        }
        self
    }
}

impl CycleBaselineCounters {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            base_realized_net_e8: 0,
            base_trades_closed: 0,
            base_wins: 0,
            base_liquidations: 0,
            base_a24_vetoes: 0,
            base_dd_vetoes: 0,
            _pad: 0,
        }
    }
    pub fn on_cycle_closed(&mut self, t: CycleTotalsSnapshot) {
        (self.base_realized_net_e8, self.base_trades_closed) = (t.realized_net_e8, t.trades_closed);
        (self.base_wins, self.base_liquidations) = (t.wins, t.liquidations);
        (self.base_a24_vetoes, self.base_dd_vetoes) = (t.a24_vetoes, t.dd_vetoes);
    }
    #[allow(clippy::too_many_arguments)]
    #[must_use]
    pub fn compute_view(
        &self,
        t: CycleTotalsSnapshot,
        op_w_e8: i128,
        upnl_e8: i128,
        w0_e8: i128,
        c_w_op_e8: i128,
        hist_mtm_pct_w0: f64,
        is_cycle_arm: bool,
    ) -> CycleCurrentView {
        let cyc = usize::from(is_cycle_arm);
        let b = [Self::new(), *self][cyc];
        let w_base = [w0_e8, w0_e8.max(c_w_op_e8)][cyc];
        let trades = t.trades_closed.saturating_sub(b.base_trades_closed);
        let wins = t.wins.saturating_sub(b.base_wins).min(trades);
        let net_e8 = t.realized_net_e8.saturating_sub(b.base_realized_net_e8);
        let num = op_w_e8.saturating_add(upnl_e8).saturating_sub(w_base) as f64;
        let cyc_mtm = [0.0, fin((num / w_base.max(1) as f64) * 100.0)][usize::from(w_base > 0)];
        let wr = [0.0, fin((wins as f64 / trades.max(1) as f64) * 100.0)][usize::from(trades > 0)];
        CycleCurrentView {
            cycle_start_w_op_e8: w_base,
            cycle_start_w_op_usd: fin(w_base as f64 / E8),
            cycle_realized_net_e8: net_e8,
            cycle_realized_net_usd: fin(net_e8 as f64 / E8),
            cycle_mtm_pct: [fin(hist_mtm_pct_w0), cyc_mtm][cyc],
            cycle_trades_closed: trades,
            cycle_win_rate_pct: wr,
            cycle_liquidations: t.liquidations.saturating_sub(b.base_liquidations),
            cycle_a24_vetoes: t.a24_vetoes.saturating_sub(b.base_a24_vetoes),
            cycle_dd_vetoes: t.dd_vetoes.saturating_sub(b.base_dd_vetoes),
            ..Default::default()
        }
    }
}

pub(crate) fn sample_arm_cycle_extrema(
    ext: &mut Ext,
    cf: Option<&CycleFlushController>,
    l: &Ledger,
    b: &BboMap,
    wb: i128,
    ts: i64,
) -> Res<()> {
    let gain = real_gain(l, b, wb)?;
    let mut ratio = None;
    if let Some(c) = cf.filter(|c| !c.flush_in_progress && c.state.cycle_op_gain_e8 > 0) {
        let st = &c.state;
        let v2 = st.variant == CycleFlushVariant::V2;
        if v2
            && st
                .cycle_start_ts_ns
                .is_some_and(|s| ts.saturating_sub(s) >= LOCKED_24H_NS)
        {
            let (_, _, _, l_mat) = CycleFlushController::scan_reds_into(l, b, ts, None)?;
            ratio = ratio_u32(l_mat, st.cycle_op_gain_e8);
        }
    }
    ext.observe(ts, gain, ratio);
    Ok(())
}

pub(crate) fn observe_v2_trigger_extrema(
    ext: &mut Ext,
    st: &CycleFlushState,
    l: &Ledger,
    b: &BboMap,
    ts: i64,
    l_mat: i128,
) -> Res<()> {
    let gain = real_gain(l, b, l.initial_wallet_e8.max(st.cycle_start_w_op_e8))?;
    let ok = st.variant == CycleFlushVariant::V2 && st.cycle_op_gain_e8 > 0;
    let ratio = ok.then(|| ratio_u32(l_mat, st.cycle_op_gain_e8)).flatten();
    ext.observe(ts, gain, ratio);
    Ok(())
}

pub(crate) fn finish_v2_cycle_extrema(ext: &mut Ext, ev: &mut CfEv, op: i128, wb: i128) {
    let pre = ev.realizable_equity_e8.saturating_add(ev.vault_transfer_e8);
    ext.observe(ev.ts_ns, pre.saturating_sub(ev.cycle_start_w_op_e8), None);
    ext.stamp_event_and_reset(ev, op, wb);
}

pub(crate) fn finish_target_or_manual_extrema(ext: &mut Ext, ev: &mut CfEv, op: i128, wb: i128) {
    ext.observe(ev.ts_ns, ev.g_cycle_e8, None);
    ext.stamp_event_and_reset(ev, op, wb);
}
