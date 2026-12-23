use std::collections::BTreeMap;
use std::path::Path;

pub use crate::application::ablation_metrics::{
    AblationPulse, AblationSummary, DifferentialMetrics, RingQuantileBuffer,
};
pub use crate::application::ablation_telemetry::{ClosedTradeRecord, OpenPositionView};
use crate::application::{
    ablation_dir_drift::{DirDriftDecision, DirDriftTracker},
    ablation_forensics::SpecRegistry,
    ablation_hooks::*,
    ablation_live_matrix::LiveMatrixWriter,
    ablation_manual_cmd::ManualCommandProcessor,
    ablation_metrics::*,
    ablation_policy::*,
    ablation_storm_shield::StormShieldTracker,
    ablation_vault::AblationVaultHub,
    ablation_vault_summary::*,
};
use crate::domain::arms::{active_arm_registry, universes::ORACLE_SYMBOL, ArmPolicy};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals::SignalEngine;
use crate::domain::signals::ablation_types::{CapitalTier, LiveEvent};

pub const M_CUM_REF: usize = 342;

pub struct AblationRunner {
    rtt_ms: f64,
    pulse_ns: i64,
    next_pulse_ns: Option<i64>,
    pub(super) first_recv_ns: Option<i64>,
    pub(super) last_recv_ns: i64,
    last_bybit_clk: Option<Ts>,
    pub(super) global_drain_mode: bool,
    pub(super) events_total: u64,
    counts: [u64; 5],
    pub(super) specs: SpecMap,
    pub(super) spec_reg: SpecRegistry,
    pub(super) books: BboMap,
    bin_spread_bps: BTreeMap<String, f64>,
    pub(super) sig_eng: SignalEngine,
    pub(super) storm_shield: StormShieldTracker,
    pub(super) dir_drift: DirDriftTracker,
    pub(super) policies: Vec<&'static dyn ArmPolicy>,
    pub(super) tiers: Vec<CapitalTier>,
    pub(super) arms: Vec<ArmRuntime>,
    pub(super) next_open_tid: Vec<u64>,
    pub(super) target_closed_buf: Vec<ClosedTradeBundle>,
    pub(super) closed_buf: Vec<ClosedTradeBundle>,
    pub(super) qa_logged_buf: Vec<bool>,
    pub(super) pulse_seq: u64,
    pub(super) vaults: Option<AblationVaultHub>,
    pub(super) manual_cmds: Option<ManualCommandProcessor>,
    pub(super) live_matrix: Option<LiveMatrixWriter>,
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
        let (next_pulse_ns, first_recv_ns, last_recv_ns, last_bybit_clk, events_total, pulse_seq) =
            (None, None, 0, None, 0, 0);
        let (counts, specs, spec_reg, books, bin_spread_bps) = (
            [0; 5],
            BTreeMap::new(),
            SpecRegistry::default(),
            BTreeMap::new(),
            BTreeMap::new(),
        );
        let n_policies = policies.len();
        Self {
            rtt_ms: rtt,
            pulse_ns: i64::try_from(pulse_secs)
                .unwrap_or(i64::MAX)
                .saturating_mul(1_000_000_000),
            next_pulse_ns,
            first_recv_ns,
            last_recv_ns,
            last_bybit_clk,
            global_drain_mode: false,
            events_total,
            counts,
            specs,
            spec_reg,
            books,
            bin_spread_bps,
            sig_eng: SignalEngine::new(),
            storm_shield: StormShieldTracker::new(),
            dir_drift: DirDriftTracker::new(),
            next_open_tid: vec![0; n_policies],
            target_closed_buf: Vec::with_capacity(32),
            closed_buf: Vec::with_capacity(32),
            qa_logged_buf: vec![false; n_policies],
            policies,
            tiers: tier_list,
            arms,
            pulse_seq,
            vaults: None,
            manual_cmds: None,
            live_matrix: None,
        }
    }

    pub fn enable_manual_cmd_dir(&mut self, dir: &Path) -> Result<(), DomainError> {
        self.manual_cmds = Some(ManualCommandProcessor::open(dir)?);
        Ok(())
    }

    pub fn enable_vaults(&mut self, vault_dir: &Path) -> Result<(), DomainError> {
        self.enable_vaults_with_options(vault_dir, true)
    }

    pub fn enable_vaults_with_options(
        &mut self,
        vault_dir: &Path,
        post_close_telemetry: bool,
    ) -> Result<(), DomainError> {
        let mut hub =
            AblationVaultHub::create_with_options(vault_dir, &self.policies, post_close_telemetry)?;
        if !self.spec_reg.specs().is_empty() {
            let (sp, sy) = (self.spec_reg.specs(), self.spec_reg.symbols());
            hub.sync_masks(sp, sy, &self.policies);
        }
        self.vaults = Some(hub);
        Ok(())
    }

    #[must_use]
    pub fn has_post_close_telemetry(&self) -> bool {
        self.vaults
            .as_ref()
            .is_some_and(AblationVaultHub::has_post_close_telemetry)
    }

    #[must_use]
    pub fn storm_shield(&self) -> &StormShieldTracker {
        &self.storm_shield
    }

    #[must_use]
    pub fn dir_drift(&self) -> &DirDriftTracker {
        &self.dir_drift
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
        if let LiveEvent::FeederStatus {
            recv_ns: r,
            status: st,
            detail: dt,
            feeder_rss_kib: rss,
            ..
        } = ev
        {
            return self
                .record_feeder_status_rss(*r, st, dt, *rss)
                .map(|()| None);
        }
        self.events_total += 1;
        let r = ev.recv_ns();
        if r > 0 {
            self.first_recv_ns.get_or_insert(r);
        }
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
        let (sr, ar, va) = (&mut self.spec_reg, &mut self.arms, self.vaults.as_mut());
        sync_spec_masks(ev, sp, sr, ar, va, &self.policies);
        let sig_opt = self.sig_eng.on_event(ev);
        self.feed_vault_sensors(ev, r);
        let si_opt = (ev.symbol() != ORACLE_SYMBOL)
            .then(|| self.spec_reg.index_of(ev.symbol()))
            .flatten();
        if let Some(si) = si_opt {
            self.observe_storm_shield(ev, si, r);
            self.observe_dir_drift(ev, si, r);
            self.step_arms(ev, si, (r, ex), on_trade)?;
        }
        let storm_on = si_opt.is_some_and(|si| self.storm_shield.is_active(si));
        let medians = si_opt.map_or((0.0, 0.0), |si| self.storm_shield.current_medians(si));
        let dir_drift = si_opt.map_or(DirDriftDecision::ALLOW_ALL, |si| {
            self.dir_drift.current_decision(si)
        });
        if !self.global_drain_mode {
            let (a, s, bs) = (&mut self.arms, &self.specs, &self.bin_spread_bps);
            dispatch_entry_signal(
                a,
                (sig_opt, si_opt),
                (s, bs),
                (r, ex),
                self.vaults.as_mut(),
                (self.tiers.len().max(1), storm_on, medians, dir_drift),
            )?;
        }
        self.step_manual_and_live_matrix(r, ex, on_trade)?;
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
            let eof_c = arm.close_eof_all(&self.books, &self.sig_eng, self.last_recv_ns)?;
            Self::log_closed(
                &mut self.vaults,
                &self.spec_reg,
                arm_idx,
                &eof_c,
                None,
                on_trade,
            )?;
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
        self.flush_live_matrix_eof(&summary)?;
        let tr_snaps = collect_treasury_snaps(&self.arms);
        let meta = self.latest_state_meta(self.last_recv_ns, &summary.portfolios);
        if let Some(mut v) = self.vaults.take() {
            v.set_latest_meta(meta);
            v.finish(&summary, self.last_recv_ns, &tr_snaps)?;
        }
        Ok(summary)
    }
}
