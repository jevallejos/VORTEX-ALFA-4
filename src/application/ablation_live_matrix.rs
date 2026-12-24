use std::fmt::Write as _;
use std::io::{ErrorKind as EK, Write};
use std::time::{Duration, UNIX_EPOCH};
use std::{fs, path::*, thread};

use serde::Serialize;

use crate::application::{
    ablation_live_matrix_pos::{build_port_with_pos, LiveMatrixOpenPosition, LiveMatrixPortfolio},
    ablation_metrics::AblationSummary,
    ablation_operator_ctrl::{compute_cycle_totals, compute_uptime_secs, CycleTotals},
    ablation_runner::{AblationRunner, M_CUM_REF},
};
use crate::domain::{
    error::DomainError as DE,
    signals::ablation_types::{MAX_TOTAL_SLOTS, VORTEX_ENGINE_VERSION},
    stats::t_crit_holm,
};

type Res<T = ()> = Result<T, DE>;
pub(super) fn fin(v: f64) -> f64 {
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
    pos_pool: Vec<Vec<LiveMatrixOpenPosition>>,
    run_id_buf: String,
    pub cleanup_errors: u64,
}

impl LiveMatrixWriter {
    pub fn new(path: PathBuf, secs: u64) -> Res<Self> {
        ensure_parent(&path)?;
        let s = i64::try_from(secs.max(1)).unwrap_or(i64::MAX);
        let tmp_path = tmp_path_for(&path);
        let pos_pool = (0..64)
            .map(|_| Vec::with_capacity(MAX_TOTAL_SLOTS))
            .collect();
        Ok(Self {
            path,
            tmp_path,
            interval_ns: s.saturating_mul(1_000_000_000),
            json_buf: Vec::with_capacity(131_072),
            portfolios_buf: Vec::with_capacity(64),
            pos_pool,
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
    engine_version: &'static str,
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
        for mut p in lm.portfolios_buf.drain(..) {
            p.open_positions.clear();
            lm.pos_pool.push(p.open_positions);
        }
        let (ev, gd) = if let Some(s) = sum {
            for (a, p) in self.arms.iter().zip(&s.portfolios) {
                let pv = lm
                    .pos_pool
                    .pop()
                    .unwrap_or_else(|| Vec::with_capacity(MAX_TOTAL_SLOTS));
                lm.portfolios_buf
                    .push(build_port_with_pos(a, p, &self.books, ts, pv)?);
            }
            (s.events_total, s.global_max_abs_drift_e8)
        } else {
            let mut gd = 0i128;
            for arm in &mut self.arms {
                arm.note_ts(ts);
                let s = arm.snapshot(&self.books, None)?;
                gd = gd.max(s.max_abs_drift_e8);
                let pv = lm
                    .pos_pool
                    .pop()
                    .unwrap_or_else(|| Vec::with_capacity(MAX_TOTAL_SLOTS));
                lm.portfolios_buf
                    .push(build_port_with_pos(arm, &s, &self.books, ts, pv)?);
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
            t_crit_holm(M_CUM_REF).map_or(4.1806, |v| (v * 10_000.0).round() / 10_000.0);
        let snap = LiveMatrixSnapshot {
            schema_version: 1,
            engine_version: VORTEX_ENGINE_VERSION,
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
