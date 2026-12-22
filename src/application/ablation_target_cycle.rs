use std::collections::{BTreeMap, BTreeSet};

use crate::application::ablation_fifo::FifoDualClockEngine;
use crate::application::ablation_hooks::bbo_px;
use crate::application::ablation_ledger::PortfolioLedger;
use crate::application::ablation_ledger_ops::BookMap;
use crate::application::ablation_manual_state::collect_fifo_symbols;
use crate::application::ablation_telemetry::LedgerClose;
use crate::application::ablation_v43_sensors::{
    capture_exit_micro_snap, resolve_exit_queue_wait_ms,
};
use crate::domain::cycle_flush_types::{
    ratio_bps_ceil, ratio_pct_f64, CycleFlushEvent, CycleFlushTelemetry, CycleFlushVariant,
    CyclePhase, NS_PER_HOUR, NS_PER_SEC,
};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals::SignalEngine;
use crate::domain::signals::ablation_types::ExitReason;

type Res<T> = Result<T, DomainError>;

/// Zero-alloc fixed-layout state for Target-MTM-All cycle flushing (`128 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct TargetCycleState {
    pub w0_e8: i128,
    pub cycle_start_w_op_e8: i128,
    pub vault_locked_e8: i128,
    pub liq_debt_e8: i128,
    pub cycle_op_gain_e8: i128,
    pub last_realizable_e8: i128,
    pub cycle_start_ts_ns: i64,
    pub cycles_completed: u64,
    pub target_bps: i64,
    pub last_flush_ts_ns: i64,
}
const _: () = assert!(std::mem::size_of::<TargetCycleState>() == 128);

/// Causal Target-MTM-All controller closing 100% of positions on `E_realizable >= Target_E8`.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TargetCycleController {
    pub state: TargetCycleState,
    pub cumulative_debt_paid_e8: i128,
    pub sweep_to_vault: bool,
}

impl TargetCycleController {
    #[must_use]
    pub const fn new(w0_e8: i128, target_bps: i64, start_ts_ns: i64) -> Self {
        Self {
            state: TargetCycleState {
                w0_e8,
                cycle_start_w_op_e8: w0_e8,
                vault_locked_e8: 0,
                liq_debt_e8: 0,
                cycle_op_gain_e8: 0,
                last_realizable_e8: w0_e8,
                cycle_start_ts_ns: start_ts_ns,
                cycles_completed: 0,
                target_bps,
                last_flush_ts_ns: 0,
            },
            cumulative_debt_paid_e8: 0,
            sweep_to_vault: true,
        }
    }

    #[must_use]
    pub const fn with_sweep_to_vault(mut self, sweep: bool) -> Self {
        self.sweep_to_vault = sweep;
        self
    }

    pub fn ensure_started(&mut self, ts_ns: i64) {
        if self.state.cycle_start_ts_ns <= 0 && ts_ns > 0 {
            self.state.cycle_start_ts_ns = ts_ns;
        }
    }

    /// Computes exact integer target equity `W_base + floor(W_base * target_bps / 10_000)`.
    #[must_use]
    pub fn compute_target_e8(w0_e8: i128, cycle_start_w_op_e8: i128, target_bps: i64) -> i128 {
        let w_base = w0_e8.max(cycle_start_w_op_e8);
        let gain = if w_base > 0 && target_bps > 0 {
            w_base.saturating_mul(i128::from(target_bps)) / 10_000
        } else {
            0
        };
        w_base.saturating_add(gain)
    }

    /// Computes `(E_realizable, W_op, uPnL_MTM)` using BBO exit price minus VIP-0 ceil taker fee.
    pub fn compute_realizable_equity_e8(
        ledger: &PortfolioLedger,
        books: &BookMap,
    ) -> Res<(i128, i128, i128)> {
        let w_op_e8 = ledger.wallet_e8;
        let u_pnl_e8 = ledger.compute_unrealized_mtm_e8(books)?;
        let e_realizable = w_op_e8
            .checked_add(u_pnl_e8)
            .ok_or(DomainError::ArithmeticOverflow("realizable_equity_e8"))?;
        Ok((e_realizable, w_op_e8, u_pnl_e8))
    }

    /// Records isolated liquidation debt or operational net PnL on trade closure.
    pub fn on_trade_closed(&mut self, net_pnl_e8: i128, reason: ExitReason) {
        if reason == ExitReason::IsolatedLiquidation {
            if self.sweep_to_vault {
                self.state.liq_debt_e8 = self
                    .state
                    .liq_debt_e8
                    .saturating_add(net_pnl_e8.saturating_neg().max(0));
            }
        } else if reason != ExitReason::CycleTargetFlush {
            self.state.cycle_op_gain_e8 = self.state.cycle_op_gain_e8.saturating_add(net_pnl_e8);
        }
    }

