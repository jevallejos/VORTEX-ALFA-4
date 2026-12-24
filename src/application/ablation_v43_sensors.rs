//! Causal microstructure entry/exit, queue-realism, TP ceiling, and host-RSS sensors.

use serde::{Deserialize, Serialize};

use crate::application::ablation_telemetry::OpenPosition;
use crate::domain::arms::m2_steroids_core::GREEN_OPT_TP_MAX_BPS;
use crate::domain::signals::ablation_signals::{SignalEngine, SymbolMicroState};
use crate::domain::signals::ablation_types::ExitReason;
use crate::domain::types::{Side, BPS_PER_UNIT, SCALE_E8};

/// Causal entry-time L1/L5/basis/OFI/TFI/ER/sigma/BTC/Hawkes/spread snapshot (`56 B <= 64 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct EntryMicroSnap {
    pub entry_bid_l1_e8: i64,
    pub entry_ask_l1_e8: i64,
    pub entry_basis_bps: f32,
    pub entry_ofi_10s: f32,
    pub entry_hawkes_rho: f32,
    pub entry_spread_bps: f32,
    pub entry_tfi_10s: f32,
    pub entry_er_5m: f32,
    pub entry_sigma_15m_bps: f32,
    pub entry_btc_u_bps: f32,
    pub entry_same_l5_usd: f32,
}
const _: () = assert!(
    std::mem::size_of::<EntryMicroSnap>() == 56 && std::mem::size_of::<EntryMicroSnap>() <= 64
);

/// Entry queue fill realism metrics (`12 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct QueueFillRealism {
    pub queue_wait_ms: u32,
    pub l1_ratio_at_fill: f32,
    pub partial_fills: u16,
}
const _: () = assert!(std::mem::size_of::<QueueFillRealism>() == 12);

/// Causal exit-time microstructure snapshot (`48 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct ExitMicroSnap {
    #[serde(
        default,
        deserialize_with = "crate::domain::signals::ablation_enums::de_i128"
    )]
    pub exit_opp_l5_e8: i128,
    pub exit_sigma_60s_bps: f32,
    pub exit_spread_byb_bps: f32,
    pub exit_ofi_10s: f32,
    pub exit_u_bin_bps: f32,
    pub exit_tfi_10s: f32,
    pub exit_sigma_15m_bps: f32,
    pub exit_er_5m: f32,
}
const _: () = assert!(
    std::mem::size_of::<ExitMicroSnap>() == 48 && std::mem::size_of::<ExitMicroSnap>() <= 48
);

/// Take-profit target and ceiling-clamp diagnostic metrics (`12 B <= 16 B`).
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct TpCeilingDiag {
    pub tp_target_bps: f32,
    pub exit_overshoot_bps: f32,
    pub tp_clamped_16: u8,
}
const _: () = assert!(std::mem::size_of::<TpCeilingDiag>() == 12);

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
fn fin_f32_direct(v: f32) -> f32 {
    if v.is_finite() {
        v
    } else {
        0.0
    }
}

#[inline]
fn notional_e8(px_e8: i64, qty_e8: i64) -> i64 {
    if px_e8 <= 0 || qty_e8 <= 0 {
        return 0;
    }
    let raw = i128::from(px_e8).saturating_mul(i128::from(qty_e8)) / SCALE_E8;
    raw.clamp(0, i128::from(i64::MAX)) as i64
}

