use crate::domain::arms::common_layers::check_anti_loss_layers;
use crate::domain::arms::m3_sprt_bounded::SprtTracker;
use crate::domain::arms::{ArmPolicy, ArmSpec, EntryVeto, ExitMode, SymbolMask, TpPlacementMode};
use crate::domain::signals::ablation_types::{
    ArmId, EntrySignal, ExitReason, QueueAbortReason, VetoLayer,
};
use crate::domain::types::Side;

pub const GREEN_OPT_MIN_SCORE_3F: f64 = 0.48;
pub const GREEN_OPT_MIN_U_BPS: f64 = 1.0;
pub const GREEN_OPT_MIN_BIN_TFI: f64 = 0.10;
pub const GREEN_OPT_TP_MIN_BPS: f64 = 10.0;
pub const GREEN_OPT_TP_MAX_BPS: f64 = 16.0;

/// Strict-positive oracle and score filter for `M2GreenOptSv` entries.
pub fn green_opt_entry_passes(
    side: Side,
    score_3f: f64,
    u_bps: f64,
    bin_tfi_5s: f64,
) -> Result<(), VetoLayer> {
    let s = side.sign_f64();
    if !u_bps.is_finite()
        || !bin_tfi_5s.is_finite()
        || s * u_bps < GREEN_OPT_MIN_U_BPS
        || s * bin_tfi_5s < GREEN_OPT_MIN_BIN_TFI
    {
        return Err(VetoLayer::Oracle);
    }
    if !score_3f.is_finite() || score_3f.abs() < GREEN_OPT_MIN_SCORE_3F {
        return Err(VetoLayer::Friction);
    }
    Ok(())
}

/// 5x stricter L1 queue abort rule for `M2GreenOptSv` resting entries.
#[must_use]
pub fn should_abort_green_opt_queue(
    side: Side,
    q_ahead_e8: i128,
    q_init_e8: i128,
    ofi_l1: f64,
    u_bps: f64,
    bin_tfi_5s: f64,
) -> Option<QueueAbortReason> {
    if !u_bps.is_finite() || !bin_tfi_5s.is_finite() {
        return Some(QueueAbortReason::OracleToxic);
    }
    let s = side.sign_f64();
    if s * u_bps < -0.5 || s * bin_tfi_5s < -0.10 {
        return Some(QueueAbortReason::OracleToxic);
    }
    let safe_ofi = if ofi_l1.is_finite() { ofi_l1 } else { 0.0 };
    if q_init_e8 > 0 {
        let ratio = (q_ahead_e8.max(0) as f64) / (q_init_e8 as f64);
        if ratio.is_finite() && ratio < 0.40 && (s * safe_ofi < -0.15 || s * u_bps < 0.0) {
            return Some(QueueAbortReason::AdverseQueueDepletion);
        }
    }
    None
}

/// Volatility-scaled single take-profit in bps clamped to `[10.0, 16.0]`.
#[must_use]
pub fn green_opt_tp_bps(sigma_60s_bps: f64) -> f64 {
    if sigma_60s_bps.is_finite() {
        (0.60 * sigma_60s_bps).clamp(GREEN_OPT_TP_MIN_BPS, GREEN_OPT_TP_MAX_BPS)
    } else {
        GREEN_OPT_TP_MIN_BPS
    }
}

/// Frozen V1.2 champion arm (`M2_GREEN_OPT_SV`) with strict oracle gate and unified TP replacement.
pub struct M2GreenOptSvPolicy;

pub static M2_POLICY: M2GreenOptSvPolicy = M2GreenOptSvPolicy;

impl ArmPolicy for M2GreenOptSvPolicy {
    fn spec(&self) -> ArmSpec {
        ArmSpec {
            id: ArmId::M2GreenOptSv,
            name: "M2_GREEN_OPT_SV",
            symbol_mask: SymbolMask::ALL_12,
            exit_mode: ExitMode::PassiveTp(TpPlacementMode::UnifiedReplace),
            uses_anti_loss_entry: true,
            uses_green_opt: true,
            uses_sprt_exit: false,
        }
    }

    fn check_entry(
        &self,
        sig: &EntrySignal,
        n_long: usize,
        n_short: usize,
        busy: bool,
    ) -> Result<(), EntryVeto> {
        check_anti_loss_layers(sig, n_long, n_short, busy)?;
        green_opt_entry_passes(sig.side, sig.score_3f, sig.u_bps, sig.binance_tfi_5s).map_err(
            |layer| EntryVeto {
                layer,
                is_imbalance_penalty: false,
            },
        )
    }

    fn should_abort_queue(
        &self,
        side: Side,
        q_ahead_e8: i64,
        q_init_e8: i64,
        ofi_l1: f64,
        u_bps: f64,
        bin_tfi_5s: f64,
    ) -> Option<QueueAbortReason> {
        should_abort_green_opt_queue(
            side,
            i128::from(q_ahead_e8),
            i128::from(q_init_e8),
            ofi_l1,
            u_bps,
            bin_tfi_5s,
        )
    }

    fn resolve_tp_bps(&self, sigma_60s_bps: f64, existing_tp_bps: Option<f64>) -> Option<f64> {
        Some(existing_tp_bps.unwrap_or_else(|| green_opt_tp_bps(sigma_60s_bps)))
    }

    fn evaluate_active_exit(
        &self,
        _sprt: &mut SprtTracker,
        _ret_bps: f64,
        _sigma_60s_bps: f64,
        _held_ns: i64,
        _now_ns: i64,
    ) -> Option<ExitReason> {
        None
    }

    fn telemetry_sl_bps(&self, _sprt: &SprtTracker, _sigma_60s_bps: f64) -> Option<f64> {
        None
    }
}
