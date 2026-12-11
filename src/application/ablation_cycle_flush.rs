use std::collections::{BTreeMap, BTreeSet};

use crate::application::ablation_fifo::{FifoDualClockEngine, OrderIntent, WireAction};
use crate::application::ablation_hooks::{bbo_px, cancel_ex, lim_exit_px, opp, put_order};
use crate::application::ablation_ledger::PortfolioLedger;
use crate::application::ablation_policy::{BboMap, SpecMap, Ts};
use crate::domain::cycle_flush::*;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_exits::ESCAPE_MAKER_TIMEOUT_NS;
use crate::domain::signals::ablation_types::*;
use crate::domain::types::Side;
use ExitReason::{CycleFlushV1, CycleFlushV2, CycleFlushV3};

pub(crate) struct CycleFlushController {
    pub state: CycleFlushState,
    pub cycle_realized_net_e8: i128,
    pub flush_targets: BTreeSet<String>,
    pub flush_exit_cashflow_e8: i128,
    pub flush_maker_fills: u64,
    pub flush_taker_fills: u64,
    pub flush_reds_targeted: usize,
    pub flush_taker_dispatched: bool,
    pub flush_trigger_theta_pct: f64,
    pub flush_trigger_ratio_pct: f64,
}

type RedEntry = (String, Side, i64);
type Fifo = FifoDualClockEngine;
type Gtp = BTreeMap<String, (u64, f64)>;
pub(crate) type FlushRt<'a> = (&'a mut Fifo, &'a mut BTreeSet<String>, &'a mut Gtp);
pub(crate) type MktEnv<'a> = ((Option<(i64, i64)>, Option<&'a InstrumentSpecE8>), Ts);
type Mkt<'a> = (&'a BboMap, &'a SpecMap);

fn cancel_all_entries(fifo: &mut Fifo, ts: Ts) {
    let inf = fifo.in_flight().iter().filter_map(|c| match &c.action {
        WireAction::Place(p) if p.intent == OrderIntent::Entry => Some(p.symbol.clone()),
        _ => None,
    });
    let syms: BTreeSet<String> = fifo
        .resting_orders()
        .filter(|o| o.intent == OrderIntent::Entry)
        .map(|o| o.symbol.clone())
        .chain(inf)
        .collect();
    for s in syms {
        let _ = fifo.cancel_all_for_symbol(&s, true, ts.0, ts.1);
    }
}

fn cancel_sym_all(fifo: &mut Fifo, gtp: &mut Gtp, sym: &str, ts: Ts) {
    let _ = fifo.cancel_all_for_symbol(sym, true, ts.0, ts.1);
    let _ = fifo.cancel_all_for_symbol(sym, false, ts.0, ts.1);
    gtp.remove(sym);
}

pub(crate) fn submit_taker_close(
    fifo: &mut Fifo,
    ts_set: &mut BTreeSet<String>,
    sym: &str,
    ord: (Side, i64, ExitReason),
    ts: Ts,
) {
    ts_set.insert(sym.to_owned());
    let (symbol, (side, qty_e8, reason), tranche_idx) = (sym.to_owned(), ord, 2);
    let act = WireAction::TakerClose {
        symbol,
        side,
        qty_e8,
        reason,
        tranche_idx,
    };
    let _ = fifo.submit(act, ts.0, ts.1);
}

fn send_maker(fifo: &mut Fifo, sym: &str, sd: Side, q: i64, base: i64, mkt: Mkt<'_>, ts: Ts) {
    let px = lim_exit_px(sd, base, None, mkt.0.get(sym).copied(), mkt.1.get(sym));
    let _ = put_order(fifo, sym, (opp(sd), px, q), Some((CycleFlushV3, 2)), ts);
}

impl CycleFlushController {
    #[must_use]
    pub fn new(variant: CycleFlushVariant) -> Self {
        Self {
            state: CycleFlushState::new(variant),
            cycle_realized_net_e8: 0,
            flush_targets: BTreeSet::new(),
            flush_exit_cashflow_e8: 0,
            flush_maker_fills: 0,
            flush_taker_fills: 0,
            flush_reds_targeted: 0,
            flush_taker_dispatched: false,
            flush_trigger_theta_pct: 0.0,
            flush_trigger_ratio_pct: 0.0,
        }
    }
    #[must_use]
    pub const fn is_entry_frozen(&self) -> bool {
        self.state.entry_freeze
    }
    #[must_use]
    pub fn is_flushing_symbol(&self, sym: &str) -> bool {
        self.flush_targets.contains(sym)
    }
    pub fn on_non_flush_close(&mut self, sym: &str) {
        self.flush_targets.remove(sym);
    }
    pub fn on_realized_delta(&mut self, delta_e8: i128, is_flush_exit: bool) {
        if is_flush_exit {
            self.flush_exit_cashflow_e8 = self.flush_exit_cashflow_e8.saturating_add(delta_e8);
        } else {
            self.cycle_realized_net_e8 = self.cycle_realized_net_e8.saturating_add(delta_e8);
        }
    }
    pub fn record_flush_fill(&mut self, sym: &str, is_taker: bool, pos_still_open: bool) {
        if is_taker {
            self.flush_taker_fills = self.flush_taker_fills.saturating_add(1);
        } else {
            self.flush_maker_fills = self.flush_maker_fills.saturating_add(1);
        }
        if !pos_still_open {
            self.flush_targets.remove(sym);
        }
    }
    pub fn collect_reds(
        l: &PortfolioLedger,
        books: &BboMap,
    ) -> Result<(Vec<RedEntry>, i128), DomainError> {
        let (mut reds, mut rc) = (Vec::new(), 0i128);
        for p in l.positions.values() {
            let (_, u) = l.position_mtm_e8(p, books)?;
            if u < 0 {
                reds.push((p.symbol.clone(), p.side, p.qty_e8));
                rc = rc.saturating_add(-u);
            }
        }
        Ok((reds, rc))
    }

