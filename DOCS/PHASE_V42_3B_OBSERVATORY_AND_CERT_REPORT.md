# VORTEX-ALFA-4.2 — Fase 3B: Observatorio Web (`/matrix`), Lector `market_1m.jsonl`, Telegram, `deploy/v4/` y Certificador E2E

- **Estado:** CERRADO (`LOCAL ONLY` / `ZERO-DEPLOY`)
- **Rama / Commit Base:** `main` @ `7d4b450`
- **SSOT V4.2:** `11 × 4 = 44` portafolios (`M1 -> M3 -> M4`), `M_cum = 329`, `t_crit = 4.1705` (`12` diferenciales causales)
- **Integridad de Código Rust / Datos:** `0` bytes modificados en `src/**`, `tests/**`, `Cargo.toml`, `Cargo.lock`, `data_local/**`, `scripts/research/**`, `scripts/live_feeder_bybit.py`
- **Dependencias & Runtime:** stdlib Python 3 pura (`0` pip, `0` CDNs), UTF-8 sin BOM + LF puro (`cr=0`), `0` directorios `__pycache__` en el repositorio

---

## 1. Resumen Ejecutivo de Fase 3B

La Fase 3B completa la actualización operativa de toda la capa de observabilidad (`:8794`), notificaciones anti-spam por Telegram, scripts/unidades `deploy/v4/`, suites `unittest` y certificador E2E (`scripts/tools/certify_v4_e2e.py`) desde el esquema V4.1 (`9×4 = 36`, `M_cum = 327`, `symbols[]` replicado por brazo en `regime_1m.jsonl`) hacia **VORTEX-ALFA-4.2** (`11×4 = 44`, `M_cum = 329`, `M1 -> M3 -> M4`, lector unificado de `<vault_dir>/market_1m.jsonl` con fallback automático a V4.1, ventana fullscreen dedicada `GET /matrix`, columna/métrica `% Cap` y telemetry flag `--no-post-close-telemetry`).

### Inventario Completo de Archivos Modificados y Creados (`24` totales)

