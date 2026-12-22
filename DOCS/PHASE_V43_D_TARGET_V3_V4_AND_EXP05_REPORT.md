# PHASE_V43_D_TARGET_V3_V4_AND_EXP05_REPORT — VORTEX-ALFA-4.3 Target-MTM-All (V3/V4) & EXP_05 Directional-Drift Gate

> **Estado**: `LOCAL-ONLY / ZERO-DEPLOY` (`DIAGNOSTIC_ABLATION_ONLY`) | **Rama**: `feat/v43-chassis` | **HEAD Base**: `e89f134` | **Matriz**: `10 × 4 = 40` portafolios (`M3 -> M5 -> M4`, `24` simbolos intactos) | **Multiple Testing**: `M_CUM_REF = 338`, `t_crit = 4.1766` | **Higiene de Nomenclatura**: v4.0 legacy identifiers purged (`0` hits en `DOCS/*.md`)

---

## 1. Inventario y Leyes D

### 1.1 Inventario Rust (`src/` y `tests/`) & Cumplimiento Estructural

| Metrica | Valor Verificado | Umbral / Ley D | Estado |
|---|---|---|---|
| `TOTAL_SRC_RS` | `77` archivos (`14,881` L totales) | DDD Hexagonal | `PASS` |
| Distribucion por capa | `root`: `2` (`24` L) · `domain`: `30` (`5,123` L) · `application`: `40` (`9,273` L) · `infrastructure`: `2` (`83` L) · `interfaces`: `3` (`378` L) | Fronteras estrictas | `PASS` |
| `MAX_SRC_LINES` | `334` L (`src/application/ablation_runner.rs`) | `<= 350` L | `PASS` |
| `FILES_OVER_350` | `0` | `0` | `PASS` |
| Suites `tests/*.rs` | `21` crates (`29,954` L) + `lib` + `bin` = `23` binarios | Sin regresiones | `PASS` |
| `Cargo` dependencias | `3` (`thiserror`, `serde`, `serde_json`), `dev-deps = 0` | Sin cambios (`Cargo.toml` intacto) | `PASS` |
| Seguridad & cero-alloc | `0` `unsafe`, `0` `.unwrap()`, `0` `.expect()`, `0` `panic!()` en `src/` | Cero heap hot-path | `PASS` |
| Codificacion | `100%` UTF-8 sin BOM, LF puro (`\n`) | Normalizado | `PASS` |

**Top-10 `src/**/*.rs` por lineas:**

| # | Archivo | Lineas |
|---:|---|---:|
| 1 | `src/application/ablation_runner.rs` | `334` |
| 2 | `src/application/ablation_flight_recorder.rs` | `331` |
| 3 | `src/domain/types.rs` | `331` |
| 4 | `src/application/ablation_market_1m.rs` | `330` |
| 5 | `src/domain/signals/ablation_signals.rs` | `327` |
| 6 | `src/application/ablation_vault_summary.rs` | `326` |
| 7 | `src/application/ablation_cycle_flush.rs` | `322` |
| 8 | `src/application/ablation_trade_traj.rs` | `322` |
| 9 | `src/application/ablation_vault_events.rs` | `321` |
| 10 | `src/application/ablation_vault.rs` | `320` |

### 1.2 Inventario Web Observatory (`scripts/web_observatory/` + launcher)

| Metrica | Valor Verificado | Umbral / Ley D | Estado |
|---|---|---|---|
| `WEB_PY_FILES` | `22` (`21` en `scripts/web_observatory/*.py` + `scripts/vortex_paper_ablation_web.py`) | Pure stdlib Python | `PASS` |
| `MAX_WEB_PY_LINES` | `424` L (`scripts/web_observatory/vault_store.py`) | `<= 450` L | `PASS` |
| `WEB_OVER_450` | `0` | `0` | `PASS` |

Top-10 `.py` web: `vault_store.py` (`424`), `test_v4_web_observatory.py` (`410`), `scripts/vortex_paper_ablation_web.py` (`402`), `ui_common_js.py` (`398`), `vault_records.py` (`396`), `http_server.py` (`376`), `ui_charts_js.py` (`373`), `vault_history.py` (`371`), `ui_matrix.py` (`360`), `ui_app_js.py` (`324`).

