use std::{collections::BTreeMap, fs::File, io::BufWriter};

use serde::{Deserialize, Serialize};

pub use crate::application::ablation_vault_types::{
    build_open_snap_pos, classify_slot_veto, SlotVetoInfo,
};
use crate::application::{ablation_io::write_jsonl_line, ablation_post_close::MAX_TRACKED_SYMS};
use crate::domain::error::DomainError;
use crate::domain::signals::{ablation_signals::SignalEngine, ablation_types::*};
use crate::domain::types::{Side, SCALE_E8};

pub const MAX_TIERS: usize = 10;
pub const VETO_DEDUP_WINDOW_NS: i64 = 60_000_000_000;
const VETO_DEDUP_LEN: usize = MAX_TIERS * MAX_TRACKED_SYMS * 2;
const EMPTY_SLOT: MarketBar1mSlot = MarketBar1mSlot {
    open_mid_e8: 0,
    high_mid_e8: 0,
    low_mid_e8: 0,
    close_mid_e8: 0,
    min_l1_depth_e8: 0,
    spread_max_1m_bps: 0.0,
    ticks_1m: 0,
    has_l1_depth: 0,
};

fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}
fn depth_e8(px: i64, qty: i64) -> i128 {
    i128::from(px).saturating_mul(i128::from(qty.max(0))) / SCALE_E8
}

/// Fixed-size zero-allocation 1m OHLC + L1 depth accumulator slot (`96 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct MarketBar1mSlot {
    pub open_mid_e8: i128,
    pub high_mid_e8: i128,
    pub low_mid_e8: i128,
    pub close_mid_e8: i128,
    pub min_l1_depth_e8: i128,
    pub spread_max_1m_bps: f64,
    pub ticks_1m: u32,
    pub has_l1_depth: u8,
}
const _: () = assert!(std::mem::size_of::<MarketBar1mSlot>() <= 96);

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Market1mSymbol {
    pub symbol: String,
    pub mid_e8: Option<i128>,
    pub open_mid_e8: Option<i128>,
    pub high_mid_e8: Option<i128>,
    pub low_mid_e8: Option<i128>,
    pub close_mid_e8: Option<i128>,
    pub min_l1_depth_e8: Option<i128>,
    pub spread_bps: f64,
    pub spread_max_1m_bps: f64,
    pub spread_bin_bps: f64,
    pub sigma_60s_bps: f64,
    pub ticks_1m: u32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Market1mRecord {
    pub pulse_seq: u64,
    pub ts_ns: i64,
    pub btc_u_bps: f64,
    pub symbols: Vec<Market1mSymbol>,
}

#[derive(Clone, Debug)]
pub struct MarketBar1mTracker {
    slots: [MarketBar1mSlot; MAX_TRACKED_SYMS],
    last_mids_e8: [i128; MAX_TRACKED_SYMS],
    last_spread_bps: [f64; MAX_TRACKED_SYMS],
}

impl MarketBar1mTracker {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            slots: [EMPTY_SLOT; MAX_TRACKED_SYMS],
            last_mids_e8: [0; MAX_TRACKED_SYMS],
            last_spread_bps: [0.0; MAX_TRACKED_SYMS],
        }
    }

    pub fn on_book_l2(&mut self, si: usize, (bp, bq): (i64, i64), (ap, aq): (i64, i64)) {
        if si >= MAX_TRACKED_SYMS || bp <= 0 || ap <= 0 {
            return;
        }
        let mid = (i128::from(bp) + i128::from(ap)) / 2;
        if mid <= 0 {
            return;
        }
        let sp = fin(((i128::from(ap) - i128::from(bp)) as f64) * 10_000.0 / (mid as f64));
        let l1 = depth_e8(bp, bq).min(depth_e8(ap, aq));
        let s = &mut self.slots[si];
        if s.ticks_1m == 0 {
            (s.open_mid_e8, s.high_mid_e8, s.low_mid_e8, s.close_mid_e8) = (mid, mid, mid, mid);
            s.spread_max_1m_bps = sp;
        } else {
            s.high_mid_e8 = s.high_mid_e8.max(mid);
            s.low_mid_e8 = s.low_mid_e8.min(mid);
            s.close_mid_e8 = mid;
            s.spread_max_1m_bps = s.spread_max_1m_bps.max(sp);
        }
        if l1 > 0 {
            s.min_l1_depth_e8 = [l1, s.min_l1_depth_e8.min(l1)][usize::from(s.has_l1_depth != 0)];
            s.has_l1_depth = 1;
        }
        s.ticks_1m = s.ticks_1m.saturating_add(1);
        (self.last_mids_e8[si], self.last_spread_bps[si]) = (mid, sp);
    }

    pub fn build_pulse_record(
        &mut self,
        (pulse_seq, ts_ns, btc_u): (u64, i64, f64),
        spec_syms: &[String],
        sig_eng: &SignalEngine,
        bin_sp: &BTreeMap<String, f64>,
    ) -> Market1mRecord {
        let mut symbols = Vec::with_capacity(spec_syms.len().min(MAX_TRACKED_SYMS));
        for (si, sym) in spec_syms.iter().enumerate().take(MAX_TRACKED_SYMS) {
            let (slot, st) = (self.slots[si], sig_eng.symbol_state(sym));
            let sp = if self.last_mids_e8[si] > 0 {
                fin(self.last_spread_bps[si])
            } else {
                fin(st.map_or(0.0, |s| s.spread_bps()))
            };
            let sigma_60s_bps = fin(st.map_or(0.0, |s| s.sigma_60s_bps()));
            let spread_bin_bps = fin(bin_sp.get(sym.as_str()).copied().unwrap_or(0.0));
            let (o, h, l, c, l1, smax) = if slot.ticks_1m > 0 {
                let d = (slot.has_l1_depth != 0).then_some(slot.min_l1_depth_e8);
                (
                    Some(slot.open_mid_e8),
                    Some(slot.high_mid_e8),
                    Some(slot.low_mid_e8),
                    Some(slot.close_mid_e8),
                    d,
                    fin(slot.spread_max_1m_bps),
                )
            } else {
                let carry = (self.last_mids_e8[si] > 0)
                    .then_some(self.last_mids_e8[si])
                    .or_else(|| {
                        st.and_then(|x| x.latest_bbo())
                            .filter(|&(b, a, _, _)| b > 0 && a >= b)
                            .map(|(b, a, _, _)| (i128::from(b) + i128::from(a)) / 2)
                    });
                (carry, carry, carry, carry, None, sp)
            };
            symbols.push(Market1mSymbol {
                symbol: sym.clone(),
                mid_e8: c,
                open_mid_e8: o,
                high_mid_e8: h,
                low_mid_e8: l,
                close_mid_e8: c,
                min_l1_depth_e8: l1,
                spread_bps: sp,
                spread_max_1m_bps: smax,
                spread_bin_bps,
                sigma_60s_bps,
                ticks_1m: slot.ticks_1m,
            });
        }
        self.slots = [EMPTY_SLOT; MAX_TRACKED_SYMS];
        Market1mRecord {
            pulse_seq,
            ts_ns,
            btc_u_bps: fin(btc_u),
            symbols,
        }
    }

    pub fn write_pulse(
        &mut self,
        w: &mut BufWriter<File>,
        meta: (u64, i64, f64),
        spec_syms: &[String],
        sig_eng: &SignalEngine,
        bin_sp: &BTreeMap<String, f64>,
    ) -> Result<(), DomainError> {
        let rec = self.build_pulse_record(meta, spec_syms, sig_eng, bin_sp);
        write_jsonl_line(w, &rec, "market_1m")
    }
}

