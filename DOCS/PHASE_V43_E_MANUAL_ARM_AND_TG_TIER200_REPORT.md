# VORTEX-ALFA-4.3 — Fase 4.3-E: Brazo Manual #11 (`M4Manual`), Controles Web `:8794` y Migracion Telegram a `Tier200` (`$200 -> $300`)

**Estado:** `PASS` | **Rama:** `feat/v43-chassis` (sobre `b6400df`) | **Modo:** `LOCAL-ONLY / ZERO-DEPLOY` (`0 git commit`, `0 git push`)

---

## 1. Resumen Ejecutivo, Matriz `11 x 4 = 44` e Inventario de Archivos

La Fase 4.3-E extiende la matriz aislada de simulacion paper-live de VORTEX-ALFA-4.3 de `10` a **`11` brazos x `4` tiers = `44` portafolios** sobre la union canonica de `24` simbolos WS sin alterar ni el universo de alimentacion (`scripts/live_feeder_bybit.py` = `0 B` diff), ni las dependencias (`Cargo.toml` = `3` crates, `0` dev-deps), ni los directorios congelados (`data_local/`, `scripts/research/`, `sniper-tokio*`).

- **Brazo #11 [`M4Manual` (`M4M`, baul `M4_Manual`)]:** opera sobre `UNIVERSE_18` con capas defensivas y microestructura estandar activas (TP dinamico `(0.60 * sigma_60s).clamp(10, 16)`, `BreakevenDecay 8h`, `Hyper1200`, `VolCap 120`, `StormShield A2.4` `72/40` bps, `EXP_05_DIR_DRIFT` `+-600/+-300` bps 6h), y **desactiva toda automatizacion de ciclo/cierre macro** (`CycleV2 = false`, `TargetV3/V4 = None`, `PruneEmergency L2A/L2B = false`, `is_manual_arm() = true`).
- **Control Manual Exclusivo:** mediante cola atomica externa (`--manual-cmd-dir <PATH>`, desactivada por defecto) y botones dedicados en el Observatorio Web `:8794` (`POST /api/manual/close-position` y `POST /api/manual/close-cycle`), el operador puede ejecutar cierres manuales `1-a-1` con cooldown de `30 min` (`1_800_000_000_000 ns`) sobre `(symbol, side)` o cierres totales de ciclo con `Carve-Out + NET_50_50` y `global_max_abs_drift_e8 == 0`.
- **Contabilidad Estadistica Actualizada:** `M_CUM_REF = 339` (`t_crit = 4.1773`, Acklam alpha = `0.01`) y **`19` diferenciales causales x `4` tiers = `76` tuplas**, sumando `m4_manual_minus_m4_ref` y `m4_manual_minus_m4_fortress_v3`.
- **Migracion Telegram `Tier200`:** el notificador y su unidad `systemd` pasan a `--tiers Tier200 --tp-tier Tier200 --heartbeat-secs 0` con `8` brazos activos en `--include-tp-arm` (`M4Manual` incluido, `3` `Ref` silenciados), meta escalada a `$200 -> $300` (`+50%`) con calculo anti-doble-conteo `OpWallet + uPnL + VaultLocked`, y alertas inmediatas para `ManualPositionClose` y `ManualCycleFlush`.

### Tabla Canonica de los `11` Brazos (`M3 -> M5 -> M4`, `4` Tiers = `44` Portafolios)

