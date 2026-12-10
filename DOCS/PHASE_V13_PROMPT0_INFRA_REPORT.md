# Informe Técnico Forense — PROMPT 0: Infraestructura Base V1.3 (`--tiers`, 5 Baúles Forenses Aislados, 3 Hooks *Dormant* y Grabador de Cinta Cruda Local)

> **Rama**: `chore/v13-clean-foundation` (post `edb922a`) | **Paridad Golden SHA-256 (Modo Default)**: **`100% BIT-A-BIT`** (`summary.json: 915AE95D...`, `pulses.jsonl: A06F5944...`, `trades.jsonl: A6BCABEE...`, `global_max_abs_drift_e8 = 0`) | **Compuertas Bloqueantes**: **`6/6 PASS`** (`35/35` tests Rust + `15/15` unit tests Python + `--self-test`) | **Estrategias `M0..M3` / `Cargo.toml`**: **`0` cambios (`IMMUTABLE_DIFF = ''`, `3` deps)**

---

## 1. Veredicto Ejecutivo & Inventario Completo de Archivos

El chasis `VORTEX-ALFA-3` queda certificado con **100% de paridad bit-a-bit** en modo por defecto (`64,2000` sin `--vault-dir`) y equipado con toda la infraestructura base V1.3 exigida por Prompt 0, respetando las **4 Leyes D** sin excepciones (`MAX_RS = ablation_metrics.rs (349 <= 350)`, `cli.rs = 135 <= 180`, `3` dependencias en `Cargo.toml`, `0` `dev-dependencies`, `0` `unsafe`/`unwrap`/`expect`/`panic!`/`#[allow(dead_code)]` nuevos, `100%` UTF-8 sin BOM + LF puro):

