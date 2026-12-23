use serde::{Deserialize, Serialize};

use crate::domain::cycle_flush::CycleFlushVariant;
use crate::domain::signals::ablation_types::{
    ArmId, CapitalTier, EntrySignal, ExitReason, QueueAbortReason, VetoLayer,
};
use crate::domain::types::Side;

pub mod common_layers;
pub mod fortress_v3_variants;
pub mod m2_steroids_core;
pub mod m3_cycle_variants;
pub mod m3_sprt_bounded;
pub mod m4_m2_steroids_18;
pub mod m5_heavy_variants;
pub mod manual_variant;
pub mod target01_ref_variants;
pub mod target_cycle_variants;
pub mod universes;

/// O(1) bitmask over operable universe indices (`sym_idx < 64`).
/// Defaults to `ALL_11` for V4.3 M3 parity while supporting up to 64 pairs (e.g. M5 17 / M4 18 pairs).
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct SymbolMask(u64);

impl SymbolMask {
    pub const MAX_SYMBOLS: usize = 64;
    pub const EMPTY: Self = Self(0);
    pub const ALL_11: Self = Self((1u64 << 11) - 1);

    #[must_use]
    pub const fn all_m3_11() -> Self {
        Self::ALL_11
    }

    /// Builds a contiguous mask for the first `count` symbols (`0..count`), clamped at 64.
    #[must_use]
    pub const fn from_count(count: usize) -> Self {
        if count == 0 {
            Self(0)
        } else if count >= Self::MAX_SYMBOLS {
            Self(u64::MAX)
        } else {
            Self((1u64 << count) - 1)
        }
    }

    #[must_use]
    pub const fn raw(self) -> u64 {
        self.0
    }

    /// Sets `sym_idx` if `< 64`; out-of-range indices are safely ignored.
    #[must_use]
    pub const fn with_index(self, sym_idx: usize) -> Self {
        if sym_idx < Self::MAX_SYMBOLS {
            Self(self.0 | (1u64 << sym_idx))
        } else {
            self
        }
    }

    /// Returns `true` iff `sym_idx < 64` and its bit is enabled.
    #[must_use]
    pub const fn contains(self, sym_idx: usize) -> bool {
        sym_idx < Self::MAX_SYMBOLS && ((self.0 >> sym_idx) & 1) != 0
    }

    #[must_use]
    pub const fn count(self) -> u32 {
        self.0.count_ones()
    }

    #[must_use]
    pub const fn is_empty(self) -> bool {
        self.0 == 0
    }
}

impl Default for SymbolMask {
    fn default() -> Self {
        Self::ALL_11
    }
}

/// Structured entry veto including whether convex imbalance penalty triggered `SlotCap`.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct EntryVeto {
    pub layer: VetoLayer,
    pub is_imbalance_penalty: bool,
}

/// Take-profit maker order lifecycle for passive-TP arms.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum TpPlacementMode {
    PerFill,
    UnifiedReplace,
}

/// Exit architecture for a registered experimental arm.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum ExitMode {
    PassiveTp(TpPlacementMode),
    ActiveSprtEscape,
}

/// Static declarative descriptor for an isolated arm module.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct ArmSpec {
    pub id: ArmId,
    pub name: &'static str,
    pub symbol_mask: SymbolMask,
    pub exit_mode: ExitMode,
    pub uses_anti_loss_entry: bool,
    pub uses_green_opt: bool,
    pub uses_sprt_exit: bool,
}

/// Polymorphic domain contract isolating each arm's entry, queue-abort, TP, and exit policy.
pub trait ArmPolicy: Send + Sync {
    fn spec(&self) -> ArmSpec;

