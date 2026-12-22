use crate::domain::arms::target_cycle_variants::M4_TARGET_V4_POLICY;
use crate::domain::arms::{m3_sprt_bounded::SprtTracker, ArmPolicy, ArmSpec, EntryVeto};
use crate::domain::cycle_flush::CycleFlushVariant;
use crate::domain::signals::ablation_types::{
    ArmId, CapitalTier, EntrySignal, ExitReason, QueueAbortReason,
};
use crate::domain::types::Side;

/// Arm #11 (`M4Manual`): M4 UNIVERSE_18 + A2.4 + EXP_05 + Dynamic TP + BreakevenDecay 8h
/// + Hyper1200 + VolCap 120, with NO CycleV2, NO TargetV3/V4, and NO L2A/L2B emergency pruning.
pub struct M4ManualPolicy;

/// Static policy instance registered in `ACTIVE_ARMS` at slot `#10` (11th arm, `ArmId::M4Manual`).
pub static M4_MANUAL_POLICY: M4ManualPolicy = M4ManualPolicy;

impl ArmPolicy for M4ManualPolicy {
    fn spec(&self) -> ArmSpec {
        let mut s = M4_TARGET_V4_POLICY.spec();
        s.id = ArmId::M4Manual;
        s.name = "M4_MANUAL";
        s
    }

    fn allowed_symbols(&self) -> &'static [&'static str] {
        M4_TARGET_V4_POLICY.allowed_symbols()
    }

    fn check_entry(
        &self,
        sig: &EntrySignal,
        open_long: usize,
        open_short: usize,
        in_cooldown: bool,
    ) -> Result<(), EntryVeto> {
        M4_TARGET_V4_POLICY.check_entry(sig, open_long, open_short, in_cooldown)
    }

    fn should_abort_queue(
        &self,
        pos_side: Side,
        q_ahead: i64,
        q_init: i64,
        ofi: f64,
        u: f64,
        bt: f64,
    ) -> Option<QueueAbortReason> {
        M4_TARGET_V4_POLICY.should_abort_queue(pos_side, q_ahead, q_init, ofi, u, bt)
    }

    fn resolve_tp_bps(&self, sigma_60s_bps: f64, existing_tp_bps: Option<f64>) -> Option<f64> {
        M4_TARGET_V4_POLICY.resolve_tp_bps(sigma_60s_bps, existing_tp_bps)
    }

    fn evaluate_active_exit(
        &self,
        tracker: &mut SprtTracker,
        ret_bps: f64,
        sigma_60s_bps: f64,
        hold_ns: i64,
        now_ns: i64,
    ) -> Option<ExitReason> {
        M4_TARGET_V4_POLICY.evaluate_active_exit(tracker, ret_bps, sigma_60s_bps, hold_ns, now_ns)
    }

    fn telemetry_sl_bps(&self, tracker: &SprtTracker, sigma_60s_bps: f64) -> Option<f64> {
        M4_TARGET_V4_POLICY.telemetry_sl_bps(tracker, sigma_60s_bps)
    }

    fn funding_indexed_tp(&self) -> bool {
        M4_TARGET_V4_POLICY.funding_indexed_tp()
    }

    fn cancel_resting_entry_on_close(&self) -> bool {
        M4_TARGET_V4_POLICY.cancel_resting_entry_on_close()
    }

    fn min_entry_clip_ratio(&self) -> f64 {
        M4_TARGET_V4_POLICY.min_entry_clip_ratio()
    }

    fn uses_treasury_option_a_plus(&self) -> bool {
        false
    }

    fn uses_surgical_pruning_v13(&self) -> bool {
        M4_TARGET_V4_POLICY.uses_surgical_pruning_v13()
    }

    fn cycle_flush_variant(&self) -> Option<CycleFlushVariant> {
        None
    }

    fn target_cycle_bps_for_tier(&self, _tier: CapitalTier) -> Option<i64> {
        None
    }

    fn max_entry_sigma_60s_bps(&self) -> Option<f64> {
        M4_TARGET_V4_POLICY.max_entry_sigma_60s_bps()
    }

    fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> {
        M4_TARGET_V4_POLICY.stub_hyper_cap_wop_scaled()
    }

    fn uses_storm_shield_a24(&self) -> bool {
        true
    }

    fn uses_dir_drift_exp05(&self) -> bool {
        true
    }

    fn is_manual_arm(&self) -> bool {
        true
    }

    fn uses_emergency_pruning_2a_2b(&self) -> bool {
        false
    }
}
