# VORTEX-ALFA-4.1 — Reporte Forense Fase V4.1-C: Capa Satélite RAM-Acotada, Telegram `Tier100`, `deploy/v4/` y Certificación E2E + Caos

> **Estado**: **FASE V4.1-C CERRADA Y CERTIFICADA (`GO` PRE-DESPLIEGUE `168 h` EN `sniper-tokio-4`)** | **Rama**: `main` | **Núcleo Rust Congelado**: `0` bytes de diff en `src/`, `Cargo.toml`, `tests/` y `scripts/research/` (`56` `.rs` / `10,360` L, `3` deps, `M_cum_ref = 327`, `t_crit = 4.1691`) | **Capa Satélite**: `web_observatory/` `3,454` L (`9` módulos) + `vortex_paper_ablation_web.py` `392` L + `vortex_alfa4_telegram.py` `1,843` L (`100%` stdlib pura, `0` CDNs) | **RAM Medida Observatorio**: `tracemalloc` `cur=3.917 MiB` / `peak=4.647 MiB` (`< 25 MiB`; ref previa `3.930 MiB`), RSS vivo `:8794` = `28.66 MiB` (`< 160 MiB` `MemoryHigh`; ref previa `28.35 MiB`) | **Compuertas**: Rust `84/84` (`14` suites) + Python `42/42` + `--self-test` + `certify_v4_e2e.py --full` (`Cert A/B/C PASS`, `drift_e8 = 0`) | **Codificación**: `100%` UTF-8 sin BOM + LF (`\n`), `0` `__pycache__/` | **Reglas de Trading**: `0` alteraciones

---

## 1. Inventario Completo de Archivos y Conteo Exacto de Líneas

### 1.1 Resumen de Capa Python, `deploy/v4/` y `DOCS/` (Fase V4.1-C)

En Fase V4.1-C se modificaron **`24`** archivos de capa satélite/despliegue/certificación y se crearon/actualizaron **`2`** documentos en `DOCS/` (`26` archivos totales en alcance V4.1-C):
- **Observatorio Web `:8794` (`scripts/web_observatory/` + `vortex_paper_ablation_web.py`)**: `9` submódulos (`3,454` L) + fachada CLI (`392` L) = **`3,846` líneas** en Python 3 stdlib pura, cero CDNs externos y cero directorios `__pycache__/`.
- **Notificador Telegram V4.1 (`scripts/vortex_alfa4_telegram.py`)**: **`1,843` líneas** en Python 3 stdlib pura (`--tiers Tier100 --heartbeat-secs 0` sin resumen por defecto).
- **Lanzador Pilot Windows (`scripts/run_pilot_15m.ps1`)**: **`58` líneas** (`--tiers 100,200,1000,2000`).
- **Empaquetado `systemd` (`deploy/v4/`)**: `6` archivos (**`578` líneas** totales) para despliegue single-shot `168 h` en `sniper-tokio-4`.
- **Suites y Certificador (`scripts/tools/`)**: `6` archivos actualizados en V4.1-C (**`5,191` líneas**) sobre un directorio total de `10` herramientas/suites.
- **Documentación (`DOCS/`)**: `1` reporte creado ([`PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md`](./PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md)) y `1` índice maestro actualizado ([`INDEX.md`](./INDEX.md), `198` L).
- **Validación estática de codificación e higiene**: `100%` UTF-8 sin BOM y terminadores LF-only (`\n`), `0` directorios `__pycache__/`, `0` dependencias externas en Python (`stdlib` pura), `0` CDNs externos y `0` tokens V3 o V4.0 purgados.

### 1.2 Tabla Exacta de Inventario y Conteos Verificados (`26` Archivos V4.1-C)

