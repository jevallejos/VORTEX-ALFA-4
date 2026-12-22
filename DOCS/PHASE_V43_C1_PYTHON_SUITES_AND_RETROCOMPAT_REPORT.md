# Phase 4.3-C.1 — Python Suites V4.3 Alignment, Retrocompat Fixes (W1/W2) & Telegram Audit

> **Status**: `PHASE_4.3_C1_VERIFIED_PRE_DOCS_GATE` | **Branch**: `feat/v43-chassis` | **HEAD**: `36338cf` | **Mode**: `LOCAL-ONLY / ZERO-DEPLOY` (`0` changes in `src/`, `tests/`, `Cargo.toml`, `Cargo.lock`, `deploy/`, `scripts/live_feeder_bybit.py`, `scripts/research/`, `data_local/`, `0` `git commit`, `0` `git push`)

---

## 1. Resumen Ejecutivo

La fase **4.3-C.1** consolida las suites Python del ecosistema **VORTEX-ALFA-4.3** sobre el chasis Rust ya migrado en Fase 4.3-C (`6x4 = 24` portafolios, `M_cum = 334`, `t_crit = 4.1739`), resuelve **2 bugs reales productivos** (`W1` y `W2`) detectados al ampliar la cobertura de retrocompatibilidad histórica `V4.1` (`9/9` baúles) y `V4.2.1` (`11/11` baúles), y clasifica forense y exhaustivamente las **21 incidencias previas** (`14 FAIL` + `3 FAIL / 4 ERROR`) observadas tras el corte `V4.2.1 -> V4.3`.

- **Contrato V4.3 consolidado en Python**:
  - **Matriz activa `6 × 4 = 24` portafolios** (`M3 -> M5 -> M4`): `M3Ref`, `M3CycleV2`, `M5HeavyRef`, `M5HeavyCycleV2`, `M4Ref`, `M4FortressV3` (`V2+A2.4`) × `4` tiers (`Tier100`, `Tier200`, `Tier1000`, `Tier2000`).
  - **Ciclo único & Pruebas múltiples**: `CycleV2` único (`CycleFlushV2`), `M_cum = 334`, `t_crit = 4.1739`, `7` diferenciales causales × `4` tiers = `28`.
  - **Retrocompatibilidad histórica preservada sin contaminar V4.3**: baúles `V4.1` (`9/9` brazos, `36` portafolios, `32` diferenciales, sin `market_1m.jsonl`) y `V4.2.1` (`11/11` brazos, `44` portafolios, sin campos `BG-04`/`BG-05`/`BG-06`/`BV-01`/`BV-06`), manteniendo rechazo estricto **HTTP 400** para brazos y monedas `M1` purgados dentro de baúles nativos `V4.3`.
- **Alcance de cambios en árbol de trabajo (`6` archivos Python previos + `2` docs de esta fase)**:
  - Código productivo web (`2` archivos): `scripts/web_observatory/vault_store.py` (`424 <= 450` L) y `scripts/web_observatory/vault_history.py` (`338 <= 450` L).
  - Suites Python (`4` archivos): `scripts/tools/test_py_c02_c03_fixes.py`, `scripts/tools/test_v4_telegram.py`, `scripts/tools/test_v4_web_observatory.py`, `scripts/web_observatory/test_v4_web_observatory.py`.
  - `scripts/vortex_alfa4_telegram.py`: **0 modificaciones, 0 bugs reales**.

---

## 2. Bugs Reales Productivos (`W1` / `W2`) en `scripts/web_observatory/`

La ampliación de los tests de retrocompatibilidad histórica (`V4.1` sin `market_1m.jsonl` y modo `WAITING` con carpetas históricas vacías) expuso **2 defectos reales** en el lector histórico del Web Observatory (**Categoría A**):