    pub fn step(
        &mut self,
        ledger: &mut PortfolioLedger,
        mut rt: FlushRt<'_>,
        ts: Ts,
        books: &BboMap,
        specs: &SpecMap,
    ) -> Result<Option<CycleFlushEvent>, DomainError> {
        let mkt = (books, specs);
        let (reds, rc) = Self::collect_reds(ledger, books)?;
        if self.state.phase == CyclePhase::ExecutingMaker {
            return self.step_executing(ledger, &mut rt, ts, mkt);
        }
        let (w, g, nr) = (ledger.w_op_e8(), self.cycle_realized_net_e8, reds.len());
        let act = self.state.evaluate(ts.0, w, g, nr, rc);
        let tk = match act {
            CycleEvalAction::EnterArmed => {
                cancel_all_entries(rt.0, ts);
                return Ok(None);
            }
            CycleEvalAction::StartTakerExec => true,
            CycleEvalAction::StartMakerExec => false,
            _ => return Ok(None),
        };
        cancel_all_entries(rt.0, ts);
        self.begin_flush(ledger, &mut rt, ts, mkt, (reds, rc, tk))
    }

    fn step_executing(
        &mut self,
        ledger: &mut PortfolioLedger,
        rt: &mut FlushRt<'_>,
        ts: Ts,
        mkt: Mkt<'_>,
    ) -> Result<Option<CycleFlushEvent>, DomainError> {
        self.flush_targets
            .retain(|s| ledger.positions.contains_key(s));
        if self.flush_targets.is_empty() {
            return self.finish_cycle_settlement(ledger, ts.0).map(Some);
        }
        let targets: Vec<String> = self.flush_targets.iter().cloned().collect();
        let is_v3 = self.state.variant == CycleFlushVariant::V3;
        let t0 = self.state.exec_start_ts_ns;
        let t_out = is_v3 && t0.is_some_and(|x| ts.0.saturating_sub(x) >= V3_MAKER_WINDOW_NS);
        let need_tk = t_out || self.flush_taker_dispatched;
        let rsn = self.state.variant.exit_reason();
        for sym in &targets {
            if let Some(p) = ledger.positions.get(sym) {
                let (no_ex, no_tk) = (!rt.0.has_exit_activity(sym), !rt.1.contains(sym));
                if need_tk && (!self.flush_taker_dispatched || no_ex) {
                    cancel_sym_all(rt.0, rt.2, sym, ts);
                    submit_taker_close(rt.0, rt.1, sym, (opp(p.side), p.qty_e8, rsn), ts);
                } else if !self.flush_taker_dispatched && is_v3 && no_ex && no_tk {
                    send_maker(rt.0, sym, p.side, p.qty_e8, bbo_px(mkt.0, p), mkt, ts);
                }
            }
        }
        self.flush_taker_dispatched |= t_out;
        Ok(None)
    }

    fn begin_flush(
        &mut self,
        ledger: &mut PortfolioLedger,
        rt: &mut FlushRt<'_>,
        ts: Ts,
        mkt: Mkt<'_>,
        info: (Vec<RedEntry>, i128, bool),
    ) -> Result<Option<CycleFlushEvent>, DomainError> {
        let (reds, rc, is_taker) = info;
        let st = self.state.cycle_start_ts_ns.unwrap_or(ts.0);
        let el = ts.0.saturating_sub(st).max(0);
        self.flush_trigger_theta_pct = self
            .state
            .active_theta_bps(el)
            .map_or(0.0, |v| (v as f64) / 100.0);
        self.flush_trigger_ratio_pct = ratio_pct_f64(rc, self.cycle_realized_net_e8);
        self.flush_reds_targeted = reds.len();
        self.flush_taker_dispatched = is_taker;
        self.flush_exit_cashflow_e8 = 0;
        (self.flush_maker_fills, self.flush_taker_fills) = (0, 0);
        if reds.is_empty() {
            self.flush_targets.clear();
            return self.finish_cycle_settlement(ledger, ts.0).map(Some);
        }
        self.flush_targets = reds.iter().map(|(s, _, _)| s.clone()).collect();
        let rsn = self.state.variant.exit_reason();
        for (sym, side, qty) in reds {
            cancel_sym_all(rt.0, rt.2, &sym, ts);
            if is_taker {
                submit_taker_close(rt.0, rt.1, &sym, (opp(side), qty, rsn), ts);
            } else {
                let base = ledger.positions.get(&sym).map_or(1, |p| bbo_px(mkt.0, p));
                send_maker(rt.0, &sym, side, qty, base, mkt, ts);
            }
        }
        Ok(None)
    }

