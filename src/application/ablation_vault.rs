use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};

use crate::application::ablation_vault_summary::{build_liq_event, build_symbol_regimes};
use crate::application::{
    ablation_hooks::ClosedTradeBundle,
    ablation_markout_queue::TradeMarkoutQueue,
    ablation_metrics::*,
    ablation_pruning::{PruneEvent, PruneRule},
    ablation_telemetry::*,
    ablation_vault_types::*,
};
use crate::domain::arms::{universes::build_mask_for_list, ArmPolicy, SymbolMask};
use crate::domain::cycle_flush::CycleFlushEvent;
use crate::domain::error::DomainError;
use crate::domain::signals::{ablation_signals::SignalEngine, ablation_types::*};
use crate::domain::treasury::{TreasurySnapshot, TreasurySweepEvent};

struct ArmVault {
    arm_id: ArmId,
    dname: &'static str,
    mask: SymbolMask,
    next_id: u64,
    writers: [BufWriter<File>; 3],
    markouts: TradeMarkoutQueue,
    tier_fills: BTreeMap<CapitalTier, FillRatioAccum>,
    by_sym: BTreeMap<String, SymbolTradeAccum>,
    tier_prunes: BTreeMap<CapitalTier, [u64; 3]>,
}

/// Isolated per-arm forensic vault hub writing append-only JSONL logs and atomic JSON summaries.
pub struct AblationVaultHub {
    root_dir: PathBuf,
    run_id: Option<String>,
    last_pulse_written: bool,
    spec_syms: Vec<String>,
    arm_vaults: Vec<ArmVault>,
}

const BAD_IDX: DomainError = DomainError::InvalidStatParam("vault_arm_idx");
fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}
fn clamp_i64(v: i128) -> i64 {
    v.clamp(i128::from(i64::MIN), i128::from(i64::MAX)) as i64
}

