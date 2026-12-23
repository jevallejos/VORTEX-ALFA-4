use std::fmt::Write as _;
use std::io::{ErrorKind as EK, Write};
use std::time::{Duration, UNIX_EPOCH};
use std::{fs, path::*, thread};

use serde::Serialize;

use crate::application::{
    ablation_manual_reserve::manual_reserve_usd_f64,
    ablation_metrics::*,
    ablation_operator_ctrl::{compute_cycle_totals, compute_uptime_secs, CycleTotals},
    ablation_policy::ArmRuntime,
    ablation_runner::*,
};
use crate::domain::{
    error::DomainError as DE, signals::ablation_types::*, stats::t_crit_holm, types::*,
};

type Res<T = ()> = Result<T, DE>;
const E8: f64 = SCALE_E8 as f64;
fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}
fn ensure_parent(p: &Path) -> Res {
    p.parent()
        .filter(|d| !d.as_os_str().is_empty())
        .map_or(Ok(()), fs::create_dir_all)
        .map_err(|e| DE::Io(format!("mkdir: {e}")))
}

#[derive(Default)]
pub struct LiveMatrixWriter {
    path: PathBuf,
    tmp_path: PathBuf,
    interval_ns: i64,
    next_flush_ns: Option<i64>,
    first_ts_ns: Option<i64>,
    seq: u64,
    json_buf: Vec<u8>,
    portfolios_buf: Vec<LiveMatrixPortfolio>,
    run_id_buf: String,
    pub cleanup_errors: u64,
}

impl LiveMatrixWriter {
    pub fn new(path: PathBuf, secs: u64) -> Res<Self> {
        ensure_parent(&path)?;
        let s = i64::try_from(secs.max(1)).unwrap_or(i64::MAX);
        let tmp_path = tmp_path_for(&path);
        Ok(Self {
            path,
            tmp_path,
            interval_ns: s.saturating_mul(1_000_000_000),
            json_buf: Vec::with_capacity(32_768),
            portfolios_buf: Vec::with_capacity(64),
            run_id_buf: String::with_capacity(32),
            cleanup_errors: 0,
            ..Self::default()
        })
    }

    pub fn is_due(&mut self, ts: i64) -> bool {
        ts > 0 && {
            self.first_ts_ns.get_or_insert(ts);
            let iv = self.interval_ns;
            ts >= *self
                .next_flush_ns
                .get_or_insert_with(|| ts.saturating_add(iv))
        }
    }
}

#[derive(Serialize)]
struct LiveMatrixSnapshot<'a> {
    schema_version: u32,
    run_id: &'a str,
    status: &'static str,
    classification: &'static str,
    m_cum_ref: usize,
    t_crit_ref: f64,
    live_seq: u64,
    pulse_seq: u64,
    ts_ns: i64,
    wall_ts_ms: i64,
    elapsed_h: f64,
    target_h: f64,
    progress_pct: f64,
    uptime_secs: u64,
    unlimited_runtime: bool,
    global_drain_mode: bool,
    total_open_positions: usize,
    cycle_totals: CycleTotals,
    events_processed: u64,
    global_max_abs_drift_e8: i128,
    portfolios: &'a [LiveMatrixPortfolio],
}

#[derive(Serialize)]
struct LiveMatrixPortfolio {
    arm: ArmId,
    tier: CapitalTier,
    w0_e8: i128,
    w_op_e8: i128,
    op_wallet_e8: i128,
    vault_locked_e8: i128,
    manual_reserve_e8: i128,
    upnl_e8: i128,
    e_total_mtm_e8: i128,
    realized_net_e8: i128,
    max_abs_drift_e8: i128,
    w0_usd: f64,
    w_op_usd: f64,
    op_wallet_usd: f64,
    vault_locked_usd: f64,
    manual_reserve_usd: f64,
    manual_win_mod5: u8,
    upnl_usd: f64,
    e_total_mtm_usd: f64,
    realized_net_usd: f64,
    e_mtm_pct_w0: f64,
    upnl_pct_cap: f64,
    trades_closed: u64,
    win_rate_pct: f64,
    active_slots: usize,
    active_longs: usize,
    active_shorts: usize,
    zombies_open: usize,
    liquidations: u64,
    vol_cap_vetoes: u64,
    storm_shield_vetoes: u64,
    dir_drift_vetoes: u64,
    target_bps: u32,
    cycles_completed: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    cycle_flush: Option<crate::domain::cycle_flush::CycleFlushTelemetry>,
}