| # | ArmId | Short | Baul | Universo | Ciclo / Target / Control | A2.4 & DirDrift | Prune L2A/L2B | `TP` en TG Default |
|---:|---|---|---|---|---|---:|---:|---:|
| 1 | `M3Ref` | `M3R` | `M3_Ref` | `M3_11` | `OptA+` (sin ciclo) | No / No | Si | Silenciado |
| 2 | `M3CycleV2` | `M3V2` | `M3_CycleV2` | `M3_11` | `CycleFlushV2` (24h/35%) | No / No | No | Activo (`Tier200`) |
| 3 | `M3TargetV3` | `M3V3` | `M3_TargetV3` | `M3_11` | `TargetMtmAll` (`+1.0%` ALL) | No / No | No | Activo (`Tier200`) |
| 4 | `M5HeavyRef` | `M5R` | `M5_Heavy_Ref` | `M5_HEAVY_17` | `OptA+` (sin ciclo) | No / No | Si | Silenciado |
| 5 | `M5HeavyCycleV2` | `M5V2` | `M5_Heavy_CycleV2` | `M5_HEAVY_17` | `CycleFlushV2` (24h/35%) | No / No | No | Activo (`Tier200`) |
| 6 | `M5HeavyTargetV3` | `M5V3` | `M5_Heavy_TargetV3` | `M5_HEAVY_17` | `TargetMtmAll` (`+1.0%` ALL) | No / No | No | Activo (`Tier200`) |
| 7 | `M4Ref` | `M4R` | `M4_Ref` | `UNIVERSE_18` | `OptA+` (sin ciclo) | No / No | Si | Silenciado |
| 8 | `M4FortressV3` | `M4F3` | `M4_FortressV3` | `UNIVERSE_18` | `CycleFlushV2 + A2.4` | Si / No | No | Activo (`Tier200`) |
| 9 | `M4TargetV3` | `M4V3` | `M4_TargetV3` | `UNIVERSE_18` | `TargetMtmAll + A2.4 + DD` (`+1.0%` ALL) | Si / Si | No | Activo (`Tier200`) |
| 10 | `M4TargetV4` | `M4V4` | `M4_TargetV4` | `UNIVERSE_18` | `TargetMtmAll + A2.4 + DD` (`+3%`/`+1%`) | Si / Si | No | Activo (`Tier200`) |
| 11 | `M4Manual` | `M4M` | `M4_Manual` | `UNIVERSE_18` | **Manual Exclusivo (`1-a-1` + `CycleFlush`)** | Si / Si | No | **Activo (`Tier200`)** |

### Inventario de Propiedad Disjunta (Agentes 0..4)

| Agente | Rol | Archivos Creados / Actualizados |
|---|---|---|
| Agente 0 | Arquitecto Rust, `ArmId` #11 & CLI | `src/domain/signals/ablation_enums.rs`, `src/domain/arms/{mod.rs,manual_variant.rs}`, `src/domain/cycle_flush{,_types}.rs`, `src/interfaces/cli_paper_live.rs`, `src/application/{mod.rs,ablation_runner.rs,ablation_runner_step.rs}` |
| Agente 1 | Motor Manual, Cooldown `30m`, `BG-01` & Metricas | `src/application/ablation_manual_{state,parse,vault,cmd}.rs`, `src/application/ablation_policy{,_ops}.rs`, `src/application/ablation_bg01_tracker.rs`, `src/application/ablation_vault{,_events}.rs`, `src/application/ablation_metrics_diffs.rs` |
| Agente 2 | Web `:8794`, Telegram `Tier200` & `deploy/v4/` | `scripts/web_observatory/{manual_cmd.py,__init__.py,http_server.py,ui_*.py,vault_*.py}`, `scripts/vortex_paper_ablation_web.py`, `scripts/vortex_alfa4_telegram.py`, `deploy/v4/{run_v4_168h.sh,run_v4_web.sh,install_v4_tokio.sh,vortex-alfa4-*.service}` |
| Agente 3 | QA Adversarial Rust, Python & E2E/Chaos | `tests/v43_e_manual_arm_and_controls_tests.rs`, suites Rust existentes (`11x4`/`M_CUM_REF=339`), `scripts/web_observatory/test_v4_web_observatory.py`, `scripts/tools/{certify_v4_e2e.py,test_v4_telegram.py,test_v4_web_observatory.py,test_v4_integration.py,test_py_c02_c03_fixes.py}` |
| Agente 4 | Escriba Forense `DOCS/` | `DOCS/PHASE_V43_E_MANUAL_ARM_AND_TG_TIER200_REPORT.md`, `DOCS/INDEX.md` (`+1` fila activa) |

---

## 2. Arquitectura Rust, 4 Leyes D y Contratos `#[repr(C)]` `size_of`

