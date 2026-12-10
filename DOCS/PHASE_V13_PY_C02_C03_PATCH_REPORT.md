# Informe Técnico Forense — Prompt Pre-0B (Solo Python): Cierre Quirúrgico de Residuos C02 y C03 (`chore/v13-clean-foundation`)

> **Veredicto Ejecutivo**: `PASS — C02 & C03 CLOSED | ZERO RUST DIFF (src/ Cargo.toml tests/ INTACT) | 7/7 OFFLINE TESTS + RUST E2E CONTRACT PASS (malformed_lines=0, drift_e8=0) | 6/6 GATES GREEN` | **Rama**: `chore/v13-clean-foundation` (base `02af87b`) | **Ejecución**: `100% local en Windows (0 SSH / 0 red en tests)`

---

## 1. Veredicto Ejecutivo & Inventario de Diffs

El parche **Prompt Pre-0B** cierra exclusivamente los dos bugs operacionales de Python inventariados como **C02** y **C03** en [`DOCS/PHASE_V13_DEAD_CODE_PURGE_REPORT.md`](./PHASE_V13_DEAD_CODE_PURGE_REPORT.md) sin modificar un solo byte de código Rust, configuración de Cargo, suites de tests Rust ni scripts fuera de alcance (`vortex_paper_ablation_telegram.py`, `run_pilot_15m.ps1`, `.gitignore`).

### 1.1 Verificación Estricta de Aislamiento (`git diff`)

- `git diff -- src/ Cargo.toml tests/ scripts/vortex_paper_ablation_telegram.py scripts/run_pilot_15m.ps1 .gitignore`: **vacío (`0` bytes modificados, exit `0`)**.
- `git diff --stat` (sobre los archivos existentes modificados antes de añadir documentación Pre-0B):
  ```text
   scripts/live_feeder_bybit.py         | 102 ++++++++++++++++++++++++++++-------
   scripts/tools/README.md              |   5 +-
   scripts/vortex_paper_ablation_web.py |   3 +-
   3 files changed, 88 insertions(+), 22 deletions(-)
  ```

### 1.2 Inventario Completo de Archivos Tocados / Creados

| Archivo | Acción | Líneas Antes | Líneas Después | Alcance Exacto |
|---|---|---:|---:|---|
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | `MODIFIED` | 1,491 | 1,492 | Fix **C02** en `PilotStateStore.snapshot()` (`L451-L454`) |
| [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) | `MODIFIED` | 1,179 | 1,243 | Fix **C03** en `TickerState` (`L205-L214`), `handle_bybit_ticker` (`L675-L806`) y comentario de invariante WS en `run_bybit_feed` (`L917`) |
| [`scripts/tools/test_py_c02_c03_fixes.py`](../scripts/tools/test_py_c02_c03_fixes.py) | `CREATED` | — | 554 | Suite `unittest` 100% offline (`7` tests: C02, C03 5 invariantes + contrato E2E contra binario Rust) |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | `MODIFIED` | 18 | 19 | Registra `test_py_c02_c03_fixes.py` y conteos exactos actualizados |
| [`DOCS/PHASE_V13_PY_C02_C03_PATCH_REPORT.md`](./PHASE_V13_PY_C02_C03_PATCH_REPORT.md) | `CREATED` | — | 154 | Este informe técnico forense (UTF-8 sin BOM, LF puro) |
| [`DOCS/INDEX.md`](./INDEX.md) | `MODIFIED` | 136 | 138 | Registra reporte Pre-0B en Secciones 1, 3 y 6 sin alterar Leyes D |

---

## 2. Análisis de Causa Raíz y Solución (`file:line`)

### 2.1 Residuo **C02** — Lectura de `FINAL_SUMMARY` en [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py)

