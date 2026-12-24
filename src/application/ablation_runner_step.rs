use crate::application::{
    ablation_fifo::OrderIntent,
    ablation_forensics::{ClosedTradeBundle, SpecRegistry},
    ablation_metrics::AblationPulse,
    ablation_policy::Ts,
    ablation_post_abort::canonical_pa01_owner,
    ablation_runner::AblationRunner,
    ablation_telemetry::ClosedTradeRecord,
    ablation_trade_traj::{update_pos_traj_on_book, update_pos_traj_on_mark},
    ablation_vault::AblationVaultHub,
    ablation_vault_summary::{
        build_open_snaps_15m, build_pulse_from_arms, collect_treasury_snaps, sweep_arm_and_log,
    },
};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals_bg05::resolve_book_l5_e8;
use crate::domain::signals::ablation_types::{CapitalTier, LiveEvent};
use crate::domain::types::Side;

impl AblationRunner {
    pub(super) fn sample_cycle_extrema_1hz(&mut self, ts_ns: i64) -> Result<(), DomainError> {
        if ts_ns <= 0 {
            return Ok(());
        }
        let sec = ts_ns / 1_000_000_000;
        if sec == self.last_extrema_sec {
            return Ok(());
        }
        self.last_extrema_sec = sec;
        for arm in &mut self.arms {
            arm.sample_cycle_extrema(&self.books, ts_ns)?;
        }
        Ok(())
    }

    pub(super) fn emit_pulse(&mut self, r: i64) -> Result<AblationPulse, DomainError> {
        self.storm_shield.flush_closed_before(r);
        self.dir_drift.flush_closed_before(r);
        self.next_pulse_ns = Some(r.saturating_add(self.pulse_ns));
        let n_tiers = self.tiers.len().max(1);
        for (idx, a) in self.arms.iter_mut().enumerate() {
            a.note_ts(r);
            sweep_arm_and_log(self.vaults.as_mut(), a, idx / n_tiers, &self.books, r)?;
        }
        let (a, b, s, se) = (&self.arms, &self.books, &self.specs, &self.sig_eng);
        let p = build_pulse_from_arms(a, b, s, se, (r, self.events_total))?;
        self.pulse_seq = self.pulse_seq.saturating_add(1);
        let tr = collect_treasury_snaps(&self.arms);
        let snaps_15m = if self.vaults.is_some() && self.pulse_seq.is_multiple_of(15) {
            Some(build_open_snaps_15m(
                a,
                &self.policies,
                b,
                self.pulse_seq,
                r,
            )?)
        } else {
            None
        };
        let meta = self.latest_state_meta(r, &p.snapshots);
        if let Some(v) = self.vaults.as_mut() {
            v.set_latest_meta(meta);
            let env = (&self.sig_eng, &self.bin_spread_bps);
            v.on_pulse(self.pulse_seq, &p, env.0, env.1, &tr, snaps_15m.as_deref())?;
        }
        self.flush_live_matrix_now(r, "PULSE")?;
        Ok(p)
    }

    pub(super) fn log_closed<F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>>(
        v_opt: &mut Option<AblationVaultHub>,
        sr: &SpecRegistry,
        arm_idx: usize,
        closed: &[ClosedTradeBundle],
        lpx_sym: Option<(&str, i64)>,
        on_trade: &mut F,
    ) -> Result<(), DomainError> {
        for b in closed {
            on_trade(&b.record)?;
            if let Some(v) = v_opt.as_mut() {
                let b_lpx = lpx_sym.and_then(|(s, p)| (b.record.symbol == s).then_some(p));
                v.on_trade_closed(arm_idx, sr.index_of(&b.record.symbol), b, b_lpx)?;
            }
        }
        Ok(())
    }

