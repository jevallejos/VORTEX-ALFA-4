# Informe Técnico Forense — PROMPT 3: Laboratorio Aislado M4 (`EXTRA_6` Ex-Ante + `M4_M2Steroids_18` + Matriz `25` Portafolios / `5` Baúles)

> **Rama**: `chore/v13-clean-foundation` (post `feat(v13-prompt2)`) | **Paridad Congelada `M0`/`M1`/`M2`/`M3`**: **`100% EXACTA E8`** (`8/8` portafolios campo-a-campo + `24` trades `SHA256 = C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4`) | **Compuertas Bloqueantes**: **`6/6 PASS`** (`47/47` tests Rust + `22/22` unit tests Python + `--self-test`) | **Arch. Inmutables / `Cargo.toml`**: **`0` cambios (`IMMUTABLE_CLEAN = 10`, `3` deps, `MAX_RS = 349 <= 350`)**

---

## 1. Veredicto Ejecutivo & Cumplimiento de Guardrails

Prompt 3 incorpora el **5.º brazo experimental `M4_M2_STEROIDS_18`** (`ArmId::M4M2Steroids18`, baúl aislado **`M4_18Coins/`**) sobre el universo ampliado de `18` monedas **`UNIVERSE_18 = STANDARD_12 + EXTRA_6`**, manteniendo intocables `M0`, `M1`, `M2`, `M3`, FIFO L1, tesorería pura y los scripts productivos:

- **Aislamiento estricto de brazos y scripts congelados (`10` archivos inmutables)**: `git diff -- src/domain/arms/m0_gen2_sv.rs src/domain/arms/m1_anti_loss_sv.rs src/domain/arms/m2_green_opt_sv.rs src/domain/arms/m3_sprt_bounded.rs src/domain/treasury.rs src/application/ablation_fifo.rs Cargo.toml scripts/live_feeder_bybit.py scripts/vortex_paper_ablation_web.py scripts/vortex_paper_ablation_telegram.py` está vacío (`0` bytes). Sobre `golden_v12_tape.ndjson` (`115` líneas, SHA-256 `AFEDF1816E83C1885B2451DC1148290E15CF2695BA18F5578ED4D6635AC04805`) en modo default (`64,2000`, sin `--vault-dir`), los **`8` portafolios de `M0`, `M1`, `M2` y `M3`** conservan paridad exacta `i128` E8 campo-a-campo (`drift = 0`), el subconjunto `M0..M3` de `trades.jsonl` (`24` líneas) conserva exactamente `SHA256 = C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4` (`M0/M2/M3` `22` líneas `SHA256 = B23AB1D883046FA51E449F3C4298FF6575043ADE0926034C2E1DD7919AA6038B`), y el propio `M4` es bit-a-bit idéntico a `M3` sobre las `12` monedas estándar.
- **Cero duplicación de lógica (Ley D)**: [`M4M2Steroids18Policy`](../src/domain/arms/m4_m2_steroids_18.rs#L9-L85) delega `100%` al núcleo compartido [`M2SteroidsConfig::universe_18`](../src/domain/arms/m2_steroids_core.rs#L64-L68), activando los mismos `3` hooks (`funding_indexed_tp = true`, `cancel_resting_entry_on_close = true`, `min_entry_clip_ratio = 0.50`), `TreasuryState` Opción A+ (`1.0% * W_0`) y poda quirúrgica 24/7 (`Nivel 0` + `Nivel 1 @ 8h` + `Nivel 2` emergencia).
- **Decisión de gobernanza de slots confirmada (`A1`)**: En el código certificado de Prompts 1–2 (`m2_steroids_core.rs:L118` + `common_layers.rs:L13-L46`), tanto `M3` como `M1` operan con tope total `MAX_TOTAL_SLOTS = 10` (`V13_MAX_SAME_SIDE_SLOTS = 5`, `V13_MAX_DIR_IMBALANCE = 4`, penalización convexa `C01` anclada en `0.48 * (1 + 0.20 * d_s)`). Con aprobación explícita del usuario (`A1`), `M4` conserva **paridad exacta** con `M3` y `M1` sin modificar ningún brazo certificado ni introducir sesgo de confusión, de modo que el diferencial **`M4 - M3`** aísla `100%` el efecto causal de ampliar el radar de `12` a `18` monedas.
- **Presupuesto de líneas Ley 3 respetado (`MAX_RS = 349 <= 350`)**: Se extrajeron `FillRatioAccum` y `SymbolTradeAccum` desde [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) (`285` L) hacia [`src/application/ablation_vault_accums.rs`](../src/application/ablation_vault_accums.rs) (`75` L) re-exportando vía `pub use`, manteniendo [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) en `349 <= 350` L, [`src/domain/arms/universes.rs`](../src/domain/arms/universes.rs) en `110 <= 120` L y [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) en `135 <= 180` L.

---

## 2. Selección *Ex-Ante* `EXTRA_6` por Liquidez Real Bybit (`DOCS/v13_extra6_universe_ex_ante.json`)

Snapshot capturado en vivo contra **Bybit V5 Linear** + **Binance USDT-M Futures** en **`2026-12-10T00:50:03Z`** mediante [`scripts/tools/select_v13_universe.py`](../scripts/tools/select_v13_universe.py) (`--mode extra6`, `--sort-by bybit_volume` por defecto):
- Instrumentos Bybit Linear Perpetuos: `841` | Binance USDT-M Perpetuos: `522` | Intersección dual: `687`
- Compuertas incrementales: Compuerta 1 (`452`) | Compuerta 2 (`43`) | Compuerta 3 (`447`) | Compuerta 4 (`69`) | Compuerta 5 (`257`) | **5 Compuertas Simultáneas**: **`17`** (`klines 168h` completas: **`17`**) -> Pool excluyendo `STANDARD_12` y `BTCUSDT`: **`11`** -> Top `6` ordenado por `(-vol24h_byb, -vol24h_bin, symbol)`.

### 2.1 Tabla de los `6` Pares Seleccionados (`EXTRA_6`)

| Rank | Símbolo | `vol24h_byb` ($M) | `vol24h_bin` ($M) | `sigma_7d_1h` (bps) | `sigma_ann` (%) | `min_notional` ($) | `qtyStep * px` ($) | `spread_bin` (bps) | `spread_byb` (bps) | `tick_bps_byb` (bps) | ¿En `HIVOL_12`? |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| 1 | `EDENUSDT` | `146.29` | `831.33` | `377.89` | `353.68%` | `5.00` | `0.1031` | `1.9391` | `1.9406` | `0.9703` | Sí |
| 2 | `ENAUSDT` | `123.06` | `322.17` | `187.80` | `175.77%` | `5.00` | `0.0998` | `1.0021` | `1.0027` | `1.0024` | Sí |
| 3 | `STRKUSDT` | `99.04` | `224.64` | `451.21` | `422.31%` | `5.00` | `0.0043` | `2.3416` | `2.3416` | `2.3419` | Sí |
| 4 | `1000PEPEUSDT` | `59.30` | `234.38` | `159.21` | `149.01%` | `5.00` | `0.3599` | `0.2776` | `2.7782` | `2.7785` | Sí |
| 5 | `AAVEUSDT` | `34.10` | `95.52` | `145.16` | `135.86%` | `5.00` | `0.9185` | `1.0883` | `1.0888` | `1.0887` | **No (Exclusivo `EXTRA_6`)** |
| 6 | `ALGOUSDT` | `21.27` | `69.83` | `267.18` | `250.06%` | `5.00` | `0.0093` | `1.0729` | `1.0749` | `1.0743` | Sí |

- **Solape `EXTRA_6 ∩ STANDARD_12`**: **`0`** (`[]`, disjunción `100%` garantizada).
- **Solape `EXTRA_6 ∩ HIVOL_12`**: **`5`** (`EDENUSDT`, `ENAUSDT`, `STRKUSDT`, `1000PEPEUSDT`, `ALGOUSDT`); exclusivo `EXTRA_6`: **`AAVEUSDT`** (`$34.10M` liquidez Bybit); exclusivos `HIVOL_12` fuera de `EXTRA_6` (`7`): `DOGEUSDT`, `FILUSDT`, `IOTXUSDT`, `NMRUSDT`, `RIVERUSDT`, `UNIUSDT`, `ZETAUSDT`.
- **Suplentes elegibles (`5`, puestos `7–11`)**: `TAOUSDT` (`$20.08M` Bybit), `LTCUSDT` (`$18.48M`), `INITUSDT` (`$12.93M`), `BCHUSDT` (`$12.04M`), `FILUSDT` (`$3.47M`).
- **Auditoría de rechazos notables**: `ZECUSDT` falla Compuerta 3 (`qtyStep * px = $7.9462 > $5.50`) y Compuerta 5 (`tick_bps = 0.1258 < 0.50`); `BTCUSDT` excluido como oráculo puro (`oracle_symbol_excluded`); `SOLUSDT` (`$6.1551 > $5.50`) y `ETHUSDT` (`$14.9772 > $5.50`, `tick_bps = 0.0668`) fallan Compuertas 3/5.

### 2.2 Mapa Final de Unión Deduplicada para el Feeder Unificado (Prompt 4)

La unión deduplicada registrada en [`DOCS/v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json) (`union_all_universes`) y en Rust vía [`all_v13_tradeable_union`](../src/domain/arms/universes.rs#L82-L92) suma **`24` símbolos totales (`<= 30`)**:
- **Oráculo Global Exclusivo (`1`, jamás operable)**: `BTCUSDT`
- **Unión Operable Ordenada (`23` pares = `STANDARD_12 ∪ HIVOL_12 ∪ EXTRA_6`)**:
  `1000PEPEUSDT`, `AAVEUSDT`, `ADAUSDT`, `ALGOUSDT`, `AVAXUSDT`, `DOGEUSDT`, `DOTUSDT`, `EDENUSDT`, `ENAUSDT`, `FILUSDT`, `IOTXUSDT`, `LINKUSDT`, `NEARUSDT`, `NMRUSDT`, `PENDLEUSDT`, `RIVERUSDT`, `SOLUSDT`, `STRKUSDT`, `SUIUSDT`, `UNIUSDT`, `XLMUSDT`, `XRPUSDT`, `ZETAUSDT`.

---

## 3. Inventario de Archivos (`MAX_RS = 349 <= 350`) & Trazabilidad `Requisito -> file:line`

### 3.1 Inventario Modificado / Creado

| Archivo | Estado P3 | Líneas | Techo | Rol |
|---|---|---:|---:|---|
| [`src/domain/arms/m4_m2_steroids_18.rs`](../src/domain/arms/m4_m2_steroids_18.rs) | **Nuevo** | 85 | 350 | **Domain**: `M4M2Steroids18Policy` (`M4_POLICY`) delegando `100%` a `M2SteroidsConfig::universe_18`, `allowed_symbols() -> &UNIVERSE_18` |
| [`src/domain/arms/universes.rs`](../src/domain/arms/universes.rs) | Modificado | 110 | 120 | **Domain**: `EXTRA_6`, `UNIVERSE_18` (`STANDARD_12 + EXTRA_6`), `all_v13_tradeable_union()` |
| [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs) | Modificado | 169 | 350 | **Domain**: constructor `M2SteroidsConfig::universe_18` con `SymbolMask::from_count(18)` |
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | Modificado | 232 | 350 | **Domain**: registra 5.º brazo `ACTIVE_ARMS` (`&M4_POLICY`), `policy_for`, `vault_dir_name() -> "M4_18Coins"` |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Modificado | 349 | 350 | **Domain**: `ArmId::M4M2Steroids18` (`"M4_M2_STEROIDS_18"`, `ALL: [Self; 5]`) |
| [`src/application/ablation_vault_accums.rs`](../src/application/ablation_vault_accums.rs) | **Nuevo** | 75 | 350 | **Application**: extracción cohesiva de `FillRatioAccum` y `SymbolTradeAccum` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Modificado | 285 | 350 | **Application**: re-exporta accums y añade `m2_minus_m0`, `m1_minus_m3`, `m4_minus_m3` en `AblationSummary` |
| [`src/application/mod.rs`](../src/application/mod.rs) | Modificado | 14 | 350 | **Application**: exporta `pub mod ablation_vault_accums;` |
| `src/` resto (`38` archivos intactos) | Intacto | 1–348 | 350 | `stats.rs` (`348`), `cli.rs` (`135 <= 180`), `m0`/`m1`/`m2`/`m3`/`treasury.rs`/`ablation_fifo.rs` (`0` bytes diff) |
| [`DOCS/v13_extra6_universe_ex_ante.json`](../DOCS/v13_extra6_universe_ex_ante.json) | **Nuevo** | 1,568 | N/A | **Docs/Data**: snapshot vivo ex-ante `EXTRA_6` + solape `HIVOL_12` + `union_all_universes` (`24` símbolos) |
| [`scripts/tools/select_v13_universe.py`](../scripts/tools/select_v13_universe.py) | Modificado | 591 | N/A | **Tools**: `--mode extra6` ordena por `vol24h_byb` desc + emite `hivol_12_overlap` y `union_all_universes` |
| [`scripts/tools/test_select_v13_universe.py`](../scripts/tools/test_select_v13_universe.py) | Modificado | 397 | N/A | **Tools**: `7` tests `unittest` offline (añade `test_extra6_mode_bybit_volume_sorting_and_union_metadata`) |
| [`scripts/tools/test_py_c02_c03_fixes.py`](../scripts/tools/test_py_c02_c03_fixes.py) | Modificado | 559 | N/A | **Tools**: valida `10` portafolios en summary (incl. `M4M2Steroids18`) manteniendo `4` en `web.py` congelado |
| [`tests/v13_prompt3_m4_18coins_tests.rs`](../tests/v13_prompt3_m4_18coins_tests.rs) | **Nuevo** | 1,679 | N/A | **Tests**: `4` suites obligatorias (`invariants`, `25p/5-vaults`, `slot-cap/diffs`, `golden parity M0..M3`) |
| `tests/{paper_live_ablation,v13_foundation_isolation,v13_prompt0_infra,v13_prompt1_m3_treasury,v13_prompt2_m1_hivol}_tests.rs` | Modificado | — | N/A | **Tests**: actualización de conteos `4->5` brazos, `8->10` default, `20->25` 5-tier (`0` aserciones relajadas) |

### 3.2 Mapa `Requisito -> file:line`

1. **Constantes ex-ante `EXTRA_6`, `UNIVERSE_18` y unión V1.3**: [`src/domain/arms/universes.rs#L48-L92`](../src/domain/arms/universes.rs#L48-L92) (`EXTRA_6` en `L49`, `UNIVERSE_18` en `L59`, `all_v13_tradeable_union` en `L82`, bloqueo duro de `BTCUSDT` en `L96-L109`).
2. **Núcleo compartido sin duplicación**: [`M2SteroidsConfig::universe_18`](../src/domain/arms/m2_steroids_core.rs#L64-L68) invoca `for_arm(id, name, SymbolMask::from_count(18))`, consumido por [`M4M2Steroids18Policy`](../src/domain/arms/m4_m2_steroids_18.rs#L9-L85).
3. **Registro del 5.º brazo y 5.º baúl `M4_18Coins/`**: [`ArmId::M4M2Steroids18`](../src/domain/signals/ablation_types.rs#L36-L60) y [`ACTIVE_ARMS` / `policy_for` / `vault_dir_name`](../src/domain/arms/mod.rs#L198-L232).
4. **Diferenciales causales V1.3 (`M2 - M0`, `M3 - M2`, `M1 - M3`, `M4 - M3`)**: [`AblationSummary`](../src/application/ablation_metrics.rs#L130-L154) y [`build_ablation_summary`](../src/application/ablation_metrics.rs#L254-L285), propagado automáticamente a `summary.json` y `summary_all.json`.
5. **Extracción cohesiva Ley 3**: [`FillRatioAccum` y `SymbolTradeAccum`](../src/application/ablation_vault_accums.rs#L4-L75) re-exportados desde [`src/application/ablation_metrics.rs#L8`](../src/application/ablation_metrics.rs#L8).
6. **Pruebas integrales Prompt 3**: [`m4_universe_18_invariants`](../tests/v13_prompt3_m4_18coins_tests.rs#L258-L361), [`full_25_portfolios_5_isolated_vaults_zero_drift`](../tests/v13_prompt3_m4_18coins_tests.rs#L363-L627), [`m4_slot_cap_parity_with_m3_and_causal_diffs_present`](../tests/v13_prompt3_m4_18coins_tests.rs#L629-L788) y [`frozen_parity_m0_m1_m2_m3_on_golden_tape`](../tests/v13_prompt3_m4_18coins_tests.rs#L1498-L1679).

---

## 4. Paridad Exacta (`M0`–`M3`) & Matriz Completa `25` Portafolios / `5` Baúles

### 4.1 Paridad Congelada `M0`/`M1`/`M2`/`M3` + `M4` en `golden_v12_tape.ndjson` (`64,2000`, sin `--vault-dir`)

| Arm | Tier | `wallet_e8` (= `equity_mtm_e8`) | `realized_net_e8` | `fees_e8` | `funding_e8` | `trades` / `liq` / `qa` | `vetoes` (`o,h,f,b,s,i`) | `drift` | Estado vs P2 |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| `M0Gen2Sv` | `Micro64` | `5963432049` | `-436567951` | `5810026` | `200000` | `5` / `1` / `0` | `0,0,0,0,0,0` | `0` | **EXACT MATCH** |
| `M0Gen2Sv` | `Control2000` | `186444532760` | `-13555467240` | `158883290` | `6000000` | `5` / `1` / `0` | `0,0,0,0,0,0` | `0` | **EXACT MATCH** |
| `M1M2SteroidsHiVol` | `Micro64` | `6398844769` | `-1155231` | `1575231` | `0` | `1` / `0` / `0` | `1,0,0,0,0,0` | `0` | **EXACT MATCH** |
| `M1M2SteroidsHiVol` | `Control2000` | `199983496700` | `-16503300` | `22503300` | `0` | `1` / `0` / `0` | `1,0,0,0,0,0` | `0` | **EXACT MATCH** |
| `M2GreenOptSv` | `Micro64` | `6385151989` | `-14848011` | `3668011` | `0` | `3` / `0` / `1` | `21,0,3,1,0,0` | `0` | **EXACT MATCH** |
| `M2GreenOptSv` | `Control2000` | `199596107060` | `-403892940` | `93092940` | `0` | `3` / `0` / `2` | `21,0,3,1,0,0` | `0` | **EXACT MATCH** |
| `M3M2Steroids12` | `Micro64` | `6385151989` | `-14848011` | `3668011` | `0` | `3` / `0` / `1` | `22,0,2,1,0,0` | `0` | **EXACT MATCH** |
| `M3M2Steroids12` | `Control2000` | `199596107060` | `-403892940` | `93092940` | `0` | `3` / `0` / `2` | `22,0,2,1,0,0` | `0` | **EXACT MATCH** |
| `M4M2Steroids18` | `Micro64` | `6385151989` | `-14848011` | `3668011` | `0` | `3` / `0` / `1` | `22,0,2,1,0,0` | `0` | **= `M3` (12p)** |
| `M4M2Steroids18` | `Control2000` | `199596107060` | `-403892940` | `93092940` | `0` | `3` / `0` / `2` | `22,0,2,1,0,0` | `0` | **= `M3` (12p)** |

- **`trades.jsonl` congelado (`M0/M1/M2/M3`, `24` líneas)**: `SHA256 = C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4` (`TOTAL_TRADES = 30` con `6` trades de `M4`).
- **`trades.jsonl` congelado (`M0/M2/M3`, `22` líneas)**: `SHA256 = B23AB1D883046FA51E449F3C4298FF6575043ADE0926034C2E1DD7919AA6038B`.

### 4.2 Prueba Completa `25` Portafolios / `5` Baúles (`--tiers 64,200,500,1000,2000 --vault-dir`)

- **Cinta multi-universo (`24` specs = `BTCUSDT` + `23` pares unión; `25` specs con `DECOYUSDT` en test Rust)**:
  - **`portfolios = 25`**, **`arm_vaults = 5`** (`M0_Gen2Sv`, `M1_HiVol`, `M2_GreenOptSv`, `M3_M2Steroids12`, `M4_18Coins`), **`global_max_abs_drift_e8 = 0`**.
  - `M4_18Coins`: opera en `SOLUSDT`, `AAVEUSDT` (exclusivo `EXTRA_6`) y `EDENUSDT` (`EXTRA_6 ∩ HIVOL_12`), excluye `ZETAUSDT`, `BTCUSDT` y `DECOYUSDT`, y registra exactamente `18` símbolos (`UNIVERSE_18`) en `regime_1m.jsonl`.
  - `M0_Gen2Sv`, `M2_GreenOptSv`, `M3_M2Steroids12`: operan exclusivamente en `SOLUSDT`, registran `12` símbolos (`STANDARD_12`), `0` cruce con `EXTRA_6` ni `HIVOL_12`.
  - `M1_HiVol`: opera exclusivamente en `ZETAUSDT` (y `EDENUSDT` si está en tape), registra `12` símbolos (`HIVOL_12`), `0` cruce con `SOLUSDT` ni `AAVEUSDT`.
  - **Identidad contable Opción A+ (`15/15` portafolios `M1/M3/M4 × 5 tiers`)**: `op_wallet_e8 + vault_locked_e8 - w0_e8 == realized_net_e8` con `max_abs_drift_e8 == 0`.
  - **Diferenciales causales (`summary.json` y `summary_all.json`)**: `m2_minus_m0`, `m3_minus_m2`, `m1_minus_m3` y `m4_minus_m3` poblados en todos los tiers presentes (`5` tiers en matriz completa).

---

## 5. Resultados Crudos de las 6 Compuertas Bloqueantes

| Compuerta | Comando Ejecutado | Exit | Evidencia Cruda Observada |
|---|---|---:|---|
| **Gate 1 (`fmt`)** | `cargo fmt --all -- --check` | `0` | Exit `0`, cero diferencias de formato en todo el workspace |
| **Gate 2 (`clippy`)** | `cargo clippy --all-targets -- -D warnings` | `0` | Exit `0`, `0` warnings con `--all-targets -D warnings` |
| **Gate 3 (`test`)** | `cargo test --all-targets` | `0` | **`47 passed, 0 failed, 0 ignored`**: `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`) + `3` (`v13_prompt0_infra_tests`) + `4` (`v13_prompt1_m3_treasury_tests`) + `4` (`v13_prompt2_m1_hivol_tests`) + `4` (`v13_prompt3_m4_18coins_tests`: `m4_universe_18_invariants`, `full_25_portfolios_5_isolated_vaults_zero_drift`, `m4_slot_cap_parity_with_m3_and_causal_diffs_present`, `frozen_parity_m0_m1_m2_m3_on_golden_tape`) |
| **Gate 4 (`Golden + 25p/5v`)** | `vortex-alfa.exe paper-live-ablation` default + `--tiers 64,200,500,1000,2000 --vault-dir` | `0` | `GATE4A_GOLDEN_OK` (`8/8` `M0..M3` match exacto E8, `SHA256=C06D84E5...`) + `GATE4B_25P_5VAULTS_OK` (`specs=24 portfolios=25 vaults=['M0_Gen2Sv','M1_HiVol','M2_GreenOptSv','M3_M2Steroids12','M4_18Coins'] drift=0 m4_syms=['AAVEUSDT','EDENUSDT','SOLUSDT']`) |
| **Gate 5 (`4 Leyes D + Hygiene`)** | Auditoría Python `-B` (`verify_gates_4_5.py`) | `0` | `GATE5_OK`: `SRC_FILES=46`, `MAX_RS=349` (`src\domain\signals\ablation_types.rs`), `CLI=135`, `UNIVERSES=110`, `FORBIDDEN=0`, `CARGO_DEPS=3` (`0` dev-deps), `TEXT_UTF8_LF=81`, `PYCACHE=0`, `IMMUTABLE_CLEAN=10` |
| **Gate 6 (`Python`)** | `py_compile` + `unittest` + `--self-test` (`python -B`) | `0` | `py_compile` exit `0`, `test_py_c02_c03_fixes.py` (`Ran 7 tests in 0.479s — OK`), `test_record_raw_tape.py` (`Ran 8 tests in 3.786s — OK`), `test_select_v13_universe.py` (`Ran 7 tests in 0.484s — OK`), `vortex_paper_ablation_telegram.py --self-test` (`SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.`) |

---

## 6. Estado del Working Tree (Listo para Commit)

Todos los cambios permanecen limpios en disco sin `commit` ejecutado sobre `chore/v13-clean-foundation`, listos para `feat(v13-prompt3): add ex-ante EXTRA_6 universe, M4_M2Steroids_18 arm, and 25-portfolio 5-vault matrix`, preparando el terreno para **Prompt 4 (`live_feeder_bybit.py` unificado sobre los `24` símbolos de `union_all_universes` + piloto 168h)**.
