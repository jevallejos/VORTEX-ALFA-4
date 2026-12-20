//! 1 Hz ring-buffer blackbox flight recorder for near-liquidation, fast-dd, and liquidation events.

use crate::application::ablation_post_close::MAX_TRACKED_SYMS;
pub use crate::domain::signals::ablation_types::NEAR_LIQ_10PCT_MAE_BPS;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier, LIQUIDATION_ADVERSE_BPS};
use crate::domain::types::{Side, SCALE_E8};
use serde::{Deserialize, Serialize};

pub const FLIGHT_RING_SECS: usize = 60;
pub const FLIGHT_DEDUP_WINDOW_NS: i64 = 300_000_000_000;
pub const FLIGHT_MAX_ARMS: usize = 16;
pub const FLIGHT_MAX_TIERS: usize = 10;
pub const FAST_DD_500BP_MAX_SECS: u32 = 600;
const FLIGHT_TRIGGERS: usize = 3;
const FLIGHT_DEDUP_LEN: usize =
    FLIGHT_MAX_ARMS * FLIGHT_MAX_TIERS * MAX_TRACKED_SYMS * 2 * FLIGHT_TRIGGERS;

/// Compact 1-second market microstructure and volatility snapshot.
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct FlightSample1s {
    pub sec_epoch: i64,
    pub mid_e8: i64,
    pub mark_e8: i64,
    pub bid_l1_e8: i64,
    pub ask_l1_e8: i64,
    pub buy_vol_1s_e8: i64,
    pub sell_vol_1s_e8: i64,
    pub spread_bps: f32,
    pub sigma_60s_bps: f32,
    pub hawkes_rho: f32,
}
const _: () = assert!(std::mem::size_of::<FlightSample1s>() <= 96);
/// Trigger classification that emitted a flight blackbox record.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum FlightTrigger {
    #[serde(rename = "near_liq_10pct")]
    NearLiq10pct,
    #[serde(rename = "isolated_liquidation")]
    IsolatedLiquidation,
    #[serde(rename = "fast_dd_500bp")]
    FastDd500bp,
}

/// Complete forensic snapshot emitted when a near-liquidation, fast-drawdown, or liquidation fires.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct FlightBlackboxRecord {
    pub ts_ns: i64,
    pub arm: ArmId,
    pub tier: CapitalTier,
    #[serde(default)]
    pub trade_id: u64,
    pub symbol: String,
    pub side: Side,
    pub trigger: FlightTrigger,
    pub entry_px_e8: i64,
    pub mark_px_e8: i64,
    pub mae_bps: f64,
    pub dist_liq_pct: f64,
    pub samples: Vec<FlightSample1s>,
}
/// Saturates an `i128` value to `[i64::MIN, i64::MAX]` without overflowing.
#[must_use]
pub const fn clamp_i128_to_i64(v: i128) -> i64 {
    if v > i64::MAX as i128 {
        i64::MAX
    } else if v < i64::MIN as i128 {
        i64::MIN
    } else {
        v as i64
    }
}
fn fin_f32(v: f64) -> f32 {
    let f = v as f32;
    [0.0, f][usize::from(v.is_finite() && f.is_finite())]
}
fn fin_f64(v: f64) -> f64 {
    [0.0, v][usize::from(v.is_finite())]
}
fn notional_e8(px_e8: i64, qty_e8: i64) -> i64 {
    clamp_i128_to_i64(i128::from(px_e8).saturating_mul(i128::from(qty_e8.max(0))) / SCALE_E8).max(0)
}
fn set_book(s: &mut FlightSample1s, px: [i64; 3], spread_bps: f32) {
    (s.mid_e8, s.bid_l1_e8, s.ask_l1_e8, s.spread_bps) = (px[0], px[1], px[2], spread_bps);
}