/// Captures entry-time microstructure telemetry from `SymbolMicroState` at `ts_ns` (BV-03/BV-03B).
#[must_use]
pub fn capture_entry_micro_snap(
    st: Option<&SymbolMicroState>,
    side: Side,
    btc_u_bps: f64,
    ts_ns: i64,
) -> EntryMicroSnap {
    let Some(s) = st else {
        return EntryMicroSnap {
            entry_btc_u_bps: fin_f32(btc_u_bps),
            ..EntryMicroSnap::default()
        };
    };
    let (entry_bid_l1_e8, entry_ask_l1_e8) = s.latest_bbo().map_or((0, 0), |(bp, ap, bq, aq)| {
        (notional_e8(bp, bq), notional_e8(ap, aq))
    });
    let same_l5_e8 = s.bg05.opp_l5_e8(match side {
        Side::Long => Side::Short,
        Side::Short => Side::Long,
    });
    let entry_same_l5_usd = if same_l5_e8 > 0 {
        fin_f32((same_l5_e8 as f64) / (SCALE_E8 as f64))
    } else {
        0.0
    };
    EntryMicroSnap {
        entry_bid_l1_e8,
        entry_ask_l1_e8,
        entry_basis_bps: fin_f32_direct(s.last_basis_bps()),
        entry_ofi_10s: fin_f32(s.ofi_10s_at(ts_ns)),
        entry_hawkes_rho: fin_f32(s.hawkes_rho_at(ts_ns)),
        entry_spread_bps: fin_f32(s.spread_bps()),
        entry_tfi_10s: fin_f32_direct(s.bg05.tfi_10s_at(ts_ns)),
        entry_er_5m: fin_f32_direct(s.bg05.er_5m()),
        entry_sigma_15m_bps: fin_f32_direct(s.bg05.sigma_15m_bps()),
        entry_btc_u_bps: fin_f32(btc_u_bps),
        entry_same_l5_usd,
    }
}

/// Captures exit-time microstructure telemetry from `SymbolMicroState` at `ts_ns` (BG-02/BG-05).
#[must_use]
pub fn capture_exit_micro_snap(
    st: Option<&SymbolMicroState>,
    side: Side,
    ts_ns: i64,
) -> ExitMicroSnap {
    let Some(s) = st else {
        return ExitMicroSnap::default();
    };
    ExitMicroSnap {
        exit_opp_l5_e8: s.bg05.opp_l5_e8(side),
        exit_sigma_60s_bps: fin_f32(s.sigma_60s_bps()),
        exit_spread_byb_bps: fin_f32(s.spread_bps()),
        exit_ofi_10s: fin_f32(s.ofi_10s_at(ts_ns)),
        exit_u_bin_bps: fin_f32(s.u_bps()),
        exit_tfi_10s: fin_f32_direct(s.bg05.tfi_10s_at(ts_ns)),
        exit_sigma_15m_bps: fin_f32_direct(s.bg05.sigma_15m_bps()),
        exit_er_5m: fin_f32_direct(s.bg05.er_5m()),
    }
}

/// Resolves resting queue wait time in ms for maker `TakeProfitSv` closes (`0` otherwise) (BG-06).
#[must_use]
pub const fn resolve_exit_queue_wait_ms(
    reason: ExitReason,
    is_taker: bool,
    fifo_wait_ms: u32,
) -> u32 {
    if !is_taker && matches!(reason, ExitReason::TakeProfitSv) {
        fifo_wait_ms
    } else {
        0
    }
}

/// Records the first positive take-profit target and 16 bps ceiling-clamp indicator (BG-03).
pub fn record_tp_target_diag(diag: &mut TpCeilingDiag, tp_bps: f64, sigma_60s_bps: f64) {
    if diag.tp_target_bps == 0.0 && tp_bps.is_finite() && tp_bps > 0.0 {
        diag.tp_target_bps = fin_f32(tp_bps);
        diag.tp_clamped_16 = u8::from(
            sigma_60s_bps.is_finite()
                && 0.60 * sigma_60s_bps >= GREEN_OPT_TP_MAX_BPS
                && tp_bps >= GREEN_OPT_TP_MAX_BPS - 1e-6,
        );
    }
}

/// Computes `actual_gross_bps - tp_target_bps` for `TakeProfitSv` closes (`0.0` otherwise).
pub fn finalize_tp_diag(
    diag: &mut TpCeilingDiag,
    reason: ExitReason,
    side: Side,
    entry_px_e8: i64,
    exit_px_e8: i64,
) {
    if reason == ExitReason::TakeProfitSv
        && entry_px_e8 > 0
        && exit_px_e8 > 0
        && diag.tp_target_bps > 0.0
    {
        let actual_gross_bps = side.sign_f64()
            * ((exit_px_e8 as f64 - entry_px_e8 as f64) / (entry_px_e8 as f64))
            * BPS_PER_UNIT;
        diag.exit_overshoot_bps = fin_f32(actual_gross_bps - f64::from(diag.tp_target_bps));
    } else {
        diag.exit_overshoot_bps = 0.0;
    }
}