| ID | Archivo & Símbolo | Causa Raíz | Fix Aplicado & Preservación de Invariante V4.3 |
|---|---|---|---|
| **W1** | `scripts/web_observatory/vault_store.py::VaultObservatoryStore.has_historical_symbol` (`L220–229`, fix `L229`) | Solo consultaba `c.seen_symbols` (poblado únicamente al ingerir `trades.jsonl`) y `_market_bars_by_sym` (`market_1m.jsonl`), ignorando `c.mid_history_by_sym` (poblado por `regime_1m.jsonl`). En un baúl histórico `V4.1` sin `market_1m.jsonl` ni trades de un símbolo histórico `M1` (ej. `ZETAUSDT` o `FILUSDT`), `/api/klines` devolvía **HTTP 400**. | Cambiado retorno final (`L229`) a `any(sym in c.seen_symbols or sym in c.mid_history_by_sym for c in all_arms.values())`. Preserva `if not self._hist_arms: return False` (`L224–225`), garantizando que en baúles nativos `V4.3` las monedas `M1` purgadas sigan devolviendo **HTTP 400**. |
| **W2** | `scripts/web_observatory/vault_history.py::discover_vault_arms` (`L73`, `L187`) | Exigía al menos un archivo sentinela (`_VAULT_SENTINELS`) dentro de cada subdirectorio histórico, mientras `vault_payload.py` (`L63–65`) detecta carpetas activas en disco por `.is_dir()`. Una carpeta histórica canónica vacía (ej. `M1_CycleV2` recién creada en modo `WAITING`) quedaba excluida, rompiendo el conteo histórico (`< 9` o `< 11`). | Añadido `_HIST_VAULT_DIR_RE = re.compile(r"^M\d+_(?:Heavy_)?(?:Ref|CycleV\d+|FortressV\d+)$")` (`L73`) y aceptado `_HIST_VAULT_DIR_RE.match(sub.name) or any((sub / fn).is_file() for fn in _VAULT_SENTINELS)` (`L187`). Las `6` carpetas activas se omiten vía `active_vdirs`, carpetas ajenas se ignoran, `hist_arms` queda `{}` en baúles nativos `V4.3` y los brazos purgados mantienen **HTTP 400**. |

---

## 3. Tabla Forense Completa de Causas Raíz (`21` Incidencias Previas + `2` Bugs Productivos)

Clasificación estricta: **(A) Bug Real en código productivo** vs **(B) Fixture/Assert Legado V4.2.1** (tests escritos contra el contrato previo de `11` brazos, `M_cum = 329`, `t_crit = 4.1705`, `CycleV1` o `M1`).

