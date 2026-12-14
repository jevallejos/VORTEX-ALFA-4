# VORTEX-ALFA-4.2 — FASE 3A: CHASIS FORENSE RUST ZERO-ALLOC + ANTI-BLOAT + PURGA LEGADA

**Fecha:** 2026-12-14  
**Rama / Baseline:** `main` @ `4b22fa6` (`LOCAL ONLY / ZERO-DEPLOY`)  
**Scope:** Upgrades Forenses #1–#5 + Anti-Bloat `--no-post-close-telemetry` + Purga Legada (`LEGACY_SRC_ALL_HITS == 0`), con **0 cambios estratégicos / contables (`global_max_abs_drift_e8 == 0`, `m_cum_ref == 327`)** y **0 toques** fuera de la lista blanca (`scripts/`, `deploy/`, `Cargo.*`, `data_local/` intactos).

---

## 1. Layouts de Memoria Verificados (Zero-Alloc en Hot Path)

| Estructura | Módulo | `size_of` / Huella | Límite | Garantía / Contenido |
|---|---|---:|---:|---|
| `MarketBar1mSlot` | `src/application/ablation_market_1m.rs` | `96 B` (`#[repr(C)] Copy`) | `<= 96 B` | 5x `i128` (`open/high/low/close_mid_e8`, `min_l1_depth_e8`), `spread_max_1m_bps: f64`, `ticks_1m: u32`, `has_l1_depth: u8` (`3 B` padding) |
| `MarketBar1mTracker` | `src/application/ablation_market_1m.rs` | `2,880 B` (`2.81 KiB`) fijos | stack/struct | `[MarketBar1mSlot; 24]` (`2,304 B`) + `[i128; 24]` (`384 B`) + `[f64; 24]` (`192 B`), 0 allocs en hot path `BookL2` |
| `SlotVetoDedup` | `src/application/ablation_market_1m.rs` | `3,840 B` (`3.75 KiB`) fijos | `[i64; 480]` | `MAX_TIERS(10) * MAX_TRACKED_SYMS(24) * 2` lados, deduplicación `60s` (`60_000_000_000 ns`), 0 allocs |
| `TradeTrajectory5` | `src/application/ablation_trade_traj.rs` | `32 B` (`#[repr(C)] Copy`) | `<= 40 B` | `reached_non_stub_ts_ns: i64`, `first_be_touch_ts_ns: i64`, `fr_at_30m_bps: i32`, `upnl_at_30m_bps: i32`, `open_slots_same_side_at_entry: u16`, `flags: u8` |
| `Option<PostCloseTracker>` | `src/application/ablation_vault.rs` | `0 B` heap con `--no-post-close-telemetry` | opcional | Omitido en heap (`None`) cuando se pasa `--no-post-close-telemetry` (evita asignación del ring `POST_CLOSE_RING_CAP = 2048`) |

---

## 2. Resumen Técnico por Upgrade y Archivo

1. **Upgrade #1 + #4 (`market_1m.jsonl` único + adelgazamiento de `regime_1m.jsonl`)**:
   - `MarketBar1mTracker` acumula OHLC `mid_e8`, `min_l1_depth_e8` (`min(bid*bqty, ask*aqty)/1e8` truncado `i128`) y `spread_max_1m_bps` en cada `BookL2`.
   - Emite `<vault_dir>/market_1m.jsonl` una vez por pulso (`24` símbolos = 23 pares unión V1.3 + `BTCUSDT`; en minutos con `ticks_1m == 0`, carry-over causal de `mid_e8` y `min_l1_depth_e8: null`).
   - Se eliminó `symbols[]` duplicado de los `9` archivos `<arm>/regime_1m.jsonl` (conservando `pulse_seq`, `ts_ns`, `arm`, `btc_u_bps`, `tiers[]`), reduciendo `>= 50%` el peso en disco.
