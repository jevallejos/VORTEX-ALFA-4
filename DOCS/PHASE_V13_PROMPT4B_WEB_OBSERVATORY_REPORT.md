# Informe Técnico Forense — PROMPT 4B: Observatorio Web Modular V1.3 5-Baúles (`:8793`), Sin `"Todos"`/`"ALL"`, Sin CDNs y Contabilidad Anti-Doble-Conteo

> **Rama**: `chore/v13-clean-foundation` (post `829c140` `feat(v13-prompt4)`) | **Congelado Intacto**: **`0` bytes diff** en `src/`, `Cargo.toml`, `Cargo.lock`, `tests/`, `scripts/live_feeder_bybit.py`, `scripts/vortex_paper_ablation_telegram.py`, `deploy/v13/` y `scripts/tools/test_py_c02_c03_fixes.py` | **Arquitectura**: `scripts/web_observatory/` (`9` módulos, `2,446` líneas, máx. `437 <= 450` líneas/archivo) + fachada CLI `345` líneas | **Compuertas Bloqueantes**: **`6/6 PASS`** (`47/47` Rust + `38/38` Python + `--self-test` + E2E binario release `25` portafolios / `5` baúles / `drift_e8=0`) | **Higiene**: `100%` UTF-8 sin BOM, `LF` puro (`0` CRLF), `0` `__pycache__/`

---

## 1. Veredicto Ejecutivo & Certificación de Alcance

