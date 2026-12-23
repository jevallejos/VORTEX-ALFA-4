//! Causal BG-05 exit sensors: 10s TFI ring, 15m realized sigma, 5m Kaufman ER, and L5 depth.

use std::collections::VecDeque;

use crate::domain::types::{Side, BPS_PER_UNIT, SCALE_E8};

pub(crate) type FlowQ = VecDeque<(i64, f64, f64)>;

const BG05_TFI_CAP: usize = 512;
const BG05_1M_CAP: usize = 16;
const TFI_10S_NS: i64 = 10_000_000_000;
const TFI_5S_NS: i64 = 5_000_000_000;
const ONE_MIN_NS: i64 = 60_000_000_000;

pub(crate) fn fin(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}

pub(crate) fn mid(b: i64, a: i64) -> Option<f64> {
    (b > 0 && a >= b).then_some((b as f64 + a as f64) * 5e-9)
}

pub(crate) fn l2_bbo(b: &[[i64; 2]], a: &[[i64; 2]]) -> Option<(i64, i64, i64, i64, f64)> {
    let (&[bp, bq], &[ap, aq]) = (b.first()?, a.first()?);
    Some((bp, ap, bq, aq, mid(bp, ap).filter(|_| bq > 0 && aq > 0)?))
}

pub(crate) fn pq(q: &mut FlowQ, ts: i64, win: i64, s: f64, a: f64) {
    while q.front().is_some_and(|x| x.0 < ts.saturating_sub(win)) {
        q.pop_front();
    }
    if s.is_finite() && a.is_finite() && a > 0.0 {
        (q.len() >= 2048).then(|| q.pop_front());
        q.push_back((ts, s, a));
    }
}

pub(crate) fn tr(q: &mut FlowQ, ts: i64, s: Side, qty: i64) {
    pq(q, ts, TFI_5S_NS, s.sign_f64() * (qty as f64), qty as f64);
}

pub(crate) fn qr(q: &FlowQ) -> f64 {
    let (n, d) = q.iter().fold((0.0, 0.0), |a, x| (a.0 + x.1, a.1 + x.2));
    fin(n / d).clamp(-1.0, 1.0)
}

#[inline]
fn fin_f32(v: f64) -> f32 {
    if v.is_finite() {
        let f = v as f32;
        if f.is_finite() {
            return f;
        }
    }
    0.0
}

#[inline]
fn sum_l5_e8(levels: &[[i64; 2]]) -> i128 {
    levels.iter().take(5).fold(0i128, |acc, &[px, qty]| {
        let notional = i128::from(px.max(0)).saturating_mul(i128::from(qty.max(0))) / SCALE_E8;
        acc.saturating_add(notional)
    })
}

/// Resolves L5 bid/ask notional in E8 units from explicit values or top-5 book levels.
#[must_use]
pub(crate) fn resolve_book_l5_e8(
    bids: &[[i64; 2]],
    asks: &[[i64; 2]],
    bid_l5_e8: i128,
    ask_l5_e8: i128,
) -> (i128, i128) {
    let b = if bid_l5_e8 > 0 {
        bid_l5_e8
    } else {
        sum_l5_e8(bids)
    };
    let a = if ask_l5_e8 > 0 {
        ask_l5_e8
    } else {
        sum_l5_e8(asks)
    };
    (b, a)
}

#[derive(Copy, Clone, Debug, Default)]
struct TfiTick {
    ts_ns: i64,
    signed_qty_e8: i64,
}

impl TfiTick {
    const ZERO: Self = Self {
        ts_ns: 0,
        signed_qty_e8: 0,
    };
}

/// Zero-allocation causal BG-05 per-symbol sensor state.
#[derive(Clone, Debug)]
pub struct SymbolBg05State {
    tfi_ring: [TfiTick; BG05_TFI_CAP],
    tfi_next: usize,
    mids_1m: [(i64, f64); BG05_1M_CAP],
    mids_next: usize,
    mids_len: usize,
    latest_bid_l5_e8: i128,
    latest_ask_l5_e8: i128,
}

impl SymbolBg05State {
    /// Creates an empty fixed-capacity BG-05 state with zero heap allocations.
    #[must_use]
    pub const fn new() -> Self {
        Self {
            tfi_ring: [TfiTick::ZERO; BG05_TFI_CAP],
            tfi_next: 0,
            mids_1m: [(0, 0.0); BG05_1M_CAP],
            mids_next: 0,
            mids_len: 0,
            latest_bid_l5_e8: 0,
            latest_ask_l5_e8: 0,
        }
    }

    /// Records a Bybit or Binance trade into the 10s TFI circular buffer.
    pub fn on_trade(&mut self, ts_ns: i64, side: Side, qty_e8: i64) {
        if ts_ns <= 0 || qty_e8 <= 0 {
            return;
        }
        let signed = match side {
            Side::Long => qty_e8,
            Side::Short => qty_e8.saturating_neg(),
        };
        let prev = (self.tfi_next + BG05_TFI_CAP - 1) % BG05_TFI_CAP;
        if self.tfi_ring[prev].ts_ns == ts_ns
            && (self.tfi_ring[prev].signed_qty_e8 > 0) == (signed > 0)
        {
            if let Some(sum) = self.tfi_ring[prev].signed_qty_e8.checked_add(signed) {
                self.tfi_ring[prev].signed_qty_e8 = sum;
                return;
            }
        }
        self.tfi_ring[self.tfi_next] = TfiTick {
            ts_ns,
            signed_qty_e8: signed,
        };
        self.tfi_next = (self.tfi_next + 1) % BG05_TFI_CAP;
    }

