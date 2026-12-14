# VORTEX-ALFA-4.2 — Phase 2C Forensic Report: `M1FortressV3` / `M4FortressV3` (`11 x 4 = 44`)

- **Phase**: VORTEX-ALFA-4.2 Phase 2C (`NUEVO V3`)
- **Mode**: `LOCAL ONLY` / `ZERO-DEPLOY` / 4 Leyes D / `0` `UnitPrune` / `0` `Payback Lock` / `0` Fortress in `M3` (`SCAR-LOCK`) / `global_max_abs_drift_e8 == 0`
- **Statistical Budget**: `M_CUM_REF = 329` (`t_crit_holm(329) ≈ 4.1705`, Acklam normal inverse CDF)

---

## 1. Canonical Matrix `11 x 4 = 44` (`M1 -> M3 -> M4`)

`ArmId::ALL`, `ACTIVE_ARMS`, `ArmPolicy::vault_dir_name`, and `policy_for` follow the canonical `M1 -> M3 -> M4` order with 11 isolated arms across 4 default capital tiers (`$100`, `$200`, `$1,000`, `$2,000` => `44` portfolios; 5 tiers => `55` portfolios):

| # | `ArmId` | `as_str()` | `vault_dir_name()` | `CycleFlushVariant` | `Hyper1200` (`stub_hyper_cap_wop_scaled`) | `max_entry_sigma_60s_bps` | `uses_storm_shield_a24` |
|---|---|---|---|---|---|---|---|
| 1 | `M1Ref` | `M1_REF` | `M1_Ref` | `None` (frozen) | `None` | `None` | `false` |
| 2 | `M1CycleV1` | `M1_CYCLE_V1` | `M1_CycleV1` | `Some(V1)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `false` |
| 3 | `M1CycleV2` | `M1_CYCLE_V2` | `M1_CycleV2` | `Some(V2)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `false` |
| 4 | `M1FortressV3` | `M1_FORTRESS_V3` | `M1_FortressV3` | `Some(V1)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `true` |
| 5 | `M3Ref` | `M3_REF` | `M3_Ref` | `None` (frozen) | `None` | `None` | `false` |
| 6 | `M3CycleV1` | `M3_CYCLE_V1` | `M3_CycleV1` | `Some(V1)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `false` |
| 7 | `M3CycleV2` | `M3_CYCLE_V2` | `M3_CycleV2` | `Some(V2)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `false` |
| 8 | `M4Ref` | `M4_REF` | `M4_Ref` | `None` (frozen) | `None` | `None` | `false` |
| 9 | `M4CycleV1` | `M4_CYCLE_V1` | `M4_CycleV1` | `Some(V1)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `false` |
| 10 | `M4CycleV2` | `M4_CYCLE_V2` | `M4_CycleV2` | `Some(V2)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `false` |
| 11 | `M4FortressV3` | `M4_FORTRESS_V3` | `M4_FortressV3` | `Some(V1)` | `Some(HYPER1200_CAP_WOP_SCALED)` | `Some(120.0)` | `true` |

`M3` carries `0` Fortress V3 arms (`SCAR-LOCK`). All 9 prior arms (`Ref`, `CycleV1`, `CycleV2`) preserve unchanged policies, exits, PnL, and accounting.

---

## 2. 1:1 Inheritance of `M1FortressV3` and `M4FortressV3`

Implemented in `src/domain/arms/fortress_v3_variants.rs` via `define_fortress_v3_arm!`:

- **`M1FortressV3` (`M1_FORTRESS_V3_POLICY`)**: delegates `spec()`, `allowed_symbols()` (`HIVOL_12`), `check_entry`, `should_abort_queue`, `resolve_tp_bps`, `min_entry_clip_ratio`, `uses_treasury_option_a_plus`, `uses_surgical_pruning_v13`, and `max_entry_sigma_60s_bps()` (`120.0` bps) to `M2SteroidsConfig::hivol_12_cycle(ArmId::M1FortressV3, "M1_FORTRESS_V3")`, fixes `cycle_flush_variant() -> Some(CycleFlushVariant::V1)` and `stub_hyper_cap_wop_scaled() -> Some(HYPER1200_CAP_WOP_SCALED)` (`120_000`), and enables `uses_storm_shield_a24() -> true` as the sole behavioral delta vs `M1CycleV1`.
- **`M4FortressV3` (`M4_FORTRESS_V3_POLICY`)**: identical delegation via `M2SteroidsConfig::universe_18_cycle(ArmId::M4FortressV3, "M4_FORTRESS_V3")` over `UNIVERSE_18` (`uses_storm_shield_a24() -> true`, sole delta vs `M4CycleV1`).
- Default trait method `ArmPolicy::uses_storm_shield_a24(&self) -> bool { false }` in `src/domain/arms/mod.rs` leaves the other 9 arms unaffected.

---

## 3. Causal Zero-Alloc Storm Shield `A2.4` (`72.0 / 40.0` bps)

Implemented in `src/application/ablation_storm_shield.rs` (`StormShieldTracker`):

- **Fixed-memory ring buffers (0 heap allocs in hot path)**:
  - `STORM_SHIELD_MAX_SYMBOLS = 24`
  - `STORM_SHIELD_WINDOW_4H_MIN = 240`
  - `STORM_SHIELD_WINDOW_2H_MIN = 120`
  - `STORM_SHIELD_ACTIVATE_MED4H_BPS = 72.0`
  - `STORM_SHIELD_RELEASE_MED2H_BPS = 40.0`
  - `STORM_SHIELD_BUCKET_NS = 60_000_000_000`
  - State per symbol lives in inline arrays (`rings: [[f32; 240]; 24]`, `head`, `len`, `active`, `active_mask`, `last_minute_bucket`, `cur_minute_bucket`, `cur_sigma_bps`, `last_med4h_bps`, `last_med2h_bps`).
- **Stack-only median (`window_median_f64`)**: copies the latest `n <= 240` (or `<= 120` for 2h) samples into a stack buffer `[0.0_f32; 240]`, sorts via `sort_unstable_by(f32::total_cmp)`, and takes `slice[n / 2]` (odd `n`) or `0.5 * (slice[n / 2 - 1] + slice[n / 2])` (even `n`) with zero heap allocations.
- **1:1 FSM Parity with Lab 2 (`compute_shield_flags` in `scripts/research/lab_v42_v3_fortress_lab2.py`)**:
  - Rejects non-finite or negative `sigma_60s_bps` and duplicate/out-of-order minute buckets (`minute_bucket <= last_minute_bucket[sym_idx]`).
  - When `!active`: activates (`active = true`) iff `n4 >= STORM_SHIELD_WINDOW_2H_MIN` (`120`, matching `(idx + 1) >= 120`) and `med4 >= 72.0`.
  - When `active`: releases (`active = false`) iff `med2 <= 40.0`.
- **Strict Causality (Zero Lookahead)**:
  - `AblationRunner::observe_storm_shield` feeds `observe_tick(si, ts_ns, st.sigma_60s_bps())` on `BookL2` / `Trade` ticks (updating `cur_sigma_bps[si]` inside the active minute without committing it prematurely), and calls `flush_symbol_before(si, ts_ns)` on other symbol events (e.g., `OracleBbo` / `OracleTrade`) so minute rollovers triggered by Oracle ticks commit the closed prior minute before `storm_shield.is_active(si)` is checked.
  - `cur_sigma_bps[si]` is committed into `push_closed_minute` only once a strictly later minute arrives (`bucket > cur_b`, `flush_symbol_before(si, ts_ns)`, or `flush_closed_before(ts_ns)` at pulse emission), so intra-minute volatility spikes never influence entry decisions inside the open minute.
- **Drain-Only Entry Gate (`src/application/ablation_policy.rs`)**:
  - In `ArmRuntime::try_entry_signal`, when `storm = storm_on && pol.uses_storm_shield_a24()` is true:
    - Any new opening not already rejected by `Oracle`/`Hawkes`/`Friction`/`cool`/`VolCap` is vetoed under `VetoLayer::StormShield` (`l.veto_breakdown.increment(VetoLayer::StormShield)` -> `VetoCounts.storm_shield`).
    - When `SlotCap` would also fire alongside `storm && !cool`, `VetoLayer::StormShield` takes precedence and **never** calls `classify_slot_veto` (`SlotVetoSignal` remains strictly exclusive to `SlotCap`).
  - Open positions continue untouched through `TakeProfitSv`, `BreakevenDecay`, `Hyper1200`, `CycleFlushV1`, `NET_50_50` treasury sweeps, and resting queue management (100% drain-only).
- **Observability**: `storm_shield_vetoes` exposed in `VaultRegimeTier` (`regime_1m.jsonl`) and `VaultArmSummary` (`summary.json` / `summary_all.json`), alongside `VetoCounts.storm_shield` in `ArmMetricsSnapshot`.

---

## 4. `M_CUM_REF = 329` & 12 Causal Differentials

- Updated `pub const M_CUM_REF: usize = 329` in `src/application/ablation_runner.rs` (`t_crit_holm(329) ≈ 4.1705`).
- Added 4 causal differentials in `src/application/ablation_metrics.rs` (`AblationSummary` + `build_ablation_summary`), ordered `M1 -> M3 -> M4` (total `12` pairs x tiers):
  - `m1_v1_minus_m1_ref`, `m1_v2_minus_m1_ref`, `m1_fortress_v3_minus_m1_ref`, `m1_fortress_v3_minus_m1_v1`
  - `m3_v1_minus_m3_ref`, `m3_v2_minus_m3_ref`
  - `m4_v1_minus_m4_ref`, `m4_v2_minus_m4_ref`, `m4_fortress_v3_minus_m4_ref`, `m4_fortress_v3_minus_m4_v1`
  - `m1_ref_minus_m3_ref`, `m4_ref_minus_m3_ref`

---

## 5. Module Scope & Verification Summary

- **Created `src/` modules**:
  - `src/application/ablation_storm_shield.rs` (`196 L <= 240 L`)
  - `src/domain/arms/fortress_v3_variants.rs` (`109 L <= 140 L`)
- **Updated `src/` modules**:
  - `src/domain/signals/ablation_enums.rs` (`120 L`), `src/domain/arms/mod.rs` (`268 L`), `src/application/mod.rs` (`23 L`), `src/application/ablation_policy.rs` (`348 L`), `src/application/ablation_runner.rs` (`304 L`), `src/application/ablation_runner_step.rs` (`167 L`), `src/application/ablation_metrics.rs` (`336 L`), `src/application/ablation_vault_types.rs` (`335 L`), `src/application/ablation_vault_summary.rs` (`340 L`). All `src/**/*.rs` remain `<= 350 L`.
- **Adversarial & Regression Tests**:
  - Created `tests/v42_fortress_v3_tests.rs` (`6` deterministic tests covering the `11 x 4` `M1 -> M3 -> M4` matrix and `M3` `0`-Fortress `SCAR-LOCK`, `A2.4` `72/40` hysteresis & `compute_shield_flags` parity + zero lookahead, calm bit-for-bit parity vs `CycleV1` and storm divergence without `SlotVetoSignal`, drain-only preservation of open exits/`TakeProfitSv`/`Hyper1200`/`CycleFlushV1`/`NET_50_50`, `M_CUM_REF = 329` / `t_crit ≈ 4.1705` / `12` differentials, and full CLI E2E `11` vaults / `44` portfolios / `0` drift / `0` legacy tokens).
  - Updated existing integration suites to `11` arms / `44` default (`22` 2-tier, `55` 5-tier) portfolios / `M_CUM_REF = 329` / `M1 -> M3 -> M4` ordering / `12` differentials without relaxing any accounting, drift, or integrity assertions.