impl AblationVaultHub {
    pub fn create(
        root_dir: &Path,
        policies: &[&'static dyn ArmPolicy],
    ) -> Result<Self, DomainError> {
        fs::create_dir_all(root_dir)
            .map_err(|e| DomainError::Io(format!("mkdir {}: {e}", root_dir.display())))?;
        let mut arm_vaults = Vec::with_capacity(policies.len());
        for &p in policies {
            let dname = p.vault_dir_name();
            arm_vaults.push(ArmVault {
                arm_id: p.spec().id,
                dname,
                mask: SymbolMask::EMPTY,
                next_id: 0,
                writers: open_vault_writers(&root_dir.join(dname))?,
                markouts: TradeMarkoutQueue::new(),
                tier_fills: BTreeMap::new(),
                by_sym: BTreeMap::new(),
                tier_prunes: BTreeMap::new(),
            });
        }
        let (run_id, last_pulse_written) = (None, false);
        Ok(Self {
            root_dir: root_dir.into(),
            run_id,
            last_pulse_written,
            spec_syms: Vec::new(),
            arm_vaults,
        })
    }
    pub fn sync_masks(
        &mut self,
        sp: &[InstrumentSpecE8],
        syms: &[String],
        pol: &[&'static dyn ArmPolicy],
    ) {
        self.spec_syms = syms.to_vec();
        for (v, &p) in self.arm_vaults.iter_mut().zip(pol.iter()) {
            v.mask = build_mask_for_list(sp, p.allowed_symbols());
        }
    }
    pub fn observe_event_ts(&mut self, ts_ns: i64) {
        if self.run_id.is_none() && ts_ns > 0 {
            self.run_id = Some(format!("v4_run_{ts_ns}"));
        }
    }
    fn run_id_str(&self) -> &str {
        self.run_id.as_deref().unwrap_or("v4_run_0")
    }
    fn vmut(&mut self, i: usize) -> Result<&mut ArmVault, DomainError> {
        self.arm_vaults.get_mut(i).ok_or(BAD_IDX)
    }
    pub fn on_trade_closed(
        &mut self,
        arm_idx: usize,
        sym_idx: Option<usize>,
        bundle: &ClosedTradeBundle,
        liq_mark_px: Option<i64>,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(bundle.forensics.close_ts_ns);
        let run_id = self.run_id_str().to_string();
        let v = self.vmut(arm_idx)?;
        let (r, f) = (&bundle.record, &bundle.forensics);
        if r.arm != v.arm_id {
            return Err(DomainError::InvalidStatParam("vault_arm_mismatch"));
        }
        v.next_id = v.next_id.saturating_add(1);
        let tid = v.next_id;
        let tr = VaultTradeRecord::from_bundle(run_id, tid, bundle);
        write_jsonl_line(&mut v.writers[0], &tr, "trade")?;
        v.tier_fills.entry(r.tier).or_default().record(f.fill_ratio);
        let bs = v.by_sym.entry(r.symbol.clone()).or_default();
        bs.record(r, f.is_stub_fill, f.fill_ratio);
        if r.exit_reason == ExitReason::IsolatedLiquidation {
            let liq = build_liq_event(tid, bundle, liq_mark_px);
            write_jsonl_line(&mut v.writers[1], &liq, "liq")?;
        }
        if let Some(ev) = v.markouts.push_closed(sym_idx, tid, r, f.close_ts_ns) {
            write_jsonl_line(&mut v.writers[1], &ev, "evicted_mk")?;
        }
        Ok(())
    }
    pub fn on_book_mid(
        &mut self,
        sym_idx: usize,
        mid_e8: i64,
        now_ns: i64,
    ) -> Result<(), DomainError> {
        for v in &mut self.arm_vaults {
            if v.mask.contains(sym_idx) {
                for ev in v.markouts.on_book_mid(sym_idx, mid_e8, now_ns) {
                    write_jsonl_line(&mut v.writers[1], &ev, "markout")?;
                }
            }
        }
        Ok(())
    }
    fn log_arm_ev(
        &mut self,
        arm_idx: usize,
        ts_ns: i64,
        ev: &VaultEventRecord,
        ctx: &str,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(ts_ns);
        let v = self.vmut(arm_idx)?;
        write_jsonl_line(&mut v.writers[1], ev, ctx)
    }
    pub fn on_queue_abort(
        &mut self,
        arm_idx: usize,
        tier: CapitalTier,
        symbol: &str,
        reason: QueueAbortReason,
        cancelled_orders: u64,
        ts_ns: i64,
    ) -> Result<(), DomainError> {
        let arm = self.vmut(arm_idx)?.arm_id;
        let ev = VaultEventRecord::QueueAbort {
            ts_ns,
            arm,
            tier,
            symbol: symbol.to_owned(),
            reason,
            cancelled_orders,
        };
        self.log_arm_ev(arm_idx, ts_ns, &ev, "queue_abort")
    }
    /// Logs funding settlement (`settlement = (funding_rate, mark_price_e8, funding_cost_e8, cumulative_position_funding_e8)`).
    pub fn on_funding_settlement(
        &mut self,
        arm_idx: usize,
        tier: CapitalTier,
        symbol: &str,
        settlement: (f64, i64, i128, i128),
        ts_ns: i64,
    ) -> Result<(), DomainError> {
        let arm = self.vmut(arm_idx)?.arm_id;
        let ev = VaultEventRecord::FundingSettlement {
            ts_ns,
            arm,
            tier,
            symbol: symbol.to_owned(),
            funding_rate: fin(settlement.0),
            mark_price_e8: settlement.1,
            funding_cost_e8: clamp_i64(settlement.2),
            cumulative_position_funding_e8: clamp_i64(settlement.3),
        };
        self.log_arm_ev(arm_idx, ts_ns, &ev, "funding")
    }
    pub fn on_vault_sweep(
        &mut self,
        arm_idx: usize,
        tier: CapitalTier,
        sw: &TreasurySweepEvent,
    ) -> Result<(), DomainError> {
        let arm = self.vmut(arm_idx)?.arm_id;
        let ev = VaultEventRecord::from_sweep(arm, tier, sw);
        self.log_arm_ev(arm_idx, sw.ts_ns, &ev, "vault_sweep")
    }
    pub fn on_prune_action(
        &mut self,
        arm_idx: usize,
        tier: CapitalTier,
        pe: &PruneEvent,
    ) -> Result<(), DomainError> {
        let v = self.vmut(arm_idx)?;
        let arm = v.arm_id;
        let counts = v.tier_prunes.entry(tier).or_insert([0; 3]);
        match pe.rule {
            PruneRule::AntiStub => counts[0] += 1,
            PruneRule::BreakevenDecay => counts[1] += 1,
            PruneRule::Emergency => counts[2] += 1,
            PruneRule::None => {}
        }
        let ev = VaultEventRecord::from_prune(arm, tier, pe);
        self.log_arm_ev(arm_idx, pe.ts_ns, &ev, "prune_action")
    }
    pub fn on_cycle_flush(
        &mut self,
        arm_idx: usize,
        tier: CapitalTier,
        cf: &CycleFlushEvent,
    ) -> Result<(), DomainError> {
        let arm = self.vmut(arm_idx)?.arm_id;
        let ev = VaultEventRecord::from_cycle_flush(arm, tier, cf);
        self.log_arm_ev(arm_idx, cf.ts_ns, &ev, "cycle_flush")
    }
    pub fn on_feeder_status(
        &mut self,
        ts_ns: i64,
        status: &str,
        detail: &str,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(ts_ns);
        for v in &mut self.arm_vaults {
            let ev = VaultEventRecord::FeederStatus {
                ts_ns,
                arm: v.arm_id,
                status: status.to_owned(),
                detail: detail.to_owned(),
            };
            write_jsonl_line(&mut v.writers[1], &ev, "feeder_status")?;
        }
        Ok(())
    }
    pub fn on_pulse(
        &mut self,
        pulse_seq: u64,
        pulse: &AblationPulse,
        sig_eng: &SignalEngine,
        bin_spread_bps: &BTreeMap<String, f64>,
        tr_snaps: &BTreeMap<(ArmId, CapitalTier), TreasurySnapshot>,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(pulse.ts_ns);
        let sn = &pulse.snapshots;
        let btc_u_bps = fin(sig_eng.btc_oracle().u_btc_10s_bps(pulse.ts_ns));
        for v in &mut self.arm_vaults {
            let mut tiers = Vec::new();
            sn.iter().filter(|s| s.arm == v.arm_id).for_each(|s| {
                tiers.push(VaultRegimeTier::from_snapshot(
                    s,
                    tr_snaps.get(&(v.arm_id, s.tier)).copied(),
                ));
            });
            let symbols = build_symbol_regimes(v.mask, &self.spec_syms, sig_eng, bin_spread_bps);
            let rec = VaultRegimeRecord {
                pulse_seq,
                ts_ns: pulse.ts_ns,
                arm: v.arm_id,
                tiers,
                btc_u_bps,
                symbols,
            };
            write_jsonl_line(&mut v.writers[2], &rec, "regime_1m")?;
        }
        let dr = sn.iter().fold(0, |a, s| a.max(s.max_abs_drift_e8));
        let rid = self.run_id_str().into();
        let ev_dr = (pulse.events_processed, dr);
        write_latest_state(
            &self.root_dir,
            rid,
            (pulse_seq, pulse.ts_ns),
            ev_dr,
            sn,
            &pulse.open_positions,
        )?;
        self.last_pulse_written = true;
        Ok(())
    }
    pub fn finish(
        mut self,
        sum: &AblationSummary,
        last_recv_ns: i64,
        tr_snaps: &BTreeMap<(ArmId, CapitalTier), TreasurySnapshot>,
    ) -> Result<(), DomainError> {
        let run_id = self.run_id_str().to_string();
        let sp = &sum.portfolios;
        let mut arm_vaults = Vec::with_capacity(self.arm_vaults.len());
        for v in &mut self.arm_vaults {
            for ev in v.markouts.drain_eof(last_recv_ns) {
                write_jsonl_line(&mut v.writers[1], &ev, "eof_mk")?;
            }
            for w in &mut v.writers {
                w.flush().map_err(|e| DomainError::Io(e.to_string()))?;
            }
            let arm_sum = build_arm_summary(
                (run_id.clone(), v.arm_id, v.dname),
                sp,
                &v.tier_fills,
                &v.by_sym,
                tr_snaps,
                &v.tier_prunes,
            );
            write_json_pretty_atomic(&self.root_dir.join(v.dname).join("summary.json"), &arm_sum)?;
            arm_vaults.push(arm_sum);
        }
        let all = VaultSummaryAll {
            run_id,
            global_max_abs_drift_e8: sum.global_max_abs_drift_e8,
            arm_vaults,
            summary: sum.clone(),
        };
        write_json_pretty_atomic(&self.root_dir.join("summary_all.json"), &all)?;
        if !self.last_pulse_written {
            let rid = self.run_id_str().into();
            let ev_dr = (sum.events_total, sum.global_max_abs_drift_e8);
            write_latest_state(&self.root_dir, rid, (0, last_recv_ns), ev_dr, sp, &[])?;
        }
        Ok(())
    }
}