---

## 2. Contratos `#[repr(C)]` y `size_of`

Todos los contratos binarios de costo/anillo verificados en tiempo de compilacion (`const _: () = assert!(...)`) en `src/` y ejecutados en `tests/v43_d_target_v3_v4_and_exp05_tests.rs` (y `tests/v43_chassis_telemetry_tests.rs`):

| Struct / Arreglo | Atributo / Layout | `size_of` Exacto | Cota / Asercion | Evidencia `file:line` |
|---|---|---:|---|---|
| `DirDriftSample` | `#[repr(C)]` `Copy` | `16` B | `== 16` | `src/application/ablation_dir_drift.rs:11-17`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:45,1459` |
| `DirDriftDecision` | `#[repr(C)]` `Copy` | `16` B | `== 16` | `src/application/ablation_dir_drift.rs:20-29`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:46,1460` |
| `DirDriftSymbolState` | `#[repr(C)]` `Copy` (`361` samples) | `5,824` B | `== 5_824 && <= 6_000` | `src/application/ablation_dir_drift.rs:42-59`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:47,1461` |
| `[DirDriftSymbolState; 24]` | Buffer contiguo `MAX_DIR_DRIFT_SYMS = 24` | `139,776` B | `== 139_776 && <= 147_456` | `src/application/ablation_dir_drift.rs:60-63`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:48,1462` |
| `DirDriftTracker` | Handle stack (`Box<[_; 24]>`) | `8` B | `<= 32` | `src/application/ablation_dir_drift.rs:163-166`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:49,1463` |
| `TargetCycleState` | `#[repr(C)]` `Copy` | `128` B | `== 128` | `src/application/ablation_target_cycle.rs:22-36`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:50,1464` |
| `Bg01Slot` | `#[repr(C)]` `Copy` | `128` B | `== 128 && <= 160` | `src/application/ablation_bg01_eval.rs:46-73`, `tests/v43_chassis_telemetry_tests.rs:323,356` |
| `[Bg01Slot; 128]` / `Bg01ArmTray` | `BG01_RING_CAP = 128` | `16,384` B (slots) | `<= 20_480` | `src/application/ablation_bg01_tracker.rs:12-18`, `tests/v43_chassis_telemetry_tests.rs:324-325,364` |
| `[Bg01ArmTray; 10]` | `ArmId::COUNT = 10` (`Box` unico) | `<= 204,800` B | `<= 204_800` | `src/application/ablation_bg01_tracker.rs:19`, `tests/v43_d_target_v3_v4_and_exp05_tests.rs:51,1465` |
| `EntryMicroSnap` | `#[repr(C)]` `Copy` | `32` B | `== 32 && <= 48` | `src/application/ablation_v43_sensors.rs:12-23`, `tests/v43_chassis_telemetry_tests.rs:314-315` |
| `QueueFillRealism` | `#[repr(C)]` `Copy` | `12` B | `== 12` | `src/application/ablation_v43_sensors.rs:26-34`, `tests/v43_chassis_telemetry_tests.rs:316` |
| `ExitMicroSnap` | `#[repr(C)]` `Copy` | `48` B | `== 48 && <= 48` | `src/application/ablation_v43_sensors.rs:37-55`, `tests/v43_chassis_telemetry_tests.rs:318` |
| `TpCeilingDiag` | `#[repr(C)]` `Copy` | `12` B | `== 12 && <= 16` | `src/application/ablation_v43_sensors.rs:59-67`, `tests/v43_chassis_telemetry_tests.rs:319-320` |
| `MarketBar1mSlot` | `#[repr(C)]` `Copy` | `240` B | `== 240 && <= 256` | `src/application/ablation_market_1m_types.rs:20-44`, `tests/v43_chassis_telemetry_tests.rs:312-313` |
| `FlightSample1s` | `#[repr(C)]` `Copy` | `72` B | `== 72 && <= 96` | `src/application/ablation_flight_recorder.rs:19-33`, `tests/v43_chassis_telemetry_tests.rs:321-322` |
| `PostCloseSlot` | `#[repr(C)]` `Copy` | `96` B | `== 96` | `src/application/ablation_post_close.rs:25-43` |
| `TradeTrajectory5` | `#[repr(C)]` `Copy` | `<= 64` B | `<= 64` | `src/application/ablation_trade_traj.rs:28-54`, `tests/v43_chassis_telemetry_tests.rs:317,340` |
| `ShieldVetoDedup` | Array stack `[16][24][2][3]` `i64` | `18,432` B | `== 16*24*2*3*8` | `src/application/ablation_shield_veto.rs:176-182` |