    fn allowed_symbols(&self) -> &'static [&'static str] {
        &universes::M3_11
    }

    fn symbol_mask(&self) -> SymbolMask {
        self.spec().symbol_mask
    }

    fn tp_placement_mode(&self) -> Option<TpPlacementMode> {
        match self.spec().exit_mode {
            ExitMode::PassiveTp(mode) => Some(mode),
            ExitMode::ActiveSprtEscape => None,
        }
    }

    fn uses_queue_abort(&self) -> bool {
        self.spec().uses_anti_loss_entry
    }

    fn check_entry(
        &self,
        sig: &EntrySignal,
        n_long: usize,
        n_short: usize,
        busy: bool,
    ) -> Result<(), EntryVeto>;

    fn should_abort_queue(
        &self,
        side: Side,
        q_ahead_e8: i64,
        q_init_e8: i64,
        ofi_l1: f64,
        u_bps: f64,
        bin_tfi_5s: f64,
    ) -> Option<QueueAbortReason>;

    fn resolve_tp_bps(&self, sigma_60s_bps: f64, existing_tp_bps: Option<f64>) -> Option<f64>;

    fn evaluate_active_exit(
        &self,
        sprt: &mut m3_sprt_bounded::SprtTracker,
        ret_bps: f64,
        sigma_60s_bps: f64,
        held_ns: i64,
        now_ns: i64,
    ) -> Option<ExitReason>;

    fn telemetry_sl_bps(
        &self,
        sprt: &m3_sprt_bounded::SprtTracker,
        sigma_60s_bps: f64,
    ) -> Option<f64>;

    fn funding_indexed_tp(&self) -> bool {
        false
    }

    fn cancel_resting_entry_on_close(&self) -> bool {
        false
    }

    fn min_entry_clip_ratio(&self) -> f64 {
        0.0
    }

    fn uses_treasury_option_a_plus(&self) -> bool {
        false
    }

    fn uses_surgical_pruning_v13(&self) -> bool {
        false
    }

    fn cycle_flush_variant(&self) -> Option<CycleFlushVariant> {
        None
    }

    fn target_cycle_bps_for_tier(&self, _tier: CapitalTier) -> Option<i64> {
        None
    }

    fn target_cycle_sweeps_vault(&self) -> bool {
        true
    }

    fn max_entry_sigma_60s_bps(&self) -> Option<f64> {
        None
    }

    fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> {
        None
    }

    fn uses_storm_shield_a24(&self) -> bool {
        false
    }

    fn uses_dir_drift_exp05(&self) -> bool {
        false
    }

    fn is_manual_arm(&self) -> bool {
        false
    }

    fn uses_emergency_pruning_2a_2b(&self) -> bool {
        self.uses_surgical_pruning_v13()
            && self.cycle_flush_variant().is_none()
            && self
                .target_cycle_bps_for_tier(CapitalTier::tier100())
                .is_none()
            && !self.is_manual_arm()
    }

    fn vault_dir_name(&self) -> &'static str {
        match self.spec().id {
            ArmId::M3Ref => "M3_Ref",
            ArmId::M3CycleV2 => "M3_CycleV2",
            ArmId::M3TargetV3 => "M3_TargetV3",
            ArmId::M3Target01 => "M3_Target01",
            ArmId::M3Manual => "M3_Manual",
            ArmId::M5HeavyRef => "M5_Heavy_Ref",
            ArmId::M5HeavyCycleV2 => "M5_Heavy_CycleV2",
            ArmId::M5HeavyTargetV3 => "M5_Heavy_TargetV3",
            ArmId::M5HeavyTarget01 => "M5_Heavy_Target01",
            ArmId::M5Manual => "M5_Manual",
            ArmId::M4Ref => "M4_Ref",
            ArmId::M4FortressV3 => "M4_FortressV3",
            ArmId::M4TargetV3 => "M4_TargetV3",
            ArmId::M4TargetV4 => "M4_TargetV4",
            ArmId::M4Target01 => "M4_Target01",
            ArmId::M4Manual => "M4_Manual",
        }
    }
}

/// Registered active arms evaluated by `AblationRunner` (16 isolated arms in M3 -> M5 -> M4 order).
pub const ACTIVE_ARMS: [&'static dyn ArmPolicy; ArmId::COUNT] = [
    &m3_sprt_bounded::M3_POLICY,
    &m3_cycle_variants::M3_V2_POLICY,
    &target_cycle_variants::M3_TARGET_V3_POLICY,
    &target01_ref_variants::M3_TARGET_01_POLICY,
    &manual_variant::M3_MANUAL_POLICY,
    &m5_heavy_variants::M5_HEAVY_REF_POLICY,
    &m5_heavy_variants::M5_HEAVY_V2_POLICY,
    &target_cycle_variants::M5_HEAVY_TARGET_V3_POLICY,
    &target01_ref_variants::M5_HEAVY_TARGET_01_POLICY,
    &manual_variant::M5_MANUAL_POLICY,
    &m4_m2_steroids_18::M4_POLICY,
    &fortress_v3_variants::M4_FORTRESS_V3_POLICY,
    &target_cycle_variants::M4_TARGET_V3_POLICY,
    &target_cycle_variants::M4_TARGET_V4_POLICY,
    &target01_ref_variants::M4_TARGET_01_POLICY,
    &manual_variant::M4_MANUAL_POLICY,
];

#[must_use]
pub fn active_arm_registry() -> &'static [&'static dyn ArmPolicy] {
    &ACTIVE_ARMS
}

#[must_use]
pub fn policy_for(arm: ArmId) -> &'static dyn ArmPolicy {
    match arm {
        ArmId::M3Ref => &m3_sprt_bounded::M3_POLICY,
        ArmId::M3CycleV2 => &m3_cycle_variants::M3_V2_POLICY,
        ArmId::M3TargetV3 => &target_cycle_variants::M3_TARGET_V3_POLICY,
        ArmId::M3Target01 => &target01_ref_variants::M3_TARGET_01_POLICY,
        ArmId::M3Manual => &manual_variant::M3_MANUAL_POLICY,
        ArmId::M5HeavyRef => &m5_heavy_variants::M5_HEAVY_REF_POLICY,
        ArmId::M5HeavyCycleV2 => &m5_heavy_variants::M5_HEAVY_V2_POLICY,
        ArmId::M5HeavyTargetV3 => &target_cycle_variants::M5_HEAVY_TARGET_V3_POLICY,
        ArmId::M5HeavyTarget01 => &target01_ref_variants::M5_HEAVY_TARGET_01_POLICY,
        ArmId::M5Manual => &manual_variant::M5_MANUAL_POLICY,
        ArmId::M4Ref => &m4_m2_steroids_18::M4_POLICY,
        ArmId::M4FortressV3 => &fortress_v3_variants::M4_FORTRESS_V3_POLICY,
        ArmId::M4TargetV3 => &target_cycle_variants::M4_TARGET_V3_POLICY,
        ArmId::M4TargetV4 => &target_cycle_variants::M4_TARGET_V4_POLICY,
        ArmId::M4Target01 => &target01_ref_variants::M4_TARGET_01_POLICY,
        ArmId::M4Manual => &manual_variant::M4_MANUAL_POLICY,
    }
}
