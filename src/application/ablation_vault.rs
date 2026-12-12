use std::{
    collections::BTreeMap,
    fs::{self, File},
    io::BufWriter,
    path::{Path, PathBuf},
};

use crate::application::{
    ablation_hooks::ClosedTradeBundle,
    ablation_io::*,
    ablation_markout_queue::TradeMarkoutQueue,
    ablation_metrics::*,
    ablation_post_close::*,
    ablation_pruning::{PruneEvent, PruneRule},
    ablation_vault_types::*,
};
use crate::domain::{
    arms::{universes::build_mask_for_list, ArmPolicy, SymbolMask},
    cycle_flush::CycleFlushEvent,
    error::DomainError,
    signals::{ablation_signals::SignalEngine, ablation_types::*},
    treasury::{TreasurySnapshot, TreasurySweepEvent},
    types::SCALE_E8,
};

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
    post_close: PostCloseTracker,
    last_mids_e8: [Option<i128>; MAX_TRACKED_SYMS],
}

const BAD_IDX: DomainError = DomainError::InvalidStatParam("vault_arm_idx");
type Res<T = ()> = Result<T, DomainError>;
fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}
fn write_slot(avs: &mut [ArmVault], syms: &[String], s: &PostCloseSlot, ts: i64, ok: bool) -> Res {
    let av = avs.get_mut(s.arm_idx as usize).ok_or(BAD_IDX)?;
    let sym = syms.get(s.sym_idx as usize).map_or("", String::as_str);
    write_post_close_slot(&mut av.writers[1], av.arm_id, sym, s, ts, ok)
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
            let writers = open_vault_writers(&root_dir.join(dname))?;
            arm_vaults.push(ArmVault {
                arm_id: p.spec().id,
                dname,
                mask: SymbolMask::EMPTY,
                next_id: 0,
                writers,
                markouts: TradeMarkoutQueue::new(),
                tier_fills: BTreeMap::new(),
                by_sym: BTreeMap::new(),
                tier_prunes: BTreeMap::new(),
            });
        }
        let (post_close, last_mids_e8) = (PostCloseTracker::new(), [None; MAX_TRACKED_SYMS]);
        Ok(Self {
            root_dir: root_dir.into(),
            run_id: None,
            last_pulse_written: false,
            spec_syms: Vec::new(),
            arm_vaults,
            post_close,
            last_mids_e8,
        })
    }
    pub fn sync_masks(
        &mut self,
        sp: &[InstrumentSpecE8],
        syms: &[String],
        pol: &[&'static dyn ArmPolicy],
    ) {
        self.spec_syms = syms.to_vec();
        self.arm_vaults
            .iter_mut()
            .zip(pol)
            .for_each(|(v, &p)| v.mask = build_mask_for_list(sp, p.allowed_symbols()));
    }
    pub fn observe_event_ts(&mut self, ts_ns: i64) {
        if self.run_id.is_none() && ts_ns > 0 {
            self.run_id = Some(format!("v4_run_{ts_ns}"));
        }
    }
    fn run_id_str(&self) -> &str {
        self.run_id.as_deref().unwrap_or("v4_run_0")
    }
    fn vmut(&mut self, i: usize) -> Res<&mut ArmVault> {
        self.arm_vaults.get_mut(i).ok_or(BAD_IDX)
    }
    pub fn on_trade_closed(
        &mut self,
        ai: usize,
        sym_idx: Option<usize>,
        bundle: &ClosedTradeBundle,
        liq_px: Option<i64>,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(bundle.forensics.close_ts_ns);
        let run_id = self.run_id_str().to_string();
        let (r, f) = (&bundle.record, &bundle.forensics);
        let pos = self.spec_syms.iter().position(|s| s == &r.symbol);
        let rsi = pos.or(sym_idx).filter(|&i| i < MAX_TRACKED_SYMS);
        let v = self.vmut(ai)?;
        if r.arm != v.arm_id {
            return Err(DomainError::InvalidStatParam("vault_arm_mismatch"));
        }
        v.next_id = v.next_id.saturating_add(1);
        let tid = v.next_id;
        let tr = VaultTradeRecord::from_bundle(run_id, tid, bundle);
        write_jsonl_buffered(&mut v.writers[0], &tr, "trade")?;
        v.tier_fills.entry(r.tier).or_default().record(f.fill_ratio);
        let bs = v.by_sym.entry(r.symbol.clone()).or_default();
        bs.record(r, f.is_stub_fill, f.fill_ratio);
        if r.exit_reason == ExitReason::IsolatedLiquidation {
            let liq = build_liq_event(tid, bundle, liq_px);
            write_jsonl_buffered(&mut v.writers[1], &liq, "liq")?;
        }
        if let Some(ev) = v.markouts.push_closed(rsi, tid, r, f.close_ts_ns) {
            write_jsonl_buffered(&mut v.writers[1], &ev, "evicted_mk")?;
        }
        if r.exit_reason == ExitReason::TakeProfitSv {
            if let Some(si) = rsi {
                let tu =
                    (r.tier.initial_wallet_e8() / SCALE_E8).clamp(1, i128::from(u32::MAX)) as u32;
                let (ts, px, sd, a8) = (
                    f.close_ts_ns,
                    r.markout_ref_px_e8(),
                    r.side,
                    u8::try_from(ai).map_err(|_| BAD_IDX)?,
                );
                if let Some(ev) = self.post_close.push_slot((a8, si, tu), tid, sd, ts, px) {
                    let (avs, syms) = (&mut self.arm_vaults, &self.spec_syms);
                    write_slot(avs, syms, &ev, ts.max(ev.close_ts_ns), false)?;
                }
            }
        }
        Ok(())
    }
    pub fn on_book_mid(&mut self, si: usize, mid_e8: i64, now_ns: i64) -> Result<(), DomainError> {
        if si < MAX_TRACKED_SYMS && mid_e8 > 0 {
            self.last_mids_e8[si] = Some(i128::from(mid_e8));
        }
        for v in &mut self.arm_vaults {
            if v.mask.contains(si) {
                for ev in v.markouts.on_book_mid(si, mid_e8, now_ns) {
                    write_jsonl_buffered(&mut v.writers[1], &ev, "markout")?;
                }
            }
        }
        let (pc, avs, syms) = (&mut self.post_close, &mut self.arm_vaults, &self.spec_syms);
        pc.on_book_mid(si, mid_e8, now_ns, |s, ts, ok| {
            write_slot(avs, syms, s, ts, ok)
        })
    }
    fn log_ev(&mut self, ai: usize, ts: i64, ev: &VaultEventRecord, ctx: &str) -> Res {
        self.observe_event_ts(ts);
        write_jsonl_buffered(&mut self.vmut(ai)?.writers[1], ev, ctx)
    }
    pub fn on_queue_abort(
        &mut self,
        ai: usize,
        t: CapitalTier,
        sym: &str,
        rsn: QueueAbortReason,
        n: u64,
        ts: i64,
    ) -> Result<(), DomainError> {
        if n == 0 {
            return Ok(());
        }
        let ev = VaultEventRecord::queue_abort(ts, self.vmut(ai)?.arm_id, t, sym, rsn, n);
        self.log_ev(ai, ts, &ev, "queue_abort")
    }
    /// Logs funding settlement (`settlement = (funding_rate, mark_price_e8, funding_cost_e8, cumulative_position_funding_e8)`).
    pub fn on_funding_settlement(
        &mut self,
        ai: usize,
        t: CapitalTier,
        sym: &str,
        settlement: (f64, i64, i128, i128),
        ts: i64,
    ) -> Result<(), DomainError> {
        let ev = VaultEventRecord::funding(ts, self.vmut(ai)?.arm_id, t, sym, settlement);
        self.log_ev(ai, ts, &ev, "funding")
    }
    pub fn on_vault_sweep(
        &mut self,
        ai: usize,
        t: CapitalTier,
        sw: &TreasurySweepEvent,
    ) -> Result<(), DomainError> {
        let ev = VaultEventRecord::from_sweep(self.vmut(ai)?.arm_id, t, sw);
        self.log_ev(ai, sw.ts_ns, &ev, "vault_sweep")
    }
    pub fn on_prune_action(
        &mut self,
        ai: usize,
        t: CapitalTier,
        pe: &PruneEvent,
    ) -> Result<(), DomainError> {
        let v = self.vmut(ai)?;
        let (arm, counts) = (v.arm_id, v.tier_prunes.entry(t).or_insert([0; 3]));
        match pe.rule {
            PruneRule::AntiStub => counts[0] += 1,
            PruneRule::BreakevenDecay => counts[1] += 1,
            PruneRule::Emergency => counts[2] += 1,
            PruneRule::None => {}
        }
        let ev = VaultEventRecord::from_prune(arm, t, pe);
        self.log_ev(ai, pe.ts_ns, &ev, "prune_action")
    }
    pub fn on_cycle_flush(
        &mut self,
        ai: usize,
        t: CapitalTier,
        cf: &CycleFlushEvent,
    ) -> Result<(), DomainError> {
        let ev = VaultEventRecord::from_cycle_flush(self.vmut(ai)?.arm_id, t, cf);
        self.log_ev(ai, cf.ts_ns, &ev, "cycle_flush")
    }
    pub fn on_feeder_status(&mut self, ts: i64, st: &str, dt: &str) -> Result<(), DomainError> {
        self.observe_event_ts(ts);
        for v in &mut self.arm_vaults {
            let ev = VaultEventRecord::feeder(ts, v.arm_id, st, dt);
            write_jsonl_buffered(&mut v.writers[1], &ev, "feeder_status")?;
        }
        Ok(())
    }
    pub fn on_pulse(
        &mut self,
        seq: u64,
        pulse: &AblationPulse,
        se: &SignalEngine,
        bsp: &BTreeMap<String, f64>,
        trs: &BTreeMap<(ArmId, CapitalTier), TreasurySnapshot>,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(pulse.ts_ns);
        let (sn, btc_u_bps) = (
            &pulse.snapshots,
            fin(se.btc_oracle().u_btc_10s_bps(pulse.ts_ns)),
        );
        let (syms, lm, pulse_seq, ts_ns) = (&self.spec_syms, &self.last_mids_e8, seq, pulse.ts_ns);
        for v in &mut self.arm_vaults {
            let arm = v.arm_id;
            let tsnap = |s: &ArmMetricsSnapshot| {
                VaultRegimeTier::from_snapshot(s, trs.get(&(arm, s.tier)).copied())
            };
            let tiers = sn.iter().filter(|s| s.arm == arm).map(tsnap).collect();
            let symbols = build_symbol_regimes(v.mask, syms, se, bsp, lm);
            let rec = VaultRegimeRecord {
                pulse_seq,
                ts_ns,
                arm,
                tiers,
                btc_u_bps,
                symbols,
            };
            write_jsonl_buffered(&mut v.writers[2], &rec, "regime_1m")?;
            flush_writers(&mut v.writers)?;
        }
        let dr = sn.iter().fold(0, |a, s| a.max(s.max_abs_drift_e8));
        let (rd, rid, op) = (
            &self.root_dir,
            self.run_id_str().into(),
            &pulse.open_positions,
        );
        write_latest_state(rd, rid, (seq, ts_ns), (pulse.events_processed, dr), sn, op)?;
        self.last_pulse_written = true;
        Ok(())
    }
    pub fn finish(
        mut self,
        sum: &AblationSummary,
        eof_ns: i64,
        trs: &BTreeMap<(ArmId, CapitalTier), TreasurySnapshot>,
    ) -> Result<(), DomainError> {
        let (pc, avs, syms) = (&mut self.post_close, &mut self.arm_vaults, &self.spec_syms);
        pc.drain_eof(eof_ns, |s, ts, ok| write_slot(avs, syms, s, ts, ok))?;
        let (run_id, sp) = (self.run_id_str().to_string(), &sum.portfolios);
        let mut arm_vaults = Vec::with_capacity(self.arm_vaults.len());
        for v in &mut self.arm_vaults {
            for ev in v.markouts.drain_eof(eof_ns) {
                write_jsonl_buffered(&mut v.writers[1], &ev, "eof_mk")?;
            }
            flush_writers(&mut v.writers)?;
            let meta = (run_id.clone(), v.arm_id, v.dname);
            let arm_sum =
                build_arm_summary(meta, sp, &v.tier_fills, &v.by_sym, trs, &v.tier_prunes);
            write_json_pretty_atomic(&self.root_dir.join(v.dname).join("summary.json"), &arm_sum)?;
            arm_vaults.push(arm_sum);
        }
        let (global_max_abs_drift_e8, summary) = (sum.global_max_abs_drift_e8, sum.clone());
        let all = VaultSummaryAll {
            run_id,
            global_max_abs_drift_e8,
            arm_vaults,
            summary,
        };
        write_json_pretty_atomic(&self.root_dir.join("summary_all.json"), &all)?;
        if !self.last_pulse_written {
            let rd = &self.root_dir;
            let (rid, ed) = (
                self.run_id_str().into(),
                (sum.events_total, sum.global_max_abs_drift_e8),
            );
            write_latest_state(rd, rid, (0, eof_ns), ed, sp, &[])?;
        }
        Ok(())
    }
}