| # | Archivo | Acción | Líneas | Rol Técnico Exacto en Fase V4.1-C |
|---:|---|---|---:|---|
| `1` | [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py) | `MODIFICADO` | `143` | Constantes V4.1 (`M_CUM_V4 = 327`, `T_CRIT_V4 = 4.1691`, `$100->$150`), `9` brazos (`V4_ARMS`, `M3CycleV1/V2`, sin `V3`), `4` tiers (`Tier100..2000`), `8` pares `CAUSAL_DIFF_PAIRS` y resolvedores estrictos (`resolve_arm_strict`, `resolve_tier_strict`). |
| `2` | [`scripts/web_observatory/goal_metrics.py`](../scripts/web_observatory/goal_metrics.py) | `MODIFICADO` | `225` | Tracker observacional `Tier100` `$100 -> $150` (`+50.00%`), streaming `_stream_tier100_compact` en tuplas `(ts_s, e_mtm_usd)` con `compress_compact_series(..., 300)`, anti-doble-conteo `tier100_compact_from_tier` y cálculo ETA. |
| `3` | [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) | `MODIFICADO` | `1,162` | Motor `VaultObservatoryStore` RAM-acotado (`_JsonlTail` `256 KiB`, `__slots__`, `sys.intern`, deques `2000`/`1000`/`1500`/`240`, `markouts_by_tid` 4-tuplas `<= 2000`, descarte `queue_abort`/`post_close_update` reteniendo métricas), `36p`/`32d`, `feeder_health`, `post_close_summary`, `mid_e8_coverage` y salud de `3` servicios. |
| `4` | [`scripts/web_observatory/klines_cache.py`](../scripts/web_observatory/klines_cache.py) | `MODIFICADO` | `278` | Caché LRU (`128` entradas, TTL `15.0 s`) Bybit V5 (`User-Agent: VORTEX-ALFA-4.1/4.1`) + fallback offline streaming `_iter_jsonl_tail` (`_MAX_SCAN_BYTES = 1 MiB`), `_Bucketizer` `__slots__`, prioridad a `mid_points`/`mid_e8` en RAM y overlays `ENTRY`/`TP`/`SL`/`LIQ`. |
| `5` | [`scripts/web_observatory/http_server.py`](../scripts/web_observatory/http_server.py) | `MODIFICADO` | `302` | Router estricto `make_observatory_handler`: caché TTL `2.0 s` de bytes JSON en `/api/status` bajo `threading.Lock` con invalidación `stat(mtime_ns, size)`, matriz `9 x N` (`heatmap` sin `heatmap_9x3`), `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades` y `HTTP 400` estricto ante agregados/purgados. |
| `6` | [`scripts/web_observatory/ui_styles.py`](../scripts/web_observatory/ui_styles.py) | `MODIFICADO` | `132` | CSS autocontenido en modo oscuro (`.b-cyc`, `.b-lock`, `.bar-track`, cabeceras fijas, pestañas accesibles, cero CDNs). |
| `7` | [`scripts/web_observatory/ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) | `MODIFICADO` | `371` | Motor HTML5 `<canvas>` offline (`ARM_COLORS` para los `9` brazos V4.1, velas OHLC + `ENTRY`/`TP`/`SL`/`LIQ 5x`, capacidad FIFO `Tier100..Tier2000`, curvas `$100->$150`). |
| `8` | [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) | `MODIFICADO` | `504` | Controladores vanilla JS (`COMMON_JS`, `APP_JS`, `LEGACY_JS`): `9` brazos V4.1, `8` diferenciales, tabla `cycleBody` (`G_c/G_min`, `LiqDebt/Paid`, `babies_spared`, `r% vs theta%`, `Limbo`), `vol_cap`, `epistemicSummary` (`feeder_health`, `post_close_summary`, `mid_e8_coverage`) y `/legacy`. |
| `9` | [`scripts/web_observatory/ui_templates.py`](../scripts/web_observatory/ui_templates.py) | `MODIFICADO` | `337` | Plantillas HTML5 standalone (`render_dashboard_html`, `render_legacy_html`): selectores `9` brazos V4.1 / `4` tiers sin `ALL`/`Todos`, columna `VolCap`, `cycle_flush`, barras Opción A+ `1.75%`/`3.50%` y cero CDNs. |
| `10` | [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | `MODIFICADO` | `392` | Fachada CLI `:8794`, `BoundedThreadingHTTPServer` (`max_workers=8`, `daemon_threads=True`), cableado `VaultObservatoryStore` + `KlinesCache` y `PilotStateStore` (`_JsonlTail`, `M_cum_ref=327`, `vol_cap`, 12 portafolios Ref retrocompat). |
| `11` | [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py) | `MODIFICADO` | `1,843` | Notificador anti-spam `🧬 [VORTEX-ALFA-4.1 | CICLOS $0]` (`9` baúles V4.1, default `--tiers Tier100 --heartbeat-secs 0 --include-tp-arm ALL --tp-tier Tier100`, `--eof-summary` `False`, streaming `O(1)` `_iter_new_jsonl_rows`, `--self-test`). |
| `12` | [`scripts/run_pilot_15m.ps1`](../scripts/run_pilot_15m.ps1) | `MODIFICADO` | `58` | Lanzador PowerShell 5.1 piloto `15 min` con `--tiers 100,200,1000,2000` y observatorio `:8794`. |
| `13` | [`deploy/v4/install_v4_tokio.sh`](../deploy/v4/install_v4_tokio.sh) | `MODIFICADO` | `314` | Instalador idempotente `168 h` para `sniper-tokio-4` (`36` portafolios, NTP, `>= 5 GiB`, `.env` modo `600` sin sobrescribir ni imprimir secretos, `cargo build --release -j 1`, `3` unidades sin `systemctl enable`, `--dry-run`). |
| `14` | [`deploy/v4/run_v4_168h.sh`](../deploy/v4/run_v4_168h.sh) | `MODIFICADO` | `126` | Wrapper FIFO (`live_feeder_bybit.py --universe v4` -> `vortex-alfa paper-live-ablation --tiers 100,200,1000,2000 --vault-dir data_local/vault_v4_168h --out-jsonl /dev/null`, sin `--trades-jsonl`, forward `SIGINT`/`SIGTERM` solo al feeder). |
| `15` | [`deploy/v4/run_v4_web.sh`](../deploy/v4/run_v4_web.sh) | `MODIFICADO` | `45` | Wrapper loopback `127.0.0.1:8794` (`python3 -u -B`), detección `--vault-dir` por `--help` sin `--events-jsonl`/`--trades-jsonl`. |
| `16` | [`deploy/v4/vortex-alfa4-168h.service`](../deploy/v4/vortex-alfa4-168h.service) | `MODIFICADO` | `31` | Unidad single-shot (`36 Portfolios, 9 Vaults`, `Restart=no`, `MemoryHigh=640M`, `MemoryMax=1024M`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30`). |
| `17` | [`deploy/v4/vortex-alfa4-web.service`](../deploy/v4/vortex-alfa4-web.service) | `MODIFICADO` | `32` | Unidad observatorio loopback (`Environment="MALLOC_ARENA_MAX=2"`, `MemoryHigh=160M`, `MemoryMax=256M`, `VORTEX_WEB_PORT=8794`, `ReadOnlyPaths=.../data_local`). |
| `18` | [`deploy/v4/vortex-alfa4-tg.service`](../deploy/v4/vortex-alfa4-tg.service) | `MODIFICADO` | `30` | Unidad Telegram V4.1 (`--vault-dir data_local/vault_v4_168h --tiers Tier100 --heartbeat-secs 0 --state-file data_local/v4_tg_state.json`, `EnvironmentFile=.../.env`, `MemoryHigh=96M`, `MemoryMax=128M`, `Restart=on-failure`). |
| `19` | [`scripts/tools/test_py_c02_c03_fixes.py`](../scripts/tools/test_py_c02_c03_fixes.py) | `MODIFICADO` | `669` | Suite `unittest` + E2E Rust NDJSON verificando retrocompatibilidad `PilotStateStore` (`12` Ref, `M_cum_ref=327`, `vol_cap`) y rollover C03. |
| `20` | [`scripts/tools/test_v4_integration.py`](../scripts/tools/test_v4_integration.py) | `MODIFICADO` | `876` | Suite `unittest` + Release E2E (`24` syms `v4`/`v13`, 10-topic Bybit, `1000PEPEUSDT`, endurecimiento `deploy/v4/`, `0` secretos/V3/V4.0 y `9 x 4 = 36` E2E con `post_close_update > 0`). |
| `21` | [`scripts/tools/test_v4_telegram.py`](../scripts/tools/test_v4_telegram.py) | `MODIFICADO` | `1,606` | Suite offline (`9` tests, `0` red) cubriendo contrato `Tier100` sin resumen, `CycleFlushV1/V2`, `IsolatedLiquidation`, `PruneEmergency` 2A/2B, `VaultSweep`, `$100->$150` anti-double-count, opt-in HB/EOF, dedup en reinicio, HTTP 429 y `--self-test`. |
| `22` | [`scripts/tools/test_v4_web_observatory.py`](../scripts/tools/test_v4_web_observatory.py) | `MODIFICADO` | `1,031` | Suite HTTP `ThreadingHTTPServer` + `tracemalloc` (`< 25 MiB` en carga masiva) + caché `/api/status` `2.0 s` + invalidación `stat` + auditoría HTML `0` CDNs/V4.0 + Release E2E `24` syms. |
| `23` | [`scripts/tools/certify_v4_e2e.py`](../scripts/tools/certify_v4_e2e.py) | `MODIFICADO` | `959` | Certificador E2E pre-despliegue: Cert A (anti-cruce V3/V4.0 + 4 Leyes D), Cert B (Smoke vivo `24` syms `180 s` + Web RSS `< 160 MiB` + TG `Tier100`), Cert C (Chaos `1–4` + `git archive`), limpieza `%TEMP%`. |
| `24` | [`scripts/tools/README.md`](../scripts/tools/README.md) | `MODIFICADO` | `50` | Inventario actualizado V4.1-C de `scripts/`, `scripts/web_observatory/`, `scripts/tools/` y `deploy/v4/`. |
| `25` | [`DOCS/PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md`](./PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md) | `CREADO` | `324` | Este reporte forense final de Fase V4.1-C y certificación `GO` pre-despliegue. |
| `26` | [`DOCS/INDEX.md`](./INDEX.md) | `MODIFICADO` | `198` | Índice maestro actualizado a `VORTEX-ALFA-4.1`, `9 x 4 = 36`, `M_cum_ref = 327` (`t_crit = 4.1691`), `84/84` Rust + `42/42` Python, conteos `scripts/`/`deploy/v4/` y registro del reporte V4.1-C. |

