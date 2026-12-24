use std::collections::{BTreeMap, BTreeSet};

use crate::application::ablation_cycle_counters::{observe_v2_trigger_extrema, CycleExtremaState};
use crate::application::ablation_fifo::{FifoDualClockEngine, WireAction};
pub(crate) use crate::application::ablation_hooks::manage_escape_step;
use crate::application::ablation_hooks::opp;
use crate::application::ablation_ledger::PortfolioLedger;
use crate::application::ablation_policy::{BboMap, Ts};
use crate::domain::cycle_flush::*;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::*;
use crate::domain::types::Side;
use ExitReason::{CycleFlushV2, CycleTargetFlush, IsolatedLiquidation};

pub type RedEntry = (String, Side, i64);

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct RedBookSummary {
    pub total_reds: usize,
    pub babies_spared: usize,
    pub mature_reds: Vec<RedEntry>,
    pub l_mat_e8: i128,
}

pub(crate) struct CycleFlushController {
    pub state: CycleFlushState,
    pub flush_in_progress: bool,
    pub flush_targets: BTreeSet<String>,
    pub flush_exit_cashflow_e8: i128,
    pub flush_taker_fills: u64,
    pub flush_reds_targeted: usize,
    pub flush_babies_spared: usize,
    pub flush_trigger_theta_pct: f64,
    pub flush_trigger_ratio_pct: f64,
    pub flush_open_count: usize,
    pub flush_green_count: usize,
    pub flush_gross_e8: i128,
    pub flush_taker_fee_e8: i128,
    pub last_cum_gross_e8: i128,
    pub last_cum_fees_e8: i128,
}

type Res<T> = Result<T, DomainError>;
type Fifo = FifoDualClockEngine;
type Gtp = BTreeMap<String, (u64, f64)>;
pub(crate) type FlushRt<'a> = (&'a mut Fifo, &'a mut BTreeSet<String>, &'a mut Gtp);

fn cancel_sym_all(fifo: &mut Fifo, gtp: &mut Gtp, sym: &str, ts: Ts) {
    fifo.cancel_all_for_symbol(sym, true, ts.0, ts.1);
    fifo.cancel_all_for_symbol(sym, false, ts.0, ts.1);
    gtp.remove(sym);
}

pub(crate) fn submit_taker_close(
    fifo: &mut Fifo,
    ts_set: &mut BTreeSet<String>,
    sym: &str,
    (side, qty_e8, reason): (Side, i64, ExitReason),
    ts: Ts,
) {
    ts_set.insert(sym.to_owned());
    let (symbol, tranche_idx) = (sym.to_owned(), 2);
    fifo.submit(
        WireAction::TakerClose {
            symbol,
            side,
            qty_e8,
            reason,
            tranche_idx,
        },
        ts.0,
        ts.1,
    );
}