---

## 3. Ecuaciones Exactas `CycleTargetFlush ALL` + `EXP_05_DIR_DRIFT`

### 3.1 `CycleTargetFlush ALL` (`CycleFlushVariant::TargetMtmAll`, fase `TARGET_ARMED`)

1. **Activacion por brazo y tier (`target_bps`)**:
   - `M3TargetV3`, `M5HeavyTargetV3`, `M4TargetV3`: `target_100_bps -> Some(100)` (`+1.00%` en los 4 tiers; `src/domain/arms/target_cycle_variants.rs:11-13,121-162`).
   - `M4TargetV4`: `target_v4_tiered_bps` (`+3.00%` = `300` bps si `W_0 <= 200 * 10^8` [`Tier100`, `Tier200`]; `+1.00%` = `100` bps si `W_0 > 200 * 10^8` [`Tier1000`, `Tier2000`]; `src/domain/arms/target_cycle_variants.rs:15-21,164-178`).
   - `ArmRuntime::new` crea `TargetCycleController` solo si `target_cycle_bps_for_tier(tier)` es `Some` y `cycle_flush.is_none()` (`src/application/ablation_policy.rs:47-50`). Mantiene `uses_emergency_pruning_2a_2b() = false` (`src/domain/arms/target_cycle_variants.rs:109-111`), `Hyper1200` L0 (`12.00 bps W_op`, `src/domain/arms/m2_steroids_core.rs:18`, `src/application/ablation_pruning_state.rs:25,226-238`) y L1 Breakeven-Decay (`src/application/ablation_pruning.rs:43-170`).

2. **Base de ciclo y objetivo entero (`target_e8`)**:
   ```text
   W_base    = max(W_0, cycle_start_w_op_e8)
   target_e8 = W_base + floor(W_base * target_bps / 10_000)
   ```
   - `TargetCycleController::compute_target_e8`: `src/application/ablation_target_cycle.rs:71-79,131-132`.

3. **Equity realizable MTM (`E_realizable`, gatillo conservador post-taker)**:
   ```text
   E_realizable = W_op + sum_{p in open_positions} net_close_pnl_taker_e8(p)
   net_close_pnl_taker_e8(p) = gross_e8(p.side, p.entry_px_e8, bbo_px(p), p.qty_e8)
                             - ceil(notional_e8(bbo_px(p), p.qty_e8) * 5.50 bps / 10_000)
   Disparo <=> E_realizable >= target_e8
   ```
   - `compute_realizable_equity_e8`: `src/application/ablation_target_cycle.rs:82-93`.
   - `u_pnl_e8 = ledger.compute_unrealized_mtm_e8(books)`: `src/application/ablation_ledger_ops.rs:98-109`.
   - Precio ejecutable BBO (`bid` para `Long`, `ask` para `Short`): `bbo_px` en `src/application/ablation_hooks.rs:195-201`.
   - Taker fee Bybit VIP-0 (`5.50` bps, redondeo `ceil` en `i128`): `calc_fee(..., true)` -> `leg_fee_e8` (`src/application/ablation_ledger.rs:82-85`, `src/domain/fees.rs:27,76-97`).
   - Condicion de disparo: `if e_realizable < target_e8 { return Ok(None); }` (`src/application/ablation_target_cycle.rs:134-136`). Si MTM bruto supera `+1%` pero `E_realizable` tras comisiones Taker queda `< target_e8`, **no** dispara (`tests/v43_d_target_v3_v4_and_exp05_tests.rs:613-656`).