/// Computes `fill_qty / l1_qty` on the entry side (`0.0` on missing BBO or zero depth).
#[must_use]
pub fn compute_l1_ratio_at_fill(
    side: Side,
    fill_qty_e8: i64,
    bbo: Option<(i64, i64, i64, i64)>,
) -> f32 {
    if fill_qty_e8 <= 0 {
        return 0.0;
    }
    let Some((_, _, bq, aq)) = bbo else {
        return 0.0;
    };
    let l1_qty = match side {
        Side::Long => bq,
        Side::Short => aq,
    };
    if l1_qty <= 0 {
        return 0.0;
    }
    fin_f32((fill_qty_e8 as f64) / (l1_qty as f64))
}

/// Records BV-03/BV-03B entry microstructure snapshot and BV-05 queue realism onto `OpenPosition`.
pub fn apply_entry_fill_sensors(
    pos: &mut OpenPosition,
    first: bool,
    fill_side: Side,
    fill_qty_e8: i64,
    queue_wait_ms: u32,
    sig_eng: &SignalEngine,
    fill_ts_ns: i64,
) {
    if first {
        let st = sig_eng.symbol_state(&pos.symbol);
        let btc_u_bps = sig_eng.btc_oracle().u_btc_10s_bps(fill_ts_ns);
        pos.entry_snap = capture_entry_micro_snap(st, fill_side, btc_u_bps, fill_ts_ns);
        pos.queue_realism.queue_wait_ms = queue_wait_ms;
        pos.queue_realism.l1_ratio_at_fill = compute_l1_ratio_at_fill(
            fill_side,
            fill_qty_e8,
            st.and_then(SymbolMicroState::latest_bbo),
        );
        pos.queue_realism.partial_fills = 1;
    } else {
        pos.queue_realism.partial_fills = pos.queue_realism.partial_fills.saturating_add(1);
    }
}

/// Parses resident RSS KiB (`resident_pages * 4`) from `/proc/self/statm` bytes without allocating.
#[must_use]
pub fn parse_statm_resident_kib(bytes: &[u8]) -> u64 {
    let mut idx = 0usize;
    let len = bytes.len();
    while idx < len && bytes[idx].is_ascii_whitespace() {
        idx += 1;
    }
    while idx < len && !bytes[idx].is_ascii_whitespace() {
        idx += 1;
    }
    while idx < len && bytes[idx].is_ascii_whitespace() {
        idx += 1;
    }
    let start = idx;
    let mut pages = 0u64;
    while idx < len && bytes[idx].is_ascii_digit() {
        let digit = u64::from(bytes[idx] - b'0');
        pages = match pages.checked_mul(10).and_then(|v| v.checked_add(digit)) {
            Some(v) => v,
            None => return 0,
        };
        idx += 1;
    }
    if idx == start || (idx < len && !bytes[idx].is_ascii_whitespace()) {
        return 0;
    }
    pages.saturating_mul(4)
}

/// Reads current process resident set size in KiB from `/proc/self/statm` (0 heap allocs; 0 on non-Linux).
#[cfg(target_os = "linux")]
#[must_use]
pub fn read_engine_rss_kib() -> u64 {
    use std::io::Read;
    let Ok(mut file) = std::fs::File::open("/proc/self/statm") else {
        return 0;
    };
    let mut buf = [0u8; 128];
    let Ok(n) = file.read(&mut buf) else {
        return 0;
    };
    parse_statm_resident_kib(&buf[..n])
}

/// Reads current process resident set size in KiB (`0` on non-Linux targets).
#[cfg(not(target_os = "linux"))]
#[must_use]
pub const fn read_engine_rss_kib() -> u64 {
    0
}
