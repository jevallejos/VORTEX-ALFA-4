use std::collections::BTreeMap;
use std::path::Path;

pub use crate::application::ablation_metrics::{
    AblationPulse, AblationSummary, DifferentialMetrics, RingQuantileBuffer,
};
pub use crate::application::ablation_telemetry::{ClosedTradeRecord, OpenPositionView};
use crate::application::{
    ablation_forensics::SpecRegistry, ablation_hooks::*, ablation_metrics::*, ablation_policy::*,
    ablation_vault::AblationVaultHub, ablation_vault_summary::*,
};
use crate::domain::arms::{active_arm_registry, universes::ORACLE_SYMBOL, ArmPolicy};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals::SignalEngine;
use crate::domain::signals::ablation_types::{CapitalTier, LiveEvent};

const M_CUM_REF: usize = 321;

pub struct AblationRunner {
    rtt_ms: f64,
    pulse_ns: i64,
    next_pulse_ns: Option<i64>,
    last_recv_ns: i64,
    last_bybit_clk: Option<Ts>,
    events_total: u64,
    counts: [u64; 5],
    specs: SpecMap,
    spec_reg: SpecRegistry,
    books: BboMap,
    bin_spread_bps: BTreeMap<String, f64>,
    sig_eng: SignalEngine,
    policies: Vec<&'static dyn ArmPolicy>,
    tiers: Vec<CapitalTier>,
    arms: Vec<ArmRuntime>,
    pulse_seq: u64,
    vaults: Option<AblationVaultHub>,
}

impl AblationRunner {
    #[must_use]
    pub fn new(rtt_ms: f64, pulse_secs: u64) -> Self {
        Self::with_tiers(rtt_ms, pulse_secs, &CapitalTier::ALL)
    }

    #[must_use]
    pub fn with_tiers(rtt_ms: f64, pulse_secs: u64, tiers: &[CapitalTier]) -> Self {
        Self::with_policies_and_tiers(rtt_ms, pulse_secs, active_arm_registry().to_vec(), tiers)
    }

    #[must_use]
    pub fn with_policies_and_tiers(
        rtt_ms: f64,
        pulse_secs: u64,
        policies: Vec<&'static dyn ArmPolicy>,
        tiers: &[CapitalTier],
    ) -> Self {
        let rtt = [0.0, rtt_ms.clamp(0.0, 60_000.0)][usize::from(rtt_ms.is_finite())];
        let tier_list = [tiers, &CapitalTier::ALL[..]][usize::from(tiers.is_empty())].to_vec();
        let mut arms = Vec::with_capacity(policies.len() * tier_list.len());
        for &p in &policies {
            for &t in &tier_list {
                arms.push(ArmRuntime::new(p, t, rtt));
            }
        }
        Self {
            rtt_ms: rtt,
            pulse_ns: (pulse_secs as i64).saturating_mul(1_000_000_000),
            next_pulse_ns: None,
            last_recv_ns: 0,
            last_bybit_clk: None,
            events_total: 0,
            counts: [0; 5],
            specs: BTreeMap::new(),
            spec_reg: SpecRegistry::default(),
            books: BTreeMap::new(),
            bin_spread_bps: BTreeMap::new(),
            sig_eng: SignalEngine::new(),
            policies,
            tiers: tier_list,
            arms,
            pulse_seq: 0,
            vaults: None,
        }
    }

    pub fn enable_vaults(&mut self, vault_dir: &Path) -> Result<(), DomainError> {
        let mut hub = AblationVaultHub::create(vault_dir, &self.policies)?;
        if !self.spec_reg.specs().is_empty() {
            let (sp, sy) = (self.spec_reg.specs(), self.spec_reg.symbols());
            hub.sync_masks(sp, sy, &self.policies);
        }
        self.vaults = Some(hub);
        Ok(())
    }

    pub fn record_feeder_status(&mut self, ts: i64, st: &str, dt: &str) -> Result<(), DomainError> {
        match self.vaults.as_mut() {
            Some(v) => v.on_feeder_status(ts, st, dt),
            None => Ok(()),
        }
    }

    pub fn process_event(&mut self, ev: &LiveEvent) -> Result<Option<AblationPulse>, DomainError> {
        self.process_event_with(ev, &mut |_| Ok(()))
    }

