# PHASE 4.3.1: Telemetria Quirurgica TIER-1 y 10 Bugfixes P0 (`BUG-01..10`)

| Field | Value |
| --- | --- |
| **System / Phase** | `VORTEX-ALFA-4.3.1` — Surgical TIER-1 Telemetry & P0 Bugfixes (`BUG-01..10` + `7` TIER-1 Sensors; Zero TIER-2) |
| **Repo / Branch / Base Commit** | `D:\Desarrollo\VORTEX-ALFA-4` \| `main` (post-`4.3-J` + `R1` + Audit `4.3.1`) \| `159cef7` |
| **Frozen Spec Source** | [`DOCS/AUDIT_V431_VAULT_TELEMETRY_GAPS_PROPOSAL.md`](./AUDIT_V431_VAULT_TELEMETRY_GAPS_PROPOSAL.md) |
| **Execution Mode** | `LOCAL-ONLY / ZERO-DEPLOY` (`0 B` diff en `Cargo.*`, `deploy/v4/**`, `data_local/**`, `scripts/research/**`, `scripts/vortex_alfa4_telegram.py`; `0` `git commit`, `0` `git push`) |
| **Strategy & Math Invariants** | `K = 0` strict strategy invariance (`0` cambios en senales, ejecucion FIFO, trigger `e_realizable >= target_e8`, `NET_50_50`, ni `ablation_policy.rs`), `16 x 4 = 64` portafolios, `M_CUM_REF = 344` (`t_crit = 4.1806`), `global_max_abs_drift_e8 == 0` |
| **Fixed Layouts & Budgets** | `Bg01Slot = 144 B <= 160 B` (`[Bg01ArmTray; 16] = 295,168 B <= 327,680 B`), `PostAbort15sSlot = 64 B == 64 B` (`PostAbort15sTracker = 3,072 B`), `TradeTrajectory5 = 72 B <= 72 B`, `MarketBar1mSlot = 256 B <= 256 B`; RAM TIER-1 `+45,824 B` (`+44.75 KiB`); disco `<= +25.38 MiB/168h <= +30.00 MiB/168h` (minus `~12.5 MiB/168h` por `BUG-07`); `0` sockets/topics WS nuevos, `0` allocs hot-path |
| **4 Leyes D & Web Compliance** | `94` `src/**/*.rs` (`18,808` L, `MAX_SRC_LINES = 340 <= 350` en `ablation_vault.rs`, `ablation_post_abort.rs = 179 <= 180 L`, `FILES_OVER_350 = 0`, `REMAINING_LET_UNDERSCORE_SRC = 0`, `FORBIDDEN_SRC_HITS = 0`, `3` Cargo deps / `0` dev-deps); `41` `scripts/web_observatory/*.py` (`10,301` L, `42` incl. `vortex_paper_ablation_web.py`, `MAX_WEB_PY_LINES = 392 <= 400` en `ui_common_js.py`, `test_v431_telemetry.py = 221 <= 240 L`, `WEB_OVER_400 = 0`, `0` bare `except:`, `0` CDNs, `0` `__pycache__`); `0` BOM, `0` CRLF |
| **Operational Readiness** | Certificado para corrida continua no-touch `>= 7-14 dias` (`168h-336h`) en `sniper-tokio-4` (`t3.small`) |

---

## 1. Resumen Ejecutivo y Alcance Congelado (`K = 0`, Zero TIER-2)

A partir de la auditoria forense read-only sobre el baul vivo `V4.3-J` (`17.05h`, [`AUDIT_V431_VAULT_TELEMETRY_GAPS_PROPOSAL.md`](./AUDIT_V431_VAULT_TELEMETRY_GAPS_PROPOSAL.md)), **`VORTEX-ALFA-4.3.1`** implementa exclusivamente:
1. **`10` correcciones P0 de telemetria silenciosa (`BUG-01..10`)**: reparan joins de `trade_id`, espera de cola en `BG-06`/Web, desglose contable de flushes `TargetMtmAll`/`Manual`/`CycleFlushV2`, paridad MID/BBO, sobreescritura de `tp_placed_ts_ns`, sesgo no-Tier100 en `queue_abort`, guarda `BC-01`, `FlightRecorder` y guarda post-`+20` en `stop10_hit`.
2. **`7` sensores `TIER-1` irrecuperables offline (`BG-01B`, `PA-01`, `PA-02`, `BZ-01`, `BZ-02`, `RC-01`, `BV-07-OI`)** para habilitar las lineas `V4.4 R1..R5` sin bloat (`+44.75 KiB` RAM, `<= +25.38 MiB/168h <= +30.00 MiB/168h`, `0` sockets/topics WS nuevos, `0` allocs hot-path).
3. **Exclusion estricta de `TIER-2`** (`BV-08 ETHUSDT`, `BG-01-120S`, `BZ-03`, `BG-06B`), **`K = 0`** (`0` cambios en `ablation_policy.rs` ni reglas de trading) y **`LOCAL-ONLY / ZERO-DEPLOY`**.

