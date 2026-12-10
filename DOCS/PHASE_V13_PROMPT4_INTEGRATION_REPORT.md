# Informe Técnico Forense — PROMPT 4: Feeder 24 Símbolos Multi-Universo, Notificador Telegram V1.3 5-Baúles (`$64 -> $95`) y Empaquetado Systemd 168h (`deploy/v13/`)

> **Rama**: `chore/v13-clean-foundation` (post `768bbf1` `feat(v13-prompt3)`) | **Congelado Intacto**: **`0` bytes diff** en `src/`, `Cargo.toml`, `Cargo.lock`, `tests/` y `scripts/vortex_paper_ablation_web.py` (Observatorio Web Pro diferido a **Prompt 4B**) | **Compuertas Bloqueantes**: **`6/6 PASS`** (`47/47` tests Rust + `33/33` unit/E2E tests Python + `--self-test` + E2E binario release `24` specs / `25` portafolios / `5` baúles / `drift_e8 = 0`) | **Higiene**: `100%` UTF-8 sin BOM, `LF` puro (`0` CRLF), `0` `__pycache__/`

---

## 1. Veredicto Ejecutivo & Certificación de Alcance

Prompt 4 integra la capa operativa completa para el piloto continuo de **168 horas (`604,800s`)** sobre `sniper-tokio`, conectando el **feeder público Bybit/Binance de 24 símbolos** (`ORACLE_SYMBOL` + `23` pares operables), el **notificador Telegram desacoplado V1.3** (`5` baúles × `5` tiers = `25` portafolios, contabilidad Opción A+ anti-doble-conteo e hito `$64 -> $95`) y los **`6` artefactos `systemd` / bash de `deploy/v13/`**, sin tocar ni un byte del motor Rust ni de la UI Web congelada:

