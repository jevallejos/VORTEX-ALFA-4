use crate::domain::arms::m2_steroids_core::{M2SteroidsConfig, HYPER1200_CAP_WOP_SCALED};
use crate::domain::arms::m3_sprt_bounded::SprtTracker;
use crate::domain::arms::universes::{M3_11, M5_HEAVY_17, UNIVERSE_18};
use crate::domain::arms::{ArmPolicy, ArmSpec, EntryVeto};
use crate::domain::cycle_flush::CycleFlushVariant;
use crate::domain::signals::ablation_types::{
    ArmId, CapitalTier, EntrySignal, ExitReason, QueueAbortReason,
};
use crate::domain::types::Side;

const fn target_100_bps(_tier: CapitalTier) -> Option<i64> {
    Some(100)
}

const fn target_v4_tiered_bps(tier: CapitalTier) -> Option<i64> {
    if tier.initial_wallet_e8() <= CapitalTier::tier200().initial_wallet_e8() {
        Some(300)
    } else {
        Some(100)
    }
}

macro_rules! define_target_cycle_arm {
    (
        $doc:literal,
        $ty:ident,
        $stat:ident,
        $cfg:ident,
        $ctor:ident,
        $arm:ident,
        $name:literal,
        $syms:expr,
        $target_fn:ident,
        $storm:expr,
        $drift:expr
    ) => {
        #[doc = $doc]
        pub struct $ty;
        pub static $stat: $ty = $ty;
        const $cfg: M2SteroidsConfig = M2SteroidsConfig::$ctor(ArmId::$arm, $name);
        impl ArmPolicy for $ty {
            fn spec(&self) -> ArmSpec {
                $cfg.spec()
            }
            fn allowed_symbols(&self) -> &'static [&'static str] {
                &$syms
            }
            fn check_entry(
                &self,
                s: &EntrySignal,
                nl: usize,
                ns: usize,
                busy: bool,
            ) -> Result<(), EntryVeto> {
                $cfg.check_entry(s, nl, ns, busy)
            }
            fn should_abort_queue(
                &self,
                side: Side,
                qa: i64,
                qi: i64,
                ofi: f64,
                u: f64,
                bt: f64,
            ) -> Option<QueueAbortReason> {
                $cfg.should_abort_queue(side, qa, qi, ofi, u, bt)
            }
            fn resolve_tp_bps(&self, sig: f64, ex: Option<f64>) -> Option<f64> {
                $cfg.resolve_tp_bps(sig, ex)
            }
            fn evaluate_active_exit(
                &self,
                _: &mut SprtTracker,
                _: f64,
                _: f64,
                _: i64,
                _: i64,
            ) -> Option<ExitReason> {
                None
            }
            fn telemetry_sl_bps(&self, _: &SprtTracker, _: f64) -> Option<f64> {
                None
            }
            fn funding_indexed_tp(&self) -> bool {
                true
            }
            fn cancel_resting_entry_on_close(&self) -> bool {
                true
            }
            fn min_entry_clip_ratio(&self) -> f64 {
                $cfg.min_entry_clip_ratio
            }
            fn uses_treasury_option_a_plus(&self) -> bool {
                $cfg.uses_treasury
            }
            fn uses_surgical_pruning_v13(&self) -> bool {
                $cfg.uses_pruning
            }
            fn cycle_flush_variant(&self) -> Option<CycleFlushVariant> {
                None
            }
            fn target_cycle_bps_for_tier(&self, tier: CapitalTier) -> Option<i64> {
                $target_fn(tier)
            }
            fn max_entry_sigma_60s_bps(&self) -> Option<f64> {
                $cfg.max_entry_sigma_60s_bps
            }
            fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> {
                Some(HYPER1200_CAP_WOP_SCALED)
            }
            fn uses_storm_shield_a24(&self) -> bool {
                $storm
            }
            fn uses_dir_drift_exp05(&self) -> bool {
                $drift
            }
            fn uses_emergency_pruning_2a_2b(&self) -> bool {
                false
            }
        }
    };
}

define_target_cycle_arm!(
    "V4.3 M3_11 Target-MTM-All V3: 100 bps cycle target + Hyper1200 + VolCap 120 + L0/L1.",
    M3TargetV3Policy,
    M3_TARGET_V3_POLICY,
    M3_TARGET_V3_CFG,
    m3_11_cycle,
    M3TargetV3,
    "M3_TARGET_V3",
    M3_11,
    target_100_bps,
    false,
    false
);

define_target_cycle_arm!(
    "V4.3 M5_HEAVY 17p Target-MTM-All V3: 100 bps cycle target + Hyper1200 + VolCap 120 + L0/L1.",
    M5HeavyTargetV3Policy,
    M5_HEAVY_TARGET_V3_POLICY,
    M5_HEAVY_TARGET_V3_CFG,
    m5_heavy_17_cycle,
    M5HeavyTargetV3,
    "M5_HEAVY_TARGET_V3",
    M5_HEAVY_17,
    target_100_bps,
    false,
    false
);

define_target_cycle_arm!(
    "V4.3 M4 18p Target-MTM-All V3: 100 bps cycle target + Hyper1200 + VolCap 120 + A2.4 + DirDrift.",
    M4TargetV3Policy,
    M4_TARGET_V3_POLICY,
    M4_TARGET_V3_CFG,
    universe_18_cycle,
    M4TargetV3,
    "M4_TARGET_V3",
    UNIVERSE_18,
    target_100_bps,
    true,
    true
);

define_target_cycle_arm!(
    "V4.3 M4 18p Target-MTM-All V4: 300/100 bps tiered target + Hyper1200 + VolCap 120 + A2.4 + DirDrift.",
    M4TargetV4Policy,
    M4_TARGET_V4_POLICY,
    M4_TARGET_V4_CFG,
    universe_18_cycle,
    M4TargetV4,
    "M4_TARGET_V4",
    UNIVERSE_18,
    target_v4_tiered_bps,
    true,
    true
);