---

## 2. Correccion Quirurgica de los 10 Bugs Silenciosos P0 (`BUG-01..10`)

| ID | Defecto en `V4.3-J` | Modulos Tocados | Fix Implementado en `4.3.1` | Invariante Verificada |
| --- | --- | --- | --- | --- |
| **BUG-01** | `TID-MISMATCH`: `trade_id` asignado al cierre rompia `open_snap_15m` (`93.62%` colision) y `flight_blackbox_60s` (`0/23`), y dejaba `manual_command_ack.trade_id = null` | `ablation_forensics.rs`, `ablation_vault.rs`, `ablation_manual_cmd.rs` | `open_trade_id` propagado como `trade_id` canonico en `ClosedTradeBundle`, `on_trade_closed` y `ManualAckEvent` | Join 1:1 `100%` en `trades.jsonl`, `open_snap_15m.jsonl`, `flight_blackbox_60s`, `liquidation`, `markout_update`, `post_tp_first_hit_60s` y `manual_command_ack` incluso bajo cierres FIFO fuera de orden; unicidad por `(arm, tier)` y compatibilidad intacta con `vault_trades_query.py` (`+0 B`) |
| **BUG-02** | `exit_qwait=-` permanente en `BG-06` y Web Observatory | `ablation_bg01_eval.rs`, `ablation_bg01_tracker.rs`, `ablation_vault.rs` | `exit_queue_wait_ms: u32` guardado en `Bg01Slot` y emitido en `PostTpFirstHit60sRecord` via `Bg01Tracker::push_tp_with_qwait` | `bg01_metrics.py` (`0` cambios) y `/api/audit?format=text` muestran tiempos reales de espera nativamente sin mocks |
| **BUG-03** | `TargetMtmAll`/`Manual`: `actual_red_cost_e8=0` (`87/87`), `reds_closed` mezclaba verdes y L138 pisaba `cycle_op_gain_e8` | `ablation_target_cycle.rs`, `ablation_manual_state.rs`, `ablation_manual_cmd.rs` | SSOT compartido `FlushCloseAccum` / `close_flush_leg` acumula por pierna `red_cnt`, `green_cnt`, `actual_red_cost_e8`, `taker_fee_paid_at_flush_e8`, `flush_gross_e8`; separa verdes de `reds_closed`; elimina L138 overwrite en `ablation_target_cycle.rs`; preserva pre-flush `cycle_op_gain_e8 = w_before - w_base`; pasa `open_count_at_flush` al ack `closed_count` de `ManualCycleFlush` | Zero cambio en trigger `e_realizable >= target_e8` ni en barrido `NET_50_50` (`K = 0`) |
| **BUG-04** | `CycleFlushV2` emitia el `cycle_start_w_op_e8` del ciclo siguiente | `ablation_cycle_flush.rs` | Guarda pre-flush `w_base = initial_wallet_e8.max(cycle_start_w_op_e8)` antes de `settle_and_complete` y lo emite en `CycleFlushEvent.cycle_start_w_op_e8` | Evento refleja la base real del ciclo cerrado preservando el reset del ciclo siguiente |
| **BUG-05** | `BG-01` solo en MID vs `BG-04`/`06` en BBO | `ablation_bg01_eval.rs`, `ablation_bg01_tracker.rs` | Cubierto por **`BG-01B`** conservando intactos todos los campos MID previos | Retrocompatibilidad `100%` Stage-2 + medicion BBO exacta |
| **BUG-06** | `dual_clock_gap_ns == 0` en `54%` TP por sobreescritura en partials | `ablation_forensics.rs` | `m.0.tp_placed_ts_ns.get_or_insert(ts_ns)` | Elimina el artefacto de sobreescritura en partial fills (`+0 B`) |
| **BUG-07** | Sesgo parcial no-Tier100 en `queue_abort` | `ablation_runner_step.rs`, `ablation_vault_sensors.rs` | Filtro explicito `tier == CapitalTier::tier100()` en `ablation_runner_step.rs` y `ablation_vault_sensors.rs::on_queue_abort` | Ahorra `~12.5 MiB/168h` de ruido parcial preservando `ledger.queue_aborts_count` en los `4` tiers |
| **BUG-08** | `BC-01` sobrecontaba `imbalance_penalty` y pre-`VolCap` | `ablation_policy_ops.rs` | Guarda alineada en `record_capacity_veto`: `!v.is_imbalance_penalty && !pol.max_entry_sigma_60s_bps().is_some_and(sig_bad)` | Paridad exacta con `slot_veto_signal` (`+0 B`) |
| **BUG-09** | `FlightRecorder` usaba `mid` en `fast_dd_500bp` y dedup `300s` en `IsolatedLiquidation` | `ablation_runner_step.rs`, `ablation_flight_recorder.rs` | `bbo_exit_px` del lado de salida en `on_fast_dd_500bp_check` (`BookL2`); bypass de dedup `300s` solo para `FlightTrigger::IsolatedLiquidation` | `NearLiq10pct`/`FastDd500bp` mantienen dedup `300s`; cero liquidaciones silenciadas en `Ref` |
| **BUG-10** | Cancelaciones FIFO silenciosas + `stop10_hit` tras `+20` | `ablation_bg01_eval.rs`, `ablation_fifo.rs`, `ablation_hooks.rs`, `ablation_ledger.rs` | Contadores **`PA-02`** + guarda pre-loop `prev_run10_20 == 0` en `ablation_bg01_eval.rs::eval_bg04_bg06_tick` | `stop10_hit` consistente con `run_10_20_hit` y trazabilidad completa de aborts/rechazos |

