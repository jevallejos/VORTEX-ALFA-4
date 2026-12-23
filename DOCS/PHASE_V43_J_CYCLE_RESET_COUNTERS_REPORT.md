# PHASE 4.3-J: Reset Forense de Contadores de Ciclo (`cycle_*`) en los 4 Motores y Vista por Ciclo en `/matrix`

| Field | Value |
| --- | --- |
| **System / Phase** | `VORTEX-ALFA-4.3` — Phase `4.3-J` |
| **Repository / Branch / Base Commit** | `D:\Desarrollo\VORTEX-ALFA-4` \| `main` (post-`4.3-I`) \| `b84f03b` |
| **Execution Mode** | `LOCAL-ONLY / ZERO-DEPLOY` (`CARGO_TOML_DIFF_BYTES=0`, `CARGO_LOCK_DIFF_BYTES=0`, `FEEDER_DIFF_BYTES=0`, `DEPLOY_DIFF_BYTES=0`, `DATA_LOCAL_DIFF_BYTES=0`, `RESEARCH_DIFF_BYTES=0`; `0` `git commit`, `0` `git push`) |
| **Matrix & Statistical Invariants** | `16 x 4 = 64` portafolios (`3` Ref intactos + `13` brazos con ciclos), `M_CUM_REF = 344`, `t_crit = 4.1806`, `29` diferenciales causales (`116` tuplas), `global_max_abs_drift_e8 == 0` |
| **Manual Fondo 1/5 Invariant** | `manual_reserve_e8` y `manual_win_mod5` preservados intactos tras cada cierre de ciclo en `M3Manual`, `M5Manual` y `M4Manual` |
| **Fixed Layout & Zero-Alloc Core** | `#[repr(C)] CycleBaselineCounters` (`size_of == 64 B <= 64 B`) en `src/application/ablation_cycle_counters.rs` (`131 L <= 140 L`); `10` campos aditivos `#[serde(default)]` `cycle_*` en `latest_state.json` y `live_matrix.json` (`0` allocs extra) |
| **4 Leyes D & Web Compliance** | `93` `src/**/*.rs` (`18,296` L, `MAX_SRC_LINES = 335 <= 350` en `ablation_cycle_flush.rs`, `FILES_OVER_350 = 0`, `REMAINING_LET_UNDERSCORE_SRC = 0`, `FORBIDDEN_SRC_HITS = 0`); `40` `scripts/web_observatory/*.py` (`10,080` L, `MAX_WEB_PY_LINES = 392 <= 400` en `ui_common_js.py`, `WEB_OVER_400 = 0`, `vortex_paper_ablation_web.py = 390 L <= 400`, `BARE_EXCEPT_HITS = 0`); UTF-8 no-BOM, LF, `PYCACHE = 0` |

---

## 1. Resumen Ejecutivo y Diagnostico Raiz

En `VORTEX-ALFA-4.3` (post-`4.3-I`), al cerrarse un ciclo de cosecha en cualquiera de los `13` brazos con ciclos, el barrido `NET_50_50` transferia correctamente beneficios a `vault_locked_e8` y actualizaba `cycles_completed`, pero la telemetria emitida en `latest_state.json` / `live_matrix.json` solo reflejaba acumulados globales de toda la corrida. En consecuencia, las tarjetas de `/matrix` mantenian los acumulados historicos de `%`, `Neto`, `uPnL/Net`, `T (WR%)`, `Liq`, `A2.4` y `DD` tras iniciar un nuevo ciclo, y el motor `CycleV2` emitia `cycle_start_w_op_e8 = 0` hardcodeado.

**Phase 4.3-J** resuelve este vacio de punta a punta sin alterar ninguna regla de trading, conservando intacta la contabilidad exacta `i128 E8` (`global_max_abs_drift_e8 == 0`) y los acumulados historicos:

1. **Auditoria y correccion en los `4` motores de cierre de ciclo (`13` brazos con ciclos + `3` Ref intactos)**: `CycleV2`, `TargetV3/V4/Target01`, Boton Manual (`ManualCycleFlush`) y Auto-Stepper Manual (`SetManualTarget` `0..=590` bps).
2. **Nuevo modulo puro zero-alloc `src/application/ablation_cycle_counters.rs` (`131` L)**: instantanea de linea base `CycleBaselineCounters` (`#[repr(C)]`, `64 B`) y vista derivada `CycleCurrentView` con `10` campos aditivos `#[serde(default)]` `cycle_*` publicados en paridad entre `latest_state.json` y `live_matrix.json`.
3. **Propagacion `is not None` en Web Observatory y retrocompatibilidad V4.1/V4.2.1**: paridad `ram_1hz` y `vault_fallback` sin colapsar ceros legitimos post-reset (`0` / `0.0`) ni romper bovedas historicas.
4. **Vista por ciclo en `/matrix` para los `13` brazos con ciclos**: reinicio visual limpio a `0` al cerrar ciclo con tooltip `title` mostrando `Total corrida`, preservando intactos los acumulados de patrimonio (`Vault`/`VL+F1/5`, `OpW`, `e_total_mtm_usd`, `Cyc N`, `F1/5`), los `3` brazos `Ref`, `/` y `/legacy`.

