# VORTEX-ALFA-4.3 — Fase 4.3-CLEAN-1: Auditoría Forense, Higiene Estructural y Optimización Hot-Path del Núcleo Rust

> **Estado**: `PASS (Zero Behavior Change)` | **Base**: `main` (`651d59a`, post-4.3-H) | **Alcance**: `src/**/*.rs`, `tests/*.rs`, `DOCS/` | **Dependencias Cargo**: `3` (`CARGO_DIFF_BYTES = 0`) | **Archivos `src/**/*.rs`**: `91` (`MAX_SRC_LINES = 325 <= 325`, `FILES_OVER_350 = 0`) | **Lints**: `#![forbid(unsafe_code)]`, `#![deny(unused_must_use, clippy::unwrap_used, clippy::expect_used, clippy::panic, clippy::todo, clippy::unimplemented, clippy::dbg_macro, clippy::redundant_clone, clippy::inefficient_to_string)]` | **`let _ =` en `src/`**: `0` (`26 -> 0`) | **Invariantes**: `14 x 4 = 56`, `M_CUM_REF = 342`, `t_crit = 4.1793`, `global_max_abs_drift_e8 = 0`

---

## 1. Inventario Exacto de Archivos (`src/**/*.rs` y `tests/*.rs`)

### 1.1 Resumen Cuantitativo y Top-10 Rust (`MAX_SRC_LINES <= 325`)

- **Total de archivos en `src/**/*.rs`**: `86 -> 91` (`43` modificados, `5` submódulos nuevos extraídos).
- **`MAX_SRC_LINES`**: `342 -> 325` (`FILES_OVER_325 = 0`, `FILES_OVER_350 = 0`).
- **Top-10 archivos más largos en `src/**/*.rs`** (post `cargo fmt --all`):
  1. `325` L — [`src/application/ablation_live_matrix.rs`](../src/application/ablation_live_matrix.rs)
  2. `323` L — [`src/application/ablation_vault.rs`](../src/application/ablation_vault.rs)
  3. `322` L — [`src/application/ablation_trade_traj.rs`](../src/application/ablation_trade_traj.rs)
  4. `320` L — [`src/application/ablation_manual_state.rs`](../src/application/ablation_manual_state.rs)
  5. `318` L — [`src/application/ablation_cycle_flush.rs`](../src/application/ablation_cycle_flush.rs)
  6. `312` L — [`src/application/ablation_manual_parse.rs`](../src/application/ablation_manual_parse.rs)
  7. `308` L — [`src/domain/cycle_flush_types.rs`](../src/domain/cycle_flush_types.rs)
  8. `306` L — [`src/application/ablation_vault_sensors.rs`](../src/application/ablation_vault_sensors.rs)
  9. `305` L — [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs)
  10. `305` L — [`src/application/ablation_manual_cmd.rs`](../src/application/ablation_manual_cmd.rs)

### 1.2 Delta Antes vs Después en `src/**/*.rs`

