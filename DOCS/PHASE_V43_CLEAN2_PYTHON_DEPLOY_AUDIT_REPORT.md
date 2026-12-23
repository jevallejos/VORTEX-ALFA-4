# VORTEX-ALFA-4.3 — Fase 4.3-CLEAN-2: Auditoría Forense, O(1) RAM, Descompresión e Higiene de Python y `deploy/v4/`

> **Estado**: `PASS (Zero Behavior Change)` | **Base**: `main` (`49498e9`, post-4.3-CLEAN-1) | **Alcance**: `scripts/**/*.py`, `deploy/v4/*`, `DOCS/` | **Rutas Protegidas (`0 B` diff)**: `src/**`, `tests/**`, `Cargo.*`, `data_local/**`, `scripts/research/**` | **Web Python (`scripts/web_observatory/*.py`)**: `37` archivos (`MAX_WEB_PY_LINES = 384 <= 400`, `390 <= 400` incl. `vortex_paper_ablation_web.py`, `WEB_OVER_400 = 0`, `WEB_OVER_450 = 0`) | **Higiene AST**: `0` bare `except:`, `0` `pass` silencioso en prod/web, `0` `getattr(..., 'literal')`, `0` imports sin uso en prod/web, `0` CDNs | **Invariantes**: `14 x 4 = 56`, `24` símbolos, `M_CUM_REF = 342`, `t_crit = 4.1793`, `global_max_abs_drift_e8 = 0`, `8` brazos TG activos + `6` silenciados, `6` unidades/scripts `deploy/v4/` intactos

---

## 1. Inventario Antes vs Después (`scripts/` y `deploy/v4/`)

### 1.1 Resumen Cuantitativo y Top-10 en `scripts/web_observatory/*.py`

- **Módulos `scripts/web_observatory/*.py`**: `29 -> 37` archivos (`9,033` L totales; `8` módulos nuevos extraídos, `WEB_OVER_400 = 0`, `WEB_OVER_450 = 0`):
  - Nuevos (`8`): `vault_io.py` (`151` L), `status_enricher.py` (`175` L), `vault_history_diffs.py` (`148` L), `vault_queries.py` (`86` L), `ui_common_meta.py` (`94` L), `ui_matrix_css.py` (`137` L), `_test_v43_fixtures.py` (`199` L), `test_v4_clean2_o1_hygiene.py` (`270` L).