2. **Upgrade #2 (`slot_veto_signal` contrafactual de congestión)**:
   - `classify_slot_veto` emite `VaultEventRecord::SlotVetoSignal` (`event_type: "slot_veto_signal"`) únicamente cuando `VetoLayer::SlotCap` bloquea (`slot_cap` o `side_cap` incl. `imb_cap`), excluyendo `Oracle`, `Hawkes`, `Friction`, `BtcGuard`, `VolCap`, `imbalance_penalty` y `cooldown 30m`. Nota técnica: `mid_e8` se serializa como `i64` por limitación conocida de `serde_json` con `i128` dentro de enums con `#[serde(tag = "event_type")]`.
3. **Upgrade #3 (`TradeTrajectory5` en `OpenPosition` -> `trades.jsonl`)**:
   - Captura `open_slots_same_side_at_entry` en creación de posición, `reached_non_stub_ts_ns` (`>= 15%` fill ratio), snapshot inmutable a `>= 30m` (`fr_at_30m_bps`, `upnl_at_30m_bps`) y `first_be_touch_ts_ns` (`age >= 30m`, `mae_abs_bps >= 50.0` y recuperación neta tras exit fee Maker `ceil_div_i128(notional*2, 10_000)` `>= 0`).
4. **Upgrade #5 (`open_snap_15m.jsonl`)**:
   - Emitido por brazo cada `pulse_seq > 0 && pulse_seq.is_multiple_of(15)` con todas las posiciones abiertas across tiers (`w_op_e8`, `open_fee_e8`, `open_fund_e8`, `is_baby` alineado con `KEEP_30M`) o `positions: []`.
5. **Anti-Bloat (`--no-post-close-telemetry`)**:
   - Flag añadido en `cli.rs` / `cli_paper_live.rs` (default `false` -> `post_close_telemetry = true`). Con `--no-post-close-telemetry`, `AblationVaultHub::post_close = None`, 0 eventos `post_close_update` y paridad contable 100% (`global_max_abs_drift_e8 == 0`).
6. **Purga legada en `src/` (`LEGACY_SRC_ALL_HITS == 0`)**:
   - Purgado token `Tier500` en `src/application/ablation_post_close.rs` y comentario `Micro64` en `src/domain/arms/universes.rs`.

### Inventario de Archivos `src/` Creados / Modificados (Líneas tras `cargo fmt`)

| Archivo | Líneas | Límite | Estado |
|---|---:|---:|---|
| `src/application/ablation_market_1m.rs` | 254 | `<= 280` | Creado |
| `src/application/ablation_trade_traj.rs` | 157 | `<= 160` | Creado |
| `src/application/mod.rs` | 22 | `<= 350` | Modificado |
| `src/application/ablation_vault.rs` | 349 | `<= 350` | Modificado |
| `src/application/ablation_vault_types.rs` | 332 | `<= 350` | Modificado |
| `src/application/ablation_vault_events.rs` | 315 | `<= 350` | Modificado |
| `src/application/ablation_vault_summary.rs` | 337 | `<= 350` | Modificado |
| `src/application/ablation_post_close.rs` | 285 | `<= 350` | Modificado (purga `Tier500`) |
| `src/application/ablation_ledger.rs` | 349 | `<= 350` | Modificado |
| `src/application/ablation_telemetry.rs` | 321 | `<= 350` | Modificado |
| `src/application/ablation_forensics.rs` | 341 | `<= 350` | Modificado |
| `src/application/ablation_policy.rs` | 349 | `<= 350` | Modificado |
| `src/application/ablation_runner.rs` | 293 | `<= 350` | Modificado |
| `src/application/ablation_runner_step.rs` | 156 | `<= 350` | Modificado |
| `src/application/ablation_io.rs` | 86 | `<= 350` | Modificado |
| `src/domain/arms/universes.rs` | 110 | `<= 350` | Modificado (purga `Micro64`) |
| `src/interfaces/cli.rs` | 135 | `<= 180` | Modificado |
| `src/interfaces/cli_paper_live.rs` | 240 | `<= 350` | Modificado |