| Archivo | Antes | Después | Delta | Propósito |
|---|---:|---:|---:|---|
| `src/lib.rs` | 7 | 17 | +10 | Endurecimiento de lints en crate root |
| `src/main.rs` | 17 | 27 | +10 | Endurecimiento de lints en binario `vortex-alfa` |
| `src/domain/mod.rs` | 15 | 16 | +1 | Registro de `market_types` |
| `src/domain/types.rs` | 331 | 222 | -109 | Descompresión `<= 325` L y guarda `BookTop::spread_bps` |
| `src/domain/market_types.rs` *(nuevo)* | 0 | 123 | +123 | Extracción de `FundingTimestampSemantics`, `Candle`, `TapeEvent*` |
| `src/domain/fees.rs` | 179 | 182 | +3 | `pub -> pub(crate)` (`FEE_*`) y guarda `net_return_bps` |
| `src/domain/cycle_flush_types.rs` | 308 | 308 | 0 | `pub -> pub(crate)` (`NS_PER_*`, `THETA_V2_START_BPS`) |
| `src/domain/arms/m2_steroids_core.rs` | 268 | 268 | 0 | `pub -> pub(crate)` (`for_arm`, `*_cycle`) |
| `src/domain/arms/universes.rs` | 89 | 89 | 0 | `pub -> pub(crate)` (`is_symbol_allowed`) |
| `src/domain/signals/mod.rs` | 5 | 6 | +1 | Registro de `ablation_hawkes` |
| `src/domain/signals/ablation_enums.rs` | 196 | 285 | +89 | Absorbe `CapitalTier` desde `ablation_types.rs` |
| `src/domain/signals/ablation_types.rs` | 329 | 243 | -86 | Descompresión `<= 325` L preservando `pub use ablation_enums::*` |
| `src/domain/signals/ablation_signals.rs` | 327 | 288 | -39 | Hot-path `contains_key`+`get_mut`, `2.0 * BPS_PER_UNIT`, `pub(crate)` |
| `src/domain/signals/ablation_hawkes.rs` *(nuevo)* | 0 | 51 | +51 | Extracción de `CausalHawkesState` + guarda `fin(r_signed * dec)` |
| `src/domain/signals/ablation_signals_bg05.rs` | 283 | 283 | 0 | `pub -> pub(crate)` (`resolve_book_l5_e8`) |
| `src/application/mod.rs` | 46 | 49 | +3 | Registro de `ablation_{flight_types,runner_sensors,vault_events_ops}` |
| `src/application/ablation_cycle_flush.rs` | 322 | 318 | -4 | `scan_reds` zero-alloc, mueve `manage_escape_step`, 0 `let _ =` |
| `src/application/ablation_dir_drift.rs` | 280 | 280 | 0 | Eliminados 2 `let _ =` benignos |
| `src/application/ablation_fifo.rs` | 247 | 286 | +39 | Reuso `bids`/`asks` en `on_book`, `on_book_into`/`on_trade_into` |
| `src/application/ablation_flight_recorder.rs` | 331 | 270 | -61 | Descompresión `<= 325` L vía `ablation_flight_types` |
| `src/application/ablation_flight_types.rs` *(nuevo)* | 0 | 68 | +68 | `FlightSample1s`, `FlightTrigger`, `FlightBlackboxRecord`, `clamp_i128_to_i64` |
| `src/application/ablation_forensics_helpers.rs` | 149 | 157 | +8 | `get_mut` antes de `.clone()` en `ingest_runner_event` |
| `src/application/ablation_hooks.rs` | 232 | 259 | +27 | `resting_orders().filter(...)`, guarda `ret_bps`, `manage_escape_step` |
| `src/application/ablation_io.rs` | 86 | 103 | +17 | Helper `cleanup_tmp_file` + limpieza en error de escritura/rename |
| `src/application/ablation_ledger.rs` | 255 | 273 | +18 | `close_position(&OpenPosition)` y cero `OpenPosition::clone()` |
| `src/application/ablation_live_matrix.rs` | 296 | 325 | +29 | Buffers O(1) reutilizados en 1 Hz, `cleanup_errors`, 0 `let _ =` |
| `src/application/ablation_manual_cmd.rs` | 317 | 305 | -12 | Usa `list_cmd_files` y `remove_cmd_file` (cero `let _ =`) |
| `src/application/ablation_manual_parse.rs` | 291 | 312 | +21 | `io_cleanup_errors`, `list_cmd_files`, `remove_cmd_file` |
| `src/application/ablation_manual_state.rs` | 342 | 320 | -22 | Descompresión `<= 325` L; `#[repr(C)]` y `MANUAL_CMD_RING_CAP` intactos |
| `src/application/ablation_manual_vault.rs` | 209 | 230 | +21 | Absorbe `collect_fifo_symbols` desde `ablation_manual_state.rs` |
| `src/application/ablation_market_1m.rs` | 330 | 280 | -50 | Descompresión `<= 325` L delegando helpers puros |
| `src/application/ablation_market_1m_types.rs` | 214 | 280 | +66 | Recibe helpers `pub(crate)` de cálculo 1m |
| `src/application/ablation_metrics.rs` | 228 | 233 | +5 | Guardas `fin(...)` en `quantile`, `mean_bps`, `win_rate`, `avg_*` |
| `src/application/ablation_metrics_diffs.rs` | 166 | 176 | +10 | Guardas `fin(...)`, `saturating_sub` y `i64` saturado en `diff_pair` |
| `src/application/ablation_policy.rs` | 332 | 299 | -33 | Descompresión `<= 325` L moviendo `finalize_trade_bundle` |
| `src/application/ablation_policy_ops.rs` | 242 | 276 | +34 | Recibe `finalize_trade_bundle`, usa `ret_bps`, 0 `let _ =` |
| `src/application/ablation_pruning.rs` | 209 | 215 | +6 | Iteración directa `&ctx.ledger.positions`, lectura `st_val`, 0 `let _ =` |
| `src/application/ablation_pruning_ops.rs` | 147 | 147 | 0 | Eliminados 3 `let _ =` benignos |
| `src/application/ablation_runner.rs` | 336 | 305 | -31 | `fills_buf` prealocado y `emit_pulse` movido a `ablation_runner_step.rs` |
| `src/application/ablation_runner_step.rs` | 337 | 269 | -68 | Reuso `fills_buf` en `step_arms`; absorbe `emit_pulse` |
| `src/application/ablation_runner_sensors.rs` *(nuevo)* | 0 | 114 | +114 | `record_feeder_status*`, `step_manual_and_live_matrix`, sensores |
| `src/application/ablation_storm_shield.rs` | 206 | 206 | 0 | Eliminado `let _ =` benigno |
| `src/application/ablation_target_cycle.rs` | 297 | 297 | 0 | Eliminados 4 `let _ =` benignos (firma `step` intacta) |
| `src/application/ablation_telemetry_views.rs` | 125 | 137 | +12 | Guardas en `calc_liq_px_e8` y `bps_px_e8` |
| `src/application/ablation_vault_accums.rs` | 75 | 152 | +77 | Absorbe `TierFillRatioCurve` y `VaultTreasuryTierSummary` |
| `src/application/ablation_vault_events.rs` | 332 | 182 | -150 | Descompresión `<= 325` L separando constructores |
| `src/application/ablation_vault_events_ops.rs` *(nuevo)* | 0 | 156 | +156 | `impl VaultEventRecord` (constructores de eventos) |
| `src/application/ablation_vault_summary.rs` | 330 | 259 | -71 | Descompresión `<= 325` L vía `pub use ablation_vault_accums::*` |