| Archivo | Acción | Rol en VORTEX-ALFA-4.2 Phase 3B |
|---|---|---|
| [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py) | Modificado | SSOT `11` brazos (`M1 -> M3 -> M4`), `M_CUM_V4 = 329`, `T_CRIT_V4 = 4.1705`, `FORTRESS_ARMS`, `is_fortress_arm()`, `arm_badge_label()`, `12` `CAUSAL_DIFF_PAIRS`, alias `_RUST_NAMES` (`M1_FORTRESS_V3` / `M4_FORTRESS_V3`) |
| [`scripts/web_observatory/goal_metrics.py`](../scripts/web_observatory/goal_metrics.py) | Modificado | Filtrado dinámico por `active_arms` en `compute_goal_100_to_150` (`11` brazos V4.2 / `9` brazos V4.1) |
| [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) | Modificado | Lector streaming `_JsonlTail` (256 KiB) de `<vault_dir>/market_1m.jsonl` (`_MarketBar1m`, `_ingest_market`), fallback V4.1 a `regime_1m.jsonl` `symbols[]`, descarte de `slot_veto_signal` (conservando contadores), `storm_shield_vetoes` + `vol_cap_vetoes` + `is_fortress` + `arm_badge`, `upnl_pct_cap` + `w_op_usd` en abiertas, `open_snap_15m_jsonl` en `vaults_health`, `mid_bars` para klines |
| [`scripts/web_observatory/klines_cache.py`](../scripts/web_observatory/klines_cache.py) | Modificado | `_Bucketizer.add_ohlc()` directo desde `open_mid_e8`/`high_mid_e8`/`low_mid_e8`/`close_mid_e8` de `market_1m.jsonl` (streaming 1 MiB + LRU 128), fallback automático a `regime_1m.jsonl` / `price_points` / `trades`, User-Agent `VORTEX-ALFA-4.2/4.2` |
| [`scripts/web_observatory/http_server.py`](../scripts/web_observatory/http_server.py) | Modificado | Ruta dedicada `GET /matrix`, `_enrich_status` con `active_arms`, `matrix_dims` (`11×4` / `9×4`), `storm_shield_vetoes`, `vol_cap_vetoes`, `is_fortress`, `arm_badge` compartiendo la caché TTL 2.0 s |
| [`scripts/web_observatory/ui_matrix.py`](../scripts/web_observatory/ui_matrix.py) | **Creado** | Render fullscreen `GET /matrix` (`100vw × 100vh`, `render_matrix_html()`, `MATRIX_CSS`, `MATRIX_JS`, 0 CDNs, paleta oscura WCAG AA `#070c17`/`#0f172a`, `tabular-nums`, `requestFullscreen`/`exitFullscreen`, `Auto 5s`, pares `inline-flex` compactos, `% Cap`, `A2.4`, separadores `M1 -> M3 -> M4`, deep-link `/?arm=...&tier=...`) |
| [`scripts/web_observatory/ui_styles.py`](../scripts/web_observatory/ui_styles.py) | Modificado | Eliminados estilos heredados de matriz embebida en Tab 1 |
| [`scripts/web_observatory/ui_templates.py`](../scripts/web_observatory/ui_templates.py) | Modificado | Títulos dinámicos sin hardcodes `9×4`, botón `"Matriz de Mando ↗"` en `/` y `/legacy`, Tab 1 limpio (`Comparativa`, `Cycle-Flush`, `12` diferenciales, `Meta $100 -> $150`), columna `A2.4`, columna `% Cap` en abiertas, defaults Tab 5 `329`/`4.1705` |
| [`scripts/web_observatory/ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) | Modificado | `ARM_COLORS` para `11` brazos y `DIFF_SPECS` de `12` diferenciales (`M1 -> M3 -> M4`) |
| [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) | Modificado | Eliminado render `hmBody` de Tab 1, añadida `openMatrixWindow()`, `upnl_pct_cap` en `normPort`/`normPos`/`renderOpenRows`, `A2.4`, orden `M1 -> M3 -> M4`, consumo de query params `?arm=...&tier=...` en `initApp()` |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | Modificado | `ACTIVE_ARMS = ("M1Ref", "M3Ref", "M4Ref")`, `storm_shield` en `_VETO_KEYS`, `upnl_pct_cap`/`w_op_usd` en `PilotStateStore.snapshot()`, mensajes CLI/banner V4.2 |
| [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py) | Modificado | `11` baúles `M1 -> M3 -> M4`, alertas V4.2 incl. `M1FortressV3`/`M4FortressV3`, `slot_veto_signal` ignorado, `VaultSweep` en `REF_ARMS \| FORTRESS_ARMS`, `CYCLE_DIFF_GROUPS` (`dM1`/`dM3`/`dM4`, `10` diffs), `M_cum = 329`, `--tiers Tier100 --heartbeat-secs 0 --no-eof-summary`, self-test actualizado |
| [`deploy/v4/run_v4_168h.sh`](../deploy/v4/run_v4_168h.sh) | Modificado | Añadida variable `VORTEX_POST_CLOSE_TELEMETRY="${VORTEX_POST_CLOSE_TELEMETRY:-0}"` pasando `--no-post-close-telemetry` por defecto (`44` portafolios, `11` baúles + `market_1m.jsonl`) |
| [`deploy/v4/vortex-alfa4-168h.service`](../deploy/v4/vortex-alfa4-168h.service) | Modificado | Descripción actualizada a `VORTEX-ALFA-4.2 ... (11 Arms, 4 Tiers, 44 Portfolios, M1->M3->M4)` |
| [`deploy/v4/vortex-alfa4-web.service`](../deploy/v4/vortex-alfa4-web.service) | Modificado | Descripción actualizada a `VORTEX-ALFA-4.2 Web Observatory Server (:8794, /matrix Fullscreen, 11x4 = 44)` |
| [`deploy/v4/vortex-alfa4-tg.service`](../deploy/v4/vortex-alfa4-tg.service) | Modificado | Descripción actualizada a `VORTEX-ALFA-4.2 Dedicated Anti-Spam Telegram Notifier (11 Vaults, Tier100, No Summary)` |
| [`deploy/v4/run_v4_web.sh`](../deploy/v4/run_v4_web.sh) | Modificado | Banner informativo actualizado a `44p /matrix + market_1m` |
| [`deploy/v4/install_v4_tokio.sh`](../deploy/v4/install_v4_tokio.sh) | Modificado | Pasos operativos e inventario V4.2 (`44 Portfolios / 11 Vaults + market_1m.jsonl`, `/matrix`) |
| [`scripts/tools/certify_v4_e2e.py`](../scripts/tools/certify_v4_e2e.py) | Modificado | Auditoría V4.2 (`run_cert_a()`: zero V3/V4.0 tokens, zero hardcodes `9x4`/`36`, prefijos `data_local/` `audit_v3_/v4_/v41_/v42_/vault_v4`, UTF-8/LF/0 `__pycache__`; `run_cert_c()` Chaos 1–4 `44` portafolios, `11/11` baúles, `market_1m.jsonl`, `open_snap_15m.jsonl`, `--no-post-close-telemetry`, `/matrix` HTTP 200, `drift_e8 == 0`) |
| [`scripts/tools/test_v4_web_observatory.py`](../scripts/tools/test_v4_web_observatory.py) | Modificado | Suite HTTP/HTML/RAM/E2E V4.2 (`11×4 = 44`, `/matrix` fullscreen & contrast/layout tokens, `% Cap`, `storm_shield_vetoes`, `market_1m.jsonl` + fallback V4.1, `tracemalloc` < 25 MiB) |
| [`scripts/tools/test_v4_telegram.py`](../scripts/tools/test_v4_telegram.py) | Modificado | Pruebas `M1/M4FortressV3`, aislamiento estricto `Tier100`, ignorado de `slot_veto_signal`, chunking `MAX_TELEGRAM_CHARS` y `dM1`/`dM3`/`dM4` |
| [`scripts/tools/test_v4_integration.py`](../scripts/tools/test_v4_integration.py) | Modificado | Validación E2E `11` baúles / `44` portafolios, `market_1m.jsonl` OHLC en 24 símbolos, 0 `symbols` en `regime_1m.jsonl`, 0 `post_close_update` con `--no-post-close-telemetry`, contratos estáticos `deploy/v4/` sin hardcodes `9×4` |
| [`DOCS/PHASE_V42_3B_OBSERVATORY_AND_CERT_REPORT.md`](./PHASE_V42_3B_OBSERVATORY_AND_CERT_REPORT.md) | **Creado** | Este reporte forense de Fase 3B |
| [`DOCS/INDEX.md`](./INDEX.md) | Modificado | `+1` fila en `Document Registry` enlazando este reporte |

> **Nota explícita sobre `deploy/v4/run_pilot_15m.ps1`:** El archivo `deploy/v4/run_pilot_15m.ps1` no existe en disco (`deploy/v4/` contiene exactamente los 6 archivos verificados por `test_deploy_v4_static_and_dry_run_contracts`). Por regla estricta de alcance, no se creó ningún `.ps1` nuevo bajo `deploy/v4/` ni se tocó `scripts/run_pilot_15m.ps1` (fuera de lista blanca).

---

## 2. Arquitectura Técnica Implementada

### 2.1 SSOT Canónico `M1 -> M3 -> M4` y Dinámica de Matrices (`11×4` V4.2 y `9×4` V4.1)

- Orden ascendente unificado en [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py), [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py), [`scripts/web_observatory/ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) y [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py):
  - **M1 (`HIVOL_12`)**: `M1Ref`, `M1CycleV1`, `M1CycleV2`, `M1FortressV3`
  - **M3 (`STANDARD_12`)**: `M3Ref`, `M3CycleV1`, `M3CycleV2` (`0` Fortress en M3)
  - **M4 (`UNIVERSE_18`)**: `M4Ref`, `M4CycleV1`, `M4CycleV2`, `M4FortressV3`