| Archivo | Estado | Líneas | Capa DDD / Rol |
|---|---|---:|---|
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Modificado | 344 | **Domain**: `CapitalTier(i128)` parametrizable + `parse_tiers_csv` + `target_clip_e8` exacta (cierra C04) |
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | Modificado | 210 | **Domain**: 3 hooks *dormant* (`funding_indexed_tp`, `cancel_resting_entry_on_close`, `min_entry_clip_ratio`) + `vault_dir_name` |
| [`src/application/mod.rs`](../src/application/mod.rs) | Modificado | 10 | **Application**: exporta `ablation_hooks`, `ablation_markout_queue`, `ablation_vault`, `ablation_vault_types` |
| [`src/application/ablation_hooks.rs`](../src/application/ablation_hooks.rs) | **Nuevo** | 335 | **Application**: `ForensicTracker`, `ClosedTradeBundle`, implementaciones puras de Hooks 1–3, `ingest_runner_event` |
| [`src/application/ablation_fifo.rs`](../src/application/ablation_fifo.rs) | Modificado | 343 | **Application**: `cancel_all_for_symbol` (`resting` + `in_flight`) bajo barrera serial `release_eligible` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Modificado | 343 | **Application**: `ArmRuntime` integrado con `ForensicTracker`, `apply_funding_tick`, Hooks 1–3 y `snapshot` |
| [`src/application/ablation_telemetry.rs`](../src/application/ablation_telemetry.rs) | Modificado | 289 | **Application**: separación `fee_in_e8`/`fee_out_e8`/`mfe_bps` en `LedgerClose` + escritura atómica `latest_state` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Modificado | 349 | **Application**: `diff_pair` multi-tier dinámico, `build_ablation_summary`, `FillRatioAccum`, `SymbolTradeAccum` |
| [`src/application/ablation_markout_queue.rs`](../src/application/ablation_markout_queue.rs) | **Nuevo** | 165 | **Application**: `TradeMarkoutQueue` acotada (`8,192`) para `+1s/+5s/+15s/+60s` + drenaje `EOF` con `null` |
| [`src/application/ablation_vault_types.rs`](../src/application/ablation_vault_types.rs) | **Nuevo** | 279 | **Application**: esquemas JSONL/JSON tipados para los 4 artefactos por baúl + `VaultLatestState` + `VaultSummaryAll` |
| [`src/application/ablation_vault.rs`](../src/application/ablation_vault.rs) | **Nuevo** | 347 | **Application**: `AblationVaultHub` con aislamiento estricto por brazo (`vault_arm_mismatch`) y `fs::rename` atómico |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Modificado | 326 | **Application**: `with_tiers`, `with_policies_and_tiers`, `enable_vaults`, `record_feeder_status`, despacho sin cruce |
| [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) | Modificado | 135 | **Interfaces**: `usage_text()` actualizado con `[--tiers <csv>] [--vault-dir <dir>]` (`<= 180` L) |
| [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) | Modificado | 235 | **Interfaces**: parsing/validación de `--tiers` y `--vault-dir` (desactivado por defecto) |
| [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | Modificado | 1,491 | **Tests**: actualización mecánica `CapitalTier::micro64()` / `CapitalTier::control2000()` |
| [`tests/v13_prompt0_infra_tests.rs`](../tests/v13_prompt0_infra_tests.rs) | **Nuevo** | 1,915 | **Tests**: 3 suites integrales (`tiers_5_scales_zero_drift`, `isolated_vaults_zero_cross_contamination`, `dormant_v13_hooks_unit_and_integration`) |
| [`scripts/tools/record_raw_tape.py`](../scripts/tools/record_raw_tape.py) | **Nuevo** | 789 | **Tools (Python stdlib)**: grabador `.ndjson.gz`/`--no-gzip` con `--max-secs`, `--min-free-gb`, `.meta.json` y `--verify` |
| [`scripts/tools/test_record_raw_tape.py`](../scripts/tools/test_record_raw_tape.py) | **Nuevo** | 522 | **Tests (Python offline)**: `8` tests `unittest` con feeder falso local (`0` red) |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | Modificado | 22 | **Docs/Tools**: inventario actualizado con `record_raw_tape.py` y `test_record_raw_tape.py` |

---

## 2. Contrato Técnico (`Requisito -> file:line`)

### 2.1 Escalas Dinámicas `--tiers` (`CapitalTier`, Cierra Residuo C04)

- **Definición**: [`CapitalTier(i128)`](../src/domain/signals/ablation_types.rs#L61-L139) almacena `w0_e8` directamente en `i128` E8 y calcula `target_clip_e8()` mediante la fórmula única `self.0.saturating_mul(CLIP_NUM) / CLIP_DEN` (`21 / 64`, [`L79-L81`](../src/domain/signals/ablation_types.rs#L79-L81)).
- **Serialización retrocompatible**: `64 -> "Micro64"`, `2000 -> "Control2000"`, cualquier otro entero `$X -> "Tier{X}"` ([`L82-L89`](../src/domain/signals/ablation_types.rs#L82-L89)), preservando salida JSON e `[Micro64]` / `[Control2000]` bit-a-bit.
- **Validación CLI (`--tiers <CSV>`)**: [`CapitalTier::parse_tiers_csv`](../src/domain/signals/ablation_types.rs#L90-L108) y [`cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs#L64-L67) exigen `1..=10` enteros únicos `>= 10` (default `64,2000`).

| Tier Input | Label JSON | `initial_wallet_e8` (`i128`) | `target_clip_e8 = W_0 * 21 / 64` | Equivalente USD |
|---:|---|---:|---:|---:|
| `64` | `"Micro64"` | `6_400_000_000` | `2_100_000_000` | `$21.0000` |
| `200` | `"Tier200"` | `20_000_000_000` | `6_562_500_000` | `$65.6250` |
| `500` | `"Tier500"` | `50_000_000_000` | `16_406_250_000` | `$164.0625` |
| `1000` | `"Tier1000"` | `100_000_000_000` | `32_812_500_000` | `$328.1250` |
| `2000` | `"Control2000"` | `200_000_000_000` | `65_625_000_000` | `$656.2500` |

### 2.2 Arquitectura de 5 Baúles Forenses Aislados (`--vault-dir <DIR>`)

Cuando `--vault-dir` es `None`, no se crea directorio ni archivo alguno. Cuando se activa ([`cli_paper_live.rs:L68-L70,L155-L158`](../src/interfaces/cli_paper_live.rs#L68-L70)), [`AblationVaultHub`](../src/application/ablation_vault.rs#L26-L347) abre 1 subcarpeta aislada por cada brazo registrado en `active_arm_registry()` (`M0_Gen2Sv/`, `M1_AntiLossSv/`, `M2_GreenOptSv/`, `M3_SprtBounded/`, extensible automáticamente a `M4` vía [`ArmPolicy::vault_dir_name`](../src/domain/arms/mod.rs#L178-L185)) más dos archivos raíz:

1. **`<arm>/trades.jsonl`** ([`VaultTradeRecord`](../src/application/ablation_vault_types.rs#L8-L113)): escrito e inmediatamente `flush()` en cada cierre (`trade_id` monotónico por brazo `1..N`), con genealogía temporal (`signal_ts_ns`, `order_sent_ts_ns`, `first_fill_ts_ns`, `last_fill_ts_ns`, `tp_placed_ts_ns`, `close_ts_ns`, `hold_ns`, `dual_clock_gap_ns`), microestructura al disparo (`score_3f`, `u_bin_bps`, `spread_bin_bps`, `spread_byb_bps`, `sigma_60s_bps`, `tick_bps`, `imbalance_nl_ns`, `open_slots_before`), calidad FIFO (`target_notional_e8`, `filled_notional_e8`, `fill_ratio`, `partial_fills_count`, `is_stub_fill`), trayectoria de riesgo (`mfe_bps`, `mae_bps`, `min_dist_liq_pct`), contabilidad exacta `i128` (`gross_e8`, `fee_in_e8`, `fee_out_e8`, `funding_e8`, `funding_cuts_count`, `net_e8`, `net_bps`, `exit_reason`, `wallet_after_e8`, `drift_e8`) y placeholders de tesorería en `0` / `"None"` (`sinking_fund_after_e8`, `vault_pending_e8`, `vault_locked_e8`, `compound_e8`, `prune_rule`).
2. **`<arm>/events.jsonl`** ([`VaultEventRecord`](../src/application/ablation_vault_types.rs#L117-L170)): enum etiquetado (`event_type`) con `queue_abort` (deduplicado al primer tier canónico por `(arm, symbol, ts_ns)` en [`ablation_runner.rs:L268-L275`](../src/application/ablation_runner.rs#L268-L275)), `liquidation`, `funding_settlement`, `markout_update` (`+1s/+5s/+15s/+60s` diferidos desde [`TradeMarkoutQueue`](../src/application/ablation_markout_queue.rs#L63-L164) sin bloquear cierres y drenados en `EOF` con `null` para horizontes no vencidos) y `feeder_status` ([`on_feeder_status`](../src/application/ablation_vault.rs#L218-L235)).
3. **`<arm>/regime_1m.jsonl`** ([`VaultRegimeRecord`](../src/application/ablation_vault_types.rs#L197-L204)): en cada pulso emite exclusivamente los tiers del brazo (`wallet_e8`, `equity_mtm_e8`, `upnl_e8`, `upnl_pct_cap`, `trades_closed`, `zombies_open`, `max_abs_drift_e8`, placeholders tesorería `0`), `btc_u_bps` y `symbols` filtrados estrictamente por `SymbolMask::contains(si)` ([`ablation_vault.rs:L247-L275`](../src/application/ablation_vault.rs#L247-L275)).
4. **`<arm>/summary.json`** ([`VaultArmSummary`](../src/application/ablation_vault_types.rs#L248-L260)): resumen autocontenido del brazo con todos sus tiers, `fill_ratio_curve` (`mean`, `p10`, `p50`, `p90`, `< 15%`, `>= 99%`), `by_symbol` y `max_abs_drift_e8`.
5. **Raíz `<DIR>/latest_state.json` & `<DIR>/summary_all.json`**: `latest_state.json` se escribe atómicamente vía archivo `.tmp` + `flush()` + `drop(file)` + `fs::rename()` compatible con Windows ([`ablation_telemetry.rs:L277-L289`](../src/application/ablation_telemetry.rs#L277-L289)), y `summary_all.json` consolida [`VaultSummaryAll`](../src/application/ablation_vault_types.rs#L274-L279) con los diferenciales causales entre brazos y `global_max_abs_drift_e8`.

- **Prueba de cero cruce entre brazos**: [`AblationVaultHub::on_trade_closed`](../src/application/ablation_vault.rs#L128-L130) rechaza con `DomainError::InvalidStatParam("vault_arm_mismatch")` cualquier mezcla de `ArmId`, y [`tests/v13_prompt0_infra_tests.rs:L948-L1093`](../tests/v13_prompt0_infra_tests.rs#L948-L1093) verifica línea por línea que ningún archivo dentro de `M_k/` contiene `arm != M_k` y que `sum(trades) == sum(by_symbol) == summary`.

### 2.3 Los 3 Hooks *Dormant* en `ArmPolicy` y Motor de Ejecución

Declarados en [`src/domain/arms/mod.rs:L166-L176`](../src/domain/arms/mod.rs#L166-L176) con defaults inactivos (`false`, `false`, `0.0`) para `M0..M3`:

1. **Hook 1 — TP indexado a funding (`funding_indexed_tp`)**: [`funding_tp_shift_e8`](../src/application/ablation_hooks.rs#L150-L155) calcula `ceil(accrued_funding_cost_e8 * SCALE_E8 / qty_e8)` en `i128` exacto; [`compute_funded_tp_px`](../src/application/ablation_hooks.rs#L167-L173) y [`requote_tp_for_funding`](../src/application/ablation_hooks.rs#L208-L217) recalculan el `TakeProfitSv` tras [`apply_funding_tick`](../src/application/ablation_policy.rs#L116-L142) (`Long` redondeado `ceil` al tick, `Short` `floor` al tick) cancelando salidas vigentes y re-enviando `Place` bajo Dual-Clock `4.0 ms`.
2. **Hook 2 — Hardening de fills parciales (`cancel_resting_entry_on_close`)**: [`on_closed_hardened`](../src/application/ablation_hooks.rs#L218-L225) cancela tanto salidas como entradas residuales (`resting` + `in_flight`) mediante [`FifoDualClockEngine::cancel_all_for_symbol`](../src/application/ablation_fifo.rs#L303-L329); [`place_entry_tp`](../src/application/ablation_hooks.rs#L226-L239) y [`sync_unified_tp_after_partial_exit`](../src/application/ablation_hooks.rs#L240-L250) cancelan todas las salidas activas o en vuelo en `UnifiedReplace` para evitar TPs duplicados o huérfanos en la ventana `[t2, t2+4ms)`.
3. **Hook 3 — Piso operativo de margen (`min_entry_clip_ratio`)**: [`passes_min_entry_clip`](../src/application/ablation_hooks.rs#L251-L255) y [`try_entry_signal`](../src/application/ablation_policy.rs#L262-L266) rechazan entradas cuando `free * LEVERAGE_X < ceil(target_clip * ratio)`, incrementando `skipped_min_notional_count` sin abrir micro-posiciones degeneradas.

### 2.4 Grabador de Cinta Cruda Local (`scripts/tools/record_raw_tape.py`)

Implementado en [`scripts/tools/record_raw_tape.py`](../scripts/tools/record_raw_tape.py) (789 líneas, Python 3 stdlib puro, `0` dependencias): lanza `scripts/live_feeder_bybit.py` en subproceso capturando `stdout` línea por línea en `.ndjson.gz` (o `.ndjson` con `--no-gzip`), emite manifiesto hermano `*.meta.json` con conteos exactos y `sha256`/`uncompressed_sha256`, aplica guardias `--max-secs` (default `36000`), `--min-free-gb` (default `5.0`), manejo limpio de `SIGINT`/`SIGTERM`/`SIGBREAK` para cerrar el trailer `.gz` sin truncarlo, e incluye modo offline `--verify <archivo>`.

---

## 3. Evidencia Determinista Cruda (Raw Proof)

### 3.1 Paridad Bit-a-Bit SHA-256 sobre `golden_v12_tape.ndjson` (Modo Default)

Comando ejecutado sin `--tiers` ni `--vault-dir`:

```powershell
cargo run --quiet -- paper-live-ablation --input $tape --rtt-ms 4.0 --pulse-secs 30 --out-jsonl "$dir\pulses.jsonl" --summary-json "$dir\summary.json" --trades-jsonl "$dir\trades.jsonl"
```

| Artefacto | Bytes | `SHA256_BASELINE` (`02af87b` / `2acc5e3`) | `SHA256_AFTER` (Prompt 0) | Paridad |
|---|---:|---|---|---|
| `summary.json` | 12,198 | `915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D` | `915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D` | `equal=True` |
| `pulses.jsonl` | 75,493 | `A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A` | `A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A` | `equal=True` |
| `trades.jsonl` | 11,373 | `A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6` | `A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6` | `equal=True` |

Salida cruda observada:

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
```

### 3.2 Resultados Crudos de las 6 Compuertas Bloqueantes

| Compuerta | Comando Ejecutado | Exit | Evidencia Cruda Observada |
|---|---|---:|---|
| **Gate 1 (`fmt`)** | `cargo fmt --all -- --check` | `0` | `GATE1_EXIT=0` (cero diferencias de formato) |
| **Gate 2 (`clippy`)** | `cargo clippy --all-targets -- -D warnings` | `0` | `GATE2_EXIT=0` (`0` warnings, `0` `#[allow(dead_code)]`) |
| **Gate 3 (`test`)** | `cargo test --all-targets` | `0` | `35 passed, 0 failed`: `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`) + `3` (`v13_prompt0_infra_tests`: `tiers_5_scales_zero_drift`, `isolated_vaults_zero_cross_contamination`, `dormant_v13_hooks_unit_and_integration`) |
| **Gate 4 (`Golden`)** | `paper-live-ablation` default vs `golden_v12_tape.ndjson` | `0` | `GATE4_ALL_OK=True` (`summary.json=915AE95D...`, `pulses.jsonl=A06F5944...`, `trades.jsonl=A6BCABEE...`, `max_abs_drift_e8=0`) |
| **Gate 5 (`4 Leyes D + Hygiene`)** | Auditoría Python stdin (`src/`, `Cargo.toml`, `git diff`, encoding) | `0` | `SRC_FILES=38`, `MAX_RS=ablation_metrics.rs(349)`, `CLI_LINES=135`, `OVER350=[]`, `DEPS=['thiserror', 'serde', 'serde_json']`, `DEV_DEPS=[]`, `FORBIDDEN_TOKENS=[]`, `AUDITED_TEXT_FILES=61`, `ENC_VIOLATIONS=[]`, `PYCACHE_DIRS=[]`, `IMMUTABLE_DIFF=''`, `TREASURY_EXISTS=False`, `GATE5_PASS=True` |
| **Gate 6 (`Python`)** | `py_compile` + `unittest` (`C02/C03` + `record_raw_tape`) + `--self-test` | `0` | `PY_COMPILE_EXIT=0`, `test_py_c02_c03_fixes.py` (`Ran 7 tests in 0.568s — OK`), `test_record_raw_tape.py` (`Ran 8 tests in 4.157s — OK`), `vortex_paper_ablation_telegram.py --self-test` (`SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.`), `GATE6_EXIT=0` |

---

## 4. Comando Listo para Grabar la Cinta Cruda Local (`10–12 h` Nocturna en `D:`)

Para iniciar la captura cruda nocturna de `12 horas` (`43,200 s`) en `D:\Desarrollo\VORTEX-ALFA-3\data_local\tapes\` con guardia de disco de `5.0 GiB` libres y verificación offline posterior del archivo `.ndjson.gz` + `.meta.json`:

```powershell
# 1. Lanzar captura cruda nocturna de 12 h (43,200 s) en D:\Desarrollo\VORTEX-ALFA-3
python -B scripts/tools/record_raw_tape.py --out-dir data_local/tapes --max-secs 43200 --min-free-gb 5.0

# 2. Al finalizar (o tras Ctrl+C limpio), verificar integridad JSONL + gzip + SHA-256 del manifiesto
$latest = Get-ChildItem -File data_local/tapes/raw_tape_*.ndjson.gz | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -B scripts/tools/record_raw_tape.py --verify $latest.FullName
```

Con la cinta verificada en disco, el repositorio queda listo para iniciar **Prompt 1** (`M3_M2Steroids_12` + `src/domain/treasury.rs`).