### 1.3 Cambios en `tests/*.rs`

- **Suite nueva**: [`tests/v43_clean1_rust_hygiene_and_o1_tests.rs`](../tests/v43_clean1_rust_hygiene_and_o1_tests.rs) (`738` L, `3` pruebas deterministas, `#![forbid(unsafe_code)]`, `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]`).
- **Normalización de nombres obsoletos (`11` funciones `fn` renombradas, `0` aserciones alteradas)**:
  - `tests/hyper1200_v1v2_parity.rs`: `arm_policy_matrix_10_arms_hyper1200_parity` -> `arm_policy_matrix_14_arms_hyper1200_parity`
  - `tests/v421_forensic_antiliq_tests.rs`: `e2e_44_portfolios_strategy_invariance_and_accounting_parity` -> `e2e_56_portfolios_strategy_invariance_and_accounting_parity`
  - `tests/v43_chassis_telemetry_tests.rs`: `test_strategy_invariance_11x4_zero_drift_exact_parity` -> `test_strategy_invariance_14x4_zero_drift_exact_parity`
  - `tests/v43_c_matrix_and_bg_sensors_tests.rs`: `point3_bg01_tier100_all_10_arms_under_no_post_close_and_zero_other_tiers` -> `point3_bg01_tier100_all_14_arms_under_no_post_close_and_zero_other_tiers`
  - `tests/v43_d_target_v3_v4_and_exp05_tests.rs`: `test_5_bg01_10_arms_tier100_and_strict_size_of_invariants` -> `test_5_bg01_14_arms_tier100_and_strict_size_of_invariants`
  - `tests/v43_g_target01_and_manual_reserve_tests.rs`: `test_2_target01_pure_ref_defenses_010_007_taker_gate_no_vault_0pos_noloop` -> `test_2_target01_pure_ref_defenses_010_007_taker_gate_net50_50_0pos_noloop`
  - `tests/v13_prompt3_m4_18coins_tests.rs`: `full_25_portfolios_5_isolated_vaults_zero_drift` -> `full_56_portfolios_14_isolated_vaults_zero_drift`
  - `tests/v41_b_cycle_engine_tests.rs`: `test_uniform_tier_naming_24_portfolios_e2e_zero_drift` -> `test_uniform_tier_naming_56_portfolios_e2e_zero_drift`
  - `tests/v42_chassis_forensic_tests.rs`: `test_full_e2e_v43_chassis_6_arms_24_portfolios_zero_drift` -> `test_full_e2e_v43_chassis_14_arms_56_portfolios_zero_drift`
  - `tests/v42_fortress_v3_tests.rs`: `test_full_e2e_6_arms_24_portfolios_zero_drift` -> `test_full_e2e_14_arms_56_portfolios_zero_drift`
  - `tests/v4_cycle_flush_tests.rs`: `full_6_arms_6_vaults_24_portfolios_24_symbols_e2e` -> `full_14_arms_14_vaults_56_portfolios_24_symbols_e2e`

