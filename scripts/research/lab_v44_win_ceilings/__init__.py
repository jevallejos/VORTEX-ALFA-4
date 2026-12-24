"""VORTEX-ALFA-4.4 (Linea R1) Forensic Lab for TakeProfitSv Win Ceilings."""

from __future__ import annotations

SCHEMA_VERSION = "lab_v44_r1_win_ceilings_v1"
FIXED_SEED = 20260441
E8 = 100_000_000.0
MAKER_FEE_BPS = 2.0
TAKER_FEE_BPS = 5.5
INCR_TAKER_FEE_BPS = TAKER_FEE_BPS - MAKER_FEE_BPS
CLIP_FRACTION = 21.0 / 64.0
TIERS = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_USD = {"Tier100": 100.0, "Tier200": 200.0, "Tier1000": 1000.0, "Tier2000": 2000.0}
TIER_CLIP_USD = {t: w * CLIP_FRACTION for t, w in TIER_USD.items()}

CANONICAL_ARMS = ("M3_CycleV2", "M5_Heavy_CycleV2", "M4_FortressV3")
CANONICAL_FAMILY_LABEL = {
    "M3_CycleV2": "M3_11",
    "M5_Heavy_CycleV2": "M5_HEAVY_17",
    "M4_FortressV3": "UNIVERSE_18",
}
ARM_FAMILY = {
    "M3_CycleV2": "M3_11",
    "M3_Manual": "M3_11",
    "M3_Ref": "M3_11",
    "M3_Target01": "M3_11",
    "M3_TargetV3": "M3_11",
    "M5_Heavy_CycleV2": "M5_HEAVY_17",
    "M5_Heavy_Ref": "M5_HEAVY_17",
    "M5_Heavy_Target01": "M5_HEAVY_17",
    "M5_Heavy_TargetV3": "M5_HEAVY_17",
    "M5_Manual": "M5_HEAVY_17",
    "M4_FortressV3": "UNIVERSE_18",
    "M4_Manual": "UNIVERSE_18",
    "M4_Ref": "UNIVERSE_18",
    "M4_Target01": "UNIVERSE_18",
    "M4_TargetV3": "UNIVERSE_18",
    "M4_TargetV4": "UNIVERSE_18",
}
CANONICAL_PRIORITY = {"M3_CycleV2": 0, "M5_Heavy_CycleV2": 1, "M4_FortressV3": 2}

MATRIX_A_SPECS = (
    ("tp_p4", "tp_p4_hit", "tp_p4_ms", 4.0),
    ("tp_p8", "tp_p8_hit", "tp_p8_ms", 8.0),
    ("tp_p12", "tp_p12_hit", "tp_p12_ms", 12.0),
)
MATRIX_B_SPECS = (
    ("run_5_15", "run_5_15_hit", "run_5_15_ms", 5.0, 15.0),
    ("run_8_15", "run_8_15_hit", "run_8_15_ms", 8.0, 15.0),
    ("run_10_15", "run_10_15_hit", "run_10_15_ms", 10.0, 15.0),
    ("run_10_20", "run_10_20_hit", "run_10_20_ms", 10.0, 20.0),
)

RUST_FORMULA_MAP = (
    {
        "component": "TakeProfitSv Band",
        "formula": "tp_bps = clamp(0.60 * sigma_60s_bps, 10.0, 16.0), locked via existing_tp_bps",
        "rust_ref": "src/domain/arms/m2_steroids_core.rs:14-15,64-71,259-267; src/application/ablation_policy.rs:41",
    },
    {
        "component": "TP Tick Quantization & Post-Only",
        "formula": "r = round(entry*(1 + s*tp/1e4)); +/-funding_shift; quantize_price(p, Long); clamp_post_only",
        "rust_ref": "src/application/ablation_hooks.rs:28-51; src/domain/signals/ablation_types.rs:41-48",
    },
    {
        "component": "BreakevenDecay L1 Override",
        "formula": "age > 8h && mae_bps > 120 => requote TP to BREAKEVEN_TP_BPS = 4.0, tp_clamped_16 = 0",
        "rust_ref": "src/application/ablation_pruning_state.rs:17-19; src/application/ablation_pruning.rs:139-165; src/application/ablation_policy_ops.rs:273-283",
    },
    {
        "component": "VIP-0 Fees & Clip Sizing",
        "formula": "Maker=2.0bps, Taker=5.5bps (delta=+3.5bps); clip=(21/64)*W_op=0.328125*W_op, leverage=5x",
        "rust_ref": "src/domain/fees.rs:23-30,72-94; src/domain/signals/ablation_types.rs:15-17; src/domain/signals/ablation_enums.rs:208-210",
    },
    {
        "component": "BG-01 [1T] Post-TP 60s Tracker",
        "formula": "Tier100 TakeProfitSv only; mo_5s/15s/60s, post_mfe/mae on mid vs markout_ref_px_e8",
        "rust_ref": "src/application/ablation_bg01_tracker.rs:51-95,128-163; src/application/ablation_vault.rs:172-189",
    },
    {
        "component": "BG-02 ExitMicroSnap (48 B)",
        "formula": "Causal T_exit snapshot: exit_sigma_60s_bps, exit_spread_byb_bps, exit_ofi_10s, exit_u_bin_bps + BG-05",
        "rust_ref": "src/application/ablation_v43_sensors.rs:37-56,119-137; src/application/ablation_policy.rs:187",
    },
    {
        "component": "BG-03 TpCeilingDiag (12 B)",
        "formula": "tp_clamped_16 = (0.60*sigma_60s >= 16 && tp >= 16-1e-6); exit_overshoot_bps = actual_gross_bps - tp_target_bps",
        "rust_ref": "src/application/ablation_v43_sensors.rs:59-67,154-182; src/application/ablation_telemetry.rs:235",
    },
    {
        "component": "BG-04 Executable BBO Matrix A/B",
        "formula": "exec_px=bid(Long)/ask(Short); d_tp, d_ent; A: tp_p4/p8/p12 vs entry; B: run_5_15/8_15/10_15/10_20",
        "rust_ref": "src/application/ablation_bg01_eval.rs:12-14,146-217,220-279",
    },
    {
        "component": "BG-05 Causal Exit Flow/Vol/L5",
        "formula": "exit_tfi_10s (raw buy-sell), exit_sigma_15m_bps (15x1m logret), exit_er_5m (Kaufman 5m), exit_opp_l5_e8 (side-aligned)",
        "rust_ref": "src/domain/signals/ablation_signals_bg05.rs:102-279; src/domain/signals/ablation_signals.rs:174,260-276",
    },
    {
        "component": "BG-06 Exit Queue & Stop10 Friction",
        "formula": "exit_queue_wait_ms (Maker TP FIFO wait); stop10_hit_spread_bps & stop10_hit_same_l5_e8 at first d_tp <= -10bps",
        "rust_ref": "src/application/ablation_fifo_types.rs:106-124; src/application/ablation_v43_sensors.rs:141-151; src/application/ablation_bg01_eval.rs:206-216",
    },
)
