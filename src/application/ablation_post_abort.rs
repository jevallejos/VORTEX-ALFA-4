//! PA-01 post-abort 15s counterfactual entry-fill and BBO-markout tracker (zero-alloc hot path).

use crate::application::ablation_post_close::MAX_TRACKED_SYMS;
use crate::domain::arms::universes::{M3_11, M5_HEAVY_EXTRA_6};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier, QueueAbortReason};
use crate::domain::types::{Side, BPS_PER_UNIT};
use serde::{Deserialize, Serialize};

type Res = Result<(), DomainError>;
pub const PA01_WIN_5S_NS: i64 = 5_000_000_000;
pub const PA01_WIN_15S_NS: i64 = 15_000_000_000;
pub const PA01_TIMEOUT_MS: u32 = 15_000;
#[rustfmt::skip]
pub const M4_ONLY_6: [&str; 6] = ["PENDLEUSDT", "EDENUSDT", "ENAUSDT", "STRKUSDT", "1000PEPEUSDT", "ALGOUSDT"];

#[rustfmt::skip]
#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum PostAbortReason { OracleToxic, AdverseQueueDepletion, StaleBehindBbo }
#[rustfmt::skip]
impl From<QueueAbortReason> for PostAbortReason {
    fn from(r: QueueAbortReason) -> Self { [Self::OracleToxic, Self::AdverseQueueDepletion][r as usize] }
}
#[rustfmt::skip]
#[derive(Copy, Clone, Debug, PartialEq)]
pub struct AbortedEntryMeta {
    pub side: Side, pub reason: PostAbortReason, pub limit_px_e8: i64,
    pub wait_ms: u32, pub q_ratio: f32, pub u_bps: f32,
}
#[must_use]
pub fn canonical_pa01_owner(symbol: &str) -> Option<ArmId> {
    const OWNERS: [(&[&str], ArmId); 3] = [
        (&M3_11, ArmId::M3CycleV2),
        (&M5_HEAVY_EXTRA_6, ArmId::M5HeavyCycleV2),
        (&M4_ONLY_6, ArmId::M4FortressV3),
    ];
    OWNERS
        .iter()
        .find(|(u, _)| u.contains(&symbol))
        .map(|&(_, a)| a)
}

#[rustfmt::skip]
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct PostAbort15sSlot {
    pub abort_ts_ns: i64, pub limit_px_e8: i64, pub wait_ms: u32, pub would_fill_ms: u32,
    pub q_ratio: f32, pub u_bps: f32, pub mo_5s_bbo_bps: f32, pub mo_15s_bbo_bps: f32,
    pub mfe_15s_bbo_bps: f32, pub mae_15s_bbo_bps: f32, pub arm_idx: u8, pub sym_idx: u8,
    pub side_u8: u8, pub reason_u8: u8, pub done_mask: u8, pub active: u8, pub _pad: [u8; 10],
}
const _: () = assert!(std::mem::size_of::<PostAbort15sSlot>() == 64);
#[rustfmt::skip]
const EMPTY_PA01: PostAbort15sSlot = PostAbort15sSlot {
    abort_ts_ns: 0, limit_px_e8: 0, wait_ms: 0, would_fill_ms: 0, q_ratio: 0.0, u_bps: 0.0,
    mo_5s_bbo_bps: 0.0, mo_15s_bbo_bps: 0.0, mfe_15s_bbo_bps: 0.0, mae_15s_bbo_bps: 0.0,
    arm_idx: 0, sym_idx: 0, side_u8: 0, reason_u8: 0, done_mask: 0, active: 0, _pad: [0; 10],
};

#[rustfmt::skip]
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PostAbort15sRecord {
    pub ts_ns: i64, pub arm: ArmId, pub tier: CapitalTier, pub symbol: String, pub side: Side,
    pub reason: PostAbortReason, pub limit_px_e8: i64, pub wait_ms: u32, pub q_ratio: f32,
    pub u_bps: f32, pub would_fill_ms: Option<u32>, pub mo_5s_bbo_bps: Option<f32>,
    pub mo_15s_bbo_bps: Option<f32>, pub mfe_15s_bbo_bps: f32, pub mae_15s_bbo_bps: f32,
    pub done_mask: u8, #[serde(default)] pub eof_truncated: bool,
}
#[rustfmt::skip]
#[derive(Clone, Debug)]
pub struct PostAbort15sTracker { slots: [[PostAbort15sSlot; 2]; MAX_TRACKED_SYMS] }
const _: () = assert!(std::mem::size_of::<PostAbort15sTracker>() == 48 * 64);
#[rustfmt::skip]
impl Default for PostAbort15sTracker { fn default() -> Self { Self::new() } }
#[rustfmt::skip]
fn elapsed_ms(el: i64) -> u32 { (el / 1_000_000).clamp(0, i64::from(PA01_TIMEOUT_MS)) as u32 }