---

## 2. Tabla Forense de Hallazgos, Correcciones e Invariantes

| Hallazgo | Archivo:Linea | Correccion aplicada | Invariante preservado |
|---|---|---|---|
| Descarte silencioso de borrado I/O en cola manual | `ablation_manual_cmd.rs:38,80`; `ablation_manual_parse.rs` | Añadidos `io_cleanup_errors`, `list_cmd_files` y `remove_cmd_file` ignorando solo `NotFound` y reportando a `stderr` | Cola atómica `v4_manual_cmds/` y cero panics |
| Descarte silencioso de `.tmp` y fuga potencial en error de escritura | `ablation_io.rs:82`; `ablation_live_matrix.rs:204,213` | Helper `cleanup_tmp_file` + limpieza tras `drop(f)` en fallo de escritura/rename; `cleanup_errors` en `LiveMatrixWriter` | Escritura atómica `.tmp -> rename` |
| `let _ = write!(lm.run_id_buf, ...)` residual en formato | `ablation_live_matrix.rs:292` *(nuevo)* | Propagación tipada `write!(...).map_err(\|e\| DE::Io(...))?` (`0` `let _ =` en todo `src/`) | Esquema JSON `run_id` idéntico |
| `22` descartes `let _ =` benignos (`usize`, `u64`, `bool`, `Option`) | `ablation_cycle_flush.rs:42,43,63,320`; `ablation_dir_drift.rs:195,214`; `ablation_hooks.rs:89,150,152,207`; `ablation_policy_ops.rs:57,197`; `ablation_pruning.rs:86,142`; `ablation_pruning_ops.rs:80,81,116`; `ablation_storm_shield.rs:145`; `ablation_target_cycle.rs:150,151,176,177` | Eliminación de `let _ =` llamando directamente al método/función | Efectos sobre FIFO, tracker y señales intactos |
| Clones y reasignaciones de `Vec<[i64; 2]>` / `Fills` por tick | `ablation_fifo.rs:47,52,64`; `ablation_runner.rs:46`; `ablation_runner_step.rs:181` | `get_mut` en `books` con `clear()+extend_from_slice`; `on_book_into`/`on_trade_into` reutilizando `AblationRunner.fills_buf` | Paridad exacta L1/L5 FIFO y RTT dual-clock |
| `.clone()` de `symbol` por tick en lookup de mapas | `ablation_forensics_helpers.rs:126,142`; `ablation_signals.rs:257` | `get_mut` previo en `books`/`bin_spread` y `contains_key`+`get_mut` en `SignalEngine::on_event` | `0` allocs tras warmup de 24 símbolos |
| Alloc `Vec<String>` + `.entry(sym.clone())` en cada tick de poda | `ablation_pruning.rs:32,82` | Iteración directa `&ctx.ledger.positions` y lectura `Copy` `st_val`; `entry` solo en ramas de disparo | Precedencia L2A/L0/L1/L2B intacta |
| Alloc `Vec<RedEntry>` y `resting_for_symbol` por tick | `ablation_cycle_flush.rs:132,262`; `ablation_hooks.rs:202,219` | `scan_reds` sin allocs (`collect_reds` solo en `StartTakerExec`); `resting_orders().filter(...)` | Baby Immunity `<30m` y cálculo `L_mat` exactos |
| `OpenPosition::clone()` y paso por valor (`needless_pass_by_value`) | `ablation_ledger.rs:103,170,235` | `close_position(&OpenPosition)` por préstamo y extracción `Copy` en `apply_exit_fill` | Conservación `i128 E8` (`drift_e8 == 0`) |
| Reallocación `Vec<u8>`/`Vec<Portfolio>`/`String` a `1 Hz` en `/dev/shm` | `ablation_live_matrix.rs:62,199,238,273` | `LiveMatrixSnapshot<'a>` y reuso de `tmp_path`, `json_buf`, `portfolios_buf`, `run_id_buf` | Bytes JSON `live_matrix.json` idénticos |
| Auditoría O(1) RAM en modo continuo (`--max-secs 0`, 30–60d) | `ablation_manual_state.rs:84`; `ablation_metrics.rs:26,60`; `ablation_markout_queue.rs:64`; `ablation_post_close.rs:112`; `ablation_bg01_tracker.rs:14`; `ablation_flight_recorder.rs:84` | `ManualCmdDedupRing` ya era anillo fijo `#[repr(C)]` `2088 B` (`256` claves) -> preservado intacto (aserciones `size_of`); restantes rings/boxes acotados (`4096`/`2048`/`8192+shrink`/fijos) verificados | Sin crecimiento lineal de RAM en `--max-secs 0` |
| Guardas `f64` contra `NaN`/`Inf`/división por cero | `types.rs:208`; `fees.rs:126`; `ablation_hawkes.rs:48`; `ablation_hooks.rs:197`; `ablation_metrics.rs:54,110,139`; `ablation_metrics_diffs.rs:104`; `ablation_telemetry_views.rs:40,52` | Guardas explícitas `is_finite()`, `> 0.0` y `saturating_sub` antes de dividir/castear | Cero propagación `NaN`/`Inf`; `25` diffs = `100` tuplas |
| Visibilidad `pub` excesiva en dominio no usada por `tests/` | `ablation_signals.rs`; `ablation_signals_bg05.rs:68`; `fees.rs:7,11`; `cycle_flush_types.rs:5-10`; `m2_steroids_core.rs:99..156`; `universes.rs:75` | Rebajados a `pub(crate)` (`on_bybit_*`, `ofi_10s_at`, `last_basis_bps`, `hawkes_rho_at`, `resolve_book_l5_e8`, `FEE_*`, `NS_PER_*`, `THETA_V2_START_BPS`, `for_arm`, `*_cycle`, `is_symbol_allowed`) | API pública de `tests/` y binario `100%` intacta |
| Lints débiles en crate root y `stats.rs` `#[allow]` | `src/lib.rs:1-12`; `src/main.rs:1-12`; `src/domain/stats.rs:6` | `#![forbid(unsafe_code)]` y `#![deny(unused_must_use, clippy::{unwrap_used,expect_used,panic,todo,unimplemented,dbg_macro,redundant_clone,inefficient_to_string})]`; mantenido `approx_constant` en `stats.rs` exigido por Clippy 1.99 (`EULER_GAMMA`); `needless_pass_by_value` omitido por 3 falsos positivos en tuplas `&mut` tras corregir `ablation_ledger.rs` | `0` nuevos `#[allow(...)]`; `0` `allow(dead_code)` |