impl CycleFlushController {
    #[must_use]
    pub fn new(variant: CycleFlushVariant) -> Self {
        Self::new_with_w0(variant, 0)
    }
    #[must_use]
    pub fn new_with_w0(variant: CycleFlushVariant, w0_e8: i128) -> Self {
        Self {
            state: CycleFlushState::new(variant).with_w0(w0_e8),
            flush_in_progress: false,
            flush_targets: BTreeSet::new(),
            flush_exit_cashflow_e8: 0,
            flush_taker_fills: 0,
            flush_reds_targeted: 0,
            flush_babies_spared: 0,
            flush_trigger_theta_pct: 0.0,
            flush_trigger_ratio_pct: 0.0,
            flush_open_count: 0,
            flush_green_count: 0,
            flush_gross_e8: 0,
            flush_taker_fee_e8: 0,
            last_cum_gross_e8: 0,
            last_cum_fees_e8: 0,
        }
    }
    #[must_use]
    pub fn is_flushing_symbol(&self, sym: &str) -> bool {
        self.flush_targets.contains(sym)
    }
    pub fn on_non_flush_close(&mut self, sym: &str) {
        self.flush_targets.remove(sym);
    }
    pub fn record_flush_fill(&mut self, sym: &str, pos_still_open: bool) {
        self.flush_taker_fills = self.flush_taker_fills.saturating_add(1);
        if !pos_still_open {
            self.flush_targets.remove(sym);
        }
    }
    pub fn collect_reds(l: &PortfolioLedger, b: &BboMap, now: i64) -> Res<RedBookSummary> {
        let mut mature_reds = Vec::new();
        let (total_reds, babies_spared, _, l_mat_e8) =
            Self::scan_reds_into(l, b, now, Some(&mut mature_reds))?;
        Ok(RedBookSummary {
            total_reds,
            babies_spared,
            mature_reds,
            l_mat_e8,
        })
    }
    pub(crate) fn scan_reds_into(
        l: &PortfolioLedger,
        books: &BboMap,
        now_ns: i64,
        mut out: Option<&mut Vec<RedEntry>>,
    ) -> Res<(usize, usize, usize, i128)> {
        let (mut total, mut babies, mut mature, mut l_mat_e8) = (0usize, 0usize, 0usize, 0i128);
        for p in l.positions.values() {
            let (_, u) = l.position_mtm_e8(p, books)?;
            if u < 0 {
                total += 1;
                let age_ns = now_ns.saturating_sub(p.entry_ts_ns).max(0);
                let enot = InstrumentSpecE8::notional_e8(p.entry_px_e8, p.qty_e8);
                if is_protected_baby_red(age_ns, u, enot) {
                    babies += 1;
                } else {
                    mature += 1;
                    l_mat_e8 = l_mat_e8.saturating_add(-u);
                    if let Some(ref mut v) = out {
                        v.push((p.symbol.clone(), p.side, p.qty_e8));
                    }
                }
            }
        }
        Ok((total, babies, mature, l_mat_e8))
    }
    pub fn step(
        &mut self,
        l: &mut PortfolioLedger,
        mut rt: FlushRt<'_>,
        ts: Ts,
        b: &BboMap,
        ext: &mut CycleExtremaState,
    ) -> Res<Option<CycleFlushEvent>> {
        if self.flush_in_progress {
            return self.step_executing(l, &mut rt, ts, b);
        }
        let (total_reds, _, mature_cnt, l_mat_e8) = Self::scan_reds_into(l, b, ts.0, None)?;
        let act = self
            .state
            .evaluate(ts.0, l.w_op_e8(), total_reds, mature_cnt, l_mat_e8, false);
        if act == CycleEvalAction::StartTakerExec {
            observe_v2_trigger_extrema(ext, &self.state, l, b, ts.0, l_mat_e8)?;
            let rb = Self::collect_reds(l, b, ts.0)?;
            return self.begin_flush(l, &mut rt, ts, b, rb);
        }
        Ok(None)
    }
    fn step_executing(
        &mut self,
        l: &mut PortfolioLedger,
        rt: &mut FlushRt<'_>,
        ts: Ts,
        b: &BboMap,
    ) -> Res<Option<CycleFlushEvent>> {
        self.flush_targets.retain(|s| l.positions.contains_key(s));
        if self.flush_targets.is_empty() {
            return self.finish_cycle_settlement(l, b, ts.0).map(Some);
        }
        let targets: Vec<String> = self.flush_targets.iter().cloned().collect();
        let rsn = self.state.variant.exit_reason();
        for sym in &targets {
            if let Some(p) = l.positions.get(sym) {
                if !rt.0.has_exit_activity(sym) && !rt.1.contains(sym) {
                    cancel_sym_all(rt.0, rt.2, sym, ts);
                    submit_taker_close(rt.0, rt.1, sym, (opp(p.side), p.qty_e8, rsn), ts);
                }
            }
        }
        Ok(None)
    }
    fn begin_flush(
        &mut self,
        l: &mut PortfolioLedger,
        rt: &mut FlushRt<'_>,
        ts: Ts,
        b: &BboMap,
        rb: RedBookSummary,
    ) -> Res<Option<CycleFlushEvent>> {
        let (w_op, v_lk, m_cnt) = (l.w_op_e8(), l.vault_locked_e8(), rb.mature_reds.len());
        let tm = self
            .state
            .telemetry(ts.0, w_op, v_lk, m_cnt, rb.babies_spared, rb.l_mat_e8);
        let open_cnt = l.positions.len();
        self.flush_trigger_theta_pct = tm.theta_pct;
        self.flush_trigger_ratio_pct = ratio_pct_f64(rb.l_mat_e8, self.state.cycle_op_gain_e8);
        (self.flush_reds_targeted, self.flush_babies_spared) = (m_cnt, rb.babies_spared);
        (self.flush_open_count, self.flush_green_count) =
            (open_cnt, open_cnt.saturating_sub(rb.total_reds));
        (self.flush_exit_cashflow_e8, self.flush_taker_fills) = (0, 0);
        (self.flush_gross_e8, self.flush_taker_fee_e8) = (0, 0);
        (self.last_cum_gross_e8, self.last_cum_fees_e8) =
            (l.cumulative_gross_pnl_e8, l.cumulative_fees_e8);
        if rb.mature_reds.is_empty() {
            self.flush_targets.clear();
            return self.finish_cycle_settlement(l, b, ts.0).map(Some);
        }
        self.flush_in_progress = true;
        self.flush_targets = rb.mature_reds.iter().map(|(s, _, _)| s.clone()).collect();
        let rsn = self.state.variant.exit_reason();
        for (sym, side, qty) in rb.mature_reds {
            cancel_sym_all(rt.0, rt.2, &sym, ts);
            submit_taker_close(rt.0, rt.1, &sym, (opp(side), qty, rsn), ts);
        }
        Ok(None)
    }
    pub fn finish_cycle_settlement(
        &mut self,
        l: &mut PortfolioLedger,
        b: &BboMap,
        ts_ns: i64,
    ) -> Res<CycleFlushEvent> {
        let g_before = self.state.cycle_op_gain_e8;
        let st0 = self.state.cycle_start_ts_ns.unwrap_or(ts_ns);
        let w_base = l.initial_wallet_e8.max(self.state.cycle_start_w_op_e8);
        let cset = self.state.settle_and_complete(
            ts_ns,
            l.initial_wallet_e8,
            l.wallet_e8,
            self.flush_exit_cashflow_e8,
        );
        l.apply_cycle_vault_transfer(cset.vault_transfer_e8)?;
        self.state.cycle_start_w_op_e8 = l.initial_wallet_e8.max(l.wallet_e8);
        let realizable_equity_e8 = l.wallet_e8.saturating_add(l.compute_unrealized_mtm_e8(b)?);
        let drift_e8 = l.drift_e8()?;
        let cycle_elapsed_secs = (ts_ns.saturating_sub(st0).max(0) as f64) / (NS_PER_SEC as f64);
        let st = self.state;
        let ev = CycleFlushEvent {
            ts_ns,
            variant: st.variant,
            cycle_num: st.cycles_completed,
            cycle_elapsed_secs,
            g_cycle_e8: g_before,
            cycle_op_gain_e8: g_before,
            actual_red_cost_e8: cset.actual_red_cost_e8,
            net_post_e8: cset.net_post_e8,
            liq_debt_e8: cset.liq_debt_after_e8,
            debt_paid_e8: cset.debt_paid_e8,
            vault_transfer_e8: cset.vault_transfer_e8,
            capital_retained_e8: cset.capital_retained_e8,
            op_wallet_after_e8: l.wallet_e8,
            vault_locked_after_e8: l.vault_locked_e8(),
            reds_closed: self.flush_reds_targeted,
            babies_spared: self.flush_babies_spared,
            taker_fills: self.flush_taker_fills,
            theta_pct: self.flush_trigger_theta_pct,
            ratio_pct: self.flush_trigger_ratio_pct,
            drift_e8,
            target_bps: 0,
            cycle_start_w_op_e8: w_base,
            realizable_equity_e8,
            open_count_at_flush: self.flush_open_count,
            green_count_at_flush: self.flush_green_count,
            taker_fee_paid_at_flush_e8: self.flush_taker_fee_e8,
            flush_gross_e8: self.flush_gross_e8,
            cycle_peak_realizable_gain_e8: 0,
            cycle_peak_ts_ns: 0,
            cycle_min_realizable_gain_e8: 0,
            cycle_min_ratio_post24h_bps: None,
        };
        *self = Self::new(st.variant);
        self.state = st;
        (self.last_cum_gross_e8, self.last_cum_fees_e8) =
            (l.cumulative_gross_pnl_e8, l.cumulative_fees_e8);
        Ok(ev)
    }
    pub fn telemetry(
        &self,
        l: &PortfolioLedger,
        b: &BboMap,
        ts_ns: i64,
    ) -> Res<CycleFlushTelemetry> {
        let ts = [self.state.last_eval_ts_ns.unwrap_or(0), ts_ns][usize::from(ts_ns > 0)];
        let (_, babies, mature, l_mat) = Self::scan_reds_into(l, b, ts, None)?;
        let (w, v) = (l.w_op_e8(), l.vault_locked_e8());
        let mut tm = self.state.telemetry(ts, w, v, mature, babies, l_mat);
        tm.cycle_start_w_op_e8 = l.initial_wallet_e8.max(self.state.cycle_start_w_op_e8);
        tm.realizable_equity_e8 = l.wallet_e8.saturating_add(l.compute_unrealized_mtm_e8(b)?);
        Ok(tm)
    }
}