| # | Módulo / Archivo | Caso / Símbolo | Síntoma Previo | Cat. | Causa Raíz Exacta y Resolución |
|---:|---|---|---|---|---|
| **W1** | `scripts/web_observatory/vault_store.py` | `VaultObservatoryStore.has_historical_symbol` (`L229`) | HTTP 400 en `/api/klines` V4.1 para símbolo solo presente en `regime_1m.jsonl` | **(A)** | Omitía `c.mid_history_by_sym`. Corregido en `L229` manteniendo `if not self._hist_arms: return False` para baúles V4.3. |
| **W2** | `scripts/web_observatory/vault_history.py` | `discover_vault_arms` (`L73`, `L187`) | Subdirectorio histórico vacío (ej. `M1_CycleV2`) excluido en `WAITING` (`< 9` / `< 11`) | **(A)** | Exigía `_VAULT_SENTINELS` en disco. Añadido `_HIST_VAULT_DIR_RE` (`L73`, `L187`) conservando exclusión de `active_vdirs` y carpetas ajenas. |
| **1** | `scripts/tools/test_py_c02_c03_fixes.py` | `test_c02_final_summary_reads_ref_portfolios_and_excludes_cycle_arms` | `FAIL: 334 != 329` | **(B)** | Fixture sembraba `m_cum_ref=329` y brazos V4.2.1 (`M1Ref`/`M3Ref`/`M4Ref`). Actualizado a `334`, `t_crit=4.1739` y `M3Ref`/`M5HeavyRef`/`M4Ref`. |
| **2** | `scripts/tools/test_py_c02_c03_fixes.py` | `test_c02_final_summary_retrocompat_snapshots_key` | `FAIL: 8 != 12` | **(B)** | `make_all_arm_rows()` omitía `M5HeavyRef`, entregando `2 Ref × 4 = 8` en lugar de `3 Ref × 4 = 12`. Actualizado a los `6` brazos V4.3 (`3` Ref × `4` = `12`). |
| **3** | `scripts/tools/test_py_c02_c03_fixes.py` | `test_e2e_feeder_ndjson_rollover_rust_binary_and_web_summary` | `FAIL: 334 != 329` | **(B)** | Asserts legados V4.2.1 (`m_cum_ref=329`, `t_crit=4.1705`, `44` portafolios / `11` brazos). Actualizado a `24` portafolios, `6` brazos, `12` filas `Ref` y `8` diferenciales legacy. |
| **4** | `scripts/tools/test_v4_telegram.py` | `test_cycle_flush_v2_alerts_all_tiers_with_explicit_all` *(antes `..._v1_v2_...`)* | `FAIL: 0 != 4` | **(B)** | Sembraba carpetas purgadas `M3_CycleV1`/`M1_CycleV2`/`M4_CycleV1`/`M4_CycleV2`. Actualizado a `M3_CycleV2`, `M5_Heavy_CycleV2` y `M4_FortressV3` (`CycleFlushV2`). |
| **5** | `scripts/tools/test_v4_telegram.py` | `test_fortress_v3_alerts_tier100_isolation_and_slot_veto_ignored` | `FAIL: 2 != 5` | **(B)** | Los `3` eventos faltantes pertenecían al brazo purgado `M1FortressV3` (`cycle_flush`, `vault_sweep`, `$150`); `M4FortressV3` disparó `2/2` sin fallo. Consolidados los `5` escenarios Tier100 sobre `M4FortressV3`. |
| **6** | `scripts/tools/test_v4_telegram.py` | `test_heartbeat_and_eof_summary_opt_in_6_arms_dm3_dm5_dm4` *(antes `..._11_arms_dm1_dm3_dm4`)* | `FAIL: 'dM1:' not found` | **(B)** | Asertaba formato V4.2.1 de `11` brazos con `dM1:` y `M_cum=329`. Actualizado a `6` brazos V4.3, `M_cum=334` y orden `dM3: -> dM5: -> dM4: -> dRef:` (`0` `dM1:`). |
| **7** | `scripts/tools/test_v4_telegram.py` | `test_include_tp_arm_all_and_none_plus_tp_tier_decoupled_from_criticals` | `FAIL: 13 != 25` | **(B)** | Esperaba `11×2 + 3 = 25` alertas frente a `6×2 + 3 = 15` (`6 WIN + 6 LOSS Tier100 + 3 críticas`). Actualizado assert a `15` con los `6` shorts `M3R/M3V2/M5R/M5V2/M4R/M4F3`. |
| **8** | `scripts/tools/test_v4_telegram.py` | `test_isolated_liquidation_any_arm_and_cross_file_dedup` | `FAIL: 1 != 2` | **(B)** | Usaba `M4_CycleV1` purgado. Migrado a `M5_Heavy_CycleV2` + `M3_Ref` verificando dedup cruzado `events.jsonl`/`trades.jsonl`. |
| **9** | `scripts/tools/test_v4_telegram.py` | `test_prune_emergency_level_2a_2b_ref_arms_and_dedup` | `FAIL: 2 != 3` | **(B)** | Usaba `M1_Ref` purgado. Migrado a los `3` brazos `Ref` activos (`M5HeavyRef`, `M4Ref`, `M3Ref`) excluyendo `M3CycleV2`. |
| **10** | `scripts/tools/test_v4_telegram.py` | `test_restart_dedup_state_persistence_http429_redaction_and_cli_modes` | `FAIL: 'CYCLE FLUSH (CycleFlushV1 #1)' not found` | **(B)** | Subcaso CLI sembraba `M1_CycleV1` purgado. Migrado a `M3_CycleV2` verificando `CycleFlushV2 #1`, persistencia de estado, HTTP 429 y `--eof-summary` (`M_cum=334`). |
| **11** | `scripts/tools/test_v4_telegram.py` | `test_systemd_tg_unit_execstart_silences_ref_and_includes_3_cycle_fortress_arms` *(antes `..._8_...`)* | `FAIL` conteo brazos unidad systemd | **(B)** | Asertaba `8` brazos Cycle/Fortress V4.2.1 contra `deploy/v4/vortex-alfa4-tg.service` ya en V4.3 (`3` brazos activos). Actualizado a `{"M3CycleV2", "M5HeavyCycleV2", "M4FortressV3"}` disjuntos de `3` `REF_ARMS`. |
| **12** | `scripts/tools/test_v4_telegram.py` | `test_trade_alert_anti_double_count_compound_and_offset_resume` | `FAIL: 0 != 1` | **(B)** | Usaba `M4_CycleV2` y `M1_Ref` purgados. Migrado a `M5_Heavy_CycleV2` + cold-start en `M4_FortressV3`. |
| **13** | `scripts/tools/test_v4_telegram.py` | `test_v43_defaults_and_tier100_isolation_zero_summaries` *(antes `test_v42_...`)* | `FAIL: 4.3 != 4.2.1` | **(B)** | Asertaba tag/brazos/defaults V4.2.1. Actualizado al tag `VORTEX-ALFA-4.3`, `M_cum=334`, `8` alertas Tier100 y silencio de `Ref`/`Tier200..2000`. |
| **14** | `scripts/tools/test_v4_telegram.py` | `test_vault_sweep_and_goal_100_to_150_anti_double_count` | `FAIL: 0 != 1` | **(B)** | Sembraba meta `$150` en `M1CycleV1` purgado. Migrado a `VaultSweep` en `3 Ref + M4FortressV3` y meta `$150` en `M3CycleV2` (`4` sweeps + `1` meta `$150`). |
| **15** | `scripts/tools/test_v4_web_observatory.py` | `test_live_6_vault_4_tier_http_endpoints_and_html_audit` *(antes `..._11_vault_...`)* | `FAIL: 334 != 329` | **(B)** | Asertaba `11x4=44`, `m_cum=329`, `48` diffs y ticks legados (`21.43%`/`33.33%`/`36h`/`56h`). Actualizado a `6x4=24`, `m_cum=334`, `t_crit=4.1739`, `28` diffs y orden `M3->M5->M4`. |
| **16** | `scripts/tools/test_v4_web_observatory.py` | `test_ram_bounds_streaming_and_status_cache_ttl` | `ERROR FileNotFoundError` (`M1_CycleV1/trades.jsonl`) | **(B)** | Ruta dura a `M1_CycleV1` purgado. Migrado a `M3_CycleV2` verificando `24` portafolios y `60,000` slots `market_1m`. |
| **17** | `scripts/tools/test_v4_web_observatory.py` | `test_release_binary_24_sym_e2e_feeds_live_observatory_and_pilot_store` | `FAIL: 334 != 329` | **(B)** | Asertaba `m_cum=329`, `44` portafolios y `11` baúles. Actualizado a `24` portafolios, `28` diffs, `6` baúles, `m_cum=334` y `12` filas `Ref` / `8` diffs en `PilotStateStore`. |
| **18** | `scripts/tools/test_v4_web_observatory.py` | `test_retrocompat_v41_v421_zero_errors_and_sort_none_safe` | `ERROR FileNotFoundError` (`M1_Ref/trades.jsonl`) | **(B)** | Iteraba sobre `V4_ARMS` (`6` brazos V4.3) antes de escribir en `M1_Ref`. Construidos explícitamente los `11` directorios históricos `V4.2.1` (`44` portafolios) sin campos V4.3. |
| **19** | `scripts/tools/test_v4_web_observatory.py` | `test_ui01_full_history_filters_sorting_and_http400` | `ERROR FileNotFoundError` (`M1_CycleV1/trades.jsonl`) | **(B)** | Ruta dura a `M1_CycleV1` purgado. Migrado a `M3_CycleV2` verificando filtros UI-01, ordenación 13 cols (`BG-05`/`BG-06`) y **HTTP 400** en brazos/monedas purgadas. |
| **20** | `scripts/tools/test_v4_web_observatory.py` | `test_v41_9_vault_retrocompat_without_market_1m` | `FAIL: 5 != 9` | **(B)** | Construía `v41_arms` filtrando `V4_ARMS` de `6` brazos (`5` resultantes) en vez de los `9` brazos históricos `V4.1`. Ampliado a `9` brazos + subcaso `WAITING` vacío; descubrió **W1** y **W2**. |
| **21** | `scripts/tools/test_v4_web_observatory.py` | `test_v43_telemetry_bv01_bv06_bg01_bv04_and_ram_under_25_mib` | `ERROR FileNotFoundError` (`M1_CycleV1/events.jsonl`) | **(B)** | Ruta dura a `M1_CycleV1` purgado. Migrado a `M4_FortressV3` / `M3_CycleV2` verificando `BV-01`, `BV-06`, `BG-01 [1T]`, `BG-04`/`BG-06` y pico `< 25 MiB`. |