---

## 3. Verificación `#[repr(C)]`, Paridad `i128 E8` y Aislamiento Estricto

- **Contratos `#[repr(C)]` verificados en compilación y ejecución (`v43_clean1_rust_hygiene_and_o1_tests`)**:
  - `ManualReserveState == 64 B`, `ManualCycleState == 128 B`, `ManualCooldownTable == 1024 B`, `ManualCmdDedupRing == 2088 B`, `Bg01Slot == 128 B`, `[Bg01ArmTray; 14] <= 286_720 B`, `TargetCycleState == 128 B`, `FlightSample1s == 72 B`, `TradeTrajectory5 <= 64 B`, `DirDriftSymbolState == 5_824 B`, `EntryMicroSnap == 32 B`, `ExitMicroSnap == 48 B`.
- **Matriz e Invariantes Matemáticos**: `14 x 4 = 56` portafolios en orden canónico `M3 -> M5 -> M4`, `24` símbolos, `M_CUM_REF = 342`, `t_crit = 4.1793`, `25` diferenciales causales = `100` tuplas, y `global_max_abs_drift_e8 == 0` en todas las pruebas Rust y Certificador E2E.
- **Aislamiento de archivos protegidos**:
  - `CARGO_DIFF_BYTES = 0` (`Cargo.toml` y `Cargo.lock`: `3` deps, `0` dev-deps)
  - `SCRIPTS_DIFF_BYTES = 0`, `DEPLOY_DIFF_BYTES = 0`, `DATA_LOCAL_DIFF_BYTES = 0`, `RESEARCH_DIFF_BYTES = 0`