    /// Evaluates target equity trigger and performs atomic ALL close + Carve-Out + NET_50_50 sweep.
    #[allow(clippy::too_many_arguments)]
    pub fn step<F>(
        &mut self,
        ts: (i64, i64),
        ledger: &mut PortfolioLedger,
        books: &BookMap,
        fifo: &mut FifoDualClockEngine,
        green_tp: &mut BTreeMap<String, (u64, f64)>,
        taker_sent: &mut BTreeSet<String>,
        sig_eng: &SignalEngine,
        mut on_closed: F,
    ) -> Res<Option<CycleFlushEvent>>
    where
        F: FnMut(&PortfolioLedger, LedgerClose) -> Res<()>,
    {
        let ts_ns = ts.0;
        self.ensure_started(ts_ns);
        let (e_realizable, _, _) = Self::compute_realizable_equity_e8(ledger, books)?;
        self.state.last_realizable_e8 = e_realizable;
        let w_base = self.state.w0_e8.max(self.state.cycle_start_w_op_e8);
        let target_e8 = Self::compute_target_e8(self.state.w0_e8, w_base, self.state.target_bps);
        self.state.cycle_op_gain_e8 = e_realizable.saturating_sub(w_base);
        if e_realizable < target_e8 {
            return Ok(None);
        }

        let mut closed_positions = 0usize;
        let syms: Vec<String> = ledger.positions.keys().cloned().collect();
        let fifo_syms = collect_fifo_symbols(fifo, &syms);
        for sym in &syms {
            let _ = fifo.cancel_all_for_symbol(sym, false, ts.0, ts.1);
            let _ = fifo.cancel_all_for_symbol(sym, true, ts.0, ts.1);
            let Some((exit_px, qty)) = ledger
                .positions
                .get(sym)
                .map(|p| (bbo_px(books, p), p.qty_e8))
            else {
                continue;
            };
            if let Some(mut rec) = ledger.apply_exit_fill(
                sym,
                exit_px,
                qty,
                true,
                ts_ns,
                ExitReason::CycleTargetFlush,
            )? {
                let st = sig_eng.symbol_state(sym);
                rec.record.exit_snap = capture_exit_micro_snap(st, rec.record.side, ts_ns);
                rec.record.exit_queue_wait_ms =
                    resolve_exit_queue_wait_ms(ExitReason::CycleTargetFlush, true, 0);
                on_closed(ledger, rec)?;
                closed_positions = closed_positions.saturating_add(1);
            }
        }
        for sym in fifo_syms {
            let _ = fifo.cancel_all_for_symbol(&sym, false, ts.0, ts.1);
            let _ = fifo.cancel_all_for_symbol(&sym, true, ts.0, ts.1);
        }
        green_tp.clear();
        taker_sent.clear();
        if !ledger.positions.is_empty() || ledger.compute_unrealized_mtm_e8(books)? != 0 {
            return Err(DomainError::InvalidStatParam("target_cycle_unclosed"));
        }

        let w_op_post = ledger.wallet_e8;
        let net_gain = w_op_post.saturating_sub(w_base).max(0);
        let (liq_debt_paid, vault_swept) = if self.sweep_to_vault {
            let paid = net_gain.min(self.state.liq_debt_e8.max(0));
            self.state.liq_debt_e8 = self.state.liq_debt_e8.saturating_sub(paid);
            self.cumulative_debt_paid_e8 = self.cumulative_debt_paid_e8.saturating_add(paid);
            let half = net_gain.saturating_sub(paid) / 2;
            let max_above_w0 = w_op_post.saturating_sub(self.state.w0_e8).max(0);
            let sw = [0, half.min(max_above_w0)][usize::from(w_op_post > self.state.w0_e8)];
            (paid, sw)
        } else {
            (0, 0)
        };
        ledger.apply_cycle_vault_transfer(vault_swept)?;
        self.state.vault_locked_e8 = self.state.vault_locked_e8.saturating_add(vault_swept);

        let w_op_post_sweep = ledger.wallet_e8;
        let st0 =
            [ts_ns, self.state.cycle_start_ts_ns][usize::from(self.state.cycle_start_ts_ns > 0)];
        let cycle_elapsed_secs = (ts_ns.saturating_sub(st0).max(0) as f64) / (NS_PER_SEC as f64);
        self.state.cycles_completed = self.state.cycles_completed.saturating_add(1);
        self.state.cycle_start_ts_ns = ts_ns;
        self.state.cycle_op_gain_e8 = 0;
        self.state.cycle_start_w_op_e8 = self.state.w0_e8.max(w_op_post_sweep);
        self.state.last_flush_ts_ns = ts_ns;
        self.state.last_realizable_e8 = w_op_post_sweep;

        let gain_vs_base = e_realizable.saturating_sub(w_base);
        let raw_pct = if w_base > 0 {
            ((gain_vs_base as f64) / (w_base as f64)) * 100.0
        } else {
            0.0
        };
        let ratio_pct = [0.0, raw_pct.clamp(0.0, 9999.99)][usize::from(raw_pct.is_finite())];
        let net_post_e8 = w_op_post.saturating_sub(w_base);
        Ok(Some(CycleFlushEvent {
            ts_ns,
            variant: CycleFlushVariant::TargetMtmAll,
            cycle_num: self.state.cycles_completed,
            cycle_elapsed_secs,
            g_cycle_e8: gain_vs_base,
            cycle_op_gain_e8: net_gain,
            actual_red_cost_e8: 0,
            net_post_e8,
            liq_debt_e8: self.state.liq_debt_e8,
            debt_paid_e8: liq_debt_paid,
            vault_transfer_e8: vault_swept,
            capital_retained_e8: net_post_e8.saturating_sub(vault_swept),
            op_wallet_after_e8: w_op_post_sweep,
            vault_locked_after_e8: ledger.vault_locked_e8(),
            reds_closed: closed_positions,
            babies_spared: 0,
            taker_fills: closed_positions as u64,
            theta_pct: (self.state.target_bps as f64) / 100.0,
            ratio_pct,
            drift_e8: ledger.drift_e8()?,
            target_bps: self.state.target_bps,
            cycle_start_w_op_e8: w_base,
            realizable_equity_e8: e_realizable,
        }))
    }