---

## 3. Instrumentacion de los 7 Sensores TIER-1 (Zero TIER-2)

### 3.1 Resumen de Contratos, `#[repr(C)]`, RAM y Presupuesto de Disco

| Sensor | Linea | Campos / Eventos Emitidos | Layout Verificado | Delta RAM | Disco (`+MiB/168h`) | Hot-Path / WS |
| --- | --- | --- | --- | ---: | ---: | --- |
| **BG-01B** | **R1** | `ret_60s_bbo_bps: f32`, `end_60s_spread_bps: f32`, `post_mfe_60s_bbo_bps: f32`, `post_mae_60s_bbo_bps: f32`, `exit_queue_wait_ms: u32` | `Bg01Slot == 144 B <= 160 B`; `[Bg01ArmTray; 16] == 295,168 B <= 327,680 B` | `+32,768 B` (`+32.0 KiB`) | `+1.66` | `O(1)` BBO/tick, `0` WS |
| **PA-01** | **R4** | `post_abort_15s` (`side`, `reason`, `limit_px_e8`, `wait_ms`, `q_ratio`, `u_bps`, `would_fill_ms`, `mo_5s_bbo_bps`, `mo_15s_bbo_bps`, `mfe_15s_bbo_bps`, `mae_15s_bbo_bps`, `done_mask`, `eof_truncated`) | `PostAbort15sSlot == 64 B == 64 B` (`#[repr(C)]`); `PostAbort15sTracker == 3,072 B` (`48 = 24x2`) | `+3,072 B` (`+3.0 KiB`) | `+14.47` | `O(1)` 2 slots/tick, `0` allocs, `0` WS |
| **PA-02** | **R4** | `stale_entry_cancels_count: u64`, `post_only_rejects_count: u64` (`latest_state.json`) | `PortfolioLedger` / `FifoDualClockEngine` / `ArmMetricsSnapshot` | `+1,024 B` (`+1.0 KiB`) | `+0.00` | `2` sumas `u64`, `0` WS |
| **BZ-01** | **R3, R5** | `best_upnl_after_max_mae_bps: Option<i32>` | `TradeTrajectory5 == 72 B <= 72 B` | `+0 B` | `+1.90` | `1` cmp/tick, `0` WS |
| **BZ-02** | **R3, R5** | `best_bbo_after_8h_bps: Option<i32>` (`skip_serializing_if = "Option::is_none"`), `be_near_miss_cnt: u16` (`skip_serializing_if = "is_zero_u16"`) | `TradeTrajectory5 == 72 B <= 72 B` | `+5,120 B` (`+5.0 KiB`) | `+0.10` (`+2.76` sin `skip_if`) | `2` cmps `age>=8h`, `0` WS |
| **RC-01** | **R2** | `open_count_at_flush: usize`, `green_count_at_flush: usize`, `taker_fee_paid_at_flush_e8: i128`, `flush_gross_e8: i128` (`#[serde(default)]`) | `CycleFlushEvent` en `CycleFlushV2`, `CycleTargetFlush`, `ManualCycleFlush` | `+3,072 B` (`+3.0 KiB`) | `+0.10` | `0` hot-path, `0` WS |
| **BV-07-OI** | **R3** | `LiveEvent::FundingTick.open_interest_e8: Option<i128>` (`de_opt_i128`) -> `market_1m.jsonl` `close_oi_e8: Option<i128>` | `MarketBar1mSlot == 256 B <= 256 B` | `+768 B` (`+0.75 KiB`) | `+7.15` | `0` sockets, `0` topics WS nuevos |
| **TOTAL** | **R1..R5** | **7 sensores TIER-1 + `BUG-01..10`** | **4/4 `const assert` PASS** | **`+45,824 B` (`+44.75 KiB`)** | **`<= +25.38`** (`<= +30.00` PASS; `-12.5` por `BUG-07`) | **`0` allocs, `0` WS nuevos** |