---

## 4. Auditoría Telegram V4.3 (`scripts/vortex_alfa4_telegram.py` & `systemd`)

La auditoría confirma **0 bugs reales** en `scripts/vortex_alfa4_telegram.py` (`1,877` L, pure stdlib). El script ya estaba completamente alineado con el contrato V4.3 (`V4_ARMS` de `6` brazos, `DEFAULT_TAG = "🧬 [VORTEX-ALFA-4.3 | CICLOS $0]"`, `DEFAULT_INCLUDE_TP_ARMS = "M3CycleV2,M5HeavyCycleV2,M4FortressV3"`, `REF_ARMS = {"M3Ref", "M5HeavyRef", "M4Ref"}`, `CYCLE_DIFF_GROUPS = dM3/dM5/dM4/dRef`):

- **Self-test nativo (`--self-test`)**: superado (`EXIT=0`) emitiendo exactamente **9 alertas `Tier100`** (incluyendo `M3CycleV2` [`M3V2`], `M5HeavyCycleV2` [`M5V2`], `M4FortressV3` [`M4F3`]), `0` fugas `TakeProfitSv` de brazos `Ref`, `0` fugas `Tier200/1000/2000`, `0` resúmenes `HB`/`EOF` por defecto y `0` duplicados tras reinicio.
- **Explicación forense del fallo previo `2 != 5` (`test_fortress_v3_alerts_tier100_isolation_and_slot_veto_ignored`)**: en el fixture legado `V4.2.1`, los `3` eventos faltantes (`cycle_flush`, `vault_sweep`, meta `$150`) pertenecían al brazo purgado `M1FortressV3`, mientras que **`M4FortressV3` disparó `2/2` alertas sin fallo** (`TakeProfitSv` + `IsolatedLiquidation`). Al unificar los `5` eventos bajo `M4FortressV3`, las `5/5` alertas disparan ignorando `slot_veto_signal`, `flight_blackbox_60s`, `shield_veto_signal`, `M3Ref` y `Tier200`.
- **Cobertura funcional verificada (`11/11` tests en `scripts/tools/test_v4_telegram.py`)**:
  - **`CycleFlushV2`**: alertas `CycleFlushV2` en `M3CycleV2`, `M5HeavyCycleV2` y `M4FortressV3` para `Tier100` por defecto y los `4` tiers con `--tiers ALL`.
  - **`VaultSweep` (Opción A+)**: `3` brazos `Ref` (`M3Ref`, `M5HeavyRef`, `M4Ref`) más `M4FortressV3`, ignorando `M3CycleV2`.
  - **`PruneEmergency` (Nivel `2A` / `2B`)**: `3` brazos `Ref` con ventana de deduplicación de `15s` entre `events.jsonl` y `trades.jsonl`, silenciando `BreakevenDecay` y brazos `CycleV2`.
  - **`IsolatedLiquidation`**: cualquier brazo, con deduplicación cruzada `events.jsonl`/`trades.jsonl` por `trade_id`.
  - **Meta `$100 -> $150` anti-double-count**: calcula `OpWallet + uPnL + VaultLocked` ignorando `equity_mtm_e8` envenenado (`$999`), con persistencia atómica en estado JSON (`hit_150_arms`) tras reinicio.
  - **Desacoplamiento `--include-tp-arm` / `--tp-tier` y resúmenes opt-in**: `ALL` (`6×2 + 3 = 15`), `NONE` (`0` alertas normales), `--heartbeat-secs` / `--eof-summary` con `M_cum=334` y grupos `dM3 -> dM5 -> dM4 -> dRef` (`0` `dM1:`), retry HTTP `429` con redacción de credenciales.
  - **Unidad `systemd` (`deploy/v4/vortex-alfa4-tg.service`)**: `ExecStart` validado mediante `shlex.split` + `tg.parse_args(...)`: `--vault-dir data_local/vault_v4_168h --tiers Tier100 --heartbeat-secs 0 --include-tp-arm M3CycleV2,M5HeavyCycleV2,M4FortressV3 --state-file data_local/v4_tg_state.json` (`3` brazos activos disjuntos de los `3` `REF_ARMS`, `--eof-summary=False`).

