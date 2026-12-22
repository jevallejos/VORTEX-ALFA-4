use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::application::ablation_fifo::FifoDualClockEngine;
use crate::application::ablation_fifo_types::WireAction;
use crate::application::ablation_hooks::bbo_px;
use crate::application::ablation_ledger::{PortfolioLedger, Res};
use crate::application::ablation_ledger_ops::BookMap;
use crate::application::ablation_target_cycle::TargetCycleController;
use crate::application::ablation_telemetry::LedgerClose;
use crate::application::ablation_v43_sensors::{
    capture_exit_micro_snap, resolve_exit_queue_wait_ms,
};
use crate::domain::arms::SymbolMask;
use crate::domain::cycle_flush::{
    ratio_bps_ceil, ratio_pct_f64, CycleFlushEvent, CycleFlushTelemetry, CycleFlushVariant,
    CyclePhase, NS_PER_HOUR, NS_PER_SEC,
};
use crate::domain::signals::ablation_signals::SignalEngine;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier, ExitReason};
use crate::domain::types::Side;

pub const MANUAL_COOLDOWN_NS: i64 = 1_800_000_000_000;
pub const MANUAL_CMD_RING_CAP: usize = 256;
pub const MANUAL_POLL_INTERVAL_NS: i64 = 1_000_000_000;

/// Fixed-layout C ABI state for an isolated `M4Manual` cycle controller (`128 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct ManualCycleState {
    pub w0_e8: i128,
    pub cycle_start_w_op_e8: i128,
    pub liq_debt_e8: i128,
    pub cumulative_debt_paid_e8: i128,
    pub vault_locked_e8: i128,
    pub cycle_realized_net_e8: i128,
    pub cycle_start_ts_ns: i64,
    pub last_flush_ts_ns: i64,
    pub cycles_completed: u64,
    pub _pad: u64,
}
const _: () = assert!(std::mem::size_of::<ManualCycleState>() == 128);

/// Per-`(symbol, side)` 30-minute cooldown table exclusive to one `M4Manual` tier (`1024 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct ManualCooldownTable {
    pub until_ns: [[i64; 2]; SymbolMask::MAX_SYMBOLS],
}
const _: () = assert!(std::mem::size_of::<ManualCooldownTable>() == 1024);

impl Default for ManualCooldownTable {
    fn default() -> Self {
        Self::new()
    }
}

impl ManualCooldownTable {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            until_ns: [[0; 2]; SymbolMask::MAX_SYMBOLS],
        }
    }
    pub fn arm_side(&mut self, sym_idx: usize, side: Side, now_ns: i64) {
        if sym_idx < SymbolMask::MAX_SYMBOLS && now_ns > 0 {
            let si = usize::from(side != Side::Long);
            let until = now_ns.saturating_add(MANUAL_COOLDOWN_NS);
            self.until_ns[sym_idx][si] = self.until_ns[sym_idx][si].max(until);
        }
    }
    #[must_use]
    pub fn is_blocked(&self, sym_idx: usize, side: Side, now_ns: i64) -> bool {
        if sym_idx >= SymbolMask::MAX_SYMBOLS || now_ns <= 0 {
            return false;
        }
        let until = self.until_ns[sym_idx][usize::from(side != Side::Long)];
        until > 0 && now_ns < until
    }
}

/// Zero-alloc fixed 256-entry ring buffer for idempotent `cmd_id` deduplication (`2088 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct ManualCmdDedupRing {
    pub ids: [u64; MANUAL_CMD_RING_CAP],
    pub occupied: [u64; 4],
    pub cursor: u64,
}
const _: () = assert!(std::mem::size_of::<ManualCmdDedupRing>() == 2088);

impl Default for ManualCmdDedupRing {
    fn default() -> Self {
        Self::new()
    }
}