Pruebas creadas / actualizadas en `tests/`:
- `tests/v42_chassis_forensic_tests.rs` (creado: 7 tests adversariales Fase 3A, 7/7 `ok`).
- Actualizados por migración de `symbols[]` -> `market_1m.jsonl`, `VaultEventRecord::SlotVetoSignal` o nuevos campos `ClosedTradeRecord`/`open_snap_15m.jsonl`: `tests/v13_prompt0_infra_tests.rs`, `tests/v13_prompt2_m1_hivol_tests.rs`, `tests/v13_prompt3_m4_18coins_tests.rs`, `tests/v41_chassis_forensic_tests.rs`, `tests/v4_cycle_flush_tests.rs`.

---

## 3. Evidencia Verbatim de Compuertas Bloqueantes (Gates 1–6)

### Gate 1 — `cargo fmt --all -- --check`
```text
GATE1_EXIT=0
```

### Gate 2 — `cargo clippy --all-targets -- -D warnings`
```text
    Checking vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 12.55s
GATE2_EXIT=0
```

### Gate 3 — `cargo test --all-targets` (`96/96` tests across `16` integration suites, `0` failed)
```text
   Compiling vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `test` profile [unoptimized + debuginfo] target(s) in 13.57s
     Running unittests src\lib.rs (target\debug\deps\vortex_alfa-a216a8d1bd8b90ff.exe)
running 0 tests -> ok
     Running unittests src\main.rs (target\debug\deps\vortex_alfa-e53f0a43f8dc11a2.exe)
running 0 tests -> ok
     Running tests\adversarial_math_tests.rs -> 11 passed; 0 failed
     Running tests\edge_cases_and_drift_tests.rs -> 6 passed; 0 failed
     Running tests\hyper1200_v1v2_parity.rs -> 5 passed; 0 failed
     Running tests\paper_live_ablation_tests.rs -> 12 passed; 0 failed
     Running tests\v13_1_redteam_edge_tests.rs -> 5 passed; 0 failed
     Running tests\v13_1_survival_hotfix_tests.rs -> 6 passed; 0 failed
     Running tests\v13_foundation_isolation_tests.rs -> 3 passed; 0 failed
     Running tests\v13_prompt0_infra_tests.rs -> 3 passed; 0 failed
     Running tests\v13_prompt1_m3_treasury_tests.rs -> 4 passed; 0 failed
     Running tests\v13_prompt2_m1_hivol_tests.rs -> 4 passed; 0 failed
     Running tests\v13_prompt3_m4_18coins_tests.rs -> 4 passed; 0 failed
     Running tests\v41_b_cycle_engine_tests.rs -> 8 passed; 0 failed
     Running tests\v41_chassis_forensic_tests.rs -> 8 passed; 0 failed
     Running tests\v42_chassis_forensic_tests.rs:
       test test_trade_trajectory_5_size_le_40_stub_to_nonstub_30m_snap_and_be_touch ... ok
       test test_slot_veto_signal_dedup_60s_and_strict_gate_exclusivity ... ok
       test test_market_1m_slot_size_le_96_ohlc_min_l1_depth_and_carryover ... ok
       test test_open_snap_15m_cadence_and_reconciliation ... ok
       test test_disk_weight_reduction_market_1m_vs_duplicated_regime ... ok
       test test_no_post_close_telemetry_flag_zero_alloc_and_zero_events ... ok
       test test_full_e2e_v42_chassis_9_arms_36_portfolios_zero_drift ... ok
       test result: ok. 7 passed; 0 failed
     Running tests\v4_cycle_flush_tests.rs -> 5 passed; 0 failed
     Running tests\v4_redteam_edge_tests.rs -> 5 passed; 0 failed
GATE3_EXIT=0
```

### Gate 4 — `cargo build --release`
```text
   Compiling vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `release` profile [optimized] target(s) in 19.32s
GATE4_EXIT=0
```