- **Tiers y presupuesto vivo:** `Tier100 ($100)`, `Tier200 ($200)`, `Tier1000 ($1,000)`, `Tier2000 ($2,000)`; `M_CUM_V4 = 329`, `T_CRIT_V4 = 4.1705`.
- **`12` Diferenciales Causales (`CAUSAL_DIFF_PAIRS`):** incluye `M1FortressV3 - M1Ref`, `M1FortressV3 - M1CycleV1`, `M4FortressV3 - M4Ref`, `M4FortressV3 - M4CycleV1`, ordenados por familia `M1 -> M3 -> M4`.
- **Telemetría A2.4 StormShield:** `storm_shield_vetoes` (junto a `vol_cap_vetoes`), `is_fortress` y `arm_badge` (`Ref`, `V1+`, `V2+`, `V3 Fortress`) expuestos en `/api/status`, Tab 1/Tab 3 y `/matrix`.
- **Cero hardcodes `9×4` / `36`:** títulos (`Matriz de Mando {N}×{T}`), comparativas y grillas renderizan dinámicamente según `active_arms` y `active_tiers` detectados en `/api/status` (soportando `11×4 = 44` en V4.2 y `9×4 = 36` al inspeccionar snapshots V4.1).

### 2.2 Lector Unificado `market_1m.jsonl`, Retrocompatibilidad V4.1 y Parches de RAM

