//! Fixed-memory zero-allocation 60s post-TP first-hit (+20/-10 bps) and markout tracker (BG-01).

use crate::application::ablation_post_close::MAX_TRACKED_SYMS;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier};
use crate::domain::types::{Side, BPS_PER_UNIT};
use serde::{Deserialize, Serialize};

pub const BG01_RING_CAP: usize = 128;
pub const BG01_TIMEOUT_MS: u32 = 60_000;
const S: i64 = 1_000_000_000;
const BG01_WIN_NS: [i64; 3] = [5 * S, 15 * S, 60 * S];
type Res = Result<(), DomainError>;

/// First-passage barrier outcome within 60s post-TakeProfit (+20 bps vs -10 bps).
#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum FirstHit1020 {
    Plus20,
    Minus10,
    Timeout,
}

/// Fixed-size `64 B` post-TP first-hit and markout tracking slot.
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct Bg01Slot {
    pub close_ts_ns: i64,
    pub trade_id: u64,
    pub exit_px_e8: i64,
    pub mo_bps: [f32; 3],
    pub post_mfe_60s_bps: f32,
    pub post_mae_60s_bps: f32,
    pub tp_target_bps: f32,
    pub first_hit_ms: u32,
    pub arm_idx: u8,
    pub sym_idx: u8,
    pub side_u8: u8,
    pub first_hit_u8: u8,
    pub done_mask: u8,
    pub active: u8,
    pub _pad: [u8; 6],
}
const _: () = assert!(
    std::mem::size_of::<Bg01Slot>() == 64
        && std::mem::size_of::<[Bg01Slot; BG01_RING_CAP]>() <= 12 * 1024
);

const EMPTY_BG01: Bg01Slot = Bg01Slot {
    close_ts_ns: 0,
    trade_id: 0,
    exit_px_e8: 0,
    mo_bps: [0.0; 3],
    post_mfe_60s_bps: 0.0,
    post_mae_60s_bps: 0.0,
    tp_target_bps: 0.0,
    first_hit_ms: 0,
    arm_idx: 0,
    sym_idx: 0,
    side_u8: 0,
    first_hit_u8: 0,
    done_mask: 0,
    active: 0,
    _pad: [0; 6],
};
/// Serializable BG-01 60s post-TP first-hit forensic event (`Tier100` only).
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PostTpFirstHit60sRecord {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub tier: CapitalTier,
    pub trade_id: u64,
    pub symbol: String,
    pub side: Side,
    pub tp_target_bps: f32,
    pub mo_5s_bps: Option<f32>,
    pub mo_15s_bps: Option<f32>,
    pub mo_60s_bps: Option<f32>,
    pub post_mfe_60s_bps: f32,
    pub post_mae_60s_bps: f32,
    pub first_hit_10_20: FirstHit1020,
    pub first_hit_ms: u32,
    #[serde(default)]
    pub eof_truncated: bool,
}
/// Bounded zero-allocation 60s post-TP tracker (`128 * 64 B = 8,192 B <= 12 KiB`).
#[derive(Clone, Debug)]
pub struct Bg01Tracker {
    slots: [Bg01Slot; BG01_RING_CAP],
    next_evict: usize,
}