### 3.2 Invariantes Criticas de Implementacion y Casos Borde

- **`PA-01` (`src/application/ablation_post_abort.rs`, `179 L <= 180 L`)**: gate `15s` en `Tier100`, `0` allocs en hot-path, particion disjunta **1-owner-per-symbol sobre `23/23` pares operables** (`M3_11` `11` -> `M3CycleV2`, `M5_HEAVY_EXTRA_6` `6` -> `M5HeavyCycleV2`, `M4_ONLY_6` `6` -> `M4FortressV3`, `BTCUSDT -> None`), fast-skip de `"post_abort_15s"` en `vault_store.py` y `vault_arm_cache.py`.
- **`BZ-01` & `BZ-02` (`ablation_trade_traj.rs`, `TradeTrajectory5 == 72 B`)**: `best_upnl_after_max_mae_bps` se reinicia en cada MAE estrictamente mas profundo; `BZ-02` evalua solo BBO en `on_book_tick` con `age >= 8h` e histeresis en bit `5` (latch en `[-10, 0)`, reset en `<= -15 || >= 0`), con `skip_serializing_if` ahorrando `~2.66 MiB/168h`.
- **`RC-01`**: cobertura uniforme en los `3` motores (`CycleFlushV2`, `CycleTargetFlush`, `ManualCycleFlush`) usando `#[serde(default)]` y **`0` cambios en `src/application/ablation_policy.rs`** (`331 L`).
- **`BV-07-OI` (`scripts/live_feeder_bybit.py` + `ablation_market_1m*.rs`)**: reutiliza `openInterest` del stream `tickers.{sym}` existente (`0` sockets y `0` topics WS nuevos) con carryover seguro en `TickerState` (`None` hasta el primer OI positivo valido, nunca `0`, entero de precision arbitraria seguro `> i64::MAX` para `1000PEPEUSDT`), parseado en Rust via `de_opt_i128` hacia `MarketBar1mSlot` (`256 B`) y `close_oi_e8: Option<i128>`.
- **TIER-2 Explicitamente Excluidos**: `BV-08 ETHUSDT`, `BG-01-120S`, `BZ-03` y `BG-06B` quedan fuera de `V4.3.1` y diferidos para post-Stage-2.

---

## 4. Inventario de Archivos y Cumplimiento 4 Leyes D