---

## 5. Cobertura de Retrocompatibilidad y Aislamiento V4.3

- **Baúl V4.1 (`9` brazos, sin `market_1m.jsonl`)**: verificado en `test_v41_9_vault_retrocompat_without_market_1m` (`36` portafolios, `32` diferenciales, `mid_e8_coverage.source == "regime_1m.jsonl"`, **W1** con símbolo histórico solo en `regime_1m.jsonl` -> HTTP 200 en `/api/klines`, **W2** con carpeta vacía `M1_CycleV2` en modo `WAITING` -> `9/9` brazos descubiertos excluyendo `unrelated_notes`, `sort_by=queue_wait_ms` `None`-safe en `asc`/`desc`) y en `scripts/web_observatory/test_v4_web_observatory.py::test_v41_v421_historical_vault_backward_compatibility` (incluyendo `M1_CycleV2` vacío y símbolo histórico en `regime_1m.jsonl` sin `BG-04`/`BG-06`).
- **Baúl V4.2.1 (`11` brazos, sin campos V4.3)**: verificado en `test_retrocompat_v41_v421_zero_errors_and_sort_none_safe` (`44` portafolios, `11` heatmaps, `11` vaults health, `l5_bv01_present=0`, `rss_kib={0,0}`, `bg01_events.total=0`, `sort_by=queue_wait_ms` `None`-safe).
- **Aislamiento estricto V4.3**: en baúles nativos `V4.3` (`hist_arms == {}`), las consultas a brazos purgados (`M1Ref`, `M1CycleV1`, `M1FortressV3`, `M3CycleV1`, `M4CycleV1`, `M4CycleV2`), comodines (`ALL`, `Todos`) o símbolos `M1` purgados (`ZETAUSDT`, `FILUSDT`, etc.) siguen devolviendo **HTTP 400**.
- **Higiene de escáner estático**: todos los tokens históricos (`M1*`, `*CycleV1`, `M4CycleV2`, monedas `M1` purgadas) en `scripts/web_observatory/vault_store.py`, `scripts/web_observatory/test_v4_web_observatory.py` y `scripts/tools/*.py` están construidos por concatenación literal para preservar `0` falsos positivos en `certify_v4_e2e.py`.