1. **Separacion Modular (`MAX_SRC_LINES <= 350`):** para preservar la holgura de `ablation_runner.rs` (`343/350` L) y de `ablation_vault*.rs`, toda la maquinaria manual se encapsulo en 4 submodulos dedicados en `src/application/` (`ablation_manual_state.rs`, `ablation_manual_parse.rs`, `ablation_manual_vault.rs`, `ablation_manual_cmd.rs`) y `src/domain/arms/manual_variant.rs`.
2. **Invariantes `4 Leyes D`:**
   - **Dependencias:** `Cargo.toml` intacto con `3` dependencias (`thiserror`, `serde`, `serde_json`), `0` dev-dependencies, `0 B` de diff.
   - **Tamano de codigo fuente:** `TOTAL_SRC_RS = 82`, `MAX_SRC_LINES = 343 <= 350`, `FILES_OVER_350 = 0`.
   - **Seguridad e integridad:** `FORBIDDEN_SRC_HITS = 0` (`0` `unsafe`, `unwrap`, `expect`, `panic!`, `todo!`, `unimplemented!`, `#[allow(dead_code)]`).
   - **Cero allocs en hot path y drift nulo:** aritmetica entera exacta `i128` E8 con `global_max_abs_drift_e8 == 0` en todas las ejecuciones.

### Top-10 Archivos Rust (`src/**/*.rs`) y Aserciones `size_of` Estables

- **Top-10 lineas `src/**/*.rs`:** `ablation_runner.rs` (`343`), `ablation_manual_state.rs` (`342`), `domain/types.rs` (`331`), `ablation_flight_recorder.rs` (`331`), `ablation_market_1m.rs` (`330`), `ablation_signals.rs` (`327`), `ablation_vault_summary.rs` (`326`), `ablation_vault_events.rs` (`326`), `ablation_trade_traj.rs` (`322`), `ablation_cycle_flush.rs` (`322`).
- **Aserciones compile-time (`const _: () = assert!(...)`) y runtime verificadas en `tests/v43_e_manual_arm_and_controls_tests.rs`:**
  - `size_of::<ManualCycleState>() == 128 B` (`#[repr(C)]`)
  - `size_of::<ManualCooldownTable>() == 1024 B` (`[i64; 64][2]` sin heap para cooldown `(symbol, side)`)
  - `size_of::<ManualCmdDedupRing>() == 2088 B` (anillo fijo `[u64; 256]` + metadatos FIFO)
  - `size_of::<Bg01ArmTray>() <= 20_480 B` y `size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 225_280 B` (`ArmId::COUNT == 11`, `BG-01 [1T]` emitiendo en `Tier100` de los `11` brazos)
  - `MANUAL_COOLDOWN_NS == 1_800_000_000_000` (`1800 s` = `30 min`) y `MANUAL_POLL_INTERVAL_NS == 1_000_000_000` (`1 Hz`).

---

## 3. Protocolo de Cola Atomica, Candado Duro y Observatorio Web (`:8794`)

1. **Cola Atomica Desacoplada (`--manual-cmd-dir`):**
   - El servidor web (`scripts/web_observatory/manual_cmd.py`, `203 <= 220` L) valida estrictamente los cuerpos `POST` (tamano maximo `MAX_MANUAL_BODY_BYTES = 4096` bytes), verifica `cmd_id` monotono de `18` digitos (`u64`), escribe `<cmd_id>.json.tmp`, invoca `flush() + os.fsync(fd)` y promueve atomicamente con `os.replace(tmp, final)` fuera de `vault_dir` (`_is_inside_dir` rechazado con `HTTP 400`).
   - El binario Rust sondea `--manual-cmd-dir` a `1 Hz` (`MANUAL_POLL_INTERVAL_NS`), ordena entradas `.json`, parsea el comando, deduplica `cmd_id` contra `ManualCmdDedupRing` (`[u64; 256]`) y **elimina inmediatamente el archivo `.json`** de la cola antes o inmediatamente al consumir.