- En [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py):
  - `_ingest_market()` lee `<vault_dir>/market_1m.jsonl` mediante `_JsonlTail` (cola acotada a `256 KiB` / streaming offset incremental) poblando `mid_history_by_sym` con velas `_MarketBar1m` (`open_mid_e8`, `high_mid_e8`, `low_mid_e8`, `close_mid_e8`, `min_l1_depth_e8`, `spread_max_1m_bps`, `sigma_60s_bps`, `ticks_1m`) y calculando `mid_e8_coverage` desde `market_1m.jsonl`.
  - **Retrocompatibilidad V4.1 automática:** si `<vault_dir>/market_1m.jsonl` no existe, `vault_store.py` continúa ingiriendo `symbols[]` desde `<arm>/regime_1m.jsonl` (`test_v41_9_vault_retrocompat_without_market_1m`).
  - Se conservan los 6 parches de RAM: `_JsonlTail` `256 KiB`, `__slots__` + `sys.intern()` + deques acotados, compactación de `tier100_series` (`<= 300` puntos), descarte en ingesta de `queue_abort`, payload bruto de `post_close_update` y payload bruto de `slot_veto_signal` (reteniendo contadores por brazo/tier), caché TTL `2.0 s` en `/api/status` (con invalidación inmediata ante aparición de `summary_all.json`) y `BoundedThreadingHTTPServer(8)` en [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py).
- En [`scripts/web_observatory/klines_cache.py`](../scripts/web_observatory/klines_cache.py):
  - `_Bucketizer.add_ohlc()` construye velas directamente a partir de `open_mid_e8` / `high_mid_e8` / `low_mid_e8` / `close_mid_e8` de `market_1m.jsonl` (streaming tail `1 MiB` + caché LRU `128`), con fallback al bucketizer de puntos `mid_e8` / `regime_1m.jsonl` / `trades`.
- **Medición `tracemalloc` verificada bajo carga sintética `11×4 = 44`** (`test_ram_bounds_streaming_and_status_cache_ttl` con 25k `queue_abort`, 5k `post_close_update`, 10k `slot_veto_signal` y `market_1m.jsonl > 1 MiB`):
  - **`cur_mib = 4.768 MiB`**, **`peak_mib = 5.234 MiB`** (muy por debajo del techo de `< 25.0 MiB`).

### 2.3 Ventana Fullscreen Dedicada `GET /matrix` (`100vw × 100vh`) y Columna `% Cap`

- [`scripts/web_observatory/ui_matrix.py`](../scripts/web_observatory/ui_matrix.py) sirve en `GET /matrix` (`HTTP 200`, 0 CDNs, compartiendo caché `2.0 s` de `GET /api/status`):
  - Layout flex vertical sin `max-width` en píxeles (`width: 100vw; min-height: 100vh; padding: 8px 12px`).
  - Paleta oscura anti-fatiga WCAG AA (`#070c17`, `#0f172a`, `#34d399`, `#fbbf24`, `#f87171`, `#38bdf8`) y `font-variant-numeric: tabular-nums`.
  - Botón `"Pantalla Completa (F11)"` (`document.documentElement.requestFullscreen()` / `document.exitFullscreen()`), botón `Auto 5s: ON/PAUSA`, badge `DRIFT_E8`, reloj `mxClock`, barra de progreso `168h` y separadores por familia (`M1 -> M3 -> M4`).
  - Pares compactos etiqueta-valor `.mx-pair` (`display: inline-flex; align-items: baseline; gap: 5px`, sin `justify-content: space-between`), mostrando en cada celda `E_MTM` + retorno `%`, `Wal` + candado `Vault`, `Neto`, `uPnL ($ / % Cap)`, `uPnL/Net`, pie `T` / `Slots` / `Liq` / `Est` (`r% / θ%`) y contador `A2.4` (`storm_shield_vetoes`).
  - **Deep-link:** click o Enter en cualquier celda de `/matrix` navega/enfoca `/?arm=<ARM>&tier=<TIER>`, y `initApp()` en [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) lee `URLSearchParams` para seleccionar brazo y tier.
- **`% Cap` omnipresente:** columna `% Cap` = `(uPnL / W_op) * 100` (protegida cuando `W_op <= 0`) añadida en Tab 2 y `/legacy` junto a `uPnL ($)`, `% Precio` y `% ROI 5x`, además de mostrarse inline dentro de cada celda de `/matrix`.

### 2.4 Telegram V4.2, `deploy/v4/` y Certificador E2E

