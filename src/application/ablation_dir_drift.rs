use crate::domain::types::Side;

pub const FSM_WARMUP_MIN: i64 = 360;
pub const FSM_TRIG_BPS: i64 = 600;
pub const FSM_REL_BPS: i64 = 300;
pub const DIR_DRIFT_RING_CAP: usize = 361;
pub const MAX_DIR_DRIFT_SYMS: usize = 24;
pub const DIR_DRIFT_BUCKET_NS: i64 = 60_000_000_000;

/// Single closed 1-minute directional-drift mid-price sample (`16 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub struct DirDriftSample {
    pub minute_bucket: i64,
    pub mid_e8: i64,
}
const _: () = assert!(std::mem::size_of::<DirDriftSample>() == 16);

/// Causal per-symbol EXP_05 directional-drift decision (`16 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct DirDriftDecision {
    pub block_long: bool,
    pub block_short: bool,
    pub ready: bool,
    pub _pad: [u8; 5],
    pub drift_6h_bps: f64,
}
const _: () = assert!(std::mem::size_of::<DirDriftDecision>() == 16);

impl DirDriftDecision {
    pub const ALLOW_ALL: Self = Self {
        block_long: false,
        block_short: false,
        ready: false,
        _pad: [0; 5],
        drift_6h_bps: 0.0,
    };
}

/// Fixed-size zero-alloc per-symbol 361-minute ring & EXP_05 hysteresis FSM (`5,824 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug)]
pub struct DirDriftSymbolState {
    ring: [DirDriftSample; DIR_DRIFT_RING_CAP],
    cur_bucket: i64,
    cur_mid_e8: i64,
    first_bucket: i64,
    last_closed_bucket: i64,
    last_drift_bps: i64,
    head: u16,
    len: u16,
    block_short: bool,
    block_long: bool,
    ready: bool,
    pub _pad: u8,
}
const _: () = assert!(std::mem::size_of::<DirDriftSymbolState>() == 5_824);
const _: () = assert!(std::mem::size_of::<DirDriftSymbolState>() <= 6_000);
const _: () = assert!(
    std::mem::size_of::<[DirDriftSymbolState; MAX_DIR_DRIFT_SYMS]>() == 139_776
        && std::mem::size_of::<[DirDriftSymbolState; MAX_DIR_DRIFT_SYMS]>() <= 147_456
);

const EMPTY_SAMPLE: DirDriftSample = DirDriftSample {
    minute_bucket: 0,
    mid_e8: 0,
};

impl DirDriftSymbolState {
    pub const EMPTY: Self = Self {
        ring: [EMPTY_SAMPLE; DIR_DRIFT_RING_CAP],
        cur_bucket: i64::MIN,
        cur_mid_e8: 0,
        first_bucket: i64::MIN,
        last_closed_bucket: i64::MIN,
        last_drift_bps: 0,
        head: 0,
        len: 0,
        block_short: false,
        block_long: false,
        ready: false,
        _pad: 0,
    };

    fn reset_unready(&mut self) {
        self.block_short = false;
        self.block_long = false;
        self.ready = false;
        self.last_drift_bps = 0;
    }

    fn find_prev_mid_e8(&self, target_bucket: i64) -> Option<i64> {
        let (count, head) = (usize::from(self.len), usize::from(self.head));
        for j in 1..count {
            let s = self.ring[(head + DIR_DRIFT_RING_CAP - 1 - j) % DIR_DRIFT_RING_CAP];
            if s.minute_bucket <= target_bucket {
                return (s.mid_e8 > 0).then_some(s.mid_e8);
            }
        }
        None
    }

    fn push_closed(&mut self, minute_bucket: i64, mid_e8: i64) -> bool {
        if minute_bucket < 0 || mid_e8 <= 0 || minute_bucket <= self.last_closed_bucket {
            return false;
        }
        let h = usize::from(self.head);
        self.ring[h] = DirDriftSample {
            minute_bucket,
            mid_e8,
        };
        self.head = ((h + 1) % DIR_DRIFT_RING_CAP) as u16;
        self.len = (usize::from(self.len) + 1).min(DIR_DRIFT_RING_CAP) as u16;
        self.last_closed_bucket = minute_bucket;
        if self.first_bucket == i64::MIN {
            self.first_bucket = minute_bucket;
        }
        if self.len < 2 || minute_bucket.saturating_sub(self.first_bucket) < FSM_WARMUP_MIN {
            self.reset_unready();
            return true;
        }
        let Some(prev_mid) = self.find_prev_mid_e8(minute_bucket.saturating_sub(FSM_WARMUP_MIN))
        else {
            self.reset_unready();
            return true;
        };
        let (prev, diff) = (
            i128::from(prev_mid),
            i128::from(mid_e8) - i128::from(prev_mid),
        );
        let (lhs, trig, rel) = (
            diff.saturating_mul(10_000),
            i128::from(FSM_TRIG_BPS).saturating_mul(prev),
            i128::from(FSM_REL_BPS).saturating_mul(prev),
        );
        self.block_short = if lhs >= trig {
            true
        } else {
            self.block_short && lhs > rel
        };
        self.block_long = if lhs <= -trig {
            true
        } else {
            self.block_long && lhs < -rel
        };
        let abs_bps =
            (diff.abs().saturating_mul(10_000) / prev).clamp(0, i128::from(i64::MAX)) as i64;
        self.last_drift_bps = [abs_bps, -abs_bps][usize::from(diff < 0)];
        self.ready = true;
        true
    }
}

