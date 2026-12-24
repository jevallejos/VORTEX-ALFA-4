//! BG-01/BG-04/BG-06 post-TP slot data layout, executable-BBO evaluation, and record builder.

use crate::domain::signals::ablation_types::{ArmId, CapitalTier};
use crate::domain::types::{Side, BPS_PER_UNIT};
use serde::{Deserialize, Serialize};

pub const BG01_RING_CAP: usize = 128;
pub const BG01_TIMEOUT_MS: u32 = 60_000;
pub(crate) const S: i64 = 1_000_000_000;
pub(crate) const BG01_WIN_NS: [i64; 3] = [5 * S, 15 * S, 60 * S];

const BG04_TP_P_BPS: [f64; 3] = [4.0, 8.0, 12.0];
const BG04_CORRIDOR_BPS: [(f64, f64); 4] =
    [(-5.0, 15.0), (-8.0, 15.0), (-10.0, 15.0), (-10.0, 20.0)];

/// First-passage barrier outcome within 60s post-TakeProfit (+20 bps vs -10 bps).
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum FirstHit1020 {
    Plus20,
    Minus10,
    #[default]
    Timeout,
}

/// BG-04 Mechanism A outcome: additional +b bps above exit vs revert to entry price.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Bg04TpPassOutcome {
    HitUp,
    HitEntry,
    #[default]
    Timeout,
}

/// BG-04 Mechanism B corridor outcome: +b bps above exit vs -a bps below exit.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Bg04CorridorOutcome {
    PlusB,
    MinusA,
    #[default]
    Timeout,
}

/// Fixed-size `144 B` post-TP BG-01/BG-04/BG-06 tracking slot.
#[repr(C)]
#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct Bg01Slot {
    pub stop10_hit_same_l5_e8: i128,
    pub close_ts_ns: i64,
    pub trade_id: u64,
    pub entry_px_e8: i64,
    pub exit_px_e8: i64,
    pub mo_bps: [f32; 3],
    pub post_mfe_60s_bps: f32,
    pub post_mae_60s_bps: f32,
    pub tp_target_bps: f32,
    pub stop10_hit_spread_bps: f32,
    pub ret_60s_bbo_bps: f32,
    pub end_60s_spread_bps: f32,
    pub post_mfe_60s_bbo_bps: f32,
    pub post_mae_60s_bbo_bps: f32,
    pub first_hit_ms: u32,
    pub exit_queue_wait_ms: u32,
    pub tp_p_ms: [u32; 3],
    pub run_ms: [u32; 4],
    pub tp_p_hit: [u8; 3],
    pub run_hit: [u8; 4],
    pub arm_idx: u8,
    pub sym_idx: u8,
    pub side_u8: u8,
    pub first_hit_u8: u8,
    pub done_mask: u8,
    pub active: u8,
    pub _pad: [u8; 3],
}
const _: () =
    assert!(std::mem::size_of::<Bg01Slot>() == 144 && std::mem::size_of::<Bg01Slot>() <= 160);

pub const EMPTY_BG01: Bg01Slot = Bg01Slot {
    stop10_hit_same_l5_e8: 0,
    close_ts_ns: 0,
    trade_id: 0,
    entry_px_e8: 0,
    exit_px_e8: 0,
    mo_bps: [0.0; 3],
    post_mfe_60s_bps: 0.0,
    post_mae_60s_bps: 0.0,
    tp_target_bps: 0.0,
    stop10_hit_spread_bps: 0.0,
    ret_60s_bbo_bps: 0.0,
    end_60s_spread_bps: 0.0,
    post_mfe_60s_bbo_bps: 0.0,
    post_mae_60s_bbo_bps: 0.0,
    first_hit_ms: BG01_TIMEOUT_MS,
    exit_queue_wait_ms: 0,
    tp_p_ms: [BG01_TIMEOUT_MS; 3],
    run_ms: [BG01_TIMEOUT_MS; 4],
    tp_p_hit: [0; 3],
    run_hit: [0; 4],
    arm_idx: 0,
    sym_idx: 0,
    side_u8: 0,
    first_hit_u8: 0,
    done_mask: 0,
    active: 0,
    _pad: [0; 3],
};

