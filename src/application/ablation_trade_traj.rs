use serde::{Deserialize, Serialize};

use crate::application::ablation_telemetry::OpenPosition;
use crate::domain::signals::ablation_types::InstrumentSpecE8;
use crate::domain::types::{Side, SCALE_E8};

pub const BIT_HAS_NON_STUB: u8 = 1 << 0;
pub const BIT_HAS_30M_SNAP: u8 = 1 << 1;
pub const BIT_HAS_BE_TOUCH: u8 = 1 << 2;
pub const THIRTY_MIN_NS: i64 = 1_800_000_000_000;

/// Fixed-size zero-allocation intra-trade trajectory state (32 B `Copy`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct TradeTrajectory5 {
    pub reached_non_stub_ts_ns: i64,
    pub first_be_touch_ts_ns: i64,
    pub fr_at_30m_bps: i32,
    pub upnl_at_30m_bps: i32,
    pub open_slots_same_side_at_entry: u16,
    pub flags: u8,
}
const _: () = assert!(std::mem::size_of::<TradeTrajectory5>() <= 40);

/// Inputs required to advance `TradeTrajectory5` on a symbol L2 book tick.
#[derive(Copy, Clone, Debug)]
pub struct TrajTickInput {
    pub ts_ns: i64,
    pub entry_ts_ns: i64,
    pub side: Side,
    pub entry_px_e8: i64,
    pub mark_px_e8: i64,
    pub qty_e8: i64,
    pub total_filled_qty_e8: i64,
    pub target_notional_e8: i128,
    pub open_fee_e8: i128,
    pub open_fund_e8: i128,
    pub mae_abs_bps: f64,
}

#[must_use]
pub const fn ceil_div_i128(num: i128, den: i128) -> i128 {
    if num <= 0 || den <= 0 {
        return 0;
    }
    num.saturating_add(den - 1) / den
}

const fn flag_opt<T: Copy>(flags: u8, bit: u8, val: T) -> Option<T> {
    if (flags & bit) != 0 {
        Some(val)
    } else {
        None
    }
}

impl TradeTrajectory5 {
    pub fn set_same_side(&mut self, count: usize) {
        self.open_slots_same_side_at_entry = count.min(usize::from(u16::MAX)) as u16;
    }

    pub fn on_entry_fill(&mut self, ts: i64, filled_e8: i128, target_e8: i128) {
        if (self.flags & BIT_HAS_NON_STUB) == 0
            && target_e8 > 0
            && filled_e8.saturating_mul(100) >= target_e8.saturating_mul(15)
        {
            self.reached_non_stub_ts_ns = ts;
            self.flags |= BIT_HAS_NON_STUB;
        }
    }

    pub fn on_book_tick(&mut self, i: &TrajTickInput) {
        let age = i.ts_ns.saturating_sub(i.entry_ts_ns);
        if age < THIRTY_MIN_NS || i.entry_px_e8 <= 0 || i.mark_px_e8 <= 0 {
            return;
        }
        let epx = i128::from(i.entry_px_e8);
        let diff = (i128::from(i.mark_px_e8) - epx) * [1, -1][usize::from(i.side != Side::Long)];
        if (self.flags & BIT_HAS_30M_SNAP) == 0 {
            let fn_e8 = InstrumentSpecE8::notional_e8(i.entry_px_e8, i.total_filled_qty_e8);
            let fr = if i.target_notional_e8 > 0 {
                (fn_e8.saturating_mul(10_000) / i.target_notional_e8).clamp(0, i128::from(i32::MAX))
                    as i32
            } else {
                0
            };
            let upnl = (diff.saturating_mul(10_000) / epx)
                .clamp(i128::from(i32::MIN), i128::from(i32::MAX)) as i32;
            (self.fr_at_30m_bps, self.upnl_at_30m_bps) = (fr, upnl);
            self.flags |= BIT_HAS_30M_SNAP;
        }
        if (self.flags & BIT_HAS_BE_TOUCH) == 0
            && i.mae_abs_bps.is_finite()
            && i.mae_abs_bps >= 50.0
        {
            let gross_mtm = diff.saturating_mul(i128::from(i.qty_e8)) / SCALE_E8;
            let not_now = InstrumentSpecE8::notional_e8(i.mark_px_e8, i.qty_e8);
            let exit_fee = ceil_div_i128(not_now.saturating_mul(2), 10_000);
            let net = gross_mtm
                .saturating_sub(i.open_fee_e8)
                .saturating_sub(exit_fee)
                .saturating_sub(i.open_fund_e8);
            if net >= 0 {
                self.first_be_touch_ts_ns = i.ts_ns;
                self.flags |= BIT_HAS_BE_TOUCH;
            }
        }
    }

    #[must_use]
    pub const fn reached_non_stub_ts_ns(&self) -> Option<i64> {
        flag_opt(self.flags, BIT_HAS_NON_STUB, self.reached_non_stub_ts_ns)
    }
    #[must_use]
    pub const fn fr_at_30m_bps(&self) -> Option<i32> {
        flag_opt(self.flags, BIT_HAS_30M_SNAP, self.fr_at_30m_bps)
    }
    #[must_use]
    pub const fn upnl_at_30m_bps(&self) -> Option<i32> {
        flag_opt(self.flags, BIT_HAS_30M_SNAP, self.upnl_at_30m_bps)
    }
    #[must_use]
    pub const fn first_be_touch_ts_ns(&self) -> Option<i64> {
        flag_opt(self.flags, BIT_HAS_BE_TOUCH, self.first_be_touch_ts_ns)
    }
    #[must_use]
    pub const fn open_slots_same_side_at_entry(&self) -> u16 {
        self.open_slots_same_side_at_entry
    }
}

pub fn update_pos_traj_on_fill(p: &mut OpenPosition, target_e8: i128, ts_ns: i64) {
    let tq = p.qty_e8.saturating_add(p.partial_exit.closed_qty_e8);
    let filled = InstrumentSpecE8::notional_e8(p.entry_px_e8, tq);
    p.traj.on_entry_fill(ts_ns, filled, target_e8);
}

pub fn update_pos_traj_on_book(p: &mut OpenPosition, tgt: i128, bbo: Option<(i64, i64)>, ts: i64) {
    let Some((b, a)) = bbo.filter(|&(b, a)| b > 0 && a >= b) else {
        return;
    };
    let m = p.sprt.mae_bps;
    let inp = TrajTickInput {
        ts_ns: ts,
        entry_ts_ns: p.entry_ts_ns,
        side: p.side,
        entry_px_e8: p.entry_px_e8,
        mark_px_e8: [a, b][usize::from(p.side == Side::Long)],
        qty_e8: p.qty_e8,
        total_filled_qty_e8: p.qty_e8.saturating_add(p.partial_exit.closed_qty_e8),
        target_notional_e8: tgt,
        open_fee_e8: p.entry_fees_e8,
        open_fund_e8: p.funding_cost_e8,
        mae_abs_bps: [0.0, (-m).max(0.0)][usize::from(m.is_finite())],
    };
    p.traj.on_book_tick(&inp);
}