    /// Builds read-only cycle-flush telemetry for the active Target-MTM-All cycle.
    pub fn telemetry(
        &self,
        ledger: &PortfolioLedger,
        books: &BookMap,
        ts_ns: i64,
    ) -> Res<CycleFlushTelemetry> {
        let (realizable_equity_e8, w_op_e8, _) = Self::compute_realizable_equity_e8(ledger, books)?;
        let w_base = self.state.w0_e8.max(self.state.cycle_start_w_op_e8);
        let target_e8 = Self::compute_target_e8(self.state.w0_e8, w_base, self.state.target_bps);
        let gain_e8 = realizable_equity_e8.saturating_sub(w_base);
        let (mut reds_count, mut red_close_cost_e8) = (0usize, 0i128);
        for p in ledger.positions.values() {
            let (_, u) = ledger.position_mtm_e8(p, books)?;
            if u < 0 {
                reds_count += 1;
                red_close_cost_e8 = red_close_cost_e8.saturating_add(-u);
            }
        }
        let st0 = self.state.cycle_start_ts_ns;
        let cycle_start_ts_ns = [ts_ns.max(0), st0][usize::from(st0 > 0)];
        let elapsed_ns = ts_ns.saturating_sub(cycle_start_ts_ns).max(0);
        Ok(CycleFlushTelemetry {
            variant: CycleFlushVariant::TargetMtmAll,
            cycle_state: CyclePhase::TargetArmed.as_str().to_owned(),
            cycle_start_ts_ns,
            cycle_elapsed_secs: (elapsed_ns as f64) / (NS_PER_SEC as f64),
            cycle_elapsed_h: (elapsed_ns as f64) / (NS_PER_HOUR as f64),
            cycle_op_gain_e8: gain_e8,
            liq_debt_e8: self.state.liq_debt_e8,
            debt_paid_e8: self.cumulative_debt_paid_e8,
            g_min_e8: target_e8.saturating_sub(w_base),
            red_positions_count: reds_count,
            babies_spared: 0,
            red_close_cost_e8,
            ratio_bps: ratio_bps_ceil(red_close_cost_e8, gain_e8),
            ratio_pct: ratio_pct_f64(red_close_cost_e8, gain_e8),
            theta_bps: Some(self.state.target_bps),
            theta_pct: (self.state.target_bps as f64) / 100.0,
            cycles_completed: self.state.cycles_completed,
            limbo_secs: 0.0,
            limbo_hours: 0.0,
            vault_locked_e8: ledger.vault_locked_e8(),
            w_op_e8,
            target_bps: self.state.target_bps,
            cycle_start_w_op_e8: w_base,
            target_e8,
            realizable_equity_e8,
        })
    }
}
