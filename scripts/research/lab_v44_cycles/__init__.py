"""VORTEX-ALFA-4.4 (Linea R2) — Small Cycles Forensic Audit & V4.3.1/4.3.1b Telemetry Lab."""

from __future__ import annotations

SCHEMA_VERSION = "lab_v44_r2_small_cycles_v1"
E8 = 100_000_000
M_CUM_REF = 344
T_CRIT_V4 = 4.1806
VIP0_MAKER_BPS = 2.0
VIP0_TAKER_BPS = 5.5
CLIP_RATIO = 21.0 / 64.0
LEVERAGE_X = 5.0
V43J_BASELINE_168H_MIB = 1237.90
V43J_BASELINE_MIB_PER_H = 7.367

TIERS: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
SMALL_TIERS: tuple[str, ...] = ("Tier100", "Tier200")
LARGE_TIERS: tuple[str, ...] = ("Tier1000", "Tier2000")

TIER_W0_USD: dict[str, float] = {
    "Tier100": 100.0,
    "Tier200": 200.0,
    "Tier1000": 1000.0,
    "Tier2000": 2000.0,
}

TIER_CLIP_USD: dict[str, float] = {
    tier: round(w0 * CLIP_RATIO, 6) for tier, w0 in TIER_W0_USD.items()
}

ARM_ORDER: tuple[str, ...] = (
    "M3Ref",
    "M3CycleV2",
    "M3TargetV3",
    "M3Target01",
    "M3Manual",
    "M5HeavyRef",
    "M5HeavyCycleV2",
    "M5HeavyTargetV3",
    "M5HeavyTarget01",
    "M5Manual",
    "M4Ref",
    "M4FortressV3",
    "M4TargetV3",
    "M4TargetV4",
    "M4Target01",
    "M4Manual",
)

ARM_DIR_TO_ID: dict[str, str] = {
    "M3_Ref": "M3Ref",
    "M3_CycleV2": "M3CycleV2",
    "M3_TargetV3": "M3TargetV3",
    "M3_Target01": "M3Target01",
    "M3_Manual": "M3Manual",
    "M5_Heavy_Ref": "M5HeavyRef",
    "M5_Heavy_CycleV2": "M5HeavyCycleV2",
    "M5_Heavy_TargetV3": "M5HeavyTargetV3",
    "M5_Heavy_Target01": "M5HeavyTarget01",
    "M5_Manual": "M5Manual",
    "M4_Ref": "M4Ref",
    "M4_FortressV3": "M4FortressV3",
    "M4_TargetV3": "M4TargetV3",
    "M4_TargetV4": "M4TargetV4",
    "M4_Target01": "M4Target01",
    "M4_Manual": "M4Manual",
}

ARM_ID_TO_DIR: dict[str, str] = {v: k for k, v in ARM_DIR_TO_ID.items()}

ARM_FAMILY: dict[str, str] = {
    "M3Ref": "M3",
    "M3CycleV2": "M3",
    "M3TargetV3": "M3",
    "M3Target01": "M3",
    "M3Manual": "M3",
    "M5HeavyRef": "M5",
    "M5HeavyCycleV2": "M5",
    "M5HeavyTargetV3": "M5",
    "M5HeavyTarget01": "M5",
    "M5Manual": "M5",
    "M4Ref": "M4",
    "M4FortressV3": "M4",
    "M4TargetV3": "M4",
    "M4TargetV4": "M4",
    "M4Target01": "M4",
    "M4Manual": "M4",
}

FAMILY_ARMS: dict[str, tuple[str, ...]] = {
    "M3": ("M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual"),
    "M5": ("M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual"),
    "M4": ("M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual"),
}

REF_ARMS: frozenset[str] = frozenset({"M3Ref", "M5HeavyRef", "M4Ref"})
MANUAL_ARMS: frozenset[str] = frozenset({"M3Manual", "M5Manual", "M4Manual"})
CYCLE_V2_ARMS: frozenset[str] = frozenset({"M3CycleV2", "M5HeavyCycleV2", "M4FortressV3"})
PA01_CANONICAL_ARMS: frozenset[str] = frozenset({"M3CycleV2", "M5HeavyCycleV2", "M4FortressV3"})