impl Default for MarketBar1mTracker {
    fn default() -> Self {
        Self::new()
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OpenSnap15mPos {
    pub tier: CapitalTier,
    pub trade_id: u64,
    pub symbol: String,
    pub side: Side,
    pub age_s: i64,
    pub fill_ratio_bps: i32,
    pub qty_e8: i64,
    pub entry_px_e8: i64,
    pub mark_px_e8: i64,
    pub upnl_e8: i128,
    pub open_fee_e8: i128,
    pub open_fund_e8: i128,
    pub w_op_e8: i128,
    pub is_baby: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OpenSnap15mRecord {
    pub pulse_seq: u64,
    pub ts_ns: i64,
    pub arm: ArmId,
    pub positions: Vec<OpenSnap15mPos>,
}

#[derive(Clone, Debug)]
pub struct SlotVetoDedup {
    last_ns: [i64; VETO_DEDUP_LEN],
}

impl SlotVetoDedup {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            last_ns: [0; VETO_DEDUP_LEN],
        }
    }
    pub fn should_emit(&mut self, ti: usize, si: usize, sd: usize, ts: i64) -> bool {
        if ti >= MAX_TIERS || si >= MAX_TRACKED_SYMS || sd >= 2 {
            return false;
        }
        let idx = (ti * MAX_TRACKED_SYMS + si) * 2 + sd;
        let prev = self.last_ns[idx];
        let ok = prev == 0 || ts.saturating_sub(prev) >= VETO_DEDUP_WINDOW_NS;
        if ok {
            self.last_ns[idx] = ts;
        }
        ok
    }
}

impl Default for SlotVetoDedup {
    fn default() -> Self {
        Self::new()
    }
}