4. **Cierre atomico 100% ALL (`ExitReason::CycleTargetFlush`, `exit_queue_wait_ms = 0`)**:
   - Al cruzar `E_realizable >= target_e8`, itera **todas** las posiciones abiertas (`syms: Vec<String>`, verdes + rojas maduras + rojas `<30m` sin inmunidad `babies_spared = 0`): `src/application/ablation_target_cycle.rs:138-169,221`.
   - Cancela todas las ordenes en reposo de salida y entrada (`fifo.cancel_all_for_symbol(..., false/true)`), limpia `green_tp` y `taker_sent`, y ejecuta cierre taker total via `ledger.apply_exit_fill(&sym, exit_px, qty, true, ts_ns, ExitReason::CycleTargetFlush)`: `src/application/ablation_target_cycle.rs:141-158`.
   - Fija `exit_queue_wait_ms = resolve_exit_queue_wait_ms(ExitReason::CycleTargetFlush, true, 0) == 0` (`src/application/ablation_target_cycle.rs:160-161`, `src/application/ablation_v43_sensors.rs:141-151`) y valida `positions.is_empty() && compute_unrealized_mtm_e8 == 0` (`src/application/ablation_target_cycle.rs:167-169`).

5. **Carve-Out de deuda + barrido `NET_50_50`**:
   ```text
   net_gain       = max(0, W_op_post - W_base)
   liq_debt_paid  = min(net_gain, max(0, liq_debt_e8))
   liq_debt_e8   -= liq_debt_paid
   half_sweep     = floor((net_gain - liq_debt_paid) / 2)
   vault_swept    = (W_op_post > W_0) ? min(half_sweep, max(0, W_op_post - W_0)) : 0
   ```
   - Acumulacion de `IsolatedLiquidation` en `on_trade_closed`: `src/application/ablation_target_cycle.rs:96-104`.
   - Liquidacion Carve-Out + `NET_50_50` + transferencia atomica `apply_cycle_vault_transfer(vault_swept)`: `src/application/ablation_target_cycle.rs:171-181`, `src/application/ablation_ledger_ops.rs:34-43`.

6. **Guard anti-bucle y caso borde `0` posiciones abiertas (`TakeProfitSv`)**:
   - **Anti-bucle**: tras el barrido a boveda, `cycles_completed += 1`, `cycle_op_gain_e8 = 0`, `cycle_start_w_op_e8 = max(W_0, W_op_post_sweep)` y `last_realizable_e8 = W_op_post_sweep` (`src/application/ablation_target_cycle.rs:185-190`). En ticks subsecuentes con el libro estable, `E_realizable = W_op_post_sweep < target_e8(W_base)`, impidiendo re-disparos (`tests/v43_d_target_v3_v4_and_exp05_tests.rs:718-739,897-908`).
   - **Caso borde `0` posiciones abiertas**: `step_arms` llama `run_target_cycle` en `BookL2 | Trade | FundingTick` (`src/application/ablation_runner_step.rs:238-259`). Si cierres maker `TakeProfitSv` secuenciales llevan `W_op >= target_e8` con `0` posiciones abiertas, `step()` dispara limpio con `reds_closed = 0`, `taker_fills = 0`, `drift_e8 = 0` y barrido `NET_50_50` (`src/application/ablation_target_cycle.rs:139-227`, verificado en `tests/v43_d_target_v3_v4_and_exp05_tests.rs:1023-1144`).

### 3.2 `EXP_05_DIR_DRIFT` (`DirDriftTracker`, Port Causal 1:1 de `mod_exp05_fsm.py`)