---

## 4. Resumen de Compuertas (Gates 1, 2 y 3)

- **Gate 1 (Rust completo + Docs + Release)**: `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --all-targets` (`158/158` PASS en `26` suites + `0` unitarios `lib`/`bin`), `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps`, `cargo build --release --bin vortex-alfa` -> **PASS (`exit 0`)**.
- **Gate 2 (Paridad Python/Web/TG/Certificador sin tocar `scripts/`)**: `vortex_alfa4_telegram.py --self-test` (`13` alertas PASS), `scripts/tools` (`56/56` OK, `tracemalloc <= 5.609 MiB`), `scripts/web_observatory` (`12/12` OK, `tracemalloc = 2.960 MiB < 25 MiB`), `certify_v4_e2e.py --offline-only` (`CERT A` + `CERT C Chaos 1..4` PASS, `tracemalloc <= 2.133 MiB`, `drift_e8 = 0`) -> **PASS (`exit 0`)**.
- **Gate 3 (4 Leyes D + Higiene)**: `TOTAL_SRC_RS = 91`, `MAX_SRC_LINES = 325 <= 325`, `FILES_OVER_350 = 0`, `FORBIDDEN_SRC_HITS = 0`, `REMAINING_LET_UNDERSCORE_SRC = 0`, `BOM = 0`, `CRLF = 0`, `PYCACHE = 0`, `0` `git commit` / `0` `git push` -> **PASS**.

---

## 5. Deuda Residual Diferida Intencionalmente a Ola 2 (`4.3-CLEAN-2`)

1. Limpieza, tipado, observabilidad y descomposición de la capa Python operativa: `scripts/live_feeder_bybit.py`, `scripts/vortex_alfa4_telegram.py`, `scripts/vortex_paper_ablation_web.py`, `scripts/web_observatory/*.py` y `scripts/tools/*.py`.
2. Auditoría de scripts de despliegue bajo `deploy/v4/` (`install_v4_tokio.sh`, `run_v4_*.sh`, unidades `systemd`).
3. Actualización integral del cuerpo descriptivo de [`DOCS/INDEX.md`](./INDEX.md) (actualizado en esta ola únicamente con +1 fila en el registro activo por contrato estricto de alcance).