---

## 2. Auditoria y Correcciones en los 4 Motores de Ciclo (`13` Brazos + `3` Ref)

| Motor de Ciclo | Brazos Cubiertos (`16` total) | Defecto Auditado / Requisito | Correccion Implementada en `4.3-J` |
| --- | --- | --- | --- |
| **1. `CycleV2`** (`CycleFlushV2`) | `M3CycleV2`, `M5HeavyCycleV2`, `M4FortressV3` (`3`) | `CycleFlushState::telemetry` y `finish_cycle_settlement` emitian `cycle_start_w_op_e8: 0` (y `realizable_equity_e8: 0`) hardcodeados; faltaba snapshot de contadores al cerrar ciclo | `src/domain/cycle_flush.rs` (`231` L): nuevo campo `#[serde(default)] cycle_start_w_op_e8`, constructor `with_w0(w0_e8)`, actualizacion post-barrido a `w0_e8.max(w_op_post_sweep)` y emision en `telemetry()`. `src/application/ablation_cycle_flush.rs` (`335` L): `CycleFlushController::new_with_w0`, calculo exacto de `realizable_equity_e8` (`wallet_e8 + unrealized_mtm_e8`) y `cycle_start_w_op_e8` en `finish_cycle_settlement()`. `src/application/ablation_policy_ops.rs` (`294` L): `ArmRuntime::run_cycle_flush` llama a `on_cycle_closed_counters()` al completar `CycleFlushV2` |
| **2. `TargetV3 / V4 / Target01`** (`TargetMtmAll`) | `M3TargetV3`, `M3Target01`, `M5HeavyTargetV3`, `M5HeavyTarget01`, `M4TargetV3`, `M4TargetV4`, `M4Target01` (`7`) | Tras completar los cierres taker y el barrido `NET_50_50`, los contadores de ciclo debian reiniciarse a `0` sin perturbar la guardia anti-bucle | `src/application/ablation_policy.rs` (`331` L): `ArmRuntime::run_target_cycle` invoca `self.on_cycle_closed_counters()?` inmediatamente cuando `TargetCycleController::step` retorna `Ok(Some(_))`, reseteando todos los `cycle_*` a `0` con anti-bucle intacto |
| **3. Boton Manual** (`ManualCycleFlush`) | `M3Manual`, `M5Manual`, `M4Manual` (`3`) | Al ejecutar flush manual debian reiniciarse los contadores del ciclo, sincronizarse `target_cycle` y refrescarse ambos JSON en el mismo tick, preservando `F1/5` | `src/application/ablation_manual_cmd.rs` (`312` L): `exec_manual_cycle_flush` llama `arm.on_cycle_closed_counters()?` estrictamente tras `Ok` del flush/barrido, reconstruye `arm.target_cycle` via `sync_manual_to_target` cuando `manual_auto_target_bps > 0`, conserva `manual_reserve_e8` / `manual_win_mod5` y dispara flush inmediato de `latest_state.json` y `live_matrix.json` en el mismo tick |
| **4. Auto-Stepper Manual** (`SetManualTarget` `0..=590` bps) | `M3Manual`, `M5Manual`, `M4Manual` (`3`) | Sincronizacion bidireccional `TargetCycleController <-> ManualCycleController`: al activar stepper faltaba inicializar `last_realizable_e8` en base `w_base`, y al desactivar (`SetManualTarget(0)`) a mitad de ciclo `sync_target_to_manual` sobreescribia `mc.state.cycle_realized_net_e8` con `s.cycle_op_gain_e8` (filtrando uPnL abierto al neto realizado) | `src/application/ablation_operator_ctrl.rs` (`292` L): `sync_manual_to_target` fija `tc.state.last_realizable_e8 = st.w0_e8.max(st.cycle_start_w_op_e8)`; `sync_target_to_manual` condiciona la actualizacion de `mc.state.cycle_realized_net_e8 = s.cycle_op_gain_e8` estrictamente a `flushed` (`cycles_completed != mc.state.cycles_completed \|\| last_flush_ts_ns > mc.state.last_flush_ts_ns`), evitando fugas de uPnL en `SetManualTarget(0)` y garantizando reset limpio a `0` tras flush automatico |
| **Referencia (`Ref`)** | `M3Ref`, `M5HeavyRef`, `M4Ref` (`3`) | Inmutabilidad historica absoluta | `is_cycle_arm() == false`: sin baseline de ciclo, `cycle_start_w_op_e8 = w0_e8`, `cycle_mtm_pct = hist_mtm_pct_w0` y contadores `cycle_*` iguales al acumulado historico total |