fn build_port(arm: &ArmRuntime, s: &ArmMetricsSnapshot) -> LiveMatrixPortfolio {
    let (op, upnl, w0) = (s.wallet_e8, s.unrealized_pnl_e8, s.tier.initial_wallet_e8());
    let (tr, l) = (arm.ledger.treasury_snapshot(), &arm.ledger);
    let (vl, ..) = extract_tier_vault_fields(s.tier, tr.as_ref(), s.cycle_flush.as_ref());
    let (mr, mw5) = (l.manual_reserve_e8(), l.manual_win_mod5());
    let eq = op
        .saturating_add(upnl)
        .saturating_add(vl)
        .saturating_add(mr);
    let w_op = [w0, l.w_op_e8()][usize::from(l.w_op_e8() > 0)];
    let nl = l
        .positions
        .values()
        .filter(|p| p.side == Side::Long)
        .count();
    let ns = l.positions.len().saturating_sub(nl);
    let tb = if arm.policy.is_manual_arm() {
        arm.manual_auto_target_bps
    } else {
        let raw = arm
            .policy
            .target_cycle_bps_for_tier(s.tier)
            .unwrap_or(0)
            .max(0);
        u32::try_from(raw).unwrap_or(u32::MAX)
    };
    LiveMatrixPortfolio {
        arm: s.arm,
        tier: s.tier,
        w0_e8: w0,
        w_op_e8: w_op,
        op_wallet_e8: op,
        vault_locked_e8: vl,
        manual_reserve_e8: mr,
        upnl_e8: upnl,
        e_total_mtm_e8: eq,
        realized_net_e8: s.realized_net_e8,
        max_abs_drift_e8: s.max_abs_drift_e8,
        w0_usd: fin(w0 as f64 / E8),
        w_op_usd: fin(w_op as f64 / E8),
        op_wallet_usd: fin(op as f64 / E8),
        vault_locked_usd: fin(vl as f64 / E8),
        manual_reserve_usd: manual_reserve_usd_f64(mr),
        manual_win_mod5: mw5,
        upnl_usd: fin(upnl as f64 / E8),
        e_total_mtm_usd: fin(eq as f64 / E8),
        realized_net_usd: fin(s.realized_net_e8 as f64 / E8),
        e_mtm_pct_w0: fin((eq.saturating_sub(w0) as f64 / w0.max(1) as f64) * 100.0),
        upnl_pct_cap: fin((upnl as f64 / w_op.max(1) as f64) * 100.0),
        trades_closed: s.trades_closed,
        win_rate_pct: fin(s.win_rate * 100.0),
        active_slots: nl + ns,
        active_longs: nl,
        active_shorts: ns,
        zombies_open: s.zombies_open,
        liquidations: s.liquidations_count,
        vol_cap_vetoes: s.veto_breakdown.vol_cap,
        storm_shield_vetoes: s.veto_breakdown.storm_shield,
        dir_drift_vetoes: s.veto_breakdown.dir_drift,
        target_bps: tb,
        cycles_completed: s.cycles_completed,
        cycle_flush: s.cycle_flush.clone(),
    }
}

fn tmp_path_for(path: &Path) -> PathBuf {
    let mut os = path.as_os_str().to_os_string();
    os.push(".tmp");
    PathBuf::from(os)
}

fn note_cleanup(tmp: &Path, cleanup_errors: &mut u64) {
    if !crate::application::ablation_io::cleanup_tmp_file(tmp) {
        *cleanup_errors = cleanup_errors.saturating_add(1);
    }
}

fn write_bytes_atomic(path: &Path, tmp: &Path, bytes: &[u8], cleanup_errors: &mut u64) -> Res {
    ensure_parent(path)?;
    let mut f = fs::File::create(tmp).map_err(|e| DE::Io(format!("write tmp: {e}")))?;
    if let Err(e) = f.write_all(bytes).and_then(|()| f.flush()) {
        drop(f);
        note_cleanup(tmp, cleanup_errors);
        return Err(DE::Io(format!("write tmp: {e}")));
    }
    drop(f);
    let mut n = 0u8;
    while let Err(e) = fs::rename(tmp, path) {
        if n < 4 && matches!(e.kind(), EK::PermissionDenied | EK::AlreadyExists) {
            n += 1;
            thread::sleep(Duration::from_millis(2));
        } else {
            note_cleanup(tmp, cleanup_errors);
            return Err(DE::Io(format!("rename: {e}")));
        }
    }
    Ok(())
}

