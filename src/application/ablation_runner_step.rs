use crate::application::{
    ablation_fifo::OrderIntent,
    ablation_forensics::SpecRegistry,
    ablation_hooks::*,
    ablation_policy::*,
    ablation_runner::AblationRunner,
    ablation_telemetry::ClosedTradeRecord,
    ablation_trade_traj::{update_pos_traj_on_book, update_pos_traj_on_mark},
    ablation_v43_sensors::read_engine_rss_kib,
    ablation_vault::AblationVaultHub,
    ablation_vault_summary::sweep_arm_and_log,
};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals_bg05::resolve_book_l5_e8;
use crate::domain::signals::ablation_types::LiveEvent;

impl AblationRunner {
    pub fn record_feeder_status(&mut self, ts: i64, st: &str, dt: &str) -> Result<(), DomainError> {
        self.record_feeder_status_rss(ts, st, dt, 0)
    }

    pub fn record_feeder_status_rss(
        &mut self,
        ts: i64,
        st: &str,
        dt: &str,
        feeder_rss_kib: u64,
    ) -> Result<(), DomainError> {
        if ts > 0 {
            self.first_recv_ns.get_or_insert(ts);
        }
        self.last_recv_ns = self.last_recv_ns.max(ts);
        let eng_rss = read_engine_rss_kib();
        self.vaults.as_mut().map_or(Ok(()), |v| {
            v.on_feeder_status_rss(ts, st, dt, eng_rss, feeder_rss_kib)
        })
    }

    pub(super) fn step_manual_and_live_matrix<F>(
        &mut self,
        r: i64,
        ex: i64,
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let acks_before = self.manual_cmds.as_ref().map_or(0, |p| p.acks_count);
        self.step_manual_cmds(r, ex, on_trade)?;
        let acked = self.manual_cmds.as_ref().map_or(0, |p| p.acks_count) > acks_before;
        if acked || self.live_matrix.as_mut().is_some_and(|lm| lm.is_due(r)) {
            self.flush_live_matrix_now(r, "RUNNING")?;
        }
        Ok(())
    }

    pub(super) fn feed_vault_sensors(&mut self, ev: &LiveEvent, r: i64) {
        let Some(v) = self.vaults.as_mut() else {
            return;
        };
        let sym = ev.symbol();
        let Some(si) = self.spec_reg.index_of(sym) else {
            return;
        };
        let st = self.sig_eng.symbol_state(sym);
        let (sg, rho) = st.map_or((0.0, 0.0), |s| (s.sigma_60s_bps(), s.hawkes_rho_at(r)));
        match ev {
            LiveEvent::BookL2 {
                bids,
                asks,
                bid_l5_e8,
                ask_l5_e8,
                ..
            } => {
                if let (Some(&[bp, bq]), Some(&[ap, aq])) = (bids.first(), asks.first()) {
                    v.on_book_l2_sensor_l5(
                        si,
                        r,
                        ((bp, bq), (ap, aq), (*bid_l5_e8, *ask_l5_e8)),
                        (sg, rho),
                    );
                }
            }
            LiveEvent::Trade {
                side,
                price_e8,
                qty_e8,
                ..
            } => v.on_trade_sensor(si, r, *side, (*price_e8, *qty_e8), (sg, rho)),
            LiveEvent::FundingTick {
                funding_rate,
                mark_price_e8,
                index_price_e8,
                ..
            } => v.on_funding_sensor(si, r, *funding_rate, *mark_price_e8, *index_price_e8),
            _ => {}
        }
    }

    pub(super) fn observe_storm_shield(&mut self, ev: &LiveEvent, si: usize, ts_ns: i64) {
        if matches!(ev, LiveEvent::BookL2 { .. } | LiveEvent::Trade { .. }) {
            if let Some(st) = self.sig_eng.symbol_state(ev.symbol()) {
                self.storm_shield
                    .observe_tick(si, ts_ns, st.sigma_60s_bps());
            }
        } else {
            self.storm_shield.flush_symbol_before(si, ts_ns);
        }
    }

    pub(super) fn observe_dir_drift(&mut self, ev: &LiveEvent, si: usize, ts_ns: i64) {
        if let LiveEvent::BookL2 { bids, asks, .. } = ev {
            if let (Some(&[bp, bq]), Some(&[ap, aq])) = (bids.first(), asks.first()) {
                if bp > 0 && ap >= bp && bq > 0 && aq > 0 {
                    let mid_e8 = ((i128::from(bp) + i128::from(ap)) >> 1) as i64;
                    self.dir_drift.observe_tick(si, ts_ns, mid_e8);
                    return;
                }
            }
        }
        self.dir_drift.flush_symbol_before(si, ts_ns);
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
            let (mut fills, mut lpx, mut tpx) = (Vec::new(), None, mid);
            match ev {
                LiveEvent::BookL2 { bids, asks, .. } => {
                    if let Some(m) = mid {
                        arm.markouts.update(si, m, ts.0);
                        lpx = Some(m);
                    }
                    fills = arm.fifo.on_book(sym, ts.0, ts.1, bids, asks);
                }
                LiveEvent::Trade {
                    side: sd,
                    price_e8: px,
                    qty_e8: q,
                    ..
                } => {
                    fills = arm.fifo.on_trade(sym, ts.0, ts.1, *sd, *px, *q);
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
                                let fs = (*fr, *mp, c, cm);
                                v.on_funding_settlement(arm_idx, arm.ledger.tier, sym, fs, ts.0)?;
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
                for f in &fills {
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
                &fills,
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
                        v.on_fast_dd_500bp_check(
                            (arm_idx, arm.ledger.tier, si, open_tid),
                            p,
                            lp,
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
            arm.cancel_stale_entries(sym, bbo, ts);
            if let Some((rsn, n)) = arm.maybe_abort_resting_queue(sym, st, ts) {
                if n > 0 && self.qa_logged_buf.get(arm_idx).copied() == Some(false) {
                    if let Some(flag) = self.qa_logged_buf.get_mut(arm_idx) {
                        *flag = true;
                    }
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_queue_abort(arm_idx, arm.ledger.tier, sym, rsn, n, ts.0)?;
                    }
                }
            }
        }
        Ok(())
    }
}