RUST_FORMULA_MAP: tuple[dict[str, str], ...] = (
    {
        "component": "CycleV2 Trigger & Theta Ramp",
        "formula": "LOCKED_24H=24h; theta=min(3500, 1000+100*floor(h-24)) bps; G_min=floor(W_op/100); KEEP_30M baby red (age<30m & upnl>-250bp); L_mat*10000 <= G*theta",
        "rust_ref": "src/domain/cycle_flush_types.rs:8-12,189-263; src/domain/cycle_flush.rs:78-127; src/application/ablation_cycle_flush.rs:116-224",
    },
    {
        "component": "TargetMtmAll (V3/V4/Target01/Stepper)",
        "formula": "w_base=max(W0,cycle_start_w_op); target=w_base+floor(w_base*target_bps/10000); e_realizable=wallet+uPnL_MTM(BBO-5.5bp ceil); fire if e_realizable>=target (atomic ALL close)",
        "rust_ref": "src/application/ablation_target_cycle.rs:130-217; src/domain/arms/target_cycle_variants.rs:10-20; src/domain/arms/target01_ref_variants.rs:10-16",
    },
    {
        "component": "NET_50_50 + Liq-Debt Carve-Out",
        "formula": "net_gain=max(0,w_post-w_base); debt_paid=min(net_gain,liq_debt); vault_swept=min((net_gain-debt_paid)/2, max(0,w_post-W0)) if w_post>W0 else 0; E_MTM=OpW+VL+F1/5+uPnL",
        "rust_ref": "src/domain/cycle_flush_types.rs:285-311; src/application/ablation_target_cycle.rs:219-242; src/application/ablation_manual_state.rs:214-234; src/application/ablation_ledger_ops.rs:79-88",
    },
    {
        "component": "Manual Stepper & Fondo 1/5 Hard-Lock",
        "formula": "Every 5th win (win_cnt%5==0, 0.80x retained in OpW / 0.20x to F1/5): dep=min(net,max(0,OpW)); 1-a-1 ManualPositionClose requires loss<=F1/5 (1:1 exact cover); SetManualTarget mounts TargetCycle preserving F1/5",
        "rust_ref": "src/application/ablation_ledger_ops.rs:29-66; src/application/ablation_manual_reserve.rs:11-49; src/application/ablation_manual_cmd.rs:180-209; src/application/ablation_operator_ctrl.rs:101-156",
    },
    {
        "component": "RC-01 Flush Ticket Accounting",
        "formula": "FlushCloseAccum via close_flush_leg: reds_closed (leg_cash<0) vs green_count_at_flush (leg_cash>=0), actual_red_cost=sum(-leg_cash|red), taker_fee=sum(leg_gross-leg_cash), flush_gross=sum(leg_gross)",
        "rust_ref": "src/application/ablation_target_cycle.rs:22-69,250-282; src/application/ablation_manual_state.rs:206-272; src/application/ablation_cycle_flush.rs:195-282; src/domain/cycle_flush_types.rs:133-179",
    },
    {
        "component": "RC-02 1Hz Cycle Extrema",
        "formula": "CycleExtremaState (64B) sampled 1Hz (ts_ns/1e9) + pre-close stamp (peak, peak_ts, min, min_ratio_post24h_bps); post-flush resets to min(0, op_post-w_base_new)",
        "rust_ref": "src/application/ablation_cycle_counters.rs:64-156,224-277; src/application/ablation_runner_step.rs:21-33; src/application/ablation_policy_ops.rs:95-115",
    },
    {
        "component": "Confuser Wiring (VolCap/DirDrift/L2A/Slot Short-Circuit)",
        "formula": "try_entry_signal returns None BEFORE VolCap/DirDrift if positions.contains_key(sym); M4Ref/T01 have L2A=ON & VolCap/DD=OFF; M4F3 has VolCap=120/A2.4 & DD=OFF/L2A=OFF; M4V3/V4/M4M have VolCap=120/A2.4/DD=ON & L2A=OFF",
        "rust_ref": "src/application/ablation_policy_ops.rs:173-214; src/domain/arms/m2_steroids_core.rs:199-203; src/application/ablation_pruning.rs:46-65; src/domain/arms/manual_variant.rs:249-275",
    },
)
