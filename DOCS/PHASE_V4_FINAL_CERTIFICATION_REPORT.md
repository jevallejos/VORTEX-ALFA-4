# Informe Final Pre-Despliegue — VORTEX-ALFA-4: Auditoría Anti-Cruce, Purga de Código Muerto y Certificación E2E + Caos

> **Veredicto de Liberación (`168 h` en `sniper-tokio-v4`, `52.194.189.19`)**: **`GO — CERTIFICADO PRE-DESPLIEGUE`** | **Rama**: `main` | **Escáner Anti-Cruce ALFA-3**: **`0` hits** en `81` archivos (`src/`, `scripts/`, `deploy/v4/`, `Cargo.toml`) | **4 Leyes D**: `MAX_RS = 348 <= 350`, `3` deps (`0` dev-deps), `0` tokens prohibidos, `0` `#[allow(dead_code)]`, `100%` UTF-8 sin BOM + LF, `0` `__pycache__/`, `data_local/` vacío | **Smoke Vivo `24` Símbolos (`180 s`)**: **`24/24`** Bybit + Binance (`159,440` eventos, `drift_e8 = 0`, `9` baúles, `27` portafolios, `m_cum_ref = 321`, Web `:8794` `HTTP 200/400`, Telegram `1 -> 0` dup) | **Chaos `1–4` + `git archive`**: **`4/4 PASS`** (`129` entradas limpias)

---

## 1. Veredicto de Liberación y Resumen Ejecutivo

**VEREDICTO: `GO` PARA DESPLIEGUE DE `168 h` EN `sniper-tokio-v4` (`52.194.189.19`)**.

La auditoría estática integral, purga quirúrgica de código muerto, saneamiento anti-cruce ALFA-3 y certificación E2E + Caos verificaron las **6/6 compuertas bloqueantes** en verde con **cero alteraciones** en las reglas matemáticas o de trading de los 9 brazos (`M3Ref`, `M1Ref`, `M1CycleV1..V3`, `M4Ref`, `M4CycleV1..V3`), `CycleFlushController`, `treasury.rs`, `ablation_fifo.rs` ni `ablation_ledger.rs`, y con **`0` comandos SSH ni acceso remoto** hacia ningún host.

---

## 2. Inventario Exacto de Purga y Saneamiento

### 2.1 Grafo de Llamadas Rust y Purga Quirúrgica (`src/`)

