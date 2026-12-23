use std::collections::BTreeMap;

use crate::application::ablation_forensics::EntryMicroContext;
use crate::domain::arms::SymbolMask;
use crate::domain::signals::ablation_types::{
    EntrySignal, InstrumentSpecE8, LiveEvent, LEVERAGE_X,
};
use crate::domain::types::{Side, BPS_PER_UNIT, SCALE_E8};

pub fn compute_entry_order(
    s: &EntrySignal,
    sp: &InstrumentSpecE8,
    free: i128,
    target_clip: i128,
    min_clip_ok: bool,
) -> Option<Result<(i64, i64, i128), ()>> {
    let is_l = s.side == Side::Long;
    let px = sp.quantize_price([s.ask_e8, s.bid_e8][usize::from(is_l)], !is_l);
    if !((is_l && px < s.ask_e8) || (!is_l && px > s.bid_e8)) || free <= 0 || px <= 0 {
        return None;
    }
    if !min_clip_ok {
        return Some(Err(()));
    }
    let cap = target_clip.min(free.saturating_mul(LEVERAGE_X));
    let cs = cap.saturating_mul(SCALE_E8) / i128::from(px);
    let q = sp.quantize_qty_floor(cs.min(i128::from(i64::MAX)) as i64);
    let ord_not = InstrumentSpecE8::notional_e8(px, q);
    if !sp.meets_min_notional(px, q) || (ord_not / LEVERAGE_X) > free {
        Some(Err(()))
    } else {
        Some(Ok((px, q, ord_not)))
    }
}

pub fn build_entry_micro_context(
    s: &EntrySignal,
    sp: &InstrumentSpecE8,
    sb: f64,
    imb: i64,
    open: usize,
) -> EntryMicroContext {
    let fin = |v: f64| [0.0, v][usize::from(v.is_finite())];
    let (b, a, t) = (s.bid_e8 as f64, s.ask_e8 as f64, sp.tick_size_e8 as f64);
    let tk = [0.0, fin(2.0 * BPS_PER_UNIT * t / (b + a))][usize::from(t > 0.0 && b + a > 0.0)];
    EntryMicroContext {
        score_3f: fin(s.score_3f),
        u_bin_bps: fin(s.u_bps),
        spread_bin_bps: fin(sb),
        spread_byb_bps: fin(s.spread_bps),
        sigma_60s_bps: fin(s.sigma_60s_bps),
        tick_bps: tk,
        imbalance_nl_ns: imb,
        open_slots_before: open,
    }
}

/// Ordered registry mapping live `Spec` symbols to dynamic `SymbolMask(u64)` bit indices.
#[derive(Clone, Debug, Default)]
pub(crate) struct SpecRegistry {
    specs: Vec<InstrumentSpecE8>,
    syms: Vec<String>,
    index: BTreeMap<String, usize>,
}
impl SpecRegistry {
    pub(crate) fn register(&mut self, sp: &InstrumentSpecE8) -> bool {
        if let Some(&idx) = self.index.get(&sp.symbol) {
            self.specs[idx] = sp.clone();
            return true;
        }
        if self.specs.len() >= SymbolMask::MAX_SYMBOLS {
            return false;
        }
        let idx = self.specs.len();
        self.index.insert(sp.symbol.clone(), idx);
        self.syms.push(sp.symbol.clone());
        self.specs.push(sp.clone());
        true
    }
    pub(crate) fn index_of(&self, sym: &str) -> Option<usize> {
        self.index.get(sym).copied()
    }
    pub(crate) fn specs(&self) -> &[InstrumentSpecE8] {
        &self.specs
    }
    pub(crate) fn symbols(&self) -> &[String] {
        &self.syms
    }
}

pub(crate) fn ingest_runner_event(
    ev: &LiveEvent,
    counts: &mut [u64; 5],
    specs: &mut BTreeMap<String, InstrumentSpecE8>,
    books: &mut BTreeMap<String, (i64, i64)>,
    bin_spread: &mut BTreeMap<String, f64>,
) {
    match ev {
        LiveEvent::Spec {
            symbol: s,
            tick_size_e8: t,
            qty_step_e8: q,
            min_order_qty_e8: m,
            min_notional_e8: n,
            funding_interval_mins: f,
            ..
        } => {
            specs.insert(
                s.clone(),
                InstrumentSpecE8 {
                    symbol: s.clone(),
                    tick_size_e8: *t,
                    qty_step_e8: *q,
                    min_order_qty_e8: *m,
                    min_notional_e8: i128::from(*n),
                    funding_interval_mins: *f,
                },
            );
        }
        LiveEvent::BookL2 {
            symbol, bids, asks, ..
        } => {
            counts[0] += 1;
            if let (Some(&[bp, bq]), Some(&[ap, aq])) = (bids.first(), asks.first()) {
                if bp > 0 && ap >= bp && bq > 0 && aq > 0 {
                    if let Some(slot) = books.get_mut(symbol.as_str()) {
                        *slot = (bp, ap);
                    } else {
                        books.insert(symbol.clone(), (bp, ap));
                    }
                }
            }
        }
        LiveEvent::Trade { .. } => counts[1] += 1,
        LiveEvent::FundingTick { .. } => counts[2] += 1,
        LiveEvent::OracleBbo {
            symbol,
            bid_e8,
            ask_e8,
            ..
        } => {
            counts[3] += 1;
            if *bid_e8 > 0 && *ask_e8 >= *bid_e8 {
                let sb = 2e4 * (*ask_e8 - *bid_e8) as f64 / (*ask_e8 + *bid_e8) as f64;
                if sb.is_finite() {
                    if let Some(slot) = bin_spread.get_mut(symbol.as_str()) {
                        *slot = sb;
                    } else {
                        bin_spread.insert(symbol.clone(), sb);
                    }
                }
            }
        }
        LiveEvent::OracleTrade { .. } => counts[4] += 1,
        LiveEvent::FeederStatus { .. } => {}
    }
}
