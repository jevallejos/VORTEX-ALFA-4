use std::collections::{BTreeMap, BTreeSet};

use crate::application::ablation_cycle_counters::{
    finish_target_or_manual_extrema, CycleBaselineCounters, CycleExtremaState, CycleTotalsSnapshot,
};
use crate::application::{
    ablation_cycle_flush::*,
    ablation_fifo::*,
    ablation_hooks::*,
    ablation_ledger::*,
    ablation_manual_state::{ManualCooldownTable, ManualCycleController},
    ablation_metrics::*,
    ablation_operator_ctrl::sync_target_to_manual,
    ablation_policy_ops::finalize_trade_bundle,
    ablation_target_cycle::TargetCycleController,
    ablation_telemetry::*,
    ablation_trade_traj::*,
    ablation_v43_sensors::*,
};
use crate::domain::arms::{ArmPolicy, SymbolMask};
use crate::domain::cycle_flush::CycleFlushEvent;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals::{SignalEngine, SymbolMicroState};
use crate::domain::signals::ablation_types::*;
use OrderIntent::*;

pub type BboMap = BTreeMap<String, (i64, i64)>;
pub type SpecMap = BTreeMap<String, InstrumentSpecE8>;
pub type Ts = (i64, i64);
pub(crate) type FillMkt<'a> = (&'a SpecMap, &'a BboMap, &'a SpecRegistry, &'a SignalEngine);
pub(crate) type Bbo = Option<(i64, i64)>;
pub(crate) type SpecOpt<'a> = Option<&'a InstrumentSpecE8>;
pub(crate) type Res<T> = Result<T, DomainError>;

pub(crate) struct ArmRuntime {
    pub(crate) policy: &'static dyn ArmPolicy,
    pub(crate) active_mask: SymbolMask,
    pub(crate) ledger: PortfolioLedger,
    pub(crate) fifo: FifoDualClockEngine,
    pub(crate) mae: RingQuantileBuffer,
    pub(crate) hold: RingQuantileBuffer,
    pub(crate) markouts: MarkoutTracker,
    pub(crate) green_tp: BTreeMap<String, (u64, f64)>,
    pub(crate) taker_sent: BTreeSet<String>,
    pub(crate) forensics: ForensicTracker,
    pub(crate) pruning: PruningTracker,
    pub(crate) cycle_flush: Option<CycleFlushController>,
    pub(crate) target_cycle: Option<TargetCycleController>,
    pub(crate) manual_cycle: Option<ManualCycleController>,
    pub(crate) cycle_baseline: CycleBaselineCounters,
    pub(crate) cycle_extrema: CycleExtremaState,
    pub(crate) manual_auto_target_bps: u32,
    pub(crate) manual_cooldown: ManualCooldownTable,
    pub(crate) last_ts_ns: i64,
}

impl ArmRuntime {
    pub(crate) fn new(policy: &'static dyn ArmPolicy, tier: CapitalTier, rtt_ms: f64) -> Self {
        let mut ledger = PortfolioLedger::new(policy.spec().id, tier);
        if policy.uses_treasury_option_a_plus() {
            ledger.enable_treasury(None);
        }
        let cycle_flush = policy
            .cycle_flush_variant()
            .map(|v| CycleFlushController::new_with_w0(v, tier.initial_wallet_e8()));
        let target_cycle = policy
            .target_cycle_bps_for_tier(tier)
            .filter(|_| cycle_flush.is_none())
            .map(|bps| {
                TargetCycleController::new(tier.initial_wallet_e8(), bps, 0)
                    .with_sweep_to_vault(policy.target_cycle_sweeps_vault())
            });
        let manual_cycle = policy
            .is_manual_arm()
            .then(|| ManualCycleController::new(tier.initial_wallet_e8()));
        Self {
            policy,
            active_mask: SymbolMask::EMPTY,
            ledger,
            fifo: FifoDualClockEngine::new(rtt_ms),
            mae: RingQuantileBuffer::new(),
            hold: RingQuantileBuffer::new(),
            markouts: MarkoutTracker::new(),
            green_tp: BTreeMap::new(),
            taker_sent: BTreeSet::new(),
            forensics: ForensicTracker::default(),
            pruning: PruningTracker::default(),
            cycle_flush,
            target_cycle,
            manual_cycle,
            cycle_baseline: CycleBaselineCounters::new(),
            cycle_extrema: CycleExtremaState::new(),
            manual_auto_target_bps: 0,
            manual_cooldown: ManualCooldownTable::new(),
            last_ts_ns: 0,
        }
    }

    pub(crate) fn note_ts(&mut self, ts_ns: i64) {
        self.last_ts_ns = self.last_ts_ns.max(ts_ns);
        if let Some(tc) = self.target_cycle.as_mut() {
            tc.ensure_started(ts_ns);
        }
        if let Some(mc) = self.manual_cycle.as_mut() {
            mc.ensure_started(ts_ns);
        }
    }