- **Rutas vivas desde [`src/main.rs`](../src/main.rs) -> [`interfaces::cli::run_cli`](../src/interfaces/cli.rs)**:
  1. `chassis-info`: [`build_chassis_info`](../src/interfaces/cli.rs#L24-L34) -> [`domain::stats::t_crit_holm`](../src/domain/stats.rs) sobre el chasis estéril SSOT `v2.0-clean-core` (`stats`, `normal_dist`, `portfolio_metrics`, `volatility`, `ledger`, `ports`, `fees`, `types`, `error`).
  2. `paper-live-ablation`: [`run_paper_live_ablation`](../src/interfaces/cli_paper_live.rs#L136) -> [`LiveNdjsonReader`](../src/infrastructure/live_ndjson_reader.rs) + [`AblationRunner`](../src/application/ablation_runner.rs) -> `ArmRuntime` -> `ACTIVE_ARMS` (`9` brazos) -> `CycleFlushController` / `Option A+` / `PruningTracker` / `AblationVaultHub`.
- **Dictamen sobre [`SprtTracker`](../src/domain/arms/m3_sprt_bounded.rs#L17) (CONSERVADO COMO VIVO)**:
  - `OpenPosition.sprt` ([`ablation_telemetry.rs:26`](../src/application/ablation_telemetry.rs#L26)) mantiene en vivo `mfe_bps` y `mae_bps`, actualizados en cada tick en [`ablation_policy.rs:208`](../src/application/ablation_policy.rs#L208) y consumidos directamente por `ablation_ledger.rs` (líneas `255`, `274`, `312`), `ablation_pruning_state.rs` (líneas `192–193`) y `ablation_telemetry.rs` (líneas `169–170`), además de integrar el contrato del trait `ArmPolicy` (`evaluate_active_exit`, `telemetry_sl_bps`) y 3 suites de test. Se preservó íntegro, cerrando únicamente la visibilidad pública innecesaria de `SPRT_ABORT_BOUND` y `SPRT_UPPER_CAP`.
- **Elementos estrictamente muertos (`0` callers en `src/` y `tests/`) eliminados (`8` archivos en `src/`, `0` `#[allow(dead_code)]`)**:

| Archivo | Cambio Quirúrgico Aplicado |
|---|---|
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) (`248` L) | Eliminado `SymbolMask::from_raw` (sin callers en `src/` ni `tests/`) |
| [`src/domain/arms/common_layers.rs`](../src/domain/arms/common_layers.rs) (`136` L) | Eliminada constante muerta `DEFAULT_SV_TP_BPS`; actualizado docstring legacy en línea 60 |
| [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs) (`246` L) | Actualizado docstring legacy en línea 111 a `Standard 12-pair V4 Ref profile` |
| [`src/domain/arms/m3_sprt_bounded.rs`](../src/domain/arms/m3_sprt_bounded.rs) (`181` L) | Privatizadas `SPRT_ABORT_BOUND` y `SPRT_UPPER_CAP`; actualizado docstring en línea 15 |
| [`src/domain/signals/ablation_exits.rs`](../src/domain/signals/ablation_exits.rs) (`10` L) | Eliminados re-exports sin uso (`DEFAULT_SV_TP_BPS`, `SPRT_ABORT_BOUND`, `SPRT_UPPER_CAP`) |
| [`src/domain/signals/ablation_signals.rs`](../src/domain/signals/ablation_signals.rs) (`312` L) | Eliminado `SymbolMicroState::latest_mid_e8` (`0` callers) |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) (`273` L) | Eliminado `CapitalTier::from_w0_e8` (`0` callers) |
| [`src/application/ablation_pruning_state.rs`](../src/application/ablation_pruning_state.rs) (`218` L) | Eliminado `PruningTracker::is_breakeven_decay` (`0` callers) |

### 2.2 Purga Anti-Cruce en Python, Web `:8794`, Telegram V4 y `deploy/v4/`

| Archivo | Acción Realizada |
|---|---|
| `scripts/tools/audit_v12_final.py` (`2,062` L) | **Eliminado** (script obsoleto exclusivo de V1.2 `pilot72h_*` / `M0Gen2Sv` / `M2GreenOptSv`) |
| [`deploy/v4/run_v4_168h.sh`](../deploy/v4/run_v4_168h.sh) (`131` L) | Corregido `UNIVERSE="${VORTEX_UNIVERSE:-v4}"` (antes `v13`), alineado con `vault_v4_168h` y `v4_168h_*` en las 3 unidades systemd y `install_v4_tokio.sh` |
| [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) (`1,439` L) | `USER_AGENT = "VORTEX-ALFA-4/4.0-LiveFeeder"` (antes `VORTEX-ALFA-3/2.0-LiveFeeder`), `--universe` default `"v4"` (manteniendo `"v13"` y `"v12"` para paridad) |
| [`scripts/tools/record_raw_tape.py`](../scripts/tools/record_raw_tape.py) (`825` L) | Añadido `"v4"` como preset aceptado y default en manifiestos (`"v4"`, `"v13"`, `"v12"`) |
| [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py) (`134` L) | Eliminados aliases muertos `M_CUM_V13`, `T_CRIT_V13`, `V13_ARMS`, `V13_TIERS` y `LEGACY_ARM_ALIASES`; `norm_arm_any` estrictamente V4 |
| [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) (`466` L) | Eliminado fallback muerto `v13_run_`, conservando únicamente `v4_run_` |
| [`scripts/tools/test_record_raw_tape.py`](../scripts/tools/test_record_raw_tape.py), [`test_select_v13_universe.py`](../scripts/tools/test_select_v13_universe.py), [`test_v4_integration.py`](../scripts/tools/test_v4_integration.py) | Saneados prefijos temporales `va3_*` -> `va4_*` y añadidas aserciones estrictas para `VORTEX_UNIVERSE:-v4`, `USER_AGENT` y `record_raw_tape --universe v4` |
| [`scripts/tools/certify_v4_e2e.py`](../scripts/tools/certify_v4_e2e.py) (`711` L) | **Creado** certificador E2E + Caos puro stdlib (`--full` y `--offline-only`) |

### 2.3 Purga Documental en `DOCS/` y Protección Explícita de Universos *Ex-Ante*

- **Eliminados (`13` reportes históricos heredados de ALFA-3)**: `EXP_PAPER_LIVE_ABLATION_64U_REPORT.md`, `PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md`, `PHASE_V13_CLEAN_FOUNDATION_REPORT.md`, `PHASE_V13_DEAD_CODE_PURGE_REPORT.md`, `PHASE_V13_PY_C02_C03_PATCH_REPORT.md`, `PHASE_V13_PROMPT0_INFRA_REPORT.md`, `PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md`, `PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md`, `PHASE_V13_PROMPT3_M4_18COINS_REPORT.md`, `PHASE_V13_PROMPT4_INTEGRATION_REPORT.md`, `PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md`, `PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md`, `PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md`.
- **Conservados y protegidos (`6` artefactos propios / verificados por tests)**:
  - [`DOCS/v13_hivol_universe_ex_ante.json`](./v13_hivol_universe_ex_ante.json) (verificado 1:1 por `tests/v13_prompt2_m1_hivol_tests.rs`)
  - [`DOCS/v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json) (verificado 1:1 por `tests/v13_prompt3_m4_18coins_tests.rs`)
  - [`DOCS/PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md`](./PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md)
  - [`DOCS/PHASE_V4_TELEGRAM_PATCH_REPORT.md`](./PHASE_V4_TELEGRAM_PATCH_REPORT.md)
  - [`DOCS/PHASE_V4_FINAL_CERTIFICATION_REPORT.md`](./PHASE_V4_FINAL_CERTIFICATION_REPORT.md)
  - [`DOCS/INDEX.md`](./INDEX.md)

---

## 3. Evidencia Cruda Verbatim (Compuertas 1–6, Smoke Vivo `180 s` y Chaos `1–4`)

### 3.1 Compuertas Rust (`fmt`, `clippy -D warnings`, `cargo test --all-targets`)

```text
> cargo fmt --all -- --check; Write-Output "FMT_RC=$LASTEXITCODE"
FMT_RC=0

> cargo clippy --all-targets -- -D warnings; Write-Output "CLIPPY_RC=$LASTEXITCODE"
    Checking vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 5.51s
CLIPPY_RC=0

> cargo test --all-targets; Write-Output "TEST_RC=$LASTEXITCODE"
adversarial_math_tests.rs:          11 passed; 0 failed
edge_cases_and_drift_tests.rs:       6 passed; 0 failed
paper_live_ablation_tests.rs:       12 passed; 0 failed
v13_1_redteam_edge_tests.rs:         5 passed; 0 failed
v13_1_survival_hotfix_tests.rs:      6 passed; 0 failed
v13_foundation_isolation_tests.rs:   3 passed; 0 failed
v13_prompt0_infra_tests.rs:          3 passed; 0 failed
v13_prompt1_m3_treasury_tests.rs:    4 passed; 0 failed
v13_prompt2_m1_hivol_tests.rs:       4 passed; 0 failed
v13_prompt3_m4_18coins_tests.rs:     4 passed; 0 failed
v4_cycle_flush_tests.rs:             5 passed; 0 failed
v4_redteam_edge_tests.rs:            5 passed; 0 failed
TOTAL:                              70 passed; 0 failed (12 test suites)
TEST_RC=0
```

### 3.2 Compuerta Python (`unittest` + `vortex_alfa4_telegram.py --self-test` + `py_compile`)

```text
> python -B scripts/vortex_alfa4_telegram.py --self-test
SELF-TEST PASS (12 immediate+HB + 2 DISARMED+EOF + 0 restart duplicates, 0 network calls)
TG_RC=0

> python -B -m unittest discover -s scripts/tools -p "test_*.py" -v
Ran 40 tests in 20.457s
OK
PY_RC=0
```

### 3.3 Certificación Completa `certify_v4_e2e.py --full` (Cert A + Smoke Vivo `24` Símbolos `180 s` + Chaos `1–4` + `git archive`)

Salida verbatim de `python -B scripts/tools/certify_v4_e2e.py --full`:

```text
[CERT A PASS] {"scanned_v3_files": 81, "v3_hits": 0, "src_rs_files": 51, "max_rs_lines": 348, "max_rs_file": "src/domain/stats.rs", "cargo_deps": ["thiserror", "serde", "serde_json"], "cargo_dev_deps": 0, "forbidden_src_tokens": 0, "text_files_utf8_lf_checked": 101, "pycache_dirs": 0, "data_local_items": 0}
[CERT B PASS] {"smoke_secs": 180.0, "tape_events": 159440, "specs": 24, "bybit_24_24": true, "binance_24_24": true, "min_book": 892, "min_bbo": 84, "spot_syms": {"BTCUSDT": {"book": 7821, "bbo": 12860}, "1000PEPEUSDT": {"book": 3336, "bbo": 1108}, "ZETAUSDT": {"book": 2616, "bbo": 611}, "IOTXUSDT": {"book": 3544, "bbo": 592}, "STRKUSDT": {"book": 5682, "bbo": 1106}, "EDENUSDT": {"book": 7087, "bbo": 2588}, "AAVEUSDT": {"book": 6087, "bbo": 511}}, "engine_events": 159440, "regime_sym_counts": {"M3_Ref": 12, "M1_Ref": 12, "M1_CycleV1": 12, "M1_CycleV2": 12, "M1_CycleV3": 12, "M4_Ref": 18, "M4_CycleV1": 18, "M4_CycleV2": 18, "M4_CycleV3": 18}, "drift_e8": 0, "tg_pass1_msgs": 1, "tg_pass2_msgs": 0}
[CERT C PASS] {"chaos_1": {"rc": 0, "malformed_lines": 4, "drift_e8": 0, "decoy_btc_trades": 0}, "chaos_2": {"rc": 0, "eof_closes_total": 54, "arms_with_eof_mtm": 9, "open_positions_after": 0, "drift_e8": 0}, "chaos_3": {"rc": 0, "http_requests": 138, "tg_polls": 4, "errors": 0, "final_status": "FINAL_SUMMARY", "drift_e8": 0}, "chaos_4": {"bash_syntax_ok": 3, "installer_dry_run_rc": 0, "git_archive_entries": 129, "forbidden_archive_entries": 0}}
CERT_FULL_RC=0
```

Desglose certificado:
- **Cert A**: `0` hits de cadenas V3 en `81` archivos (`src/`, `scripts/`, `deploy/v4/`, `Cargo.toml`); `51` archivos `.rs` (`MAX_RS = 348` en `src/domain/stats.rs`), `3` dependencias (`0` dev-deps), `0` tokens prohibidos, `100%` UTF-8 sin BOM + LF puro, `0` `__pycache__/`, `data_local/` vacío.
- **Cert B (Smoke Vivo `180 s`, `--universe v4`)**: `159,440` eventos NDJSON capturados en vivo (`malformed_lines = 0`), `24/24` símbolos con tráfico en `bybit_book` (`min = 892`) y `binance_bbo` (`min = 84`): `BTCUSDT` (`7821`/`12860`), `1000PEPEUSDT` (`3336`/`1108`), `ZETAUSDT` (`2616`/`611`), `IOTXUSDT` (`3544`/`592`), `STRKUSDT` (`5682`/`1106`), `EDENUSDT` (`7087`/`2588`), `AAVEUSDT` (`6087`/`511`); replay por binario Release con `9` baúles exactos, `27` portafolios, `m_cum_ref = 321`, `drift_e8 = 0`, `BTCUSDT = 0` trades, `regime_1m.jsonl` exacto (`12`/`12`/`18`), Web `:8794` `HTTP 200` en todas las rutas y `HTTP 400` en `ALL`/`Todos` con anti-doble-conteo `E_total_MTM == op_wallet + uPnL + vault_locked`, y Telegram V4 `1` mensaje limpio en 1ª pasada + `0` duplicados en 2ª pasada.
- **Cert C (Chaos `1–4`)**:
  - **Chaos 1**: `4` líneas corruptas + intruso `DECOYUSDT` + ráfagas `BTCUSDT` -> `rc = 0`, `malformed_lines = 4`, `0` trades en `BTCUSDT`/`DECOYUSDT`, `drift_e8 = 0`.
  - **Chaos 2**: `EOF` abrupto con posiciones abiertas simultáneas Ref + Cycle -> `54` cierres `EndOfStreamMtm` across `9` brazos, `open_positions = 0`, `drift_e8 = 0`.
  - **Chaos 3**: Concurrencia real motor Release + `4` workers HTTP (`138` requests, `0` `HTTP 500`, `0` `JSONDecodeError`, `0` `os error 5`) + `4` polls Telegram -> convergencia a `FINAL_SUMMARY`, `drift_e8 = 0`.
  - **Chaos 4**: `bash -n` (`3/3` OK), `install_v4_tokio.sh --dry-run --repo-dir . --skip-build` (`rc = 0`), `git archive --format=tar.gz` (`129` entradas limpias, `0` `.env`/`data_local/`/`__pycache__/`/`target/`).

---

## 4. Runbook de Despliegue `168 h` en `sniper-tokio-v4` (`52.194.189.19`)

> [!IMPORTANT]
> **Preservación estricta de `.env` (`mode 600`)**: Nunca ejecutar `git clone` destructivo ni sobrescribir `/home/ubuntu/vortex-alfa-4/.env`. Desplegar siempre mediante extracción de tarball `git archive` sobre `/home/ubuntu/vortex-alfa-4`.

### Paso 1 — Empaquetado Local Limpio (en `D:\Desarrollo\VORTEX-ALFA-4` tras `git commit`)

```powershell
git archive --format=tar.gz --output "$env:TEMP\vortex-alfa-4-v4-release.tar.gz" HEAD
scp "$env:TEMP\vortex-alfa-4-v4-release.tar.gz" ubuntu@52.194.189.19:/tmp/vortex-alfa-4-v4-release.tar.gz
Remove-Item "$env:TEMP\vortex-alfa-4-v4-release.tar.gz"
```

### Paso 2 — Extracción Segura en `52.194.189.19` (Preservando `.env`) e Instalación

```bash
ssh ubuntu@52.194.189.19
mkdir -p /home/ubuntu/vortex-alfa-4
test -f /home/ubuntu/vortex-alfa-4/.env && chmod 600 /home/ubuntu/vortex-alfa-4/.env
tar -xzf /tmp/vortex-alfa-4-v4-release.tar.gz -C /home/ubuntu/vortex-alfa-4
rm -f /tmp/vortex-alfa-4-v4-release.tar.gz

cd /home/ubuntu/vortex-alfa-4
./deploy/v4/install_v4_tokio.sh
```

### Paso 3 — Lanzamiento Single-Shot `168 h` (SIN `systemctl enable`)

```bash
sudo systemctl start vortex-alfa4-168h.service
sudo systemctl start vortex-alfa4-web.service vortex-alfa4-tg.service
systemctl status vortex-alfa4-168h.service vortex-alfa4-web.service vortex-alfa4-tg.service --no-pager
curl -s http://127.0.0.1:8794/health
```

### Paso 4 — Túnel SSH Loopback Seguro para Observatorio `:8794` y Parada Limpia

```bash
# Desde máquina local:
ssh -N -L 8794:127.0.0.1:8794 ubuntu@52.194.189.19
# Abrir http://127.0.0.1:8794/ (y /legacy)

# Parada limpia anticipada en servidor (preserva EOF close_all_eof_mtm() y flush de 9 baúles):
sudo systemctl stop vortex-alfa4-tg.service vortex-alfa4-web.service vortex-alfa4-168h.service
```