/// Serializable BG-01/04/06 60s post-TP forensic event (`Tier100` across all arms).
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
    #[serde(default)]
    pub tp_p4_hit: Bg04TpPassOutcome,
    #[serde(default)]
    pub tp_p4_ms: u32,
    #[serde(default)]
    pub tp_p8_hit: Bg04TpPassOutcome,
    #[serde(default)]
    pub tp_p8_ms: u32,
    #[serde(default)]
    pub tp_p12_hit: Bg04TpPassOutcome,
    #[serde(default)]
    pub tp_p12_ms: u32,
    #[serde(default)]
    pub run_5_15_hit: Bg04CorridorOutcome,
    #[serde(default)]
    pub run_5_15_ms: u32,
    #[serde(default)]
    pub run_8_15_hit: Bg04CorridorOutcome,
    #[serde(default)]
    pub run_8_15_ms: u32,
    #[serde(default)]
    pub run_10_15_hit: Bg04CorridorOutcome,
    #[serde(default)]
    pub run_10_15_ms: u32,
    #[serde(default)]
    pub run_10_20_hit: Bg04CorridorOutcome,
    #[serde(default)]
    pub run_10_20_ms: u32,
    #[serde(default)]
    pub stop10_hit_spread_bps: Option<f32>,
    #[serde(
        default,
        deserialize_with = "crate::domain::signals::ablation_enums::de_opt_i128"
    )]
    pub stop10_hit_same_l5_e8: Option<i128>,
    #[serde(default)]
    pub ret_60s_bbo_bps: f32,
    #[serde(default)]
    pub end_60s_spread_bps: f32,
    #[serde(default)]
    pub post_mfe_60s_bbo_bps: f32,
    #[serde(default)]
    pub post_mae_60s_bbo_bps: f32,
    #[serde(default)]
    pub exit_queue_wait_ms: u32,
}

/// Evaluates executable-BBO BG-01B/BG-04 first-passage barriers and BG-06 stop-10 liquidity capture.
pub fn eval_bg04_bg06_tick(s: &mut Bg01Slot, bbo: (i64, i64), l5_e8: (i128, i128), now: i64) {
    let (bid, ask) = bbo;
    if bid <= 0 || ask < bid || s.exit_px_e8 <= 0 || now < s.close_ts_ns {
        return;
    }
    let is_long = s.side_u8 == 0;
    let exec_px = if is_long { bid } else { ask };
    let sign = if is_long { 1.0_f64 } else { -1.0_f64 };
    let exit_f = s.exit_px_e8 as f64;
    let d_tp_bps = sign * ((exec_px as f64 - exit_f) / exit_f) * BPS_PER_UNIT;
    let d_f32 = d_tp_bps as f32;
    if !d_tp_bps.is_finite() || !d_f32.is_finite() {
        return;
    }
    let sp = 2e4 * (ask as f64 - bid as f64) / (ask as f64 + bid as f64);
    let sp_f32 = if sp.is_finite() && (sp as f32).is_finite() {
        sp as f32
    } else {
        0.0
    };
    let el = now.saturating_sub(s.close_ts_ns);
    if el > 60 * S {
        s.ret_60s_bbo_bps = d_f32;
        s.end_60s_spread_bps = sp_f32;
        if (s.done_mask & 16) == 0 {
            s.post_mfe_60s_bbo_bps = s.post_mfe_60s_bbo_bps.max(d_f32);
            s.post_mae_60s_bbo_bps = s.post_mae_60s_bbo_bps.min(d_f32);
            s.done_mask |= 16;
        }
        return;
    }
    s.ret_60s_bbo_bps = d_f32;
    s.end_60s_spread_bps = sp_f32;
    s.post_mfe_60s_bbo_bps = s.post_mfe_60s_bbo_bps.max(d_f32);
    s.post_mae_60s_bbo_bps = s.post_mae_60s_bbo_bps.min(d_f32);
    s.done_mask |= 16;
    let has_entry = s.entry_px_e8 > 0;
    let d_ent_bps = if has_entry {
        let ent_f = s.entry_px_e8 as f64;
        sign * ((exec_px as f64 - ent_f) / ent_f) * BPS_PER_UNIT
    } else {
        f64::NAN
    };
    let el_ms = (el / 1_000_000).clamp(0, i64::from(BG01_TIMEOUT_MS)) as u32;
    for (i, &b) in BG04_TP_P_BPS.iter().enumerate() {
        if s.tp_p_hit[i] == 0 {
            if d_tp_bps >= b {
                s.tp_p_hit[i] = 1;
                s.tp_p_ms[i] = el_ms;
            } else if has_entry && d_ent_bps.is_finite() && d_ent_bps <= 0.0 {
                s.tp_p_hit[i] = 2;
                s.tp_p_ms[i] = el_ms;
            }
        }
    }
    let prev_run10_20 = s.run_hit[3];
    for (i, &(minus_a, b)) in BG04_CORRIDOR_BPS.iter().enumerate() {
        if s.run_hit[i] == 0 {
            if d_tp_bps >= b {
                s.run_hit[i] = 1;
                s.run_ms[i] = el_ms;
            } else if d_tp_bps <= minus_a {
                s.run_hit[i] = 2;
                s.run_ms[i] = el_ms;
            }
        }
    }
    s.first_hit_u8 = s.run_hit[3];
    s.first_hit_ms = s.run_ms[3];
    if (s.done_mask & 8) == 0 && prev_run10_20 == 0 && d_tp_bps <= -10.0 {
        s.done_mask |= 8;
        s.stop10_hit_spread_bps = sp_f32;
        s.stop10_hit_same_l5_e8 = if is_long { l5_e8.0 } else { l5_e8.1 };
    }
}