impl Bg01Tracker {
    /// Creates an empty fixed-capacity BG-01 tracker without heap allocation.
    pub const fn new() -> Self {
        Self {
            slots: [EMPTY_BG01; BG01_RING_CAP],
            next_evict: 0,
        }
    }
    /// Registers a closed TakeProfit trade for 60s post-exit tracking, evicting if full.
    pub fn push_tp(
        &mut self,
        (arm_idx, si): (u8, usize),
        tid: u64,
        sd: Side,
        ts: i64,
        px: i64,
        tp: f32,
    ) -> Option<Bg01Slot> {
        if si >= MAX_TRACKED_SYMS || px <= 0 || ts <= 0 {
            return None;
        }
        let (idx, evicted) = if let Some(i) = self.slots.iter().position(|s| s.active == 0) {
            (i, None)
        } else {
            let ev = self.next_evict % BG01_RING_CAP;
            self.next_evict = (ev + 1) % BG01_RING_CAP;
            let old = std::mem::take(&mut self.slots[ev]);
            (ev, (old.active != 0).then_some(old))
        };
        let mut s = EMPTY_BG01;
        (s.close_ts_ns, s.trade_id, s.exit_px_e8) = (ts, tid, px);
        s.tp_target_bps = [0.0, tp][usize::from(tp.is_finite())];
        s.first_hit_ms = BG01_TIMEOUT_MS;
        (s.arm_idx, s.sym_idx, s.side_u8, s.active) =
            (arm_idx, si as u8, u8::from(sd != Side::Long), 1);
        self.slots[idx] = s;
        evicted
    }
    /// Advances all active slots for symbol `si` on a new L2 mid and emits completed 60s records.
    pub fn on_book_mid<F>(&mut self, si: usize, mid: i64, now: i64, mut emit: F) -> Res
    where
        F: FnMut(&Bg01Slot, i64, bool) -> Res,
    {
        if si >= MAX_TRACKED_SYMS || mid <= 0 || now <= 0 {
            return Ok(());
        }
        for s in &mut self.slots {
            if s.active == 0 || s.sym_idx as usize != si || now < s.close_ts_ns || s.exit_px_e8 <= 0
            {
                continue;
            }
            let px = s.exit_px_e8 as f64;
            let r_bps = [1.0_f64, -1.0][(s.side_u8 != 0) as usize]
                * ((mid as f64 - px) / px)
                * BPS_PER_UNIT;
            let r32 = r_bps as f32;
            if r_bps.is_finite() && r32.is_finite() {
                (s.post_mfe_60s_bps, s.post_mae_60s_bps) =
                    (s.post_mfe_60s_bps.max(r32), s.post_mae_60s_bps.min(r32));
                let el = now.saturating_sub(s.close_ts_ns);
                if el <= 60 * S && s.first_hit_u8 == 0 && (r_bps >= 20.0 || r_bps <= -10.0) {
                    s.first_hit_u8 = [2, 1][usize::from(r_bps >= 20.0)];
                    s.first_hit_ms = (el / 1_000_000).clamp(0, i64::from(BG01_TIMEOUT_MS)) as u32;
                }
                for (h, &win) in BG01_WIN_NS.iter().enumerate() {
                    let bit = 1u8 << h;
                    if (s.done_mask & bit) == 0 && el >= win {
                        (s.mo_bps[h], s.done_mask) = (r32, s.done_mask | bit);
                    }
                }
                if el >= 60 * S {
                    emit(&std::mem::take(s), now, false)?;
                }
            }
        }
        Ok(())
    }
    /// Drains all remaining active slots at EOF with `eof_truncated = true`.
    pub fn drain_eof<F: FnMut(&Bg01Slot, i64, bool) -> Res>(
        &mut self,
        eof_ns: i64,
        mut emit: F,
    ) -> Res {
        for s in &mut self.slots {
            if s.active != 0 {
                let done = std::mem::take(s);
                emit(&done, eof_ns.max(done.close_ts_ns), true)?;
            }
        }
        self.next_evict = 0;
        Ok(())
    }
}
impl Default for Bg01Tracker {
    fn default() -> Self {
        Self::new()
    }
}

/// Builds a serializable `PostTpFirstHit60sRecord` (`Tier100`) from a finished or truncated slot.
pub fn build_bg01_record(
    arm: ArmId,
    sym: &str,
    s: &Bg01Slot,
    ts_ns: i64,
    eof_truncated: bool,
) -> PostTpFirstHit60sRecord {
    use FirstHit1020::*;
    const HITS: [FirstHit1020; 3] = [Timeout, Plus20, Minus10];
    PostTpFirstHit60sRecord {
        ts_ns,
        arm,
        tier: CapitalTier::tier100(),
        trade_id: s.trade_id,
        symbol: sym.to_owned(),
        side: [Side::Long, Side::Short][(s.side_u8 != 0) as usize],
        tp_target_bps: s.tp_target_bps,
        mo_5s_bps: ((s.done_mask & 1) != 0).then_some(s.mo_bps[0]),
        mo_15s_bps: ((s.done_mask & 2) != 0).then_some(s.mo_bps[1]),
        mo_60s_bps: ((s.done_mask & 4) != 0).then_some(s.mo_bps[2]),
        post_mfe_60s_bps: s.post_mfe_60s_bps,
        post_mae_60s_bps: s.post_mae_60s_bps,
        first_hit_10_20: HITS[usize::from(s.first_hit_u8 <= 2) * (s.first_hit_u8 as usize)],
        first_hit_ms: [BG01_TIMEOUT_MS, s.first_hit_ms][usize::from(s.first_hit_u8 != 0)],
        eof_truncated,
    }
}