    pub fn process_event_with<F>(
        &mut self,
        ev: &LiveEvent,
        on_trade: &mut F,
    ) -> Result<Option<AblationPulse>, DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        self.events_total += 1;
        let r = ev.recv_ns();
        self.last_recv_ns = self.last_recv_ns.max(r);
        if let Some(v) = self.vaults.as_mut() {
            v.observe_event_ts(r);
        }
        let mut ex = self.last_bybit_clk.map_or(ev.exch_ns(), |(lr, le)| {
            le.saturating_add(r.saturating_sub(lr).max(0))
        });
        if !matches!(
            ev,
            LiveEvent::Spec { .. } | LiveEvent::OracleBbo { .. } | LiveEvent::OracleTrade { .. }
        ) {
            ex = ev.exch_ns();
            self.last_bybit_clk = Some((r, ex));
        }
        let (c, sp, bk) = (&mut self.counts, &mut self.specs, &mut self.books);
        ingest_runner_event(ev, c, sp, bk, &mut self.bin_spread_bps);
        let (sr, ar, va, po) = (
            &mut self.spec_reg,
            &mut self.arms,
            self.vaults.as_mut(),
            &self.policies,
        );
        sync_spec_masks(ev, sp, sr, ar, va, po);
        let sig_opt = self.sig_eng.on_event(ev);
        let si_opt = (ev.symbol() != ORACLE_SYMBOL)
            .then(|| self.spec_reg.index_of(ev.symbol()))
            .flatten();
        if let Some(si) = si_opt {
            self.step_arms(ev, si, (r, ex), on_trade)?;
        }
        let (a, s, bs) = (&mut self.arms, &self.specs, &self.bin_spread_bps);
        dispatch_entry_signal(a, sig_opt, si_opt, s, bs, (r, ex));
        if self.pulse_ns > 0 && r > 0 {
            let tgt = *self
                .next_pulse_ns
                .get_or_insert_with(|| r.saturating_add(self.pulse_ns));
            if r >= tgt {
                return self.emit_pulse(r).map(Some);
            }
        }
        Ok(None)
    }

    fn emit_pulse(&mut self, r: i64) -> Result<AblationPulse, DomainError> {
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
        if let Some(v) = self.vaults.as_mut() {
            v.on_pulse(self.pulse_seq, &p, &self.sig_eng, &self.bin_spread_bps, &tr)?;
        }
        Ok(p)
    }

    fn step_arms<F>(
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
        if let (LiveEvent::BookL2 { .. }, Some(m), Some(v)) = (ev, mid, self.vaults.as_mut()) {
            v.on_book_mid(si, m, ts.0)?;
        }
        let (st, sp) = (self.sig_eng.symbol_state(sym), self.specs.get(sym));
        let sg = st.map_or(15.0, |s| s.sigma_60s_bps());
        let mut qa_logged = vec![false; self.policies.len()];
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
                    side,
                    price_e8,
                    qty_e8,
                    ..
                } => {
                    fills = arm
                        .fifo
                        .on_trade(sym, ts.0, ts.1, *side, *price_e8, *qty_e8);
                    tpx = tpx.or(Some(*price_e8));
                }
                LiveEvent::FundingTick {
                    funding_rate: fr,
                    mark_price_e8: mp,
                    is_settlement: is,
                    ..
                } => {
                    if *is {
                        if let Some((c, cm)) =
                            arm.apply_funding_tick(sym, *fr, *mp, ts, sg, (bbo, sp))?
                        {
                            if let Some(v) = self.vaults.as_mut() {
                                v.on_funding_settlement(
                                    arm_idx,
                                    arm.ledger.tier,
                                    sym,
                                    (*fr, *mp, c, cm),
                                    ts.0,
                                )?;
                            }
                        }
                    }
                    lpx = (*mp > 0).then_some(*mp);
                }
                _ => {}
            }
            let mut closed: Vec<ClosedTradeBundle> = Vec::new();
            arm.fills(si, &fills, &self.specs, (bbo, ts.1, sg), &mut closed)?;
            if let Some(lp) = lpx {
                if let Some(rec) = arm.check_isolated_liquidation(sym, lp, ts.0)? {
                    arm.on_closed(sym, rec, ts, &mut closed);
                    if arm.policy.cycle_flush_variant().is_some() {
                        arm.pruning.arm_emergency_cooldown(si, ts.0);
                    }
                }
            }
            for b in &closed {
                on_trade(&b.record)?;
                if let Some(v) = self.vaults.as_mut() {
                    let b_si = self.spec_reg.index_of(&b.record.symbol);
                    v.on_trade_closed(arm_idx, b_si, b, lpx)?;
                }
            }
            if !closed.is_empty() {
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
                for pe in arm.run_pruning(ts, &self.books, &self.specs, &self.spec_reg)? {
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_prune_action(arm_idx, arm.ledger.tier, &pe)?;
                    }
                }
            }
            arm.cancel_stale_entries(sym, bbo, ts);
            if let Some((rsn, n)) = arm.maybe_abort_resting_queue(sym, st, ts) {
                if !qa_logged[arm_idx] {
                    qa_logged[arm_idx] = true;
                    if let Some(v) = self.vaults.as_mut() {
                        v.on_queue_abort(arm_idx, arm.ledger.tier, sym, rsn, n, ts.0)?;
                    }
                }
            }
        }
        Ok(())
    }

    pub fn finish(self, malformed_lines: u64) -> Result<AblationSummary, DomainError> {
        self.finish_with(malformed_lines, &mut |_| Ok(()))
    }

    pub fn finish_with<F>(
        mut self,
        malformed_lines: u64,
        on_trade: &mut F,
    ) -> Result<AblationSummary, DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let mut portfolios = Vec::with_capacity(self.arms.len());
        let mut g_drift = 0i128;
        let n_tiers = self.tiers.len().max(1);
        for (idx, arm) in self.arms.iter_mut().enumerate() {
            let arm_idx = idx / n_tiers;
            let z = arm.ledger.positions.len();
            for b in arm.close_eof_all(&self.books, self.last_recv_ns)? {
                on_trade(&b.record)?;
                if let Some(v) = self.vaults.as_mut() {
                    v.on_trade_closed(arm_idx, self.spec_reg.index_of(&b.record.symbol), &b, None)?;
                }
            }
            let lt = self.last_recv_ns;
            sweep_arm_and_log(self.vaults.as_mut(), arm, arm_idx, &self.books, lt)?;
            arm.note_ts(lt);
            let snap = arm.snapshot(&self.books, Some(z))?;
            g_drift = g_drift.max(snap.max_abs_drift_e8);
            portfolios.push(snap);
        }
        let c = (
            self.events_total,
            self.specs.len(),
            self.counts,
            malformed_lines,
        );
        let summary = build_ablation_summary(self.rtt_ms, M_CUM_REF, c, g_drift, portfolios);
        let tr_snaps = collect_treasury_snaps(&self.arms);
        if let Some(v) = self.vaults.take() {
            v.finish(&summary, self.last_recv_ns, &tr_snaps)?;
        }
        Ok(summary)
    }
}
