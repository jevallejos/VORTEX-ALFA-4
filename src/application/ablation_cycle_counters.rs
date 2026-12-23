use crate::application::ablation_ledger::PortfolioLedger;
use crate::domain::error::DomainError;
use crate::domain::types::SCALE_E8;

const E8: f64 = SCALE_E8 as f64;

fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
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
    pub fn from_ledger(ledger: &PortfolioLedger) -> Result<Self, DomainError> {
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

    pub fn on_cycle_closed(&mut self, totals: CycleTotalsSnapshot) {
        self.base_realized_net_e8 = totals.realized_net_e8;
        self.base_trades_closed = totals.trades_closed;
        self.base_wins = totals.wins;
        self.base_liquidations = totals.liquidations;
        self.base_a24_vetoes = totals.a24_vetoes;
        self.base_dd_vetoes = totals.dd_vetoes;
    }

    #[allow(clippy::too_many_arguments)]
    #[must_use]
    pub fn compute_view(
        &self,
        totals: CycleTotalsSnapshot,
        op_wallet_e8: i128,
        upnl_e8: i128,
        w0_e8: i128,
        cycle_start_w_op_e8: i128,
        hist_mtm_pct_w0: f64,
        is_cycle_arm: bool,
    ) -> CycleCurrentView {
        let cyc = usize::from(is_cycle_arm);
        let b = [Self::new(), *self][cyc];
        let w_base = [w0_e8, w0_e8.max(cycle_start_w_op_e8)][cyc];
        let trades = totals.trades_closed.saturating_sub(b.base_trades_closed);
        let wins = totals.wins.saturating_sub(b.base_wins).min(trades);
        let liqs = totals.liquidations.saturating_sub(b.base_liquidations);
        let a24 = totals.a24_vetoes.saturating_sub(b.base_a24_vetoes);
        let dd = totals.dd_vetoes.saturating_sub(b.base_dd_vetoes);
        let net_e8 = totals
            .realized_net_e8
            .saturating_sub(b.base_realized_net_e8);
        let e_real = op_wallet_e8.saturating_add(upnl_e8);
        let cyc_mtm = if w_base > 0 {
            fin(((e_real.saturating_sub(w_base)) as f64 / w_base as f64) * 100.0)
        } else {
            0.0
        };
        let mtm_pct = [fin(hist_mtm_pct_w0), cyc_mtm][cyc];
        let wr = [0.0, fin((wins as f64 / trades.max(1) as f64) * 100.0)][usize::from(trades > 0)];
        CycleCurrentView {
            cycle_start_w_op_e8: w_base,
            cycle_start_w_op_usd: fin(w_base as f64 / E8),
            cycle_realized_net_e8: net_e8,
            cycle_realized_net_usd: fin(net_e8 as f64 / E8),
            cycle_mtm_pct: mtm_pct,
            cycle_trades_closed: trades,
            cycle_win_rate_pct: wr,
            cycle_liquidations: liqs,
            cycle_a24_vetoes: a24,
            cycle_dd_vetoes: dd,
        }
    }
}