### Gate 5 — Auditoría Estática 4 Leyes D, Tokens Legados y Encoding
```text
LINES src/application/ablation_market_1m.rs=254
LINES src/application/ablation_trade_traj.rs=157
LINES src/application/mod.rs=22
LINES src/application/ablation_vault.rs=349
LINES src/application/ablation_vault_types.rs=332
LINES src/application/ablation_vault_events.rs=315
LINES src/application/ablation_vault_summary.rs=337
LINES src/application/ablation_post_close.rs=285
LINES src/application/ablation_ledger.rs=349
LINES src/application/ablation_telemetry.rs=321
LINES src/application/ablation_forensics.rs=341
LINES src/application/ablation_policy.rs=349
LINES src/application/ablation_runner.rs=293
LINES src/application/ablation_runner_step.rs=156
LINES src/application/ablation_io.rs=86
LINES src/interfaces/cli.rs=135
LINES src/interfaces/cli_paper_live.rs=240
LINES src/domain/arms/universes.rs=110
MAX_SRC_LINES=349 (src\application\ablation_ledger.rs)
FORBIDDEN_TOUCHED_SRC_HITS=0 []
LEGACY_SRC_ALL_HITS=0 []
GIT_DIFF_CARGO_LEN=0
ENCODING_ISSUES=0 (checked=26) []
PYCACHE_COUNT=0 []
GATE5_EXIT=0
```

### Gate 6 — Integridad de Alcance (`git status --short` + `git diff --stat`)
```text
 M DOCS/INDEX.md
 M src/application/ablation_forensics.rs
 M src/application/ablation_io.rs
 M src/application/ablation_ledger.rs
 M src/application/ablation_policy.rs
 M src/application/ablation_post_close.rs
 M src/application/ablation_runner.rs
 M src/application/ablation_runner_step.rs
 M src/application/ablation_telemetry.rs
 M src/application/ablation_vault.rs
 M src/application/ablation_vault_events.rs
 M src/application/ablation_vault_summary.rs
 M src/application/ablation_vault_types.rs
 M src/application/mod.rs
 M src/domain/arms/universes.rs
 M src/interfaces/cli.rs
 M src/interfaces/cli_paper_live.rs
 M tests/v13_prompt0_infra_tests.rs
 M tests/v13_prompt2_m1_hivol_tests.rs
 M tests/v13_prompt3_m4_18coins_tests.rs
 M tests/v41_chassis_forensic_tests.rs
 M tests/v4_cycle_flush_tests.rs
?? DOCS/PHASE_V42_3A_CHASSIS_FORENSIC_REPORT.md
?? src/application/ablation_market_1m.rs
?? src/application/ablation_trade_traj.rs
?? tests/v42_chassis_forensic_tests.rs
 DOCS/INDEX.md                             |   1 +
 src/application/ablation_forensics.rs     |  53 ++++----
 src/application/ablation_io.rs            |   9 +-
 src/application/ablation_ledger.rs        |   5 +-
 src/application/ablation_policy.rs        |  71 +++++-----
 src/application/ablation_post_close.rs    |   1 -
 src/application/ablation_runner.rs        |  62 ++++++++-
 src/application/ablation_runner_step.rs   |  19 ++-
 src/application/ablation_telemetry.rs     |  22 ++-
 src/application/ablation_vault.rs         | 217 ++++++++++++++++--------------
 src/application/ablation_vault_events.rs  |  39 +++++-
 src/application/ablation_vault_summary.rs | 130 +++++++++---------
 src/application/ablation_vault_types.rs   | 140 ++++++++++++++++++-
 src/application/mod.rs                    |   2 +
 src/domain/arms/universes.rs              |   2 +-
 src/interfaces/cli.rs                     |   2 +-
 src/interfaces/cli_paper_live.rs          |   6 +-
 tests/v13_prompt0_infra_tests.rs          |  35 +++--
 tests/v13_prompt2_m1_hivol_tests.rs       |  22 +--
 tests/v13_prompt3_m4_18coins_tests.rs       |  23 +---
 tests/v41_chassis_forensic_tests.rs       |  76 +++++++----
 tests/v4_cycle_flush_tests.rs             |  20 ++-
 22 files changed, 628 insertions(+), 329 deletions(-)
GATE6_EXIT=0
```