impl PostAbort15sTracker {
    #[rustfmt::skip] #[must_use]
    pub const fn new() -> Self { Self { slots: [[EMPTY_PA01; 2]; MAX_TRACKED_SYMS] } }
    pub fn push_abort(&mut self, arm: u8, si: usize, ts: i64, m: AbortedEntryMeta) -> bool {
        let sd = usize::from(m.side != Side::Long);
        if si >= MAX_TRACKED_SYMS || ts <= 0 || m.limit_px_e8 <= 0 || self.slots[si][sd].active != 0
        {
            return false;
        }
        let mut s = EMPTY_PA01;
        (s.abort_ts_ns, s.limit_px_e8, s.wait_ms) = (ts, m.limit_px_e8, m.wait_ms);
        s.q_ratio = [0.0, m.q_ratio][usize::from(m.q_ratio.is_finite())];
        s.u_bps = [0.0, m.u_bps][usize::from(m.u_bps.is_finite())];
        (s.arm_idx, s.sym_idx, s.side_u8, s.reason_u8, s.active) =
            (arm, si as u8, sd as u8, m.reason as u8, 1);
        self.slots[si][sd] = s;
        true
    }
    pub fn on_book_bbo<F>(&mut self, si: usize, (b, a): (i64, i64), now: i64, mut emit: F) -> Res
    where
        F: FnMut(&PostAbort15sSlot, i64, bool) -> Res,
    {
        if si >= MAX_TRACKED_SYMS || b <= 0 || a < b || now <= 0 {
            return Ok(());
        }
        for s in &mut self.slots[si] {
            if s.active == 0 || now < s.abort_ts_ns || s.limit_px_e8 <= 0 {
                continue;
            }
            let (el, long) = (now.saturating_sub(s.abort_ts_ns), s.side_u8 == 0);
            let crossed = (long && a <= s.limit_px_e8) || (!long && b >= s.limit_px_e8);
            if (s.done_mask & 4) == 0 && el <= PA01_WIN_15S_NS && crossed {
                (s.would_fill_ms, s.done_mask) = (elapsed_ms(el), s.done_mask | 4);
            }
            let (ex, lp) = ([a, b][usize::from(long)] as f64, s.limit_px_e8 as f64);
            let r = [-1.0_f64, 1.0][usize::from(long)] * ((ex - lp) / lp) * BPS_PER_UNIT;
            let r32 = r as f32;
            if r.is_finite() && r32.is_finite() {
                s.mfe_15s_bbo_bps = s.mfe_15s_bbo_bps.max(r32);
                s.mae_15s_bbo_bps = s.mae_15s_bbo_bps.min(r32);
                if (s.done_mask & 1) == 0 && el >= PA01_WIN_5S_NS {
                    (s.mo_5s_bbo_bps, s.done_mask) = (r32, s.done_mask | 1);
                }
                if (s.done_mask & 2) == 0 && el >= PA01_WIN_15S_NS {
                    (s.mo_15s_bbo_bps, s.done_mask) = (r32, s.done_mask | 2);
                }
            }
            if el >= PA01_WIN_15S_NS {
                emit(&std::mem::take(s), now, false)?;
            }
        }
        Ok(())
    }
    pub fn on_trade(&mut self, si: usize, sd: Side, px: i64, now: i64) {
        if si >= MAX_TRACKED_SYMS || px <= 0 || now <= 0 {
            return;
        }
        for s in &mut self.slots[si] {
            let el = now.saturating_sub(s.abort_ts_ns);
            let active = s.active != 0 && (s.done_mask & 4) == 0 && now >= s.abort_ts_ns;
            let hit = if s.side_u8 == 0 {
                px < s.limit_px_e8 || (px == s.limit_px_e8 && sd == Side::Short)
            } else {
                px > s.limit_px_e8 || (px == s.limit_px_e8 && sd == Side::Long)
            };
            if active && el <= PA01_WIN_15S_NS && hit {
                (s.would_fill_ms, s.done_mask) = (elapsed_ms(el), s.done_mask | 4);
            }
        }
    }
    pub fn drain_eof<F>(&mut self, eof_ns: i64, mut emit: F) -> Res
    where
        F: FnMut(&PostAbort15sSlot, i64, bool) -> Res,
    {
        for s in self.slots.iter_mut().flatten().filter(|s| s.active != 0) {
            let done = std::mem::take(s);
            emit(&done, eof_ns.max(done.abort_ts_ns), true)?;
        }
        Ok(())
    }
}

#[rustfmt::skip]
#[must_use]
pub fn build_post_abort_record(
    arm: ArmId, sym: &str, s: &PostAbort15sSlot, ts_ns: i64, eof_truncated: bool,
) -> PostAbort15sRecord {
    const R: [PostAbortReason; 3] = [
        PostAbortReason::OracleToxic, PostAbortReason::AdverseQueueDepletion, PostAbortReason::StaleBehindBbo,
    ];
    PostAbort15sRecord {
        ts_ns, arm, tier: CapitalTier::tier100(), symbol: sym.to_owned(),
        side: [Side::Long, Side::Short][usize::from(s.side_u8 != 0)],
        reason: R[usize::from(s.reason_u8 <= 2) * (s.reason_u8 as usize)],
        limit_px_e8: s.limit_px_e8, wait_ms: s.wait_ms, q_ratio: s.q_ratio, u_bps: s.u_bps,
        would_fill_ms: ((s.done_mask & 4) != 0).then_some(s.would_fill_ms),
        mo_5s_bbo_bps: ((s.done_mask & 1) != 0).then_some(s.mo_5s_bbo_bps),
        mo_15s_bbo_bps: ((s.done_mask & 2) != 0).then_some(s.mo_15s_bbo_bps),
        mfe_15s_bbo_bps: s.mfe_15s_bbo_bps, mae_15s_bbo_bps: s.mae_15s_bbo_bps,
        done_mask: s.done_mask, eof_truncated,
    }
}