- **`MAX_WEB_PY_LINES`**: `445` (`test_v4_web_observatory.py`) -> `384` (`ui_common_js.py`) dentro de `scripts/web_observatory/*.py`, y `390` (`scripts/vortex_paper_ablation_web.py`) contando los `38` archivos web Python auditados por [`scripts/tools/certify_v4_e2e.py`](../scripts/tools/certify_v4_e2e.py).
- **Top-10 archivos más largos en `scripts/web_observatory/*.py`**:
  1. `384` L — [`scripts/web_observatory/ui_common_js.py`](../scripts/web_observatory/ui_common_js.py) (antes `415` L)
  2. `376` L — [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) (antes `424` L)
  3. `374` L — [`scripts/web_observatory/vault_trades_query.py`](../scripts/web_observatory/vault_trades_query.py) (antes `302` L; streaming O(k) top-K)
  4. `373` L — [`scripts/web_observatory/ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) (antes `377` L)
  5. `365` L — [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) (antes `393` L)
  6. `324` L — [`scripts/web_observatory/manual_cmd.py`](../scripts/web_observatory/manual_cmd.py) (antes `309` L)
  7. `321` L — [`scripts/web_observatory/klines_cache.py`](../scripts/web_observatory/klines_cache.py) (antes `320` L)
  8. `309` L — [`scripts/web_observatory/vault_arm_cache.py`](../scripts/web_observatory/vault_arm_cache.py) (antes `297` L)
  9. `298` L — [`scripts/web_observatory/vault_records.py`](../scripts/web_observatory/vault_records.py) (antes `409` L)
  10. `295` L — [`scripts/web_observatory/ui_operator_controls.py`](../scripts/web_observatory/ui_operator_controls.py) (`295` L)

### 1.2 Delta Antes vs Después por Capa (`scripts/` y `deploy/v4/`)

| Archivo | Antes | Después | Delta | Propósito |
|---|---:|---:|---:|---|
| `scripts/web_observatory/test_v4_web_observatory.py` | 445 | 241 | -204 | Descompresión `<= 400` L extrayendo `_test_v43_fixtures.py` (`199` L) |
| `scripts/web_observatory/http_server.py` | 416 | 273 | -143 | Extrae `_enrich_status`/`_build_audit_json` a `status_enricher.py` (`175` L); reemplaza `getattr` |
| `scripts/web_observatory/vault_history.py` | 413 | 287 | -126 | Extrae síntesis/diffs históricos a `vault_history_diffs.py` (`148` L) |
| `scripts/web_observatory/ui_matrix.py` | 408 | 263 | -145 | Extrae CSS `/matrix` a `ui_matrix_css.py` (`137` L) |
| `scripts/web_observatory/vault_records.py` | 409 | 298 | -111 | Extrae `_JsonlTail`/`_read_json_cached`/coerción a `vault_io.py` (`151` L) |
| `scripts/web_observatory/vault_store.py` | 424 | 376 | -48 | Extrae `build_arm_fifo_curve`/`build_klines_context` a `vault_queries.py` (`86` L) + tope `_market_bars_by_sym` |
| `scripts/web_observatory/ui_common_js.py` | 415 | 384 | -31 | Consume `UI_CONSTANTS_JS` desde `ui_common_meta.py` (`94` L) + helpers UI compartidos |
| `scripts/web_observatory/ui_app_js.py` | 393 | 365 | -28 | Elimina `DIFF_SPECS` duplicado y reutiliza `fmtTargetPct`/`renderManualCycleBtn`/`fmtF15Summary` |
| `scripts/web_observatory/ui_styles.py` | 208 | 184 | -24 | Reutiliza `SHARED_BADGE_CSS` desde `ui_common_meta.py` |
| `scripts/web_observatory/vault_trades_query.py` | 302 | 374 | +72 | Streaming O(k) en disco (`_HeapItem`, `_push_topk`, `_AggState`, `_MAX_STREAM_TOPK=5000`) |
| `scripts/web_observatory/manual_cmd.py` | 309 | 324 | +15 | Escritura atómica vía `tempfile.mkstemp` + cierre/unlink seguro en fallo + retry Windows |
| `scripts/web_observatory/vault_arm_cache.py` | 297 | 309 | +12 | Topes O(1) en `prune_by_pos` (`<= 512`), `event_counts` (`<= 256`) y `mid_history_by_sym` (`<= 128`) |
| `scripts/vortex_paper_ablation_web.py` | 411 | 390 | -21 | `PilotStateStore._hourly_samples` `deque(maxlen=2048)`, `0` bare/silent `except`, compactación `<= 400` L |
| `scripts/live_feeder_bybit.py` | 1,669 | 1,753 | +84 | Cleanup `StdlibWebSocket.close()`, `pinger` robusto, señales POSIX + `--max-secs 0` limpio, 0 `pass` |
| `scripts/vortex_alfa4_telegram.py` | 2,319 | 2,415 | +96 | Estado `v4_tg_state.json` acotado O(1) (`4096/512/256/64/2048`), dirty-write skip, 0 `pass`/literal `getattr` |
| `scripts/tools/certify_v4_e2e.py` | 1,238 | 1,240 | +2 | `except` tipado + `continue` en `_wait_web_ready`; reemplaza literal `getattr` en `_process_rss_mib` |
| `scripts/tools/test_v4_{integration,telegram,web_observatory}.py` | 6,015 | 6,015 | 0 | Normalización de nombres de 4 símbolos de test/fixture (`14` arms / `56` portfolios) sin alterar aserciones |
| `deploy/v4/install_v4_tokio.sh` | 321 | 323 | +2 | `chmod 700 "$TMP_UNIT_DIR"` + runbook `MemoryHigh=768M / MemoryMax=1024M` y `VORTEX_MAX_SECS=0` |
| `deploy/v4/run_v4_168h.sh` | 144 | 148 | +4 | Validación numérica `VORTEX_MAX_SECS` + `chmod 755` condicionado (`!= /dev/shm`) |
| `deploy/v4/run_v4_web.sh` | 63 | 73 | +10 | Validación entera `VORTEX_WEB_PORT` (`1..65535`) + `mkdir -p` condicionado para `MANUAL_CMD_DIR` |
| `deploy/v4/vortex-alfa4-168h.service` | 35 | 35 | 0 | `Description=` alineado a modo continuo (`VORTEX_MAX_SECS=0`), `768M/1024M`, `Restart=no`, `SIGINT` |
| `deploy/v4/vortex-alfa4-tg.service` | 30 | 31 | +1 | Añadido `Environment="MALLOC_ARENA_MAX=2"` (`8` activos + `6` silenciados intactos) |
| `deploy/v4/vortex-alfa4-web.service` | 36 | 36 | 0 | Verificada limpia (127.0.0.1:8794, `ReadOnlyPaths=data_local`, `MALLOC_ARENA_MAX=2`) |

---

## 2. Tabla Forense de Hallazgos, Correcciones e Invariantes

| Hallazgo | Archivo:Linea | Correccion aplicada | Invariante preservado |
|---|---|---|---|
| `seen_critical_keys` O(N) en `mark_key` y mapas sin cota en `v4_tg_state.json` | `vortex_alfa4_telegram.py:28,43-47,478-589,612-629` | `MAX_SEEN_CRITICAL_KEYS=4096` (evicción FIFO O(1) con `_seen_set` sin re-escanear lista), `MAX_RECENT_PRUNE_EMG=512` (`_prune_oldest_ts`), `MAX_TRACKED_FILES=256` (`_bounded_file_map` priorizando `_CANONICAL_TRACKED_KEYS` de `V4_ARMS` en `v4_tg_state.json`), `MAX_HIT_300_ARMS=64` y `MAX_MANUAL_ACKS_PER_POLL=2048` (`_record_manual_ack:1445`) | Dedup exacto en reinicios y cursores canónicos de los `14` vaults intactos |
| Escritura atómica innecesaria en disco por cada poll y posible fuga de FD en error | `vortex_alfa4_telegram.py:520,531-533,630-656,1886-1913,2405-2406` | Bandera `_dirty` en `NotifierState` (`set_file_offset`/`set_file_inode`/`mark_key`/`note_prune_emg`/`mark_hit_300`/`eof_run_id`/`last_heartbeat_ts`): solo invoca `save_atomic` si `state.dirty or not state_path.exists()`; guarda `fd_owned` con `os.close(fd)` y `tmp_path.unlink(missing_ok=True)` | Cero `.tmp` huérfanos y formato JSON `version: 4` de `v4_tg_state.json` intacto |
| Variable muerta `attempt` en WS y residuos de fragmentos en reconexión/cierre | `live_feeder_bybit.py:666-672,1197-1203` | Eliminada variable muerta `attempt` en `run_bybit_feed` (mantenido `attempt` activo en retry HTTP de `fetch_bybit_specs:782`); `StdlibWebSocket.close()` limpia `_frag_chunks`, `_frag_bytes` y `_frag_opcode` | Reensamblado WS limpio sin fuga de memoria entre reconexiones |
| Errores silenciosos y wakeup en `pinger()`, señales POSIX y `/proc/self/statm` duplicado | `live_feeder_bybit.py:409-428,1226-1245,1392-1410,1549-1677` | `pinger()` Bybit/Binance espera mediante `wait_stop_or_backoff` (wakeup inmediato con `stop_event`), captura `(OSError, ConnectionError, ssl.SSLError)`, registra en `stderr`, llama `await ws.close()` y rompe el ciclo; señales POSIX vía `loop.add_signal_handler` con cleanup en `finally` y cierre limpio bajo `--max-secs 0`; helper `_read_proc_statm_rss_kib()` compartido | Apagado limpio (`SHUTDOWN`) en `SIGINT`/`SIGTERM` y evento `feeder_status` idéntico |
| Colecciones sin cota en Web Observatory (`_market_bars_by_sym`, `_jcache`, `prune_by_pos`, `event_counts`, `_hourly_samples`) | `vault_io.py:11,83-85`; `vault_records.py:27`; `vault_store.py:98`; `vault_arm_cache.py:18-19,137,257-261,282`; `vortex_paper_ablation_web.py:30,123` | `_MAX_TRACKED_SYMBOLS=128` en `_market_bars_by_sym`/`mid_history_by_sym`/`seen_symbols`; `MAX_JCACHE_ENTRIES=64` LRU FIFO en `_read_json_cached`; `_MAX_PRUNE_BY_POS=512` (evicción por timestamp más antiguo); `_MAX_EVENT_COUNT_KEYS=256`; `PilotStateStore._hourly_samples = deque(maxlen=MAX_HOURLY_SAMPLES)` (`2048`) | RAM acotada O(1) en ejecución continua (`--max-secs 0`), paridad V4.1/V4.2.1/V4.3 intacta |
| Carga completa en memoria al paginar `trades.jsonl` desde disco | `vault_trades_query.py:14,171-277,335-374` | Acumulador single-pass `_AggState` y doble heap acotado `_HeapItem`/`_push_topk` (`non_none_heap` + `none_heap`) cuando `offset + limit <= _MAX_STREAM_TOPK` (`5000`); mantiene slice completo solo para offsets `> 5000` | Paridad `100%` en ordenamiento, totales, `by_reason`, `by_symbol` y nulos al final (`tracemalloc < 25 MiB`) |
| Duplicación de metadatos UI, CSS de badges, JS de botones y helpers de store/http | `ui_common_meta.py:1-94`; `ui_matrix_css.py:5-7`; `ui_styles.py:5-7`; `ui_common_js.py:5,73-82`; `ui_app_js.py:9,50-60,106-123`; `ui_charts_js.py:38-42`; `status_enricher.py:1-175`; `vault_io.py:1-151`; `vault_queries.py:1-86`; `vault_history_diffs.py:1-148` | SSOT `UI_CONSTANTS_JS` + `SHARED_BADGE_CSS` en `ui_common_meta.py` consumidos por `ui_common_js.py`, `ui_styles.py` y `ui_matrix_css.py`; eliminación de `DIFF_SPECS` duplicado en `ui_app_js.py`; extracción de `fmtTargetPct`/`renderManualCycleBtn`/`fmtF15Summary` y reuso de `fmtPx` en `ui_charts_js.py`; separación limpia de `vault_io`, `vault_queries`, `status_enricher` y `vault_history_diffs` | Contratos HTML/CSS/JS `/`, `/matrix`, `/legacy` y JSON `/api/*` `100%` idénticos |
| `except:` silenciosos, `getattr(..., 'literal')`, riesgo `NaN`/`Inf` y `.tmp` predecible en cola manual | `certify_v4_e2e.py:182,226`; `klines_cache.py:54,297`; `http_server.py:22-37`; `vortex_alfa4_telegram.py:205,738,744,757,2385`; `bg01_metrics.py:39,48,216`; `goal_metrics.py:51-52,209-214`; `vault_records.py:277-288`; `manual_cmd.py:206-240` | `0` bare `except:`, `0` `pass` silencioso en prod/web (`logging`/reemplazo por `continue`/retorno explícito); reemplazo de `getattr` por `hasattr`/`_store_attr` (`vault_records.py:217` solo usa `getattr(self, slot)` dinámico); `0` imports sin uso; guardas `math.isfinite`; escritura atómica en `manual_cmd.py` con `tempfile.mkstemp` + cierre `fd` + `unlink` + retry Windows | Hard-lock `M4Manual`, rechazo HTTP `400`/`503` y cola atómica `v4_manual_cmds/` blindados |
| Validación débil de args/permisos en `deploy/v4/` y falta de arena cap en TG | `install_v4_tokio.sh:265,292-293`; `run_v4_168h.sh:21-24,105`; `run_v4_web.sh:16-25,60`; `vortex-alfa4-168h.service:2`; `vortex-alfa4-tg.service:13`; `vortex-alfa4-web.service:1-36` | Validación `VORTEX_MAX_SECS` regex numérica y `VORTEX_WEB_PORT` entero `1..65535` (exit `2`); `chmod 755` solo si `LIVE_MATRIX_DIR != /dev/shm`; `mkdir -p` solo si `! -d "$MANUAL_CMD_DIR"`; `chmod 700 "$TMP_UNIT_DIR"`; `Environment="MALLOC_ARENA_MAX=2"` en `vortex-alfa4-tg.service`; runbook con `MemoryHigh=768M / MemoryMax=1024M` y `VORTEX_MAX_SECS=0`; unidad web verificada limpia | Los `6` nombres `deploy/v4/*` y arranque deshabilitado (`Restart=no`) intactos |
| Test web `> 400` L, nombres obsoletos en `scripts/tools/` y cobertura O(1)/AST dedicada | `web_observatory/_test_v43_fixtures.py:1-199`; `test_v4_web_observatory.py:1-241`; `test_v4_clean2_o1_hygiene.py:1-270`; `tools/test_v4_integration.py:878`; `tools/test_v4_telegram.py:1535`; `tools/test_v4_web_observatory.py:101,605` | Fixtures compartidos en `_test_v43_fixtures.py` (`445 -> 241` L); nueva suite `test_v4_clean2_o1_hygiene.py` (`4` tests: TG `>6600` claves, Feeder O(1) + `--max-secs 0`, AST/CDN/encoding/cap `400` L, Web O(1) + paridad top-K + `tracemalloc`); renombres cosméticos `14` arms / `56` portfolios en `tools/` | `16/16` web + `56/56` tools PASS sin cambiar aserciones |

---

## 3. Evidencia de Verificación (Gates 1, 2 y 3) y Aislamiento (`0 B` Diff)

### 3.1 Aislamiento Estricto de Rutas Protegidas (`0 B` diff verificado)

- `src/**`: `0 B` diff (`91` `.rs`, `17,716` L, `MAX_SRC_LINES = 325 <= 350` en [`src/application/ablation_live_matrix.rs`](../src/application/ablation_live_matrix.rs)).
- `tests/**`: `0 B` diff (`26` suites de integración `34,483` L + `2` binarios unitarios = `28` binarios Rust, `158/158` PASS).
- `Cargo.toml` y `Cargo.lock`: `0 B` diff (`3` dependencias: `thiserror`, `serde`, `serde_json`; `0` dev-deps).
- `data_local/**`: `0 B` diff (`8` snapshots congelados: `audit_v41_eof_final` `159.38 MiB` [`39` files], `audit_v421_72h` `448.40 MiB` [`47`], `audit_v421_89h` `559.93 MiB` [`47`], `audit_v421_96h` `584.85 MiB` [`47`], `audit_v421_98h` `602.08 MiB` [`47`], `audit_v421_118h` `699.16 MiB` [`47`], `audit_v421_134h` `776.37 MiB` [`48`], `audit_v421_168h_eof` `943.22 MiB` [`61`]).
- `scripts/research/**`: `0 B` diff (`73` `.py` en labs y auditorías offline).

### 3.2 Resultados de Gates 1, 2 y 3 (observados pre-DOCS; re-verificados post-DOCS)

- **Gate 1 (Rust completo, exit `0`)**: `cargo fmt --all -- --check && cargo clippy --all-targets -- -D warnings && cargo test --all-targets` -> **`28` binarios / `158` tests passed (`0` failed, `0` ignored)**.
- **Gate 2 (Python + Telegram + Certificador E2E/Chaos, exit `0`)**:
  - `python -B scripts/vortex_alfa4_telegram.py --self-test` -> `SELF-TEST PASS (13 Tier200 alerts ...)`.
  - `python -B -m unittest discover -s scripts/tools -p "test_*.py" -v` -> **`Ran 56 tests`, `OK`** (`[RAM_BOUNDS] peak_mib=5.609 MiB`, `[RAM_BOUNDS_V43] peak_mib=1.481 MiB`).
  - `python -B -m unittest discover -s scripts/web_observatory -p "test_*.py" -v` -> **`Ran 16 tests`, `OK`** (`[TRACEMALLOC O1] peak=18.467 MiB (< 25 MiB)`, `[TRACEMALLOC] V4.3 Web Observatory peak=2.960 MiB`).
  - `python -B scripts/tools/certify_v4_e2e.py --offline-only` -> **`[CERT A PASS]`** (`web_py_files: 38`, `max_web_py_lines: 390`, `offline_e2e.tracemalloc_peak_mib: 2.132`) y **`[CERT C PASS]`** (`chaos_1..4`, `tracemalloc_peak_mib: 1.599`, `drift_e8: 0`).
- **Gate 3 (4 Leyes D + Higiene, exit `0`)**: `WEB_PY_FILES=37` (`38` incl. entrypoint), `MAX_WEB_PY_LINES=384<=400` (`390<=400` incl. entrypoint), `WEB_OVER_400=0`, `WEB_OVER_450=0`, `0` `__pycache__`, `100%` UTF-8 sin BOM + LF, `0` `git commit` / `0` `git push`. *(Nota: tras consolidar `DOCS/`, la compuerta final re-ejecuta Gates 1, 2 y 3).*

---

## 4. Readiness Checklist para Fase `4.3-I` (`+M3Manual` y `+M5Manual` -> `16x4 = 64` Portafolios)

1. **Dominio de Señales y Brazos (`src/domain/`)**:
   - [`src/domain/signals/ablation_enums.rs`](../src/domain/signals/ablation_enums.rs) (`285` L -> `65` L margen): ampliar `ArmId::COUNT` `14 -> 16`, añadiendo `M3Manual` (`"M3_MANUAL"`) y `M5Manual` (`"M5_MANUAL"`).
   - [`src/domain/arms/manual_variant.rs`](../src/domain/arms/manual_variant.rs) (`120` L) y [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) (`299` L -> `51` L margen): registrar `M3_MANUAL_POLICY` (`M3_11`) y `M5_MANUAL_POLICY` (`M5_HEAVY_17`), sus `vault_dir_name()` (`"M3_Manual"`, `"M5_Manual"`), `ACTIVE_ARMS` (`16`) y `policy_for(arm)`.
2. **Aplicación y Despacho Manual (`src/application/`)**:
   - [`src/application/ablation_manual_cmd.rs`](../src/application/ablation_manual_cmd.rs) (`305` L), [`ablation_manual_parse.rs`](../src/application/ablation_manual_parse.rs) (`312` L), [`ablation_manual_state.rs`](../src/application/ablation_manual_state.rs) (`320` L) y [`ablation_operator_ctrl.rs`](../src/application/ablation_operator_ctrl.rs) (`274` L): enrutar por `(cmd.arm, cmd.tier)` entre los `3` brazos `is_manual_arm()` (`M3Manual`, `M5Manual`, `M4Manual`), manteniendo rechazo estricto `arm_not_manual` para los `13` brazos autónomos.
   - [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) (`305` L), [`ablation_metrics_diffs.rs`](../src/application/ablation_metrics_diffs.rs) (`176` L) y [`ablation_bg01_tracker.rs`](../src/application/ablation_bg01_tracker.rs) (`191` L): actualizar `M_CUM_REF` (`342 -> ...`), agregar los diferenciales causales `M3Manual`/`M5Manual` y ajustar el bound estático `[Bg01ArmTray; ArmId::COUNT]` (`20_480 * 16 = 327_680 B`).
3. **Web Observatory (`scripts/web_observatory/`) — SSOT listo para `16` brazos**:
   - Editar [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py) (`V4_ARMS`, `MANUAL_ARMS`, `STORM_SHIELD_ARMS`, `DIR_DRIFT_ARMS`, `CAUSAL_DIFF_SPECS`), [`ui_arm_tooltips.py`](../scripts/web_observatory/ui_arm_tooltips.py) (`246` L, fuente única de tooltips), [`manual_cmd.py`](../scripts/web_observatory/manual_cmd.py) (`324` L, lista permitida de brazos manuales) y [`ui_common_js.py`](../scripts/web_observatory/ui_common_js.py) (`isManualArm` y `manualClosePos`/`manualCloseCycle` pasando el `arm` real). [`ui_common_meta.py`](../scripts/web_observatory/ui_common_meta.py) (`94` L) propaga automáticamente `ARMS_ORDER`, `ARM_META_UI`, `FALLBACK_UNIV` y `DIFF_SPECS` hacia `/`, `/matrix` y `/legacy` sin duplicar constantes.
4. **Telegram, Deploy y Suites (`scripts/`, `deploy/v4/`, `tests/`)**:
   - [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py): ampliar `V4_ARMS`, `MANUAL_ARMS` y `DEFAULT_INCLUDE_TP_ARMS` (`8 -> 10` activos; `6` silenciados intactos).
   - [`deploy/v4/`](../deploy/v4/install_v4_tokio.sh): actualizar `vortex-alfa4-168h.service`, `vortex-alfa4-tg.service` (`--include-tp-arm`) y `install_v4_tokio.sh`.
   - `tests/` + `scripts/tools/` (`certify_v4_e2e.py`, `test_v4_*`): actualizar expectativas `16 x 4 = 64` y añadir suite `v43_i_*`.
5. **Holgura de Líneas Disponible (Headroom)**:
   - **Rust**: `MAX_SRC_LINES = 325 <= 350` (`>= 25` L de holgura en el archivo más largo `ablation_live_matrix.rs`; `>= 30..65` L en `ablation_manual_*` / `ablation_arms/mod.rs` / `ablation_enums.rs`).
   - **Web Python**: `MAX_WEB_PY_LINES = 384 <= 400` (`16` L hasta el tope estricto `400` L; `66` L hasta el techo `450` L de `certify_v4_e2e.py`).