/// Fixed-capacity 1 Hz ring-buffer flight recorder across all tracked symbols.
#[derive(Clone, Debug)]
pub struct FlightRecorder {
    rings: Box<[[FlightSample1s; FLIGHT_RING_SECS]]>,
    last_sec: [i64; MAX_TRACKED_SYMS],
    last_state: [FlightSample1s; MAX_TRACKED_SYMS],
    dedup_ns: Box<[i64]>,
    tier_table: [i128; FLIGHT_MAX_TIERS],
}
impl FlightRecorder {
    /// Allocates the per-symbol 60-second ring buffers and dedup table once at startup.
    #[must_use]
    pub fn new() -> Self {
        Self {
            rings: vec![[FlightSample1s::default(); FLIGHT_RING_SECS]; MAX_TRACKED_SYMS]
                .into_boxed_slice(),
            last_sec: [0; MAX_TRACKED_SYMS],
            last_state: [FlightSample1s::default(); MAX_TRACKED_SYMS],
            dedup_ns: vec![0; FLIGHT_DEDUP_LEN].into_boxed_slice(),
            tier_table: [0; FLIGHT_MAX_TIERS],
        }
    }
    fn slot_ready(&self, si: usize, ts_ns: i64) -> bool {
        si < MAX_TRACKED_SYMS
            && ts_ns > 0
            && ts_ns.div_euclid(1_000_000_000) > 0
            && ts_ns.div_euclid(1_000_000_000) >= self.last_sec[si]
    }
    fn prepare_slot(&mut self, si: usize, ts_ns: i64) -> Option<&mut FlightSample1s> {
        if !self.slot_ready(si, ts_ns) {
            return None;
        }
        let sec = ts_ns.div_euclid(1_000_000_000);
        let idx = sec.rem_euclid(FLIGHT_RING_SECS as i64) as usize;
        let slot_ref = self.rings.get_mut(si)?.get_mut(idx)?;
        if sec > self.last_sec[si] {
            let mut init = self.last_state[si];
            init.sec_epoch = sec;
            (init.buy_vol_1s_e8, init.sell_vol_1s_e8, init.hawkes_rho) = (0, 0, 0.0);
            *slot_ref = init;
            self.last_sec[si] = sec;
        }
        Some(slot_ref)
    }
    fn vol_slot(&mut self, si: usize, ts: i64, s: f32, r: f32) -> Option<&mut FlightSample1s> {
        let slot = self.prepare_slot(si, ts)?;
        slot.sigma_60s_bps = s;
        slot.hawkes_rho = slot.hawkes_rho.max(r);
        Some(slot)
    }
    /// Records an L2 top-of-book update for symbol slot `si`.
    pub fn on_book_l2(
        &mut self,
        si: usize,
        ts: i64,
        (bp, bq): (i64, i64),
        (ap, aq): (i64, i64),
        sg: f64,
        rho: f64,
    ) {
        if !self.slot_ready(si, ts) || bp <= 0 || ap < bp {
            return;
        }
        let mid = clamp_i128_to_i64((i128::from(bp) + i128::from(ap)) / 2);
        let px = [mid, notional_e8(bp, bq), notional_e8(ap, aq)];
        let sp = fin_f32(((i128::from(ap) - i128::from(bp)) as f64) * 1e4 / (mid.max(1) as f64));
        let (s, r) = (fin_f32(sg), fin_f32(rho));
        let ls = &mut self.last_state[si];
        (ls.sigma_60s_bps, ls.hawkes_rho) = (s, r);
        set_book(ls, px, sp);
        if let Some(slot) = self.vol_slot(si, ts, s, r) {
            set_book(slot, px, sp);
        }
    }
    /// Accumulates a trade notional into the 1-second buy/sell volume bucket for symbol slot `si`.
    pub fn on_trade(&mut self, si: usize, ts: i64, side: Side, pq: (i64, i64), sr: (f64, f64)) {
        if !self.slot_ready(si, ts) || pq.0 <= 0 || pq.1 <= 0 {
            return;
        }
        let (not, s, r) = (notional_e8(pq.0, pq.1), fin_f32(sr.0), fin_f32(sr.1));
        let ls = &mut self.last_state[si];
        (ls.sigma_60s_bps, ls.hawkes_rho) = (s, r);
        if let Some(slot) = self.vol_slot(si, ts, s, r) {
            let v = if side == Side::Long {
                &mut slot.buy_vol_1s_e8
            } else {
                &mut slot.sell_vol_1s_e8
            };
            *v = v.saturating_add(not);
        }
    }
    /// Updates the mark price snapshot for symbol slot `si`.
    pub fn on_funding_tick(&mut self, si: usize, ts_ns: i64, mark_px_e8: i64) {
        if !self.slot_ready(si, ts_ns) || mark_px_e8 <= 0 {
            return;
        }
        self.last_state[si].mark_e8 = mark_px_e8;
        if let Some(slot) = self.prepare_slot(si, ts_ns) {
            slot.mark_e8 = mark_px_e8;
        }
    }
    /// Returns the raw 60-second ring buffer slice for symbol slot `si`, if valid.
    #[must_use]
    pub fn ring_slice(&self, si: usize) -> Option<&[FlightSample1s; FLIGHT_RING_SECS]> {
        self.rings.get(si)
    }
    /// Returns up to 60 causal 1-second samples at or before `now_ns` (or latest if `now_ns <= 0`), sorted ascending.
    #[must_use]
    pub fn snapshot_samples_at(&self, si: usize, now_ns: i64) -> Vec<FlightSample1s> {
        if si >= MAX_TRACKED_SYMS {
            return Vec::new();
        }
        let now_sec =
            [self.last_sec[si], now_ns.div_euclid(1_000_000_000)][usize::from(now_ns > 0)];
        if now_sec <= 0 {
            return Vec::new();
        }
        let min_sec = now_sec.saturating_sub(FLIGHT_RING_SECS as i64).max(0);
        let mut out: Vec<_> = self.rings[si]
            .iter()
            .copied()
            .filter(|s| s.sec_epoch > min_sec && s.sec_epoch <= now_sec)
            .collect();
        out.sort_unstable_by_key(|s| s.sec_epoch);
        out
    }
    /// Returns the last up to 60 valid 1-second samples for symbol slot `si`, sorted ascending.
    #[must_use]
    pub fn snapshot_samples(&self, si: usize) -> Vec<FlightSample1s> {
        self.snapshot_samples_at(si, 0)
    }
    /// Maps any positive `CapitalTier` (including custom `--tiers`) deterministically to `0..FLIGHT_MAX_TIERS`.
    pub fn resolve_tier_idx(&mut self, tier: CapitalTier) -> Option<usize> {
        let w = tier.initial_wallet_e8();
        if w <= 0 {
            return None;
        }
        self.tier_table.iter().position(|&x| x == w).or_else(|| {
            let i = self.tier_table.iter().position(|&x| x == 0)?;
            self.tier_table[i] = w;
            Some(i)
        })
    }
    /// Returns `true` and records `ts_ns` if `(arm_idx, tier_idx, si, side, trigger)` is outside cooldown.
    pub fn should_emit_for_tier(
        &mut self,
        ai: usize,
        ti: usize,
        si: usize,
        side: Side,
        trigger: FlightTrigger,
        ts: i64,
    ) -> bool {
        if ai >= FLIGHT_MAX_ARMS || ti >= FLIGHT_MAX_TIERS || si >= MAX_TRACKED_SYMS || ts <= 0 {
            return false;
        }
        let (sd, tr) = (usize::from(side != Side::Long), trigger as usize);
        let idx = (((ai * FLIGHT_MAX_TIERS + ti) * MAX_TRACKED_SYMS + si) * 2 + sd)
            * FLIGHT_TRIGGERS
            + tr;
        let prev = self.dedup_ns[idx];
        let ok = prev == 0 || ts.saturating_sub(prev) >= FLIGHT_DEDUP_WINDOW_NS;
        if ok {
            self.dedup_ns[idx] = ts;
        }
        ok
    }
    /// Returns `true` and records `ts_ns` if `(arm_idx, tier, si, side, trigger)` is outside cooldown.
    pub fn should_emit_tier(
        &mut self,
        ai: usize,
        tier: CapitalTier,
        si: usize,
        side: Side,
        trigger: FlightTrigger,
        ts: i64,
    ) -> bool {
        if ai >= FLIGHT_MAX_ARMS || si >= MAX_TRACKED_SYMS || ts <= 0 {
            return false;
        }
        let Some(ti) = self.resolve_tier_idx(tier) else {
            return false;
        };
        self.should_emit_for_tier(ai, ti, si, side, trigger, ts)
    }
    /// Legacy compatibility wrapper delegating to `tier_idx = 0`.
    pub fn should_emit(
        &mut self,
        ai: usize,
        si: usize,
        side: Side,
        trigger: FlightTrigger,
        ts: i64,
    ) -> bool {
        self.should_emit_for_tier(ai, 0, si, side, trigger, ts)
    }
    /// Builds a blackbox record with `trade_id` and causal ring-buffer samples if dedup permits.
    pub fn try_build_record_with_tid(
        &mut self,
        (ai, si): (usize, usize),
        meta: (ArmId, CapitalTier, &str, Side, FlightTrigger),
        tid: u64,
        px: (i64, i64, f64, f64),
        ts: i64,
    ) -> Option<FlightBlackboxRecord> {
        if !self.should_emit_tier(ai, meta.1, si, meta.3, meta.4, ts) {
            return None;
        }
        Some(FlightBlackboxRecord {
            ts_ns: ts,
            arm: meta.0,
            tier: meta.1,
            trade_id: tid,
            symbol: meta.2.to_owned(),
            side: meta.3,
            trigger: meta.4,
            entry_px_e8: px.0,
            mark_px_e8: px.1,
            mae_bps: fin_f64(px.2),
            dist_liq_pct: fin_f64(px.3),
            samples: self.snapshot_samples_at(si, ts),
        })
    }
    /// Builds a blackbox record with `trade_id = 0` for compatibility.
    pub fn try_build_record(
        &mut self,
        arm_si: (usize, usize),
        meta: (ArmId, CapitalTier, &str, Side, FlightTrigger),
        px: (i64, i64, f64, f64),
        ts: i64,
    ) -> Option<FlightBlackboxRecord> {
        self.try_build_record_with_tid(arm_si, meta, 0, px, ts)
    }
    /// Computes remaining percentage distance to isolated liquidation from MAE in basis points.
    #[must_use]
    pub fn calc_dist_liq_pct(mae_bps: f64) -> f64 {
        [0.0, ((-LIQUIDATION_ADVERSE_BPS - mae_bps) / 100.0).max(0.0)]
            [usize::from(mae_bps.is_finite())]
    }
}
impl Default for FlightRecorder {
    fn default() -> Self {
        Self::new()
    }
}
