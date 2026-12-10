use crate::domain::arms::common_layers::{check_slot_cap_only, DEFAULT_SV_TP_BPS};
use crate::domain::arms::m3_sprt_bounded::SprtTracker;
use crate::domain::arms::{ArmPolicy, ArmSpec, EntryVeto, ExitMode, SymbolMask, TpPlacementMode};
use crate::domain::signals::ablation_types::{ArmId, EntrySignal, ExitReason, QueueAbortReason};
use crate::domain::types::Side;

/// Baseline Gen-2 Single-Venue arm (`M0_GEN2_SV`) with slot-cap entry guard and fixed 6 bps TP.
pub struct M0Gen2SvPolicy;

pub static M0_POLICY: M0Gen2SvPolicy = M0Gen2SvPolicy;

impl ArmPolicy for M0Gen2SvPolicy {
    fn spec(&self) -> ArmSpec {
        ArmSpec {
            id: ArmId::M0Gen2Sv,
            name: "M0_GEN2_SV",
            symbol_mask: SymbolMask::ALL_12,
            exit_mode: ExitMode::PassiveTp(TpPlacementMode::PerFill),
            uses_anti_loss_entry: false,
            uses_green_opt: false,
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
        check_slot_cap_only(sig.side, n_long, n_short, busy)
    }

    fn should_abort_queue(
        &self,
        _side: Side,
        _q_ahead_e8: i64,
        _q_init_e8: i64,
        _ofi_l1: f64,
        _u_bps: f64,
        _bin_tfi_5s: f64,
    ) -> Option<QueueAbortReason> {
        None
    }

    fn resolve_tp_bps(&self, _sigma_60s_bps: f64, _existing_tp_bps: Option<f64>) -> Option<f64> {
        Some(DEFAULT_SV_TP_BPS)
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
