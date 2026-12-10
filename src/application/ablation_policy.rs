use std::collections::{BTreeMap, BTreeSet};

use crate::application::{
    ablation_fifo::*, ablation_hooks::*, ablation_ledger::*, ablation_metrics::*,
    ablation_pruning::*, ablation_telemetry::*,
};
use crate::domain::arms::{ArmPolicy, SymbolMask, TpPlacementMode};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_exits::ESCAPE_MAKER_TIMEOUT_NS;
use crate::domain::signals::ablation_signals::SymbolMicroState;
use crate::domain::signals::ablation_types::{
    ArmMetricsSnapshot, CapitalTier, EntrySignal, ExitReason, InstrumentSpecE8, QueueAbortReason,
    LEVERAGE_X,
};
use crate::domain::types::{Side, BPS_PER_UNIT, SCALE_E8};
use {ExitReason::*, OrderIntent::*};

pub type BboMap = BTreeMap<String, (i64, i64)>;
pub type SpecMap = BTreeMap<String, InstrumentSpecE8>;
pub type Ts = (i64, i64);
type Bbo = Option<(i64, i64)>;
type SpecOpt<'a> = Option<&'a InstrumentSpecE8>;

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
}

impl ArmRuntime {
    pub(crate) fn new(policy: &'static dyn ArmPolicy, tier: CapitalTier, rtt_ms: f64) -> Self {
        let mut ledger = PortfolioLedger::new(policy.spec().id, tier);
        if policy.uses_treasury_option_a_plus() {
            ledger.enable_treasury(None);
        }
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
        }
    }

    pub(crate) fn on_closed(
        &mut self,
        sym: &str,
        rec: LedgerClose,
        ts: Ts,
        closed: &mut Vec<ClosedTradeBundle>,
    ) {
        self.mae.push(rec.mae_bps);
        self.hold.push(rec.hold_secs);
        let rule = self.pruning.resolve_close_rule(sym, rec.reason);
        let tr = self.ledger.treasury_snapshot();
        closed.push(self.forensics.finalize_close(&rec, tr, rule));
        if !self.ledger.positions.contains_key(sym) {
            self.green_tp.remove(sym);
            self.taker_sent.remove(sym);
            on_closed_hardened(self.policy, &mut self.fifo, sym, ts);
        }
    }

    pub(crate) fn fills(
        &mut self,
        si: usize,
        fs: &[FillReport],
        spm: &SpecMap,
        cx: (Bbo, i64, f64),
        closed: &mut Vec<ClosedTradeBundle>,
    ) -> Result<(), DomainError> {
        let (bbo, ex, sg) = cx;
        for f in fs {
            let (s, t, ts) = (&f.symbol, f.fill_recv_ns, (f.fill_recv_ns, ex));
            match f.intent {
                Entry => {
                    let (sd, px, q, tk) = (f.side, f.price_e8, f.qty_e8, f.is_taker);
                    let first = !self.ledger.positions.contains_key(s);
                    self.ledger.apply_entry_fill(s, sd, px, q, tk, t)?;
                    self.pruning
                        .on_entry_fill(s, first, &self.ledger, &mut self.taker_sent);
                    self.forensics.on_entry_fill(s, t, first);
                    self.markouts.push(si, t, sd, px);
                    if let (Some(sp), Some(p)) = (spm.get(s), self.ledger.positions.get(s)) {
                        let rt = (&mut self.fifo, &mut self.green_tp, &mut self.forensics);
                        place_entry_tp(self.policy, p, q, rt, (sg, bbo, Some(sp), ts));
                    }
                }
                Exit { reason: r, .. } => {
                    let l = &mut self.ledger;
                    if let Some(rec) =
                        l.apply_exit_fill(s, f.price_e8, f.qty_e8, f.is_taker, t, r)?
                    {
                        self.on_closed(s, rec, ts, closed);
                    } else if let Some(p) = self
                        .ledger
                        .positions
                        .get(s)
                        .filter(|_| !self.pruning.is_evicting(s))
                    {
                        sync_unified_tp_after_partial_exit(
                            self.policy,
                            p,
                            (&mut self.fifo, &mut self.green_tp, &mut self.forensics),
                            (sg, bbo, spm.get(s), ts),
                        );
                    }
                }
            }
        }
        Ok(())
    }

    pub(crate) fn apply_funding_tick(
        &mut self,
        sym: &str,
        rate: f64,
        mark_px: i64,
        ts: Ts,
        sg: f64,
        mkt: (Bbo, SpecOpt<'_>),
    ) -> Result<Option<(i128, i128)>, DomainError> {
        let prev = self.ledger.positions.get(sym).map(|p| p.funding_cost_e8);
        self.ledger.apply_funding_settlement(sym, rate, mark_px)?;
        let Some(p) = self.ledger.positions.get(sym) else {
            return Ok(None);
        };
        self.forensics.on_funding_cut(sym);
        let cum_cost = p.funding_cost_e8;
        let delta_cost = cum_cost.saturating_sub(prev.unwrap_or(0));
        if self.policy.funding_indexed_tp() && !self.pruning.is_evicting(sym) {
            requote_tp_for_funding(
                self.policy,
                p,
                (&mut self.fifo, &mut self.green_tp, &mut self.forensics),
                (sg, mkt.0, mkt.1, ts),
            );
        }
        Ok(Some((delta_cost, cum_cost)))
    }

    pub(crate) fn manage(&mut self, sym: &str, px: i64, ts: Ts, sg: f64, mkt: (Bbo, SpecOpt<'_>)) {
        let ((bbo, sp), Some(p)) = (mkt, self.ledger.positions.get_mut(sym)) else {
            return;
        };
        let d = (px - p.entry_px_e8) as f64 / p.entry_px_e8 as f64;
        let ret = p.side.sign_f64() * d * BPS_PER_UNIT;
        if ret.is_finite() {
            p.sprt.mfe_bps = p.sprt.mfe_bps.max(ret);
            p.sprt.mae_bps = p.sprt.mae_bps.min(ret);
            self.forensics.on_price_ret(sym, ret);
        }
        let (psd, q, ets, csd) = (p.side, p.qty_e8, p.entry_ts_ns, opp(p.side));
        let (esc_t, esc_r) = (p.escape_started_ns, p.escape_reason);
        if let Some(et) = esc_t {
            let rsn = esc_r.unwrap_or(SprtAbort);
            if ts.0.saturating_sub(et) >= ESCAPE_MAKER_TIMEOUT_NS && !self.taker_sent.contains(sym)
            {
                self.taker_sent.insert(sym.to_owned());
                cancel_ex(self.policy, &mut self.fifo, sym, ts);
                let act = WireAction::TakerClose {
                    symbol: sym.to_owned(),
                    side: csd,
                    qty_e8: q,
                    reason: rsn,
                    tranche_idx: 2,
                };
                let _ = self.fifo.submit(act, ts.0, ts.1);
            } else if !self.fifo.has_exit_activity(sym) && !self.taker_sent.contains(sym) {
                let (epx, ex_i) = (lim_exit_px(psd, px, None, bbo, sp), Some((rsn, 2)));
                let _ = put_order(&mut self.fifo, sym, (csd, epx, q), ex_i, ts);
            }
            return;
        }
        let trig =
            self.policy
                .evaluate_active_exit(&mut p.sprt, ret, sg, ts.0.saturating_sub(ets), ts.0);
        if trig.is_none()
            && !self.pruning.is_evicting(sym)
            && !self.fifo.has_exit_activity(sym)
            && sp.is_some()
        {
            if let Some(pos) = self.ledger.positions.get(sym) {
                let uni = self.policy.tp_placement_mode() == Some(TpPlacementMode::UnifiedReplace);
                let ex = uni.then(|| self.green_tp.get(sym).map(|x| x.1)).flatten();
                let rt = (&mut self.fifo, &mut self.green_tp, &mut self.forensics);
                tp_set(self.policy, pos, (q, ex), rt, (sg, bbo, sp, ts));
            }
        }
        if let Some(rsn) = trig {
            if let Some(pos) = self.ledger.positions.get_mut(sym) {
                pos.escape_started_ns = Some(ts.0);
                pos.escape_reason = Some(rsn);
            }
            cancel_ex(self.policy, &mut self.fifo, sym, ts);
            let (epx, ex_i) = (lim_exit_px(psd, px, None, bbo, sp), Some((rsn, 2)));
            let _ = put_order(&mut self.fifo, sym, (csd, epx, q), ex_i, ts);
        }
    }

    pub(crate) fn close_eof_all(
        &mut self,
        books: &BboMap,
        ts_ns: i64,
    ) -> Result<Vec<ClosedTradeBundle>, DomainError> {
        let mut out = Vec::new();
        for r in self.ledger.close_all_eof_mtm(books, ts_ns)? {
            self.mae.push(r.mae_bps);
            self.hold.push(r.hold_secs);
            let rule = self.pruning.resolve_close_rule(&r.record.symbol, r.reason);
            let tr = self.ledger.treasury_snapshot();
            out.push(self.forensics.finalize_close(&r, tr, rule));
        }
        Ok(out)
    }

    pub(crate) fn run_pruning(
        &mut self,
        ts: Ts,
        books: &BboMap,
        specs: &SpecMap,
        spec_reg: &SpecRegistry,
    ) -> Result<Vec<PruneEvent>, DomainError> {
        if !self.policy.uses_surgical_pruning_v13() {
            return Ok(Vec::new());
        }
        let mut ctx = PruneCtx {
            policy: self.policy,
            ledger: &self.ledger,
            fifo: &mut self.fifo,
            green_tp: &mut self.green_tp,
            taker_sent: &mut self.taker_sent,
            forensics: &mut self.forensics,
            pruning: &mut self.pruning,
            spec_reg,
        };
        evaluate_surgical_pruning(&mut ctx, ts, books, specs)
    }

    pub(crate) fn cancel_stale_entries(&mut self, sym: &str, bbo: Bbo, ts: Ts) {
        cancel_stale_entries_if_needed(&mut self.fifo, sym, bbo, ts);
    }

    pub(crate) fn maybe_abort_resting_queue(
        &mut self,
        s: &str,
        st: Option<&SymbolMicroState>,
        ts: Ts,
    ) -> Option<(QueueAbortReason, u64)> {
        abort_resting_queue_if_needed(self.policy, &mut self.fifo, &mut self.ledger, s, st, ts)
    }

    pub(crate) fn snapshot(
        &self,
        books: &BboMap,
        zombies_override: Option<usize>,
    ) -> Result<ArmMetricsSnapshot, DomainError> {
        let count = self.fifo.resting_entry_count();
        build_arm_snapshot(
            &self.ledger,
            count,
            &self.mae,
            &self.hold,
            &self.markouts,
            books,
            zombies_override,
        )
    }

    pub(crate) fn try_entry_signal(
        &mut self,
        sym_idx: usize,
        s: &EntrySignal,
        sp: &InstrumentSpecE8,
        ts: Ts,
        bin_spread_bps: f64,
    ) {
        let prune_v13 = self.policy.uses_surgical_pruning_v13();
        if !self.active_mask.contains(sym_idx)
            || self.ledger.positions.contains_key(&s.symbol)
            || self.fifo.has_entry_activity(&s.symbol)
            || (prune_v13 && self.fifo.has_exit_activity(&s.symbol))
        {
            return;
        }
        let (open_slots, ol, os) = self.ledger.slot_counts();
        let (pl, ps, pm) = entry_exp(&self.fifo);
        let (nl, ns, l, is_l) = (ol + pl, os + ps, &mut self.ledger, s.side == Side::Long);
        let cool_veto = prune_v13 && self.pruning.is_in_emergency_cooldown(sym_idx, ts.0);
        if let Err(veto) = self.policy.check_entry(s, nl, ns, cool_veto) {
            l.veto_breakdown.increment(veto.layer);
            if veto.is_imbalance_penalty {
                l.veto_breakdown.imbalance_penalty += 1;
            }
            return;
        }
        let px = sp.quantize_price([s.ask_e8, s.bid_e8][usize::from(is_l)], !is_l);
        let ok = (is_l && px < s.ask_e8) || (!is_l && px > s.bid_e8);
        let free = l.free_wallet_e8(pm);
        if ok && free > 0 && px > 0 {
            let target_clip = l.effective_clip_e8();
            if !passes_min_entry_clip(free, target_clip, self.policy.min_entry_clip_ratio()) {
                l.skipped_min_notional_count += 1;
                return;
            }
            let cap = target_clip.min(free.saturating_mul(LEVERAGE_X));
            let cs = (cap.saturating_mul(SCALE_E8)) / i128::from(px);
            let q = sp.quantize_qty_floor(cs.min(i128::from(i64::MAX)) as i64);
            let ord_notional = InstrumentSpecE8::notional_e8(px, q);
            let margin = ord_notional / LEVERAGE_X;
            if !sp.meets_min_notional(px, q) || margin > free {
                l.skipped_min_notional_count += 1;
            } else {
                let _ = put_order(&mut self.fifo, &s.symbol, (s.side, px, q), None, ts);
                let micro = build_entry_micro_context(
                    s,
                    sp,
                    bin_spread_bps,
                    (nl as i64) - (ns as i64),
                    open_slots,
                );
                self.forensics
                    .record_entry_sent(&s.symbol, ts.0, ord_notional, micro);
            }
        }
    }
}