| Archivo | Rol `V4.3.1` | Lineas | Limite | Estado |
| --- | --- | ---: | ---: | --- |
| `src/application/ablation_post_abort.rs` *(nuevo)* | `PA-01` (`64 B`, `48` slots, `23/23` 1-owner) | `179` | `180` (`350`) | **PASS** |
| `src/application/ablation_vault.rs` | `BUG-01`, `BUG-02` `push_tp_with_qwait`, `PA-01` | `340` | `350` | **PASS** (`MAX_SRC`) |
| `src/application/ablation_trade_traj.rs` | `BZ-01` + `BZ-02` (`TradeTrajectory5 == 72 B`) | `338` | `350` | **PASS** |
| `src/application/ablation_cycle_flush.rs` | `BUG-04` pre-flush `w_base` + `RC-01` | `335` | `350` | **PASS** |
| `src/application/ablation_target_cycle.rs` | `BUG-03` `FlushCloseAccum`/`close_flush_leg` + `RC-01` | `331` | `350` | **PASS** |
| `src/application/ablation_vault_sensors.rs` | `BUG-07` `Tier100`, `PA-01`, `BV-07-OI` | `331` | `350` | **PASS** |
| `src/application/ablation_manual_cmd.rs` | `BUG-01` `ManualAckEvent`, `BUG-03` `closed_count` | `322` | `350` | **PASS** |
| `src/application/ablation_bg01_eval.rs` | `BUG-02` + `BG-01B` (`144 B`) + `BUG-10` | `320` | `350` | **PASS** |
| `src/domain/cycle_flush_types.rs` | `RC-01` `4` campos `#[serde(default)]` | `316` | `350` | **PASS** |
| `src/application/ablation_manual_state.rs` | `BUG-03` `close_flush_leg` + `RC-01` | `312` | `350` | **PASS** |
| `src/application/ablation_policy_ops.rs` | `BUG-08` `BC-01`, metadata `PA-01` | `305` | `350` | **PASS** |
| `src/application/ablation_vault_types.rs` | `BZ-01`/`BZ-02` (`skip_serializing_if`) | `305` | `350` | **PASS** |
| `src/application/ablation_hooks.rs` | `PA-01` `AbortedEntryMeta`, `PA-02` stale cancels | `300` | `350` | **PASS** |
| `src/application/ablation_market_1m.rs` | `BV-07-OI` carryover `close_oi_e8` | `300` | `350` | **PASS** |
| `src/application/ablation_telemetry.rs` | `BZ-01`/`BZ-02` en `ClosedTradeRecord` | `295` | `350` | **PASS** |
| `src/application/ablation_runner_step.rs` | `BUG-07` `Tier100`, `BUG-09` `bbo_exit_px`, `PA-01` | `294` | `350` | **PASS** |
| `src/application/ablation_fifo.rs` | `PA-02` `post_only_rejects_count` | `289` | `350` | **PASS** |
| `src/application/ablation_market_1m_types.rs` | `BV-07-OI` (`MarketBar1mSlot == 256 B`) | `286` | `350` | **PASS** |
| `src/application/ablation_ledger.rs` | `PA-02` `2` contadores `u64` | `279` | `350` | **PASS** |
| `src/application/ablation_flight_recorder.rs` | `BUG-09` bypass dedup solo `IsolatedLiquidation` | `273` | `350` | **PASS** |
| `src/domain/signals/ablation_types.rs` | `BV-07-OI` `de_opt_i128` + `PA-02` snapshot | `269` | `350` | **PASS** |
| `src/application/ablation_metrics.rs` | Propagacion `PA-02` a `ArmMetricsSnapshot` | `258` | `350` | **PASS** |
| `src/application/ablation_bg01_tracker.rs` | `BUG-02` `push_tp_with_qwait` + `BG-01B` | `209` | `350` | **PASS** |
| `src/application/ablation_forensics.rs` | `BUG-01` `open_trade_id` + `BUG-06` `get_or_insert` | `209` | `350` | **PASS** |
| `src/application/ablation_vault_events.rs` | `RC-01` + `PostAbort15s` (`post_abort_15s`) | `193` | `350` | **PASS** |
| `src/application/ablation_vault_events_ops.rs` | `from_cycle_flush` con `RC-01` | `160` | `350` | **PASS** |
| `src/application/ablation_runner_sensors.rs` | Forward `BV-07-OI` `open_interest_e8` | `122` | `350` | **PASS** |
| `src/application/mod.rs` | Export `pub mod ablation_post_abort` | `52` | `350` | **PASS** |
| `tests/v431_telemetry_tier1_and_p0_bugfixes_tests.rs` *(nuevo)* | `6` tests E2E `BUG-01..10`, `7` TIER-1, `64` portafolios `drift == 0` | `2,267` | N/A | **PASS** |
| `scripts/live_feeder_bybit.py` | `BV-07-OI` `TickerState` carryover `openInterest` (`> i64::MAX`) | `1,767` | N/A | **PASS** |
| `scripts/web_observatory/vault_store.py` / `vault_arm_cache.py` | Fast-skip `"post_abort_15s"` | `376` / `309` | `400` | **PASS** |
| `scripts/web_observatory/test_v431_telemetry.py` *(nuevo)* | `4` tests Web/Feeder (`PA-01`, `BUG-02`/`BG-01B`, `BV-07-OI`, `BUG-01`) | `221` | `240` (`400`) | **PASS** |
| `scripts/tools/test_v4_integration.py` | `+1` test `test_bv07_oi_carryover_and_rollover` | `1,486` | N/A | **PASS** |