- **Ventana causal 360m sin lookahead**: `FSM_WARMUP_MIN = 360`, `DIR_DRIFT_RING_CAP = 361`, `MAX_DIR_DRIFT_SYMS = 24`, `DIR_DRIFT_BUCKET_NS = 60_000_000_000` (`src/application/ablation_dir_drift.rs:3-8`). `observe_dir_drift` toma L2 BBO `mid_e8 = ((bid + ask) >> 1) as i64` (`src/application/ablation_runner_step.rs:64-75`); `observe_tick` asigna `bucket = ts_ns.div_euclid(60_000_000_000)` y solo hace `push_closed` del minuto previo cuando `bucket > cur_bucket` o al invocar `flush_symbol_before` / `flush_closed_before` en pulso (`src/application/ablation_dir_drift.rs:182-223`, `src/application/ablation_runner.rs:251`).
- **Histeresis entera exacta (`+600/+300` & `-600/-300` bps)**: tras confirmar `len >= 2`, `minute_bucket - first_bucket >= 360` y `prev_mid = find_prev_mid_e8(minute_bucket - 360)` (`src/application/ablation_dir_drift.rs:90-124`), evalua por multiplicacion cruzada `i128` (`src/application/ablation_dir_drift.rs:125-145`):
  ```text
  lhs  = (mid_e8 - prev_mid) * 10_000
  trig = 600 * prev_mid,   rel = 300 * prev_mid
  block_short_next = (lhs >=  trig) ? true : (block_short && lhs >  rel)
  block_long_next  = (lhs <= -trig) ? true : (block_long  && lhs < -rel)
  ```
  Paridad 1:1 verificada frente a `PyExp05Ref` (`mod_exp05_fsm.py`) en limites `599.9 / 600.0 / 301.0 / 300.0` bps (`tests/v43_d_target_v3_v4_and_exp05_tests.rs:1147-1256`).
- **Gate drain-only + precedencia + dedup 1m `Tier100`**:
  - Solo veta **nuevas entradas** en `try_entry_signal` (`src/application/ablation_policy_ops.rs:142-187`) cuando `pol.uses_dir_drift_exp05() && dir_drift.ready && ((Long && block_long) || (Short && block_short))`; jamas cierra posiciones previas abiertas (`tests/v43_d_target_v3_v4_and_exp05_tests.rs:1441-1450`).
  - Si `storm || drift` esta activo, omite `SlotCap` no-cooldown para preservar precedencia `VolCap -> StormShield -> DirDrift` (`src/application/ablation_policy_ops.rs:169-181`).
  - Incrementa `VetoCounts::dir_drift` (`src/domain/signals/ablation_enums.rs:57,107`) y registra `shield_veto_signal` (`ShieldVetoLayer::DirDrift`) **unicamente en `Tier100`** con ventana de deduplicacion `1m` (`SHIELD_DEDUP_WINDOW_NS = 60_000_000_000`) por `(arm, symbol, side, layer)` via `ShieldVetoDedup` (`src/application/ablation_shield_veto.rs:14,176-217`, `src/application/ablation_vault_sensors.rs:274-305`).

---

## 4. Matriz Canonica `10 × 4 = 40` Portafolios (`M3 -> M5 -> M4`, `24` Simbolos Intactos)

- **Universo de `24` simbolos intacto** (`src/domain/arms/universes.rs:7-71`):
  - `ORACLE_SYMBOL` (`1`): `BTCUSDT` (nunca operable, excluido en `is_symbol_allowed` y `all_v43_tradeable_union`).
  - `M3_11` (`11`): `ADAUSDT, AVAXUSDT, DOGEUSDT, DOTUSDT, LINKUSDT, NEARUSDT, SOLUSDT, SUIUSDT, UNIUSDT, XLMUSDT, XRPUSDT` (`PENDLEUSDT` expulsado).
  - `M5_HEAVY_17` (`17`): `M3_11` + `M5_HEAVY_EXTRA_6` (`AAVEUSDT, LTCUSDT, INJUSDT, HBARUSDT, APTUSDT, OPUSDT`).
  - `UNIVERSE_18` (`18`): `M3_11` + `PENDLEUSDT` + `EXTRA_6` (`EDENUSDT, ENAUSDT, STRKUSDT, 1000PEPEUSDT, AAVEUSDT, ALGOUSDT`).
  - Union operable deduplicada: `23` pares (`23 + 1 oracle = 24`).
- **Tiers (`CapitalTier::ALL`, `4`)**: `Tier100` (`$100`), `Tier200` (`$200`), `Tier1000` (`$1,000`), `Tier2000` (`$2,000`) (`src/domain/signals/ablation_types.rs:33-38`). Total = `10 × 4 = 40` portafolios y `10` bovedas aisladas.
- **Multiple Testing**: `M_CUM_REF = 338` (`src/application/ablation_runner.rs:24`), `t_crit_holm(338) = 4.1766` (`src/domain/stats.rs:130-136`, `scripts/web_observatory/__init__.py:7`).

### 4.1 Configuracion de los `10` Brazos (`ACTIVE_ARMS`, `M3 -> M5 -> M4`)