---

## 3. Nucleo Zero-Alloc `ablation_cycle_counters.rs` y Contrato de 10 Campos `cycle_*`

### 3.1 Layout Fijo `#[repr(C)]` y Formulas Exactas (`src/application/ablation_cycle_counters.rs`, `131` L)

- **`CycleBaselineCounters` (`#[repr(C)]`, `size_of == 64 B <= 64 B`)**: verificado por asercion en compilacion (`const _: () = assert!(std::mem::size_of::<CycleBaselineCounters>() <= 64)`), almacena los seis marcadores base capturados en cada cierre de ciclo (`base_realized_net_e8: i128`, `base_trades_closed: u64`, `base_wins: u64`, `base_liquidations: u64`, `base_a24_vetoes: u64`, `base_dd_vetoes: u64`, `_pad: u64`).
- **`CycleTotalsSnapshot::from_ledger(&PortfolioLedger)`**: captura los acumulados monotonicos del ledger (`trades_closed`, `wins`, `liquidations_count`, `veto_breakdown.storm_shield`, `veto_breakdown.dir_drift`, `realized_net_e8()`).
- **Funciones puras zero-alloc `on_cycle_closed` y `compute_view`**:
  - Base operativa del ciclo: $W_{\text{base}} = \max(W_0,\ \text{cycle\_start\_w\_op\_e8})$ en los `13` brazos con ciclos (`W_0` en los `3` brazos `Ref`).
  - Retorno MTM del ciclo activo (con guarda `is_finite()`):
    $$\text{cycle\_mtm\_pct} = \frac{(\text{op\_wallet\_e8} + \text{upnl\_e8}) - W_{\text{base}}}{W_{\text{base}}} \times 100.0$$
  - **Deficit honesto**: cuando `op_wallet_e8 < w0_e8` (p. ej. tras drawdown o liquidacion parcial), $W_{\text{base}} \ge W_0$ evita enmascarar el deficit como `0.00%` y reporta el porcentaje negativo real frente a `W_0`.
  - **Deltas saturantes y win-rate**: `cycle_trades_closed`, `wins` (acotado con `.min(trades)`), `cycle_liquidations`, `cycle_a24_vetoes`, `cycle_dd_vetoes` y `cycle_realized_net_e8` usan aritmetica `saturating_sub`; cuando `cycle_trades_closed == 0`, `cycle_win_rate_pct == 0.0`.
  - **Integracion sin asignaciones**: `ArmRuntime::snapshot` (`ablation_policy_ops.rs` `294` L) alimenta `build_arm_snap_cf` (`ablation_metrics.rs` `256` L) y `LiveMatrixPortfolio` (`ablation_live_matrix_pos.rs` `175` L) directamente por copia de `CycleCurrentView` (`Copy`, `0` allocs en heap).

### 3.2 Contrato Aditivo (`10` Campos `#[serde(default)]`) en `latest_state.json` y `live_matrix.json`

Expuestos con nombres identicos en `ArmMetricsSnapshot` (`src/domain/signals/ablation_types.rs`, `263` L) y `LiveMatrixPortfolio` (`src/application/ablation_live_matrix_pos.rs`, `175` L):