    pub(super) fn step_arms<F>(
        &mut self,
        ev: &LiveEvent,
        si: usize,
        ts: Ts,
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let sym = ev.symbol();
        let bbo = self.books.get(sym).copied();
        let mid = bbo.map(|(b, a)| ((i128::from(b) + i128::from(a)) >> 1) as i64);
        if let (
            LiveEvent::BookL2 {
                bids,
                asks,
                bid_l5_e8,
                ask_l5_e8,
                ..
            },
            Some(bb),
            Some(m),
            Some(v),
        ) = (ev, bbo, mid, self.vaults.as_mut())
        {
            let l5 = resolve_book_l5_e8(bids, asks, *bid_l5_e8, *ask_l5_e8);
            v.on_book_bbo_l5(si, bb, m, l5, ts.0)?;
        }
        let (st, sp) = (self.sig_eng.symbol_state(sym), self.specs.get(sym));
        let sg = st.map_or(15.0, |s| s.sigma_60s_bps());
        self.qa_logged_buf.fill(false);
        let n_tiers = self.tiers.len().max(1);
        for (idx, arm) in self.arms.iter_mut().enumerate() {
            arm.note_ts(ts.0);
            if !arm.active_mask.contains(si) {
                continue;
            }
            let arm_idx = idx / n_tiers;
            self.fills_buf.clear();
            let (mut lpx, mut tpx) = (None, mid);
            match ev {
                LiveEvent::BookL2 { bids, asks, .. } => {
                    if let Some(m) = mid {
                        arm.markouts.update(si, m, ts.0);
                        lpx = Some(m);
                    }
                    arm.fifo
                        .on_book_into(sym, ts.0, ts.1, bids, asks, &mut self.fills_buf);
                    arm.ledger.post_only_rejects_count = arm.fifo.post_only_rejects_count();
                }
                LiveEvent::Trade {
                    side: sd,
                    price_e8: px,
                    qty_e8: q,
                    ..
                } => {
                    arm.fifo
                        .on_trade_into(sym, ts, (*sd, *px, *q), &mut self.fills_buf);
                    arm.ledger.post_only_rejects_count = arm.fifo.post_only_rejects_count();
                    tpx = tpx.or(Some(*px));
                }
                LiveEvent::FundingTick {
                    funding_rate: fr,
                    mark_price_e8: mp,
                    is_settlement: is,
                    ..
                } => {
                    if *is {
                        if let Some((c, cm)) =
                            arm.apply_funding_tick((sym, *fr, *mp), ts, (sg, (bbo, sp)))?
                        {
                            if let Some(v) = self.vaults.as_mut() {
                                let tid = arm.forensics.open_trade_id(sym);
                                let fs = (*fr, *mp, c, cm);
                                v.on_funding_settlement(
                                    arm_idx,
                                    arm.ledger.tier,
                                    tid,
                                    sym,
                                    fs,
                                    ts.0,
                                )?;
                            }
                        }
                    }
                    lpx = (*mp > 0).then_some(*mp);
                }
                _ => {}
            }
            self.closed_buf.clear();
            if matches!(ev, LiveEvent::BookL2 { .. }) {
                if let Some(p) = arm.ledger.positions.get_mut(sym) {
                    update_pos_traj_on_book(p, arm.forensics.target_notional_e8(sym), bbo, ts.0);
                }
            } else if let Some(p) = arm.ledger.positions.get_mut(sym) {
                for f in &self.fills_buf {
                    if matches!(f.intent, OrderIntent::Exit { .. }) {
                        update_pos_traj_on_mark(p, f.price_e8, f.fill_recv_ns);
                    }
                }
            }
            if self.global_drain_mode {
                arm.fifo.purge_pending_entries();
            }
            let fmkt = (&self.specs, &self.books, &self.spec_reg, &self.sig_eng);
            arm.fills(
                &self.fills_buf,
                fmkt,
                (ts.1, &mut self.next_open_tid[arm_idx]),
                &mut self.closed_buf,
            )?;
            if let Some(lp) = lpx {
                let open_tid = arm.forensics.open_trade_id(sym);
                if let Some(p) = arm.ledger.positions.get_mut(sym) {
                    if !matches!(ev, LiveEvent::BookL2 { .. }) {
                        update_pos_traj_on_mark(p, lp, ts.0);
                    }
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_near_liq_check((arm_idx, arm.ledger.tier, si, open_tid), p, lp, ts.0)?;
                        let fast_px = match ev {
                            LiveEvent::BookL2 { .. } => bbo
                                .filter(|&(b, a)| b > 0 && a >= b)
                                .map_or(lp, |(b, a)| [a, b][usize::from(p.side == Side::Long)]),
                            _ => lp,
                        };
                        v.on_fast_dd_500bp_check(
                            (arm_idx, arm.ledger.tier, si, open_tid),
                            p,
                            fast_px,
                            ts.0,
                        )?;
                    }
                }
                if let Some(rec) = arm.check_isolated_liquidation(sym, lp, ts.0, st)? {
                    arm.on_closed(sym, rec, ts, &mut self.closed_buf)?;
                    if arm.policy.cycle_flush_variant().is_some()
                        || arm
                            .policy
                            .target_cycle_bps_for_tier(arm.ledger.tier)
                            .is_some()
                        || arm.policy.is_manual_arm()
                    {
                        arm.pruning.arm_emergency_cooldown(si, ts.0);
                    }
                }
            }
            let lp_f = lpx.map(|p| (sym, p));
            Self::log_closed(
                &mut self.vaults,
                &self.spec_reg,
                arm_idx,
                &self.closed_buf,
                lp_f,
                on_trade,
            )?;
            if !self.closed_buf.is_empty() {
                sweep_arm_and_log(self.vaults.as_mut(), arm, arm_idx, &self.books, ts.0)?;
            }
            if let Some(px) = tpx.filter(|&p| p > 0) {
                arm.manage(sym, px, ts, sg, (bbo, sp));
            }
            if matches!(
                ev,
                LiveEvent::BookL2 { .. } | LiveEvent::Trade { .. } | LiveEvent::FundingTick { .. }
            ) {
                if let Some(cf_ev) = arm.run_cycle_flush(ts, &self.books, &self.specs)? {
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_cycle_flush(arm_idx, arm.ledger.tier, &cf_ev)?;
                    }
                }
                self.target_closed_buf.clear();
                let tc_ev = arm.run_target_cycle(
                    ts,
                    &self.books,
                    &self.specs,
                    &self.sig_eng,
                    &mut self.target_closed_buf,
                )?;
                if !self.target_closed_buf.is_empty() {
                    Self::log_closed(
                        &mut self.vaults,
                        &self.spec_reg,
                        arm_idx,
                        &self.target_closed_buf,
                        None,
                        on_trade,
                    )?;
                }
                if let Some(cf_ev) = tc_ev {
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_cycle_flush(arm_idx, arm.ledger.tier, &cf_ev)?;
                    }
                }
                for pe in arm.run_pruning(ts, (&self.books, &self.specs), &self.spec_reg)? {
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_prune_action(arm_idx, arm.ledger.tier, &pe)?;
                    }
                }
            }
            if let Some(meta) = arm.cancel_stale_entries(sym, bbo, st, ts) {
                if arm.ledger.tier == CapitalTier::tier100()
                    && canonical_pa01_owner(sym) == Some(arm.ledger.arm)
                {
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_post_abort_push(arm_idx, si, ts.0, meta);
                    }
                }
            }
            if let Some((rsn, n, meta)) = arm.maybe_abort_resting_queue(sym, st, ts) {
                if n > 0 && arm.ledger.tier == CapitalTier::tier100() {
                    if self.qa_logged_buf.get(arm_idx).copied() == Some(false) {
                        if let Some(flag) = self.qa_logged_buf.get_mut(arm_idx) {
                            *flag = true;
                        }
                        if let Some(v) = self.vaults.as_mut() {
                            v.on_queue_abort(arm_idx, arm.ledger.tier, sym, rsn, n, ts.0)?;
                        }
                    }
                    if canonical_pa01_owner(sym) == Some(arm.ledger.arm) {
                        if let Some(v) = self.vaults.as_mut() {
                            v.on_post_abort_push(arm_idx, si, ts.0, meta);
                        }
                    }
                }
            }
        }
        Ok(())
    }
}