    pub(crate) fn is_flushing(&self, sym: &str) -> bool {
        self.cycle_flush
            .as_ref()
            .is_some_and(|c| c.is_flushing_symbol(sym))
    }

    pub(crate) fn is_cycle_arm(&self) -> bool {
        self.cycle_flush.is_some() || self.target_cycle.is_some() || self.manual_cycle.is_some()
    }

    pub(crate) fn cycle_start_w_op_e8(&self) -> i128 {
        let w0 = self.ledger.initial_wallet_e8;
        if let Some(c) = self.cycle_flush.as_ref() {
            w0.max(c.state.cycle_start_w_op_e8)
        } else if let Some(tc) = self.target_cycle.as_ref() {
            w0.max(tc.state.cycle_start_w_op_e8)
        } else if let Some(mc) = self.manual_cycle.as_ref() {
            w0.max(mc.state.cycle_start_w_op_e8)
        } else {
            w0
        }
    }

    pub(crate) fn on_cycle_closed_counters(&mut self) -> Res<()> {
        let t = CycleTotalsSnapshot::from_ledger(&self.ledger)?;
        self.cycle_baseline.on_cycle_closed(t);
        Ok(())
    }

    pub(crate) fn build_bundle(&mut self, rec: &mut LedgerClose) -> ClosedTradeBundle {
        finalize_trade_bundle(
            &mut self.mae,
            &mut self.hold,
            &mut self.pruning,
            &mut self.forensics,
            &self.ledger,
            rec,
        )
    }

    pub(crate) fn on_closed(
        &mut self,
        s: &str,
        mut r: LedgerClose,
        ts: Ts,
        out: &mut Vec<ClosedTradeBundle>,
    ) -> Res<()> {
        if let Some(tc) = self.target_cycle.as_mut() {
            tc.on_trade_closed(r.net_pnl_e8, r.reason);
        }
        if let Some(mc) = self.manual_cycle.as_mut() {
            mc.on_trade_closed(r.net_pnl_e8, r.reason);
        }
        if self.ledger.apply_manual_reserve_win(r.net_pnl_e8)? > 0 {
            r.record.wallet_after_e8 = self.ledger.wallet_e8;
            r.record.drift_e8 = self.ledger.drift_e8()?;
        }
        out.push(self.build_bundle(&mut r));
        if !self.ledger.positions.contains_key(s) {
            self.green_tp.remove(s);
            self.taker_sent.remove(s);
            on_closed_hardened(self.policy, &mut self.fifo, s, ts);
        }
        Ok(())
    }

    pub(crate) fn run_target_cycle(
        &mut self,
        ts: Ts,
        books: &BboMap,
        _specs: &SpecMap,
        sig_eng: &SignalEngine,
        closed_out: &mut Vec<ClosedTradeBundle>,
    ) -> Res<Option<CycleFlushEvent>> {
        let Some(mut tc) = self.target_cycle.take() else {
            return Ok(None);
        };
        let mut res = tc.step(
            ts,
            &mut self.ledger,
            books,
            &mut self.fifo,
            &mut self.green_tp,
            &mut self.taker_sent,
            sig_eng,
            |ledger, mut rec| {
                closed_out.push(finalize_trade_bundle(
                    &mut self.mae,
                    &mut self.hold,
                    &mut self.pruning,
                    &mut self.forensics,
                    ledger,
                    &mut rec,
                ));
                Ok(())
            },
        );
        if matches!(&res, Ok(Some(_))) {
            if let Some(mc) = self.manual_cycle.as_mut() {
                sync_target_to_manual(&tc, mc);
            }
        }
        self.target_cycle = Some(tc);
        if let Ok(Some(ref mut ev)) = res {
            let (w_post, w_new) = (self.ledger.wallet_e8, self.cycle_start_w_op_e8());
            finish_target_or_manual_extrema(&mut self.cycle_extrema, ev, w_post, w_new);
            self.on_cycle_closed_counters()?;
        }
        res
    }

    pub(crate) fn check_isolated_liquidation(
        &mut self,
        s: &str,
        px: i64,
        ts_ns: i64,
        st: Option<&SymbolMicroState>,
    ) -> Res<Option<LedgerClose>> {
        let prev = self.ledger.realized_net_e8()?;
        let mut res = self.ledger.check_isolated_liquidation(s, px, ts_ns)?;
        if let Some(ref mut rec) = res {
            rec.record.exit_snap = capture_exit_micro_snap(st, rec.record.side, ts_ns);
        }
        let ex = res.as_ref().map(|r| (s, r.reason, true));
        on_ledger_fill(self.cycle_flush.as_mut(), &self.ledger, prev, ex)?;
        Ok(res)
    }