| # | Campo JSON (`#[serde(default)]`) | Tipo Rust | Semantica (`13` brazos con ciclos) | Semantica (`3` brazos `Ref`) |
| ---: | --- | --- | --- | --- |
| 1 | `cycle_start_w_op_e8` | `i128` | Base operativa `max(w0_e8, cycle_start_w_op_e8)` al abrir el ciclo activo | `w0_e8` |
| 2 | `cycle_start_w_op_usd` | `f64` | `cycle_start_w_op_e8 / 1e8` (finito) | `w0_usd` |
| 3 | `cycle_realized_net_e8` | `i128` | Neto realizado en el ciclo activo (`0` justo tras cerrar ciclo) | `realized_net_e8` historico |
| 4 | `cycle_realized_net_usd` | `f64` | `cycle_realized_net_e8 / 1e8` (`0.0` justo tras cerrar ciclo) | `realized_net_usd` historico |
| 5 | `cycle_mtm_pct` | `f64` | `((op_wallet_e8 + upnl_e8 - w_base) / w_base) * 100.0` (`0.0` sin deficit/uPnL post-cierre) | `e_mtm_pct_w0` historico |
| 6 | `cycle_trades_closed` | `u64` | Trades cerrados en el ciclo activo (`0` tras cierre) | `trades_closed` historico |
| 7 | `cycle_win_rate_pct` | `f64` | Win rate `[0..100]` del ciclo activo (`0.0` si `cycle_trades_closed == 0`) | `win_rate_pct` historico |
| 8 | `cycle_liquidations` | `u64` | Liquidaciones ocurridas en el ciclo activo (`0` tras cierre) | `liquidations_count` historico |
| 9 | `cycle_a24_vetoes` | `u64` | Vetos `StormShield A2.4` en el ciclo activo (`0` tras cierre) | `storm_shield` historico |
| 10 | `cycle_dd_vetoes` | `u64` | Vetos `EXP_05 DirDrift` en el ciclo activo (`0` tras cierre) | `dir_drift` historico |

---

## 4. Python Web Observatory, Retrocompatibilidad V4.1/V4.2.1 y UI `/matrix`

### 4.1 Propagacion `is not None` y Compatibilidad Historica
- **`scripts/web_observatory/live_matrix_reader.py` (`259` L)**, **`vault_builders.py` (`302` L)** y **`status_enricher.py` (`223` L)**:
  - Propagan los `10` campos `cycle_*` usando chequeos explicitos `is not None` (nunca `or` sobre valores numericos) en `ram_1hz` y `vault_fallback`, de modo que `0` / `0.0` post-reset nunca colapsan a acumulados globales.
  - **Retrocompatibilidad V4.1 / V4.2.1**: si una boveda historica carece de campos `cycle_*`, el lector degrada de forma deterministica a los totales de corrida (`realized_net_e8`, `mtm_pct`, `trades_closed`, `win_rate_pct`, `liquidations`, `storm_shield`, `dir_drift`); si un `CycleV2` antiguo trae `cycle_start_w_op_e8 == 0`, se normaliza a `max(w0_e8, w_op_e8)` (`> 0`).

### 4.2 Normalizacion JS y Render por Ciclo en `/matrix`
- **`scripts/web_observatory/ui_common_js.py` (`392 L <= 400 L`)**: `upnlVsNetInfo(p, netOverride)` acepta el neto del ciclo activo para calcular `uPnL/Net` en brazos con ciclos sin afectar a los demas consumidores; `normPort(p)` normaliza los `10` campos `cycle_*` con operadores nullish (`??` / `!= null`).
- **`scripts/web_observatory/ui_matrix.py` (`289` L)**:

| Ambito Visual | Metricas Reiniciadas por Ciclo (`0` al cerrar ciclo) | Metricas Preservadas Acumuladas | Hover `title` / Nota Forense |
| --- | --- | --- | --- |
| **`/matrix` — `13` Brazos con Ciclos** (`CycleV2`, `TargetV3/V4/01`, `M3/M5/M4Manual`) | `%` (`0.00%`), `Neto` (`$0.00`), `uPnL/Net` (`0.0%`), `T` (`0 (0%)`), `Liq` (`0`), `A2.4` (`0`), `DD` (`0`) | `Vault` / `VL+F1/5`, `OpW`, `e_total_mtm_usd`, `Cyc N`, `F1/5`, `Slots` | Cada metrica reiniciada expone tooltip `title` con `Total corrida` (p. ej. `Total corrida: ...`, `Neto total corrida: ...`) |
| **`/matrix` — `3` Brazos `Ref`** (`M3Ref`, `M5HeavyRef`, `M4Ref`) | Ninguna | **100% acumulado historico** | Sin prefijo ni fuga de `Total corrida` |
| **Observatorio `/` y `/legacy`** | Ninguna | **100% acumulado historico** | Sin cambios de comportamiento en paneles historicos, graficos ni tabla de trades |

---

## 5. Inventario de Cambios y Evidencia de Verificacion (Gates — PASS)