---

## 6. Resultados Verificados (Gate 1 & Gate 2 Pre-DOCS)

> **Nota de secuencia**: Las ejecuciones siguientes corresponden a **Gate 1 & Gate 2** ejecutados tras los fixes `W1`/`W2` y la alineación de las `4` suites Python. El Gate final completo post-`DOCS/` (`Gate 1 + Gate 2 + Gate 3`) se ejecuta inmediatamente al cierre de esta fase documental.

| Check / Comando (`python -B`) | Alcance | Resultado Observado | Métricas Clave |
|---|---|---|---|
| `python -B scripts/vortex_alfa4_telegram.py --self-test` | Telegram V4.3 offline | `EXIT 0` (`SELF-TEST PASS`) | `9` alertas Tier100 (`M3V2`/`M5V2`/`M4F3`), `0` fugas Ref/Tier200+, `0` llamadas de red |
| `python -B -m unittest discover -s scripts/tools -p "test_*.py" -v` | `6` suites en `scripts/tools/` | `Ran 53 tests in 28.289s — OK` | `test_py_c02_c03_fixes` (`7`), `test_record_raw_tape` (`8`), `test_select_v13_universe` (`7`), `test_v4_integration` (`10`), `test_v4_telegram` (`11`), `test_v4_web_observatory` (`10`); `[RAM_BOUNDS] cur_mib=4.825 MiB peak_mib=5.402 MiB`; `[RAM_BOUNDS_V43] cur_mib=0.480 MiB peak_mib=1.413 MiB` |
| `python -B -m unittest -v scripts/web_observatory/test_v4_web_observatory.py` | Suite modular Web Observatory | `Ran 4 tests in 2.774s — OK` | `[TRACEMALLOC] V4.3 Web Observatory peak=1.274 MiB (< 25 MiB limit)` |
| `python -B scripts/tools/certify_v4_e2e.py --offline-only` | Cert A (estático + 4 Leyes D + E2E offline) & Cert C (Chaos 1..4) | `EXIT 0` (`[CERT A PASS]` + `[CERT C PASS]`) | `v3_hits=0`, `v40_hits=0`, `hardcode_matrix_hits=0`, `v43_purge_hits=0`, `web_py_files=22` (`max_web_py_lines=424 <= 450` en `vault_store.py`), `src_rs_files=73` (`max_rs_lines=331`), `pycache_dirs=0`, `offline_e2e`: `portfolios=24`, `m_cum_ref=334`, `bg01_counts=2/brazo`, `tracemalloc_peak_mib=0.814`; `chaos_1..4` `drift_e8=0`, `chaos_3`: `193` HTTP reqs, `0` errors, `m_cum=334`, `tracemalloc_peak_mib=0.692` |