2. **Semantica de Comandos y Contabilidad Exacta `i128` E8:**
   - **`ManualPositionClose` (`POST /api/manual/close-position`):** localiza unicamente la posicion abierta solicitada (`(arm="M4Manual", tier, symbol, side, optional trade_id)`), ejecuta cierre via **Taker** al BBO ejecutable actual + fee VIP-0 `ceil` en `i128` E8 con `exit_queue_wait_ms = 0`, registra en `M4_Manual/trades.jsonl` con `ExitReason::ManualPositionClose`, arma cooldown exclusivo de `1,800 s` (`30 min`) sobre `(symbol, side)` en ese tier de `M4Manual` (`ablation_policy.rs` / `ablation_policy_ops.rs` bloquea re-entrada en `t+60s` y la habilita en `t+1801s`), deja intactas las demas posiciones abiertas, fuerza flush inmediato de `latest_state.json` y emite `manual_command_ack` en `M4_Manual/events.jsonl`.
   - **`ManualCycleFlush` (`POST /api/manual/close-cycle`):** cancela ordenes pendientes en FIFO del tier en `M4Manual`, cierra el `100%` de posiciones abiertas via **Taker** (`ExitReason::ManualCycleFlush`, `active_slots == 0`, `uPnL == 0`), amortiza `liq_debt_e8` (`Carve-Out`), aplica reparto `NET_50_50` sobre `max(0, W_op_post - max(W_0, cycle_start_w_op_e8))` (con `0%` transferido a `VaultLocked` cuando `W_op_post <= W_0`), incrementa `cycles_completed += 1`, actualiza `cycle_start_w_op_e8 = max(W_0, W_op_post_sweep)`, reinicia `cycle_start_ts_ns = now_ns` y `cycle_realized_net_e8 = 0`, fuerza flush inmediato de `latest_state.json` y emite `cycle_flush` (`variant = "Manual"`) + `manual_command_ack`.
3. **Candado Duro Multi-Capa (`arm != "M4Manual"`):**
   - Web API: cualquier `arm != "M4Manual"`, tier fuera de `VALID_TIERS = {Tier100, Tier200, Tier1000, Tier2000}`, simbolo/lado/campo inesperado -> **`HTTP 400`** con `0` archivos escritos en disco (`HTTP 503` si `--manual-cmd-dir` no esta habilitado).
   - Motor Rust: comando externo dirigido a `M3CycleV2`, `M4TargetV3`, etc., o `cmd_id` duplicado o posicion inexistente -> **`0` mutaciones en wallets/posiciones**, `0` panics, evento `manual_command_rejected` con motivo exacto y eliminacion del archivo.
4. **Observatorio Web `:8794` (`0` CDNs, Stdlib Puro):**
   - `WEB_PY_FILES = 23`, `MAX_WEB_PY_LINES = 445 <= 450` (`WEB_OVER_450 == 0`), `M_CUM_V4 = 339`, `T_CRIT_V4 = 4.1773`, matriz `/` y `/matrix` en `11x4 = 44` (`11&times;4`), `0` tokens purgados V4.0/`M1`/`CycleV1`, retrocompatibilidad V4.1 (`9` baules) y V4.2.1 (`11` baules) intacta.
   - Botones `"Cerrar"` (`1-a-1` en posiciones abiertas) y `"Cerrar Ciclo"` (en tarjetas/matriz `/matrix` y `/`) renderizados **exclusivamente cuando `arm === "M4Manual"`** (nunca en los `10` brazos automaticos), protegidos por `window.confirm(...)` antes del `POST` y con refresco automatico a los `1500 ms`.

---

## 4. Migracion de Telegram a `Tier200` (`$200 -> $300`) y Hardening `deploy/v4/`

- **Configuracion por defecto (`scripts/vortex_alfa4_telegram.py`) y `deploy/v4/vortex-alfa4-tg.service`:**
  - `--tiers Tier200 --tp-tier Tier200 --heartbeat-secs 0`
  - `--include-tp-arm M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual` (`8` brazos activos; `M3Ref`, `M5HeavyRef`, `M4Ref` silenciados en TP normal).
  - Silenciamiento estricto de `Tier100`, `Tier1000` y `Tier2000` bajo el contrato por defecto (`0` leaks).
- **Meta de Progreso `$200 -> $300` (`+50%` en `Tier200`):**
  - Calculo anti-doble-conteo `E_total_MTM = OpWallet + uPnL + VaultLocked` (`compute_portfolio_mtm_e8`, ignorando `equity_mtm_e8` precomputado si difiere), disparando `🏆 META $200 -> $300 ALCANZADA` una sola vez por brazo y persistido atomicamente en `v4_tg_state.json` (`hit_300_arms`).
- **Alertas Manuales Inmediatas:**
  - `ManualPositionClose`: `🖐️ MANUAL POSITION CLOSE (1-a-1 | Cooldown 30m) | M4M | M4Manual ($200) | <SYM> <SIDE>` con `Wallet`, `Vault`, `Neto`, `uPnL` y `MTM`.
  - `ManualCycleFlush`: `🧰 MANUAL CYCLE FLUSH (#N) | M4M | M4Manual ($200 Tier200)` con `debt_paid`, `liq_debt`, `vault_swept`, `Capital compuesto`, `OpWallet` y `drift_e8=0`.