- **Telegram V4.2 ([`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py)):** 11 baúles ordenados `M1 -> M3 -> M4`, inclusión de `M1FortressV3` / `M4FortressV3` (`TakeProfitSv`, `CycleFlushV1`, `IsolatedLiquidation`, `VaultSweep`, meta `$100->$150`), silenciado de `slot_veto_signal`, `CYCLE_DIFF_GROUPS` con `10` diffs en orden `dM1 -> dM3 -> dM4`, aislamiento por defecto `--tiers Tier100 --heartbeat-secs 0 --no-eof-summary`. Verificado también `chunk_message` cuando el usuario pide `--tiers ALL` en `11×4` (`<= MAX_TELEGRAM_CHARS`).
- **`deploy/v4/run_v4_168h.sh`:** incorpora `VORTEX_POST_CLOSE_TELEMETRY="${VORTEX_POST_CLOSE_TELEMETRY:-0}"` añadiendo `--no-post-close-telemetry` al binario Rust cuando vale `"0"`, conservando `TIERS=100,200,1000,2000`, `UNIVERSE=v4`, `--out-jsonl /dev/null`, 0 `--trades-jsonl` y trap `SIGINT` exclusivo al feeder.
- **Certificador E2E ([`scripts/tools/certify_v4_e2e.py`](../scripts/tools/certify_v4_e2e.py)):**
  - `run_cert_a()`: valida 0 tokens legados (`ARMED`, `DISARMED`, `entry_freeze`, `ExecutingMaker`, `THETA_V3_UNIT_PER_BPS`, `r_min_pct`, `M2GreenOptSv`, `M0Gen2Sv`, `Micro64`, `Tier500`, `Control2000`), 0 hardcodes `9x4`/`36`, aceptación de directorios `data_local/` (`audit_v3_*`, `audit_v4_*`, `audit_v41_*`, `audit_v42_*`, `vault_v4*`), UTF-8 sin BOM, LF puro y `0` `__pycache__`.
  - `run_cert_c()` (`Chaos 1–4` offline sobre `target/release/vortex-alfa.exe`): certifica `44` portafolios, `11/11` `EndOfStreamMtm`, `market_1m.jsonl` de `24` specs (excluyendo `DECOYUSDT`, 0 `symbols` en `regime_1m.jsonl`), `open_snap_15m.jsonl`, `M_cum = 329`, `--no-post-close-telemetry` (`post_close_total = 0`), HTTP 200 en `/`, `/matrix`, `/legacy`, `/api/status` y `drift_e8 == 0`.

---

## 3. Verificación de Compuertas Bloqueantes (Gates 1–5)

Todas las ejecuciones Python emplearon `PYTHONDONTWRITEBYTECODE=1`, `PYTHONPYCACHEPREFIX=$TEMP\va4_pycache` y `python -B`.

1. **Gate 1 (Tests Python completos):**
   - Comando: `python -B -m unittest -v scripts/tools/test_v4_web_observatory.py scripts/tools/test_v4_telegram.py scripts/tools/test_v4_integration.py`
   - Resultado: `Ran 22 tests` -> `OK`, `[RAM_BOUNDS] cur_mib=4.768 MiB peak_mib=5.234 MiB` (`< 25 MiB`).
2. **Gate 2 (Certificador Offline E2E — Cert A + Cert C Chaos 1–4):**
   - Comando: `python -B scripts/tools/certify_v4_e2e.py --offline-only`
   - Resultado: `EXIT=0`, `[CERT A PASS]` (`v3_hits=0`, `v40_hits=0`, `hardcode_9x4_hits=0`, `pycache_dirs=0`, `data_local_unexpected=0`) + `[CERT C PASS]` (`chaos_1..4` con `44` portafolios, `88` cierres EOF across `11` brazos, `m_cum=329`, `mid_source="market_1m.jsonl"`, `post_close_total=0`, `drift_e8=0`, `bash_syntax_ok=3`).
3. **Gate 3 (Paridad Rust intacta):**
   - `git diff --stat -- src tests Cargo.toml Cargo.lock` -> `100% vacío`.
   - `cargo test --test v42_fortress_v3_tests --test v42_chassis_forensic_tests` -> `EXIT=0` (`7 passed` + `6 passed` = `13/13 PASS`).
4. **Gate 4 (Compilación Python, Encoding UTF-8 sin BOM, LF puro y Cero `__pycache__`):**
   - `python -B -m py_compile` sobre los `16` `.py` tocados/creados -> `EXIT=0`.
   - Verificación binaria de BOM y CRLF en los `24` archivos tocados/creados + escaneo completo del repositorio (excl. `.git/`, `target/`) -> `bad=[]`, `pycache=[]`.
5. **Gate 5 (Integridad de Alcance):**
   - `git status --short` y `git diff --stat` -> únicamente los archivos de la lista blanca de Fase 3B (`0` archivos externos).