- **Alineacion aditiva en suites Rust existentes (`16` archivos `tests/`)**: `hyper1200_v1v2_parity`, `paper_live_ablation_tests`, `v13_1_redteam_edge_tests`, `v13_prompt0..3_*`, `v41_chassis_forensic_tests`, `v421_forensic_antiliq_tests`, `v42_chassis_forensic_tests`, `v43_c_matrix_and_bg_sensors_tests`, `v43_chassis_telemetry_tests`, `v43_clean1_rust_hygiene_and_o1_tests`, `v43_d_target_v3_v4_and_exp05_tests`, `v43_j_cycle_reset_counters_tests`, `v4_redteam_edge_tests`.
- **Rutas protegidas e intocadas (`0 B` diff)**: `src/application/ablation_policy.rs` (`331 L`), `scripts/web_observatory/bg01_metrics.py` (`237 L`), `Cargo.*`, `deploy/v4/**`, `data_local/**`, `scripts/research/**`, `scripts/vortex_alfa4_telegram.py`.
- **Documentacion (`DOCS/`, `2`)**: `DOCS/PHASE_V431_TELEMETRY_TIER1_AND_P0_REPORT.md` (nuevo) y `DOCS/INDEX.md` (`+1` fila).

---

## 5. Evidencia de Certificacion (Gates 1, 2 y 3 — PASS) y Readiness (`7-14 dias`)

| Gate / Dimension | Estado | Evidencia Cuantitativa Verificada |
| --- | --- | --- |
| **Gate 1 — Rust Build, Lint & Doc** | **PASS** | `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps`, `cargo build --release --bin vortex-alfa` |
| **Gate 1 — `cargo test --all-targets`** | **PASS** | **`174/174` PASS** (`29` suites integracion `40,216` L + `2` binarios unitarios), incl. **`6/6`** en `v431_telemetry_tier1_and_p0_bugfixes_tests.rs` (`test_1_bug01_*` .. `test_6_bv07_oi_*`) |
| **Gate 1 — 4 Leyes D (`src/**/*.rs`)** | **PASS** | `94` archivos (`18,808` L), `MAX_SRC_LINES = 340 <= 350` (`ablation_vault.rs`), `ablation_post_abort.rs = 179 <= 180 L`, `FILES_OVER_350 = 0`, `REMAINING_LET_UNDERSCORE_SRC = 0`, `FORBIDDEN_SRC_HITS = 0`, `3` Cargo deps / `0` dev-deps |
| **Gate 2 — Telegram & Tools** | **PASS** | `vortex_alfa4_telegram.py --self-test` PASS (`13` alertas `Tier200`); `scripts/tools` **`57/57` OK** |
| **Gate 2 — Web Observatory** | **PASS** | `41` `scripts/web_observatory/*.py` (`42` incl. `vortex_paper_ablation_web.py`), `MAX_WEB_PY_LINES = 392 <= 400` (`ui_common_js.py`), `test_v431_telemetry.py = 221 <= 240 L`, `WEB_OVER_400 = 0`, `0` bare `except:`, `0` CDNs, **`28/28` OK**; `tracemalloc` O1 `18.540 MiB` & V4.3 `3.371 MiB < 25 MiB` |
| **Gate 2 — `certify_v4_e2e.py --offline-only`** | **PASS** | **`CERT A PASS`** + **`CERT C PASS`**, `64` portafolios, `M_CUM_REF = 344`, `drift_e8 = 0`, `offline_e2e tracemalloc = 2.616 MiB`, `chaos_3 tracemalloc = 2.036 MiB < 25 MiB` |
| **Gate 3 — Aislamiento & Higiene** | **PASS** | `0 B` diff en `Cargo.*`, `deploy/v4/**`, `data_local/**`, `scripts/research/**`, `scripts/vortex_alfa4_telegram.py`; `0` BOM, `0` CRLF, `0` `__pycache__`, `0` `git commit` / `0` `git push` |

**Dictamen Final**: `VORTEX-ALFA-4.3.1` queda certificado (`Gates 1/2/3 PASS`, `K = 0`, `drift_e8 == 0`, `+44.75 KiB` RAM, `<= +25.38 MiB/168h <= +30.00 MiB/168h`, `0` TIER-2, `0` WS nuevos) y listo para ejecucion continua no-touch `>= 7-14 dias` en `sniper-tokio-4`.

---

## 6. Adenda 4.3.1b: Cierre Total de Puntos Ciegos del Baul (BV-03B, TID-02, LS-01, RC-02)

Sobre el commit base `b39aac9` (encima de `1a30827` `V4.3.1`) en `main`, la adenda **`VORTEX-ALFA-4.3.1b`** cierra los `4` puntos ciegos remanentes del baul bajo **`K = 0`** (Zero Strategy Change) y modo **`LOCAL-ONLY / ZERO-DEPLOY`**: `0 B` diff en `Cargo.*`, `deploy/v4/**`, `scripts/live_feeder_bybit.py`, `scripts/vortex_alfa4_telegram.py`, `data_local/**`, `scripts/research/**`; `0` sockets/topics WS nuevos; `0` allocs heap hot-path; `0` `git commit`/`git push`.