- **Servicios `deploy/v4/` (Zero-Deploy, sin ejecutar en produccion):**
  - `deploy/v4/run_v4_168h.sh`: crea y cablea `--manual-cmd-dir "${VORTEX_MANUAL_CMD_DIR:-data_local/v4_manual_cmds}"`.
  - `deploy/v4/run_v4_web.sh`: autodetecta y pasa `--manual-cmd-dir` a `scripts/vortex_paper_ablation_web.py`.
  - `deploy/v4/vortex-alfa4-web.service`: define `Environment=VORTEX_MANUAL_CMD_DIR=data_local/v4_manual_cmds`, mantiene `ReadOnlyPaths=/home/ubuntu/vortex-alfa-4/data_local` y habilita unicamente `ReadWritePaths=/home/ubuntu/vortex-alfa-4/data_local/v4_manual_cmds`.
  - `deploy/v4/vortex-alfa4-tg.service`: `ExecStart` actualizado a `--tiers Tier200 --tp-tier Tier200 --heartbeat-secs 0` y los `8` brazos activos en `--include-tp-arm`.

---

## 5. Resumen de Verificacion (Compuertas 1, 2 y 3)

| Compuerta | Alcance Verificado | Resultado Observado |
|---|---|---|
| **Gate 1 (Rust)** | `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --all-targets`, `cargo build --release --bin vortex-alfa` | **PASS (`0` warnings, `144/144` tests across `22` integration suites incl. `6/6` en `v43_e_manual_arm_and_controls_tests`, release `0.16s`)** |
| **Gate 2 (Python & E2E)** | `vortex_alfa4_telegram.py --self-test`, `unittest discover scripts/tools`, `scripts/web_observatory/test_v4_web_observatory.py`, `certify_v4_e2e.py --offline-only` | **PASS (`13` TG Tier200 alerts, `56/56` tools `OK` [62.82s], `5/5` web `OK` `2.315 MiB`, `Cert A PASS` `1.637 MiB`, `Cert C PASS` Chaos 1..4 `1.240 MiB`, `0 FAIL`, `0 ERROR`)** |
| **Gate 3 (Leyes D & Higiene)** | Tamanos `src/**/*.rs` & web `.py`, tokens prohibidos, diffs protegidos, BOM/CRLF/`__pycache__`, peso reporte y git clean | **PASS (`TOTAL_SRC_RS=82`, `MAX_SRC_LINES=343 <= 350`, `FILES_OVER_350=0`, `WEB_PY_FILES=23`, `MAX_WEB_PY_LINES=445 <= 450`, `WEB_OVER_450=0`, `FORBIDDEN_SRC_HITS=0`, `BOM=0`, `CRLF=0`, `PYCACHE=0`, diffs protegidos `= 0 B`)** |

---

## 6. Checklist de Entrega (`LOCAL-ONLY / ZERO-DEPLOY`)

- [x] **Brazo #11 `M4Manual`** integrado en orden canonico `M3 -> M5 -> M4` (`11 x 4 = 44`, `M_CUM_REF = 339`, `t_crit = 4.1773`, `19` diferenciales, `BG-01 [1T]` `11` brazos, `drift_e8 == 0`).
- [x] **Cola manual atomica + Web `:8794`** validados E2E contra el binario `--release` real (cierre `1-a-1` con cooldown `30m`, `ManualCycleFlush`, y rechazo `HTTP 400` / evento `manual_command_rejected` ante intentos sobre brazos automaticos).
- [x] **Telegram migrado a `Tier200`** (`$200 -> $300`) y manifiestos `deploy/v4/` sincronizados con `ReadWritePaths` acotado exclusivamente a `data_local/v4_manual_cmds`.
- [x] **Integridad Zero-Deploy:** `0` commits, `0` pushes (`HEAD = b6400df`), `0 B` de diff en `Cargo.toml`, `Cargo.lock`, `scripts/live_feeder_bybit.py`, `data_local/` y `scripts/research/`, `0` `__pycache__`, reporte `<= 32 KiB` y `+1` fila en `DOCS/INDEX.md`.
