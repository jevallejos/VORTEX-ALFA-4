//! Fixed-memory 16-arm 60s post-TP first-hit, BG-04/06, and markout tracker (BG-01).

pub use crate::application::ablation_bg01_eval::*;
use crate::application::ablation_post_close::MAX_TRACKED_SYMS;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::ArmId;
use crate::domain::types::{Side, BPS_PER_UNIT};

type Res = Result<(), DomainError>;

/// Single-arm fixed-capacity 128-slot ring tray (`<= 20 KiB`).
#[derive(Clone, Debug)]
pub struct Bg01ArmTray {
    slots: [Bg01Slot; BG01_RING_CAP],
    next_evict: usize,
}

const _: () = assert!(std::mem::size_of::<Bg01ArmTray>() <= 20_480);
const _: () = assert!(std::mem::size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680);

impl Bg01ArmTray {
    const NEW: Self = Self {
        slots: [EMPTY_BG01; BG01_RING_CAP],
        next_evict: 0,
    };

    #[allow(clippy::too_many_arguments)]
    fn push_tp(
        &mut self,
        (arm_idx, si): (u8, usize),
        tid: u64,
        sd: Side,
        ts: i64,
        (entry_px_e8, exit_px_e8): (i64, i64),
        tp: f32,
        exit_queue_wait_ms: u32,
    ) -> Option<Bg01Slot> {
        let (idx, evicted) = if let Some(i) = self.slots.iter().position(|s| s.active == 0) {
            (i, None)
        } else {
            let ev = self.next_evict % BG01_RING_CAP;
            self.next_evict = (ev + 1) % BG01_RING_CAP;
            let old = std::mem::take(&mut self.slots[ev]);
            (ev, (old.active != 0).then_some(old))
        };
        let mut s = EMPTY_BG01;
        (s.close_ts_ns, s.trade_id, s.entry_px_e8, s.exit_px_e8) =
            (ts, tid, entry_px_e8, exit_px_e8);
        s.tp_target_bps = [0.0, tp][usize::from(tp.is_finite())];
        s.first_hit_ms = BG01_TIMEOUT_MS;
        s.exit_queue_wait_ms = exit_queue_wait_ms;
        (s.arm_idx, s.sym_idx, s.side_u8, s.active) =
            (arm_idx, si as u8, u8::from(sd != Side::Long), 1);
        self.slots[idx] = s;
        evicted
    }

    fn on_book_bbo_l5<F>(
        &mut self,
        si: usize,
        bbo: (i64, i64),
        mid_e8: i64,
        l5_e8: (i128, i128),
        now: i64,
        emit: &mut F,
    ) -> Res
    where
        F: FnMut(&Bg01Slot, i64, bool) -> Res,
    {
        for s in &mut self.slots {
            if s.active == 0 || s.sym_idx as usize != si || now < s.close_ts_ns || s.exit_px_e8 <= 0
            {
                continue;
            }
            eval_bg04_bg06_tick(s, bbo, l5_e8, now);
            let px = s.exit_px_e8 as f64;
            let r_bps = [1.0_f64, -1.0][usize::from(s.side_u8 != 0)]
                * ((mid_e8 as f64 - px) / px)
                * BPS_PER_UNIT;
            let r32 = r_bps as f32;
            if r_bps.is_finite() && r32.is_finite() {
                (s.post_mfe_60s_bps, s.post_mae_60s_bps) =
                    (s.post_mfe_60s_bps.max(r32), s.post_mae_60s_bps.min(r32));
                let el = now.saturating_sub(s.close_ts_ns);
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

    fn drain_eof<F: FnMut(&Bg01Slot, i64, bool) -> Res>(
        &mut self,
        eof_ns: i64,
        emit: &mut F,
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

/// Bounded multi-arm BG-01/04/06 post-TP tracker with a single startup `Box` allocation.
#[derive(Clone, Debug)]
pub struct Bg01Tracker {
    trays: Box<[Bg01ArmTray; ArmId::COUNT]>,
}

impl Bg01Tracker {
    /// Creates an empty multi-arm BG-01 tracker with a single startup heap allocation.
    #[must_use]
    pub fn new() -> Self {
        Self {
            trays: Box::new([Bg01ArmTray::NEW; ArmId::COUNT]),
        }
    }

    /// Registers a closed TakeProfit trade with exit queue wait ms for 60s post-exit tracking.
    #[allow(clippy::too_many_arguments)]
    pub fn push_tp_with_qwait(
        &mut self,
        (arm_idx, si): (u8, usize),
        tid: u64,
        sd: Side,
        ts: i64,
        px: (i64, i64),
        tp: f32,
        exit_queue_wait_ms: u32,
    ) -> Option<Bg01Slot> {
        let ai = usize::from(arm_idx);
        if ai >= ArmId::COUNT || si >= MAX_TRACKED_SYMS || px.1 <= 0 || ts <= 0 {
            return None;
        }
        self.trays[ai].push_tp((arm_idx, si), tid, sd, ts, px, tp, exit_queue_wait_ms)
    }

    /// Registers a closed TakeProfit trade for 60s post-exit tracking, evicting if tray is full.
    pub fn push_tp(
        &mut self,
        (arm_idx, si): (u8, usize),
        tid: u64,
        sd: Side,
        ts: i64,
        px: (i64, i64),
        tp: f32,
    ) -> Option<Bg01Slot> {
        self.push_tp_with_qwait((arm_idx, si), tid, sd, ts, px, tp, 0)
    }

    /// Advances active slots across all arms on a new L2 BBO/mid/L5 snapshot.
    pub fn on_book_bbo_l5<F>(
        &mut self,
        si: usize,
        bbo: (i64, i64),
        mid_e8: i64,
        l5_e8: (i128, i128),
        now: i64,
        mut emit: F,
    ) -> Res
    where
        F: FnMut(&Bg01Slot, i64, bool) -> Res,
    {
        if si >= MAX_TRACKED_SYMS || mid_e8 <= 0 || now <= 0 {
            return Ok(());
        }
        for tray in self.trays.iter_mut() {
            tray.on_book_bbo_l5(si, bbo, mid_e8, l5_e8, now, &mut emit)?;
        }
        Ok(())
    }

    /// Compatibility wrapper advancing mid-only markout slots without BBO/L5 depth.
    pub fn on_book_mid<F>(&mut self, si: usize, mid_e8: i64, now: i64, emit: F) -> Res
    where
        F: FnMut(&Bg01Slot, i64, bool) -> Res,
    {
        self.on_book_bbo_l5(si, (0, 0), mid_e8, (0, 0), now, emit)
    }

    /// Drains all remaining active slots across all arm trays at EOF with `eof_truncated = true`.
    pub fn drain_eof<F: FnMut(&Bg01Slot, i64, bool) -> Res>(
        &mut self,
        eof_ns: i64,
        mut emit: F,
    ) -> Res {
        for tray in self.trays.iter_mut() {
            tray.drain_eof(eof_ns, &mut emit)?;
        }
        Ok(())
    }
}

impl Default for Bg01Tracker {
    fn default() -> Self {
        Self::new()
    }
}
