"""VORTEX-ALFA-4.4 — Master 360-Degree Forensic Audit Suite (R1+R2+R3+R4+R5).

Reusable without code changes across 42h / 72h / 168h / 336h continuous V4.3.1 vaults.
"""

from __future__ import annotations

SCHEMA_VERSION = "lab_v44_master42h_v1"
E8 = 100_000_000
M_CUM_REF = 344
T_CRIT_V4 = 4.1806
Z_BETA_80 = 0.84162123
ALPHA_V4 = 0.01
POWER_TARGET = 0.80
VIP0_MAKER_BPS = 2.0
VIP0_TAKER_BPS = 5.5
CLIP_RATIO = 21.0 / 64.0
LEVERAGE_X = 5.0
MASTER_SEED = 4442026
DEFAULT_T0_ISO = "2026-12-25T03:00:00Z"
DEFAULT_T0_NS = 1_798_167_600_000_000_000
EIGHT_HOURS_NS = 28_800_000_000_000
V43J_BASELINE_168H_MIB = 1237.90
V43J_BASELINE_MIB_PER_H = 7.367
V431_19H_BASELINE_168H_MIB = 1490.88
MEMORY_HIGH_MIB = 832.0
MEMORY_MAX_MIB = 1024.0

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
EXPECTED_STEPPER_TARGETS_BPS: dict[str, int] = {
    "Tier100": 20,
    "Tier200": 40,
    "Tier1000": 25,
    "Tier2000": 50,
}

ORACLE_SYMBOL = "BTCUSDT"
M3_11: tuple[str, ...] = (
    "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT",
    "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT",
)
M5_HEAVY_EXTRA_6: tuple[str, ...] = (
    "AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT",
)
M4_ONLY_6: tuple[str, ...] = (
    "PENDLEUSDT", "EDENUSDT", "ENAUSDT", "STRKUSDT", "1000PEPEUSDT", "ALGOUSDT",
)
UNIVERSE_18: tuple[str, ...] = tuple(sorted(set(M3_11) | {"AAVEUSDT"} | set(M4_ONLY_6)))
M5_HEAVY_17: tuple[str, ...] = tuple(sorted(set(M3_11) | set(M5_HEAVY_EXTRA_6)))
ALL_OPERABLE_23: tuple[str, ...] = tuple(sorted(set(M3_11) | set(M5_HEAVY_EXTRA_6) | set(M4_ONLY_6)))

SYMBOL_BLOCK: dict[str, str] = {
    **{s: "M3_11" for s in M3_11},
    **{s: "M5_HEAVY_EXTRA_6" for s in M5_HEAVY_EXTRA_6},
    **{s: "M4_ONLY_6" for s in M4_ONLY_6},
}

ARM_ORDER: tuple[str, ...] = (
    "M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual",
    "M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual",
    "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual",
)
ARM_DIR_TO_ID: dict[str, str] = {
    "M3_Ref": "M3Ref", "M3_CycleV2": "M3CycleV2", "M3_TargetV3": "M3TargetV3",
    "M3_Target01": "M3Target01", "M3_Manual": "M3Manual",
    "M5_Heavy_Ref": "M5HeavyRef", "M5_Heavy_CycleV2": "M5HeavyCycleV2",
    "M5_Heavy_TargetV3": "M5HeavyTargetV3", "M5_Heavy_Target01": "M5HeavyTarget01",
    "M5_Manual": "M5Manual",
    "M4_Ref": "M4Ref", "M4_FortressV3": "M4FortressV3", "M4_TargetV3": "M4TargetV3",
    "M4_TargetV4": "M4TargetV4", "M4_Target01": "M4Target01", "M4_Manual": "M4Manual",
}
ARM_ID_TO_DIR: dict[str, str] = {v: k for k, v in ARM_DIR_TO_ID.items()}
ARM_FAMILY: dict[str, str] = {
    **{a: "M3" for a in ARM_ORDER[:5]},
    **{a: "M5" for a in ARM_ORDER[5:10]},
    **{a: "M4" for a in ARM_ORDER[10:]},
}
FAMILY_ARMS: dict[str, tuple[str, ...]] = {
    "M3": ARM_ORDER[:5],
    "M5": ARM_ORDER[5:10],
    "M4": ARM_ORDER[10:],
}
REF_ARMS: frozenset[str] = frozenset({"M3Ref", "M5HeavyRef", "M4Ref"})
MANUAL_ARMS: frozenset[str] = frozenset({"M3Manual", "M5Manual", "M4Manual"})
CYCLE_V2_ARMS: frozenset[str] = frozenset({"M3CycleV2", "M5HeavyCycleV2", "M4FortressV3"})
PA01_CANONICAL_ARMS: frozenset[str] = frozenset({"M3CycleV2", "M5HeavyCycleV2", "M4FortressV3"})

RUST_FORMULA_MAP: tuple[dict[str, str], ...] = (
    {
        "component": "PA-01 post_abort_15s",
        "formula": "3 canonical owners (M3_11->M3V2, M5_EXTRA_6->M5V2, M4_ONLY_6->M4F3) Tier100; done_mask bits 1=5s,2=15s,4=would_fill; BBO exit vs limit_px",
        "rust_ref": "src/application/ablation_post_abort.rs:14-179",
    },
    {
        "component": "BZ-01 / BZ-02 TradeTrajectory5",
        "formula": "72B Copy: age_at_max_mae_s, best_upnl_after_200bp_bps, best_upnl_after_max_mae_bps, best_bbo_after_8h_bps (>=8h), be_near_miss_cnt ([-10,0) bp)",
        "rust_ref": "src/application/ablation_trade_traj.rs:34-338",
    },
    {
        "component": "Surgical Pruning L0/L1/L2A/L2B",
        "formula": "L0 AntiStub(fr<15%,>30m); L1 BreakevenDecay(>8h,MAE>120bp->TP=+4bp+fund); L2A Emergency(dist_liq<=10%); L2B Chronic(>=24h,MAE>=600bp,cost<=SF)",
        "rust_ref": "src/application/ablation_pruning.rs:21-200; src/application/ablation_pruning_state.rs:14-30",
    },
    {
        "component": "CycleFlushV2 & Spared",
        "formula": "LOCKED_24H; theta=min(35%,10%+1%*floor(h-24)); KEEP_30M babies_spared; w_base=max(W0,cycle_start_w_op); NET_50_50 + Liq-Debt Carve-Out",
        "rust_ref": "src/application/ablation_cycle_flush.rs:108-296",
    },
    {
        "component": "TargetMtmAll (V3/V4/T01/Stepper)",
        "formula": "Atomic ALL close at BBO - 5.5bp ceil taker when e_realizable >= w_base + floor(w_base*target_bps/10000); FlushCloseAccum exact RC-01",
        "rust_ref": "src/application/ablation_target_cycle.rs:22-282",
    },
    {
        "component": "Fondo 1/5 & LS-01 OpenPositionView",
        "formula": "ManualReserveState 64B: 1-a-1 close requires loss<=manual_reserve_e8 (1:1 cover, never drains VL); OpenPositionView adds trade_id/fund/fee/fr/mae",
        "rust_ref": "src/application/ablation_manual_reserve.rs:10-50; src/application/ablation_telemetry_views.rs:18-184",
    },
    {
        "component": "V4.3 Universes (23+BTC)",
        "formula": "ORACLE=BTCUSDT; M3_11(11), M5_HEAVY_EXTRA_6(6), M4_ONLY_6(6), UNIVERSE_18(18), union=23 operable",
        "rust_ref": "src/domain/arms/universes.rs:7-63",
    },
)
