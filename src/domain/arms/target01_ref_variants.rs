use crate::domain::arms::m2_steroids_core::M2SteroidsConfig;
use crate::domain::arms::m3_sprt_bounded::SprtTracker;
use crate::domain::arms::universes::{M3_11, M5_HEAVY_17, UNIVERSE_18};
use crate::domain::arms::{ArmPolicy, ArmSpec, EntryVeto};
use crate::domain::cycle_flush::CycleFlushVariant;
use crate::domain::signals::ablation_types::{
    ArmId, CapitalTier, EntrySignal, ExitReason, QueueAbortReason,
};
use crate::domain::types::Side;

const fn target01_bps_for_tier(tier: CapitalTier) -> Option<i64> {
    if tier.initial_wallet_e8() <= CapitalTier::tier200().initial_wallet_e8() {
        Some(10)
    } else {
        Some(7)
    }
}

macro_rules! define_target01_ref_arm {
    (
        $doc:literal,
        $ty:ident,
        $stat:ident,
        $cfg:ident,
        $ctor:ident,
        $arm:ident,
        $name:literal,
        $syms:expr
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
                false
            }
            fn uses_surgical_pruning_v13(&self) -> bool {
                true
            }
            fn cycle_flush_variant(&self) -> Option<CycleFlushVariant> {
                None
            }
            fn target_cycle_bps_for_tier(&self, tier: CapitalTier) -> Option<i64> {
                target01_bps_for_tier(tier)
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
            fn uses_emergency_pruning_2a_2b(&self) -> bool {
                true
            }
        }
    };
}

define_target01_ref_arm!(
    "V4.3-H M3_11 Target01 Base Ref: +0.10%/+0.07% net post-taker, 50% vault sweep (Carve-Out + NET_50_50), Ref defenses + L2A.",
    M3Target01Policy,
    M3_TARGET_01_POLICY,
    M3_TARGET_01_CFG,
    m3_11,
    M3Target01,
    "M3_TARGET_01",
    M3_11
);

define_target01_ref_arm!(
    "V4.3-H M5_HEAVY 17p Target01 Base Ref: +0.10%/+0.07% net post-taker, 50% vault sweep (Carve-Out + NET_50_50), Ref defenses + L2A.",
    M5HeavyTarget01Policy,
    M5_HEAVY_TARGET_01_POLICY,
    M5_HEAVY_TARGET_01_CFG,
    m5_heavy_17,
    M5HeavyTarget01,
    "M5_HEAVY_TARGET_01",
    M5_HEAVY_17
);

define_target01_ref_arm!(
    "V4.3-H M4 18p Target01 Base Ref: +0.10%/+0.07% net post-taker, 50% vault sweep (Carve-Out + NET_50_50), Ref defenses + L2A.",
    M4Target01Policy,
    M4_TARGET_01_POLICY,
    M4_TARGET_01_CFG,
    universe_18,
    M4Target01,
    "M4_TARGET_01",
    UNIVERSE_18
);