### 6.1 Matriz de los 4 Micro-Bloques (`BV-03B`, `TID-02`, `LS-01`, `RC-02`)

| Bloque | Layout `#[repr(C)]` / Contrato | Campos y Emision Aditiva (`#[serde(default)]`) | RAM | Disco (`+MiB/168h`) |
| --- | --- | --- | ---: | ---: |
| **BV-03B** | `EntryMicroSnap`: `32 B -> 56 B <= 64 B` (`#[repr(C)]`, `#[serde(flatten)]`) | `5` `f32` finitos ya en RAM al fill: `entry_tfi_10s`, `entry_er_5m`, `entry_sigma_15m_bps`, `entry_btc_u_bps`, `entry_same_l5_usd` (`bid_l5_e8/1e8` Long, `ask_l5_e8/1e8` Short, `0.0` sin L5) | `0` extra CPU/WS | `~+5.50` |
| **TID-02** | `pub trade_id: u64` (canonico `open_trade_id` de `BUG-01`) | Emitido en `prune_action` (`AntiStub`, `BreakevenDecay`, `Emergency`) y `funding_settlement` -> join 1:1 con `trades.jsonl` y `open_snap_15m.jsonl` | `+0 B` | `~+0.22` |
| **LS-01** | `pub const VORTEX_ENGINE_VERSION: &str = "v4.3.1";` (`&'static str` 0-alloc `1 Hz`; `0 B` diff `Cargo.toml`) | Raiz `engine_version` en `latest_state.json`, `summary_all.json`, `live_matrix.json`; `OpenPositionView` (`open_positions[]` en `latest_state.json`) `+5` campos: `trade_id`, `open_fund_e8`, `open_fee_e8`, `fill_ratio_bps` (`[0, 10_000]`, `0` si `target <= 0`), `mae_bps` finito `>= 0.0` | `+0 B` | `+0.00` (fijo) |
| **RC-02** | `CycleExtremaState == 64 B <= 64 B` (`#[repr(C)]`) en `ArmRuntime` (sobrevive `SetManualTarget`) | Pre-reset en `CycleFlushEvent` (`events.jsonl`) y live en `ArmMetricsSnapshot` (`latest_state.json`): `cycle_peak_realizable_gain_e8`, `cycle_peak_ts_ns`, `cycle_min_realizable_gain_e8`, `cycle_min_ratio_post24h_bps` (`Option<u32>`, `skip_serializing_if = "Option::is_none"`) | `~+4 KiB` (`64 B x 64`) | `~+0.05` |

- **Semantica `RC-02` & Retrocompat `LS-01`**: `RC-02` muestrea deterministicamente a `1 Hz` en tiempo de evento (`ts_ns / 1_000_000_000 != last_sec`, independiente de `--live-matrix-path`) + actualizacion forzada pre-cierre en los `3` motores (`CycleFlushV2`, `CycleTargetFlush`, `ManualCycleFlush`); `cycle_min_ratio_post24h_bps` aplica solo a `CycleV2` post-24h `WATCHING` con `g_c > 0`; tras emitir, resetea inmediatamente a `gain_post = (op_wallet_post - w_base_new).min(0)`; los `3` brazos `Ref` exponen defaults limpios `0/0/0/None`. `LS-01` mantiene `100%` retrocompatibilidad Web con `V4.1`/`V4.2.1`/`V4.3-J`.

### 6.2 Modulos Tocados y Conteo Exacto de Lineas (`4 Leyes D`)

