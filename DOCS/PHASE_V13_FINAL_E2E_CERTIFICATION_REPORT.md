# Certificado Final de Liberación E2E — VORTEX-ALFA-3 V1.3 (Prompt 5)

> **Veredicto de Liberación (`168 h` en `sniper-tokio`)**: **`GO — CERTIFICADO`** | **Rama**: `chore/v13-clean-foundation` (post `b102fc0` `feat(v13-prompt4b)`) | **Compuertas Bloqueantes**: **`6/6 PASS`** | **Rust**: `47/47` tests + `0` warnings + `MAX_RS = 349 <= 350` (`3` deps) | **Python**: `38/38` unittest + `--self-test` + `21/21` `py_compile` | **Cinta Real `90 min`**: `7,546,414` ev @ `139,266.1 ev/s`, `7.19 MiB` RSS pico, `drift_e8 = 0` | **Smoke EN VIVO `24` Símbolos (`180 s`)**: `24/24` activos (`568,210` ev), `regime_1m = 12/12/12/12/18`, `drift_e8 = 0` | **Caos & Estrés**: **`4/4 PASS`** (incluyendo hallazgo real y remediación autorizada en `Chaos 3`)

---

## 1. Veredicto Ejecutivo, Cadena de Commits Sellados & Hallazgo Real de Caos (`Chaos 3` / Opción A)

### 1.1 Veredicto de Liberación para Piloto Continuo de `168 h` (`sniper-tokio`)

**VEREDICTO: `GO`**. El sistema completo **VORTEX-ALFA-3 V1.3** (`5` brazos × `5` tiers = `25` portafolios, `5` baúles forenses aislados, universo unificado de `24` símbolos `BTCUSDT` + `23` operables, observatorio web loopback `:8793`, notificador Telegram V1.3 y empaquetado `systemd` single-shot `168 h`) supera al `100%` las **6 Compuertas Bloqueantes**, el replay integral sobre cinta real de `90 minutos` (`7,546,414` eventos cruzando el corte real `00:00:00 UTC`), la captura en vivo contra **Bybit V5 + Binance Futures** sobre los `24/24` símbolos (`180 s`), y las `4/4` pruebas deterministas de caos y concurrencia, con **`global_max_abs_drift_e8 == 0`** e identidad Opción A+ verificada en **`15/15`** portafolios con tesorería activa (`M1`, `M3`, `M4`).

### 1.2 Cadena de Commits Sellados (`02af87b` -> Prompt 5)