/// Builds a serializable `PostTpFirstHit60sRecord` (`Tier100`) from a finished or truncated slot.
#[must_use]
pub fn build_bg01_record(
    arm: ArmId,
    sym: &str,
    s: &Bg01Slot,
    ts_ns: i64,
    eof_truncated: bool,
) -> PostTpFirstHit60sRecord {
    const HITS: [FirstHit1020; 3] = [
        FirstHit1020::Timeout,
        FirstHit1020::Plus20,
        FirstHit1020::Minus10,
    ];
    const TP_OUT: [Bg04TpPassOutcome; 3] = [
        Bg04TpPassOutcome::Timeout,
        Bg04TpPassOutcome::HitUp,
        Bg04TpPassOutcome::HitEntry,
    ];
    const RUN_OUT: [Bg04CorridorOutcome; 3] = [
        Bg04CorridorOutcome::Timeout,
        Bg04CorridorOutcome::PlusB,
        Bg04CorridorOutcome::MinusA,
    ];
    let tp_out = |i: usize| TP_OUT[usize::from(s.tp_p_hit[i] <= 2) * (s.tp_p_hit[i] as usize)];
    let tp_ms = |i: usize| [BG01_TIMEOUT_MS, s.tp_p_ms[i]][usize::from(s.tp_p_hit[i] != 0)];
    let run_out = |i: usize| RUN_OUT[usize::from(s.run_hit[i] <= 2) * (s.run_hit[i] as usize)];
    let run_ms = |i: usize| [BG01_TIMEOUT_MS, s.run_ms[i]][usize::from(s.run_hit[i] != 0)];
    let stop10_hit = (s.done_mask & 8) != 0;
    PostTpFirstHit60sRecord {
        ts_ns,
        arm,
        tier: CapitalTier::tier100(),
        trade_id: s.trade_id,
        symbol: sym.to_owned(),
        side: [Side::Long, Side::Short][usize::from(s.side_u8 != 0)],
        tp_target_bps: s.tp_target_bps,
        mo_5s_bps: ((s.done_mask & 1) != 0).then_some(s.mo_bps[0]),
        mo_15s_bps: ((s.done_mask & 2) != 0).then_some(s.mo_bps[1]),
        mo_60s_bps: ((s.done_mask & 4) != 0).then_some(s.mo_bps[2]),
        post_mfe_60s_bps: s.post_mfe_60s_bps,
        post_mae_60s_bps: s.post_mae_60s_bps,
        first_hit_10_20: HITS[usize::from(s.first_hit_u8 <= 2) * (s.first_hit_u8 as usize)],
        first_hit_ms: [BG01_TIMEOUT_MS, s.first_hit_ms][usize::from(s.first_hit_u8 != 0)],
        eof_truncated,
        tp_p4_hit: tp_out(0),
        tp_p4_ms: tp_ms(0),
        tp_p8_hit: tp_out(1),
        tp_p8_ms: tp_ms(1),
        tp_p12_hit: tp_out(2),
        tp_p12_ms: tp_ms(2),
        run_5_15_hit: run_out(0),
        run_5_15_ms: run_ms(0),
        run_8_15_hit: run_out(1),
        run_8_15_ms: run_ms(1),
        run_10_15_hit: run_out(2),
        run_10_15_ms: run_ms(2),
        run_10_20_hit: run_out(3),
        run_10_20_ms: run_ms(3),
        stop10_hit_spread_bps: stop10_hit.then_some(s.stop10_hit_spread_bps),
        stop10_hit_same_l5_e8: stop10_hit.then_some(s.stop10_hit_same_l5_e8),
        ret_60s_bbo_bps: s.ret_60s_bbo_bps,
        end_60s_spread_bps: s.end_60s_spread_bps,
        post_mfe_60s_bbo_bps: s.post_mfe_60s_bbo_bps,
        post_mae_60s_bbo_bps: s.post_mae_60s_bbo_bps,
        exit_queue_wait_ms: s.exit_queue_wait_ms,
    }
}