*(Nota: [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) (`1,493` L) y el resto de `scripts/tools/` [`record_raw_tape.py` (`825` L), `select_v13_universe.py` (`591` L), `test_record_raw_tape.py` (`522` L), `test_select_v13_universe.py` (`397` L)] permanecieron intactos desde fases previas).*

---

## 2. Auditoría de los 6 Parches Obligatorios de Refactor RAM + Evidencia Medida de Consumo

### 2.1 Trazabilidad Exacta de los 6 Parches (`parche -> file:line`)

1. **Parche 1 — Streaming Tailer Incremental en Chunks de `256 KiB` (`_JsonlTail` + `PilotStateStore`)**:
   - [`_JsonlTail`](../scripts/web_observatory/vault_store.py#L101-L158) define `__slots__ = ("offset", "partial", "sig")`, `CHUNK_BYTES = 256 * 1024` (`256 KiB`, `:103`) y `MAX_PARTIAL_BYTES = 4 * 1024 * 1024` (`4 MiB`, `:104`).
   - En `poll()` (`:111-158`), verifica `(st.st_mtime_ns, st.st_size, st_ino)` (`:124-128`), resetea ante truncado o cambio de inodo (`:128-132`), posiciona `fh.seek(self.offset)` y consume incrementos mediante `while self.offset < st.st_size and (chunk := fh.read(self.CHUNK_BYTES))` (`:135`), eliminando lecturas completas (`read_text()`) de archivos JSONL multi-megabyte en `168 h`.
   - [`PilotStateStore`](../scripts/vortex_paper_ablation_web.py#L117-L189) reutiliza `_JsonlTail()` (`:124`) para `events_path` y `trades_path` con `self._trades: deque[dict[str, Any]] = deque(maxlen=MAX_STORED_TRADES)` (`MAX_STORED_TRADES = 2000`, `:33,128`).

2. **Parche 2 — Registros `__slots__`, `sys.intern()`, Colas Acotadas y Descarte de Ruido**:
   - Clases compactadas con `__slots__` en `vault_store.py`: [`_TradeRec`](../scripts/web_observatory/vault_store.py#L161-L228), [`_EventRec`](../scripts/web_observatory/vault_store.py#L231-L290) (`_EVENT_OPT_SLOTS`, `:36-44`), [`_RegimePoint`](../scripts/web_observatory/vault_store.py#L293-L301) y [`_FifoAccum`](../scripts/web_observatory/vault_store.py#L304-L328) (`sample: deque[float] = deque(maxlen=512)`).
   - Internado de cadenas repetidas vía `sys.intern()` (`_opt_intern` `:70-71`, `arm`/`tier`/`symbol`/`side`/`exit_reason`/`prune_rule` en `_TradeRec` `:175-188`, `_EventRec` `:237-241,259-276`, `event_counts` `:414` y `mid_history_by_sym` `:488`).
   - Topes acotados en [`_ArmVaultCache`](../scripts/web_observatory/vault_store.py#L30-L35,L331-L341):
     - `trades`: `deque(maxlen=_TRADES_MAXLEN)` (`2000`, `:30,335`).
     - `events`: `deque(maxlen=_EVENTS_MAXLEN)` (`1000`, `:31,336`).
     - `markouts_by_tid`: `OrderedDict` acotado a `<= _MARKOUTS_MAXLEN` (`2000`, `:32,337,440-443`) almacenando únicamente 4-tuplas `(m1s, m5s, m15s, m60s)` (`:434-439`), eliminando la colección separada `markout_events`.
     - `regime_history`: `deque(maxlen=_REGIME_MAXLEN)` (`1500`, `:33,338`).
     - `mid_history_by_sym`: `dict[str, deque[tuple[int, float]]]` con `deque(maxlen=_MID_SYM_MAXLEN)` (`240` puntos por símbolo, `:34,340,489-493`).
     - `feeder_events`: `deque(maxlen=_FEEDER_MAXLEN)` (`20`, `:35,341`).
   - Descarte de alto volumen en `ingest_event()` (`:416-430`):
     - `queue_abort` (`:416-417`): incrementa `event_counts[(tier, "queue_abort")]` y retorna sin almacenar objeto.
     - `post_close_update` (`:419-430`): actualiza contadores y acumuladores resumidos (`post_close_total`, `post_close_completed`, `post_close_hit_p8_up`, `post_close_hit_p8_down`, `post_close_sum_mfe`, `post_close_sum_mae`) sin retener filas en `self.events` (`get_arm_events` `:1024-1028` retorna `total_matched` desde `counts` e `items: []`).

3. **Parche 3 — Serie `Tier100` Compactada en Tuplas + Meta `$100 -> $150` (`+50.00%`)**:
   - [`_ArmVaultCache.tier100_series`](../scripts/web_observatory/vault_store.py#L339,L501-L510) y [`VaultObservatoryStore._ingest_leg_event`](../scripts/web_observatory/vault_store.py#L740-L749) guardan exclusivamente tuplas `(ts_s, e_mtm_usd)` vía [`tier100_compact_from_tier`](../scripts/web_observatory/goal_metrics.py#L64-L75) (`op_wallet + upnl + vault_locked`, sin doble conteo).
   - Al superar `600` puntos (`vault_store.py:508-509,748-749`; `goal_metrics.py:103-104`), [`compress_compact_series(..., 300)`](../scripts/web_observatory/goal_metrics.py#L38-L48) compacta determinísticamente a `<= 300` puntos preservando primer punto, último punto, máximo y primer cruce `>= $150.0`.
   - [`compute_goal_100_to_150`](../scripts/web_observatory/goal_metrics.py#L146-L225) expone el progreso observacional `$100 -> $150` (`GOAL_START_USD = 100.0`, `GOAL_TARGET_USD = 150.0`, `+50.00%`) para los `9` brazos en `Tier100`.

4. **Parche 4 — `KlinesCache._offline_candles()` Streaming `1 MiB` + `mid_e8` en RAM + LRU `128`**:
   - [`_iter_jsonl_tail`](../scripts/web_observatory/klines_cache.py#L38-L55) acota el escaneo offline de disco a `_MAX_SCAN_BYTES = 1 * 1024 * 1024` (`1 MiB`, `:24`) mediante `seek(sz - _MAX_SCAN_BYTES)` y descarte de la línea parcial inicial.
   - [`_Bucketizer`](../scripts/web_observatory/klines_cache.py#L70-L106) con `__slots__` agrega OHLC en una sola pasada sin materializar listas de ticks.
   - [`_offline_candles`](../scripts/web_observatory/klines_cache.py#L165-L226) prioriza `ctx["mid_points"]` / `price_points` ya residentes en RAM (`mid_history_by_sym` alimentado desde `mid_e8` de `regime_1m.jsonl`, `:170-175`), cayendo solo si falta historial al tail streaming de `regime_1m.jsonl` (`mid_e8`, `:178-189`), `events.jsonl`/`trades.jsonl` (`:192-205`) y posiciones abiertas (`:207-225`).
   - Caché `OrderedDict` LRU de `max_entries = 128` (`:114,122,124-142`) con `_OFFLINE_CACHE_TTL_S = 15.0` (`:25,259`).

5. **Parche 5 — Caché TTL `2.0 s` de Bytes JSON en `/api/status` + Invalidación `stat` + Servidor HTTP Acotado**:
   - [`make_observatory_handler`](../scripts/web_observatory/http_server.py#L169-L192) implementa caché en bytes JSON serializados para `/api/status` con `status_cache_ttl_s = 2.0` (`:170`) bajo `status_lock = threading.Lock()` (`:173-192`).
   - `_get_status_bytes()` (`:177-192`) evalúa `_status_disk_sig(store)` (`_file_sig` de `latest_state.json` y `summary_all.json` vía `(st.st_mtime_ns, st.st_size)`, `:43-57`): ante cualquier mutación en disco invalida inmediatamente el caché sin esperar la expiración de `2.0 s`.
   - Eliminada la estructura redundante `heatmap_9x3` (se emite únicamente `"heatmap"` `9 x N`, `http_server.py:130`).
   - [`BoundedThreadingHTTPServer`](../scripts/vortex_paper_ablation_web.py#L37-L59,L375) fija `daemon_threads = True`, `allow_reuse_address = True` y `threading.BoundedSemaphore(max_workers=8)` (`:43-44,375`), acotando concurrencia de hilos bajo ráfagas HTTP.

6. **Parche 6 — Contención de Arenas `glibc` y Cuotas `systemd` en `vortex-alfa4-web.service`**:
   - [`deploy/v4/vortex-alfa4-web.service:15,19-20`](../deploy/v4/vortex-alfa4-web.service#L15-L20) fija `Environment="MALLOC_ARENA_MAX=2"` (`:15`), `MemoryHigh=160M` (`:19`) y `MemoryMax=256M` (`:20`), mitigando retención de arenas por hilos en `t3.small`.

### 2.2 Evidencia Medida de Consumo RAM y Cobertura V4.1 en Web UI (`:8794`)

| Medición | Carga / Escenario | Valor Medido (Cierre Final) | Referencia Previa Reportada | Límite / Umbral | Estado |
|---|---|---:|---:|---:|---|
| **`tracemalloc` Heap (`VaultObservatoryStore`)** | `test_ram_bounds_streaming_and_status_cache_ttl` (`5,000` trades, `25,000` `queue_abort`, `5,000` `post_close_update`, `2,500` `markout_update`, `1,500` `cycle_flush`, `2,500` pulsos `regime_1m` × `24` syms con `mid_e8`) | `cur_mib = 3.917 MiB` / `peak_mib = 4.647 MiB` | `cur_mib = 3.930 MiB` (`3.927 MiB` previa) / `peak_mib = 4.647 MiB` | `< 25.0 MiB` | **PASS** |
| **RSS Vivo Proceso `:8794` (`Cert B`)** | Subproceso real `vortex_paper_ablation_web.py` sirviendo `9` baúles × `4` tiers = `36` portafolios (`_process_rss_mib`) | **`web_rss_mib = 28.66 MiB`** (`225,473` eventos cinta) | **`web_rss_mib = 28.35 MiB`** (`287,265` eventos cinta) | `< 160 MiB` (`MemoryHigh`) | **PASS** |

**Cobertura Funcional V4.1 Verificada en Web UI (`:8794`, HTTP `200`/`400`)**:
- **Parámetros estadísticos y matriz**: `M_cum = 327`, `t_crit = 4.1691`, matriz **`9 x 4 = 36`** portafolios (`Tier100/200/1000/2000`), **`8`** pares diferenciales × `4` tiers = **`32`** diferenciales causales (`CAUSAL_DIFF_PAIRS`).
- **Telemetría Cycle-Flush y epistémica expuesta**: `cycle_op_gain_e8`, `liq_debt_e8`, `debt_paid_e8`, `babies_spared`, `vetoes.vol_cap`, `feeder_health`, `post_close_summary`, `mid_e8_coverage` y `goal_100_to_150` (`$100 -> $150`).
- **Purga y validación estricta**: `0` ocurrencias de tokens purgados (`V3`, `ARMED`, `entry_freeze`, `Micro64`, `Control2000`, `Tier500`, `r_min_pct`) en JSON/HTML/JS; `0` CDNs externos; **`HTTP 400`** estricto ante agregados (`ALL`, `Todos`, `*`) o identificadores V4.0 purgados en `/api/vault/*`, `/api/klines` y `/api/trades`.

---

## 3. Contrato Telegram V4.1 (`--tiers Tier100 --heartbeat-secs 0` Sin Resumen)

Implementado en [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py) (`1,843` L, stdlib pura) y ejecutado por [`deploy/v4/vortex-alfa4-tg.service`](../deploy/v4/vortex-alfa4-tg.service):

- **Topología y Defaults V4.1**:
  - `9` baúles V4.1 (`V4_ARMS` `:54-64`, `REF_ARMS = {M3Ref, M1Ref, M4Ref}` `:71`, `6` brazos `CycleV1/V2` incl. `M3CycleV1/V2`) y `4` tiers (`Tier100/200/1000/2000`, `:115-120`).
  - Etiqueta fija `DEFAULT_TAG = "🧬 [VORTEX-ALFA-4.1 | CICLOS $0]"` (`:26`).
  - Defaults bloqueados en CLI (`:29-33,1776-1783`) y unidad `systemd` (`vortex-alfa4-tg.service:14`): `--tiers Tier100`, `--heartbeat-secs 0`, `--include-tp-arm ALL`, `--tp-tier Tier100`, `--eof-summary` **`False`** por defecto (`--no-eof-summary`).
- **Filtrado Estricto `Tier100` y Formateo Exacto**:
  - **Cierres normales** (`NORMAL_TRADE_EXIT_REASONS = {"TakeProfitSv", "BreakevenDecay"}` `:43`, `format_trade_alert` `:937-963`): emitidos para `Tier100`, manteniendo `PruneAntiStub` silenciado (`_process_trade_row` `:1235-1247`).
  - **Liquidación de Ciclo (`CycleFlushV1` / `CycleFlushV2`)** (`format_cycle_flush_alert` `:650-689`, `_process_event_row` `:1128-1136`): reporta `G_c`, `Rojas`, `r% <= theta%`, `debt_paid`, `liq_debt`, `to_vault`, `VaultLocked`, `Capital compuesto -> OpWallet`, `Rojas cerradas`, `babies_spared`, `taker` y `drift_e8`.
  - **Liquidación Aislada (`IsolatedLiquidation`, `-19.45% 5x`)** (`format_liquidation_alert` `:692-725`): incluye `LiqDebt acum` resuelto desde `portfolio_index` y deduplicación cruzada `events.jsonl` <-> `trades.jsonl` por `liq:{row_arm}:{tier}:tid:{tid}` (`:1142,1210`).
  - **Poda de Emergencia (`PruneEmergency` Nivel `2A`/`2B`)** (`format_prune_emergency_alert` `:728-753`): restringida a `REF_ARMS` (`:1155,1222`) con ventana anti-duplicado de `15 s` (`PRUNE_EMG_DEDUP_WINDOW_NS`, `:42,435-448`).
  - **Barrido a Bóveda (`VaultSweep` Opción A+)** (`format_vault_sweep_alert` `:756-768`): restringido a `REF_ARMS` (`:1171`).
  - **Meta `$100 -> $150`** (`compute_portfolio_mtm_e8` `:358-397`, `format_hit_150_alert` `:771-788`, `_check_tier100_hit150` `:1250-1273`): suma estricta `op_wallet_e8 + upnl_e8 + vault_locked_e8` sin doble conteo (ignorando `equity_mtm_e8` si difiere), disparo único persistido en `NotifierState.hit_150_arms`.
  - **Cero Fugas y Purga Total**: `0` fugas de `Tier200`/`Tier1000`/`Tier2000`, `0` resúmenes periódicos ni EOF por defecto (`:1475,1490`), purga total de `V3`/`ARMED`/`DISARMED`, silencio explícito de `_IGNORED_EVENT_TYPES` (`markout_update`, `post_close_update`, `queue_abort`, `funding_settlement`, `feeder_status` `:44-52`), y lectura incremental en streaming `O(1)` RAM vía `_iter_new_jsonl_rows` (`:1057-1107`, límite `MAX_JSONL_LINE_BYTES = 16 MiB`, guardado atómico `NotifierState.save_atomic` `:478-512`, retry HTTP `429` y redacción de secretos `redact_secrets` `:310-317`).

### 3.1 Salida Real Cruda de `python -B scripts/vortex_alfa4_telegram.py --self-test`

```text
> python -B scripts/vortex_alfa4_telegram.py --self-test
--- SAMPLE TRADE MESSAGE ---
🧬 [VORTEX-ALFA-4.1 | CICLOS $0]
🟢 WIN | M3R | M3Ref ($100) | SOLUSDT Long
Entry: 100.000 -> Exit: 101.000 (+12.00 bps)
Neto: +$0.1200 | Fees: $0.0040 | Hold: 8.5s
Wallet: $100.0000 | Vault: $0.0000 | Neto: +$0.0000
uPnL: +$0.0000 (+0.00%) | MTM: $100.0000 (+0.00%)
--- END SAMPLE TRADE MESSAGE ---
SELF-TEST PASS (7 Tier100 alerts + 0 Tier200/1000/2000 leaks + 0 HB/EOF by default + 0 restart duplicates, 0 network calls)
TG_SELFTEST_RC=0
```

---

## 4. Tabla Completa de Compuertas Bloqueantes (Gate 1, Gate 2, Gate 3) + Salidas Crudas Reales

### 4.1 Tabla Consolidada de Compuertas Bloqueantes (`PASS` Integral)

| Compuerta | Verificación / Comando | Evidencia Medida (Corrida Final Verificada) | Referencia Previa Handoff / Notas | Estado |
|---|---|---|---|---|
| **Gate 1 — Rust Format** | `cargo fmt --all -- --check` | `FMT_RC=0` (`0` diffs) | Idéntico (`0`) | **PASS** |
| **Gate 1 — Rust Clippy** | `cargo clippy --all-targets -- -D warnings` | `CLIPPY_RC=0` (`0` warnings) | Idéntico (`0`) | **PASS** |
| **Gate 1 — Rust Tests** | `cargo test --all-targets` | **`84 passed; 0 failed; 0 ignored`** (`14` suites + `lib`/`bin`, `TEST_RC=0`) | Idéntico (`84/84` en `14` suites) | **PASS** |
| **Gate 1 — Rust Release** | `cargo build --release --bin vortex-alfa` | `BUILD_RC=0` | Idéntico (`0`) | **PASS** |
| **Gate 2 — Bytecode Check** | `python -m compileall -q scripts` (+ limpieza `__pycache__/`) | `COMPILEALL_RC=0`, `0` `__pycache__/` tras limpieza | Idéntico (`0`) | **PASS** |
| **Gate 2 — TG Self-Test** | `python -B scripts/vortex_alfa4_telegram.py --self-test` | `SELF-TEST PASS` (`7` alertas `Tier100`, `0` fugas, `0` HB/EOF, `0` dup, `TG_SELFTEST_RC=0`) | Idéntico (`SELF-TEST PASS`) | **PASS** |
| **Gate 2 — Python Suite** | `python -B -m unittest discover -s scripts/tools -p "test_*.py" -v` | **`Ran 42 tests in 15.350s`**, `OK`, `[RAM_BOUNDS] cur_mib=3.917 MiB peak_mib=4.647 MiB` | `Ran 42 tests in 15.560s`, `[RAM_BOUNDS] cur_mib=3.930 MiB peak_mib=4.647 MiB` | **PASS** |
| **Gate 3 — Cert A (Estática)** | `certify_v4_e2e.py --full` (`run_cert_a`) | `86` archivos V3 (`0` hits), `18` objetivos V4.0 (`0` hits), `56` `.rs` (`max=348` en `src/domain/stats.rs`), `3` deps / `0` dev-deps, `0` tokens prohibidos, `133` archivos UTF-8/LF, `0` `__pycache__/`, `6` `data_local/audit_v4_*` (`0` inesperados) | Post-creación de este reporte: verificado también vía `--offline-only` (`134` archivos UTF-8/LF, `0` errores) | **PASS** |
| **Gate 3 — Cert B (Smoke Vivo `180.0 s`)** | `certify_v4_e2e.py --full` (`run_cert_b`, `3m13s` total) | `225,473` eventos en cinta (`11` `feeder_status`), `24/24` `Spec`/`BookL2`/`OracleBbo` (`min_book=702`, `min_bbo=464`), replay Release `225,462` eventos en motor, `36` portafolios, `m_cum_ref=327`, `regime_sym_counts` (`12×6`, `18×3`), `feeder_status_vault_min=11`, `echo_zero_count=0`, `mid_e8_coverage_pct=100.0`, **`web_rss_mib=28.66`**, `drift_e8=0`, `tg_pass1_msgs=0`, `tg_pass2_msgs=0` | Captura previa `3m15s`: `287,265` eventos (`11` `feeder_status`), `min_book=814`, `min_bbo=577`, replay `287,254`, **`web_rss_mib=28.35`**. Nota precisión: `post_close_events_total=0` en `180 s` vivos sin cierres TP previos al EOF; `post_close_update > 0` tras cierres TP verificado en `test_v4_integration.py` y `test_v4_web_observatory.py` | **PASS** |
| **Gate 3 — Cert C (Chaos `1–4`)** | `certify_v4_e2e.py --full` (`run_cert_c`) | **Chaos 1**: `rc=0`, `malformed_lines=4`, `36p`, `drift_e8=0`, `echo_zero=0`, `decoy_btc_trades=0`. **Chaos 2**: `rc=0`, `eof_closes_total=72`, `9/9` brazos `EndOfStreamMtm`, `open_positions_after=0`, `drift_e8=0`. **Chaos 3**: `rc=0`, `http_requests=177`, `tg_polls=5`, `errors=0`, `FINAL_SUMMARY`, `36p`, `drift_e8=0`. **Chaos 4**: `bash -n` `3/3` OK, `install_v4_tokio.sh --dry-run` `rc=0`, `git_archive_entries=126`, `forbidden_archive_entries=0` | Captura previa Chaos 3: `http_requests=169`, `tg_polls=5` (`0` errores) | **PASS** |

> [!NOTE]
> **Precisión Epistémica sobre `post_close_events_total = 0` en Smoke Vivo `180 s` (`Cert B`)**: En la ventana viva de `180 s` sin cierres `TakeProfitSv` previos al `EOF`, no se encolan slots `post_close_update` (`post_close_events_total = 0`). La emisión efectiva (`total_post_close > 0`) tras cierres `TakeProfitSv` queda verificada de forma determinista con el binario Release en [`test_v4_integration.py::test_release_binary_24_sym_9_arm_9_vault_36_portfolio_e2e`](../scripts/tools/test_v4_integration.py#L758-L872) y en [`test_v4_web_observatory.py::test_release_binary_24_sym_e2e_feeds_live_observatory_and_pilot_store`](../scripts/tools/test_v4_web_observatory.py#L942-L1028) (`post_close_summary.total > 0`), además de los `8/8` tests en [`tests/v41_chassis_forensic_tests.rs`](../tests/v41_chassis_forensic_tests.rs).

### 4.2 Salidas Crudas Verbatim (`Gate 1`, `Gate 2`, `Gate 3`)

#### Salida `Gate 1` (Rust `fmt` + `clippy` + `build --release` + `test --all-targets` `84/84`)

```text
> cargo fmt --all -- --check; Write-Output "FMT_RC=$LASTEXITCODE"
FMT_RC=0
> cargo clippy --all-targets -- -D warnings; Write-Output "CLIPPY_RC=$LASTEXITCODE"
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.15s
CLIPPY_RC=0
> cargo build --release --bin vortex-alfa; Write-Output "BUILD_RC=$LASTEXITCODE"
    Finished `release` profile [optimized] target(s) in 0.15s
BUILD_RC=0
> cargo test --all-targets; Write-Output "TEST_RC=$LASTEXITCODE"
    Finished `test` profile [unoptimized + debuginfo] target(s) in 0.06s
     Running unittests src\lib.rs (target\debug\deps\vortex_alfa-a216a8d1bd8b90ff.exe)
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
     Running unittests src\main.rs (target\debug\deps\vortex_alfa-e53f0a43f8dc11a2.exe)
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
     Running tests\adversarial_math_tests.rs (target\debug\deps\adversarial_math_tests-1e7b3596f2b1b423.exe)
test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
     Running tests\edge_cases_and_drift_tests.rs (target\debug\deps\edge_cases_and_drift_tests-2a9b90ac347a6026.exe)
test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
     Running tests\paper_live_ablation_tests.rs (target\debug\deps\paper_live_ablation_tests-05121eb56b3c703a.exe)
test result: ok. 12 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.05s
     Running tests\v13_1_redteam_edge_tests.rs (target\debug\deps\v13_1_redteam_edge_tests-fc2c7b70494d9c76.exe)
test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.26s
     Running tests\v13_1_survival_hotfix_tests.rs (target\debug\deps\v13_1_survival_hotfix_tests-b40d3fa9220e5454.exe)
test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.20s
     Running tests\v13_foundation_isolation_tests.rs (target\debug\deps\v13_foundation_isolation_tests-ba1c359ced939eaf.exe)
test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
     Running tests\v13_prompt0_infra_tests.rs (target\debug\deps\v13_prompt0_infra_tests-79dd5f0a2a2d1513.exe)
test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.35s
     Running tests\v13_prompt1_m3_treasury_tests.rs (target\debug\deps\v13_prompt1_m3_treasury_tests-acc012c6acb64cc3.exe)
test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.37s
     Running tests\v13_prompt2_m1_hivol_tests.rs (target\debug\deps\v13_prompt2_m1_hivol_tests-241866747ced1b43.exe)
test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.27s
     Running tests\v13_prompt3_m4_18coins_tests.rs (target\debug\deps\v13_prompt3_m4_18coins_tests-661f7e3072813e48.exe)
test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.32s
     Running tests\v41_b_cycle_engine_tests.rs (target\debug\deps\v41_b_cycle_engine_tests-3e6c2b4352bf7fc9.exe)
test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.97s
     Running tests\v41_chassis_forensic_tests.rs (target\debug\deps\v41_chassis_forensic_tests-6466d152d110cb8c.exe)
test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.44s
     Running tests\v4_cycle_flush_tests.rs (target\debug\deps\v4_cycle_flush_tests-76a1b2d1b6ea62ac.exe)
test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.55s
     Running tests\v4_redteam_edge_tests.rs (target\debug\deps\v4_redteam_edge_tests-5fb0d187fb3e8c56.exe)
test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.37s
TEST_RC=0
```

#### Salida `Gate 2` (`compileall` + `--self-test` + `unittest` `42/42` + `[RAM_BOUNDS]`)

```text
COMPILEALL_RC=0
--- SAMPLE TRADE MESSAGE ---
🧬 [VORTEX-ALFA-4.1 | CICLOS $0]
🟢 WIN | M3R | M3Ref ($100) | SOLUSDT Long
Entry: 100.000 -> Exit: 101.000 (+12.00 bps)
Neto: +$0.1200 | Fees: $0.0040 | Hold: 8.5s
Wallet: $100.0000 | Vault: $0.0000 | Neto: +$0.0000
uPnL: +$0.0000 (+0.00%) | MTM: $100.0000 (+0.00%)
--- END SAMPLE TRADE MESSAGE ---
SELF-TEST PASS (7 Tier100 alerts + 0 Tier200/1000/2000 leaks + 0 HB/EOF by default + 0 restart duplicates, 0 network calls)
TG_SELFTEST_RC=0
...
----------------------------------------------------------------------
Ran 42 tests in 15.350s

OK
[RAM_BOUNDS] cur_mib=3.917 MiB peak_mib=4.647 MiB
UNITTEST_RC=0
```

#### Salida `Gate 3` (`python -B scripts/tools/certify_v4_e2e.py --full`)

```text
[CERT A PASS] {"scanned_v3_files": 86, "v3_hits": 0, "v40_targets_checked": 18, "v40_hits": 0, "src_rs_files": 56, "max_rs_lines": 348, "max_rs_file": "src/domain/stats.rs", "cargo_deps": ["thiserror", "serde", "serde_json"], "cargo_dev_deps": 0, "forbidden_src_tokens": 0, "text_files_utf8_lf_checked": 133, "pycache_dirs": 0, "data_local_audit_dirs": ["audit_v4_14h", "audit_v4_18h", "audit_v4_19h", "audit_v4_22h", "audit_v4_29h", "audit_v4_38h"], "data_local_unexpected": 0}
[CERT B PASS] {"smoke_secs": 180.0, "tape_events": 225473, "feeder_status_tape": 11, "specs": 24, "bybit_24_24": true, "binance_24_24": true, "min_book": 702, "min_bbo": 464, "spot_syms": {"BTCUSDT": {"book": 6322, "bbo": 53644}, "1000PEPEUSDT": {"book": 2266, "bbo": 3428}, "ZETAUSDT": {"book": 745, "bbo": 665}, "IOTXUSDT": {"book": 702, "bbo": 561}, "STRKUSDT": {"book": 2637, "bbo": 3216}, "EDENUSDT": {"book": 3766, "bbo": 2993}, "AAVEUSDT": {"book": 2423, "bbo": 2429}}, "engine_events": 225462, "portfolios": 36, "m_cum_ref": 327, "regime_sym_counts": {"M3_Ref": 12, "M3_CycleV1": 12, "M3_CycleV2": 12, "M1_Ref": 12, "M1_CycleV1": 12, "M1_CycleV2": 12, "M4_Ref": 18, "M4_CycleV1": 18, "M4_CycleV2": 18}, "feeder_status_vault_min": 11, "post_close_events_total": 0, "echo_zero_count": 0, "mid_e8_coverage_pct": 100.0, "web_rss_mib": 28.66, "drift_e8": 0, "tg_pass1_msgs": 0, "tg_pass2_msgs": 0}
[CERT C PASS] {"chaos_1": {"rc": 0, "malformed_lines": 4, "portfolios": 36, "drift_e8": 0, "echo_zero": 0, "decoy_btc_trades": 0}, "chaos_2": {"rc": 0, "eof_closes_total": 72, "arms_with_eof_mtm": 9, "open_positions_after": 0, "drift_e8": 0}, "chaos_3": {"rc": 0, "http_requests": 177, "tg_polls": 5, "errors": 0, "final_status": "FINAL_SUMMARY", "portfolios": 36, "drift_e8": 0}, "chaos_4": {"bash_syntax_ok": 3, "installer_dry_run_rc": 0, "git_archive_entries": 126, "forbidden_archive_entries": 0}}
[CERTIFY V4 SUMMARY] {"mode": "full", "cert_a": {"scanned_v3_files": 86, "v3_hits": 0, "v40_targets_checked": 18, "v40_hits": 0, "src_rs_files": 56, "max_rs_lines": 348, "max_rs_file": "src/domain/stats.rs", "cargo_deps": ["thiserror", "serde", "serde_json"], "cargo_dev_deps": 0, "forbidden_src_tokens": 0, "text_files_utf8_lf_checked": 133, "pycache_dirs": 0, "data_local_audit_dirs": ["audit_v4_14h", "audit_v4_18h", "audit_v4_19h", "audit_v4_22h", "audit_v4_29h", "audit_v4_38h"], "data_local_unexpected": 0}, "cert_b": {"smoke_secs": 180.0, "tape_events": 225473, "feeder_status_tape": 11, "specs": 24, "bybit_24_24": true, "binance_24_24": true, "min_book": 702, "min_bbo": 464, "spot_syms": {"BTCUSDT": {"book": 6322, "bbo": 53644}, "1000PEPEUSDT": {"book": 2266, "bbo": 3428}, "ZETAUSDT": {"book": 745, "bbo": 665}, "IOTXUSDT": {"book": 702, "bbo": 561}, "STRKUSDT": {"book": 2637, "bbo": 3216}, "EDENUSDT": {"book": 3766, "bbo": 2993}, "AAVEUSDT": {"book": 2423, "bbo": 2429}}, "engine_events": 225462, "portfolios": 36, "m_cum_ref": 327, "regime_sym_counts": {"M3_Ref": 12, "M3_CycleV1": 12, "M3_CycleV2": 12, "M1_Ref": 12, "M1_CycleV1": 12, "M1_CycleV2": 12, "M4_Ref": 18, "M4_CycleV1": 18, "M4_CycleV2": 18}, "feeder_status_vault_min": 11, "post_close_events_total": 0, "echo_zero_count": 0, "mid_e8_coverage_pct": 100.0, "web_rss_mib": 28.66, "drift_e8": 0, "tg_pass1_msgs": 0, "tg_pass2_msgs": 0}, "cert_c": {"chaos_1": {"rc": 0, "malformed_lines": 4, "portfolios": 36, "drift_e8": 0, "echo_zero": 0, "decoy_btc_trades": 0}, "chaos_2": {"rc": 0, "eof_closes_total": 72, "arms_with_eof_mtm": 9, "open_positions_after": 0, "drift_e8": 0}, "chaos_3": {"rc": 0, "http_requests": 177, "tg_polls": 5, "errors": 0, "final_status": "FINAL_SUMMARY", "portfolios": 36, "drift_e8": 0}, "chaos_4": {"bash_syntax_ok": 3, "installer_dry_run_rc": 0, "git_archive_entries": 126, "forbidden_archive_entries": 0}}}
CERT_FULL_RC=0
```

---

## 5. Verificación de Núcleo Congelado (`0` Bytes en `src/`, `Cargo.toml`, `tests/`, `scripts/research/`) e Higiene Pre-Producción

1. **Inmutabilidad del núcleo Rust y research**:
   - `git diff --stat -- src Cargo.toml tests scripts/research` retornó salida vacía (`0` bytes modificados en los `56` archivos `.rs`, `Cargo.toml`, `14` suites Rust y `scripts/research/`).
2. **Diseño forense zero-disk legacy en [`deploy/v4/run_v4_168h.sh`](../deploy/v4/run_v4_168h.sh#L82-L90)**:
   - El CLI congelado [`src/interfaces/cli_paper_live.rs:95-96`](../src/interfaces/cli_paper_live.rs#L95-L96) exige obligatoriamente el argumento `--out-jsonl`.
   - Para evitar ~`1.2 GiB` de escritura redundante en disco durante `168 h` (ya que los `9` baúles aislados bajo `data_local/vault_v4_168h/` persisten `trades.jsonl`, `events.jsonl`, `regime_1m.jsonl` y `summary.json`), [`deploy/v4/run_v4_168h.sh:88`](../deploy/v4/run_v4_168h.sh#L88) invoca `--out-jsonl /dev/null` y omite `--trades-jsonl`.
   - Resultado: **`0` bytes de archivos legados en disco** manteniendo **`0` bytes de diff en `src/`**.
3. **Preservación intacta de auditorías locales (`data_local/`) y limpieza de archivo Git**:
   - Las `6` carpetas históricas `data_local/audit_v4_14h`, `audit_v4_18h`, `audit_v4_19h`, `audit_v4_22h`, `audit_v4_29h` y `audit_v4_38h` permanecen íntegras en disco (`data_local_unexpected = 0`), y quedan excluidas de `git archive HEAD` (`git_archive_entries = 126`, `forbidden_archive_entries = 0`).

---

## 6. Runbook Exacto de Despliegue Inmediato en `sniper-tokio-4`

> [!IMPORTANT]
> **Preservación de `.env` (`mode 600`) y regla single-shot**: Nunca sobrescribir `/home/ubuntu/vortex-alfa-4/.env` ni ejecutar `systemctl enable` sobre `vortex-alfa4-168h.service`. El instalador valida `.env` sin imprimir valores ni escribir el archivo.

### Paso 1 — Entrega Limpia del Release (`git archive` o `git pull`)

```powershell
# Opción A: tarball limpio desde Windows tras `git commit` en main
git archive --format=tar.gz --output "$env:TEMP\vortex-alfa-4.1-release.tar.gz" HEAD
scp "$env:TEMP\vortex-alfa-4.1-release.tar.gz" ubuntu@sniper-tokio-4:/tmp/vortex-alfa-4.1-release.tar.gz
Remove-Item "$env:TEMP\vortex-alfa-4.1-release.tar.gz"
```

```bash
# En sniper-tokio-4 (Opción A extracción segura preservando .env y data_local/audit_v4_*):
mkdir -p /home/ubuntu/vortex-alfa-4
test -f /home/ubuntu/vortex-alfa-4/.env && chmod 600 /home/ubuntu/vortex-alfa-4/.env
tar -xzf /tmp/vortex-alfa-4.1-release.tar.gz -C /home/ubuntu/vortex-alfa-4
rm -f /tmp/vortex-alfa-4.1-release.tar.gz

# Opción B (si el repositorio ya está clonado y limpio en el host):
cd /home/ubuntu/vortex-alfa-4 && git pull --ff-only origin main
```

### Paso 2 — Verificar `.env` (`chmod 600`) e Instalar Unidades `systemd`

```bash
cd /home/ubuntu/vortex-alfa-4
chmod 600 /home/ubuntu/vortex-alfa-4/.env
# .env debe contener TELEGRAM_BOT_TOKEN=... y TELEGRAM_CHAT_ID=...
bash deploy/v4/install_v4_tokio.sh
```

El instalador verifica NTP sincronizado, espacio libre `>= 5 GiB`, permisos `600` y claves requeridas en `.env`, compila `cargo build --release -j 1 --bin vortex-alfa`, ejecuta `./target/release/vortex-alfa chassis-info` e instala las `3` unidades en `/etc/systemd/system/` con `systemctl daemon-reload` (sin `systemctl enable`).

### Paso 3 — Arranque Manual Single-Shot `168 h` (SIN `systemctl enable`)

```bash
sudo systemctl start vortex-alfa4-168h.service
sudo systemctl start vortex-alfa4-web.service vortex-alfa4-tg.service
systemctl status vortex-alfa4-168h.service vortex-alfa4-web.service vortex-alfa4-tg.service --no-pager
```

### Paso 4 — Verificación Loopback `:8794` vía Túnel SSH y Parada Limpia (`SIGINT`)

```bash
# Desde estación local (túnel loopback seguro hacia :8794):
ssh -N -L 8794:127.0.0.1:8794 ubuntu@sniper-tokio-4
# Verificar health y abrir http://127.0.0.1:8794/ (y /legacy):
curl -s http://127.0.0.1:8794/health
```

```bash
# Parada limpia anticipada en sniper-tokio-4:
# KillMode=mixed + KillSignal=SIGINT (TimeoutStopSec=30) entrega SIGINT a run_v4_168h.sh,
# que envía SIGINT únicamente a live_feeder_bybit.py para que vortex-alfa consuma EOF,
# ejecute close_all_eof_mtm() y vuelque los 9 baúles + summary_all.json + v4_168h_summary.json:
sudo systemctl stop vortex-alfa4-tg.service vortex-alfa4-web.service vortex-alfa4-168h.service
```
