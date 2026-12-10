# Informe Técnico Forense — PROMPT 2: Laboratorio Aislado M1 (`select_v13_universe.py` + `M1_M2Steroids_HiVol` + Blindaje de `SymbolMask` por Universo)

> **Rama**: `chore/v13-clean-foundation` (post `feat(v13-prompt1)`) | **Paridad Congelada `M0`/`M2`/`M3`**: **`100% EXACTA E8`** (`6/6` portafolios campo-a-campo + `22` trades `SHA256 = B23AB1D883046FA51E449F3C4298FF6575043ADE0926034C2E1DD7919AA6038B`) | **Compuertas Bloqueantes**: **`6/6 PASS`** (`43/43` tests Rust + `21/21` unit tests Python + `--self-test`) | **Arch. Inmutables / `Cargo.toml`**: **`0` cambios (`IMMUTABLE_CLEAN = 9`, `3` deps, `MAX_RS = 348 <= 350`)**

---

## 1. Veredicto Ejecutivo & Cumplimiento de Guardrails

Prompt 2 reemplaza el brazo experimental **`M1`** por **`M1_M2_STEROIDS_HIVOL`** (`ArmId::M1M2SteroidsHiVol`, baúl `M1_HiVol/`) reutilizando íntegramente el núcleo [`M2SteroidsConfig`](../src/domain/arms/m2_steroids_core.rs), la tesorería pura Opción A+ ([`src/domain/treasury.rs`](../src/domain/treasury.rs)) y la poda quirúrgica 24/7 ([`src/application/ablation_pruning.rs`](../src/application/ablation_pruning.rs)), sobre un universo de `12` pares de alta volatilidad (**`HIVOL_12`**) seleccionado *ex-ante* sin sesgo mediante [`scripts/tools/select_v13_universe.py`](../scripts/tools/select_v13_universe.py) y blindado dinámicamente en tiempo de ejecución por `SymbolMask(u64)` por brazo y por baúl:

- **Aislamiento estricto de brazos y scripts congelados (`M0`, `M2`, `M3`)**: `git diff -- src/domain/arms/m0_gen2_sv.rs src/domain/arms/m2_green_opt_sv.rs src/domain/arms/m3_sprt_bounded.rs src/domain/treasury.rs src/application/ablation_fifo.rs Cargo.toml scripts/live_feeder_bybit.py scripts/vortex_paper_ablation_web.py scripts/vortex_paper_ablation_telegram.py` está vacío (`0` bytes). Sobre `golden_v12_tape.ndjson` (`115` líneas, SHA-256 `AFEDF1816E83C1885B2451DC1148290E15CF2695BA18F5578ED4D6635AC04805`) en modo default (`64,2000`, sin `--vault-dir`), los `6` portafolios de `M0`/`M2`/`M3` mantienen paridad exacta `i128` E8 campo-a-campo (`drift = 0`) y `trades.jsonl` filtrado a `M0/M2/M3` (`22` líneas) conserva el SHA-256 exacto `B23AB1D883046FA51E449F3C4298FF6575043ADE0926034C2E1DD7919AA6038B`.
- **Cero duplicación de lógica (Ley D)**: [`M1M2SteroidsHiVolPolicy`](../src/domain/arms/m1_anti_loss_sv.rs#L9-L85) delega `100%` al constructor compartido [`M2SteroidsConfig::hivol_12`](../src/domain/arms/m2_steroids_core.rs#L59-L62), activando los mismos `3` hooks (`funding_indexed_tp`, `cancel_resting_entry_on_close`, `min_entry_clip_ratio = 0.50`), `TreasuryState` Opción A+ (`1.0% * W_0`) y poda Nivel 0/1/2 sin copiar una sola línea de filtros, tesorería o poda.
- **Calibración transparente de Compuerta 4 (1-tick consistente con Compuerta 5)**: En la primera corrida en vivo con tope plano `spread_bin <= 2.0 bps` y `spread_byb <= 3.5 bps`, solo `8–11` pares aprobaron simultáneamente las `5` compuertas (`< 12`) debido a una contradicción física: todo libro líquido a `1 tick` tiene `spread_bin_bps == tick_bps_bin`, de modo que `spread_bin <= 2.0` expulsaba automáticamente cualquier par con `tick_bps` en `(2.0, 4.0] bps` admitido por la Compuerta 5 (Audit #5: `[0.5, 4.0] bps`), como `DOGEUSDT` (`2.02 bps`), `STRKUSDT` (`2.32 bps`), `FILUSDT` (`2.49 bps`) y `UNIUSDT` (`2.53 bps`). Con aprobación explícita del usuario se alineó la Compuerta 4 a consistencia 1-tick (`spread_bin <= min(4.0, max(2.0, 1.05 * tick_bps_bin))` y `spread_byb <= 4.0 bps`), manteniendo intactas las Compuertas 1, 2 (`>= $50M`), 3 (`<= $5.50`) y 5 (`[0.5, 4.0] bps`), obteniendo **`19` candidatos elegibles** con `168` barras horarias completas.
- **Sin `M4` y sin modificación de `live_feeder_bybit.py`**: reservados estrictamente para Prompts 3 y 4.

---

## 2. Selección *Ex-Ante* 5 Compuertas (`DOCS/v13_hivol_universe_ex_ante.json`)

Snapshot capturado en vivo contra **Bybit V5 Linear** + **Binance USDT-M Futures** en **`2026-12-09T23:50:25Z`**:
- Instrumentos Bybit Linear Perpetuos: `841` | Binance USDT-M Perpetuos: `522` | Intersección exacta: `687`
- Aprobación incremental: Compuerta 1 (`452`) | Compuerta 2 (`43`) | Compuerta 3 (`447`) | Compuerta 4 (`70`) | Compuerta 5 (`259`) | **5 Compuertas Simultáneas**: **`19`** (`klines 168h` completas: **`19`**) -> Top 12 ordenado por `(-sigma_7d_1h_bps, -vol24h_bin, symbol)`.

### 2.1 Universo Congelado `HIVOL_12` (`12` Pares)

| Rank | Símbolo | `sigma_7d_1h` (bps) | `sigma_ann` (%) | `vol24h_bin` ($M) | `min_notional` ($) | `qtyStep * px` ($) | `spread_bin` (bps) | `spread_byb` (bps) | `tick_bps_byb` (bps) | ¿En `STANDARD_12`? |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| 1 | `ZETAUSDT` | `645.71` | `604.35%` | `526.69` | `5.00` | `0.0330` | `3.0180` | `3.0289` | `3.0285` | No |
| 2 | `IOTXUSDT` | `633.66` | `593.07%` | `450.58` | `5.00` | `0.0042` | `2.4041` | `2.4047` | `2.4056` | No |
| 3 | `STRKUSDT` | `451.14` | `422.24%` | `227.79` | `5.00` | `0.0043` | `2.3210` | `2.3199` | `2.3202` | No |
| 4 | `RIVERUSDT` | `394.06` | `368.82%` | `69.58` | `5.00` | `0.0639` | `1.5670` | `3.1319` | `1.5652` | No |
| 5 | `EDENUSDT` | `376.84` | `352.71%` | `839.47` | `5.00` | `0.1069` | `0.9366` | `2.8091` | `0.9357` | No |
| 6 | `ALGOUSDT` | `267.05` | `249.95%` | `70.76` | `5.00` | `0.0094` | `1.0615` | `1.0617` | `1.0615` | No |
| 7 | `NMRUSDT` | `203.99` | `190.93%` | `54.22` | `5.00` | `0.7168` | `1.3985` | `1.3960` | `1.3951` | No |
| 8 | `ENAUSDT` | `187.83` | `175.80%` | `332.12` | `5.00` | `0.1003` | `0.9967` | `0.9970` | `0.9965` | No |
| 9 | `1000PEPEUSDT` | `158.68` | `148.51%` | `230.22` | `5.00` | `0.3659` | `0.2732` | `2.7326` | `2.7330` | No |
| 10 | `FILUSDT` | `150.82` | `141.16%` | `55.74` | `5.00` | `0.0402` | `2.4873` | `2.4866` | `2.4863` | No |
| 11 | `UNIUSDT` | `147.39` | `137.95%` | `100.36` | `5.00` | `0.3948` | `2.5332` | `2.5332` | `2.5329` | **Sí** |
| 12 | `DOGEUSDT` | `146.79` | `137.39%` | `267.71` | `5.00` | `0.0495` | `2.0224` | `2.0220` | `2.0214` | **Sí** |

- **Solape `HIVOL_12 ∩ STANDARD_12`**: **`2`** pares (`UNIUSDT`, `DOGEUSDT`).
- **Exclusivos `HIVOL_12` (`10`)**: `ZETAUSDT`, `IOTXUSDT`, `STRKUSDT`, `RIVERUSDT`, `EDENUSDT`, `ALGOUSDT`, `NMRUSDT`, `ENAUSDT`, `1000PEPEUSDT`, `FILUSDT`.
- **Exclusivos `STANDARD_12` (`10`)**: `ADAUSDT`, `AVAXUSDT`, `DOTUSDT`, `LINKUSDT`, `NEARUSDT`, `PENDLEUSDT`, `SOLUSDT`, `SUIUSDT`, `XLMUSDT`, `XRPUSDT`.
- **Suplentes elegibles (`7`, puestos `13–19`)**: `AAVEUSDT` (`145.12 bps`), `TAOUSDT` (`139.32 bps`), `BCHUSDT` (`134.43 bps`), `LTCUSDT` (`123.49 bps`), `AVAXUSDT` (`122.61 bps`), `LINKUSDT` (`122.08 bps`), `XRPUSDT` (`116.13 bps`).

### 2.2 Diagnóstico Objetivo de Candidatos Notables Rechazados (Incluido `ZECUSDT`)

| Símbolo | `vol24h_bin` ($M) | `mark_px_byb` ($) | `qtyStep * px` ($) | `spread_bin` / `byb` (bps) | `tick_bps_byb` (bps) | Veredicto & Compuertas Fallidas |
|---|---:|---:|---:|---|---:|---|
| **`ZECUSDT`** | `1,391.75` | `796.07` | **`7.9607`** (`> 5.50`) | `0.1257` / `0.1257` | **`0.1256`** (`< 0.50`) | **RECHAZADO**: falla **Compuerta 3** (`gate3_qty_step_usd_gt_5.50`: `$7.9607` con `qtyStep=0.01`, rompe clip `$21` en `Micro64`) y **Compuerta 5** (`gate5_tick_bps_outside_0.5_4.0`: `0.1256 bps`). |
| `BTCUSDT` | `20,830.65` | `50,517.03` | `50.5170` | `0.0198` / `0.0198` | `0.0198` | **EXCLUIDO**: `ORACLE_SYMBOL` exclusivo (`oracle_symbol_excluded`, también falla Compuertas 3 y 5). |
| `ETHUSDT` | `9,759.58` | `1,511.65` | `15.1165` | `0.0662` / `0.0662` | `0.0662` | **RECHAZADO**: falla **Compuerta 3** (`$15.12 > $5.50`) y **Compuerta 5** (`0.066 bps`). |
| `SOLUSDT` | `1,652.50` | `62.43` | `6.2430` | `1.6019` / `1.6019` | `1.6018` | **RECHAZADO**: falla **Compuerta 3** (`$6.243 > $5.50` con `qtyStep=0.1`). |
| `SOXLUSDT` / `XAUUSDT` / `NVDAUSDT` | `5,247` / `4,054` / `2,445` | `37.63` / `3,835.92` / `136.69` | `0.376` / `3.836` / `1.367` | `2.66` / `0.026` / `0.732` | `2.66` / `0.026` / `0.732` | **RECHAZADOS**: `binance_not_trading_usdt_perp` (`TRADIFI_PERPETUAL`, no perpetuos crypto USDT-M estándar). |

---

## 3. Inventario de Archivos & Arquitectura de Blindaje `SymbolMask`

### 3.1 Inventario Modificado / Creado (`MAX_RS = 348 <= 350`, `cli.rs = 135 <= 180`, `universes.rs = 62 <= 120`)

| Archivo | Estado P2 | Líneas | Techo | Rol |
|---|---|---:|---:|---|
| [`src/domain/arms/universes.rs`](../src/domain/arms/universes.rs) | **Nuevo** | 62 | 120 | **Domain**: `ORACLE_SYMBOL`, `STANDARD_12`, `HIVOL_12`, `is_symbol_allowed`, `build_mask_for_list` |
| [`src/domain/arms/m1_anti_loss_sv.rs`](../src/domain/arms/m1_anti_loss_sv.rs) | Modificado | 85 | 350 | **Domain**: `M1M2SteroidsHiVolPolicy` delegando `100%` a `M2SteroidsConfig::hivol_12`, `allowed_symbols() -> &HIVOL_12` |
| [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs) | Modificado | 163 | 350 | **Domain**: constructor canónico `for_arm`, `standard_12` y `hivol_12` compartidos |
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | Modificado | 229 | 350 | **Domain**: `allowed_symbols(&self)` con default `&STANDARD_12`, `"M1_HiVol"`, `M1M2SteroidsHiVol` |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Modificado | 346 | 350 | **Domain**: `ArmId::M1M2SteroidsHiVol` (`"M1_M2_STEROIDS_HIVOL"`) |
| [`src/domain/signals/ablation_signals.rs`](../src/domain/signals/ablation_signals.rs) | Modificado | 316 | 350 | **Domain**: construye microestructura para todo símbolo no vacío `!= BTCUSDT` |
| [`src/application/ablation_forensics.rs`](../src/application/ablation_forensics.rs) | Modificado | 344 | 350 | **Application**: `SpecRegistry` (`0..64` índices ordenados por `Event::Spec`) |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Modificado | 347 | 350 | **Application**: renombra `ArmId::M1M2SteroidsHiVol` en `build_ablation_summary` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Modificado | 339 | 350 | **Application**: `ArmRuntime.active_mask` evaluado en `try_entry_signal` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Modificado | 336 | 350 | **Application**: `spec_reg`, `sync_spec_masks`, `si_opt` excluyendo `BTCUSDT`, filtro `arm.active_mask.contains(si)` |
| [`src/application/ablation_vault.rs`](../src/application/ablation_vault.rs) | Modificado | 331 | 350 | **Application**: `spec_syms` + `sync_masks` aislando `ArmVault.mask` por universo |
| [`src/application/ablation_vault_summary.rs`](../src/application/ablation_vault_summary.rs) | Modificado | 343 | 350 | **Application**: `build_symbol_regimes` y `dispatch_entry_signal` dinámicos + `sync_spec_masks` |
| `src/` resto (`32` archivos intactos, max `stats.rs=348`, `cli.rs=135`) | Intacto | 1–348 | 350 | Incluye `m0_gen2_sv.rs` (57), `m2_green_opt_sv.rs` (132), `m3_sprt_bounded.rs` (160), `treasury.rs` (278), `ablation_fifo.rs` (340) |
| [`scripts/tools/select_v13_universe.py`](../scripts/tools/select_v13_universe.py) | **Nuevo** | 558 | N/A | **Tools**: selector *ex-ante* pure-stdlib 5 compuertas (`--mode hivol`/`extra6`, `--offline-fixture`) |
| [`scripts/tools/test_select_v13_universe.py`](../scripts/tools/test_select_v13_universe.py) | **Nuevo** | 321 | N/A | **Tools**: `6` tests `unittest` `0` red (incluye caso `ZECUSDT`, 1-tick Gate 4, `168h` vol math) |
| [`scripts/tools/test_py_c02_c03_fixes.py`](../scripts/tools/test_py_c02_c03_fixes.py) | Modificado | 557 | N/A | **Tools**: valida `8` filas (`M1M2SteroidsHiVol`) y `4` filas filtradas en `web.py` congelado |
| [`tests/v13_prompt2_m1_hivol_tests.rs`](../tests/v13_prompt2_m1_hivol_tests.rs) | **Nuevo** | 1,641 | N/A | **Tests**: `4` suites (`universes`, aislamiento `25` specs `5` tiers, `M1` core/Opción A+/poda, paridad Golden) |
| `tests/{paper_live_ablation,v13_foundation_isolation,v13_prompt0_infra,v13_prompt1_m3_treasury}_tests.rs` | Modificado | — | N/A | **Tests**: actualización mecánica `M1AntiLossSv -> M1M2SteroidsHiVol` + `M1_HiVol` (`0` relajos `M0/M2/M3`) |

### 3.2 Mapa `Requisito -> file:line` del Blindaje por Universo

1. **Definición única de universos + bloqueo duro de `ORACLE_SYMBOL`**: [`src/domain/arms/universes.rs:L31-L62`](../src/domain/arms/universes.rs#L31-L62) (`HIVOL_12` en `L31`, `build_mask_for_list` en `L54` excluyendo siempre `BTCUSDT`).
2. **Contrato polimórfico por brazo con herencia segura**: [`ArmPolicy::allowed_symbols`](../src/domain/arms/mod.rs#L123-L125) devuelve `&STANDARD_12` por defecto (`M0`, `M2`, `M3` intocados); [`M1M2SteroidsHiVolPolicy::allowed_symbols`](../src/domain/arms/m1_anti_loss_sv.rs#L21-L23) lo sobreescribe a `&HIVOL_12` y [`ArmPolicy::vault_dir_name`](../src/domain/arms/mod.rs#L197-L204) mapea `M1_HiVol`.
3. **Núcleo compartido sin duplicación**: [`M2SteroidsConfig::hivol_12`](../src/domain/arms/m2_steroids_core.rs#L59-L62) delega a `for_arm`, consumido por [`M1_POLICY`](../src/domain/arms/m1_anti_loss_sv.rs#L11).
4. **Desbloqueo controlado de señales multi-universo manteniendo `BTCUSDT` como oráculo puro**: [`SignalEngine::on_event`](../src/domain/signals/ablation_signals.rs#L248-L261) retiene `BTCUSDT` en `btc_oracle` y construye estado independiente para cualquier símbolo no vacío en `L261`.
5. **Sincronización dinámica de `SymbolMask` al recibir `Event::Spec`**: [`SpecRegistry`](../src/application/ablation_forensics.rs#L256-L283) indexa cada `Spec` hasta `64` símbolos; [`sync_spec_masks`](../src/application/ablation_vault_summary.rs#L304-L322) recalcula `ArmRuntime.active_mask` ([`ablation_policy.rs:L26`](../src/application/ablation_policy.rs#L26)) y [`AblationVaultHub::sync_masks`](../src/application/ablation_vault.rs#L80-L85).
6. **Compuertas de ejecución y telemetría aisladas**: [`AblationRunner::process_event_with`](../src/application/ablation_runner.rs#L141-L148) filtra `si_opt` excluyendo `ORACLE_SYMBOL`, [`step_arms`](../src/application/ablation_runner.rs#L197) salta todo evento fuera de `arm.active_mask`, `try_entry_signal` bloquea entradas fuera de `active_mask`, y [`build_symbol_regimes`](../src/application/ablation_vault_summary.rs#L226-L246) solo registra en `regime_1m.jsonl` los símbolos del universo propio de cada baúl.

---

## 4. Paridad Exacta `M0`/`M2`/`M3` & Prueba Multi-Universo `25` Specs

### 4.1 Paridad Congelada `M0`/`M2`/`M3` sobre `golden_v12_tape.ndjson` (`64,2000`, sin `--vault-dir`)

| Arm | Tier | `wallet_e8` (= `equity_mtm_e8`) | `realized_net_e8` | `fees_e8` | `funding_e8` | `trades` / `liq` / `qa` | `vetoes` | `drift` | Estado |
|---|---|---:|---:|---:|---:|---|---:|---:|---|
| `M0Gen2Sv` | `Micro64` | `5963432049` | `-436567951` | `5810026` | `200000` | `5` / `1` / `0` | `0` | `0` | **EXACT MATCH** |
| `M0Gen2Sv` | `Control2000` | `186444532760` | `-13555467240` | `158883290` | `6000000` | `5` / `1` / `0` | `0` | `0` | **EXACT MATCH** |
| `M2GreenOptSv` | `Micro64` | `6385151989` | `-14848011` | `3668011` | `0` | `3` / `0` / `1` | `25` (`21,0,3,1,0`) | `0` | **EXACT MATCH** |
| `M2GreenOptSv` | `Control2000` | `199596107060` | `-403892940` | `93092940` | `0` | `3` / `0` / `2` | `25` (`21,0,3,1,0`) | `0` | **EXACT MATCH** |
| `M3M2Steroids12` | `Micro64` | `6385151989` | `-14848011` | `3668011` | `0` | `3` / `0` / `1` | `25` (`22,0,2,1,0`) | `0` | **EXACT MATCH** |
| `M3M2Steroids12` | `Control2000` | `199596107060` | `-403892940` | `93092940` | `0` | `3` / `0` / `2` | `25` (`22,0,2,1,0`) | `0` | **EXACT MATCH** |

- **`trades.jsonl` congelado (`M0/M2/M3`, `22` líneas)**: `SHA256 = B23AB1D883046FA51E449F3C4298FF6575043ADE0926034C2E1DD7919AA6038B` (**`GOLDEN_6_PORTFOLIOS_EXACT_MATCH=True`**).

### 4.2 Prueba Multi-Universo `25` Specs (`BTCUSDT` + `STANDARD_12` + `HIVOL_12` + `ETHUSDT` + `BNBUSDT`, `5` Tiers + `--vault-dir`)

- **`specs_loaded = 25`**, **`portfolios = 20`**, **`arm_vaults = 4`** (`M0_Gen2Sv`, `M1_HiVol`, `M2_GreenOptSv`, `M3_M2Steroids12`), **`global_max_abs_drift_e8 = 0`**.
- `M1_HiVol`: opera exclusivamente `ZETAUSDT` (y `IOTXUSDT` en test unitario), registra `12` símbolos exactos de `HIVOL_12` en `regime_1m.jsonl`, `0` cruce con `SOLUSDT`/`ETHUSDT`/`BTCUSDT`, con Opción A+ activo (`op_wallet + vault_locked - w0 == realized_net`).
- `M0_Gen2Sv`, `M2_GreenOptSv`, `M3_M2Steroids12`: operan exclusivamente `SOLUSDT`, registran `12` símbolos exactos de `STANDARD_12` en `regime_1m.jsonl`, `0` cruce con `ZETAUSDT`/`IOTXUSDT`/`ETHUSDT`/`BTCUSDT`.

---

## 5. Resultados Crudos de las 6 Compuertas Bloqueantes

| Compuerta | Comando Ejecutado | Exit | Evidencia Cruda Observada |
|---|---|---:|---|
| **Gate 1 (`fmt`)** | `cargo fmt --all -- --check` | `0` | `GATE1_OK` (exit `0`, `0` diferencias de formato) |
| **Gate 2 (`clippy`)** | `cargo clippy --all-targets -- -D warnings` | `0` | `GATE2_OK` (exit `0`, `0` warnings con `--all-targets -D warnings`) |
| **Gate 3 (`test`)** | `cargo test --all-targets` | `0` | **`43 passed, 0 failed, 0 ignored`**: `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`) + `3` (`v13_prompt0_infra_tests`) + `4` (`v13_prompt1_m3_treasury_tests`) + `4` (`v13_prompt2_m1_hivol_tests`: `m1_hivol_universe_invariants`, `symbol_mask_strict_disjoint_isolation_25_specs`, `m1_shares_m2_steroids_core_and_treasury_identity`, `frozen_parity_m0_m2_m3_on_golden_tape`) |
| **Gate 4 (`Golden + Multi25 Vaults`)** | `vortex-alfa.exe paper-live-ablation` default + `--tiers 64,200,500,1000,2000 --vault-dir` | `0` | `GOLDEN_6_PORTFOLIOS_EXACT_MATCH=True`, `FROZEN_TRADES_SHA256=B23AB1D883046FA51E449F3C4298FF6575043ADE0926034C2E1DD7919AA6038B`, `MULTI25_VAULTS_OK: portfolios=20 vaults=4 drift=0 m1_trades=['ZETAUSDT'] m3_trades=['SOLUSDT']`, `TEMP_CLEANED=True` |
| **Gate 5 (`4 Leyes D + Hygiene`)** | Auditoría Python `-B` stdin (`src/`, `Cargo.toml`, `git diff`, UTF-8/LF, `__pycache__`) | `0` | `GATE5_OK: SRC_FILES=44 MAX_RS=348 (src\domain\stats.rs) CLI=135 UNIVERSES=62 FORBIDDEN=0 CARGO_DEPS=3 (thiserror,serde,serde_json) TEXT_UTF8_LF=76 PYCACHE=0 IMMUTABLE_CLEAN=9` |
| **Gate 6 (`Python`)** | `py_compile` + `unittest` + `--self-test` (`python -B`) | `0` | `PY_COMPILE_OK`, `test_py_c02_c03_fixes.py` (`Ran 7 tests in 0.501s — OK`), `test_record_raw_tape.py` (`Ran 8 tests in 4.121s — OK`), `test_select_v13_universe.py` (`Ran 6 tests in 0.537s — OK`), `vortex_paper_ablation_telegram.py --self-test` (`SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.`) |

---

## 6. Estado del Working Tree (Listo para Commit)

Todos los cambios permanecen limpios en disco sin `commit` ejecutado sobre `chore/v13-clean-foundation`, listos para `feat(v13-prompt2): add ex-ante HiVol universe selector, M1_M2Steroids_HiVol arm, and per-universe SymbolMask isolation`, preparando el terreno para **Prompt 3 (`M4 18p` reutilizando `select_v13_universe.py --mode extra6` + `M2SteroidsConfig`)** y **Prompt 4 (`live_feeder_bybit.py` multi-universo + piloto 168h)**.