Prompt 4B descongela y refactoriza de forma modular el **Observatorio Web Forense V1.3** (`127.0.0.1:8793`) sobre `chore/v13-clean-foundation` (post `829c140` `feat(v13-prompt4)`), activando automáticamente el puente condicional `--vault-dir` de [`deploy/v13/run_web_observatory.sh`](../deploy/v13/run_web_observatory.sh#L22-L38) y manteniendo intactas todas las rutas congeladas:

- **Certificación de `0` bytes diff en rutas congeladas**: `git diff -- src/ Cargo.toml Cargo.lock tests/ scripts/live_feeder_bybit.py scripts/vortex_paper_ablation_telegram.py deploy/v13/ scripts/tools/test_py_c02_c03_fixes.py` retorna **vacío (`0` bytes, `exit 0`)**. El motor Rust `E8` (`M0..M4`), los `47/47` tests Rust, el feeder `24` símbolos, el notificador Telegram V1.3, las unidades `systemd` de `deploy/v13/` y la suite Pre-0B `C02/C03` permanecen inalterados.
- **Descomposición modular (`<= 450` líneas/módulo)**: [`scripts/web_observatory/`](../scripts/web_observatory/__init__.py) separa dominio, persistencia incremental, caché de velas, enrutador HTTP y presentación en **`9` módulos** (`2,446` líneas totales; máximo `437` líneas en [`ui_app_js.py`](../scripts/web_observatory/ui_app_js.py), cumpliendo holgadamente `<= 450` líneas/archivo). [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) se reduce de **`1,492` a `345` líneas** como fachada CLI (`--vault-dir`, `--offline-klines`, `--host`, `--port`, `--summary-json`, `--events-jsonl`, `--trades-jsonl`) preservando `PilotStateStore` y los contratos `C02` de Pre-0B.
- **UI offline accesible con Modern Web Guidance**: Siguiendo **Modern Web Guidance**, los módulos frontend ([`ui_styles.py`](../scripts/web_observatory/ui_styles.py), [`ui_templates.py`](../scripts/web_observatory/ui_templates.py), [`ui_app_js.py`](../scripts/web_observatory/ui_app_js.py)) incorporan tabs WAI-ARIA (`role="tablist"`, `role="tab"`, `aria-selected`, roving `tabindex`, teclado `ArrowRight`/`ArrowLeft`/`Home`/`End`), contenedores de tabla responsivos con encabezados fijos (`position: sticky; inset-block-start: 0` en `.table-wrap` con `tabindex="0" role="region"`) y esquema oscuro nativo (`color-scheme: dark`, `:focus-visible`, `prefers-reduced-motion: reduce`), sin dependencias ni CDNs externos.
- **Aislamiento estricto & contabilidad exacta**: Prohíbe `"ALL"`/`"Todos"` en selectores HTML (`<select>`) y endpoints REST (`HTTP 400`), calcula `E_total_MTM_e8 = OpWallet_e8 + uPnL_open_e8 + VaultLocked_e8` sin doble conteo, expone `uPnL $/%` dual en portafolios y posiciones, visualiza Opción A+ (`B_mid`, `B_max`, `Vault Pending`, `Vault Locked`, `Compound`, poda Niveles 0/1/2), curva FIFO de 5 tiers y seguimiento observacional `$64 -> $95`.

---

## 2. Inventario Completo de Archivos, Líneas, Bytes & Codificación

| Archivo | Estado P4B | Líneas Antes (`HEAD`) | Líneas Después | Bytes | Codificación | Saltos de Línea | Rol Exacto |
|---|---|---:|---:|---:|---|---|---|
| [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py) | **Nuevo** | — | 111 | 5,535 | UTF-8 sin BOM | LF (`0` CRLF) | Constantes V1.3 (`M_cum=314`, `t_crit=4.162`), brazos/tiers/universos y `resolve_arm_strict` / `resolve_tier_strict` |
| [`scripts/web_observatory/goal_metrics.py`](../scripts/web_observatory/goal_metrics.py) | **Nuevo** | — | 185 | 8,426 | UTF-8 sin BOM | LF (`0` CRLF) | Tracker `$64 -> $95` (`+48.44%`), `first_hit_95_utc`, `eta_hours` (`>= 15m`) y `compress_series` (`<= 300` pts) |
| [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) | **Nuevo** | — | 430 | 40,230 | UTF-8 sin BOM | LF (`0` CRLF) | `VaultObservatoryStore` 5 baúles, anti-doble-conteo `E_total_MTM`, Opción A+, poda, FIFO y auditoría texto |
| [`scripts/web_observatory/klines_cache.py`](../scripts/web_observatory/klines_cache.py) | **Nuevo** | — | 218 | 10,654 | UTF-8 sin BOM | LF (`0` CRLF) | `KlinesCache` LRU (`128`) Bybit V5 + fallback offline desde baúles + overlays `ENTRY`/`TP`/`SL`/`LIQ` |
| [`scripts/web_observatory/http_server.py`](../scripts/web_observatory/http_server.py) | **Nuevo** | — | 243 | 10,797 | UTF-8 sin BOM | LF (`0` CRLF) | `make_observatory_handler`: enrutador REST/HTML, `heatmap_5x5` y validación estricta `HTTP 400` |
| [`scripts/web_observatory/ui_styles.py`](../scripts/web_observatory/ui_styles.py) | **Nuevo** | — | 125 | 9,036 | UTF-8 sin BOM | LF (`0` CRLF) | Design tokens `color-scheme: dark`, `.tablist`, `.table-wrap` sticky header, `.bar-track`, `:focus-visible` |
| [`scripts/web_observatory/ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) | **Nuevo** | — | 365 | 17,103 | UTF-8 sin BOM | LF (`0` CRLF) | Motor HTML5 `<canvas>` offline: `drawOhlcChart`, `drawFifoCapacityChart`, `drawGoalSeriesChart` |
| [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) | **Nuevo** | — | 437 | 38,914 | UTF-8 sin BOM | LF (`0` CRLF) | Controladores JS (`COMMON_JS`, `APP_JS`, `LEGACY_JS`), polling `5s`, 5 tabs WAI-ARIA + `/legacy` |
| [`scripts/web_observatory/ui_templates.py`](../scripts/web_observatory/ui_templates.py) | **Nuevo** | — | 332 | 16,646 | UTF-8 sin BOM | LF (`0` CRLF) | Plantillas HTML5 standalone `render_dashboard_html` (`/`) y `render_legacy_html` (`/legacy`) sin CDNs |
| **Subtotal `scripts/web_observatory/*.py`** | **9 módulos** | — | **2,446** | **157,341** | UTF-8 sin BOM | LF (`0` CRLF) | Todos `<= 450` líneas (máx. `437` líneas en `ui_app_js.py`) |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | Modificado | 1,492 | 345 | 22,151 | UTF-8 sin BOM | LF (`0` CRLF) | Fachada CLI (`--vault-dir`, `--offline-klines`) + `PilotStateStore` retrocompat C02 (`7/7` PASS) |
| [`scripts/tools/test_v13_web_observatory.py`](../scripts/tools/test_v13_web_observatory.py) | **Nuevo** | — | 417 | 25,654 | UTF-8 sin BOM | LF (`0` CRLF) | Suite `unittest` HTTP offline (`5` tests incl. `22` `HTTP 400`, DOM `<select>`, contabilidad y E2E binario) |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | Modificado | 35 | 51 | 8,773 | UTF-8 sin BOM | LF (`0` CRLF) | Inventario actualizado Prompt 4 / 4B con tabla de los `9` módulos `scripts/web_observatory/` |
| [`DOCS/PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md`](./PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md) | **Nuevo** | — | 141 | 27,816 | UTF-8 sin BOM | LF (`0` CRLF) | Este informe técnico forense |
| [`DOCS/INDEX.md`](./INDEX.md) | Modificado | 176 | 188 | 25,711 | UTF-8 sin BOM | LF (`0` CRLF) | Registro Prompt 4B, árbol `scripts/web_observatory/` + `test_v13_web_observatory.py` y estado rama |
| **Rutas Congeladas** (`src/`, `Cargo.*`, `tests/`, `live_feeder_bybit.py`, `vortex_paper_ablation_telegram.py`, `deploy/v13/`, `test_py_c02_c03_fixes.py`) | **Congelado** | — | — | **`0` diff** | UTF-8 sin BOM | LF (`0` CRLF) | **`0` bytes diff** verificado vía `git diff` |

---

## 3. Arquitectura Modular & Contrato de Endpoints REST / CLI

### 3.1 Puente CLI `deploy/v13/run_web_observatory.sh` & Retrocompatibilidad `C02`

- [`parse_args`](../scripts/vortex_paper_ablation_web.py#L307-L316) expone `--host` (`127.0.0.1`), `--port` (`8793`), `--summary-json`, `--events-jsonl`, `--trades-jsonl`, **`--vault-dir`** (`""`) y **`--offline-klines`** (`store_true`). [`main`](../scripts/vortex_paper_ablation_web.py#L319-L336) instancia `VaultObservatoryStore`, `KlinesCache(..., offline=args.offline_klines)` y `ThreadingHTTPServer((args.host, args.port), make_observatory_handler(store, klines_cache))`.
- [`deploy/v13/run_web_observatory.sh`](../deploy/v13/run_web_observatory.sh#L22-L40) ejecuta `"$PY" -B "$SCRIPT" --help 2>&1` y detecta `*--vault-dir*` en la salida para anexar `--vault-dir "$VAULT_DIR"` (`data_local/vault_168h`), puente verificado por [`test_1_cli_help_and_vault_dir_bridge`](../scripts/tools/test_v13_web_observatory.py#L243-L255).
- [`PilotStateStore`](../scripts/vortex_paper_ablation_web.py#L88-L305) y constantes [`ACTIVE_ARMS` / `TIERS`](../scripts/vortex_paper_ablation_web.py#L26-L30) se conservan íntegros en `__all__` (`#L339-L342`) para garantizar compatibilidad binaria con [`test_py_c02_c03_fixes.py`](../scripts/tools/test_py_c02_c03_fixes.py#L118-L160) (`7/7` PASS, `0` diff).

### 3.2 Contrato Completo de Endpoints HTTP (`scripts/web_observatory/http_server.py`)

| Endpoint | Parámetros Query / Path | Código `200` (Contrato JSON / HTML / Text) | Validación Estricta (`HTTP 400` / `404`) | Implementación |
|---|---|---|---|---|
| `GET /`, `GET /index.html` | — | HTML5 completo `render_dashboard_html()` (`5` tabs, inline CSS/JS, `Cache-Control: no-store`) | — | [`http_server.py#L155-L157`](../scripts/web_observatory/http_server.py#L155-L157) |
| `GET /legacy`, `GET /legacy/` | — | HTML5 completo `render_legacy_html()` (vista clásica 1 pantalla, selectores estrictos) | — | [`http_server.py#L158-L160`](../scripts/web_observatory/http_server.py#L158-L160) |
| `GET /health` | — | `{"ok": true}` | — | [`http_server.py#L161-L163`](../scripts/web_observatory/http_server.py#L161-L163) |
| `GET /api/status` | — | `mode`, `status` (`FINAL_SUMMARY`/`PULSE`/`WAITING`/`OFFLINE`), `classification` (`DIAGNOSTIC_ABLATION_ONLY`), `m_cum=314`, `t_crit=4.162`, `portfolios` (`25`), `heatmap_5x5` (`5×5`), `differentials` (`20`), `open_positions`, `goal_64_to_95`, `vaults_health` (`5`), `arms_meta`, `tiers_meta`, `universes`, `server_health`, `global_max_abs_drift_e8` | — | [`http_server.py#L37-L96`](../scripts/web_observatory/http_server.py#L37-L96), [`L164-L166`](../scripts/web_observatory/http_server.py#L164-L166) |
| `GET /api/audit` | `format` opcional (`text`/`txt`) | JSON (`_build_audit_json`) con `classification`, `m_cum`, `t_crit`, `vaults_health`, `differentials`, `goal_64_to_95`, `summary_meta`, `server_health`; o `text/plain` 4 secciones (`build_audit_text`) | — | [`http_server.py#L99-L127`](../scripts/web_observatory/http_server.py#L99-L127), [`L167-L172`](../scripts/web_observatory/http_server.py#L167-L172) |
| `GET /api/vault/<arm>/trades` | Path `<arm>` (`resolve_arm_strict`), Query `tier` (`resolve_tier_strict`), opc. `limit` (`100`, `1..1000`), `offset` (`0`), `symbol`, `reason` | Trades cerrados aislados al `(arm, tier)` con correlación markouts (`+1s/+5s/+15s/+60s` vía `markouts_by_tid`), `totals`, `by_reason`, `by_symbol`, `available_symbols`, `available_reasons`, `vault_dir` | `400` si falta `arm`/`tier`, son `ALL`/`Todos`/desconocidos, `symbol`/`reason` prohibidos, o `limit`/`offset` no enteros | [`http_server.py#L177-L186`](../scripts/web_observatory/http_server.py#L177-L186), [`vault_store.py#L346-L370`](../scripts/web_observatory/vault_store.py#L346-L370) |
| `GET /api/vault/<arm>/events` | Path `<arm>`, Query `tier` obligatorios; opc. `limit` (`100`, `1..1000`), `event_type` | Eventos Opción A+ & poda aislados al `(arm, tier)` (`vault_sweep`, `prune_action`, `liquidation`, `funding_settlement`, `queue_abort`, `markout_update`), `counts_by_type`, `available_types`, `vault_dir` | `400` si `arm`/`tier`/`event_type` son prohibidos (`ALL`/`Todos`), inválidos o falta `tier` | [`http_server.py#L187-L195`](../scripts/web_observatory/http_server.py#L187-L195), [`vault_store.py#L372-L382`](../scripts/web_observatory/vault_store.py#L372-L382) |
| `GET /api/vault/<arm>/fifo` | Path `<arm>` (`resolve_arm_strict`) | Curva 5-tier (`Micro64 -> Control2000`) de capacidad FIFO: `mean_fill_ratio`, `p10/p50/p90_fill_ratio`, `stub_fills_lt_15pct`, `full_fills_ge_99pct`, `stub_pct_lt15`, `avg_bps_tp`, `net_usd` (`scales` alias de `tiers`) | `400` si `<arm>` es `ALL`/`Todos` o desconocido | [`http_server.py#L196-L201`](../scripts/web_observatory/http_server.py#L196-L201), [`vault_store.py#L384-L399`](../scripts/web_observatory/vault_store.py#L384-L399) |
| `GET /api/klines` | `symbol` (`_ALLOWED_SYMBOLS`, `24` syms), `arm`, `tier` obligatorios; opc. `interval` (`5m`, `∈ {1m,5m,15m,1h}`), `limit` (`120`, `1..500`) | Velas OHLC (`bybit_v5` LRU TTL `15s/30s/60s/120s` o `vault_offline_fallback` desde `regime_1m`/`events`/`trades`/`open_positions`) + `overlays` (`open_position`, `entry_px`, `tp_px`, `sl_px`, `liq_px`, `trade_markers`) | `400` si `arm`/`tier`/`symbol`/`interval` es prohibido, falta o es desconocido (`BADCOIN`, `7m`) | [`http_server.py#L204-L213`](../scripts/web_observatory/http_server.py#L204-L213), [`klines_cache.py#L169-L218`](../scripts/web_observatory/klines_cache.py#L169-L218) |
| `GET /api/trades` | `arm`, `tier` obligatorios; opc. `page` (`1`), `page_size` / `limit` (`100`, `1..1000`), `offset`, `symbol`, `reason` | Puente paginado sobre `get_arm_trades` con `page`, `page_size`, `total_pages`, `start_rank`, `end_rank`, `vault_dir` | `400` si `arm`/`tier` faltan o usan `ALL`/`Todos` | [`http_server.py#L214-L234`](../scripts/web_observatory/http_server.py#L214-L234) |
| Cualquier otra ruta | — | — | `404 {"error": "Not Found"}` | [`http_server.py#L202`](../scripts/web_observatory/http_server.py#L202), [`L238`](../scripts/web_observatory/http_server.py#L238) |

### 3.3 Desglose Funcional de las 5 Pestañas (`/`) y Vista Clásica (`/legacy`)

1. **Tab 1 — `1. Centro de Mando (5x5)`** ([`ui_templates.py#L93-L134`](../scripts/web_observatory/ui_templates.py#L93-L134), [`renderTab1`](../scripts/web_observatory/ui_app_js.py#L205-L216)):
   - **Tabla comparativa de los 5 brazos** (`#armsBody`) para el tier activo (`#gTier`): `OpWallet ($)`, `VaultLocked ($)`, `uPnL ($ / % Cap)`, `E_total_MTM ($ / %)`, `Neto Realizado ($)`, `Trades`, `WinRate`, `Liq`, `Slots (L/S)` y `Drift`; clic en fila invoca `pickArm(arm)`.
   - **Matriz Heatmap 5×5** (`#hmBody`): `5` brazos × `5` tiers (`Micro64` a `Control2000`) coloreados por `e_mtm_pct_w0`, mostrando `$E_total_MTM`, `%`, `T:` y `L:`; clic en celda salta instantáneamente con `jumpCell(arm, tier)`.
   - **4 Diferenciales Causales** (`#diffCards`, [`computeDifferentials`](../scripts/web_observatory/ui_app_js.py#L189-L200)): `M2 - M0`, `M3 - M2`, `M1 - M3` y `M4 - M3` (`d_e_mtm_usd`, `dNet`, `dFees`, `dWR`, `dLiq`) + **Franja Meta `$64 -> $95`** (`#goalStrip`) clicable hacia Tab 5.
2. **Tab 2 — `2. Velas OHLC y Posiciones`** ([`ui_templates.py#L136-L170`](../scripts/web_observatory/ui_templates.py#L136-L170), [`renderTab2`](../scripts/web_observatory/ui_app_js.py#L217-L231), [`drawOhlcChart`](../scripts/web_observatory/ui_charts_js.py#L87-L237)):
   - Selector `#kSym` filtrado estrictamente al universo del brazo activo (`STANDARD_12` / `HIVOL_12` / `UNIVERSE_18`), botones de temporalidad `1m` / `5m` / `15m` / `1h` (`aria-pressed`), indicador `Bybit V5` vs `Offline Fallback` (`#kSrcBadge`), y gráfico `<canvas id="ohlcCanvas">` con soporte DPR (`<= 2.5`), volumen, crosshair interactivo con fecha `America/Santiago`, líneas discontinuas `ENTRY`, `TP`, `SL`, `LIQ 5x` (con clamping `(arriba)`/`(abajo)`) y marcadores `▲`/`▼` de trades cerrados.
   - Tabla `#openBody` ([`renderOpenRows`](../scripts/web_observatory/ui_app_js.py#L105-L119)) con alertas visuales (`row-danger` si `dist_liq_pct < 5%`, `row-zombie` si `edad > 300s`), columnas duales `uPnL ($)`, `% Precio`, `% ROI 5x`, `Fill %`, `MAE bps`, `Edad`, `Poda`; clic en fila invoca `pickSymbol`.
3. **Tab 3 — `3. Tesoreria A+ y Poda`** ([`ui_templates.py#L172-L193`](../scripts/web_observatory/ui_templates.py#L172-L193), [`renderTab3`](../scripts/web_observatory/ui_app_js.py#L232-L250), [`renderEventsTable`](../scripts/web_observatory/ui_app_js.py#L251-L271)):
   - Para `M0`/`M2` muestra banner informativo de baseline congelado V1.2; para `M1`/`M3`/`M4` renderiza 3 tarjetas con barras de progreso CSS: `Sinking Fund` contra `B_max (2.50%)` + marca `B_mid (1.25%)`, `Vault Pending` contra `Lote 1.0% W_0` (`sweeps_count`), y `Vault Locked` + badge de fase (`Payback` / `HouseMoney` / `FifoCap`), `Compound`, `HWM Deficit`, `W_op`, `Effective Clip (21/64 * W_op)` y contadores de poda (`AntiStub`, `BE Decay`, `Emergency`).
   - Tabla `#eventsBody` filtrable por `#evType` (`vault_sweep`, `prune_action`, `liquidation`, `funding_settlement`, `queue_abort`).
4. **Tab 4 — `4. Trades y Capacidad FIFO`** ([`ui_templates.py#L195-L236`](../scripts/web_observatory/ui_templates.py#L195-L236), [`loadTrades`](../scripts/web_observatory/ui_app_js.py#L306-L315), [`loadFifo`](../scripts/web_observatory/ui_app_js.py#L316-L325), [`drawFifoCapacityChart`](../scripts/web_observatory/ui_charts_js.py#L238-L297)):
   - Tabla forense paginada (`50`/`100`/`250`, filtro `#trSym`) con `Fill %` + badge `STUB <15%`, `Bruto`, `Fee In/Out`, `Funding`, `Neto ($ / bps)`, `MFE / MAE bps`, los 4 markouts `+1s / +5s / +15s / +60s`, `Exit Reason`, `Prune Rule` y `Drift E8`.
   - `<canvas id="fifoCanvas">` + tabla `#fifoBody` comparando los `5` tiers (`$64 -> $2,000`) del brazo: barras `Fill %` y `Stub <15% %` + línea `Avg TP bps` + `Neto ($)`.
5. **Tab 5 — `5. Meta $64->$95 y Epistemica`** ([`ui_templates.py#L238-L249`](../scripts/web_observatory/ui_templates.py#L238-L249), [`renderTab5`](../scripts/web_observatory/ui_app_js.py#L272-L290), [`drawGoalSeriesChart`](../scripts/web_observatory/ui_charts_js.py#L298-L364)):
   - 5 tarjetas `#goalCards` con barra de progreso, `Peak`, `Falta`, `ETA` y `1er Hit $95`, más `<canvas id="goalCanvas">` comparando las 5 curvas `E_total_MTM` en `Micro64` contra líneas `$64.00` y `$95 (+48.4%)`.
   - Sección de Auditoría Epistémica (`DIAGNOSTIC_ABLATION_ONLY`, `M_cum = 314`, `t_crit = 4.162`), tarjetas de salud por baúl (`PRESENT`/`MISSING`, `SUMMARY OK`/`LIVE`, `Drift`, bytes/contadores) y telemetría de host (`systemd`, RAM, disco).
6. **Vista Clásica `/legacy`** ([`ui_templates.py#L258-L332`](../scripts/web_observatory/ui_templates.py#L258-L332), [`LEGACY_JS`](../scripts/web_observatory/ui_app_js.py#L387-L437)):
   - Conserva el flujo plano de 1 pantalla con selectores estrictos `#fArm` y `#fTier` (sin `"ALL"`/`"Todos"`), 6 tarjetas KPI (`OpWallet`, `VaultLocked`, `E_total_MTM`, `uPnL ($ / % Cap)`, `Neto Realizado`, `Trades / WR / Liq`), tabla de posiciones abiertas (`renderOpenRows(..., false)`) y tabla paginada de trades cerrados (`100` filas/página).

---

## 4. Prueba de Cero `"Todos"` / `"ALL"` y Cero CDNs

- **Lógica estricta de resolución** ([`scripts/web_observatory/__init__.py#L43-L91`](../scripts/web_observatory/__init__.py#L43-L91)):
  - `_FORBIDDEN = frozenset({"", "all", "todos", "todas", "todo", "any", "*", "all_arms", "all_tiers"})` (`#L43`).
  - [`is_forbidden_all(raw)`](../scripts/web_observatory/__init__.py#L46-L53) rechaza `None`, cualquier miembro de `_FORBIDDEN`, `*`, prefijos `"todos "` / `"todas "` / `"all "` y listas `,`/`;` que contengan un token prohibido.
  - [`resolve_arm_strict(raw)`](../scripts/web_observatory/__init__.py#L67-L73) exige que `!is_forbidden_all(raw)` y que `compact_arm_key(raw)` pertenezca a `ARM_ALIASES` (solo los 5 brazos V1.3, sin aceptar agregados).
  - [`resolve_tier_strict(raw)`](../scripts/web_observatory/__init__.py#L76-L83) exige `!is_forbidden_all(raw)` y coincidencia exacta en `_TIER_ALIASES` (`Micro64`, `Tier200`, `Tier500`, `Tier1000`, `Control2000`).
  - Tanto `VaultObservatoryStore` ([`vault_store.py#L348-L350`](../scripts/web_observatory/vault_store.py#L348-L350), [`L374-L375`](../scripts/web_observatory/vault_store.py#L374-L375), [`L386`](../scripts/web_observatory/vault_store.py#L386), [`L403-L404`](../scripts/web_observatory/vault_store.py#L403-L404)) como `KlinesCache.get_klines` ([`klines_cache.py#L171-L177`](../scripts/web_observatory/klines_cache.py#L171-L177)) propagan `ValueError`, que [`ObservatoryHandler.do_GET`](../scripts/web_observatory/http_server.py#L235-L237) traduce en **`HTTP 400`** `{"error": "..."}`.
- **Prueba HTTP `400` sobre 22 consultas inválidas** ([`test_2_rich_5vault_http_200_and_strict_400`](../scripts/tools/test_v13_web_observatory.py#L301-L316)): verifica rechazo `HTTP 400` con payload `{"error": ...}` en los `22` endpoints de borde: `5` combinaciones en `/api/vault/.../trades` (`tier=ALL`, `tier=Todos`, `arm=ALL`, `arm=Todos`, sin `tier`), `3` en `/api/vault/.../events`, `2` en `/api/vault/.../fifo`, `7` en `/api/klines` (incluidos `interval=7m` y `symbol=BADCOIN`), y `5` en `/api/trades`.
- **Auditoría HTML DOM `<select>` / `<option>` & Cero CDNs** ([`test_3_strict_html_audit_zero_all_zero_cdn_and_required_ui_tokens`](../scripts/tools/test_v13_web_observatory.py#L320-L348)):
  - `_SelectAuditParser` (`HTMLParser`, `#L45-L74`) inspecciona todos los `<select>` y `<option>` tanto en `/` (`#gArm`, `#gTier`, `#kSym`, `#evType`, `#trSym`, `#trSize`) como en `/legacy` (`#fArm`, `#fTier`, `#fSym`, `#fReason`, `#fSize`): ningún `value` ni texto `<option>` contiene `"all"` o `"todos"`, `#gArm`/`#fArm` listan exactamente los `5` brazos `V13_ARMS` y `#gTier`/`#fTier` los `5` tiers `V13_TIERS` (`#L331-L337`).
  - Se certifica la ausencia total de `"http://"`, `"https://"`, `"fonts.googleapis"`, `"unpkg.com"`, `"jsdelivr"`, `"cdnjs"`, `"tailwindcss"` y `"chart.js"` en `/` y `/legacy` (`#L338-L340`).

---

## 5. Prueba Contable (`E_total_MTM`, Anti-Doble-Conteo, Dual `uPnL $/%`, Opción A+ & Meta `$64 -> $95`)

### 5.1 Identidad `E_total_MTM` y Prueba Anti-Doble-Conteo

En el motor Rust ([`ablation_ledger.rs#L87-L89`](../src/application/ablation_ledger.rs#L87-L89) y [`ablation_metrics.rs#L165-L190`](../src/application/ablation_metrics.rs#L165-L190)), `ArmMetricsSnapshot.wallet_e8` exporta únicamente el wallet operativo `l.wallet_e8`, mientras que `total_wallet_e8 = l.wallet_e8 + l.vault_locked_e8()` y `equity_mtm_e8 = total_wallet_e8 + upnl` **ya incluyen `VaultLocked`**. En [`_build_portfolio_row`](../scripts/web_observatory/vault_store.py#L192-L206), el observatorio nunca suma `vault_locked_e8` sobre `equity_mtm_e8`; extrae los tres sumandos ortogonales (`#L192-L195`, `#L206`):

$$\text{E\_total\_MTM\_e8} = \text{OpWallet\_e8} + \text{uPnL\_open\_e8} + \text{VaultLocked\_e8}$$

- **Prueba determinista `M1` (`test_4`)** ([`test_v13_web_observatory.py#L141-L142`](../scripts/tools/test_v13_web_observatory.py#L141-L142), [`L357-L361`](../scripts/tools/test_v13_web_observatory.py#L357-L361)): para `M1M2SteroidsHiVol` en `Micro64` con `op_wallet_e8 = 8_000_000_000` (`$80.00`), `upnl_e8 = -200_000_000` (`-$2.00`), `vault_locked_e8 = 1_200_000_000` (`$12.00`) y `equity_mtm_e8 = 9_000_000_000` (`$90.00`), `/api/status` retorna exactamente **`$90.00`** (`9_000_000_000` E8) y rechaza explícitamente `$102.00` (`assertNotAlmostEqual(..., 102.0)`).

### 5.2 Identidades Opción A+, Dual `uPnL $ / %` & Meta `$64 -> $95`

- **Identidades Opción A+ paritarias con [`src/domain/treasury.rs`](../src/domain/treasury.rs#L43-L45)** ([`vault_store.py#L194-L215`](../scripts/web_observatory/vault_store.py#L194-L215), [`treasury.rs#L112-L132`](../src/domain/treasury.rs#L112-L132)):
  - `w_op_e8 = w0_e8 + compound_e8` (`#L197`).
  - `b_mid_e8 = (w_op_e8 * 125) // 10_000` (`1.25% * W_op`, `#L214`).
  - `b_max_e8 = (w_op_e8 * 250) // 10_000` (`2.50% * W_op`, `#L214`).
  - `min_sweep_lot_e8 = w0_e8 // 100 if w0_e8 >= 100 else 1` (`1.0% * W_0`, `#L214`).
  - `deficit_e8 = pick("deficit_e8") or max(0, w0_e8 + compound_e8 + sinking_fund_e8 + vault_pending_e8 - op_wallet_e8)` (`#L199`).
  - `effective_clip_e8 = pick("effective_clip_e8") or (w_op_e8 * 21) // 64` (`#L198`, `#L204`).
- **Dual `uPnL $ / %`**:
  - **Portafolio** ([`vault_store.py#L211`](../scripts/web_observatory/vault_store.py#L211)): `upnl_usd = upnl_e8 / 1e8` y `upnl_pct_cap = (upnl_e8 / max(1, w_op_e8)) * 100.0` (`uPnL / W_op`, probado en `M1` `Micro64`: `-200_000_000 / 8_000_000_000 = -2.5%`, [`L362-L363`](../scripts/tools/test_v13_web_observatory.py#L362-L363)).
  - **Posición Abierta** ([`vault_store.py#L228-L242`](../scripts/web_observatory/vault_store.py#L228-L242)): `notional_e8 = (entry_e8 * qty_e8) // E8`, `margin_e8 = notional_e8 // 5` (margen 5×), `upnl_pct_price = round((upnl_e8 / notional_e8) * 100.0, 4)` (`uPnL / Notional`) y `upnl_roi_5x_pct = round((upnl_e8 / margin_e8) * 100.0, 3)` (`uPnL / Margin`); probado en `SOLUSDT` de `M3` (`+$3.00` sobre `$150` nocional / `$30` margen -> `+2.0%` precio / `+10.0%` ROI 5×, [`L365-L367`](../scripts/tools/test_v13_web_observatory.py#L365-L367)).
- **Meta `$64 -> $95` (`+48.44%`)** ([`goal_metrics.py#L19-L42`](../scripts/web_observatory/goal_metrics.py#L19-L42), [`L110-L185`](../scripts/web_observatory/goal_metrics.py#L110-L185)):
  - `first_hit_95_utc` (`#L149-L150`) registra la primera marca `t > 0` con `tot >= 95 * 10^8` (verificado en `M3` `hit_95=True` en `TS_2` vs `M1` `hit_95=False`, `remaining_usd=5.0`, [`L369-L376`](../scripts/tools/test_v13_web_observatory.py#L369-L376)).
  - `eta_hours` (`#L157-L163`) solo se estima si `!hit_95`, `len(pts) >= 2`, `elapsed_h >= 0.25` (**compuerta `>= 15m`**) y `cur_usd > 64.0`.
  - `compress_series(series, max_points=300)` (`#L19-L42`, `#L182`) reduce la serie a `<= 300` puntos preservando inicio (`0`), final (`n - 1`), `peak_idx` y primer cruce `>= $95` (`hit_idx`).

---

## 6. Evidencia Verbatim de las 6 Compuertas Bloqueantes

| Compuerta | Comando / Alcance | Exit | Evidencia Verbatim Observada |
|---|---|---:|---|
| **Gate 1 (`0` diff congelado)** | `git diff` sobre rutas congeladas + `test_py_c02_c03_fixes.py` | `0` | `frozen_diff_len=0 c02_diff_len=0` |
| **Gate 2 (`cargo test`)** | `cargo test --all-targets` | `0` | `47 passed; 0 failed` (`11+6+12+3+3+4+4+4`, `CARGO_EXIT=0`) |
| **Gate 3 (`py_compile`)** | Compilación de todos los `.py` con `PYTHONPYCACHEPREFIX` externo | `0` | `compiled_count=20 compile_failures=0` |
| **Gate 4 (Suites Python + `--self-test`)** | `python -B` sobre las `5` suites `unittest` + Telegram `--self-test` | `0` | `test_py_c02_c03_fixes.py` (`7/7`, `0.494s`), `test_record_raw_tape.py` (`8/8`, `4.400s`), `test_select_v13_universe.py` (`7/7`, `0.568s`), `test_v13_prompt4_integration.py` (`11/11`, `2.941s`), `test_v13_web_observatory.py` (`5/5`, `2.915s`), `vortex_paper_ablation_telegram.py --self-test` (`PASS`, `0` network calls) -> **`38/38` unittest + `--self-test` PASS!** |
| **Gate 5 (Encoding, límites e higiene)** | Auditoría `python -B` en repo y `data_local/` | `0` | UTF-8 no BOM (`bom=False`), pure LF (`cr=False`), `pycache_dirs_count=0`, todos los `9` `scripts/web_observatory/*.py` `<= 450` líneas (máx. `437`), `data_local/` intacto |
| **Gate 6 (E2E Release + CLI Web vivo)** | `target/release/vortex-alfa.exe` + subproceso `vortex_paper_ablation_web.py --vault-dir ... --offline-klines` | `0` | Real `target/release/vortex-alfa.exe` (`engine_rc=0 vaults=5`) + `GET /` `200`, `GET /api/status` `200` (`FINAL_SUMMARY`, `portfolios=25`, `vaults=5`, `drift_e8=0`), `GET /api/audit` `200` (`DIAGNOSTIC_ABLATION_ONLY`, `vaults=5`, `drift_e8=0`), `GET /api/klines` `200` (`vault_offline_fallback`, `SOLUSDT`), terminación limpia y limpieza temp (`GATE6_EXIT=0`) |
