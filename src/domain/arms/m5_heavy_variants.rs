use crate::domain::arms::m2_steroids_core::{M2SteroidsConfig, HYPER1200_CAP_WOP_SCALED};
use crate::domain::arms::m3_sprt_bounded::SprtTracker;
use crate::domain::arms::universes::M5_HEAVY_17;
use crate::domain::arms::{ArmPolicy, ArmSpec, EntryVeto};
use crate::domain::cycle_flush::CycleFlushVariant;
use crate::domain::signals::ablation_types::{ArmId, EntrySignal, ExitReason, QueueAbortReason};
use crate::domain::types::Side;

macro_rules! define_m5_heavy_arm {
    (
        $doc:literal,
        $ty:ident,
        $stat:ident,
        $cfg:ident,
        $ctor:ident,
        $arm:ident,
        $name:literal,
        $cycle:expr,
        $hyper:expr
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
                &M5_HEAVY_17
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
                $cycle
            }
            fn max_entry_sigma_60s_bps(&self) -> Option<f64> {
                $cfg.max_entry_sigma_60s_bps
            }
            fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> {
                $hyper
            }
        }
    };
}

define_m5_heavy_arm!(
    "V4.3 M5_HEAVY 17-pair frozen Ref control arm (Option A+ + L0/L1/L2A/L2B pruning).",
    M5HeavyRefPolicy,
    M5_HEAVY_REF_POLICY,
    M5_HEAVY_REF_CFG,
    m5_heavy_17,
    M5HeavyRef,
    "M5_HEAVY_REF",
    None,
    None
);

define_m5_heavy_arm!(
    "V4.3 M5_HEAVY 17-pair CycleV2 BASE_V2_35 + Hyper1200 + VolCap 120 + NET_50_50 + KEEP_30M.",
    M5HeavyCycleV2Policy,
    M5_HEAVY_V2_POLICY,
    M5_HEAVY_V2_CFG,
    m5_heavy_17_cycle,
    M5HeavyCycleV2,
    "M5_HEAVY_CYCLE_V2",
    Some(CycleFlushVariant::V2),
    Some(HYPER1200_CAP_WOP_SCALED)
);