### 5.1 Archivos Tocados en `4.3-J` (Strict Disjoint Scope)
- **Rust nuevo (`src/`, `1`)**: `src/application/ablation_cycle_counters.rs` (`131` L).
- **Rust modificados (`src/`, `10`)**: `src/application/mod.rs` (`51`), `src/domain/cycle_flush.rs` (`231`), `src/domain/signals/ablation_types.rs` (`263`), `src/application/ablation_cycle_flush.rs` (`335`), `src/application/ablation_policy.rs` (`331`), `src/application/ablation_policy_ops.rs` (`294`), `src/application/ablation_manual_cmd.rs` (`312`), `src/application/ablation_operator_ctrl.rs` (`292`), `src/application/ablation_metrics.rs` (`256`), `src/application/ablation_live_matrix_pos.rs` (`175`).
- **Suite Rust nueva (`tests/`, `1`)**: `tests/v43_j_cycle_reset_counters_tests.rs` (`1,237` L, `4` tests E2E: `test_manual_cycle_flush_resets_cycle_counters_preserves_totals_and_f15`, `test_auto_stepper_bidirectional_sync_and_cycle2_manual_flush`, `test_target_v3_v4_and_target01_cycle_reset_and_anti_loop`, `test_cycle_v2_tracks_w_base_nonzero_resets_counters_and_ref_intact`).
- **Web Observatory modificados (`scripts/web_observatory/`, `5`)**: `live_matrix_reader.py` (`259`), `vault_builders.py` (`302`), `status_enricher.py` (`223`), `ui_common_js.py` (`392`), `ui_matrix.py` (`289`).
- **Suite Web nueva (`scripts/web_observatory/`, `1`)**: `test_v4_phase43j.py` (`227 L <= 240 L`, `4` tests incl. ejecucion real en Node.js sobre los `16` brazos).
- **Documentacion (`DOCS/`, `2`)**: `DOCS/PHASE_V43_J_CYCLE_RESET_COUNTERS_REPORT.md` (nuevo) y `DOCS/INDEX.md` (actualizado).

### 5.2 Matriz de Gates Verificados

| Gate / Dimension | Estado | Evidencia Cuantitativa Verificada |
| --- | --- | --- |
| **Rust `src/**/*.rs` (4 Leyes D)** | **PASS** | `93` archivos, `18,296` L, `MAX_SRC_LINES = 335 <= 350` (`ablation_cycle_flush.rs`), `FILES_OVER_350 = 0`, `REMAINING_LET_UNDERSCORE_SRC = 0`, `FORBIDDEN_SRC_HITS = 0`, `CycleBaselineCounters == 64 B` |
| **Rust Build, Lint & Doc** | **PASS** | `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps`, `cargo build --release --bin vortex-alfa` |
| **Rust Test Suite (`cargo test --all-targets`)** | **PASS** | `168/168` PASS en `30` binarios (`28` suites integracion `37,920` L + `2` unitarios; `+4` en `tests/v43_j_cycle_reset_counters_tests.rs` `1,237` L), `global_max_abs_drift_e8 == 0` |
| **Python Web Observatory (`scripts/web_observatory/*.py`)** | **PASS** | `40` archivos, `10,080` L, `MAX_WEB_PY_LINES = 392 <= 400` (`ui_common_js.py`), `WEB_OVER_400 = 0`, `vortex_paper_ablation_web.py = 390 L <= 400`, `BARE_EXCEPT_HITS = 0` |
| **Web Observatory Unit Suite** | **PASS** | `24/24` PASS (`+4` en `test_v4_phase43j.py` `227 L <= 240 L`: paridad `ram_1hz`/`vault_fallback`, retrocompat V4.1/V4.2.1, runtime Node.js en los `16` brazos, AST/encoding/`tracemalloc < 25 MiB`) |
| **Tools & Telegram Suites** | **PASS** | `scripts/tools` `56/56` PASS; `scripts/vortex_alfa4_telegram.py --self-test` PASS (`13` alertas `Tier200`, `8` activos / `8` silenciados) |
| **Certificador Offline (`certify_v4_e2e.py --offline-only`)** | **PASS** | `CERT A PASS` + `CERT C PASS`; picos `tracemalloc`: `2.615` / `2.039` / `3.376` / `18.573 MiB < 25 MiB`; `PYCACHE = 0`, `0` tokens prohibidos, `100%` UTF-8 no-BOM + LF |
| **Proteccion Local-Only / Zero-Deploy** | **PASS** | `CARGO_TOML_DIFF_BYTES=0`, `CARGO_LOCK_DIFF_BYTES=0`, `FEEDER_DIFF_BYTES=0`, `DEPLOY_DIFF_BYTES=0`, `DATA_LOCAL_DIFF_BYTES=0`, `RESEARCH_DIFF_BYTES=0`; `0` `git commit`, `0` `git push` |