- **Certificación de `0` bytes diff en rutas congeladas**: `git diff -- src/ Cargo.toml Cargo.lock tests/ scripts/vortex_paper_ablation_web.py` retorna **vacío (`0` bytes, `exit 0`)**. Toda la paridad exacta `E8` (`M0..M4`), los `47/47` tests Rust y el límite `MAX_RS = 349 <= 350` quedan intactos, mientras que `scripts/vortex_paper_ablation_web.py` (`1,492` líneas) permanece congelado hasta **Prompt 4B**.
- **Feeder multi-universo 24 símbolos con blindaje WS**: [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) adopta por defecto `--universe v13` (`24` símbolos = `BTCUSDT` + `23` pares únicos de `STANDARD_12 ∪ HIVOL_12 ∪ EXTRA_6`, 100% idéntico a [`src/domain/arms/universes.rs`](../src/domain/arms/universes.rs) y [`DOCS/v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json)), fragmenta las `72` suscripciones Bybit V5 en `8` frames (`7 × 10 + 2`) con pausa `0.05s`, conserva `orderbook.50.<SYM>` (profundidad `top5()` para `l2_geom`) y la máquina de estados `C03` a través de reconexiones, y normaliza `1000PEPEUSDT` hacia/desde `1000pepeusdt@bookTicker` / `1000pepeusdt@aggTrade` en Binance (`24 <= 200` streams/conexión).
- **Telegram V1.3 5-baúles + Opción A+ + `$64 -> $95`**: [`scripts/vortex_paper_ablation_telegram.py`](../scripts/vortex_paper_ablation_telegram.py) conserva compatibilidad legacy (`--trades-jsonl` / `--events-jsonl` / `--summary-json`) y añade modo `--vault-dir`, filtrando cierres normales por `--tg-tiers` (default `Micro64`) mientras dispara **siempre en todos los tiers** `4` alertas críticas (`liquidation`, `vault_sweep`, `prune_action(Emergency)` deduplicado `10s`, e hito único `$64 -> $95` en `Micro64`), calculando `E_total_MTM_e8 = OpWallet + uPnL + VaultLocked` sin doble conteo y emitiendo heartbeat `4h` (`14400s`) y cierre EOF (`summary_all.json`) con diferenciales `M3-M2`, `M1-M3` y `M4-M3`.
- **Empaquetado single-shot 168h (`deploy/v13/`)**: `Restart=no`, `MemoryHigh=640M` / `MemoryMax=1024M`, `KillMode=mixed` + `KillSignal=SIGINT` + `TimeoutStopSec=30`, FIFO con reenvío exclusivo de `SIGINT` al feeder para que `vortex-alfa --input -` consuma EOF y ejecute `close_all_eof_mtm()`, puente condicional `--vault-dir` para Prompt 4B en `run_web_observatory.sh` e instalador idempotente `install_v13_tokio.sh` (`-j 1`, NTP, `>= 5 GiB`, `.env` `chmod 600` solo lectura, sin `systemctl enable`).

---

## 2. Inventario Completo de Archivos & Auditoría de Codificación

| Archivo | Estado P4 | Líneas Antes (`HEAD`) | Líneas Después | Bytes | Codificación | Saltos de Línea | Rol Exacto |
|---|---|---:|---:|---:|---|---|---|
| [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) | Modificado | 1,243 | 1,437 | 46,406 | UTF-8 sin BOM | LF (`0` CRLF) | Feeder Bybit/Binance `v13` (`24` syms) / `v12` (`13` syms) / `--symbols`, chunking `<= 10` topics + `0.05s`, C03 y `1000PEPEUSDT` |
| [`scripts/tools/record_raw_tape.py`](../scripts/tools/record_raw_tape.py) | Modificado | 789 | 825 | 28,102 | UTF-8 sin BOM | LF (`0` CRLF) | Reenvío `--universe` / `--symbols` al feeder y registro `"universe"` / `"symbols"` en `.meta.json` |
| [`scripts/vortex_paper_ablation_telegram.py`](../scripts/vortex_paper_ablation_telegram.py) | Modificado | 562 | 2,014 | 80,845 | UTF-8 sin BOM | LF (`0` CRLF) | Notificador legacy + V1.3 `--vault-dir`, `4` alertas críticas todo-tier, anti-doble-conteo, heartbeat `4h`, EOF y `--self-test` |
| [`scripts/tools/test_v13_prompt4_integration.py`](../scripts/tools/test_v13_prompt4_integration.py) | **Nuevo** | — | 1,372 | 60,631 | UTF-8 sin BOM | LF (`0` CRLF) | Suite `unittest` (`11` tests) + E2E release binary (`24` specs / `25` portafolios / `5` baúles) + Telegram `--dry-run --once` |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | Modificado | 24 | 35 | 5,630 | UTF-8 sin BOM | LF (`0` CRLF) | Inventario actualizado Prompt 4 y nota operativa `deploy/v13/` |
| [`deploy/v13/install_v13_tokio.sh`](../deploy/v13/install_v13_tokio.sh) | **Nuevo** | — | 309 | 11,171 | UTF-8 sin BOM | LF (`0` CRLF) | Instalador idempotente `sniper-tokio` (`-j 1`, NTP, disco, `.env` `600`, unidades systemd sin `enable`) |
| [`deploy/v13/run_ablation_168h.sh`](../deploy/v13/run_ablation_168h.sh) | **Nuevo** | — | 130 | 3,726 | UTF-8 sin BOM | LF (`0` CRLF) | Wrapper FIFO `feeder -> vortex-alfa --input -` con trampa `SIGINT` solo al feeder para flush EOF |
| [`deploy/v13/run_web_observatory.sh`](../deploy/v13/run_web_observatory.sh) | **Nuevo** | — | 40 | 1,173 | UTF-8 sin BOM | LF (`0` CRLF) | Launcher loopback `127.0.0.1:8793` con puente condicional `--vault-dir` vía `--help` (Prompt 4B) |
| [`deploy/v13/vortex-ablation-168h.service`](../deploy/v13/vortex-ablation-168h.service) | **Nuevo** | — | 31 | 781 | UTF-8 sin BOM | LF (`0` CRLF) | Unidad systemd single-shot 168h (`Restart=no`, `640M`/`1024M`, `KillSignal=SIGINT`, `TimeoutStopSec=30`) |
| [`deploy/v13/vortex-ablation-tg.service`](../deploy/v13/vortex-ablation-tg.service) | **Nuevo** | — | 30 | 905 | UTF-8 sin BOM | LF (`0` CRLF) | Unidad systemd Telegram V1.3 (`--vault-dir`, `--tg-tiers Micro64`, `--heartbeat-secs 14400`) |
| [`deploy/v13/vortex-ablation-web.service`](../deploy/v13/vortex-ablation-web.service) | **Nuevo** | — | 30 | 795 | UTF-8 sin BOM | LF (`0` CRLF) | Unidad systemd Web Observatory (`192M`/`256M`, `ReadOnlyPaths=.../data_local`) |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | **Congelado** | 1,492 | 1,492 | 67,154 | UTF-8 sin BOM | LF (`0` CRLF) | **`0` bytes diff** (`--host`, `--port`, `--summary-json`, `--events-jsonl`, `--trades-jsonl`) |
| `src/**`, `Cargo.{toml,lock}`, `tests/**` | **Congelado** | — | — | — | UTF-8 sin BOM | LF (`0` CRLF) | **`0` bytes diff** verificado por `git diff` |
| [`DOCS/PHASE_V13_PROMPT4_INTEGRATION_REPORT.md`](./PHASE_V13_PROMPT4_INTEGRATION_REPORT.md) | **Nuevo** | — | 166 | — | UTF-8 sin BOM | LF (`0` CRLF) | Este informe técnico forense |
| [`DOCS/INDEX.md`](./INDEX.md) | Modificado | 166 | 176 | 22,955 | UTF-8 sin BOM | LF (`0` CRLF) | Registro del reporte Prompt 4, árbol `deploy/v13/` y estado `chore/v13-clean-foundation` |

---

## 3. Matriz de Trazabilidad `Requisito -> file:line`

| Requisito Prompt 4 | Implementación Verificada (`file:line`) |
|---|---|
| Constantes de universo `ORACLE_SYMBOL`, `STANDARD_12_SYMBOLS`, `V12_SYMBOLS`, `V13_OPERABLE_SYMBOLS`, `V13_SYMBOLS`, `ALL_SYMBOLS` | [`scripts/live_feeder_bybit.py#L34-L91`](../scripts/live_feeder_bybit.py#L34-L91) |
| Resolución CLI `--universe {v13,v12}` / `--symbols` con deduplicación, validación regex y auto-inclusión de `BTCUSDT` | [`scripts/live_feeder_bybit.py#L114-L138`](../scripts/live_feeder_bybit.py#L114-L138), [`L1379-L1411`](../scripts/live_feeder_bybit.py#L1379-L1411) |
| Chunking Bybit V5 WS (`<= 10` topics/frame, `0.05s` delay) preservando `orderbook.50.<SYM>` (`top5()` `BookL2`) | [`scripts/live_feeder_bybit.py#L107-L109`](../scripts/live_feeder_bybit.py#L107-L109), [`L141-L164`](../scripts/live_feeder_bybit.py#L141-L164), [`L299-L316`](../scripts/live_feeder_bybit.py#L299-L316), [`L1050-L1081`](../scripts/live_feeder_bybit.py#L1050-L1081) |
| Conservación `C03` (`TickerState` persistente entre reconexiones WS + `handle_bybit_ticker` rollover/anti-reordenamiento) | [`scripts/live_feeder_bybit.py#L319-L328`](../scripts/live_feeder_bybit.py#L319-L328), [`L805-L940`](../scripts/live_feeder_bybit.py#L805-L940), [`L1052-L1067`](../scripts/live_feeder_bybit.py#L1052-L1067) |
| URLs Binance Futures `<= 200` streams/conn + lowercasing `1000PEPEUSDT` -> `1000pepeusdt@bookTicker`/`@aggTrade` | [`scripts/live_feeder_bybit.py#L99`](../scripts/live_feeder_bybit.py#L99), [`L167-L188`](../scripts/live_feeder_bybit.py#L167-L188), [`L943-L1025`](../scripts/live_feeder_bybit.py#L943-L1025) |
| Cableado `async_main` multi-universo (`fetch_specs_with_retry`, Binance/Bybit tasks, `SIGINT`/`SIGTERM`) | [`scripts/live_feeder_bybit.py#L1284-L1376`](../scripts/live_feeder_bybit.py#L1284-L1376) |
| Reenvío `--universe`/`--symbols` en grabador de cintas y campo `"universe"` en `.meta.json` | [`scripts/tools/record_raw_tape.py#L368-L426`](../scripts/tools/record_raw_tape.py#L368-L426), [`L528-L547`](../scripts/tools/record_raw_tape.py#L528-L547), [`L781-L820`](../scripts/tools/record_raw_tape.py#L781-L820) |
| Registro V1.3 5 baúles (`V13_ARMS`, `VAULT_DIR_BY_ARM`, `TARGET_95_E8`), normalización (`norm_arm`, `norm_tier`) | [`scripts/vortex_paper_ablation_telegram.py#L27-L153`](../scripts/vortex_paper_ablation_telegram.py#L27-L153) |
| Estado atómico Telegram (`NotifierState`, `hit_95_arms`, `seen_critical_keys` FIFO `4096`, ventana `10s` `PruneEmergency`) | [`scripts/vortex_paper_ablation_telegram.py#L33-L35`](../scripts/vortex_paper_ablation_telegram.py#L33-L35), [`L699-L796`](../scripts/vortex_paper_ablation_telegram.py#L699-L796) |
| Motor 5-baúles `process_vault_once`, 4 alertas críticas todo-tier y anti-doble-conteo `E_total_MTM_e8` | [`scripts/vortex_paper_ablation_telegram.py#L553-L590`](../scripts/vortex_paper_ablation_telegram.py#L553-L590), [`L930-L962`](../scripts/vortex_paper_ablation_telegram.py#L930-L962), [`L1045-L1322`](../scripts/vortex_paper_ablation_telegram.py#L1045-L1322) |
| Heartbeat `4h` + EOF (`summary_all.json`), `Micro64`/`Control2000`, `M3-M2`/`M1-M3`/`M4-M3` y tramo `$64->$95` | [`scripts/vortex_paper_ablation_telegram.py#L107-L111`](../scripts/vortex_paper_ablation_telegram.py#L107-L111), [`L606-L696`](../scripts/vortex_paper_ablation_telegram.py#L606-L696) |
| CLI retrocompatible Telegram (`--trades-jsonl`/`--vault-dir`/`--tier`/`--tg-tiers`) y `--self-test` (`5 + 11` msgs) | [`scripts/vortex_paper_ablation_telegram.py#L1325-L2010`](../scripts/vortex_paper_ablation_telegram.py#L1325-L2010) |
| Wrapper 168h FIFO + reenvío `SIGINT` solo a feeder + puente Web Prompt 4B + unidades systemd + instalador | [`deploy/v13/run_ablation_168h.sh#L1-L130`](../deploy/v13/run_ablation_168h.sh#L1-L130), [`run_web_observatory.sh#L1-L40`](../deploy/v13/run_web_observatory.sh#L1-L40), [`install_v13_tokio.sh#L1-L309`](../deploy/v13/install_v13_tokio.sh#L1-L309) |
| Contratos Rust de referencia (`universes.rs`, `--input`/`--tiers`/`--vault-dir` en `cli_paper_live.rs`) | [`src/domain/arms/universes.rs#L7-L110`](../src/domain/arms/universes.rs#L7-L110), [`src/interfaces/cli_paper_live.rs#L28-L110`](../src/interfaces/cli_paper_live.rs#L28-L110) |
| Suite de integración offline + E2E binario release (`11` tests) | [`scripts/tools/test_v13_prompt4_integration.py#L151-L1372`](../scripts/tools/test_v13_prompt4_integration.py#L151-L1372) |

---

## 4. Feeder 24 Símbolos & Salvaguardas Bybit V5 / Binance WS

### 4.1 Tabla 1:1 — `V13_SYMBOLS` (`24`) vs `src/domain/arms/universes.rs` vs `DOCS/v13_extra6_universe_ex_ante.json`

`V13_SYMBOLS` ([`live_feeder_bybit.py#L89`](../scripts/live_feeder_bybit.py#L89)) concuerda elemento-a-elemento con `all_feeder_symbols` ([`v13_extra6_universe_ex_ante.json#L509-L535`](./v13_extra6_universe_ex_ante.json#L509-L535)) y con `[ORACLE_SYMBOL] + all_v13_tradeable_union()` ([`universes.rs#L7-L92`](../src/domain/arms/universes.rs#L7-L92)): `1` oráculo exclusivo + `23` operables únicos (`12` en `STANDARD_12`, `12` en `HIVOL_12`, `6` en `EXTRA_6`; intersecciones: `STANDARD_12 ∩ HIVOL_12 = {DOGEUSDT, UNIUSDT}`, `HIVOL_12 ∩ EXTRA_6 = {1000PEPEUSDT, ALGOUSDT, EDENUSDT, ENAUSDT, STRKUSDT}`, `STANDARD_12 ∩ EXTRA_6 = ∅`, exclusivo `EXTRA_6 = {AAVEUSDT}`).

| # | Símbolo (`V13_SYMBOLS`) | Rol / Universo Rust (`universes.rs` & `ex_ante.json`) | Topics Bybit V5 (`3`/sym) | Streams Binance Futures (`2`/sym) |
|---:|---|---|---|---|
| 0 | `BTCUSDT` | **Oráculo Exclusivo** (`ORACLE_SYMBOL`, jamás operable, `L7`, `L96-L98`) | `orderbook.50.BTCUSDT`, `publicTrade.BTCUSDT`, `tickers.BTCUSDT` | `btcusdt@bookTicker`, `btcusdt@aggTrade` |
| 1 | `1000PEPEUSDT` | `HIVOL_12` (#9) ∩ `EXTRA_6` (#4) ∩ `UNIVERSE_18` (`#16`) | `orderbook.50.1000PEPEUSDT`, `publicTrade.1000PEPEUSDT`, `tickers.1000PEPEUSDT` | `1000pepeusdt@bookTicker`, `1000pepeusdt@aggTrade` |
| 2 | `AAVEUSDT` | **Exclusivo `EXTRA_6`** (#5) ∩ `UNIVERSE_18` (`#17`) | `orderbook.50.AAVEUSDT`, `publicTrade.AAVEUSDT`, `tickers.AAVEUSDT` | `aaveusdt@bookTicker`, `aaveusdt@aggTrade` |
| 3 | `ADAUSDT` | `STANDARD_12` (`#1`) ∩ `UNIVERSE_18` (`#1`) | `orderbook.50.ADAUSDT`, `publicTrade.ADAUSDT`, `tickers.ADAUSDT` | `adausdt@bookTicker`, `adausdt@aggTrade` |
| 4 | `ALGOUSDT` | `HIVOL_12` (#6) ∩ `EXTRA_6` (#6) ∩ `UNIVERSE_18` (`#18`) | `orderbook.50.ALGOUSDT`, `publicTrade.ALGOUSDT`, `tickers.ALGOUSDT` | `algousdt@bookTicker`, `algousdt@aggTrade` |
| 5 | `AVAXUSDT` | `STANDARD_12` (`#2`) ∩ `UNIVERSE_18` (`#2`) | `orderbook.50.AVAXUSDT`, `publicTrade.AVAXUSDT`, `tickers.AVAXUSDT` | `avaxusdt@bookTicker`, `avaxusdt@aggTrade` |
| 6 | `DOGEUSDT` | `STANDARD_12` (`#3`) ∩ `HIVOL_12` (#12) ∩ `UNIVERSE_18` (`#3`) | `orderbook.50.DOGEUSDT`, `publicTrade.DOGEUSDT`, `tickers.DOGEUSDT` | `dogeusdt@bookTicker`, `dogeusdt@aggTrade` |
| 7 | `DOTUSDT` | `STANDARD_12` (`#4`) ∩ `UNIVERSE_18` (`#4`) | `orderbook.50.DOTUSDT`, `publicTrade.DOTUSDT`, `tickers.DOTUSDT` | `dotusdt@bookTicker`, `dotusdt@aggTrade` |
| 8 | `EDENUSDT` | `HIVOL_12` (#5) ∩ `EXTRA_6` (#1) ∩ `UNIVERSE_18` (`#13`) | `orderbook.50.EDENUSDT`, `publicTrade.EDENUSDT`, `tickers.EDENUSDT` | `edenusdt@bookTicker`, `edenusdt@aggTrade` |
| 9 | `ENAUSDT` | `HIVOL_12` (#8) ∩ `EXTRA_6` (#2) ∩ `UNIVERSE_18` (`#14`) | `orderbook.50.ENAUSDT`, `publicTrade.ENAUSDT`, `tickers.ENAUSDT` | `enausdt@bookTicker`, `enausdt@aggTrade` |
| 10 | `FILUSDT` | **Exclusivo `HIVOL_12`** (#10) | `orderbook.50.FILUSDT`, `publicTrade.FILUSDT`, `tickers.FILUSDT` | `filusdt@bookTicker`, `filusdt@aggTrade` |
| 11 | `IOTXUSDT` | **Exclusivo `HIVOL_12`** (#2) | `orderbook.50.IOTXUSDT`, `publicTrade.IOTXUSDT`, `tickers.IOTXUSDT` | `iotxusdt@bookTicker`, `iotxusdt@aggTrade` |
| 12 | `LINKUSDT` | `STANDARD_12` (`#5`) ∩ `UNIVERSE_18` (`#5`) | `orderbook.50.LINKUSDT`, `publicTrade.LINKUSDT`, `tickers.LINKUSDT` | `linkusdt@bookTicker`, `linkusdt@aggTrade` |
| 13 | `NEARUSDT` | `STANDARD_12` (`#6`) ∩ `UNIVERSE_18` (`#6`) | `orderbook.50.NEARUSDT`, `publicTrade.NEARUSDT`, `tickers.NEARUSDT` | `nearusdt@bookTicker`, `nearusdt@aggTrade` |
| 14 | `NMRUSDT` | **Exclusivo `HIVOL_12`** (#7) | `orderbook.50.NMRUSDT`, `publicTrade.NMRUSDT`, `tickers.NMRUSDT` | `nmrusdt@bookTicker`, `nmrusdt@aggTrade` |
| 15 | `PENDLEUSDT` | `STANDARD_12` (`#7`) ∩ `UNIVERSE_18` (`#7`) | `orderbook.50.PENDLEUSDT`, `publicTrade.PENDLEUSDT`, `tickers.PENDLEUSDT` | `pendleusdt@bookTicker`, `pendleusdt@aggTrade` |
| 16 | `RIVERUSDT` | **Exclusivo `HIVOL_12`** (#4) | `orderbook.50.RIVERUSDT`, `publicTrade.RIVERUSDT`, `tickers.RIVERUSDT` | `riverusdt@bookTicker`, `riverusdt@aggTrade` |
| 17 | `SOLUSDT` | `STANDARD_12` (`#8`) ∩ `UNIVERSE_18` (`#8`) | `orderbook.50.SOLUSDT`, `publicTrade.SOLUSDT`, `tickers.SOLUSDT` | `solusdt@bookTicker`, `solusdt@aggTrade` |
| 18 | `STRKUSDT` | `HIVOL_12` (#3) ∩ `EXTRA_6` (#3) ∩ `UNIVERSE_18` (`#15`) | `orderbook.50.STRKUSDT`, `publicTrade.STRKUSDT`, `tickers.STRKUSDT` | `strkusdt@bookTicker`, `strkusdt@aggTrade` |
| 19 | `SUIUSDT` | `STANDARD_12` (`#9`) ∩ `UNIVERSE_18` (`#9`) | `orderbook.50.SUIUSDT`, `publicTrade.SUIUSDT`, `tickers.SUIUSDT` | `suiusdt@bookTicker`, `suiusdt@aggTrade` |
| 20 | `UNIUSDT` | `STANDARD_12` (`#10`) ∩ `HIVOL_12` (#11) ∩ `UNIVERSE_18` (`#10`) | `orderbook.50.UNIUSDT`, `publicTrade.UNIUSDT`, `tickers.UNIUSDT` | `uniusdt@bookTicker`, `uniusdt@aggTrade` |
| 21 | `XLMUSDT` | `STANDARD_12` (`#11`) ∩ `UNIVERSE_18` (`#11`) | `orderbook.50.XLMUSDT`, `publicTrade.XLMUSDT`, `tickers.XLMUSDT` | `xlmusdt@bookTicker`, `xlmusdt@aggTrade` |
| 22 | `XRPUSDT` | `STANDARD_12` (`#12`) ∩ `UNIVERSE_18` (`#12`) | `orderbook.50.XRPUSDT`, `publicTrade.XRPUSDT`, `tickers.XRPUSDT` | `xrpusdt@bookTicker`, `xrpusdt@aggTrade` |
| 23 | `ZETAUSDT` | **Exclusivo `HIVOL_12`** (#1) | `orderbook.50.ZETAUSDT`, `publicTrade.ZETAUSDT`, `tickers.ZETAUSDT` | `zetausdt@bookTicker`, `zetausdt@aggTrade` |

### 4.2 Salvaguardas WS Bybit V5, Binance Futures & Grabador de Cintas

- **Fragmentación Bybit V5 (`24 × 3 = 72` topics -> `8` frames)**: [`build_bybit_subscribe_topics`](../scripts/live_feeder_bybit.py#L141-L150) emite exactamente `orderbook.50.<SYM>`, `publicTrade.<SYM>` y `tickers.<SYM>` (preservando la profundidad L2 de 50 niveles para que [`OrderBookState.top5()`](../scripts/live_feeder_bybit.py#L299-L316) emita `BookL2` con 5 niveles exigido por `l2_geom`). [`build_bybit_subscribe_frames`](../scripts/live_feeder_bybit.py#L153-L164) parte los `72` topics usando `BYBIT_SUBSCRIBE_CHUNK_SIZE = 10` (`L107`) en **`8` frames (`[10, 10, 10, 10, 10, 10, 10, 2]`)** para `v13` (`4` frames `[10, 10, 10, 9]` = `39` topics para `v12`), enviados en [`run_bybit_feed`](../scripts/live_feeder_bybit.py#L1072-L1081) con `BYBIT_SUBSCRIBE_DELAY_S = 0.05` (`L109`) entre lotes vía `wait_stop_or_backoff`.
- **Preservación `C03` a través de reconexiones**: [`run_bybit_feed`](../scripts/live_feeder_bybit.py#L1052-L1067) reinicia `books` en cada reconexión (`L1064-L1065`) para esperar `snapshot` L2 limpio, pero **conserva intacto `tickers: dict[str, TickerState]` (`L1066`)**, de modo que [`handle_bybit_ticker`](../scripts/live_feeder_bybit.py#L805-L940) detecta el cruce de `nextFundingTime` al reconectar, rechaza paquetes atrasados (`L840-L847`) y emite exactamente un `FundingTick` con `is_settlement: true` usando la tasa y timestamp salientes (`L855-L893`).
- **Selector `--universe` & override `--symbols`**: [`parse_args`](../scripts/live_feeder_bybit.py#L1400-L1410) expone `--universe {v13,v12}` (default `v13`) y `--symbols`. [`resolve_symbols`](../scripts/live_feeder_bybit.py#L114-L138) valida cada token contra `^[A-Z0-9]+$`, deduplica preservando orden e **inserta `BTCUSDT` al frente si no fue incluido**, rechazando presets o tokens inválidos con `ValueError`.
- **Binance Futures & `1000PEPEUSDT`**: [`build_binance_stream_urls`](../scripts/live_feeder_bybit.py#L167-L182) valida `1 <= len(symbols) <= BINANCE_MAX_STREAMS_PER_CONN` (`200`, `L99`) y convierte cada símbolo a minúsculas (`1000PEPEUSDT` -> `1000pepeusdt@bookTicker` y `1000pepeusdt@aggTrade`). Al ingerir en [`handle_binance_bbo`](../scripts/live_feeder_bybit.py#L943-L985) y [`handle_binance_trade`](../scripts/live_feeder_bybit.py#L988-L1025), `raw_sym.strip().upper()` mapea `"1000pepeusdt"` -> `"1000PEPEUSDT"` contra `active_set`.
- **Passthrough en `record_raw_tape.py`**: [`record_tape`](../scripts/tools/record_raw_tape.py#L368-L426) y [`parse_args`](../scripts/tools/record_raw_tape.py#L781-L791) aceptan `--universe {v13,v12}` y `--symbols`, validan y reenvían ambos flags al subproceso `live_feeder_bybit.py` y graban `"universe"` (`"v13"`, `"v12"` o `"custom"`) más `"symbols"` en `<output>.meta.json` (`L408-L410`, `L531-L532`).

---

## 5. Matriz de Alertas & Contabilidad Telegram V1.3 (`scripts/vortex_paper_ablation_telegram.py`)

### 5.1 Modos Operativos & Matriz de Filtrado / Alertas Críticas

| Modo / Evento | Fuente | Filtro Tier / Brazo | Regla de Disparo & Deduplicación | Referencia |
|---|---|---|---|---|
| **Modo Legacy** (`vault_dir == ""`) | `--trades-jsonl`, `--events-jsonl`, `--summary-json` | `DEFAULT_ARMS`, `--tg-tiers` (alias `--tier`, default `Micro64`) | `process_once`: lee trades por offset, heartbeat y opcional `$95`/EOF en `summary-json` | [`L965-L1042`](../scripts/vortex_paper_ablation_telegram.py#L965-L1042), [`L1954-L1957`](../scripts/vortex_paper_ablation_telegram.py#L1954-L1957) |
| **Modo V1.3 5-Baúles** (`--vault-dir <DIR>`) | `5` subdirs (`M0_Gen2Sv`, `M1_HiVol`, `M2_GreenOptSv`, `M3_M2Steroids12`, `M4_18Coins`) + `latest_state.json` + `summary_all.json` + `regime_1m.jsonl` | Default automático `DEFAULT_V13_ARMS` (`5` brazos) salvo `--arms` explícito; `5` tiers (`25` portafolios) | `process_vault_once`: offsets por archivo en `NotifierState.file_offsets`, reinicio ante truncado | [`L37-L44`](../scripts/vortex_paper_ablation_telegram.py#L37-L44), [`L1232-L1322`](../scripts/vortex_paper_ablation_telegram.py#L1232-L1322), [`L1952-L1953`](../scripts/vortex_paper_ablation_telegram.py#L1952-L1953) |
| **Cierres Normales** (`TakeProfitSv`, `DynamicStop`, `PruneAntiStub`, etc.) | `<arm_vault>/trades.jsonl` | **Filtrado por `--tg-tiers` y `--arms`** (default solo `Micro64`) | `should_notify_normal_trade`; eventos `prune_action` no-Emergency (`AntiStub`, `BreakevenDecay`) en `events.jsonl` NO disparan alerta | [`L260-L267`](../scripts/vortex_paper_ablation_telegram.py#L260-L267), [`L1161-L1162`](../scripts/vortex_paper_ablation_telegram.py#L1161-L1162) |
| **Crítica 1 — Liquidación** | `events.jsonl` (`event_type == "liquidation"`) + fallback `trades.jsonl` (`is_liquidation_reason`) | **SIEMPRE ON — TODOS LOS TIERS** | Deduplicación `liq:{arm}:{tier}:{tid_str}` en `seen_critical_keys` (`4096` FIFO); enriquece `wallet_after_e8` vía `_peek_trade_wallets` / `latest_wallets` | [`L309-L327`](../scripts/vortex_paper_ablation_telegram.py#L309-L327), [`L908-L927`](../scripts/vortex_paper_ablation_telegram.py#L908-L927), [`L1071-L1084`](../scripts/vortex_paper_ablation_telegram.py#L1071-L1084), [`L1144-L1153`](../scripts/vortex_paper_ablation_telegram.py#L1144-L1153) |
| **Crítica 2 — Vault Sweep (Opción A+)** | `events.jsonl` (`event_type == "vault_sweep"`) | **SIEMPRE ON — TODOS LOS TIERS** | Deduplicación `sweep:{arm}:{tier}:{ts_ns}:{vl_after}`; reporta barrido `+amount_e8`, `vault_locked_after_e8`, `op_wallet_after_e8`, `vault_pending_after_e8` y `phase_after` (`Payback`/`HouseMoney`/`FifoCap`) | [`L330-L341`](../scripts/vortex_paper_ablation_telegram.py#L330-L341), [`L1085-L1090`](../scripts/vortex_paper_ablation_telegram.py#L1085-L1090) |
| **Crítica 3 — Prune Emergency (Nivel 2 `1:1`)** | `events.jsonl` (`prune_action` + `rule == "emergency"`) + fallback `trades.jsonl` (`PruneEmergency`) | **SIEMPRE ON — TODOS LOS TIERS** | Deduplicación cruzada `prune_emg:{arm}:{tier}:{symbol}:{ts_ns}` dentro de `PRUNE_EMG_DEDUP_WINDOW_NS = 10s` (`has_recent_prune_emg`); reporta `cost_e8`, `sinking_fund_e8`, `dist_liq_pct`, `mae_bps` | [`L35`](../scripts/vortex_paper_ablation_telegram.py#L35), [`L344-L389`](../scripts/vortex_paper_ablation_telegram.py#L344-L389), [`L758-L770`](../scripts/vortex_paper_ablation_telegram.py#L758-L770), [`L1091-L1096`](../scripts/vortex_paper_ablation_telegram.py#L1091-L1096), [`L1154-L1160`](../scripts/vortex_paper_ablation_telegram.py#L1154-L1160) |
| **Crítica 4 — Hito Único `$64 -> $95`** | `latest_state.json` / `summary_all.json` + `regime_1m.jsonl` (`Micro64`) | **`Micro64` (disparo único por brazo)** | Dispara una sola vez por brazo cuando `e_total_mtm_e8 >= TARGET_95_E8` (`95 * 10^8`); persistido en `NotifierState.hit_95_arms` | [`L32`](../scripts/vortex_paper_ablation_telegram.py#L32), [`L392-L408`](../scripts/vortex_paper_ablation_telegram.py#L392-L408), [`L704`](../scripts/vortex_paper_ablation_telegram.py#L704), [`L930-L962`](../scripts/vortex_paper_ablation_telegram.py#L930-L962) |

### 5.2 Prueba de No Doble Conteo (`E_total_MTM_e8`) & Heartbeat `4h` / Cierre EOF

- **Invariante contable verificada contra Rust**: En [`src/application/ablation_metrics.rs#L167-L190`](../src/application/ablation_metrics.rs#L167-L190) y [`src/application/ablation_ledger.rs#L87-L89`](../src/application/ablation_ledger.rs#L87-L89), `ArmMetricsSnapshot.wallet_e8` contiene **únicamente** el wallet operativo (`l.wallet_e8`), mientras que `equity_mtm_e8 = l.wallet_e8 + l.vault_locked_e8() + upnl` ya incluye `VaultLocked`. En [`_build_v13_portfolio_index`](../scripts/vortex_paper_ablation_telegram.py#L553-L590), Python extrae `op_wallet_e8 = row["wallet_e8"]` (`L565`), `upnl_e8 = row["unrealized_pnl_e8"]` (`L566`) y resuelve `vault_locked_e8` prioritariamente desde `summary_all.json` `treasury_tiers` o `regime_1m.jsonl` (y solo como respaldo `max(0, eq_snap_e8 - op_wallet_e8 - upnl_e8)`, `L568-L573`), fijando:
  `e_total_mtm_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8` (`L574`) — **nunca suma `vault_locked_e8` sobre `equity_mtm_e8`**.
- **Heartbeat `4h` (`14400s`) y Cierre EOF (`summary_all.json`)**: [`_format_v13_summary_message`](../scripts/vortex_paper_ablation_telegram.py#L606-L668) imprime `[Micro64 ($64)]` y `[Control2000 ($2,000)]` para los `5` brazos (`M0..M4` con `Op`, `VL`, `uPnL`, `E_MTM`, `T/L/D`), la sección `[Diferenciales Causales]` (`M3-M2`, `M1-M3`, `M4-M3` en `E_MTM`, `Net`, `Liq`) y `[Progreso $64 -> $95 (Micro64)]` (`$E_MTM/$95.00`, `% tramo`, `FALTA $...` o `META ALCANZADA (+$...)`), protegido por [`split_telegram_message`](../scripts/vortex_paper_ablation_telegram.py#L671-L696) (`<= 4096` caracteres) y deduplicación de cierre EOF vía `NotifierState.eof_run_id` (`L706`, `L1305-L1320`).

---

## 6. Matriz Systemd 168h (`deploy/v13/`), Contratos CLI & Instalador Tokio

### 6.1 Límites Systemd, Endurecimiento & Parada Limpia EOF vía FIFO

| Unidad / Wrapper | Memoria (`High` / `Max`) | Reinicio / Parada | Endurecimiento & Contrato de Señal |
|---|---|---|---|
| [`vortex-ablation-168h.service`](../deploy/v13/vortex-ablation-168h.service) | `640M` / `1024M` | `Restart=no`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30` | `Nice=15`, `IOSchedulingClass=idle`, `NoNewPrivileges=true`, `PrivateTmp=true`, `ProtectSystem=strict`, `ReadWritePaths=.../data_local`, `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1` |
| [`vortex-ablation-tg.service`](../deploy/v13/vortex-ablation-tg.service) | `96M` / `128M` | `Restart=on-failure`, `RestartSec=5s` | `EnvironmentFile=/home/ubuntu/vortex-ablation-64u/.env`, `ReadWritePaths=.../data_local`, mismo sandbox systemd |
| [`vortex-ablation-web.service`](../deploy/v13/vortex-ablation-web.service) | `192M` / `256M` | `Restart=on-failure`, `RestartSec=5s` | `VORTEX_VAULT_DIR=data_local/vault_168h`, `ReadOnlyPaths=.../data_local`, escucha loopback `127.0.0.1:8793` |
| [`run_ablation_168h.sh`](../deploy/v13/run_ablation_168h.sh) | — | Trampa `INT`/`TERM` envía `kill -INT "$FEEDER_PID"` **únicamente** al feeder (`L50-L58`) | Crea FIFO privado `mkfifo -m 0600` (`L37`); `wait_pid` (`L60-L74`) mantiene vivo al motor Rust hasta consumir EOF del FIFO, ejecutar `close_all_eof_mtm()` y vaciar `summary_all.json` + `pilot168h_summary.json` (tolerando `FEEDER_RC` `130`/`143` con `ENGINE_RC=0`, `L121-L125`) |
| [`run_web_observatory.sh`](../deploy/v13/run_web_observatory.sh) | — | `exec python3 -u -B` | Inspecciona `scripts/vortex_paper_ablation_web.py --help` (`L22`) y solo agrega `--vault-dir "$VAULT_DIR"` si existe en `--help` (`L32-L38`), puente exacto para Prompt 4B |

### 6.2 Matriz de Contratos CLI Verificados (`deploy/v13/` vs Parsers Rust/Python)

| Invocador (`deploy/v13/`) | Binario / Script Destino | Flags Exactos Invocados | Verificación contra Parser Real |
|---|---|---|---|
| `run_ablation_168h.sh` (`L85-L94`) | `./target/release/vortex-alfa paper-live-ablation` | `--input -`, `--rtt-ms 4.0`, `--pulse-secs 60`, `--tiers 64,200,500,1000,2000`, `--vault-dir data_local/vault_168h`, `--out-jsonl ...`, `--summary-json ...`, `--trades-jsonl ...` | `100%` presente en [`src/interfaces/cli_paper_live.rs#L40-L89`](../src/interfaces/cli_paper_live.rs#L40-L89) (`--input -` leído por `LiveNdjsonReader::open("-")`) |
| `run_ablation_168h.sh` (`L97-L101`) | `scripts/live_feeder_bybit.py` | `--universe v13`, `--max-secs 604800`, `--health-secs 60` | `100%` presente en [`scripts/live_feeder_bybit.py#L1379-L1411`](../scripts/live_feeder_bybit.py#L1379-L1411) |
| `vortex-ablation-tg.service` (`L14`) | `scripts/vortex_paper_ablation_telegram.py` | `--vault-dir data_local/vault_168h`, `--tg-tiers Micro64`, `--heartbeat-secs 14400`, `--state-file data_local/pilot168h_tg_state.json` | `100%` presente en [`scripts/vortex_paper_ablation_telegram.py#L1933-L1958`](../scripts/vortex_paper_ablation_telegram.py#L1933-L1958) |
| `run_web_observatory.sh` (`L24-L38`) | `scripts/vortex_paper_ablation_web.py` (congelado) | Incondicionales: `--host 127.0.0.1`, `--port 8793`, `--summary-json ...`, `--events-jsonl ...`, `--trades-jsonl ...`; Condicional Prompt 4B: `--vault-dir` | `5/5` incondicionales en [`scripts/vortex_paper_ablation_web.py#L1467-L1474`](../scripts/vortex_paper_ablation_web.py#L1467-L1474); `--vault-dir` omitido limpiamente hasta Prompt 4B |

### 6.3 Seguridad del Instalador Tokio ([`deploy/v13/install_v13_tokio.sh`](../deploy/v13/install_v13_tokio.sh))

- **Pre-vuelos sin mutación de secretos**: `[2/6]` verifica `timedatectl` `NTPSynchronized=yes` (`L117-L150`); `[3/6]` exige `>= 5 GiB` libres (`--min-free-gb`, `L152-L168`); `[4/6]` valida existencia, permisos `600` (`stat`) y llaves no vacías `TELEGRAM_BOT_TOKEN=` / `TELEGRAM_CHAT_ID=` vía `grep -Eq` sobre `.env` **sin escribir, copiar ni imprimir nunca su contenido** (`L170-L211`).
- **Compilación conservadora & single-shot rule**: `[5/6]` ejecuta `cargo build --release -j 1 --bin vortex-alfa` seguido de `chassis-info` (`L228-L233`); `[6/6]` instala las `3` unidades con `0644`, ejecuta `sudo systemctl daemon-reload` y **prohíbe explícitamente `systemctl enable`** (`L282-L284`) para impedir reinicios automáticos tras los 7 días o reinicios de host.

---

## 7. Evidencia Verbatim de Verificación (`6/6` Compuertas Bloqueantes + E2E Release)

Todas las compuertas fueron ejecutadas directamente en local sobre el árbol final:

| Compuerta | Comando Ejecutado | Exit | Evidencia Verbatim Observada |
|---|---|---:|---|
| **Gate 1 (`0` diff congelado)** | `git diff --name-only -- src/ Cargo.toml Cargo.lock tests/ scripts/vortex_paper_ablation_web.py` | `0` | Salida vacía (`0` bytes modificados, `GATE1_EXIT=0`) |
| **Gate 2 (`cargo test`)** | `cargo test --all-targets` | `0` | **`47 passed, 0 failed, 0 ignored`**: `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`) + `3` (`v13_prompt0_infra_tests`) + `4` (`v13_prompt1_m3_treasury_tests`) + `4` (`v13_prompt2_m1_hivol_tests`) + `4` (`v13_prompt3_m4_18coins_tests`) |
| **Gate 3 (`py_compile`)** | `py_compile.compile(...)` sobre todos los `.py` en `scripts/` | `0` | **`PY_COMPILED=10`**, `10/10` `.py` compilan con `exit 0`, **`0` `__pycache__/`** |
| **Gate 4 (Suite Python Offline)** | `python -B` sobre las `4` suites `unittest` + `--self-test` | `0` | `test_py_c02_c03_fixes.py` (`Ran 7 tests in 0.538s — OK`), `test_record_raw_tape.py` (`Ran 8 tests in 3.940s — OK`), `test_select_v13_universe.py` (`Ran 7 tests in 0.583s — OK`), `test_v13_prompt4_integration.py` (`Ran 11 tests in 2.514s — OK`), `vortex_paper_ablation_telegram.py --self-test` (`SELF-TEST PASS: legacy (5 msgs) + V1.3 5-vault/25-portfolio (11 msgs) verified, 0 duplicates, 0 network calls.`) |
| **Gate 5 (Encoding & Higiene)** | Auditoría `python -B` sobre `src/`, `tests/`, `scripts/`, `deploy/`, `DOCS/` + `data_local/` | `0` | **`total_checked=85`**, **`bom=0`**, **`crlf=0`**, **`pycache=0`**, `data_local/` limpio (`['pilot72h_events.jsonl', 'pilot72h_final_audit.txt', 'pilot72h_summary.json', 'pilot72h_trades.jsonl', 'tapes', 'v12_final_backup_20261209']`) |
| **Gate 6 (E2E Release + TG `--dry-run`)** | `target/release/vortex-alfa.exe paper-live-ablation --input - --tiers 64,200,500,1000,2000 --vault-dir ...` + `vortex_paper_ablation_telegram.py --dry-run --once` | `0` | `GATE6: rc=0 events_total=90 specs=24 portfolios=25 vaults=5 ['M0_Gen2Sv', 'M1_HiVol', 'M2_GreenOptSv', 'M3_M2Steroids12', 'M4_18Coins'] malformed_lines=0 global_max_abs_drift_e8=0 tg_rc=0 tg_has_hb=True tg_has_eof=True` |
