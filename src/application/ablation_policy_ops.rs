use std::collections::{BTreeMap, BTreeSet};

use crate::application::ablation_cycle_counters::{
    finish_v2_cycle_extrema, sample_arm_cycle_extrema, CycleTotalsSnapshot,
};
use crate::application::{
    ablation_cycle_flush::*, ablation_dir_drift::DirDriftDecision, ablation_hooks::*,
    ablation_ledger::PortfolioLedger, ablation_metrics::*, ablation_policy::*,
    ablation_post_abort::AbortedEntryMeta, ablation_pruning::*, ablation_shield_veto::*,
    ablation_telemetry::LedgerClose, ablation_v43_sensors::*, ablation_vault::AblationVaultHub,
};
use crate::domain::arms::TpPlacementMode;
use crate::domain::cycle_flush::CycleFlushEvent;
use crate::domain::signals::ablation_signals::{SignalEngine, SymbolMicroState};
use crate::domain::signals::ablation_types::*;
use crate::domain::types::Side;
use ExitReason::SprtAbort;

static EMPTY_SYMS: BTreeSet<String> = BTreeSet::new();

impl ArmRuntime {
    pub(crate) fn manage(&mut self, sym: &str, px: i64, ts: Ts, sg: f64, mkt: (Bbo, SpecOpt<'_>)) {
        let (fl, evc) = (self.is_flushing(sym), self.pruning.is_evicting(sym));
        let ((bbo, sp), Some(p)) = (mkt, self.ledger.positions.get_mut(sym)) else {
            return;
        };
        let ep = p.entry_px_e8;
        let ret = ret_bps(p.side, ep, px);
        if ret.is_finite() {
            (p.sprt.mfe_bps, p.sprt.mae_bps) = (p.sprt.mfe_bps.max(ret), p.sprt.mae_bps.min(ret));
            self.forensics.on_price_ret(sym, ret);
        }
        let (psd, q, ets, csd) = (p.side, p.qty_e8, p.entry_ts_ns, opp(p.side));
        if let Some(et) = p.escape_started_ns {
            let rsn = p.escape_reason.unwrap_or(SprtAbort);
            let rt = (&mut self.fifo, &mut self.taker_sent);
            manage_escape_step(self.policy, rt, sym, (psd, px, q, et), rsn, (mkt, ts));
            return;
        }
        let (age, pol) = (ts.0.saturating_sub(ets), self.policy);
        let trig = pol.evaluate_active_exit(&mut p.sprt, ret, sg, age, ts.0);
        if trig.is_none() && !evc && !fl && !self.fifo.has_exit_activity(sym) {
            if let (Some(sp), Some(pos)) = (sp, self.ledger.positions.get(sym)) {
                let uni = self.policy.tp_placement_mode() == Some(TpPlacementMode::UnifiedReplace);
                let ex = uni.then(|| self.green_tp.get(sym).map(|x| x.1)).flatten();
                let rt = (&mut self.fifo, &mut self.green_tp, &mut self.forensics);
                if let Some(tp_bps) = tp_set(self.policy, pos, (q, ex), rt, (sg, bbo, Some(sp), ts))
                {
                    if let Some(pm) = self.ledger.positions.get_mut(sym) {
                        record_tp_target_diag(&mut pm.tp_diag, tp_bps, sg);
                    }
                }
            }
        }
        if let Some(rsn) = trig {
            if let Some(pos) = self.ledger.positions.get_mut(sym) {
                (pos.escape_started_ns, pos.escape_reason) = (Some(ts.0), Some(rsn));
            }
            cancel_ex(self.policy, &mut self.fifo, sym, ts);
            let epx = lim_exit_px(psd, px, None, bbo, sp);
            put_order(&mut self.fifo, sym, (csd, epx, q), Some((rsn, 2)), ts);
        }
    }

    pub(crate) fn close_eof_all(
        &mut self,
        books: &BboMap,
        sig_eng: &SignalEngine,
        ts: i64,
    ) -> Res<Vec<ClosedTradeBundle>> {
        let recs = self.ledger.close_all_eof_mtm(books, ts)?;
        Ok(recs
            .into_iter()
            .map(|mut r| {
                r.record.exit_snap = capture_exit_micro_snap(
                    sig_eng.symbol_state(&r.record.symbol),
                    r.record.side,
                    ts,
                );
                self.build_bundle(&mut r)
            })
            .collect())
    }

    pub(crate) fn run_cycle_flush(
        &mut self,
        ts: Ts,
        books: &BboMap,
        _specs: &SpecMap,
    ) -> Res<Option<CycleFlushEvent>> {
        let Some(mut cf) = self.cycle_flush.take() else {
            return Ok(None);
        };
        let rt = (&mut self.fifo, &mut self.taker_sent, &mut self.green_tp);
        let res = cf.step(&mut self.ledger, rt, ts, books, &mut self.cycle_extrema);
        self.cycle_flush = Some(cf);
        if let Some(mut ev) = res? {
            let (w_post, w_new) = (self.ledger.wallet_e8, self.cycle_start_w_op_e8());
            finish_v2_cycle_extrema(&mut self.cycle_extrema, &mut ev, w_post, w_new);
            self.on_cycle_closed_counters()?;
            return Ok(Some(ev));
        }
        Ok(None)
    }

    pub(crate) fn sample_cycle_extrema(&mut self, books: &BboMap, ts_ns: i64) -> Res<()> {
        if !self.is_cycle_arm() || !self.cycle_extrema.is_due_1hz(ts_ns) {
            return Ok(());
        }
        let w_base = self.cycle_start_w_op_e8();
        sample_arm_cycle_extrema(
            &mut self.cycle_extrema,
            self.cycle_flush.as_ref(),
            &self.ledger,
            books,
            w_base,
            ts_ns,
        )
    }

    pub(crate) fn run_pruning(
        &mut self,
        ts: Ts,
        (books, specs): (&BboMap, &SpecMap),
        sr: &SpecRegistry,
    ) -> Res<Vec<PruneEvent>> {
        if !self.policy.uses_surgical_pruning_v13() {
            return Ok(Vec::new());
        }
        let fl = self
            .cycle_flush
            .as_ref()
            .map_or(&EMPTY_SYMS, |c| &c.flush_targets);
        let rt = (
            &mut self.fifo,
            &mut self.green_tp,
            &mut self.taker_sent,
            &mut self.forensics,
            &mut self.pruning,
        );
        run_arm_pruning(self.policy, &self.ledger, rt, (sr, fl), (ts, books, specs))
    }

    pub(crate) fn cancel_stale_entries(
        &mut self,
        sym: &str,
        bbo: Bbo,
        st: Option<&SymbolMicroState>,
        ts: Ts,
    ) -> Option<AbortedEntryMeta> {
        cancel_stale_entries_if_needed(&mut self.fifo, &mut self.ledger, sym, bbo, st, ts)
    }

    pub(crate) fn maybe_abort_resting_queue(
        &mut self,
        s: &str,
        st: Option<&SymbolMicroState>,
        ts: Ts,
    ) -> Option<(QueueAbortReason, u64, AbortedEntryMeta)> {
        abort_resting_queue_if_needed(self.policy, &mut self.fifo, &mut self.ledger, s, st, ts)
    }

    pub(crate) fn snapshot(&self, books: &BboMap, z: Option<usize>) -> Res<ArmMetricsSnapshot> {
        let (lt, re) = (self.last_ts_ns, self.fifo.resting_entry_count());
        let cf = if let Some(c) = self.cycle_flush.as_ref() {
            Some(c.telemetry(&self.ledger, books, lt)?)
        } else if let Some(tc) = self.target_cycle.as_ref() {
            Some(tc.telemetry(&self.ledger, books, lt)?)
        } else if let Some(mc) = self.manual_cycle.as_ref() {
            Some(mc.telemetry(&self.ledger, books, lt)?)
        } else {
            None
        };
        let totals = CycleTotalsSnapshot::from_ledger(&self.ledger)?;
        let upnl = self.ledger.compute_unrealized_mtm_e8(books)?;
        let w0 = self.ledger.initial_wallet_e8;
        let eq = self.ledger.total_wallet_e8()?.saturating_add(upnl);
        let hist_mtm = ((eq.saturating_sub(w0)) as f64 / w0.max(1) as f64) * 100.0;
        let is_cyc = self.is_cycle_arm();
        let cv = self
            .cycle_baseline
            .compute_view(
                totals,
                self.ledger.wallet_e8,
                upnl,
                w0,
                self.cycle_start_w_op_e8(),
                hist_mtm,
                is_cyc,
            )
            .with_extrema(self.cycle_extrema, is_cyc);
        let qs = (&self.mae, &self.hold, &self.markouts);
        build_arm_snap_cf(&self.ledger, re, qs, (books, z), cf, cv)
    }

    pub(crate) fn try_entry_signal(
        &mut self,
        si: usize,
        s: &EntrySignal,
        sp: &InstrumentSpecE8,
        ts: Ts,
        (sb, storm_on, dir_drift): (f64, bool, DirDriftDecision),
    ) -> Option<EntryVetoOutcome> {
        let (pol, sym) = (self.policy, &s.symbol);
        let prune = pol.uses_surgical_pruning_v13();
        if !self.active_mask.contains(si)
            || (pol.is_manual_arm() && self.manual_cooldown.is_blocked(si, s.side, ts.0))
            || self.ledger.positions.contains_key(sym)
            || self.fifo.has_entry_activity(sym)
            || (prune && self.fifo.has_exit_activity(sym))
        {
            return None;
        }
        let ((open, ol, os), (pl, ps, pm)) = (self.ledger.slot_counts(), entry_exp(&self.fifo));
        let (nl, ns, l) = (ol + pl, os + ps, &mut self.ledger);
        let cool = prune && self.pruning.is_in_emergency_cooldown(si, ts.0);
        let storm = storm_on && pol.uses_storm_shield_a24();
        let drift = pol.uses_dir_drift_exp05()
            && dir_drift.ready
            && ((s.side == Side::Long && dir_drift.block_long)
                || (s.side == Side::Short && dir_drift.block_short));
        let sig_bad = |m: f64| !s.sigma_60s_bps.is_finite() || s.sigma_60s_bps > m;
        let veto_vl = match pol.check_entry(s, nl, ns, cool) {
            Err(v) if !((storm || drift) && v.layer == VetoLayer::SlotCap && !cool) => {
                l.veto_breakdown.increment(v.layer);
                l.veto_breakdown.imbalance_penalty += u64::from(v.is_imbalance_penalty);
                if !cool
                    && v.layer == VetoLayer::SlotCap
                    && !v.is_imbalance_penalty
                    && !pol.max_entry_sigma_60s_bps().is_some_and(sig_bad)
                {
                    l.record_capacity_veto(nl + ns >= MAX_TOTAL_SLOTS, s.side);
                }
                return classify_entry_veto_err(pol, s, (nl, ns), cool, v);
            }
            _ if pol.max_entry_sigma_60s_bps().is_some_and(sig_bad) => Some(VetoLayer::VolCap),
            _ if storm => Some(VetoLayer::StormShield),
            _ if drift => Some(VetoLayer::DirDrift),
            _ => None,
        };
        if let Some(vl) = veto_vl {
            l.veto_breakdown.increment(vl);
            return classify_shield_veto_with_drift(vl, s, dir_drift.drift_6h_bps)
                .map(EntryVetoOutcome::Shield);
        }
        let (free, target_clip) = (l.free_wallet_e8(pm), l.effective_clip_e8());
        let clip_ok = passes_min_entry_clip(free, target_clip, pol.min_entry_clip_ratio());
        match compute_entry_order(s, sp, free, target_clip, clip_ok) {
            None => {}
            Some(Err(())) => l.skipped_min_notional_count += 1,
            Some(Ok((px, q, ord_not))) => {
                put_order(&mut self.fifo, &s.symbol, (s.side, px, q), None, ts);
                let meta = ((nl as i64) - (ns as i64), open, ts.0, ord_not);
                self.forensics.record_entry_micro(s, sp, sb, meta);
            }
        }
        None
    }
}

pub(crate) fn dispatch_entry_signal(
    arms: &mut [ArmRuntime],
    (sig, sym_idx): (Option<EntrySignal>, Option<usize>),
    (specs, bin_sp): (&SpecMap, &BTreeMap<String, f64>),
    ts: Ts,
    mut vaults: Option<&mut AblationVaultHub>,
    (n_tiers, shield_active, medians, dir_drift): (usize, bool, (f32, f32), DirDriftDecision),
) -> Res<()> {
    let (Some(sig), Some(si)) = (sig, sym_idx) else {
        return Ok(());
    };
    let Some(sp) = specs.get(&sig.symbol) else {
        return Ok(());
    };
    let (bsp, nt) = (
        bin_sp.get(&sig.symbol).copied().unwrap_or(0.0),
        n_tiers.max(1),
    );
    for (idx, a) in arms.iter_mut().enumerate() {
        let Some(out) = a.try_entry_signal(si, &sig, sp, ts, (bsp, shield_active, dir_drift))
        else {
            continue;
        };
        if let Some(v) = vaults.as_deref_mut() {
            let ai = idx / nt;
            match out {
                EntryVetoOutcome::Slot(info) => {
                    v.on_slot_veto_signal((ai, idx % nt, si), a.ledger.tier, &sig, info, ts.0)?;
                }
                EntryVetoOutcome::Shield(info) => {
                    v.on_shield_veto_signal((ai, si), a.ledger.tier, &sig, info, medians, ts.0)?;
                }
            }
        }
    }
    Ok(())
}

pub(crate) fn finalize_trade_bundle(
    mae: &mut RingQuantileBuffer,
    hold: &mut RingQuantileBuffer,
    pruning: &mut PruningTracker,
    forensics: &mut ForensicTracker,
    ledger: &PortfolioLedger,
    rec: &mut LedgerClose,
) -> ClosedTradeBundle {
    mae.push(rec.mae_bps);
    hold.push(rec.hold_secs);
    let rule = pruning.resolve_close_rule(&rec.record.symbol, rec.reason);
    if rule == PruneRule::BreakevenDecay {
        rec.record.tp_diag.tp_target_bps = BREAKEVEN_TP_BPS as f32;
        rec.record.tp_diag.tp_clamped_16 = 0;
        finalize_tp_diag(
            &mut rec.record.tp_diag,
            rec.reason,
            rec.record.side,
            rec.record.entry_px_e8,
            rec.record.exit_px_e8,
        );
    }
    let tr = ledger.treasury_snapshot();
    let mut b = forensics.finalize_close(rec, tr, rule);
    (b.vault_locked_e8, b.effective_clip_e8) =
        (ledger.vault_locked_e8(), ledger.effective_clip_e8());
    b.compound_e8 = ledger
        .w_op_e8()
        .saturating_sub(ledger.initial_wallet_e8)
        .max(0);
    b
}