    pub(crate) fn fills(
        &mut self,
        fs: &[FillReport],
        mkt: FillMkt<'_>,
        (ex_ns, next_open_id): (i64, &mut u64),
        out: &mut Vec<ClosedTradeBundle>,
    ) -> Res<()> {
        let (spm, books, sreg, sig_eng) = mkt;
        for f in fs {
            let (s, t, ts) = (&f.symbol, f.fill_recv_ns, (f.fill_recv_ns, ex_ns));
            let f_bbo = books.get(s).copied();
            let st_s = sig_eng.symbol_state(s);
            let f_sg = st_s.map_or(15.0, |st| st.sigma_60s_bps());
            let prev = self.ledger.realized_net_e8()?;
            match f.intent {
                Entry => {
                    let (sd, px, q, tk) = (f.side, f.price_e8, f.qty_e8, f.is_taker);
                    if let Some(mc) = self.manual_cycle.as_mut() {
                        mc.ensure_started(t);
                    }
                    let first = !self.ledger.positions.contains_key(s);
                    if first {
                        *next_open_id = next_open_id.saturating_add(1);
                    }
                    let oid = [0, *next_open_id][usize::from(first)];
                    self.ledger.apply_entry_fill(s, sd, px, q, tk, t)?;
                    on_ledger_fill(self.cycle_flush.as_mut(), &self.ledger, prev, None)?;
                    self.pruning
                        .on_entry_fill(s, first, &self.ledger, &mut self.taker_sent);
                    self.forensics.on_entry_fill(s, t, first, oid);
                    if let Some(p) = self.ledger.positions.get_mut(s) {
                        apply_entry_fill_sensors(p, first, sd, q, f.queue_wait_ms, sig_eng, t);
                        update_pos_traj_on_fill(p, self.forensics.target_notional_e8(s), t);
                    }
                    if let Some(f_si) = sreg.index_of(s) {
                        self.markouts.push(f_si, t, sd, px);
                    }
                    if let (false, Some(sp), Some(p)) = (
                        self.is_flushing(s),
                        spm.get(s),
                        self.ledger.positions.get(s),
                    ) {
                        let rt = (&mut self.fifo, &mut self.green_tp, &mut self.forensics);
                        let tp_placed =
                            place_entry_tp(self.policy, p, q, rt, (f_sg, f_bbo, Some(sp), ts));
                        if let (Some(tp_bps), Some(pm)) =
                            (tp_placed, self.ledger.positions.get_mut(s))
                        {
                            record_tp_target_diag(&mut pm.tp_diag, tp_bps, f_sg);
                        }
                    }
                }
                Exit { reason: r, .. } => {
                    let (px, q, tk) = (f.price_e8, f.qty_e8, f.is_taker);
                    let res = self.ledger.apply_exit_fill(s, px, q, tk, t, r)?;
                    let ex_i = Some((s.as_str(), r, tk));
                    let fl = on_ledger_fill(self.cycle_flush.as_mut(), &self.ledger, prev, ex_i)?;
                    if fl && tk && self.ledger.positions.contains_key(s) {
                        self.taker_sent.remove(s);
                    }
                    let sync = !self.pruning.is_evicting(s) && !self.is_flushing(s);
                    if let Some(mut rec) = res {
                        rec.record.exit_snap = capture_exit_micro_snap(st_s, rec.record.side, t);
                        rec.record.exit_queue_wait_ms =
                            resolve_exit_queue_wait_ms(r, tk, f.queue_wait_ms);
                        self.on_closed(s, rec, ts, out)?;
                    } else if let Some(p) = self.ledger.positions.get(s).filter(|_| sync) {
                        let rt = (&mut self.fifo, &mut self.green_tp, &mut self.forensics);
                        let cx = (f_sg, f_bbo, spm.get(s), ts);
                        sync_unified_tp_after_partial_exit(self.policy, p, rt, cx);
                    }
                }
            }
        }
        Ok(())
    }

    pub(crate) fn apply_funding_tick(
        &mut self,
        (sym, rate, mark_px): (&str, f64, i64),
        ts: Ts,
        (sg, mkt): (f64, (Bbo, SpecOpt<'_>)),
    ) -> Res<Option<(i128, i128)>> {
        let prev_fc = self.ledger.positions.get(sym).map(|p| p.funding_cost_e8);
        let prev_rn = self.ledger.realized_net_e8()?;
        self.ledger.apply_funding_settlement(sym, rate, mark_px)?;
        on_ledger_fill(self.cycle_flush.as_mut(), &self.ledger, prev_rn, None)?;
        let Some(p) = self.ledger.positions.get(sym) else {
            return Ok(None);
        };
        self.forensics.on_funding_cut(sym);
        let (fc, pf) = (p.funding_cost_e8, prev_fc.unwrap_or(0));
        let fl = !self.pruning.is_evicting(sym) && !self.is_flushing(sym);
        if self.policy.funding_indexed_tp() && fl {
            let rt = (&mut self.fifo, &mut self.green_tp, &mut self.forensics);
            requote_tp_for_funding(self.policy, p, rt, (sg, mkt.0, mkt.1, ts));
        }
        Ok(Some((fc.saturating_sub(pf), fc)))
    }
}