impl Default for DirDriftSymbolState {
    fn default() -> Self {
        Self::EMPTY
    }
}

/// Zero-alloc causal 1:1 Rust port of `mod_exp05_fsm.py` with a single startup `Box` allocation.
#[derive(Clone, Debug)]
pub struct DirDriftTracker {
    syms: Box<[DirDriftSymbolState; MAX_DIR_DRIFT_SYMS]>,
}
const _: () = assert!(std::mem::size_of::<DirDriftTracker>() <= 32);

impl DirDriftTracker {
    /// Creates an empty 24-symbol EXP_05 directional-drift tracker with a single heap `Box`.
    #[must_use]
    pub fn new() -> Self {
        Self {
            syms: Box::new([DirDriftSymbolState::EMPTY; MAX_DIR_DRIFT_SYMS]),
        }
    }

    /// Commits one strictly closed 1-minute sample and evaluates the EXP_05 hysteresis FSM.
    pub fn push_closed_minute(&mut self, sym_idx: usize, minute_bucket: i64, mid_e8: i64) -> bool {
        sym_idx < MAX_DIR_DRIFT_SYMS && self.syms[sym_idx].push_closed(minute_bucket, mid_e8)
    }

    /// Observes a live tick; commits the prior closed minute on bucket advance (zero lookahead).
    pub fn observe_tick(&mut self, sym_idx: usize, ts_ns: i64, mid_e8: i64) -> bool {
        if sym_idx >= MAX_DIR_DRIFT_SYMS || ts_ns < 0 || mid_e8 <= 0 {
            return false;
        }
        let bucket = ts_ns.div_euclid(DIR_DRIFT_BUCKET_NS);
        let cur_b = self.syms[sym_idx].cur_bucket;
        if bucket < cur_b {
            return false;
        }
        if bucket > cur_b {
            let prev_mid = self.syms[sym_idx].cur_mid_e8;
            if cur_b != i64::MIN && prev_mid > 0 {
                let _ = self.syms[sym_idx].push_closed(cur_b, prev_mid);
            }
            self.syms[sym_idx].cur_bucket = bucket;
        }
        self.syms[sym_idx].cur_mid_e8 = mid_e8;
        true
    }

    /// Commits pending sample for one symbol whose minute bucket strictly precedes `ts_ns`.
    pub fn flush_symbol_before(&mut self, sym_idx: usize, ts_ns: i64) {
        if sym_idx >= MAX_DIR_DRIFT_SYMS || ts_ns < 0 {
            return;
        }
        let bucket = ts_ns.div_euclid(DIR_DRIFT_BUCKET_NS);
        let s = &mut self.syms[sym_idx];
        if s.cur_bucket != i64::MIN && s.cur_bucket < bucket {
            let prev_mid = s.cur_mid_e8;
            s.cur_mid_e8 = 0;
            if prev_mid > 0 {
                let _ = s.push_closed(s.cur_bucket, prev_mid);
            }
        }
    }

    /// Commits all pending symbol samples whose minute bucket strictly precedes `ts_ns`'s bucket.
    pub fn flush_closed_before(&mut self, ts_ns: i64) {
        if ts_ns >= 0 {
            for si in 0..MAX_DIR_DRIFT_SYMS {
                self.flush_symbol_before(si, ts_ns);
            }
        }
    }

    /// Deterministically flushes the active in-progress minute for unit tests.
    pub fn force_close_minute_for_test(&mut self, sym_idx: usize) -> bool {
        if sym_idx >= MAX_DIR_DRIFT_SYMS {
            return false;
        }
        let s = &mut self.syms[sym_idx];
        if s.cur_bucket == i64::MIN || s.cur_mid_e8 <= 0 {
            return false;
        }
        let prev_mid = s.cur_mid_e8;
        s.cur_mid_e8 = 0;
        s.push_closed(s.cur_bucket, prev_mid)
    }

    /// Returns the causal EXP_05 directional-drift decision from closed minutes only.
    #[must_use]
    pub fn current_decision(&self, sym_idx: usize) -> DirDriftDecision {
        if sym_idx >= MAX_DIR_DRIFT_SYMS {
            return DirDriftDecision::ALLOW_ALL;
        }
        let s = &self.syms[sym_idx];
        DirDriftDecision {
            block_long: s.ready && s.block_long,
            block_short: s.ready && s.block_short,
            ready: s.ready,
            _pad: [0; 5],
            drift_6h_bps: [0.0, s.last_drift_bps as f64][usize::from(s.ready)],
        }
    }

    /// Returns `true` iff `sym_idx` has finished warmup and vetoes new entries on `side`.
    #[must_use]
    pub fn vetoes_side(&self, sym_idx: usize, side: Side) -> bool {
        let d = self.current_decision(sym_idx);
        d.ready && [d.block_short, d.block_long][usize::from(side == Side::Long)]
    }

    /// Returns the number of closed minute samples stored in the ring for `sym_idx`.
    #[must_use]
    pub const fn sample_count(&self, sym_idx: usize) -> usize {
        if sym_idx < MAX_DIR_DRIFT_SYMS {
            self.syms[sym_idx].len as usize
        } else {
            0
        }
    }
}

impl Default for DirDriftTracker {
    fn default() -> Self {
        Self::new()
    }
}