impl ManualCmdDedupRing {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            ids: [0; MANUAL_CMD_RING_CAP],
            occupied: [0; 4],
            cursor: 0,
        }
    }
    #[must_use]
    pub fn contains(&self, key: u64) -> bool {
        for slot in 0..MANUAL_CMD_RING_CAP {
            let active = ((self.occupied[slot >> 6] >> (slot & 63)) & 1) != 0;
            if active && self.ids[slot] == key {
                return true;
            }
        }
        false
    }
    pub fn record(&mut self, key: u64) {
        let slot = (self.cursor as usize) & (MANUAL_CMD_RING_CAP - 1);
        self.ids[slot] = key;
        self.occupied[slot >> 6] |= 1u64 << (slot & 63);
        self.cursor = self.cursor.wrapping_add(1);
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ManualCommandAckRecord {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub cmd_id: String,
    pub action: String,
    pub symbol: Option<String>,
    pub side: Option<Side>,
    pub trade_id: Option<u64>,
    pub closed_count: usize,
    pub exit_px_e8: Option<i64>,
    pub realized_net_e8: i128,
    pub cooldown_until_ns: Option<i64>,
    pub cycles_completed: Option<u64>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ManualCommandRejectedRecord {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub requested_arm: String,
    pub tier: Option<String>,
    pub cmd_id: String,
    pub action: String,
    pub symbol: Option<String>,
    pub side: Option<String>,
    pub reason: String,
}

#[derive(Clone, Debug)]
pub struct ManualCycleController {
    pub state: ManualCycleState,
}

impl ManualCycleController {
    #[must_use]
    pub const fn new(w0_e8: i128) -> Self {
        Self {
            state: ManualCycleState {
                w0_e8,
                cycle_start_w_op_e8: w0_e8,
                liq_debt_e8: 0,
                cumulative_debt_paid_e8: 0,
                vault_locked_e8: 0,
                cycle_realized_net_e8: 0,
                cycle_start_ts_ns: 0,
                last_flush_ts_ns: 0,
                cycles_completed: 0,
                _pad: 0,
            },
        }
    }
    pub fn ensure_started(&mut self, ts_ns: i64) {
        if self.state.cycle_start_ts_ns == 0 && ts_ns > 0 {
            self.state.cycle_start_ts_ns = ts_ns;
        }
    }
    pub fn on_trade_closed(&mut self, net_pnl_e8: i128, reason: ExitReason) {
        if reason == ExitReason::IsolatedLiquidation {
            self.state.liq_debt_e8 = self
                .state
                .liq_debt_e8
                .saturating_add(net_pnl_e8.saturating_neg().max(0));
        } else if reason != ExitReason::ManualCycleFlush {
            self.state.cycle_realized_net_e8 =
                self.state.cycle_realized_net_e8.saturating_add(net_pnl_e8);
        }
    }
    pub fn close_all_and_flush<F>(
        &mut self,
        ts: (i64, i64),
        ledger: &mut PortfolioLedger,
        books: &BookMap,
        sig_eng: &SignalEngine,
        mut on_closed: F,
    ) -> Res<(CycleFlushEvent, Vec<String>)>
    where
        F: FnMut(&PortfolioLedger, LedgerClose) -> Res<()>,
    {
        let ts_ns = ts.0;
        self.ensure_started(ts_ns);
        let w_base = self.state.w0_e8.max(self.state.cycle_start_w_op_e8);
        let (e_real, _, _) = TargetCycleController::compute_realizable_equity_e8(ledger, books)?;
        let syms: Vec<String> = ledger.positions.keys().cloned().collect();
        let mut closed_cnt = 0usize;
        for sym in &syms {
            let Some(pos) = ledger.positions.get(sym) else {
                continue;
            };
            let (q, px) = (pos.qty_e8, bbo_px(books, pos));
            let rsn = ExitReason::ManualCycleFlush;
            if let Some(mut rec) = ledger.apply_exit_fill(sym, px, q, true, ts_ns, rsn)? {
                rec.record.exit_snap =
                    capture_exit_micro_snap(sig_eng.symbol_state(sym), rec.record.side, ts_ns);
                rec.record.exit_queue_wait_ms = resolve_exit_queue_wait_ms(rsn, true, 0);
                on_closed(ledger, rec)?;
                closed_cnt += 1;
            }
        }
        if !ledger.positions.is_empty() || ledger.compute_unrealized_mtm_e8(books)? != 0 {
            return Err(crate::domain::error::DomainError::InvalidStatParam(
                "manual_cycle_unclosed",
            ));
        }
        let w_post = ledger.wallet_e8;
        let net_gain = w_post.saturating_sub(w_base).max(0);
        let debt_paid = net_gain.min(self.state.liq_debt_e8.max(0));
        self.state.liq_debt_e8 = self.state.liq_debt_e8.saturating_sub(debt_paid);
        self.state.cumulative_debt_paid_e8 =
            self.state.cumulative_debt_paid_e8.saturating_add(debt_paid);
        let half = net_gain.saturating_sub(debt_paid) / 2;
        let max_above = w_post.saturating_sub(self.state.w0_e8).max(0);
        let swept = [0, half.min(max_above)][usize::from(w_post > self.state.w0_e8)];
        ledger.apply_cycle_vault_transfer(swept)?;
        self.state.vault_locked_e8 = self.state.vault_locked_e8.saturating_add(swept);
        let w_sweep = ledger.wallet_e8;
        let st0 =
            [ts_ns, self.state.cycle_start_ts_ns][usize::from(self.state.cycle_start_ts_ns > 0)];
        let elapsed_secs = (ts_ns.saturating_sub(st0).max(0) as f64) / (NS_PER_SEC as f64);
        self.state.cycles_completed = self.state.cycles_completed.saturating_add(1);
        (
            self.state.cycle_start_ts_ns,
            self.state.cycle_realized_net_e8,
            self.state.last_flush_ts_ns,
        ) = (ts_ns, 0, ts_ns);
        self.state.cycle_start_w_op_e8 = self.state.w0_e8.max(w_sweep);
        let net_post = w_post.saturating_sub(w_base);
        let ev = CycleFlushEvent {
            ts_ns,
            variant: CycleFlushVariant::Manual,
            cycle_num: self.state.cycles_completed,
            cycle_elapsed_secs: elapsed_secs,
            g_cycle_e8: e_real.saturating_sub(w_base),
            cycle_op_gain_e8: net_gain,
            actual_red_cost_e8: 0,
            net_post_e8: net_post,
            liq_debt_e8: self.state.liq_debt_e8,
            debt_paid_e8: debt_paid,
            vault_transfer_e8: swept,
            capital_retained_e8: net_post.saturating_sub(swept),
            op_wallet_after_e8: w_sweep,
            vault_locked_after_e8: ledger.vault_locked_e8(),
            reds_closed: closed_cnt,
            babies_spared: 0,
            taker_fills: closed_cnt as u64,
            theta_pct: 0.0,
            ratio_pct: 0.0,
            drift_e8: ledger.drift_e8()?,
            target_bps: 0,
            cycle_start_w_op_e8: w_base,
            realizable_equity_e8: e_real,
        };
        Ok((ev, syms))
    }
    pub fn telemetry(
        &self,
        ledger: &PortfolioLedger,
        books: &BookMap,
        ts_ns: i64,
    ) -> Res<CycleFlushTelemetry> {
        let (realizable_equity_e8, w_op_e8, _) =
            TargetCycleController::compute_realizable_equity_e8(ledger, books)?;
        let w_base = self.state.w0_e8.max(self.state.cycle_start_w_op_e8);
        let st0 = self.state.cycle_start_ts_ns;
        let cycle_start_ts_ns = [ts_ns.max(0), st0][usize::from(st0 > 0)];
        let elapsed_ns = ts_ns.saturating_sub(cycle_start_ts_ns).max(0);
        let (mut reds_count, mut red_close_cost_e8) = (0usize, 0i128);
        for p in ledger.positions.values() {
            let (_, u) = ledger.position_mtm_e8(p, books)?;
            if u < 0 {
                reds_count += 1;
                red_close_cost_e8 = red_close_cost_e8.saturating_add(-u);
            }
        }
        Ok(CycleFlushTelemetry {
            variant: CycleFlushVariant::Manual,
            cycle_state: CyclePhase::Manual.as_str().to_owned(),
            cycle_start_ts_ns,
            cycle_elapsed_secs: (elapsed_ns as f64) / (NS_PER_SEC as f64),
            cycle_elapsed_h: (elapsed_ns as f64) / (NS_PER_HOUR as f64),
            cycle_op_gain_e8: self.state.cycle_realized_net_e8,
            liq_debt_e8: self.state.liq_debt_e8,
            debt_paid_e8: self.state.cumulative_debt_paid_e8,
            g_min_e8: 0,
            red_positions_count: reds_count,
            babies_spared: 0,
            red_close_cost_e8,
            ratio_bps: ratio_bps_ceil(red_close_cost_e8, self.state.cycle_realized_net_e8),
            ratio_pct: ratio_pct_f64(red_close_cost_e8, self.state.cycle_realized_net_e8),
            theta_bps: None,
            theta_pct: 0.0,
            cycles_completed: self.state.cycles_completed,
            limbo_secs: 0.0,
            limbo_hours: 0.0,
            vault_locked_e8: ledger.vault_locked_e8(),
            w_op_e8,
            target_bps: 0,
            cycle_start_w_op_e8: w_base,
            target_e8: 0,
            realizable_equity_e8,
        })
    }
}

pub(crate) fn collect_fifo_symbols(fifo: &FifoDualClockEngine, syms: &[String]) -> Vec<String> {
    let mut set: BTreeSet<String> = syms.iter().cloned().collect();
    set.extend(fifo.resting_orders().map(|o| o.symbol.clone()));
    for cmd in fifo.in_flight() {
        match &cmd.action {
            WireAction::Place(p) => _ = set.insert(p.symbol.clone()),
            WireAction::TakerClose { symbol, .. } => _ = set.insert(symbol.clone()),
            _ => {}
        }
    }
    set.into_iter().collect()
}