| Bloque / QA | Archivos Tocados y Lineas Exactas (`src/` limite `<= 350 L`, Web `<= 400 L`) | Tight Limits / Asserts |
| --- | --- | --- |
| **BV-03B** | `src/application/`: `ablation_v43_sensors.rs` (`315 L`), `ablation_policy.rs` (`336 L`), `ablation_telemetry.rs` (`295 L`, `+0 L`), `ablation_vault_types.rs` (`310 L`) | `EntryMicroSnap == 56 <= 64 B` |
| **TID-02** | `src/application/`: `ablation_pruning_state.rs` (`241 L`), `ablation_pruning.rs` (`216 L`), `ablation_pruning_ops.rs` (`155 L`), `ablation_runner_step.rs` (`317 L`), `ablation_vault_events.rs` (`205 L`), `ablation_vault_events_ops.rs` (`167 L`), `ablation_vault_sensors.rs` (`332 L`) | `MAX = 332 <= 350 L` |
| **LS-01** | `src/domain/signals/ablation_types.rs` (`278 L`); `src/application/`: `ablation_vault.rs` (`341 L`), `ablation_vault_types.rs` (`310 L`), `ablation_vault_summary.rs` (`261 L`), `ablation_live_matrix.rs` (`240 L`), `ablation_telemetry_views.rs` (`184 L`) | `MAX_SRC = 341 <= 350 L` (`ablation_vault.rs`) |
| **RC-02** | `src/domain/cycle_flush_types.rs` (`324 L`); `src/application/`: `ablation_cycle_flush.rs` (`341 L`), `ablation_policy.rs` (`336 L`), `ablation_target_cycle.rs` (`335 L`), `ablation_policy_ops.rs` (`330 L`), `ablation_manual_cmd.rs` (`325 L`), `ablation_runner_step.rs` (`317 L`), `ablation_manual_state.rs` (`316 L`), `ablation_runner.rs` (`308 L`), `ablation_cycle_counters.rs` (`277 L <= 280 L`), `ablation_metrics.rs` (`266 L`), `ablation_vault_events.rs` (`205 L`), `ablation_vault_events_ops.rs` (`167 L`) | `MAX_SRC = 341 <= 350 L` (`ablation_cycle_flush.rs`), `ablation_cycle_counters.rs = 277 <= 280 L`, `CycleExtremaState == 64 B` |
| **Suites QA** | `tests/v431b_blindspots_and_cycle_extrema_tests.rs` *(nueva, `1,849 L`, `4/4` E2E)*; `tests/v43_chassis_telemetry_tests.rs` y `tests/v43_clean1_rust_hygiene_and_o1_tests.rs` (`size_of::<EntryMicroSnap>() == 56 <= 64` + `CycleExtremaState == 64`); `scripts/web_observatory/test_v431_telemetry.py` *(extendida, `259 L <= 260 L`, `5/5`)* | `test_v431_telemetry.py = 259 <= 260 L` |

### 6.3 Certificacion Gates 1, 2 y 3 (Adenda `4.3.1b` — PASS)

| Gate / Dimension | Estado | Evidencia Cuantitativa Verificada (`4.3.1b`) |
| --- | --- | --- |
| **Gate 1 — Rust Build, Lint & Doc** | **PASS** | `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps`, `cargo build --release --bin vortex-alfa` |
| **Gate 1 — `cargo test --all-targets`** | **PASS** | **`178/178` PASS** (`32` binarios: `30` suites integracion `42,068 L` + `2` binarios unitarios), incl. **`4/4`** en `v431b_blindspots_and_cycle_extrema_tests.rs` |
| **Gate 2 — Telegram, Tools & Web** | **PASS** | `vortex_alfa4_telegram.py --self-test` PASS (`13` alertas `Tier200`); `scripts/tools` **`57/57` OK**; `scripts/web_observatory` **`29/29` OK** (`tracemalloc` O1 `18.541 MiB`, V4.3 Web `3.377 MiB < 25 MiB`) |
| **Gate 2 — `certify_v4_e2e.py --offline-only`** | **PASS** | **`CERT A + CERT C PASS`** (`64` portafolios, `M_CUM_REF = 344`, `drift_e8 = 0`, `offline_e2e tracemalloc = 2.616 MiB`, `chaos_3 tracemalloc = 2.038 MiB`) |
| **Gate 3 — 4 Leyes D & Higiene** | **PASS** | `94` `src/**/*.rs` (`19,173 L`, `MAX_SRC_LINES = 341 <= 350` en `ablation_vault.rs` & `ablation_cycle_flush.rs`, `FILES_OVER_350 = 0`, `REMAINING_LET_UNDERSCORE_SRC = 0`, `FORBIDDEN_SRC_HITS = 0`); `41` `scripts/web_observatory/*.py` (`10,339 L`, `MAX_WEB_PY_LINES = 392 <= 400` en `ui_common_js.py`, `WEB_OVER_400 = 0`, `BARE_EXCEPT_HITS = 0`); `0 B` diff en rutas protegidas; `0` BOM, `0` CRLF, `0` `__pycache__` |

**Dictamen Adenda `4.3.1b`**: Cierre total de puntos ciegos (`BV-03B`, `TID-02`, `LS-01`, `RC-02`) certificado con `Gates 1/2/3 PASS`, `K = 0`, `drift_e8 == 0`, `~+4 KiB` RAM, `~+5.77 MiB/168h` disco, `0` WS nuevos y `0` allocs hot-path.