| Commit / Fase | Fecha | Descripción Verificada | Estado en Prompt 5 |
|---|---|---|---|
| `02af87b` | `2026-12-09 14:44:39 -0300` | `docs(v13-pre0): certify call-graph audit, 4 laws D, and bit-exact golden parity` | Sellado (`0` diff) |
| `2acc5e3` | `2026-12-09 15:20:13 -0300` | `fix(v13-pre0b): resolve python C02 final-summary key and C03 funding rollover` | Sellado (`0` diff) |
| `edb922a` | `2026-12-09 18:40:24 -0300` | `docs(v12-audit): complete 6 forensic audits and V1.3 counterfactual cross-check` | Sellado (`0` diff) |
| `4a75ec1` | `2026-12-09 19:43:47 -0300` | `feat(v13-prompt0): add --tiers, isolated per-arm forensic vaults, dormant v1.3 hooks, and local tape recorder` | Sellado (`0` diff) |
| `04398ce` | `2026-12-09 20:34:54 -0300` | `feat(v13-prompt1): implement M3_M2Steroids12, pure Option A+ treasury, and recalibrated surgical pruning` | Sellado (`0` diff) |
| `0e5f23f` | `2026-12-09 21:17:19 -0300` | `feat(v13-prompt2): add ex-ante HiVol universe selector, M1_M2Steroids_HiVol arm, and per-universe SymbolMask isolation` | Sellado (`0` diff) |
| `768bbf1` | `2026-12-09 22:10:46 -0300` | `feat(v13-prompt3): add ex-ante EXTRA_6 universe, M4_M2Steroids_18 arm, and 25-portfolio 5-vault matrix` | Sellado (`0` diff) |
| `829c140` | `2026-12-09 22:46:45 -0300` | `feat(v13-prompt4): integrate 24-symbol multi-universe feeder, v1.3 vault telegram notifier, and 168h systemd artifacts` | Sellado (`0` diff) |
| `b102fc0` | `2026-12-09 23:36:59 -0300` | `feat(v13-prompt4b): build modular v1.3 web observatory with OHLC canvas, dual uPnL, Option A+ panel, and -> tracker` | Sellado (`0` diff) |
| **Prompt 5** | `2026-12-10` | `chore(v13-prompt5)` — Orquestador [`certify_v13_e2e.py`](../scripts/tools/certify_v13_e2e.py), remediación autorizada `Opción A` en [`ablation_telemetry.rs`](../src/application/ablation_telemetry.rs#L317-L344) y certificado final | **Certificado (`6/6` Gates)** |

### 1.3 Hallazgo Real de Concurrencia (`Chaos 3`) & Remediación Quirúrgica Autorizada (**Opción A**)

1. **Defecto real descubierto en `Chaos 3` (antes del parche)**:
   - Durante la prueba de concurrencia real en Windows (`vortex-alfa.exe` escribiendo pulsos `--pulse-secs 1` mientras hilos HTTP del Observatorio Web y Telegram leían simultáneamente `latest_state.json`), el motor abortó en el lote `2` con salida cruda:
     ```text
     WRITE EX at batch 2 [Errno 22] Invalid argument
     ENG_RC= 1
     STDERR= error: io error: rename C:\Users\fergu\AppData\Local\Temp\va3_diag_5mue5n_x\vault\latest_state.json: Acceso denegado. (os error 5)
     ```
   - **Causa raíz verificada**: [`write_json_pretty_atomic`](../src/application/ablation_telemetry.rs#L317-L344) realizaba un único `fs::rename(&tmp, path)` sin reintento. En Windows (`MoveFileExW`), cuando CPython abre `latest_state.json` sin `FILE_SHARE_DELETE`, un `fs::rename` simultáneo devuelve `ERROR_ACCESS_DENIED (os error 5)` y la propagación con `?` terminaba el proceso Rust.
2. **Detención, Autorización & Remediación (`Opción A`)**:
   - En cumplimiento estricto de la Regla Absoluta #1, la ejecución se detuvo inmediatamente sin tocar código congelado hasta obtener autorización explícita del usuario para la **Opción A**.
   - Se modificó **exclusivamente** [`write_json_pretty_atomic`](../src/application/ablation_telemetry.rs#L317-L344) añadiendo un bucle acotado de `10` intentos con backoff lineal (`2..18 ms`) ante `PermissionDenied`, `WouldBlock` o `raw_os_error()` `5 | 32` (y limpieza `let _ = fs::remove_file(&tmp);` si agota intentos), dejando el archivo en **`344 <= 350` líneas** (`0` deps nuevas, `0` `unsafe`/`unwrap`/`expect`/`panic!`) y **`0` bytes diff** en todo el resto de rutas congeladas (`src/` restante, `Cargo.*`, `tests/`, `live_feeder_bybit.py`, `vortex_paper_ablation_telegram.py`, `vortex_paper_ablation_web.py`, `scripts/web_observatory/`, `deploy/v13/`).
   - Tras recompilar `target/release/vortex-alfa.exe` (`2,632,160` bytes), `Chaos 3` a **intensidad adversarial completa** pasó con `0` errores (`engine_rc = 0`, `282` HTTP `200`, `0` HTTP `500`, `0` `JSONDecodeError`, `FINAL_SUMMARY`, `drift_e8 = 0`).

---

## 2. Certificación A — Replay Real `90 min` (`raw_tape_20261209T224435Z.ndjson.gz`)

### 2.1 Telemetría de Ejecución, Throughput & Memoria vs. Techos `systemd` (`sniper-tokio`)

- **Cinta fuente**: [`data_local/tapes/raw_tape_20261209T224435Z.ndjson.gz`](../data_local/tapes/raw_tape_20261209T224435Z.ndjson.gz) (`93,248,610` B comprimidos / `1,679,704,347` B crudos, `2026-12-09T22:44:35.947Z` -> `2026-12-10T00:14:36.040Z`, `duration_secs = 5400.015`, universo `v12` = `BTCUSDT` + `STANDARD_12`).
- **Comando ejecutado**: streaming `gzip.open` -> `target/release/vortex-alfa.exe paper-live-ablation --input - --rtt-ms 4.0 --pulse-secs 60 --tiers 64,200,500,1000,2000 --vault-dir <tmp/vault> --out-jsonl <tmp/events.jsonl> --summary-json <tmp/summary.json> --trades-jsonl <tmp/trades.jsonl>`.
- **Métricas crudas de rendimiento y memoria**:
  - `events_total = 7,546,414` (`specs = 13`, `bybit_book = 1,498,216`, `bybit_trade = 308,866`, `bybit_funding = 17,368`, `binance_bbo = 5,516,289`, `binance_trade = 205,662`, `malformed_lines = 0`).
  - **Duración wall-clock (motor Rust)**: **`54.187 s`** (fase completa incl. Web `:8793` y Telegram: `57.375 s`).
  - **Throughput sostenido**: **`139,266.1 ev/s`**.
  - **Memoria pico kernel (Win32 `K32GetProcessMemoryInfo`)**: **`7.19 MiB` Peak RSS** (`PeakWorkingSetSize`), **`3.07 MiB` Peak Pagefile** — ocupa apenas el **`1.12%`** de `MemoryHigh=640M` (`89.0×` de holgura) y el **`0.70%`** de `MemoryMax=1024M` (`142.4×` de holgura).
  - **Contabilidad e integridad**: `portfolios = 25`, `arm_vaults = 5`, `global_max_abs_drift_e8 = 0`, `opt_a_plus_verified = 15/15` (`op_wallet_e8 + vault_locked_e8 - w0_e8 == realized_net_e8`), **`BTCUSDT = 0` trades**, **`0` fugas entre brazos/universos** (`M1_HiVol` limitado exclusivamente a `{DOGEUSDT, UNIUSDT}` presentes en la cinta `v12`; `M0/M2/M3/M4` limitados a `STANDARD_12`).

### 2.2 Tabla Comparativa Real de la Cinta `90 min` (`Micro64` y `Control2000`, más cobertura de 5 Tiers)

| Brazo | Tier | Trades (`W/L`) | WR (%) | Mean Fill | `OpWallet` ($) | `VaultLocked` ($) | `E_MTM` ($) | `Net` ($) | Fees ($) | Funding ($) | `Min uPnL` ($) | `Max DD` ($ / %) | `MAE p95/p99` (bps) | `QA` / `Liq` / `Sw` / `Pr(0/1/2)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `M0Gen2Sv` | `Micro64` | 68 (58/10) | 85.29% | 0.9598 | 63.1149 | 0.0000 | 63.1149 | -0.8851 | 0.6002 | -0.0054 | -1.2070 | 0.8114 (1.27%) | 91.84 / 132.40 | 0 / 0 / 0 / 0-0-0 |
| `M1M2SteroidsHiVol` | `Micro64` | 0 (0/0) | 0.00% | 0.0000 | 64.0000 | 0.0000 | 64.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 (0.00%) | 0.00 / 0.00 | 54 / 0 / 0 / 0-0-0 |
| `M2GreenOptSv` | `Micro64` | 3 (3/0) | 100.00% | 1.0000 | 64.0413 | 0.0000 | 64.0413 | +0.0413 | 0.0249 | 0.0000 | -0.0143 | 0.0000 (0.00%) | 1.67 / 1.76 | 311 / 0 / 0 / 0-0-0 |
| `M3M2Steroids12` | `Micro64` | 3 (3/0) | 100.00% | 1.0000 | 64.0425 | 0.0000 | 64.0425 | +0.0425 | 0.0249 | 0.0000 | -0.0143 | 0.0000 (0.00%) | 1.67 / 1.76 | 307 / 0 / 0 / 0-0-0 |
| `M4M2Steroids18` | `Micro64` | 3 (3/0) | 100.00% | 1.0000 | 64.0425 | 0.0000 | 64.0425 | +0.0425 | 0.0249 | 0.0000 | -0.0143 | 0.0000 (0.00%) | 1.67 / 1.76 | 307 / 0 / 0 / 0-0-0 |
| `M0Gen2Sv` | `Control2000` | 67 (57/10) | 85.07% | 0.8561 | 1972.6067 | 0.0000 | 1972.6067 | -27.3933 | 16.9921 | +0.0300 | -33.7329 | 26.5164 (1.33%) | 91.72 / 119.80 | 0 / 0 / 0 / 0-0-0 |
| `M1M2SteroidsHiVol` | `Control2000` | 0 (0/0) | 0.00% | 0.0000 | 2000.0000 | 0.0000 | 2000.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 (0.00%) | 0.00 / 0.00 | 54 / 0 / 0 / 0-0-0 |
| `M2GreenOptSv` | `Control2000` | 3 (3/0) | 100.00% | 0.7249 | 2000.9444 | 0.0000 | 2000.9444 | +0.9444 | 0.5707 | 0.0000 | -0.0783 | 0.0000 (0.00%) | 1.67 / 1.76 | 310 / 0 / 0 / 0-0-0 |
| `M3M2Steroids12` | `Control2000` | 3 (3/0) | 100.00% | 0.7249 | 2001.4232 | 0.0000 | 2001.4232 | +1.4232 | 0.5706 | 0.0000 | -0.0792 | 0.2721 (0.01%) | 1.67 / 1.76 | 305 / 0 / 0 / 0-0-0 |
| `M4M2Steroids18` | `Control2000` | 3 (3/0) | 100.00% | 0.7249 | 2001.4232 | 0.0000 | 2001.4232 | +1.4232 | 0.5706 | 0.0000 | -0.0792 | 0.2721 (0.01%) | 1.67 / 1.76 | 305 / 0 / 0 / 0-0-0 |

**Tiers intermedios verificados (`drift_e8 = 0` en los `25/25` portafolios)**:
- `Tier200`: `M0` (`77` trades, `-$2.6203`, fill `0.9615`) | `M2` (`3` trades, `+$0.1300`, fill `1.0000`) | `M3` (`3` trades, `+$0.1435`, fill `1.0000`) | `M4` (`+$0.1435`) | `M1` (`$0.0000`).
- `Tier500`: `M0` (`73` trades, `-$5.7829`, fill `0.9176`) | `M2` (`3` trades, `+$0.2932`, fill `0.8995`) | `M3` (`3` trades, `+$0.3376`, fill `0.8995`) | `M4` (`+$0.3376`) | `M1` (`$0.0000`).
- `Tier1000`: `M0` (`83` trades, `-$8.8401`, fill `0.9212`) | `M2` (`3` trades, `+$0.5104`, fill `0.7831`) | `M3` (`3` trades, `+$0.6802`, fill `0.7831`) | `M4` (`+$0.6802`) | `M1` (`$0.0000`).

**Diferenciales Causales Reales (`90 min`)**:
- **`M2 - M0`**: `Micro64 = +$0.9264` (`MAE p95 -90.17 bps`, `WR +14.71%`) | `Tier200 = +$2.7503` | `Tier500 = +$6.0762` | `Tier1000 = +$9.3505` | `Control2000 = +$28.3378` (`MAE p95 -90.06 bps`, `WR +14.93%`).
- **`M3 - M2`**: `Micro64 = +$0.0012` | `Tier200 = +$0.0135` | `Tier500 = +$0.0444` | `Tier1000 = +$0.1698` | `Control2000 = +$0.4788` (hooks V1.3 positivos en los `5/5` tiers).
- **`M1 - M3`**: `Micro64 = -$0.0425` | `Control2000 = -$1.4232` (sobre la cinta `v12`, `M1_HiVol` solo ve `DOGEUSDT` y `UNIUSDT`).
- **`M4 - M3`**: **`$0.0000` exacto** (`0.0` diferencia en los `5/5` tiers — prueba de invariancia `M4 == M3` sobre `STANDARD_12`).

### 2.3 Evidencia Forense del Corte Real de *Funding* (`00:00:00 UTC`), Web `:8793` & Telegram V1.3

- **Corte real de *funding* `2026-12-10T00:00:00Z`**:
  - La cinta procesó `17,368` eventos `FundingTick` cruzando la medianoche UTC.
  - El baúl `M0_Gen2Sv/events.jsonl` registró exactamente **`50` eventos `funding_settlement`** desde `ts_ns = 1796860800921954900` (**`2026-12-10T00:00:00Z`**), p. ej. `XLMUSDT` (`funding_rate = -0.00011121`, `mark_price_e8 = 12280000`, `Micro64` `funding_cost_e8 = -232162`, `Tier200` `-727896`; suma total de liquidaciones `cost_sum_usd = -$0.014302`, reflejada en `funding_e8` por tier en `summary.json`). `M1..M4` mantuvieron `0` posiciones abiertas al cruzar `00:00:00Z` (`funding_settlement = 0`).
- **Observatorio Web `:8793` (`--offline-klines`, puerto efímero sobre baúles `90 min`)**:
  - **`22/22` rutas `HTTP 200`**: `/` (`71,818` B), `/legacy` (`30,819` B), `/health` (`11` B), `/api/status` (`97,924` B), `/api/audit` (`45,773` B), `/api/audit?format=text` (`8,699` B), `/api/klines?symbol=SOLUSDT&interval=5m&arm=M3_M2Steroids12&tier=Micro64` (`266` B), y `/api/vault/<arm>/{trades?tier=Micro64, events?tier=Micro64, fifo}` para cada uno de los `5` baúles (`M0_Gen2Sv`, `M1_HiVol`, `M2_GreenOptSv`, `M3_M2Steroids12`, `M4_18Coins`).
  - **`10/10` rutas prohibidas `HTTP 400`**: `tier=ALL`, `tier=Todos`, `arm=ALL` rechazados en `/api/vault/*/trades`, `/api/vault/*/events`, `/api/vault/*/fifo` y `/api/trades`.
  - **Cero doble conteo (`25/25` portafolios)**: `status == FINAL_SUMMARY`, `op_wallet_e8 + upnl_e8 + vault_locked_e8 == e_total_mtm_e8 == summary_all["summary"]["portfolios"][i]["equity_mtm_e8"]` verificado al E8 en los `25/25` portafolios.
- **Notificador Telegram V1.3**:
  - **Pass 1** (`--tg-tiers Micro64 --heartbeat-secs 1 --dry-run --once`): `rc = 0`, **`79` mensajes emitidos** conteniendo `Micro64`, `HEARTBEAT V1.3`, `CIERRE EOF V1.3`, `M3-M2`, `M1-M3` y `M4-M3`.
  - **Pass 2** (idempotencia inmediata con `--heartbeat-secs 14400 --dry-run --once`): `rc = 0`, **`0` mensajes duplicados**.

---

## 3. Certificación B — Smoke Capture EN VIVO `24` Símbolos (`180 s` = `3 min`)

### 3.1 Validación de Captura Viva & Tabla de Eventos por Símbolo (`24/24` Activos)

- **Captura**: `python -B scripts/tools/record_raw_tape.py --universe v13 --max-secs 180 --output <tmp/smoke_24sym.ndjson.gz>` (`wall_secs = 180.437 s`).
- **Verificación (`record_raw_tape.py --verify`)**: `ok = true`, `gzip_integrity_ok = true`, `manifest_ok = true`, `specs = 24`, `malformed_lines = 0`, `events_total = 568,210` (`bybit_book = 103,683`, `bybit_trade = 43,323`, `bybit_funding = 1,306`, `binance_bbo = 370,372`, `binance_trade = 49,502`), `file_bytes = 8,254,027` B (`8.25 MB` gz) / `raw_bytes = 121,888,866` B (`121.89 MB` sin comprimir).
- **Prueba en producción real de los `8` lotes Bybit V5 (`<= 10` topics/frame) y Binance `24` streams**: **`24/24` símbolos entregaron `BookL2 > 0` y `OracleBbo > 0`** sin silencios ni rechazos WS.

| # | Símbolo | Rol / Destacado | `Spec` | `BookL2` (Bybit) | `Trade` (Bybit) | `FundingTick` | `OracleBbo` (Binance) | `OracleTrade` (Binance) |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 0 | `BTCUSDT` | Oráculo Exclusivo | 1 | 8,064 | 7,875 | 157 | 116,496 | 4,917 |
| 1 | **`1000PEPEUSDT`** | **`HIVOL_12` ∩ `EXTRA_6` (`1000pepe` Binance)** | 1 | **3,275** | 139 | 44 | **6,402** | 414 |
| 2 | **`AAVEUSDT`** | **Exclusivo `EXTRA_6`** | 1 | **3,527** | 432 | 54 | **4,623** | 186 |
| 3 | `ADAUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 3,895 | 83 | 9 | 6,444 | 119 |
| 4 | `ALGOUSDT` | `HIVOL_12` ∩ `EXTRA_6` | 1 | 3,094 | 402 | 48 | 1,902 | 204 |
| 5 | `AVAXUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 3,456 | 136 | 28 | 6,865 | 124 |
| 6 | `DOGEUSDT` | `STANDARD_12` ∩ `HIVOL_12` | 1 | 5,082 | 222 | 25 | 12,045 | 131 |
| 7 | `DOTUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 2,245 | 197 | 31 | 4,121 | 118 |
| 8 | **`EDENUSDT`** | **`HIVOL_12` ∩ `EXTRA_6`** | 1 | **8,769** | 19,712 | 168 | **62,316** | 33,284 |
| 9 | `ENAUSDT` | `HIVOL_12` ∩ `EXTRA_6` | 1 | 6,667 | 422 | 48 | 6,076 | 230 |
| 10 | `FILUSDT` | Exclusivo `HIVOL_12` | 1 | 2,643 | 65 | 24 | 6,999 | 142 |
| 11 | **`IOTXUSDT`** | **Exclusivo `HIVOL_12`** | 1 | **8,455** | 8,103 | 115 | **44,995** | 6,208 |
| 12 | `LINKUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 2,844 | 227 | 37 | 5,748 | 159 |
| 13 | `NEARUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 5,121 | 362 | 55 | 8,978 | 175 |
| 14 | `NMRUSDT` | Exclusivo `HIVOL_12` | 1 | 1,415 | 188 | 30 | 2,072 | 252 |
| 15 | `PENDLEUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 1,025 | 13 | 29 | 606 | 79 |
| 16 | **`RIVERUSDT`** | **Exclusivo `HIVOL_12`** | 1 | **2,878** | 155 | 51 | **3,885** | 348 |
| 17 | `SOLUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 4,909 | 431 | 72 | 23,690 | 373 |
| 18 | **`STRKUSDT`** | **`HIVOL_12` ∩ `EXTRA_6`** | 1 | **4,520** | 993 | 53 | **5,460** | 412 |
| 19 | `SUIUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 3,855 | 177 | 52 | 6,479 | 162 |
| 20 | `UNIUSDT` | `STANDARD_12` ∩ `HIVOL_12` | 1 | 4,301 | 134 | 22 | 5,119 | 130 |
| 21 | `XLMUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 2,074 | 132 | 26 | 2,784 | 202 |
| 22 | `XRPUSDT` | `STANDARD_12` ∩ `UNIVERSE_18` | 1 | 5,893 | 506 | 38 | 17,531 | 258 |
| 23 | **`ZETAUSDT`** | **Exclusivo `HIVOL_12`** | 1 | **5,676** | 2,217 | 90 | **8,736** | 875 |

### 3.2 Replay `24` Símbolos, Aislamiento `regime_1m.jsonl` & Web `/api/klines`

- **Replay por `vortex-alfa.exe`**: `wall_secs = 4.625 s`, `peak_rss_mib = 6.66 MiB`, `specs = 24`, `portfolios = 25`, `vaults = 5`, `malformed_lines = 0`, `global_max_abs_drift_e8 = 0`, `15/15` Opción A+.
- **Conteo exacto de símbolos vigilados en `regime_1m.jsonl`**: `M0_Gen2Sv = 12` (`STANDARD_12`), `M1_HiVol = 12` (`HIVOL_12`), `M2_GreenOptSv = 12` (`STANDARD_12`), `M3_M2Steroids12 = 12` (`STANDARD_12`), `M4_18Coins = 18` (`UNIVERSE_18`).
- **Aislamiento de trades reales en la ventana `180 s`**: `BTCUSDT = 0` trades en todos los baúles; `M0_Gen2Sv` operó los `12` de `STANDARD_12`; `M1_HiVol` operó `{EDENUSDT, IOTXUSDT, ZETAUSDT}`; `M4_18Coins` operó `{EDENUSDT}` (exclusivo de `EXTRA_6` respecto a `STANDARD_12`).
- **Web Observatory contra baúl vivo `24` símbolos**: `HTTP 200` en `/health` (`11` B), `/api/status` (`62,810` B, `25` portafolios, `5` baúles, `drift=0`), `/api/klines?symbol=ZETAUSDT&interval=1m&arm=M1_HiVol&tier=Micro64` (`200`, `2,193` B) y `/api/klines?symbol=AAVEUSDT&interval=1m&arm=M4_18Coins&tier=Micro64` (`200`, `267` B).

---

## 4. Pruebas de Caos & Estrés (`4/4 PASS`) + Empaquetado `git archive`

| Prueba | Escenario Adversarial | Resultado Crudo Verificado | Tiempo |
|---|---|---|---|
| **Chaos 1** | NDJSON con 4 líneas corruptas + línea vacía + timestamps fuera de orden + `DECOYUSDT` (`25` specs) + ráfagas `BTCUSDT` + última línea truncada sin `\n` (`5` líneas malformadas) | `rc = 0`, `specs_loaded = 25`, `malformed_lines = 5`, `total_trades = 30`, `btcusdt_trades = 0`, `decoyusdt_trades = 0`, `global_max_abs_drift_e8 = 0` | `0.109 s` |
| **Chaos 2** | Cierre abrupto `EOF` con posiciones abiertas simultáneas en los `5` brazos × `5` tiers (`DOGEUSDT`, `SOLUSDT`, `ZETAUSDT`, `AAVEUSDT`) sin ticks de salida | `rc = 0`, `pre_eof_open_portfolios = 25/25`, `zombies_liquidated_mtm = 55` (`EndOfStreamMtm = 55`), `post_eof_active_slots = 0`, `unrealized_pnl_e8 = 0`, `opt_a_plus = 15/15`, `global_max_abs_drift_e8 = 0` | `0.141 s` |
| **Chaos 3** | Escritura activa del motor (`--pulse-secs 1`, 13 lotes) + `3` hilos HTTP Web (`30 ms`) + hilo Telegram `--dry-run --once` (`0.75 s`) en paralelo | **Antes de Opción A**: `rc = 1` (`os error 5` en `latest_state.json`). **Después de Opción A**: `engine_rc = 0`, `concurrent_http_ok = 282`, `http_500 = 0`, `json_decode_errors = 0`, `http_exceptions = 0`, `concurrent_tg_runs = 5`, `tg_errors = 0`, `final_status = FINAL_SUMMARY`, `final_drift_e8 = 0` | `7.906 s` |
| **Chaos 4** | Auditoría UTF-8/LF de `deploy/v13/`, `bash -n` en los `3` `.sh`, `install_v13_tokio.sh --dry-run` y `git archive --format=tar.gz HEAD` | `bash -n` `exit 0` (`install_v13_tokio.sh`, `run_ablation_168h.sh`, `run_web_observatory.sh`), `install --dry-run rc = 0` (sin mutar `data_local/`), tarball íntegro: **`115` miembros**, **`406,675` B** comprimidos / **`1,701,888` B** crudos, **`0`** entradas `data_local/` / `target/` / `.env` / `__pycache__` | `0.547 s` |

---

## 5. Compuertas Bloqueantes (`6/6 PASS`) & Runbook Exacto de Despliegue `168 h` (`sniper-tokio`)

### 5.1 Evidencia Verbatim de las `6` Compuertas Bloqueantes

| Compuerta | Alcance & Comandos | Exit | Evidencia Verbatim Observada |
|---|---|---:|---|
| **Gate 1 (Rust Build & Tests)** | `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --all-targets`, `cargo build --release --bin vortex-alfa` | `0` | `fmt` sin diffs, `clippy` `0` warnings, **`47 passed; 0 failed; 0 ignored`** (`11+6+12+3+3+4+4+4`), release bin `2,632,160` B (`15.97s`) |
| **Gate 2 (Paridad Golden)** | `certify_v13_e2e.py --only golden` sobre `golden_v12_tape.ndjson` (`115` L, `20,113` B, `AFEDF181...`) | `0` | `8/8` `M0..M3` match exacto E8 (`10` portafolios incl. `M4 == M3`), `24` trades `M0..M3` **`SHA256 = C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4`**, `drift_e8 = 0` |
| **Gate 3 (Suites Python & `py_compile`)** | `py_compile` (`21` `.py` hacia `%TEMP%`) + `5` suites `unittest` + Telegram `--self-test` (`python -B`) | `0` | `PY_COMPILE_OK count= 21`; `test_py_c02_c03_fixes` (`7/7`, `0.457s`) + `test_record_raw_tape` (`8/8`, `3.996s`) + `test_select_v13_universe` (`7/7`, `0.517s`) + `test_v13_prompt4_integration` (`11/11`, `2.558s`) + `test_v13_web_observatory` (`5/5`, `2.887s`) = **`38/38 OK`**; `--self-test` (`PASS: legacy (5 msgs) + V1.3 5-vault/25-portfolio (11 msgs) verified, 0 duplicates, 0 network calls.`) |
| **Gate 4 (Certificación E2E Real)** | `certify_v13_e2e.py --full` (`Cert A` `90 min` + `Cert B` `180 s` vivo) | `0` | **Cert A**: `7,546,414` ev (`54.187s`, `139,266.1 ev/s`, `7.19 MiB` RSS, `00:00Z` funding `50`, `22×200` + `10×400` Web, TG `79->0`). **Cert B**: `568,210` ev, `24/24` syms activos, `12/12/12/12/18` `regime_1m`, Web `/api/klines` `200`, `drift = 0` |
| **Gate 5 (Caos & Estrés `4/4`)** | `certify_v13_e2e.py` (`Chaos 1..4`) | `0` | `Chaos 1` (`0.109s`), `Chaos 2` (`0.141s`), `Chaos 3` (`7.906s`, `282` HTTP `200`, `0` errores), `Chaos 4` (`0.547s`, `115` miembros `406,675` B) — **`4/4 PASS`** |
| **Gate 6 (Freeze, 4 Leyes D & Higiene)** | `git diff`, límites Ley 3, `Cargo.toml`, tokens prohibidos, UTF-8/LF, `__pycache__`, `data_local/`, procesos | `0` | Solo `1` archivo en rutas previas autorizado por Opción A (`ablation_telemetry.rs` `344 <= 350` L); `0` diff en el resto; `MAX_RS = 349 <= 350`; `Cargo.toml = 3` deps; `0` tokens prohibidos; `100%` UTF-8 sin BOM + LF (`0` CRLF); `0` `__pycache__/`; `data_local/` intacto; `0` procesos huérfanos |

### 5.2 Runbook Exacto de Despliegue `168 h` en `sniper-tokio`

> **Regla Single-Shot**: Nunca ejecutar `systemctl enable` sobre `vortex-ablation-168h.service`. El archivo `.env` en `/home/ubuntu/vortex-ablation-64u/.env` debe crearse manualmente en el servidor con `chmod 600` (`TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`) y nunca incluirse en tarballs ni logs.

```bash
# 1. En estación local: generar tarball limpio desde HEAD (sin data_local/, target/, .env ni __pycache__/)
git archive --format=tar.gz --output /tmp/vortex-v13-release.tar.gz HEAD
scp /tmp/vortex-v13-release.tar.gz ubuntu@sniper-tokio:/tmp/
rm -f /tmp/vortex-v13-release.tar.gz

# 2. En sniper-tokio: extraer preservando .env y data_local/, luego ejecutar instalador (-j 1, NTP, >=5 GiB)
ssh ubuntu@sniper-tokio
mkdir -p /home/ubuntu/vortex-ablation-64u
tar -xzf /tmp/vortex-v13-release.tar.gz -C /home/ubuntu/vortex-ablation-64u
rm -f /tmp/vortex-v13-release.tar.gz
cd /home/ubuntu/vortex-ablation-64u
# Verificar que .env existe con permisos 600 antes de instalar:
chmod 600 .env
bash deploy/v13/install_v13_tokio.sh --repo-dir /home/ubuntu/vortex-ablation-64u --min-free-gb 5

# 3. Arranque manual de las 3 unidades systemd (sin systemctl enable)
sudo systemctl start vortex-ablation-168h.service
sudo systemctl start vortex-ablation-web.service vortex-ablation-tg.service

# 4. Chequeos inmediatos de salud (engine, Telegram, Web loopback :8793)
systemctl status vortex-ablation-168h.service vortex-ablation-web.service vortex-ablation-tg.service --no-pager
journalctl -u vortex-ablation-168h.service -n 50 --no-pager
journalctl -u vortex-ablation-tg.service -n 30 --no-pager
curl -fsS http://127.0.0.1:8793/health
curl -fsS http://127.0.0.1:8793/api/audit?format=text | head -n 40

# 5. Túnel SSH seguro desde estación local para abrir http://127.0.0.1:8793/ (y /legacy)
ssh -N -L 8793:127.0.0.1:8793 ubuntu@sniper-tokio

# 6. Parada limpia anticipada (si fuese necesaria — envía SIGINT solo al feeder para close_all_eof_mtm() y flush final)
sudo systemctl stop vortex-ablation-tg.service vortex-ablation-web.service vortex-ablation-168h.service
```