pub(crate) fn on_ledger_fill(
    cf: Option<&mut CycleFlushController>,
    l: &PortfolioLedger,
    prev: i128,
    ex: Option<(&str, ExitReason, bool)>,
) -> Res<bool> {
    let fl = ex.is_some_and(|(_, r, _)| r == CycleFlushV2 || r == CycleTargetFlush);
    let Some(c) = cf else {
        return Ok(fl);
    };
    let is_liq = ex.is_some_and(|(_, r, _)| r == IsolatedLiquidation);
    let delta = l.realized_net_e8()? - prev;
    let (cg, cf_e8) = (l.cumulative_gross_pnl_e8, l.cumulative_fees_e8);
    let dg = cg.saturating_sub(c.last_cum_gross_e8);
    let df = cf_e8.saturating_sub(c.last_cum_fees_e8);
    (c.last_cum_gross_e8, c.last_cum_fees_e8) = (cg, cf_e8);
    if fl {
        c.flush_exit_cashflow_e8 = c.flush_exit_cashflow_e8.saturating_add(delta);
        c.flush_gross_e8 = c.flush_gross_e8.saturating_add(dg);
        c.flush_taker_fee_e8 = c.flush_taker_fee_e8.saturating_add(df);
    } else if is_liq {
        c.state.on_liquidation_loss(delta);
    } else {
        c.state.on_operational_delta(delta);
    }
    if let Some((s, _, _)) = ex {
        let open = l.positions.contains_key(s);
        if fl {
            c.record_flush_fill(s, open);
        } else if !open {
            c.on_non_flush_close(s);
        }
    }
    Ok(fl)
}