impl AblationRunner {
    pub fn enable_live_matrix(&mut self, p: &Path, secs: u64) -> Res {
        self.live_matrix = Some(LiveMatrixWriter::new(p.to_path_buf(), secs)?);
        Ok(())
    }

    pub(super) fn flush_live_matrix_now(&mut self, ts: i64, st: &'static str) -> Res {
        self.flush_live_impl(ts, st, None)
    }

    pub(super) fn flush_live_matrix_eof(&mut self, sum: &AblationSummary) -> Res {
        self.flush_live_impl(self.last_recv_ns, "FINAL_SUMMARY", Some(sum))
    }

    fn flush_live_impl(&mut self, ts: i64, st: &'static str, sum: Option<&AblationSummary>) -> Res {
        let Some(lm) = self.live_matrix.as_mut() else {
            return Ok(());
        };
        lm.portfolios_buf.clear();
        let (ev, gd) = if let Some(s) = sum {
            for (a, p) in self.arms.iter().zip(&s.portfolios) {
                lm.portfolios_buf.push(build_port(a, p));
            }
            (s.events_total, s.global_max_abs_drift_e8)
        } else {
            let mut gd = 0i128;
            for arm in &mut self.arms {
                arm.note_ts(ts);
                let s = arm.snapshot(&self.books, None)?;
                gd = gd.max(s.max_abs_drift_e8);
                lm.portfolios_buf.push(build_port(arm, &s));
            }
            (self.events_total, gd)
        };
        if ts > 0 {
            lm.first_ts_ns.get_or_insert(ts);
            lm.next_flush_ns = Some(ts.saturating_add(lm.interval_ns));
        }
        let first_opt = self.first_recv_ns.or(lm.first_ts_ns);
        let fns = first_opt.unwrap_or(0);
        lm.seq = lm.seq.saturating_add(1);
        let dt = ts.saturating_sub(fns).max(0) as f64;
        let eh = fin([0.0, dt / 3.6e12][usize::from(fns > 0)]);
        let uptime_secs = compute_uptime_secs(first_opt, ts);
        let total_open_positions: usize = lm.portfolios_buf.iter().map(|p| p.active_slots).sum();
        let ct_it = lm
            .portfolios_buf
            .iter()
            .map(|p| (p.arm, p.cycles_completed));
        let cycle_totals = compute_cycle_totals(ct_it);
        let ms = UNIX_EPOCH.elapsed().map_or(0, |d| d.as_millis());
        let run_id = match self.vaults.as_ref() {
            Some(v) => v.run_id_str(),
            None => {
                lm.run_id_buf.clear();
                write!(lm.run_id_buf, "v4_run_{fns}").map_err(|e| DE::Io(format!("{e}")))?;
                lm.run_id_buf.as_str()
            }
        };
        let t_crit_ref =
            t_crit_holm(M_CUM_REF).map_or(4.1793, |v| (v * 10_000.0).round() / 10_000.0);
        let snap = LiveMatrixSnapshot {
            schema_version: 1,
            run_id,
            status: st,
            classification: "DIAGNOSTIC_ABLATION_ONLY",
            m_cum_ref: M_CUM_REF,
            t_crit_ref,
            live_seq: lm.seq,
            pulse_seq: self.pulse_seq,
            ts_ns: ts,
            wall_ts_ms: i64::try_from(ms).unwrap_or(i64::MAX),
            elapsed_h: eh,
            target_h: 0.0,
            progress_pct: 0.0,
            uptime_secs,
            unlimited_runtime: true,
            global_drain_mode: self.global_drain_mode,
            total_open_positions,
            cycle_totals,
            events_processed: ev,
            global_max_abs_drift_e8: gd,
            portfolios: &lm.portfolios_buf,
        };
        lm.json_buf.clear();
        serde_json::to_writer(&mut lm.json_buf, &snap).map_err(|e| DE::Io(format!("json: {e}")))?;
        write_bytes_atomic(&lm.path, &lm.tmp_path, &lm.json_buf, &mut lm.cleanup_errors)
    }
}
