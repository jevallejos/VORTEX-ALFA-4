# Informe Técnico Forense — Prompt Pre-0: Auditoría de Grafo de Llamadas, Certificación de Higiene y Paridad SHA-256 (`chore/v13-clean-foundation`)

> **Veredicto Ejecutivo**: `PASS — ZERO HISTORICAL TRACK CONTAMINATION | STERILE v2.0-clean-core PRESERVED (USER-APPROVED) | BIT-EXACT SHA-256 PARITY (GLOBAL_MAX_ABS_DRIFT_E8 == 0) | 6/6 BLOCKING GATES GREEN` | **Rama**: `chore/v13-clean-foundation` (base `f830636`) | **Cláusula de Escape (Plan B)**: `NO ACTIVADA (0.0% acoplamiento histórico)` | **Ejecución**: `100% local en Windows (0 SSH / 0 toque remoto)`

---

## 1. Veredicto Ejecutivo & Inventario Antes/Después

### 1.1 Diagnóstico Estructural Pre-Purga y Decisión Aprobada

El trazado estático completo del grafo de llamadas desde [`src/main.rs`](../src/main.rs) e inventario de repositorio sobre `chore/v13-clean-foundation` (`f830636`) demostró dos hechos verificables en disco e historial Git:

1. **Contaminación histórica de Tracks 1–17 ya purgada en `a3735ad` (`v2.0-clean-core`)**: Los subcomandos CLI legacy (`scan-micro`, `scan-mm`), módulos `falsifier_*.rs` (`macro`, `meso`, `micro`, `mm`, `xs`, `carry_uta`, `xvenue_carry`), códecs/lectores cerrados (`binary_codec.rs`, `csv_candle_reader.rs`, `tape_reader.rs`, `vkl1_reader.rs`), `15` scripts históricos (`fetch_*`, `audit_*`, `run_track*`), `6` suites de tests obsoletas y `9` reportes históricos fueron eliminados íntegramente en el commit [`a3735ad`](../DOCS/INDEX.md) (`79 files changed, 912 insertions(+), 29098 deletions(-)`). En `f830636` existen **`0`** coincidencias de estos artefactos en `src/`, `tests/` y `scripts/`.
2. **Separación limpia de dos capas en `src/` (`34` archivos) + preservación aprobada de `v2.0-clean-core`**:
   - **`28` archivos** forman el árbol vivo completo de `paper-live-ablation`, respaldado por `2` suites de tests ([`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) y [`tests/v13_foundation_isolation_tests.rs`](../tests/v13_foundation_isolation_tests.rs)) y los `5` archivos activos de `scripts/` (`0` funciones/métodos de nivel superior sin uso en AST).
   - **`6` archivos** pertenecen al chasis estéril SSOT `v2.0-clean-core` (Ley 1, jueces estadísticos League A + League B y puertos/ledger base: [`stats.rs`](../src/domain/stats.rs), [`normal_dist.rs`](../src/domain/normal_dist.rs), [`portfolio_metrics.rs`](../src/domain/portfolio_metrics.rs), [`volatility.rs`](../src/domain/volatility.rs), [`ledger.rs`](../src/domain/ledger.rs), [`ports.rs`](../src/domain/ports.rs)), más el subcomando `chassis-info` en [`cli.rs`](../src/interfaces/cli.rs) y sus `2` suites ([`tests/adversarial_math_tests.rs`](../tests/adversarial_math_tests.rs), [`tests/edge_cases_and_drift_tests.rs`](../tests/edge_cases_and_drift_tests.rs)).
   - **Decisión explícita del usuario (Opción 1 — Preservación del Chasis Estéril)**: Conservar íntegros los `6` módulos `v2.0-clean-core`, `chassis-info` y sus `2` suites de test. En consecuencia, Prompt Pre-0 ejecuta **`0` eliminaciones de archivos**, **`0` cambios de comportamiento** en Rust/Python/PowerShell, documenta el inventario pasivo completo de residuos semánticos **(Categoría C)** para Prompts 0–4B, actualiza [`scripts/tools/README.md`](../scripts/tools/README.md) con el inventario verificado y certifica las `6/6` compuertas bloqueantes con paridad SHA-256 bit-a-bit.

### 1.2 Inventario Cuantitativo Antes/Después por Capa

| Capa / Ámbito | Archivos Antes (`f830636`) | Líneas Antes | Archivos Eliminados | Archivos Después | Líneas Después | Estado / Observación |
|---|---:|---:|---:|---:|---:|---|
| **Domain — Ablation Live Path & Shared SSOT** | 14 | 1,918 | 0 | 14 | 1,918 | Intacto (`0` bytes modificados) |
| **Domain — Sterile `v2.0-clean-core` (Ley 1 SSOT)** | 6 | 1,080 | 0 | 6 | 1,080 | Preservado íntegro por decisión aprobada |
| **Application (`ablation_*`, `mod.rs`)** | 7 | 1,760 | 0 | 7 | 1,760 | Intacto (`0` bytes modificados) |
| **Infrastructure (`live_ndjson_reader.rs`, `mod.rs`)** | 2 | 83 | 0 | 2 | 83 | Intacto (`0` bytes modificados) |
| **Interfaces & Crate Root (`lib.rs`, `main.rs`, `cli*`)** | 5 | 379 | 0 | 5 | 379 | Intacto (`0` bytes modificados) |
| **Subtotal Rust `src/**/*.rs`** | **34** | **5,220** | **0** | **34** | **5,220** | Max archivo `348 <= 350` líneas |
| **Integration Tests (`tests/*.rs`)** | **4** | **2,797** | **0** | **4** | **2,797** | `32/32` tests PASS |
| **Scripts (`scripts/*`)** | **5** | **3,290** | **0** | **5** | **3,302** | Solo actualizado [`scripts/tools/README.md`](../scripts/tools/README.md) (`+12` líneas) |
| **Workspace Runtime (`data_local/`, `__pycache__/`)** | 0 | — | 0 | 0 | — | `data_local/` vacío (`0` ítems), `scripts/__pycache__/` inexistente |

#### Desglose Exacto Archivo por Archivo

| Archivo | Capa | Líneas Antes | Líneas Después | Acción Pre-0 |
|---|---|---:|---:|---|
| [`src/domain/mod.rs`](../src/domain/mod.rs) | Domain (Shared) | 11 | 11 | `KEEP_LIVE` |
| [`src/domain/error.rs`](../src/domain/error.rs) | Domain (Shared) | 45 | 45 | `KEEP_LIVE` |
| [`src/domain/fees.rs`](../src/domain/fees.rs) | Domain (Shared) | 179 | 179 | `KEEP_LIVE` |
| [`src/domain/types.rs`](../src/domain/types.rs) | Domain (Shared) | 331 | 331 | `KEEP_LIVE` |
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | Domain (Arms) | 189 | 189 | `KEEP_LIVE` |
| [`src/domain/arms/common_layers.rs`](../src/domain/arms/common_layers.rs) | Domain (Arms) | 109 | 109 | `KEEP_LIVE` |
| [`src/domain/arms/m0_gen2_sv.rs`](../src/domain/arms/m0_gen2_sv.rs) | Domain (Arms) | 65 | 65 | `KEEP_LIVE` |
| [`src/domain/arms/m1_anti_loss_sv.rs`](../src/domain/arms/m1_anti_loss_sv.rs) | Domain (Arms) | 67 | 67 | `KEEP_LIVE` |
| [`src/domain/arms/m2_green_opt_sv.rs`](../src/domain/arms/m2_green_opt_sv.rs) | Domain (Arms) | 144 | 144 | `KEEP_LIVE` |
| [`src/domain/arms/m3_sprt_bounded.rs`](../src/domain/arms/m3_sprt_bounded.rs) | Domain (Arms) | 167 | 167 | `KEEP_LIVE` |
| [`src/domain/signals/mod.rs`](../src/domain/signals/mod.rs) | Domain (Signals) | 3 | 3 | `KEEP_LIVE` |
| [`src/domain/signals/ablation_exits.rs`](../src/domain/signals/ablation_exits.rs) | Domain (Signals) | 13 | 13 | `KEEP_LIVE` |
| [`src/domain/signals/ablation_signals.rs`](../src/domain/signals/ablation_signals.rs) | Domain (Signals) | 318 | 318 | `KEEP_LIVE` |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Domain (Signals) | 277 | 277 | `KEEP_LIVE` |
| [`src/domain/ledger.rs`](../src/domain/ledger.rs) | Domain (Sterile Core) | 113 | 113 | `KEEP_STERILE_CORE` |
| [`src/domain/normal_dist.rs`](../src/domain/normal_dist.rs) | Domain (Sterile Core) | 217 | 217 | `KEEP_STERILE_CORE` |
| [`src/domain/portfolio_metrics.rs`](../src/domain/portfolio_metrics.rs) | Domain (Sterile Core) | 247 | 247 | `KEEP_STERILE_CORE` |
| [`src/domain/ports.rs`](../src/domain/ports.rs) | Domain (Sterile Core) | 18 | 18 | `KEEP_STERILE_CORE` |
| [`src/domain/stats.rs`](../src/domain/stats.rs) | Domain (Sterile Core) | 348 | 348 | `KEEP_STERILE_CORE` |
| [`src/domain/volatility.rs`](../src/domain/volatility.rs) | Domain (Sterile Core) | 137 | 137 | `KEEP_STERILE_CORE` |
| [`src/application/mod.rs`](../src/application/mod.rs) | Application | 6 | 6 | `KEEP_LIVE` |
| [`src/application/ablation_fifo.rs`](../src/application/ablation_fifo.rs) | Application | 329 | 329 | `KEEP_LIVE` |
| [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) | Application | 340 | 340 | `KEEP_LIVE` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Application | 237 | 237 | `KEEP_LIVE` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Application | 330 | 330 | `KEEP_LIVE` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Application | 311 | 311 | `KEEP_LIVE` |
| [`src/application/ablation_telemetry.rs`](../src/application/ablation_telemetry.rs) | Application | 207 | 207 | `KEEP_LIVE` |
| [`src/infrastructure/mod.rs`](../src/infrastructure/mod.rs) | Infrastructure | 1 | 1 | `KEEP_LIVE` |
| [`src/infrastructure/live_ndjson_reader.rs`](../src/infrastructure/live_ndjson_reader.rs) | Infrastructure | 82 | 82 | `KEEP_LIVE` |
| [`src/lib.rs`](../src/lib.rs) | Crate Root | 7 | 7 | `KEEP_LIVE` |
| [`src/main.rs`](../src/main.rs) | Crate Root | 17 | 17 | `KEEP_LIVE` |
| [`src/interfaces/mod.rs`](../src/interfaces/mod.rs) | Interfaces | 2 | 2 | `KEEP_LIVE` |
| [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) | Interfaces | 135 | 135 | `KEEP_LIVE` (`+chassis-info`) |
| [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) | Interfaces | 218 | 218 | `KEEP_LIVE` |
| [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | Tests (Ablation) | 1,491 | 1,491 | `KEEP_LIVE` (`12` tests) |
| [`tests/v13_foundation_isolation_tests.rs`](../tests/v13_foundation_isolation_tests.rs) | Tests (V1.3) | 516 | 516 | `KEEP_LIVE` (`3` tests) |
| [`tests/adversarial_math_tests.rs`](../tests/adversarial_math_tests.rs) | Tests (Sterile Core) | 396 | 396 | `KEEP_STERILE_CORE` (`11` tests) |
| [`tests/edge_cases_and_drift_tests.rs`](../tests/edge_cases_and_drift_tests.rs) | Tests (Sterile Core) | 394 | 394 | `KEEP_STERILE_CORE` (`6` tests) |
| [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) | Scripts (Feeder) | 1,179 | 1,179 | `KEEP_LIVE` (`46` defs, `0` sin uso) |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | Scripts (Web `:8793`) | 1,491 | 1,491 | `KEEP_LIVE` (`22` defs, `0` sin uso) |
| [`scripts/vortex_paper_ablation_telegram.py`](../scripts/vortex_paper_ablation_telegram.py) | Scripts (Telegram) | 562 | 562 | `KEEP_LIVE` (`25` defs, `0` sin uso) |
| [`scripts/run_pilot_15m.ps1`](../scripts/run_pilot_15m.ps1) | Scripts (Pilot) | 52 | 52 | `KEEP_LIVE` |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | Scripts (Docs/Tools) | 6 | 18 | `UPDATED` (inventario Pre-0) |

---

## 2. Auditoría del Grafo de Llamadas & Inventario Pasivo de Residuos Semánticos

### 2.1 Mapa de Alcanzabilidad (`Subcomando / Módulo -> Categoría -> Evidencia -> Estado`)

Leyenda de clasificación:
- **(A1) Árbol Vivo `paper-live-ablation`**: Alcanzado directamente en tiempo de ejecución desde `src/main.rs` -> `run_cli` -> `"paper-live-ablation"`, o infraestructura operativa activa V1.2/V1.3.
- **(A2) Chasis Estéril `v2.0-clean-core`**: Núcleo matemático/estadístico SSOT en `main` (`stats`, `normal_dist`, `portfolio_metrics`, `volatility`, `ledger`, `ports`, `chassis-info` y sus tests), preservado íntegro por Ley 1 y decisión aprobada.
- **(B) Código Muerto / Tracks Históricos**: Subcomandos o módulos inalcanzables de Tracks 1–17 (`0` remanentes en `f830636`; purgados en `a3735ad`).

| Subcomando / Módulo | Categoría | Evidencia `file:line` | Estado |
|---|---|---|---|
| CLI `"paper-live-ablation"` | **(A1)** | [`src/main.rs:L7`](../src/main.rs#L7) -> [`src/interfaces/cli.rs:L82-L84`](../src/interfaces/cli.rs#L82-L84) -> [`src/interfaces/cli_paper_live.rs:L122`](../src/interfaces/cli_paper_live.rs#L122) | **VIVO** |
| CLI `"chassis-info"` | **(A2)** | [`src/interfaces/cli.rs:L81`](../src/interfaces/cli.rs#L81), [`L103-L122`](../src/interfaces/cli.rs#L103-L122) -> [`src/domain/stats.rs:L131`](../src/domain/stats.rs#L131) | **CHASIS ESTÉRIL PRESERVADO** |
| CLI `"-h" \| "--help" \| "help"` | **(A1)** | [`src/interfaces/cli.rs:L85`](../src/interfaces/cli.rs#L85), [`L93-L101`](../src/interfaces/cli.rs#L93-L101) | **VIVO** |
| CLI legado (`scan-micro`, `scan-mm`, `cli_carry_uta`, `cli_macro`, `cli_mm`, `cli_xvenue_carry`) | **(B)** | `LEGACY_SRC_HITS=[]` en `f830636`; eliminado en commit `a3735ad` | **PURGADO EN `a3735ad`** |
| `LiveNdjsonReader` + `infrastructure/mod.rs` | **(A1)** | [`src/interfaces/cli_paper_live.rs:L11,L127,L145,L167`](../src/interfaces/cli_paper_live.rs#L11) -> [`src/infrastructure/live_ndjson_reader.rs:L8-L66`](../src/infrastructure/live_ndjson_reader.rs#L8-L66) | **VIVO** |
| `AblationRunner` (`ablation_runner.rs`) | **(A1)** | [`src/interfaces/cli_paper_live.rs:L141,L152,L167`](../src/interfaces/cli_paper_live.rs#L141) -> [`src/application/ablation_runner.rs:L19-L310`](../src/application/ablation_runner.rs#L19-L310) | **VIVO** |
| `ArmRuntime` (`ablation_policy.rs`) | **(A1)** | [`src/application/ablation_runner.rs:L45,L138,L236-L249`](../src/application/ablation_runner.rs#L45) -> [`src/application/ablation_policy.rs:L23-L271`](../src/application/ablation_policy.rs#L23-L271) | **VIVO** |
| `FifoDualClockEngine` (`ablation_fifo.rs`) | **(A1)** | [`src/application/ablation_policy.rs:L26,L39`](../src/application/ablation_policy.rs#L26) -> [`src/application/ablation_fifo.rs:L130-L329`](../src/application/ablation_fifo.rs#L130-L329) | **VIVO** |
| `PortfolioLedger` (`ablation_ledger.rs`) | **(A1)** | [`src/application/ablation_policy.rs:L25,L38`](../src/application/ablation_policy.rs#L25) -> [`src/application/ablation_ledger.rs:L34-L340`](../src/application/ablation_ledger.rs#L34-L340) | **VIVO** |
| `ablation_metrics.rs` (`AblationPulse`, `AblationSummary`, `build_arm_snapshot`, `diff_pair`) | **(A1)** | [`src/application/ablation_runner.rs:L3-L6,L151,L278,L290`](../src/application/ablation_runner.rs#L3-L6) -> [`src/application/ablation_metrics.rs:L17-L237`](../src/application/ablation_metrics.rs#L17-L237) | **VIVO** |
| `ablation_telemetry.rs` (`OpenPositionView`, `ClosedTradeRecord`, `build_open_positions`, `build_ledger_close`) | **(A1)** | [`src/application/ablation_runner.rs:L8-L9,L160`](../src/application/ablation_runner.rs#L8-L9), [`ablation_ledger.rs:L5,L158`](../src/application/ablation_ledger.rs#L5) | **VIVO** |
| `domain/arms/*` (`mod.rs`, `common_layers`, `m0`, `m1`, `m2`, `m3`) | **(A1)** | [`src/application/ablation_runner.rs:L10,L41`](../src/application/ablation_runner.rs#L10) -> [`src/domain/arms/mod.rs:L113-L179`](../src/domain/arms/mod.rs#L113-L179) | **VIVO** |
| `domain/signals/*` (`ablation_types`, `ablation_signals`, `ablation_exits`) | **(A1)** | [`src/application/ablation_runner.rs:L12-L15`](../src/application/ablation_runner.rs#L12-L15), [`src/domain/arms/*`](../src/domain/arms/mod.rs) | **VIVO** |
| `domain/{error,fees,types}.rs` | **(A1)** | `DomainError`, `FeeSchedule::bybit_vip0`, `leg_fee_e8`, `NotionalE8`, `PriceE8`, `QtyE8`, `Side`, `SCALE_E8`, `BPS_PER_UNIT` usados en `cli_paper_live`, `ablation_ledger`, `ablation_signals`, `ablation_types` | **VIVO** |
| `domain/{stats,normal_dist,portfolio_metrics,volatility,ledger,ports}.rs` | **(A2)** | `t_crit_holm` llamado por `cli.rs:L25`; `ReportSink` por `cli.rs:L50`; resto cubierto en `adversarial_math_tests.rs` y `edge_cases_and_drift_tests.rs` | **CHASIS ESTÉRIL PRESERVADO** |
| `falsifier_*`, códecs (`binary_codec`, `csv_candle_reader`, `tape_reader`, `vkl1_reader`), señales legacy | **(B)** | `LEGACY_SRC_HITS=[]` en `f830636`; eliminados en commit `a3735ad` | **PURGADO EN `a3735ad`** |
| `tests/{paper_live_ablation_tests,v13_foundation_isolation_tests}.rs` | **(A1)** | `12` + `3` = `15` tests ejecutados en `cargo test --all-targets` | **VIVO** |
| `tests/{adversarial_math_tests,edge_cases_and_drift_tests}.rs` | **(A2)** | `11` + `6` = `17` tests ejecutados en `cargo test --all-targets` | **CHASIS ESTÉRIL PRESERVADO** |
| `scripts/{live_feeder_bybit,vortex_paper_ablation_web,vortex_paper_ablation_telegram}.py`, `run_pilot_15m.ps1`, `tools/README.md` | **(A1)** | AST Python `0` defs/métodos sin uso; `0` hits `companions`/`vortex-m2b`/`vortex-macro`; `py_compile` + `--self-test` OK | **VIVO** |
| Scripts Tracks 1–7 (`fetch_*`, `audit_*`, `run_track*_sweep.ps1`) | **(B)** | `0` archivos huérfanos en `scripts/` bajo `f830636`; eliminados en `a3735ad` | **PURGADO EN `a3735ad`** |

### 2.2 Inventario Pasivo de Residuos Semánticos en Código Vivo — Categoría (C) (NO EDITAR)

Los siguientes `14` residuos semánticos residen dentro de código vivo **(A1)** sin alterar la paridad bit-a-bit actual de V1.2/V1.3 y quedan inventariados pasivamente para su tratamiento en Prompts 0–4B:

| ID | Residuo | Evidencia `file:line` | Impacto Esperado | Diferido a |
|---|---|---|---|---|
| **C01** | Base `BASE_3F_THRESHOLD = 0.35` en `is_imbalance_penalty_veto` (`let req = BASE_3F_THRESHOLD * (1.0 + 0.25 * ((ic.abs() - 2) as f64));`) | [`src/domain/arms/common_layers.rs:L22-L30`](../src/domain/arms/common_layers.rs#L22-L30) (`L27`), [`src/domain/signals/ablation_signals.rs:L8`](../src/domain/signals/ablation_signals.rs#L8) | Para `\|ic\| = 3`, `req = 0.4375 < GREEN_OPT_MIN_SCORE_3F (0.48)` ([`m2_green_opt_sv.rs:L9`](../src/domain/arms/m2_green_opt_sv.rs#L9)), dejando inactivo el filtro convexo en M2 a `\|ic\| = 3` | Prompt 1 / 2 (preservar M2 V1.2 congelado) |
| **C02** | Clave `summary.get("snapshots")` en modo `FINAL_SUMMARY` vs campo serializado `portfolios` en `AblationSummary` | [`scripts/vortex_paper_ablation_web.py:L453`](../scripts/vortex_paper_ablation_web.py#L453) vs [`src/application/ablation_metrics.rs:L141`](../src/application/ablation_metrics.rs#L141) | En `FINAL_SUMMARY`, `/api/status` devuelve `portfolios: []` al no encontrar `"snapshots"` en `summary.json` | Prompt 0 |
| **C03** | Emparejamiento de `funding_rate` tras `rollover` de `nextFundingTime` en `handle_bybit_ticker` vs `is_settlement` en runner | [`scripts/live_feeder_bybit.py:L688-L738`](../scripts/live_feeder_bybit.py#L688-L738) (`L697-L698`, `L736`), [`src/application/ablation_runner.rs:L220-L232`](../src/application/ablation_runner.rs#L220-L232) | En rollover de 8h/4h puede emitirse el `fundingRate` del nuevo periodo en el tick de settlement o perderse el settlement tras reconexión WS | Prompt 0 / 1 |
| **C04** | Constantes `CLIP_NUM = 21`, `CLIP_DEN = 64` sin callers en `src/` y `CapitalTier` rígido a `Micro64` / `Control2000` | [`src/domain/signals/ablation_types.rs:L24-L25`](../src/domain/signals/ablation_types.rs#L24-L25), [`L57-L72`](../src/domain/signals/ablation_types.rs#L57-L72) | Impide parametrizar capitales arbitrarios vía `--tiers` sin reemplazar el `enum` fijo | Prompt 0 / 1 |
| **C05** | Campo heredado siempre en cero `tranche_collapse_count` y `tranche_idx: u8` de la arquitectura multi-tramo V1.0 | [`src/application/ablation_ledger.rs:L53,L106`](../src/application/ablation_ledger.rs#L53), [`ablation_types.rs:L267`](../src/domain/signals/ablation_types.rs#L267), [`ablation_metrics.rs:L201`](../src/application/ablation_metrics.rs#L201), [`ablation_fifo.rs:L13,L68`](../src/application/ablation_fifo.rs#L13), [`ablation_policy.rs:L103,L116,L160,L164,L178,L192`](../src/application/ablation_policy.rs#L103) | Ruido de esquema JSONL/FIFO (`0` collapses, `tranche_idx` `0`/`2` sin múltiples tramos) | Prompt 0 / 1 |
| **C06** | Flags booleanos heredados en `ArmSpec`: `uses_green_opt` (`0` lectores en `src/`/`tests/`) y `uses_sprt_exit` (`1` lector en test) | [`src/domain/arms/mod.rs:L107-L109`](../src/domain/arms/mod.rs#L107-L109), [`tests/paper_live_ablation_tests.rs:L1423`](../tests/paper_live_ablation_tests.rs#L1423) | Redundante frente a `ExitMode` y `ArmPolicy::tp_placement_mode()` | Prompt 1 |
| **C07** | Shim de re-exportaciones `ablation_exits.rs` mantenido para compatibilidad hacia atrás | [`src/domain/signals/ablation_exits.rs:L1-L13`](../src/domain/signals/ablation_exits.rs#L1-L13) | Indirección hacia `crate::domain::arms::*` usada por `ablation_fifo`, `ablation_ledger`, `ablation_policy` y tests | Prompt 1 |
| **C08** | Helpers de `SignalEngine` / `SymbolMicroState` con `0` callers en `src/`: `latest_mid_e8`, wrappers `is_imbalance_penalty_veto`/`check_anti_loss_entry`, `btc_oracle` | [`src/domain/signals/ablation_signals.rs:L202-L205`](../src/domain/signals/ablation_signals.rs#L202-L205), [`L300-L311`](../src/domain/signals/ablation_signals.rs#L300-L311), [`L315-L317`](../src/domain/signals/ablation_signals.rs#L315-L317) | Duplicación de superficie pública (wrappers usados solo por `paper_live_ablation_tests.rs`) | Prompt 1 |
| **C09** | Universo fijo de `12` pares en `OPERABLE_SYMBOLS` / `operable_symbol_index` y en el feeder Python | [`src/domain/signals/ablation_types.rs:L5-L18,L28-L30`](../src/domain/signals/ablation_types.rs#L5-L18), [`scripts/live_feeder_bybit.py:L33-L46`](../scripts/live_feeder_bybit.py#L33-L46) | Bloquea el universo de `18` pares para `M4` hasta ampliar tabla y feeder manteniendo `SymbolMask::ALL_12` en `M0..M3` | Prompt 3 |
| **C10** | Nombre específico de brazo `green_tp` / `gtp` en `ArmRuntime` y `build_open_positions` | [`src/application/ablation_policy.rs:L30`](../src/application/ablation_policy.rs#L30), [`src/application/ablation_telemetry.rs:L173`](../src/application/ablation_telemetry.rs#L173) | Aunque la lógica usa `TpPlacementMode::UnifiedReplace`, el identificador acopla semánticamente a M2 | Prompt 1 / 3 |
| **C11** | Constantes y filtros V1.2 cableados: `M_CUM_REF = 311`, `"DIAGNOSTIC_ABLATION_ONLY"`, `ACTIVE_ARMS` sin `M3` y banner en `web.py` | [`src/application/ablation_runner.rs:L17,L292-L293`](../src/application/ablation_runner.rs#L17), [`scripts/vortex_paper_ablation_web.py:L19-L22,L358,L395,L512-L514`](../scripts/vortex_paper_ablation_web.py#L19-L22) | Ocultará el futuro reemplazo de `M3` y subreportará `m_cum_ref` hasta actualizar UI y runner | Prompts 0–4 |
| **C12** | Lista por defecto `DEFAULT_ARMS`, tag V1.2 y filtro exclusivo `Micro64` en `format_heartbeat_message` del notificador Telegram | [`scripts/vortex_paper_ablation_telegram.py:L22-L24,L204-L215`](../scripts/vortex_paper_ablation_telegram.py#L22-L24) | No soportará `--tiers` arbitrarios ni futuros brazos (`M4`) sin actualizar normalización y filtro de heartbeat | Prompts 1–4 |
| **C13** | Métodos públicos sin callers en `src/`: `LiveNdjsonReader::lines_read`, `events_parsed` y `SymbolMask::from_raw` | [`src/infrastructure/live_ndjson_reader.rs:L69-L76`](../src/infrastructure/live_ndjson_reader.rs#L69-L76), [`src/domain/arms/mod.rs:L37-L39`](../src/domain/arms/mod.rs#L37-L39) | Telemetría/constructores auxiliares sin uso actual en binario ni tests | Prompt 0 / 1 |
| **C14** | Umbrales literales inline en `check_anti_loss_layers` (`-2.5`, `-0.25`, `-10.0`, `-0.70`) y fallback duplicado `sigma = 15.0` bps | [`src/domain/arms/common_layers.rs:L67-L70`](../src/domain/arms/common_layers.rs#L67-L70), [`ablation_runner.rs:L193`](../src/application/ablation_runner.rs#L193), [`ablation_telemetry.rs:L184`](../src/application/ablation_telemetry.rs#L184), [`m3_sprt_bounded.rs:L70`](../src/domain/arms/m3_sprt_bounded.rs#L70) | Dispersión de constantes de calibración entre dominio y aplicación durante calentamiento `< 2s` | Prompt 1 |

---

## 3. Evaluación de Cláusula de Escape (Plan B) y Cumplimiento de 4 Leyes D

### 3.1 Veredicto Explícito de Cláusula de Escape (Plan B)

- **Umbral de activación**: Acoplamiento irrecuperable `> 50%` de módulos de tracks históricos enredados con `paper-live-ablation`.
- **Medición observada en `f830636`**: **`0` de `34` archivos en `src/` (`0.0%`)** presentan acoplamiento con Tracks 1–17, subcomandos legacy (`scan-micro`, `scan-mm`), `falsifier_*` ni códecs cerrados (`LEGACY_SRC_HITS=[]`). Las `2` subcapas existentes (`28` archivos vivos de `paper-live-ablation` + `6` archivos estériles SSOT `v2.0-clean-core`) son estrictamente ortogonales y compilables sin reescrituras ni trasplante de chasis.
- **Decisión**: **Plan B NO ACTIVADO.** El chasis `VORTEX-ALFA-3` está libre de contaminación histórica.

### 3.2 Auditoría Estática de las 4 Leyes D & Encoding

| Ley / Regla | Requisito Estricto | Medición Verificada en Disco | Resultado |
|---|---|---|---|
| **Ley 1 — SSOT** | Núcleo canónico `v2.0-clean-core` sin duplicación ni alteración matemática | `0` bytes modificados en `src/` y `tests/`; `git diff -- src/ Cargo.toml tests/` vacío | **PASS** |
| **Ley 2 — `Cargo.toml`** | `<= 3` dependencias, `0` dev-dependencies, `0` features/crates huérfanos | `['thiserror', 'serde', 'serde_json']` (`3` deps), `CARGO_DEV_DEPS=False` | **PASS** |
| **Ley 3 — Tamaño** | Todo `src/**/*.rs <= 350` líneas (`cli.rs <= 180`, `volatility.rs <= 250`, `portfolio_metrics.rs <= 250`) | `TOTAL_SRC_FILES=34`, `MAX_SRC_FILE=src/domain/stats.rs (348 <= 350)`, `cli.rs=135`, `volatility.rs=137`, `portfolio_metrics.rs=247` | **PASS** |
| **Ley 4 — Seguridad & Encoding** | `0` `.unwrap()`/`.expect()`/`panic!()`/`todo!()`/`unimplemented!()`/`unsafe` en ruta caliente, `0` `#[allow(dead_code)]`, `100%` UTF-8 sin BOM + LF puro (`\n`) | `FORBIDDEN_TOKENS=[]`, `#[allow(dead_code)] = 0` (`SRC_ALLOW_ATTRS` solo `clippy::too_many_arguments`, `excessive_precision`, `approx_constant`), `ENC_VIOLATIONS=[]` (`50/50` en Gate 5 pre-reporte; `51/51` post-reporte incluyendo [`PHASE_V13_DEAD_CODE_PURGE_REPORT.md`](./PHASE_V13_DEAD_CODE_PURGE_REPORT.md)) | **PASS** |

---

## 4. Evidencia Determinista Cruda (Raw Proof)

### 4.1 Paridad Bit-a-Bit SHA-256 sobre `golden_v12_tape.ndjson`

- **Tape de entrada**: `golden_v12_tape.ndjson` (`20,113` bytes, `115` líneas, SHA-256 `AFEDF1816E83C1885B2451DC1148290E15CF2695BA18F5578ED4D6635AC04805`).
- **Comando exacto ejecutado (BEFORE y AFTER)**:
  ```powershell
  cargo run --quiet -- paper-live-ablation --input $tape --rtt-ms 4.0 --pulse-secs 30 --out-jsonl "$dir\pulses.jsonl" --summary-json "$dir\summary.json" --trades-jsonl "$dir\trades.jsonl"
  ```

| Artefacto | Bytes | `SHA256_BEFORE` (`f830636`) | `SHA256_AFTER` (Pre-0) | Paridad Byte-a-Byte |
|---|---:|---|---|---|
| `summary.json` | 12,198 | `915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D` | `915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D` | `equal=True` (`100%` idéntico) |
| `pulses.jsonl` | 75,493 | `A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A` | `A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A` | `equal=True` (`100%` idéntico) |
| `trades.jsonl` | 11,373 | `A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6` | `A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6` | `equal=True` (`100%` idéntico) |

**Salida cruda verificada de `paper-live-ablation` sobre `golden_v12_tape.ndjson` (AFTER)**:

```text
VORTEX-ALFA DIAGNOSTIC_ABLATION_ONLY | M_cum_ref=311 | rtt_ms=4.00 | events=113 | specs=13 | bybit(book=58,trade=18,fund=1) | binance(bbo=13,trade=10) | bad_lines=2 | pulses=8 | max_abs_drift_e8=0
  M0_GEN2_SV [Micro64]: wallet=$59.6343 | mtm=$59.6343 | net=$-4.3657 | trades=5 | wr=40.0% | liq=1 | q_abort=0 | vetoes=0 | drift_e8=0
  M0_GEN2_SV [Control2000]: wallet=$1864.4453 | mtm=$1864.4453 | net=$-135.5547 | trades=5 | wr=40.0% | liq=1 | q_abort=0 | vetoes=0 | drift_e8=0
  M1_ANTILOSS_SV [Micro64]: wallet=$63.8385 | mtm=$63.8385 | net=$-0.1615 | trades=4 | wr=50.0% | liq=0 | q_abort=1 | vetoes=12 | drift_e8=0
  M1_ANTILOSS_SV [Control2000]: wallet=$1995.3761 | mtm=$1995.3761 | net=$-4.6239 | trades=4 | wr=50.0% | liq=0 | q_abort=3 | vetoes=12 | drift_e8=0
  M2_GREEN_OPT_SV [Micro64]: wallet=$63.8515 | mtm=$63.8515 | net=$-0.1485 | trades=3 | wr=33.3% | liq=0 | q_abort=1 | vetoes=25 | drift_e8=0
  M2_GREEN_OPT_SV [Control2000]: wallet=$1995.9611 | mtm=$1995.9611 | net=$-4.0389 | trades=3 | wr=33.3% | liq=0 | q_abort=2 | vetoes=25 | drift_e8=0
  M3_ANTILOSS_SPRT_BOUNDED [Micro64]: wallet=$63.7316 | mtm=$63.7316 | net=$-0.2684 | trades=4 | wr=25.0% | liq=0 | q_abort=1 | vetoes=12 | drift_e8=0
  M3_ANTILOSS_SPRT_BOUNDED [Control2000]: wallet=$1992.2457 | mtm=$1992.2457 | net=$-7.7543 | trades=4 | wr=25.0% | liq=0 | q_abort=3 | vetoes=12 | drift_e8=0
GATE4_EXIT=0
```

Invariante JSON verificada directamente en `summary.json`: `global_max_abs_drift_e8=0`, `events_total=113`, `specs_loaded=13`, `malformed_lines=2`, `portfolios=8`.

### 4.2 Resultados Crudos de las 6 Compuertas Bloqueantes

| Compuerta | Comando Ejecutado | Exit Code | Salida Cruda Observada |
|---|---|---:|---|
| **Gate 1 (`fmt`)** | `cargo fmt --all -- --check` | `0` | Sin diferencias de formato (`GATE1_EXIT=0`) |
| **Gate 2 (`clippy`)** | `cargo clippy --all-targets -- -D warnings` | `0` | `0` warnings, `0` `#[allow(dead_code)]` (`GATE2_EXIT=0`) |
| **Gate 3 (`test`)** | `cargo test --all-targets` | `0` | `32 passed, 0 failed`: `0` lib + `0` bin + `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`) |
| **Gate 4 (`Golden`)** | `paper-live-ablation` BEFORE vs AFTER sobre `golden_v12_tape.ndjson` | `0` | `summary.json equal=True` (`915AE95D...`), `pulses.jsonl equal=True` (`A06F5944...`), `trades.jsonl equal=True` (`A6BCABEE...`), `global_max_abs_drift_e8=0` |
| **Gate 5 (`4 Leyes D + Encoding`)** | Auditoría Python stdin (`src/`, `tests/`, `scripts/`, `DOCS/`, raíz) | `0` | `TOTAL_SRC_FILES=34 (5220 L)`, `MAX_SRC_FILE=stats.rs (348 <= 350)`, `CARGO_DEPS=['thiserror', 'serde', 'serde_json'] (3)`, `FORBIDDEN_TOKENS=[]`, `AUDITED_FILES_COUNT=50 ENC_VIOLATIONS=[]` (y `51/51` post-escritura del reporte), `data_local_items=0`, `scripts_pycache_dirs=[]`, `LEGACY_SRC_HITS=[]` |
| **Gate 6 (`Python`)** | `python -B -m py_compile` (con `PYTHONPYCACHEPREFIX` temporal) + `vortex_paper_ablation_telegram.py --self-test` + escaneo `companions` | `0` | `PY_COMPILE_EXIT=0`, `SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.` (`TELEGRAM_SELF_TEST_EXIT=0`), `SCRIPT_COMPANION_HITS=[]`, `SCRIPTS_PYCACHE_EXISTS=False` |

---

## 5. Handoff al Siguiente Paso (Prompt 0)

El chasis `VORTEX-ALFA-3` en `chore/v13-clean-foundation` queda certificado en verde para iniciar **Prompt 0** en cuanto cierre la corrida de `72h` de `M3` en `sniper-tokio`:

1. **Espacio limpio verificado**: `data_local/` existe con `0` archivos (listo para recibir `data_local/pilot72h_*`), `scripts/tools/` está preparado y documentado para utilidades de auditoría ex-ante/forense, y `scripts/__pycache__/` no existe.
2. **Línea base congelada e intacta**: Paridad SHA-256 bit-a-bit demostrada sobre `golden_v12_tape.ndjson` (`GLOBAL_MAX_ABS_DRIFT_E8 == 0`), con los `6` módulos `v2.0-clean-core` y sus `17` tests intactos junto a los `15` tests de `paper-live-ablation` / V1.3.
3. **Backlog priorizado desde Categoría (C)**:
   - **Prompt 0**: Auditoría forense post-72h de `data_local/pilot72h_*` + corrección de `web.py:L453` (`summary.get("snapshots")` -> `portfolios`, **C02**), diseño de `--tiers` / Baúl Forense (**C04**, **C05**) y verificación de rollover de funding (**C03**).
   - **Prompts 1–4B**: Limpieza controlada de residuos **C01**, **C06–C14**, reemplazo modular de `M3` y `M1` manteniendo `M2_GREEN_OPT_SV` congelado, expansión del universo a `18` pares para `M4` sobre `SymbolMask(u64)` y despliegue controlado `168h`.