    pub fn finish_cycle_settlement(
        &mut self,
        ledger: &mut PortfolioLedger,
        ts_ns: i64,
    ) -> Result<CycleFlushEvent, DomainError> {
        let (g, iw, w0) = (
            self.cycle_realized_net_e8,
            ledger.initial_wallet_e8,
            ledger.wallet_e8,
        );
        let cset = compute_cycle_settlement(iw, w0, g, self.flush_exit_cashflow_e8);
        ledger.apply_cycle_vault_transfer(cset.vault_transfer_e8)?;
        let (drift_e8, st0) = (
            ledger.drift_e8()?,
            self.state.cycle_start_ts_ns.unwrap_or(ts_ns),
        );
        let cycle_elapsed_secs = (ts_ns.saturating_sub(st0).max(0) as f64) / (NS_PER_SEC as f64);
        self.state.complete_cycle(ts_ns);
        let st = self.state;
        let ev = CycleFlushEvent {
            ts_ns,
            variant: st.variant,
            cycle_num: st.cycles_completed,
            cycle_elapsed_secs,
            g_cycle_e8: g,
            actual_red_cost_e8: cset.actual_red_cost_e8,
            net_post_e8: cset.net_post_e8,
            vault_transfer_e8: cset.vault_transfer_e8,
            capital_retained_e8: cset.capital_retained_e8,
            op_wallet_after_e8: ledger.wallet_e8,
            vault_locked_after_e8: ledger.vault_locked_e8(),
            reds_closed: self.flush_reds_targeted,
            maker_fills: self.flush_maker_fills,
            taker_fills: self.flush_taker_fills,
            theta_pct: self.flush_trigger_theta_pct,
            ratio_pct: self.flush_trigger_ratio_pct,
            drift_e8,
        };
        *self = Self::new(st.variant);
        self.state = st;
        Ok(ev)
    }

    pub fn telemetry(
        &self,
        ledger: &PortfolioLedger,
        books: &BboMap,
        ts_ns: i64,
    ) -> Result<CycleFlushTelemetry, DomainError> {
        let (reds, rc) = Self::collect_reds(ledger, books)?;
        let ts = [self.state.last_eval_ts_ns.unwrap_or(0), ts_ns][usize::from(ts_ns > 0)];
        let (w, v) = (ledger.w_op_e8(), ledger.vault_locked_e8());
        Ok(self
            .state
            .telemetry(ts, w, v, self.cycle_realized_net_e8, reds.len(), rc))
    }
}

pub(crate) fn on_ledger_fill(
    cf: Option<&mut CycleFlushController>,
    l: &PortfolioLedger,
    prev: i128,
    ex: Option<(&str, ExitReason, bool)>,
) -> Result<bool, DomainError> {
    let fl = ex.is_some_and(|(_, r, _)| matches!(r, CycleFlushV1 | CycleFlushV2 | CycleFlushV3));
    let Some(c) = cf else {
        return Ok(fl);
    };
    c.on_realized_delta(l.realized_net_e8()? - prev, fl);
    if let Some((s, _, tk)) = ex {
        let open = l.positions.contains_key(s);
        if fl {
            c.record_flush_fill(s, tk, open);
        } else if !open {
            c.on_non_flush_close(s);
        }
    }
    Ok(fl)
}

pub(crate) fn manage_escape_step(
    pol: &dyn crate::domain::arms::ArmPolicy,
    rt: (&mut Fifo, &mut BTreeSet<String>),
    sym: &str,
    pm: (Side, i64, i64, i64),
    rsn: ExitReason,
    env: MktEnv<'_>,
) {
    let ((psd, px, q, et), (mkt, ts)) = (pm, env);
    let csd = opp(psd);
    if ts.0.saturating_sub(et) >= ESCAPE_MAKER_TIMEOUT_NS && !rt.1.contains(sym) {
        cancel_ex(pol, rt.0, sym, ts);
        submit_taker_close(rt.0, rt.1, sym, (csd, q, rsn), ts);
    } else if !rt.0.has_exit_activity(sym) && !rt.1.contains(sym) {
        let epx = lim_exit_px(psd, px, None, mkt.0, mkt.1);
        let _ = put_order(rt.0, sym, (csd, epx, q), Some((rsn, 2)), ts);
    }
}