| # | `ArmId` (`as_str`) | Short | `vault_dir` | Univ. | Flush / Tesoreria | Target bps (`T100/200/1k/2k`) | `VolCap` | `A2.4` (`72/40`) | `EXP_05` (`±600/±300`) | `Hyper1200` | Poda | `BG-01` |
|---:|---|---|---|---:|---|---|---|---|---|---|---|---|
| 1 | `M3Ref` (`M3_REF`) | `M3R` | `M3_Ref` | `M3_11` (`11`) | `Option A+` (`No Cycle`) | `-` | `Off` | `Off` | `Off` | `Off` (`15% win`) | `L0,L1,L2A,L2B` | `[1T]` |
| 2 | `M3CycleV2` (`M3_CYCLE_V2`) | `M3V2` | `M3_CycleV2` | `M3_11` (`11`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`, `KEEP_30M`) | `-` | `120` | `Off` | `Off` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |
| 3 | `M3TargetV3` (`M3_TARGET_V3`) | `M3V3` | `M3_TargetV3` | `M3_11` (`11`) | `TargetMtmAll` (`NET_50_50` + Carve-Out) | `100/100/100/100` | `120` | `Off` | `Off` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |
| 4 | `M5HeavyRef` (`M5_HEAVY_REF`) | `M5R` | `M5_Heavy_Ref` | `M5_HEAVY_17` (`17`) | `Option A+` (`No Cycle`) | `-` | `Off` | `Off` | `Off` | `Off` (`15% win`) | `L0,L1,L2A,L2B` | `[1T]` |
| 5 | `M5HeavyCycleV2` (`M5_HEAVY_CYCLE_V2`) | `M5V2` | `M5_Heavy_CycleV2` | `M5_HEAVY_17` (`17`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`, `KEEP_30M`) | `-` | `120` | `Off` | `Off` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |
| 6 | `M5HeavyTargetV3` (`M5_HEAVY_TARGET_V3`) | `M5V3` | `M5_Heavy_TargetV3` | `M5_HEAVY_17` (`17`) | `TargetMtmAll` (`NET_50_50` + Carve-Out) | `100/100/100/100` | `120` | `Off` | `Off` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |
| 7 | `M4Ref` (`M4_REF`) | `M4R` | `M4_Ref` | `UNIVERSE_18` (`18`) | `Option A+` (`No Cycle`) | `-` | `Off` | `Off` | `Off` | `Off` (`15% win`) | `L0,L1,L2A,L2B` | `[1T]` |
| 8 | `M4FortressV3` (`M4_FORTRESS_V3`) | `M4F3` | `M4_FortressV3` | `UNIVERSE_18` (`18`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`, `KEEP_30M`) | `-` | `120` | `On` | `Off` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |
| 9 | `M4TargetV3` (`M4_TARGET_V3`) | `M4V3` | `M4_TargetV3` | `UNIVERSE_18` (`18`) | `TargetMtmAll` (`NET_50_50` + Carve-Out) | `100/100/100/100` | `120` | `On` | `On` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |
| 10 | `M4TargetV4` (`M4_TARGET_V4`) | `M4V4` | `M4_TargetV4` | `UNIVERSE_18` (`18`) | `TargetMtmAll` (`NET_50_50` + Carve-Out) | `300/300/100/100` | `120` | `On` | `On` | `12.00 bps` | `L0,L1` (`No 2A/2B`) | `[1T]` |

Fuentes de la matriz: `src/domain/arms/mod.rs:219-276`, `src/domain/arms/m3_sprt_bounded.rs`, `src/domain/arms/m3_cycle_variants.rs`, `src/domain/arms/m5_heavy_variants.rs`, `src/domain/arms/m4_m2_steroids_18.rs`, `src/domain/arms/fortress_v3_variants.rs`, `src/domain/arms/target_cycle_variants.rs`, `src/application/ablation_vault.rs:163-178` (`BG-01` restringido a `Tier100`), `scripts/web_observatory/__init__.py:11-39`.

### 4.2 Los `17` Diferenciales Causales Pareados (`AblationSummary` / `CAUSAL_DIFF_SPECS`)

Definidos en `src/application/ablation_metrics_diffs.rs:29-62,122-138` y `scripts/web_observatory/__init__.py:57-75` (cada diferencial evaluado en `4` tiers = `68` tuplas pareadas):

| # | Campo `summary` (`JSON`) | Expresion Causal (`A - B`) | Proposito Experimental |
|---:|---|---|---|
| 1 | `m3_v2_minus_m3_ref` | `M3CycleV2 - M3Ref` | Efecto `CycleV2 + H1200 + VolCap` sobre `M3_11` |
| 2 | `m3_v3_minus_m3_v2` | `M3TargetV3 - M3CycleV2` | `TargetMtmAll (+1%)` vs `CycleV2` en `M3_11` |
| 3 | `m3_v3_minus_m3_ref` | `M3TargetV3 - M3Ref` | `TargetMtmAll (+1%)` vs `Ref` en `M3_11` |
| 4 | `m5_heavy_v2_minus_m5_heavy_ref` | `M5HeavyCycleV2 - M5HeavyRef` | Efecto `CycleV2 + H1200 + VolCap` en `M5_HEAVY_17` |
| 5 | `m5_heavy_v3_minus_m5_heavy_v2` | `M5HeavyTargetV3 - M5HeavyCycleV2` | `TargetMtmAll (+1%)` vs `CycleV2` en `M5_HEAVY_17` |
| 6 | `m5_heavy_v3_minus_m5_heavy_ref` | `M5HeavyTargetV3 - M5HeavyRef` | `TargetMtmAll (+1%)` vs `Ref` en `M5_HEAVY_17` |
| 7 | `m5_heavy_v2_minus_m3_v2` | `M5HeavyCycleV2 - M3CycleV2` | Expansion `17p vs 11p` bajo `CycleV2` |
| 8 | `m5_heavy_v3_minus_m3_v3` | `M5HeavyTargetV3 - M3TargetV3` | Expansion `17p vs 11p` bajo `TargetMtmAll (+1%)` |
| 9 | `m5_heavy_ref_minus_m3_ref` | `M5HeavyRef - M3Ref` | Expansion `17p vs 11p` bajo `Ref` |
| 10 | `m4_fortress_v3_minus_m4_ref` | `M4FortressV3 - M4Ref` | `Fortress V3 (CycleV2 + A2.4)` vs `Ref` en `18p` |
| 11 | `m4_v3_minus_m4_fortress_v3` | `M4TargetV3 - M4FortressV3` | `TargetMtmAll (+1%) + EXP_05` vs `CycleV2` (con `A2.4`) |
| 12 | `m4_v3_minus_m4_ref` | `M4TargetV3 - M4Ref` | `TargetMtmAll (+1%) + A2.4 + EXP_05` vs `Ref` en `18p` |
| 13 | `m4_v4_minus_m4_fortress_v3` | `M4TargetV4 - M4FortressV3` | `TargetMtmAll (+3%/+1%) + EXP_05` vs `Fortress V3` |
| 14 | `m4_v4_minus_m4_v3` | `M4TargetV4 - M4TargetV3` | Umbral `300 bps` vs `100 bps` en `Tier100/200` (`M4`) |
| 15 | `m4_v4_minus_m4_ref` | `M4TargetV4 - M4Ref` | `TargetMtmAll (+3%/+1%) + A2.4 + EXP_05` vs `Ref` |
| 16 | `m4_ref_minus_m3_ref` | `M4Ref - M3Ref` | Control `UNIVERSE_18` vs `M3_11` en `Ref` |
| 17 | `m4_fortress_v3_minus_m3_v2` | `M4FortressV3 - M3CycleV2` | `M4 Fortress V3` vs `M3 CycleV2` |

---

## 5. Evidencia de Compilacion y Certificacion

Resumen de compuertas verificadas pre-documentacion (stdout completo adjunto en el resumen de operador tras el cierre final de Gate 3):

| Gate | Verificacion / Comando | Resultado Verificado | Alcance / Invariantes |
|---|---|---|---|
| **Gate 1** | `cargo fmt --all -- --check` & `cargo clippy --all-targets -- -D warnings` | `PASS` (`0` warnings) | `77` archivos `src/` + `21` crates `tests/` |
| **Gate 1** | `cargo test --all-targets` (`23` binarios Rust) | `138 passed / 0 failed` | Incluye `tests/v43_d_target_v3_v4_and_exp05_tests.rs` (`T1..T5`) y todas las suites previas |
| **Gate 1** | `cargo build --release --bin vortex-alfa` | `PASS` | Binario release compilado para E2E y despliegue |
| **Gate 2** | `python -B scripts/vortex_alfa4_telegram.py --self-test` | `11` alertas `PASS` | Cobertura alertas Tier100 (`CycleV2`, `TargetV3/V4`, `FortressV3`, `DirDrift`) |
| **Gate 2** | `python -B -m unittest discover -s scripts/tools -p "test_*.py"` | `55 passed` | Integracion, Telegram, retrocompat `V4.1`/`V4.2.1`, feeder, selector y observatory tools |
| **Gate 2** | `python -B -m unittest scripts/web_observatory/test_v4_web_observatory.py` | `4 passed`, `tracemalloc = 2.119 MiB` | `< 25 MiB` budget; payload `10x4=40`, `17` diffs, `M_cum=338`, `t_crit=4.1766` |
| **Gate 2** | `python -B scripts/tools/certify_v4_e2e.py --offline-only` | `Cert A + Cert C Chaos 1..4 PASS` | `target_mtm_flushes = 16`, `drift_e8 = 0`, `tracemalloc = 1.482 MiB` (`< 25 MiB`), `Chaos 1..4` (`bash -n` 3 scripts, `--dry-run`, `git archive` limpio) |

---

## 6. Handoff Operativo (Local-Only / Zero-Deploy)

- **Estado git y aislamiento**:
  - Rama activa `feat/v43-chassis` con `HEAD` `e89f134` intacto (solo cambios locales; cero `git push`, cero despliegue remoto).
  - Cero diffs en archivos restringidos: `Cargo.toml`, SSOT estadistico/contable (`stats.rs`, `normal_dist.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`, `ablation_ledger.rs`), `scripts/research/` y snapshots congelados `data_local/` (`audit_v41_eof_final/`, `audit_v421_72h/`, `audit_v421_89h/`) permanecen intactos.
  - Retrocompatibilidad `V4.1` / `V4.2.1` preservada en el observatorio web (`scripts/web_observatory/vault_store.py:229` `has_historical_symbol` sobre `seen_symbols` / `mid_history_by_sym`; `scripts/web_observatory/vault_history.py:74` `_HIST_VAULT_DIR_RE`; campos `#[serde(default)]` en structs Rust).

- **Comandos exactos de activacion para el operador** (fuente: `deploy/v4/install_v4_tokio.sh`, `deploy/v4/run_v4_168h.sh`, `deploy/v4/run_v4_web.sh`, `deploy/v4/vortex-alfa4-*.service`):

```bash
# 1. Validacion de sintaxis y preflight dry-run (solo lectura)
bash -n deploy/v4/install_v4_tokio.sh deploy/v4/run_v4_168h.sh deploy/v4/run_v4_web.sh
bash deploy/v4/install_v4_tokio.sh --dry-run --repo-dir . --skip-build

# 2. Instalacion en host objetivo (requiere .env chmod 600 con TELEGRAM_BOT_TOKEN/CHAT_ID, NTP=yes, >= 5 GiB libres)
bash deploy/v4/install_v4_tokio.sh --repo-dir /home/ubuntu/vortex-alfa-4

# 3. Arranque manual 168h Single-Shot (PROHIBIDO ejecutar `systemctl enable` sobre vortex-alfa4-168h.service)
sudo systemctl start vortex-alfa4-168h.service
sudo systemctl start vortex-alfa4-web.service vortex-alfa4-tg.service

# 4. Tunel SSH loopback y chequeos del Observatorio Web (127.0.0.1:8794 -> /, /matrix, /legacy)
ssh -N -L 8794:127.0.0.1:8794 ubuntu@sniper-tokio-4
curl -s http://127.0.0.1:8794/health

# 5. Parada limpia anticipada (SIGINT al wrapper -> EOF al feeder -> close_all_eof_mtm() + flush 10 bovedas)
sudo systemctl stop vortex-alfa4-tg.service vortex-alfa4-web.service vortex-alfa4-168h.service
```