- **Causa raíz**: [`AblationSummary`](../src/application/ablation_metrics.rs#L128-L146) en [`src/application/ablation_metrics.rs:L141`](../src/application/ablation_metrics.rs#L141) serializa el vector final de portafolios bajo la clave JSON `"portfolios"` (mientras `"snapshots"` solo existe en `AblationPulse` de `events.jsonl`). Sin embargo, `PilotStateStore.snapshot()` en `scripts/vortex_paper_ablation_web.py:L453` leía únicamente `summary.get("snapshots")`, dejando `portfolios = []` y la tabla `[2/6]` de `/api/audit` vacía al finalizar una corrida.
- **Auditoría de puntos hermanos en `web.py`**: `_compact_hour` (`L289`) y `_tail_events` (`L358`) leen `AblationPulse` desde `events.jsonl` (donde `"snapshots"` sí es el contrato correcto). `L453` era el único punto que leía filas de portafolio desde `summary.json`.
- **Cambio exacto (`antes -> después`)**:

```python
# Antes (scripts/vortex_paper_ablation_web.py:L451-L454):
        if summary is not None:
            status = "FINAL_SUMMARY"
            raw_snaps = [r for r in (summary.get("snapshots") or []) if r.get("arm") in ACTIVE_ARMS_SET]
            raw_open: list[dict[str, Any]] = []

# Después (scripts/vortex_paper_ablation_web.py:L451-L455):
        if summary is not None:
            status = "FINAL_SUMMARY"
            raw_list = summary.get("portfolios") or summary.get("snapshots") or []
            raw_snaps = [r for r in raw_list if isinstance(r, dict) and r.get("arm") in ACTIVE_ARMS_SET]
            raw_open: list[dict[str, Any]] = []
```

### 2.2 Residuo **C03** — Máquina de Estados de Funding Rollover en [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py)

- **Causa raíz**: En Bybit Linear WS v5 (`tickers.<SYM>`), cuando cruza el límite `8h`/`4h`/`1h`, el primer frame con `nextFundingTime > prev_next_ms` ya trae la nueva `fundingRate` del periodo entrante (o deltas parciales donde `fundingRate` / `nextFundingTime` se omiten). La versión anterior de `handle_bybit_ticker` sobrescribía `st.funding_rate` y `st.next_funding_ms` antes de emitir el `FundingTick`, liquidando el periodo saliente con la **tasa entrante incorrecta**, carecía de barrera de idempotencia ante frames duplicados/rezagados y no forzaba emisión inmediata en el cambio de `nextFundingTime` tras el rollover.
- **Contrato Rust verificado (`SOLO LECTURA`)**: [`LiveEvent::FundingTick`](../src/domain/signals/ablation_types.rs#L135-L144) en `LiveNdjsonReader` ([`src/infrastructure/live_ndjson_reader.rs:L56`](../src/infrastructure/live_ndjson_reader.rs#L56)) y `AblationRunner::step_arms` ([`src/application/ablation_runner.rs:L220-L232`](../src/application/ablation_runner.rs#L220-L232)) exige exactamente `{type, recv_ns, exch_ns, symbol, funding_rate (f64 finito), next_funding_ns (i64), mark_price_e8 (i64 > 0), is_settlement (bool)}` y debita `round(side.sign_f64() * notional_e8(mark_price_e8, qty_e8) * funding_rate)` cuando `is_settlement == true`.
- **Implementación (`L205-L214`, `L675-L806`, `L917`)**:
  - `TickerState` incorpora `last_emitted_next_funding_ms: int | None = None` y `last_settled_next_ms: int | None = None`.
  - `handle_bybit_ticker` parsea `incoming_fr`, `incoming_nft_ms`, `incoming_mp` antes de mutar estado, aplica el guard de orden/idempotencia, evalúa `rollover` con verificación explícita `is not None` (soportando tasa exacta `0.0`), y emite con `prev_funding_rate` / `prev_next_ms * 1_000_000` antes de avanzar el estado.
  - `run_bybit_feed` preserva `tickers` entre reconexiones WS (`L899` fuera del bucle `while`, anotado explícitamente en `L917`).

#### Tabla de Transiciones Verificadas (C03)

| Estado / Evento de Entrada | Condición Evaluada | Acción sobre Estado | Evento NDJSON Emitido |
|---|---|---|---|
| **1. Cold-Start parcial** (`markPrice` sin `fundingRate` / `nextFundingTime`) | `st.funding_rate is None` o `st.next_funding_ms is None` | Cachea campos presentes sin emitir | Ninguno (`0` falsos settlements) |
| **2. Cold-Start completo** (`+0.00010`, `T0`, `mark=100.00`) | `prev_next_ms is None` -> `rollover = False` | Fija `funding_rate=+0.00010`, `next_funding_ms=T0` | `is_settlement=False`, `funding_rate=0.00010`, `next_funding_ns=T0*1e6` |
| **3. Delta parcial intermedio** (solo `markPrice` o `fundingRate=""`) | `incoming_fr is None`, `incoming_nft_ms is None` | Preserva `st.funding_rate` y `st.next_funding_ms` | Solo si `mark_changed and throttled_ok` (`is_settlement=False`) |
| **4. Rollover normal (`8h`/`4h`/`1h`)** (`incoming_nft_ms = T1 > T0`, `incoming_fr = -0.00025`) | `rollover = True` y `last_settled_next_ms != T0` | Emite primero con `prev_funding_rate=+0.00010`; avanza `next_funding_ms=T1`, `funding_rate=-0.00025`, `last_settled_next_ms=T0` | **`is_settlement=True`**, **`funding_rate=+0.00010`**, **`next_funding_ns=T0*1e6`** |
| **5. Tick siguiente en nuevo periodo** (`-0.00025`, `T1`) | `next_funding_changed` (`T1 != T0`) | Actualiza `last_emitted_*` al nuevo periodo | `is_settlement=False`, `funding_rate=-0.00025`, `next_funding_ns=T1*1e6` |
| **6. Frame duplicado (`T1`) o rezagado (`T0`)** | `incoming_nft_ms <= last_settled_next_ms` o `< st.next_funding_ms` | Ignorado por guard (`T0`) o `rollover=False` (`T1` duplicado) | Ninguno (`count(is_settlement=True) == 1`) |
| **7. Reconexión WS cruzando corte `T0 -> T1`** | `tickers` intacto tras `ConnectionError`; primer frame en nueva sesión trae `T1 > T0` | Dispara `rollover=True` exactamente una vez con `prev_funding_rate` cacheada pre-caída | **`is_settlement=True`** único con tasa pre-caída y `T0*1e6`; luego tick normal con nueva tasa |

---

## 3. Evidencia Determinista Cruda (Raw Proof)

### 3.1 Suite Offline `unittest` + Contrato E2E contra Binario Rust (`7/7` PASS)

```text
=== GATE 1: Rust & Out-of-Scope Isolation ===
GATE1_EXIT=0
=== GATE 2: Offline unittest (7 tests) ===
test_c02_final_summary_reads_portfolios_and_excludes_m3 (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_c02_final_summary_reads_portfolios_and_excludes_m3) ... ok
test_c02_final_summary_retrocompat_snapshots_key (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_c02_final_summary_retrocompat_snapshots_key) ... ok
test_c03_cold_start_establishes_baseline_without_settlement (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_c03_cold_start_establishes_baseline_without_settlement) ... ok
test_c03_idempotency_and_out_of_order_protection (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_c03_idempotency_and_out_of_order_protection) ... ok
test_c03_rollover_8h_4h_1h_preserves_outgoing_rate_and_partial_deltas (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_c03_rollover_8h_4h_1h_preserves_outgoing_rate_and_partial_deltas) ... ok
test_c03_ws_reconnect_across_funding_boundary_recovers_once (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_c03_ws_reconnect_across_funding_boundary_recovers_once) ... [feeder warn] bybit_linear disconnected: simulated socket drop before rollover
ok
test_e2e_feeder_ndjson_rollover_rust_binary_and_web_summary (scripts.tools.test_py_c02_c03_fixes.TestPyC02AndC03Fixes.test_e2e_feeder_ndjson_rollover_rust_binary_and_web_summary) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.599s

OK
GATE2_EXIT=0
```

#### Vectores Observados (`Entrada -> Salida Esperada -> Salida Real`) en Contrato E2E

NDJSON emitido por `live_feeder_bybit.handle_bybit_ticker` sobre la secuencia `t1 (+0.00010, T0=1700000000000)` -> `t2 (delta mark=100.01)` -> `t3 rollover (-0.00025, T1=T0+28800000)` -> `t4 (-0.00025, T1)`:

```text
EMITTED_FUNDING_TICKS:
  {"type":"FundingTick","recv_ns":2000000000,"exch_ns":2000000000,"symbol":"SOLUSDT","funding_rate":0.0001,"next_funding_ns":1700000000000000000,"mark_price_e8":10000000000,"is_settlement":false}
  {"type":"FundingTick","recv_ns":3000000000,"exch_ns":3000000000,"symbol":"SOLUSDT","funding_rate":0.0001,"next_funding_ns":1700000000000000000,"mark_price_e8":10000000000,"is_settlement":true}
  {"type":"FundingTick","recv_ns":3100000000,"exch_ns":3100000000,"symbol":"SOLUSDT","funding_rate":-0.00025,"next_funding_ns":1700028800000000000,"mark_price_e8":10000000000,"is_settlement":false}
RUST_RC=0 malformed=0 drift=0 bybit_funding=3
  M0Gen2Sv [Micro64] funding_e8=200000 fees_e8=1500000 net_e8=-1700000
  M0Gen2Sv [Control2000] funding_e8=6500000 fees_e8=48750000 net_e8=-55250000
```

- Con posición `Long` abierta en `SOLUSDT` @ `$100.00` (`0.2 SOL` en `Micro64` y `6.5 SOL` en `Control2000`), Rust debitó exactamente el funding positivo saliente `+0.00010` (`200_000 E8` y `6_500_000 E8`), con `malformed_lines == 0` y `global_max_abs_drift_e8 == 0`, y `web.PilotStateStore.snapshot()` devolvió `FINAL_SUMMARY` con `6` portafolios (`M0..M2`).

### 3.2 Compuertas 3–6 (`py_compile`, Telegram, `cargo test`, Paridad Golden SHA-256, Encoding & Higiene)

| Compuerta | Comando / Verificación | Exit | Salida Cruda Verificada |
|---|---|---:|---|
| **Gate 1 (Rust Isolation)** | `git diff -- src/ Cargo.toml tests/ scripts/vortex_paper_ablation_telegram.py scripts/run_pilot_15m.ps1 .gitignore` | `0` | Vacío (`0` bytes modificados fuera de `web.py`, `live_feeder_bybit.py`, `scripts/tools/`, `DOCS/`) |
| **Gate 2 (`unittest`)** | `python -B -m unittest scripts/tools/test_py_c02_c03_fixes.py -v` | `0` | `Ran 7 tests in 0.599s` — `OK` |
| **Gate 3 (`py_compile`)** | `python -B -m py_compile` (con `PYTHONPYCACHEPREFIX` temporal) | `0` | `GATE3_PY_COMPILE_EXIT=0`, `SCRIPTS_PYCACHE=False`, `TOOLS_PYCACHE=False` |
| **Gate 4 (Telegram)** | `python -B scripts/vortex_paper_ablation_telegram.py --self-test` | `0` | `SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.` |
| **Gate 5A (`cargo test`)** | `cargo test --all-targets` | `0` | `32 passed, 0 failed` (`11` + `6` + `12` + `3`) |
| **Gate 5B (Golden SHA-256)** | `paper-live-ablation` sobre `golden_v12_tape.ndjson` (`AFEDF181...`) | `0` | `summary.json equal=True` (`915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D`), `pulses.jsonl equal=True` (`A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A`), `trades.jsonl equal=True` (`A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6`), `global_max_abs_drift_e8=0` |
| **Gate 6 (Encoding, AST & Higiene)** | Auditoría Python stdin + post-doc check | `0` | `AUDITED_FILES=52 ENC_VIOLATIONS=[]` (`53/53` post-reporte), `SCRIPT_COMPANION_HITS=[]`, `DATA_LOCAL_ITEMS=0`, `SCRIPTS_PYCACHE_DIRS=[]`, `zero_ref=[]` en AST de `live_feeder_bybit.py` y `vortex_paper_ablation_web.py` |

---

## 4. Estado del Inventario (C) y Handoff

| ID | Residuo (Resumen) | Estado Pre-0B | Ubicación / Siguiente Paso |
|---|---|---|---|
| **C01** | Base `0.35` en `is_imbalance_penalty_veto` (`common_layers.rs:L27`) | **OPEN / UNTOUCHED** | Diferido a Prompt 1 / 2 |
| **C02** | Clave `"snapshots"` vs `"portfolios"` en `FINAL_SUMMARY` (`web.py:L453`) | **CLOSED (Pre-0B)** | Verificado con `"portfolios"` y retrocompat `"snapshots"` en `test_py_c02_c03_fixes.py` |
| **C03** | Rollover de `fundingRate` / `nextFundingTime` y reconexión WS (`live_feeder_bybit.py:L675-L806`) | **CLOSED (Pre-0B)** | Verificado offline + contrato E2E Rust (`malformed=0`, `drift=0`) |
| **C04** | `CLIP_NUM`/`CLIP_DEN` sin callers y `CapitalTier` rígido (`ablation_types.rs`) | **OPEN / UNTOUCHED** | Diferido a Prompt 0 / 1 (`--tiers`) |
| **C05** | `tranche_collapse_count` y `tranche_idx: u8` heredados de V1.0 | **OPEN / UNTOUCHED** | Diferido a Prompt 0 / 1 |
| **C06** | Flags `uses_green_opt` / `uses_sprt_exit` en `ArmSpec` (`arms/mod.rs`) | **OPEN / UNTOUCHED** | Diferido a Prompt 1 |
| **C07** | Re-export shim `ablation_exits.rs` | **OPEN / UNTOUCHED** | Diferido a Prompt 1 |
| **C08** | Helpers `latest_mid_e8` / wrappers / `btc_oracle` en `ablation_signals.rs` | **OPEN / UNTOUCHED** | Diferido a Prompt 1 |
| **C09** | Universo fijo de `12` pares (`OPERABLE_SYMBOLS`) | **OPEN / UNTOUCHED** | Diferido a Prompt 3 (`M4` 18 pares) |
| **C10** | Identificadores `green_tp` / `gtp` en `ablation_policy.rs` / `ablation_telemetry.rs` | **OPEN / UNTOUCHED** | Diferido a Prompt 1 / 3 |
| **C11** | Constantes y filtros V1.2 cableados (`M_CUM_REF=311`, `web.py` M3 oculto) | **OPEN / UNTOUCHED** | Diferido a Prompts 0–4 |
| **C12** | Defaults y filtro `Micro64` en `vortex_paper_ablation_telegram.py` | **OPEN / UNTOUCHED** | Diferido a Prompts 1–4 |
| **C13** | `LiveNdjsonReader::{lines_read, events_parsed}` y `SymbolMask::from_raw` sin callers | **OPEN / UNTOUCHED** | Diferido a Prompt 0 / 1 |
| **C14** | Umbrales literales inline en `common_layers.rs` y fallback `sigma=15.0` duplicado | **OPEN / UNTOUCHED** | Diferido a Prompt 1 |

Con **C02** y **C03** cerrados y verificados contra el binario Rust intacto, `chore/v13-clean-foundation` queda lista para recibir `data_local/pilot72h_*` e iniciar **Prompt 0** tras el cierre de la corrida de 72h en `sniper-tokio`.