    /// Records L2 book L5 notional depth and 1-minute mid ring bucket.
    pub fn on_book(
        &mut self,
        ts_ns: i64,
        bids: &[[i64; 2]],
        asks: &[[i64; 2]],
        bid_l5_e8: i128,
        ask_l5_e8: i128,
    ) {
        let (bl5, al5) = resolve_book_l5_e8(bids, asks, bid_l5_e8, ask_l5_e8);
        self.latest_bid_l5_e8 = bl5;
        self.latest_ask_l5_e8 = al5;
        if ts_ns <= 0 {
            return;
        }
        let (Some(&[bp, _]), Some(&[ap, _])) = (bids.first(), asks.first()) else {
            return;
        };
        if bp <= 0 || ap < bp {
            return;
        }
        let mid_val = (bp as f64 + ap as f64) * 5e-9;
        if !mid_val.is_finite() || mid_val <= 0.0 {
            return;
        }
        let m_idx = ts_ns.div_euclid(ONE_MIN_NS);
        if self.mids_len == 0 {
            self.mids_1m[0] = (m_idx, mid_val);
            self.mids_next = 1;
            self.mids_len = 1;
            return;
        }
        let last_pos = (self.mids_next + BG05_1M_CAP - 1) % BG05_1M_CAP;
        let last_min = self.mids_1m[last_pos].0;
        if m_idx == last_min {
            self.mids_1m[last_pos].1 = mid_val;
        } else if m_idx > last_min {
            self.mids_1m[self.mids_next] = (m_idx, mid_val);
            self.mids_next = (self.mids_next + 1) % BG05_1M_CAP;
            self.mids_len = (self.mids_len + 1).min(BG05_1M_CAP);
        }
    }

    /// Computes strictly causal 10-second Trade-Flow Imbalance in `[-1.0, 1.0]` at `now_ns`.
    #[must_use]
    pub fn tfi_10s_at(&self, now_ns: i64) -> f32 {
        if now_ns <= 0 {
            return 0.0;
        }
        let mut buy_e8: i128 = 0;
        let mut sell_e8: i128 = 0;
        for tick in &self.tfi_ring {
            if tick.ts_ns > 0
                && tick.ts_ns <= now_ns
                && now_ns.saturating_sub(tick.ts_ns) <= TFI_10S_NS
            {
                let sq = i128::from(tick.signed_qty_e8);
                if sq > 0 {
                    buy_e8 = buy_e8.saturating_add(sq);
                } else if sq < 0 {
                    sell_e8 = sell_e8.saturating_add(sq.saturating_neg());
                }
            }
        }
        let denom = buy_e8.saturating_add(sell_e8);
        if denom <= 0 {
            return 0.0;
        }
        let num = buy_e8.saturating_sub(sell_e8);
        let raw = (num as f64) / (denom as f64);
        fin_f32(raw.clamp(-1.0, 1.0))
    }

    /// Computes 15-minute realized volatility in bps from 15 consecutive 1-minute log returns.
    #[must_use]
    pub fn sigma_15m_bps(&self) -> f32 {
        if self.mids_len < BG05_1M_CAP {
            return 0.0;
        }
        let mut sum_sq = 0.0_f64;
        for k in 1..BG05_1M_CAP {
            let p_prev = self.mids_1m[(self.mids_next + k - 1) % BG05_1M_CAP].1;
            let p_curr = self.mids_1m[(self.mids_next + k) % BG05_1M_CAP].1;
            if p_prev <= 0.0 || p_curr <= 0.0 {
                return 0.0;
            }
            let r = (p_curr / p_prev).ln();
            if !r.is_finite() {
                return 0.0;
            }
            sum_sq += r * r;
        }
        fin_f32(sum_sq.sqrt() * BPS_PER_UNIT)
    }

    /// Computes 5-minute Kaufman Efficiency Ratio in `[0.0, 1.0]` (`0.0` during warmup `< 6`).
    #[must_use]
    pub fn er_5m(&self) -> f32 {
        if self.mids_len < 6 {
            return 0.0;
        }
        let base = (self.mids_next + BG05_1M_CAP - 6) % BG05_1M_CAP;
        let p_first = self.mids_1m[base].1;
        let p_last = self.mids_1m[(base + 5) % BG05_1M_CAP].1;
        let net = (p_last - p_first).abs();
        let mut path = 0.0_f64;
        for j in 1..=5 {
            let p0 = self.mids_1m[(base + j - 1) % BG05_1M_CAP].1;
            let p1 = self.mids_1m[(base + j) % BG05_1M_CAP].1;
            path += (p1 - p0).abs();
        }
        if !net.is_finite() || !path.is_finite() || path <= 0.0 {
            return 0.0;
        }
        fin_f32((net / path).clamp(0.0, 1.0))
    }

    /// Returns opposite-side resting L5 depth when closing `side` (`ask_l5` for Long, `bid_l5` for Short).
    #[must_use]
    pub const fn opp_l5_e8(&self, side: Side) -> i128 {
        match side {
            Side::Long => self.latest_ask_l5_e8,
            Side::Short => self.latest_bid_l5_e8,
        }
    }
}

impl Default for SymbolBg05State {
    fn default() -> Self {
        Self::new()
    }
}
