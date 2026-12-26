"""VORTEX-ALFA-4.4 — Surgical Pruning & Microstructure Forensic Audit Suite.

SSOT constants and verified Rust `file:line` formula citations shared across all
`lab_v44_pruning_audit` modules. Reuses `lab_v44_master42h` read-only for vault
loading and portfolio taxonomy (zero parser duplication).
"""

from __future__ import annotations

SCHEMA_VERSION = "lab_v44_pruning_audit_v1"
PRUNING_SEED = 44632026

STUB_FILL_RATIO_MAX_BPS = 1500
STUB_MIN_AGE_NS = 1_800_000_000_000
STUB_MAKER_EVICT_TIMEOUT_NS = 60_000_000_000
HYPER_WOP_CAP_DENOM = 100_000_000
HYPER1200_CAP_WOP_SCALED = 120_000
HYPER1723_CAP_WOP_SCALED = 172_300
MAKER_TAKER_FEE_SPLIT_BPS = 3.75
LIQ_ADVERSE_BPS = 1945.0

HYPER1200_ARMS: frozenset[str] = frozenset({
    "M3CycleV2",
    "M3TargetV3",
    "M3Manual",
    "M5HeavyCycleV2",
    "M5HeavyTargetV3",
    "M5Manual",
    "M4FortressV3",
    "M4TargetV3",
    "M4TargetV4",
    "M4Manual",
})

BASE_ANTISTUB_ARMS: frozenset[str] = frozenset({
    "M3Ref",
    "M3Target01",
    "M5HeavyRef",
    "M5HeavyTarget01",
    "M4Ref",
    "M4Target01",
})

# Target01 has L2A=ON and L2B=0 (no Option A+ sinking fund); Ref has L2A=ON and L2B=ON.
L2A_ONLY_ARMS: frozenset[str] = frozenset({
    "M3Target01",
    "M5HeavyTarget01",
    "M4Target01",
})
L2A_L2B_ARMS: frozenset[str] = frozenset({
    "M3Ref",
    "M5HeavyRef",
    "M4Ref",
})
L2_ENABLED_ARMS: frozenset[str] = BASE_ANTISTUB_ARMS
L2_DISABLED_ARMS: frozenset[str] = HYPER1200_ARMS

THIN_SYMBOLS: frozenset[str] = frozenset({
    "STRKUSDT",
    "PENDLEUSDT",
    "ALGOUSDT",
    "ENAUSDT",
    "EDENUSDT",
})

RUST_PRUNING_FORMULA_MAP: tuple[dict[str, str], ...] = (
    {
        "component": "AntiStub Level 0 & Hyper1200",
        "formula": (
            "fr < 15% (1500 bps), age > 30m (1800s), closed_qty == 0, "
            "cost_e8 <= max(floor(15*max(0,avg_win_e8)/100), "
            "floor(wop_scaled*max(0,w_op_e8)/1e8)) with Hyper1200 wop_scaled=120_000 (12bp W_op); "
            "maker_bbo_evict then 60s timeout -> taker_fallback_close"
        ),
        "rust_ref": (
            "src/application/ablation_pruning.rs:76-135; "
            "src/application/ablation_pruning_state.rs:14-16,225-241; "
            "src/domain/arms/m2_steroids_core.rs:18-19"
        ),
    },
    {
        "component": "Emergency L2A & Chronic L2B",
        "formula": (
            "L2A unconditional dist_liq <= 10% (ignores SF/net/cooldown, arms 30m symbol cooldown); "
            "L2B age >= 24h, MAE >= 600bp, cost_e8 <= sinking_fund_e8, realized_net - cost > 0, "
            "15m global cooldown; Ref=L2A+L2B, Target01=L2A only (treasury=false), 10 Cycle/Target/Manual arms=OFF"
        ),
        "rust_ref": (
            "src/application/ablation_pruning.rs:44-63,167-194; "
            "src/application/ablation_pruning_state.rs:20-25; "
            "src/domain/arms/mod.rs:229-231; "
            "src/domain/arms/target01_ref_variants.rs:104-115"
        ),
    },
    {
        "component": "EXP_05 DirDrift 360m Hysteresis",
        "formula": (
            "Closed 1m mid ring (361 samples, 360m warmup); exact integer cross-mult "
            "diff*10_000 >= 600*prev triggers directional veto (block_short on +600bp, "
            "block_long on -600bp), released only when drift falls inside 300bp hysteresis band"
        ),
        "rust_ref": "src/application/ablation_dir_drift.rs:3-135,239-260",
    },
    {
        "component": "CycleFlushV2 / TargetMtmAll / Option A+ VaultSweep",
        "formula": (
            "CycleFlushV2: LOCKED_24H, theta=min(35%,10%+1%*floor(h-24)), KEEP_30M babies_spared, "
            "NET_50_50 + Liq-Debt Carve-Out; TargetMtmAll: atomic BBO-5.5bp taker close when "
            "E_realizable >= W_base + floor(W_base*target_bps/10_000)"
        ),
        "rust_ref": (
            "src/application/ablation_cycle_flush.rs:108-296; "
            "src/application/ablation_target_cycle.rs:130-282"
        ),
    },
)

__all__ = [
    "BASE_ANTISTUB_ARMS",
    "HYPER1200_ARMS",
    "HYPER1200_CAP_WOP_SCALED",
    "HYPER1723_CAP_WOP_SCALED",
    "HYPER_WOP_CAP_DENOM",
    "L2A_L2B_ARMS",
    "L2A_ONLY_ARMS",
    "L2_DISABLED_ARMS",
    "L2_ENABLED_ARMS",
    "LIQ_ADVERSE_BPS",
    "MAKER_TAKER_FEE_SPLIT_BPS",
    "PRUNING_SEED",
    "RUST_PRUNING_FORMULA_MAP",
    "SCHEMA_VERSION",
    "STUB_FILL_RATIO_MAX_BPS",
    "STUB_MAKER_EVICT_TIMEOUT_NS",
    "STUB_MIN_AGE_NS",
    "THIN_SYMBOLS",
]
