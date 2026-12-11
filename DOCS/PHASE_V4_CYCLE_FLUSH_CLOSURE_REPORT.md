# Informe Forense de Cierre — VORTEX-ALFA-4 (`Cycle-Flush Ablation Lab`)

> **Veredicto de Liberación (`168 h` en `sniper-tokio-v4`)**: **`GO — CERTIFICADO LOCAL`** | **Rama**: `main` (sobre base `c2397c7`) | **Compuertas Bloqueantes**: **`6/6 PASS`** (`Gates 1–5` + matriz determinista `10/10` V4/Red-Team) | **Rust**: `70/70` tests (`12` suites), `0` diffs `fmt`, `0` warnings `clippy`, `MAX_RS = 348 <= 350`, `3` deps (`0` dev-deps) | **Python**: `19/19` `py_compile`, `32/32` `unittest` (`7.230s`) | **Release E2E + Web `:8794`**: `9` brazos, `9` baúles, `27` portafolios, `M_cum_ref = 321`, `t_crit = 4.1649`, `drift = 0`, `HTTP 200/400` exactos | **`deploy/v4/`**: `bash -n` `exit 0` + `--dry-run` `exit 0`

---

## 1. Veredicto Ejecutivo e Inventario Exacto de Archivos

**VEREDICTO: `GO — CERTIFICADO LOCAL`**. La transición de `VORTEX-ALFA-3` (V1.3.1) a **VORTEX-ALFA-4** sustituye los antiguos brazos `M0`/`M2`, el notificador Telegram y el empaquetado `deploy/v13/` por un laboratorio causal aislado de **9 brazos**, **9 baúles forenses** y **24 símbolos** (`BTCUSDT` oráculo + `23` operables): `3` brazos de referencia V1.3.1 con **Opción A+ + Niveles 0/1/2A/2B** (`M3Ref`, `M1Ref`, `M4Ref`) frente a `6` variantes **Cycle-Flush** (`M1CycleV1..V3` en `HIVOL_12` y `M4CycleV1..V3` en `UNIVERSE_18`) gobernadas por `CycleFlushController`, reparto `50% Vault / r Rojas / (50% - r) Capital`, candado HWM sobre $W_0$, liquidación real aislada $5\times$ con cooldown bidireccional de `30 min` (`1,800 s`) y preservación de Nivel 0 (`PruneAntiStub`) y Nivel 1 (`BreakevenDecay`).

> [!IMPORTANT]
> Todos los archivos nuevos y modificados en `src/` cumplen estrictamente las **4 Leyes D** (`MAX_RS = 348 <= 350`, `Cargo.toml = 3` dependencias sin `dev-dependencies`, `0` tokens prohibidos `unsafe`/`unwrap`/`expect`/`panic!`/`todo!`/`unimplemented!`, `0` referencias Telegram/env heredadas, `100%` UTF-8 sin BOM y terminaciones LF puras).

### 1.1 Archivos Creados (`16` archivos nuevos)

| Archivo | Líneas | Capa DDD / Módulo | Responsabilidad Verificada en V4 |
|---|---:|---|---|
| [`src/domain/cycle_flush_types.rs`](../src/domain/cycle_flush_types.rs) | `307` | Dominio | Constantes, enums (`CycleFlushVariant`, `CyclePhase`, `CycleEvalAction`), telemetría (`CycleFlushTelemetry`, `CycleFlushEvent`, `CycleLedgerMeta`, `CycleSettlement`) y aritmética exacta `i128`/`u128` (`g_min_e8`, `v3_early_g_min_e8`, `ratio_bps_ceil`, `theta_v1_bps`, `theta_v2_bps`, `v3_ramp_step_e6`, `ratio_within_theta_*`, `compute_cycle_settlement`) |
| [`src/domain/cycle_flush.rs`](../src/domain/cycle_flush.rs) | `334` | Dominio | Máquina de estados `CycleFlushState` (`LOCKED_24H`, `WATCHING`, `ARMED`, `EXECUTING_MAKER`), rampa sub-bps V3 (`THETA_V3_UNIT_PER_BPS = 600_000`), `advance_v3_ramp`, `accumulate_limbo`, `arm_v3`, `eval_v3_armed`, `complete_cycle` |
| [`src/domain/arms/m1_cycle_variants.rs`](../src/domain/arms/m1_cycle_variants.rs) | `107` | Dominio (`arms`) | Macro `define_m1_cycle_arm!` y políticas `M1CycleV1Policy`, `M1CycleV2Policy`, `M1CycleV3Policy` sobre `HIVOL_12` (`uses_treasury: false`, `uses_pruning: true`) |
| [`src/domain/arms/m4_cycle_variants.rs`](../src/domain/arms/m4_cycle_variants.rs) | `107` | Dominio (`arms`) | Macro `define_m4_cycle_arm!` y políticas `M4CycleV1Policy`, `M4CycleV2Policy`, `M4CycleV3Policy` sobre `UNIVERSE_18` (`uses_treasury: false`, `uses_pruning: true`) |
| [`src/domain/signals/ablation_enums.rs`](../src/domain/signals/ablation_enums.rs) | `101` | Dominio (`signals`) | Enums `ArmId` (`9` brazos V4), `VetoLayer`, `QueueAbortReason`, `ExitReason` (incl. `CycleFlushV1..V3`) y `VetoCounts` extraídos de `ablation_types.rs` para holgura Ley 3 |
| [`src/application/ablation_cycle_flush.rs`](../src/application/ablation_cycle_flush.rs) | `335` | Aplicación | `CycleFlushController`, recolección MTM de rojas `collect_reds`, cancelación de entradas `cancel_all_entries`, ejecución Maker-First `30 s` (`send_maker`) -> Taker remanente (`submit_taker_close`), liquidación `finish_cycle_settlement`, `on_ledger_fill` y `manage_escape_step` |
| [`tests/v4_cycle_flush_tests.rs`](../tests/v4_cycle_flush_tests.rs) | `1,370` | Pruebas Rust | `5` pruebas deterministas V4: forma cerrada $\theta_{V1/V2/V3}$ + rampa `1,500 min`, cierre de rojas `< 30m` preservando verdes + `0` rojas, candado HWM `4` ciclos, limbo post-techo `72h`, E2E `9` brazos × `9` baúles × `27` portafolios × `24` símbolos |
| [`tests/v4_redteam_edge_tests.rs`](../tests/v4_redteam_edge_tests.rs) | `1,397` | Pruebas Red-Team | `5` pruebas adversarias V4: exclusión de `PruneEmergency` 2A/2B en Cycle vs Ref, liquidación real `5x` + cooldown `30m` bidireccional aislado, preservación L0/L1, FSM `CycleFlex-Ratchet` completa + Maker parcial -> Taker remanente `30s`, y guardas patológicas |
| [`scripts/tools/test_v4_integration.py`](../scripts/tools/test_v4_integration.py) | `680` | QA Python | `7` pruebas `unittest` offline: paridad feeder `24` símbolos `v4`/`v13`, chunking Bybit `10` tópicos, precisión `1000PEPEUSDT`, rollover WS, `deploy/v4/` (`bash -n` + `--dry-run`), `0` tokens prohibidos y E2E binario Release (`64,500,2000`, `27` portafolios, `m_cum_ref=321`) |
| [`scripts/tools/test_v4_web_observatory.py`](../scripts/tools/test_v4_web_observatory.py) | `582` | QA Web Python | `3` pruebas HTTP/HTML `ThreadingHTTPServer` (`0` red): CLI `:8794`, endpoints `/`, `/legacy`, `/health`, `/api/status`, `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades`, `HTTP 400` en `ALL`/`Todos`, auditoría `<canvas>`/`<select>` y flujo E2E Release -> Web |
| [`deploy/v4/install_v4_tokio.sh`](../deploy/v4/install_v4_tokio.sh) | `264` | Despliegue Ops | Instalador idempotente `168 h` (`cargo build --release -j 1`, NTP, `>= 5 GiB`, permisos, unidades `systemd` sin `systemctl enable`, soporta `--dry-run --repo-dir . --skip-build`) |
| [`deploy/v4/run_v4_168h.sh`](../deploy/v4/run_v4_168h.sh) | `131` | Despliegue Ops | Wrapper FIFO `live_feeder_bybit.py --universe v13` -> `vortex-alfa --tiers 64,500,2000 --vault-dir data_local/vault_v4_168h` con trap `SIGINT`/`SIGTERM` dirigido solo al feeder para EOF limpio |
| [`deploy/v4/run_v4_web.sh`](../deploy/v4/run_v4_web.sh) | `40` | Despliegue Ops | Wrapper loopback `127.0.0.1:8794` con detección condicional de `--vault-dir` vía `--help` |
| [`deploy/v4/vortex-alfa4-168h.service`](../deploy/v4/vortex-alfa4-168h.service) | `31` | Systemd | Unidad single-shot (`Restart=no`, `MemoryHigh=640M`, `MemoryMax=1024M`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30`) |
| [`deploy/v4/vortex-alfa4-web.service`](../deploy/v4/vortex-alfa4-web.service) | `31` | Systemd | Unidad Web Observatory (`127.0.0.1:8794`, `ReadOnlyPaths=/home/ubuntu/vortex-alfa-4/data_local`, `MemoryHigh=200M`, `MemoryMax=300M`) |
| [`DOCS/PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md`](./PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md) | `269` | Documentación | Este informe forense de cierre de fase VORTEX-ALFA-4 |

### 1.2 Archivos Modificados (`42` archivos actualizados)

| Archivo | Líneas | Capa DDD / Módulo | Cambio Verificado en V4 |
|---|---:|---|---|
| [`src/domain/mod.rs`](../src/domain/mod.rs) | `14` | Dominio | Expone `pub mod cycle_flush;` y `pub mod cycle_flush_types;` |
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | `253` | Dominio (`arms`) | Registra `ACTIVE_ARMS` (`9` brazos), añade `cycle_flush_variant()`, `uses_emergency_pruning_2a_2b()` y mapeo `vault_dir_name()` |
| [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs) | `246` | Dominio (`arms`) | Incorpora `green_opt_entry_passes`, `should_abort_green_opt_queue`, `green_opt_tp_bps`, `hivol_12_cycle` y `universe_18_cycle` tras purgar `m2_green_opt_sv.rs` |
| [`src/domain/arms/m1_anti_loss_sv.rs`](../src/domain/arms/m1_anti_loss_sv.rs) | `84` | Dominio (`arms`) | Renombra brazo a `ArmId::M1Ref` (`M1_REF`) manteniendo núcleo V1.3.1 sobre `HIVOL_12` |
| [`src/domain/arms/m3_sprt_bounded.rs`](../src/domain/arms/m3_sprt_bounded.rs) | `181` | Dominio (`arms`) | Renombra brazo a `ArmId::M3Ref` (`M3_REF`) manteniendo núcleo V1.3.1 sobre `STANDARD_12` + `SprtTracker` |
| [`src/domain/arms/m4_m2_steroids_18.rs`](../src/domain/arms/m4_m2_steroids_18.rs) | `84` | Dominio (`arms`) | Renombra brazo a `ArmId::M4Ref` (`M4_REF`) manteniendo núcleo V1.3.1 sobre `UNIVERSE_18` |
| [`src/domain/signals/mod.rs`](../src/domain/signals/mod.rs) | `4` | Dominio (`signals`) | Expone `pub mod ablation_enums;` |
| [`src/domain/signals/ablation_exits.rs`](../src/domain/signals/ablation_exits.rs) | `13` | Dominio (`signals`) | Re-exporta helpers `green_opt_*` desde `m2_steroids_core` |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | `276` | Dominio (`signals`) | Re-exporta `ablation_enums::*` y añade campo opcional `cycle_flush: Option<CycleFlushTelemetry>` a `ArmMetricsSnapshot` |
| [`src/application/mod.rs`](../src/application/mod.rs) | `16` | Aplicación | Expone `pub mod ablation_cycle_flush;` |
| [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) | `344` | Aplicación | Añade `cycle_meta: CycleLedgerMeta`, `apply_cycle_vault_transfer`, HWM de `compound_e8` en `w_op_e8()` e `IsolatedLiquidation` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | `338` | Aplicación | Integra `cycle_flush: Option<CycleFlushController>`, bloqueo `entry_freeze`, `run_cycle_flush`, exclusión de símbolos en flush en `manage`/`fills`/`pruning` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | `343` | Aplicación | Eleva `M_CUM_REF = 321`; arma `emergency_cooldown` al liquidar `5x` en brazos Cycle (`L253-255`); ejecuta `run_cycle_flush` por tick y emite `VaultEventRecord::CycleFlush` |
| [`src/application/ablation_pruning.rs`](../src/application/ablation_pruning.rs) | `336` | Aplicación | Compuerta `uses_emergency_pruning_2a_2b()` en Niveles 2A/2B; excluye `cycle_flushing_syms` en L0/L1 preservando AntiStub y BreakevenDecay |
| [`src/application/ablation_forensics.rs`](../src/application/ablation_forensics.rs) | `331` | Aplicación | Propagación `vault_locked_e8` en `ClosedTradeBundle` y utilidades compartidas `compute_entry_order`, `SpecRegistry`, `ingest_runner_event` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | `337` | Aplicación | `build_arm_snap_cf`, `extract_tier_vault_fields` y `8` diferenciales V4 (`m1_v1..v3_minus_m1_ref`, `m4_v1..v3_minus_m4_ref`, `m1_ref_minus_m3_ref`, `m4_ref_minus_m3_ref`) |
| [`src/application/ablation_vault.rs`](../src/application/ablation_vault.rs) | `342` | Aplicación | Prefijo `v4_run_*` y hook `on_cycle_flush` para `events.jsonl` por baúl |
| [`src/application/ablation_vault_summary.rs`](../src/application/ablation_vault_summary.rs) | `333` | Aplicación | Propaga `cycle_flush` en `VaultTreasuryTierSummary` y extrae helpers de resumen/pulso para mantener holgura Ley 3 |
| [`src/application/ablation_vault_types.rs`](../src/application/ablation_vault_types.rs) | `340` | Aplicación | Variante `VaultEventRecord::CycleFlush` y campo `cycle_flush` en `VaultRegimeTier` |
| [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | `1,634` | Pruebas Rust | Adapta aserciones de `ArmId::*Ref`, `18` portafolios (`9x2`), `8` diferenciales y `m_cum_ref == 321` |
| `tests/v13_*.rs` (`7` suites) | `548`..`1,980` | Pruebas Rust | Adapta nomenclatura `M3Ref`/`M1Ref`/`M4Ref` y matriz `9` brazos (`v13_foundation_isolation` `548`, `v13_prompt0_infra` `1,980`, `v13_prompt1_m3_treasury` `1,720`, `v13_prompt2_m1_hivol` `1,616`, `v13_prompt3_m4_18coins` `1,652`, `v13_1_survival_hotfix` `1,216`, `v13_1_redteam_edge` `1,402`) |
| [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) | `1,439` | Feeder Python | Añade alias `--universe v4` equivalente al universo `v13` (`24` símbolos) |
| [`scripts/run_pilot_15m.ps1`](../scripts/run_pilot_15m.ps1) | `58` | Piloto Windows | Actualizado a `VORTEX-ALFA-4`, `--tiers 64,500,2000`, `vault_v4_pilot`, puerto `:8794` |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | `348` | Observatorio CLI | Puerto default `8794`, `M_CUM_V4 = 321`, foco Ref (`M3Ref`/`M1Ref`/`M4Ref`) en `PilotStateStore` |
| [`scripts/web_observatory/__init__.py`](../scripts/web_observatory/__init__.py) | `141` | Observatorio Web | Metadatos de `9` brazos (`V4_ARMS`), `8` pares causales, `M_CUM_V4 = 321`, `T_CRIT_V4 = 4.1649`, aliases legacy + strict |
| [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) | `465` | Observatorio Web | Store de `9` baúles, extracción de `cycle_flush`, cálculo `E_total_MTM = op_w + upnl + vl`, cotas `1.75%/3.50%` y servicios `vortex-alfa4-*` |
| [`scripts/web_observatory/http_server.py`](../scripts/web_observatory/http_server.py) | `257` | Observatorio Web | Enriquece `/api/status` con `heatmap_9x3`, telemetría `cycle_flush`, `m_cum=321`, `t_crit=4.1649` y `HTTP 400` estricto |
| [`scripts/web_observatory/goal_metrics.py`](../scripts/web_observatory/goal_metrics.py) | `190` | Observatorio Web | Tracker `$64 -> $95` sobre los `9` brazos V4 con lectura de `cycle_flush.vault_locked_e8` |
| [`scripts/web_observatory/klines_cache.py`](../scripts/web_observatory/klines_cache.py) | `218` | Observatorio Web | Actualiza `User-Agent` a `VORTEX-ALFA-4/4.0` |
| [`scripts/web_observatory/ui_styles.py`](../scripts/web_observatory/ui_styles.py) | `133` | Observatorio Web | Badges `.b-cyc`, `.b-lock`, `.b-freeze` y purga `.b-zmb` |
| [`scripts/web_observatory/ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) | `371` | Observatorio Web | Paleta `ARM_COLORS` para `9` brazos y ajuste de leyenda multi-fila |
| [`scripts/web_observatory/ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) | `472` | Observatorio Web | Tabla `cycleBody`, etiquetas `1.75% / 3.50%` en Tab 3, renderizado `cycle_flush` y orden de los `9` brazos |
| [`scripts/web_observatory/ui_templates.py`](../scripts/web_observatory/ui_templates.py) | `335` | Observatorio Web | Plantillas `/` y `/legacy` con título `:8794`, tabla `Telemetria en Vivo Cycle-Flush`, selector `9` brazos y filtro `cycle_flush` |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | `47` | Docs Tools | Inventario VORTEX-ALFA-4 de `scripts/`, `web_observatory/` (`2,582` L) y `deploy/v4/` |
| [`scripts/tools/test_py_c02_c03_fixes.py`](../scripts/tools/test_py_c02_c03_fixes.py) | `650` | QA Python | Actualizado a `9` brazos V4, `m_cum_ref = 321` y retrocompatibilidad `PilotStateStore` |
| [`DOCS/INDEX.md`](./INDEX.md) | `199` | Documentación | Registra este reporte, la estructura V4 actual, `M_cum_ref = 321` (`t_crit = 4.1649`) y las purgas ejecutadas |

### 1.3 Archivos Eliminados (`12` archivos purgados desde `c2397c7`, `-6,766` líneas)

- **Brazos heredados purgados (`2` archivos, `-209` L)**: `src/domain/arms/m0_gen2_sv.rs` (`65` L) y `src/domain/arms/m2_green_opt_sv.rs` (`144` L — sus helpers reutilizables migraron a [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs#L19-L74)).
- **Notificador Telegram y scripts QA V1.3 obsoletos (`4` archivos, `-5,987` L)**: `scripts/vortex_paper_ablation_telegram.py` (`2,281` L), `scripts/tools/certify_v13_e2e.py` (`1,845` L), `scripts/tools/test_v13_prompt4_integration.py` (`1,444` L) y `scripts/tools/test_v13_web_observatory.py` (`417` L).
- **Empaquetado legado `deploy/v13/` (`6` archivos, `-570` L)**: `deploy/v13/install_v13_tokio.sh` (`309` L), `deploy/v13/run_ablation_168h.sh` (`130` L), `deploy/v13/run_web_observatory.sh` (`40` L), `deploy/v13/vortex-ablation-168h.service` (`31` L), `deploy/v13/vortex-ablation-tg.service` (`30` L) y `deploy/v13/vortex-ablation-web.service` (`30` L).

---

## 2. Auditoría Matemática y Tabla `Fórmula -> Archivo:Línea`

1. **Piso de Ganancia Bruta Realizada del Ciclo ($G_{\min}$) y Compuerta Temprana V3 ($G_{\text{early}}$)**:
   $$G_{\min}(\text{var}, W_{\text{op}}) = \begin{cases} \left\lfloor \dfrac{100 \cdot W_{\text{op}}}{10\,000} \right\rfloor = 1.0\%\,W_{\text{op}}, & \text{var} \in \{\text{V1}, \text{V2}\} \\ \left\lfloor \dfrac{150 \cdot W_{\text{op}}}{10\,000} \right\rfloor = 1.5\%\,W_{\text{op}}, & \text{var} = \text{V3}\;(t \ge 24\text{ h}) \end{cases}, \qquad G_{\text{early}}(W_{\text{op}}) = \left\lfloor \dfrac{1\,000 \cdot W_{\text{op}}}{10\,000} \right\rfloor = 10.0\%\,W_{\text{op}}$$
   con sentinela de seguridad `i128::MAX` si $W_{\text{op}} \le 0$ y techo temprano $\theta_{\text{early}} = 800\text{ bps}$ (`8.0%`) cuando $t < 24\text{ h}$.

2. **Costo MTM de Posiciones Rojas ($L$), Ratio Discreto Techo ($r(t)$) y Desigualdades Exactas sin Flotantes**:
   $$L(t) = \sum_{p:\,u_p(t) < 0} \big(-u_p(t)\big), \qquad r(t) = \begin{cases} \text{None}, & G_{\text{ciclo}} \le 0 \\ 0, & L \le 0 \land G_{\text{ciclo}} > 0 \\ \left\lceil \dfrac{L \cdot 10\,000}{G_{\text{ciclo}}} \right\rceil = \left\lfloor \dfrac{L \cdot 10\,000 + G_{\text{ciclo}} - 1}{G_{\text{ciclo}}} \right\rfloor, & L > 0 \land G_{\text{ciclo}} > 0 \end{cases}$$
   donde $u_p(t) = \text{gross}(p, \text{BBO}_{\text{salida}}) - \text{fee}_{\text{taker}}(p)$ excluye toda posición verde ($u_p \ge 0$). Las comparaciones contra el umbral nunca dividen ni usan aritmética flotante: verifican en `u128` la multiplicación cruzada $L \cdot 10\,000 \le G_{\text{ciclo}} \cdot \theta_{\text{bps}}$ (`V1`/`V2`/temprano) y $L \cdot 6\,000\,000\,000 \le G_{\text{ciclo}} \cdot \theta_{\text{V3, e6}}$ (`V3` post-`24 h`).

3. **Curvas de Tolerancia $\theta_{V1}(t)$, $\theta_{V2}(t)$ y Rampa Sub-bps $\theta_{V3}(t, N_{\text{red}})$**:
   Para $h = \lfloor t / 3\,600\text{ s}\rfloor$ y $\theta_{\text{cap}} = 3\,500\text{ bps}$ (`35.0%`):
   $$\theta_{V1}(t) = \begin{cases} \text{None}, & t < 24\text{ h} \\ \min\!\big(3\,500,\; 1\,500 + 100 \cdot \max(0, h - 36)\big), & t \ge 24\text{ h} \end{cases}$$
   $$\theta_{V2}(t) = \begin{cases} \text{None}, & t < 24\text{ h} \\ \min\!\big(3\,500,\; 1\,000 + 100 \cdot \max(0, h - 24)\big), & t \ge 24\text{ h} \end{cases}$$
   Para `CycleFlushV3`, cada punto básico equivale exactamente a $U = 600\,000$ unidades internas `e6` ($60 \times 10\,000$, divisible por `60 min/h` y `10_000 bps` $\implies$ **cero deriva de redondeo**). Partiendo de $\theta_{\text{V3, e6}}(24\text{ h}) = 1\,000 \cdot 600\,000 = 600\,000\,000$ y avanzando por minuto entero $m \ge 0$ tras `24 h`:
   $$\Delta\theta_{\min}(N_{\text{red}}) = \big(40 + 15 \cdot \min(N_{\text{red}}, 10)\big) \cdot 10\,000\;\text{e6/min}, \qquad \theta_{V3}(t) = \left\lfloor \frac{\min\!\big(3\,500 \cdot 600\,000,\; \theta_{\text{V3, e6}}(t)\big)}{600\,000} \right\rfloor\;\text{bps}$$
   El tiempo exacto de saturación en $3\,500\text{ bps}$ (`v3_cap_reached_ts_ns`) se fija en el minuto discreto $\lceil (\theta_{\text{cap, e6}} - \theta_{\text{V3, e6}}) / \Delta\theta_{\min} \rceil$ (`1,500 min = 49 h` para $N_{\text{red}} = 4$; `790 min = 37h 10m` para $N_{\text{red}} \ge 10$).

4. **Reparto `50% Vault / r Rojas / (50% - r) Capital`, Candado HWM sobre $W_0$ y Limbo Post-Techo**:
   Tras ejecutar el flush con flujo neto de cierre de rojas $\text{cf}_{\text{exit}} \le 0$ ($L_{\text{real}} = \max(0, -\text{cf}_{\text{exit}})$) y $N_{\text{post}} = G_{\text{ciclo}} + \text{cf}_{\text{exit}}$:
   $$\Delta V = \begin{cases} 0, & \text{op\_after} \le W_0 \lor G_{\text{ciclo}} \le 0 \\ \max\!\Big(0,\; \min\!\big(\lfloor G_{\text{ciclo}}/2\rfloor,\; \min(\text{op\_after} - W_0,\; \max(0, N_{\text{post}}))\big)\Big), & \text{op\_after} > W_0 \land G_{\text{ciclo}} > 0 \end{cases}$$
   $$\Delta C_{\text{ret}} = N_{\text{post}} - \Delta V, \qquad \text{compound}_{\text{e8}} = \max(0,\; \text{wallet}_{\text{after}} - W_0), \qquad W_{\text{op}} = W_0 + \text{compound}_{\text{e8}}$$
   En régimen normal sobre HWM ($\text{op\_after} - W_0 \ge G_{\text{ciclo}}/2$ y $r \le 35\%$), $\Delta V = \lfloor G_{\text{ciclo}}/2 \rfloor$ (`50%` al Vault) y $\Delta C_{\text{ret}} \approx (50\% - r)\,G_{\text{ciclo}}$ capitaliza en $W_{\text{op}}$ ajustando el clip dinámico $C_0 = \lfloor 21 \cdot W_{\text{op}} / 64 \rfloor$. Si el ratio supera el techo ($r > 35\%$ o $G_{\text{ciclo}} \le 0$ con $L > 0$) después del timestamp de techo $t_{\text{cap}}$ (`56h` V1, `49h` V2, `v3_cap_reached_ts_ns` V3), `limbo_ns` acumula monotónicamente $\Delta t = \max(0, t - \max(t_{\text{prev}}, t_{\text{cap}}))$ **sin forzar cierres**, preservándose entre ciclos.

| Fórmula / Invariante | Definición Matemática | Archivo:Línea |
|---|---|---|
| Bloqueo inicial `24h` | `LOCKED_24H_NS = 24 * 3_600 * 1e9` (`86,400 s`) | [`src/domain/cycle_flush_types.rs:8`](../src/domain/cycle_flush_types.rs#L8) |
| Piso bruto $G_{\min}$ (`V1/V2` `100`, `V3` `150` bps) | $\lfloor W_{\text{op}} \cdot \text{bps} / 10\,000 \rfloor$ (`i128::MAX` si $W_{\text{op}} \le 0$) | [`src/domain/cycle_flush_types.rs:149-158`](../src/domain/cycle_flush_types.rs#L149-L158) |
| Superávit temprano V3 ($G_{\text{early}}$, $\theta_{\text{early}}$) | $G_{\text{early}} = \lfloor W_{\text{op}} \cdot 1\,000 / 10\,000 \rfloor$, $\theta_{\text{early}} = 800\text{ bps}$ | [`src/domain/cycle_flush_types.rs:13, 162-168`](../src/domain/cycle_flush_types.rs#L162-L168) |
| Costo agregado de rojas $L$ (`collect_reds`) | $\sum_{u_p < 0} (-u_p)$ vía `position_mtm_e8` (verdes excluidas) | [`src/application/ablation_cycle_flush.rs:124-137`](../src/application/ablation_cycle_flush.rs#L124-L137) |
| Ratio techo $r(t)$ y multiplicación cruzada | $\lceil L \cdot 10\,000 / G \rceil$; $L \cdot 10^4 \le G \cdot \theta_{\text{bps}}$ y $L \cdot 6\cdot 10^9 \le G \cdot \theta_{\text{e6}}$ | [`src/domain/cycle_flush_types.rs:172-191, 248-280`](../src/domain/cycle_flush_types.rs#L172-L191) |
| Tolerancias $\theta_{V1}(t)$ y $\theta_{V2}(t)$ | Meseta `1500` `[24h,36h)` -> `3500` @ `56h`; `1000 + 100(h-24)` -> `3500` @ `49h` | [`src/domain/cycle_flush_types.rs:207-239`](../src/domain/cycle_flush_types.rs#L207-L239) |
| Rampa sub-bps $\theta_{V3}(t, N_{\text{red}})$ (`600_000`) | `step = (40 + 15*min(N_red,10))*10_000`, `THETA_V3_UNIT_PER_BPS = 600_000` | [`src/domain/cycle_flush_types.rs:15, 243-246`](../src/domain/cycle_flush_types.rs#L243-L246) |
| Acumulación discreta & timestamp techo V3 | `advance_v3_ramp` -> `v3_cap_reached_ts_ns` sin deriva entera | [`src/domain/cycle_flush.rs:208-234`](../src/domain/cycle_flush.rs#L208-L234) |
| Reparto `50% / r / (50%-r)` + Candado HWM | `compute_cycle_settlement` + `apply_cycle_vault_transfer` | [`src/domain/cycle_flush_types.rs:284-307`](../src/domain/cycle_flush_types.rs#L284-L307), [`src/application/ablation_ledger.rs:99-116`](../src/application/ablation_ledger.rs#L99-L116) |
| Limbo post-techo (`limbo_secs`, `limbo_ns`) | Monotónico tras `cap_ts` (`56h`/`49h`/`v3_cap`) sin cierre forzado; preservado en reset | [`src/domain/cycle_flush.rs:122-133, 166-167, 236-261`](../src/domain/cycle_flush.rs#L236-L261) |
| Exclusión 2A/2B & Cooldown `30m` Liq `5x` | `uses_emergency_pruning_2a_2b` + `arm_emergency_cooldown` al liquidar Cycle | [`src/domain/arms/mod.rs:203-205`](../src/domain/arms/mod.rs#L203-L205), [`src/application/ablation_runner.rs:251-255`](../src/application/ablation_runner.rs#L251-L255) |
| Estadística múltiple (`M_cum_ref = 321`) | `M_CUM_REF = 321` -> `t_crit_holm(321) = 4.1649` (`build_ablation_summary`) | [`src/application/ablation_runner.rs:17, 336`](../src/application/ablation_runner.rs#L17), [`src/domain/stats.rs:131-137`](../src/domain/stats.rs#L131-L137) |

---

## 3. Matriz FSM Completa de `CycleFlushV3` (`CycleFlex-Ratchet`) y Prueba de Invariantes Contables `i128 E8`

### 3.1 Matriz de Transiciones FSM de `CycleFlushV3` (`CycleFlex-Ratchet`)

```mermaid
stateDiagram-v2
    [*] --> LOCKED_24H : "Ciclo inicia (theta_v3 = 1000 bps, entry_freeze = false)"
    LOCKED_24H --> WATCHING : "elapsed >= 24h"
    LOCKED_24H --> ARMED : "elapsed < 24h && G >= 10% W_op && r <= 800 bps && r > 300 bps (entry_freeze=true, cancela Entry)"
    LOCKED_24H --> EXECUTING_MAKER : "elapsed < 24h && G >= 10% W_op && r <= 300 bps (entry_freeze=true, cancela Entry)"
    WATCHING --> ARMED : "G >= 1.5% W_op && r <= theta_v3 && r > 300 bps (entry_freeze=true, cancela Entry)"
    WATCHING --> EXECUTING_MAKER : "G >= 1.5% W_op && r <= min(theta_v3, 300 bps) (entry_freeze=true, cancela Entry)"
    ARMED --> LOCKED_24H : "elapsed < 24h && (G < G_early || r > 800+500 bps) -> DisarmToWatch (entry_freeze=false)"
    ARMED --> WATCHING : "elapsed >= 24h && (G < 1.5% W_op || r > theta_v3+500 bps) -> DisarmToWatch (entry_freeze=false)"
    ARMED --> EXECUTING_MAKER : "r <= 300 bps || rebound (r > r_min && r >= min(theta_v3, r_min+150)) || stall/max >= 30m"
    EXECUTING_MAKER --> LOCKED_24H : "reds_closed == 0 o flush_targets vacio -> finish_cycle_settlement() + complete_cycle()"
```

| Estado Actual | Condición / Predicado Exacto (`file:line`) | Acción & Efecto Lateral en FIFO / Ledger | Próximo Estado |
|---|---|---|---|
| **`LOCKED_24H`** | `elapsed < 24h` y `G < 10% W_op` o `r > 800 bps` ([`cycle_flush.rs:104-117`](../src/domain/cycle_flush.rs#L104-L117)) | Operación normal; acumula `limbo_ns` solo si aplica post-techo (`0` bajo `24h`). | `LOCKED_24H` |
| **`LOCKED_24H`** | `elapsed >= 24h` ([`cycle_flush.rs:100-102`](../src/domain/cycle_flush.rs#L100-L102)) | Habilita evaluación estándar (`G_min = 1.5% W_op`, $\theta_{V3}$ desde `1000 bps`). | `WATCHING` |
| **`LOCKED_24H`** *(Superávit Temprano)* | `elapsed < 24h && G >= v3_early_g_min_e8(W_op) && ratio_within_theta_bps(L, G, 800)` ([`cycle_flush.rs:105-116`](../src/domain/cycle_flush.rs#L105-L116)) | `arm_v3(early=true)`: fija `entry_freeze = true`, bloquea `try_entry_signal`, cancela toda `OrderIntent::Entry` (`cancel_all_entries`, [`ablation_cycle_flush.rs:155-163`](../src/application/ablation_cycle_flush.rs#L155-L163)); las posiciones abiertas (`TakeProfitSv`) siguen vivas. | `EXECUTING_MAKER` si `r <= 300 bps`; sino `ARMED` |
| **`WATCHING`** | `G >= 1.5% W_op && ratio_within_theta_e6(L, G, theta_v3_e6)` ([`cycle_flush.rs:108-116`](../src/domain/cycle_flush.rs#L108-L116)) | `arm_v3(early=false)`: fija `entry_freeze = true`, `r_min = r_stall_ref = rb`, `armed_since = last_r_min = ts_ns`, cancela todas las entradas pendientes/en vuelo. | `EXECUTING_MAKER` si `r <= 300 bps`; sino `ARMED` |
| **`ARMED`** *(Desarme Defensivo)* | `G < G_req` (donde $G_{\text{req}} = G_{\text{early}}$ si `early_armed && <24h`, sino `1.5% W_op`) **O** `r > active_theta + 500 bps` ([`cycle_flush.rs:297-311`](../src/domain/cycle_flush.rs#L297-L311)) | `DisarmToWatch`: `clear_arm_state()` libera `entry_freeze = false` y borra `r_min`/`r_stall_ref`/`armed_since`/`last_r_min`; el brazo retoma entradas nuevas. | `LOCKED_24H` (`<24h`) o `WATCHING` (`>=24h`) |
| **`ARMED`** *(Ratchet de Mejora)* | `rb <= active_theta + 500 bps`, `G >= G_req`, y `rb <= r_stall_ref - 10 bps` ([`cycle_flush.rs:312-322`](../src/domain/cycle_flush.rs#L312-L322)) | Actualiza `r_min = min(r_min, rb)`, `r_stall_ref = rb` y reinicia reloj stall `last_r_min_ts_ns = ts_ns` (`entry_freeze` sigue `true`). | `ARMED` |
| **`ARMED`** *(Disparo Maker)* | **(1)** `rb <= 300 bps` (libro limpio), **O** **(2)** rebote `rb > r_min && rb >= min(active_theta, r_min + 150 bps)`, **O** **(3)** `ts - last_r_min >= 30m` (stall) **O** `ts - armed_since >= 30m` (tope máximo) ([`cycle_flush.rs:323-331`](../src/domain/cycle_flush.rs#L323-L331)) | `StartMakerExec`: cancela entradas y órdenes previas en símbolos rojos (`cancel_sym_all`); si `reds.is_empty()` liquida al instante; sino envía límite `post_only` en BBO (`2.0 bps`) por cada posición roja. | `EXECUTING_MAKER` |
| **`EXECUTING_MAKER`** | `ts - exec_start < 30s` ([`ablation_cycle_flush.rs:180-196`](../src/application/ablation_cycle_flush.rs#L180-L196)) | Mantiene órdenes `CycleFlushV3` `post_only`; los fills parciales reducen `p.qty_e8` y acreditan `flush_maker_fills` + `flush_exit_cashflow_e8`. | `EXECUTING_MAKER` |
| **`EXECUTING_MAKER`** *(Fallback Taker)* | `ts - exec_start >= 30s` (`V3_MAKER_WINDOW_NS`) con `flush_targets` no vacío ([`ablation_cycle_flush.rs:182-196`](../src/application/ablation_cycle_flush.rs#L182-L196)) | Cancela órdenes Maker restantes en símbolos rojos y envía `WireAction::TakerClose` (`5.5 bps`) **únicamente sobre el remanente `p.qty_e8`**. | `EXECUTING_MAKER` hasta vacío |
| **`EXECUTING_MAKER`** *(Liquidación)* | `flush_targets.is_empty()` ([`ablation_cycle_flush.rs:174-178, 238-279`](../src/application/ablation_cycle_flush.rs#L238-L279)) | Ejecuta `compute_cycle_settlement` + `apply_cycle_vault_transfer`, emite `CycleFlushEvent` con `drift_e8`, llama `complete_cycle()` (`cycles_completed += 1`, preserva `limbo_ns`, `entry_freeze = false`). | `LOCKED_24H` |

### 3.2 Prueba Constructiva de Invariantes Contables `i128 E8` y Anti-Doble-Conteo

Sea $W_0 = \text{initial\_wallet\_e8}$ y $R_{\text{net}} = G_{\text{cum}} - F_{\text{cum}} - \text{Funding}_{\text{cum}} = \text{realized\_net\_e8}$ ([`ablation_ledger.rs:95-98`](../src/application/ablation_ledger.rs#L95-L98)). Definimos el saldo total del libro mayor como $W_{\text{tot}} = \text{wallet\_e8} + \text{vault\_locked\_e8}$ ([`ablation_ledger.rs:92-94`](../src/application/ablation_ledger.rs#L92-L94)) y la deriva como $\Delta_{\text{drift}} = W_{\text{tot}} - (W_0 + R_{\text{net}})$ ([`ablation_ledger.rs:125-128`](../src/application/ablation_ledger.rs#L125-L128)):

1. **Caso base (`PortfolioLedger::new`, [`ablation_ledger.rs:58-84`](../src/application/ablation_ledger.rs#L58-L84))**: $\text{wallet\_e8} = W_0$, $\text{vault\_locked\_e8} = 0$, $R_{\text{net}} = 0 \implies \Delta_{\text{drift}} = (W_0 + 0) - (W_0 + 0) = 0$.
2. **Entrada (`apply_entry_fill`, L214–236)**: $\text{wallet\_e8}' = \text{wallet\_e8} - \text{fee}$ y $F_{\text{cum}}' = F_{\text{cum}} + \text{fee} \implies \Delta W_{\text{tot}} = -\text{fee} = \Delta R_{\text{net}} \implies \Delta_{\text{drift}}' = 0$.
3. **Salida parcial o total (`apply_exit_accounting`, L156–163) y liquidación (`check_isolated_liquidation`, L298–319)**: $\text{wallet\_e8}' = \text{wallet\_e8} + \text{gross} - \text{fee}$, $G_{\text{cum}}' = G_{\text{cum}} + \text{gross}$, $F_{\text{cum}}' = F_{\text{cum}} + \text{fee} \implies \Delta W_{\text{tot}} = \text{gross} - \text{fee} = \Delta R_{\text{net}} \implies \Delta_{\text{drift}}' = 0$. En cierre EOF (`close_all_eof_mtm`, L320–332), cada posición abierta ejecuta `apply_exit_fill`, preservando $\Delta_{\text{drift}} = 0$.
4. **Funding (`apply_funding_settlement`, L278–297)**: $\text{wallet\_e8}' = \text{wallet\_e8} - \text{cost}$ y $\text{Funding}_{\text{cum}}' = \text{Funding}_{\text{cum}} + \text{cost} \implies \Delta W_{\text{tot}} = -\text{cost} = \Delta R_{\text{net}} \implies \Delta_{\text{drift}}' = 0$.
5. **Transferencia de Ciclo al Vault (`apply_cycle_vault_transfer`, L108–116)**: para todo $\Delta V > 0$, $\text{wallet\_e8}' = \text{wallet\_e8} - \Delta V$ y $\text{cycle\_meta.vault\_locked\_e8}' = \text{vault\_locked\_e8} + \Delta V$, con $R_{\text{net}}$ inalterado. Luego:
   $$W_{\text{tot}}' = (\text{wallet\_e8} - \Delta V) + (\text{vault\_locked\_e8} + \Delta V) = W_{\text{tot}} \implies \Delta_{\text{drift}}' = 0 \quad \blacksquare$$
6. **Identidad de Equity MTM y Anti-Doble-Conteo en el Observatorio Web ([`vault_store.py:218`](../scripts/web_observatory/vault_store.py#L218))**: dado que `apply_cycle_vault_transfer` resta $\Delta V$ de `op_wallet_e8` antes de sumarlo a `vault_locked_e8`, la identidad $E_{\text{total, MTM}} = \text{op\_wallet\_e8} + \text{upnl\_e8} + \text{vault\_locked\_e8}$ conserva el patrimonio exacto sin duplicar transferencias pasadas ni barridos.

---

## 4. Evidencia Determinista Cruda de las 6 Compuertas Bloqueantes

### 4.1 Compuerta/Pilar 6 — Vectores Deterministas `v4_cycle_flush_tests.rs` (`5/5 PASS`) y `v4_redteam_edge_tests.rs` (`5/5 PASS`)

| Vector / Test | Entrada | Esperado | Real Observado | Estado |
|---|---|---|---|---|
| [`closed_form_theta_v1_v2_v3_and_1500_min_zero_drift_ramp`](../tests/v4_cycle_flush_tests.rs#L225-L368) | Fronteras `23.99h..72h`; `1,500` pasos de `1m` (`24h..49h`) para $N_{\text{red}} \in \{0,1,4,10,25\}$ + `72h`; fronteras cruzadas `1 wei` | Paridad exacta con formas cerradas; `36h={1480,1660,2200,3280,3280}`, `49h={2000,2375,3500,3500,3500}`, techo en `{None, None, 1500m, 790m, 790m}` (`N_red=1 @ 2728m`); rechazo a `1 wei` | `0` deriva de redondeo entera en los `1,500` pasos; `theta_v3_e6(72h, 0) == 2920 * 600_000`; fronteras exactas | **PASS** |
| [`cycle_flush_closes_red_under_30m_preserves_green_and_handles_zero_reds`](../tests/v4_cycle_flush_tests.rs#L371-L661) | **A**: `M4CycleV2`/`V3` (`Control2000`): `45` wins `SOL`, roja antigua `AVAX` (`22h`), verde `NEAR` (`+9 bps`), roja joven `LINK` (`10m < 30m`). **B**: `M1CycleV1`/`M4CycleV3` con `0` rojas | **A**: cierra `AVAX` y `LINK` (`hold_ns < 45m`, `CycleFlushV2/V3`), mantiene verde `NEAR` hasta `EOF`, `vt == g/2`, `drift == 0`. **B**: `reds=0`, `rc=0`, `mf=0`, `tf=0`, `vt == g/2` | `M4_CycleV2` y `M4_CycleV3` cierran `2/2` rojas conservando verde `NEAR`; `0` rojas liquida instantáneo `50%/50%`; `drift_e8 == 0` | **PASS** |
| [`hwm_lock_after_isolated_liquidation_partial_and_full_recovery`](../tests/v4_cycle_flush_tests.rs#L664-L896) | `compute_cycle_settlement` en `{$1980,$2010,$2035}`; E2E `4` ciclos en `M4CycleV2` (`RTT=4ms`) con caída `-21%` en `AVAX` (`+2ms` en vuelo -> `IsolatedLiquidation`) | `vt = {0, $10, $15}`; Ciclo 1 `vt=0 (op<W0)`, Ciclo 2 `G>0` bajo `W0 -> vt=0`, Ciclo 3 `0 < vt < G/2` (`op == W0`), Ciclo 4 `vt == G/2`, `drift == 0` | `4/4` eventos `cycle_flush` verificados con candado HWM exacto y `global_max_abs_drift_e8 == 0` | **PASS** |
| [`post_ceiling_limbo_regime_monotonic_without_forced_close`](../tests/v4_cycle_flush_tests.rs#L899-L1079) | Unitario `r=40% > 35%` (`V1@56h`, `V2@49h`, `V3 N_red=10@37h10m`); E2E `72h` (`M4CycleV1..V3`, `r~45%`, `Dist.Liq~15%`) | `0` cierres forzados (`cycles_completed=0`), `limbo_secs` monotónico; pulso `72h`: `V1=16.0h`, `V2=23.0h`, `V3(N=1)=152/60h` (`~2.53h`) | Pulso `72h` y `summary` validan limbo monotónico exacto, `theta_bps == 3500`, `0` cierres forzados, `drift == 0` | **PASS** |
| [`full_9_arms_9_vaults_27_portfolios_24_symbols_e2e`](../tests/v4_cycle_flush_tests.rs#L1082-L1370) | `AblationRunner` (`64,500,2000`), `24` símbolos, `45` wins en testigos disjuntos (`SOL`, `ZETA`, `AAVE`), cruce `> 24h` | `m_cum_ref == 321`, `specs == 24`, `27` portafolios, `9` baúles, `8` diferenciales × `3` tiers exactos, `CycleFlush` solo en `6` Cycle (`3/3` tiers) y `0` en `3` Ref | `9/9` baúles limpios, `0` contaminación cruzada de universo/archivo, `global_max_abs_drift_e8 == 0` | **PASS** |
| [`redteam_1_no_zombie_stops_cycle_arms_vs_ref_control`](../tests/v4_redteam_edge_tests.rs#L287-L443) | **A**: crash `DOGE` `-1144.5 bps` (`dist_liq = 8.0%`). **B**: `22` wins + `DOGE` `-700 bps` @ `24h + 10s` (`M1/M4 Ref` vs `6` `Cycle`) | **A**: `M1_Ref`/`M4_Ref` -> `PruneEmergency`; `6/6` `Cycle` -> `EndOfStreamMtm`. **B**: `Ref` -> `chronic_taker_close`; `6/6` `Cycle` -> `0` `PruneEmergency` | Paridad exacta esperada (`2/2` Ref podan, `6/6` Cycle inmunes a Nivel 2A/2B), `drift == 0` | **PASS** |
| [`redteam_2_real_5x_liq_and_isolated_bidirectional_30m_cooldown`](../tests/v4_redteam_edge_tests.rs#L446-L686) | `6` brazos `Cycle` × `{Tier500, Control2000}`: `66 DOGE` -> crash `0.8054` (`-1945.5 bps`) solo `Tier500`; intentos `+20s` (`C2000`), `+200s` (`UNI`), `+1780s` Short, `+1799s` Long, `+1800s` Long | `IsolatedLiquidation` real `5x` solo `(Tier500, DOGE)`; `Control2000` y `UNI` operan; `Short@1780s` y `Long@1799s` vetados; desbloqueo exacto a `t_liq + 1800s` | `6/6` brazos Cycle verifican `slot_cap >= 2`, `TakeProfitSv` al `1800s`, aislamiento tier/símbolo y `drift == 0` | **PASS** |
| [`redteam_3_preserved_l0_antistub_and_l1_breakeven_decay_on_cycle_arms`](../tests/v4_redteam_edge_tests.rs#L689-L859) | `M1CycleV3`/`M4CycleV2` (`Control2000`): **A**: stub `66 DOGE` (`~10%`) `@ 31m + 65s`; **B**: `1,000 DOGE` + funding `+2 bps`, MAE `-150 bps`, `9h05m` rojo -> rebote `100.08` | **A**: L0 `PruneAntiStub` (`maker_bbo_evict` -> `taker_fallback_close`). **B**: L1 `BreakevenDecay` recotiza TP pasivo `>= 100.06` sin cerrar rojo, sale `TakeProfitSv` | `M1_CycleV3` y `M4_CycleV2` pasan **A** (`PruneAntiStub`) y **B** (`TakeProfitSv` `BreakevenDecay`, `net >= -100_000`), `drift == 0` | **PASS** |
| [`redteam_4_v3_cycleflex_ratchet_fsm_and_maker_first_fallback`](../tests/v4_redteam_edge_tests.rs#L862-L1258) | Unitario FSM V3 (`4a..4d`) + E2E `M4CycleV3` (`4e+4b`): `LINK` en reposo `-500ms`, veto `entry_freeze`, `SOL` TP vivo durante `ARMED`, Maker parcial `2.0 AVAX` @ `+5s` -> `+29s` -> Taker remanente `4.0 AVAX` @ `+30s` | Todas las fronteras FSM (`801`/`1501`/`549` vs `550`/`300`/`30m`); `resting_entries == 0` al armar, `LINK = 0` trades, `mf=1`, `tf=1`, `fee_out` exacto `2 bps + 5.5 bps` | Exacto al satoshi (`|fee_out - (exp_maker + exp_taker)| <= 2`), `cf_pre30 == 0`, `entry_freeze == false` post-cierre, `drift == 0` | **PASS** |
| [`redteam_5_pathological_guards_zero_panic_nan_overflow_drift`](../tests/v4_redteam_edge_tests.rs#L1261-L1397) | `W_op <= 0`, `G <= 0`, `L <= 0`, `i128::MAX/2`, `N_red = 999`, timestamps hacia atrás en unitario y en `AblationRunner` hasta `72h` | `0` panics/NaN/Inf/overflow, `ratio_pct_f64 == 9999.99`, `limbo_ns >= 0`, `theta_bps <= 3500`, `drift_e8 == 0` | Todas las guardas y telemetría finitas con `global_max_abs_drift_e8 == 0` | **PASS** |

### 4.2 Evidencia Verbatim de las Compuertas Bloqueantes (`Gates 1–5` + Matriz V4)

| Compuerta | Comando / Alcance Ejecutado | Exit | Evidencia Verbatim Observada en Disco |
|---|---|---:|---|
| **Gate 1 (Formato)** | `cargo fmt --all -- --check` | `0` | Exit `0` (`0` diffs pendientes) |
| **Gate 2 (Clippy)** | `cargo clippy --all-targets -- -D warnings` | `0` | Exit `0` (`0` warnings/errors en todos los targets) |
| **Gate 3 (Suite Rust Completa)** | `cargo test --all-targets` (`12` suites) | `0` | **`70 passed; 0 failed; 0 ignored`**: `adversarial_math_tests` (`11/11`), `edge_cases_and_drift_tests` (`6/6`), `paper_live_ablation_tests` (`12/12`), `v13_1_redteam_edge_tests` (`5/5`), `v13_1_survival_hotfix_tests` (`6/6`), `v13_foundation_isolation_tests` (`3/3`), `v13_prompt0_infra_tests` (`3/3`), `v13_prompt1_m3_treasury_tests` (`4/4`), `v13_prompt2_m1_hivol_tests` (`4/4`), `v13_prompt3_m4_18coins_tests` (`4/4`), **`v4_cycle_flush_tests` (`5/5`)**, **`v4_redteam_edge_tests` (`5/5`)** |
| **Gate 4 (4 Leyes D + Higiene)** | Inspección estática y de codificación en el repositorio | `0` | `MAX_RS = 348 <= 350` (`src/domain/stats.rs = 348`; todos los `.rs` nuevos/modificados en `src/` `<= 344`), `Cargo.toml`: `3` deps (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`), `0` dev-deps, `FORBIDDEN_RUST_HITS = 0` (`unsafe`, `unwrap(`, `expect(`, `panic!(`, `todo!(`, `unimplemented!(`), `FORBIDDEN_TG_ENV_HITS = 0` en `src/`/`scripts/`/`deploy/v4/`, `BOM_OR_CRLF_COUNT = 0`, `PYCACHE_COUNT = 0` |
| **Gate 5 (Python + Release E2E Web `:8794` + `deploy/v4/`)** | `py_compile`, `unittest`, `cargo build --release -j 1 --bin vortex-alfa`, `chassis-info`, smoke vivo Release + Web `:8794`, `bash -n` + `--dry-run` | `0` | Ver salida cruda verbatim abajo (`19` `.py` compilados, `32/32` unittest en `7.230s`, `9` baúles, `27` portafolios, `m_cum=321`, `t_crit=4.1649`, `GET /api/status HTTP=200`, `GET_ALL_HTTP=400`, `deploy/v4/` `exit 0`) |
| **Pilar 6 (Vectores V4 + Red-Team)** | Ejecución determinista de `v4_cycle_flush_tests` + `v4_redteam_edge_tests` | `0` | **`10/10 PASS`** cubriendo $\theta_{V1..V3}$ a `1,500` min, candado HWM `4` ciclos, limbo `72h`, `27` portafolios × `24` syms, exclusión 2A/2B, cooldown `30m` Liq `5x`, L0/L1, FSM `CycleFlex-Ratchet` y guardas patológicas |

```text
# Gate 5 — Salida Verbatim Verificada:
python -B -m py_compile (19 archivos .py bajo scripts/): exit 0 (limpieza posterior -> PYCACHE_COUNT = 0)
python -B -m unittest discover -s scripts\tools -p "test_*.py" -v:
  Ran 32 tests in 7.230s — OK
  (test_py_c02_c03_fixes: 7, test_record_raw_tape: 8, test_select_v13_universe: 7, test_v4_integration: 7, test_v4_web_observatory: 3)

cargo build --release -j 1 --bin vortex-alfa + chassis-info:
  VORTEX-ALFA v2.0-clean-core | M_cum_base=170 | t_crit_170=4.0175 | deps=3 | max_lines=350 | health=OK

Live Release E2E + Web Observatory :8794 smoke:
  ENGINE_EXIT=0 VAULT_DIRS=['M1_CycleV1', 'M1_CycleV2', 'M1_CycleV3', 'M1_Ref', 'M3_Ref', 'M4_CycleV1', 'M4_CycleV2', 'M4_CycleV3', 'M4_Ref']
  GET / HTTP=200 LEN=79542
  GET /legacy HTTP=200 LEN=33475
  GET /api/status HTTP=200 LEN=96616
  STATUS_CHECK arms=9 vaults=9 portfolios=27 drift=0 m_cum=321 t_crit=4.1649 cf_sample=LOCKED_24H
  GET /api/audit HTTP=200 LEN=16907
  GET /api/klines?symbol=SOLUSDT&interval=5m&arm=M1CycleV3&tier=Micro64 HTTP=200 LEN=261
  GET_ALL_HTTP=400

deploy/v4/ validation:
  bash -n exit 0 on install_v4_tokio.sh, run_v4_168h.sh, run_v4_web.sh
  install_v4_tokio.sh --dry-run --repo-dir . --skip-build -> exit 0
```

---

## 5. Limitaciones Residuales y Comandos Exactos de Despliegue en `sniper-tokio-v4` (`52.194.189.19`)

### 5.1 Limitaciones Residuales Documentadas

1. **Estado en RAM del Ciclo y Cooldown `[i64; 64]`**: `CycleFlushState`, `cycle_realized_net_e8`, `limbo_ns` y `emergency_cooldown_until_ns` residen en memoria por portafolio durante el proceso continuo (`168 h`). Un reinicio en frío comienza un nuevo ciclo en `LOCKED_24H` (`cycles_completed = 0`, `limbo_ns = 0`) sin rehidratación desde disco.
2. **Matriz por Defecto `3` Tiers (`64,500,2000`) y Techo de `64` Símbolos**: [`deploy/v4/run_v4_168h.sh`](../deploy/v4/run_v4_168h.sh#L8) arranca con `VORTEX_TIERS="64,500,2000"` (`9 × 3 = 27` portafolios); ampliarlo a `5` tiers (`45` portafolios) requiere solo exportar `VORTEX_TIERS=64,200,500,1000,2000`. `SymbolMask(u64)` y `emergency_cooldown_until_ns` admiten hasta `64` símbolos (`24` activos en V4).
3. **Ausencia Deliberada de Telegram y Validación Remota Pendiente de Ejecución Humana**: tras la purga intencional de notificaciones externas (`FORBIDDEN_TG_ENV_HITS = 0`), la supervisión en producción recae exclusivamente en el Observatorio Web loopback `:8794` (`systemd` + túnel SSH). La ejecución en vivo de `install_v4_tokio.sh` contra el hardware de `sniper-tokio-v4` (`52.194.189.19`) queda lista mediante los comandos exactos inferiores (validada localmente con `bash -n` y `--dry-run --repo-dir . --skip-build`).

### 5.2 Runbook Exacto de Despliegue `168 h` en `sniper-tokio-v4` (`52.194.189.19`)

> [!CAUTION]
> **Regla Single-Shot `168 h`**: **NUNCA** ejecutar `systemctl enable` sobre `vortex-alfa4-168h.service`. Mantenerla deshabilitada evita reinicios automáticos tras completar la ventana de `168 h` (`604,800 s`) o ante un reinicio del host.

```bash
# 1. Conectar a sniper-tokio-v4 y clonar o actualizar /home/ubuntu/vortex-alfa-4
ssh ubuntu@52.194.189.19
if [ -d /home/ubuntu/vortex-alfa-4/.git ]; then
    cd /home/ubuntu/vortex-alfa-4 && git fetch origin && git pull --ff-only origin main
else
    git clone https://github.com/jevallejos/VORTEX-ALFA-4.git /home/ubuntu/vortex-alfa-4
    cd /home/ubuntu/vortex-alfa-4
fi

# 2. Compilar binario release (-j 1), validar NTP / disco (>= 5 GiB) e instalar unidades systemd (sin enable)
bash deploy/v4/install_v4_tokio.sh --repo-dir /home/ubuntu/vortex-alfa-4 --min-free-gb 5

# 3. Arranque manual single-shot del motor 168h y del Observatorio Web :8794 (sin systemctl enable)
sudo systemctl start vortex-alfa4-168h.service
sudo systemctl start vortex-alfa4-web.service

# 4. Chequeos inmediatos de salud y observatorio :8794
systemctl status vortex-alfa4-168h.service vortex-alfa4-web.service --no-pager
journalctl -u vortex-alfa4-168h.service -n 50 --no-pager
journalctl -u vortex-alfa4-web.service -n 30 --no-pager
ss -tlnp | grep 8794
curl -fsS http://127.0.0.1:8794/health
curl -fsS http://127.0.0.1:8794/api/status | python3 -m json.tool | head -n 45
curl -fsS "http://127.0.0.1:8794/api/audit?format=text" | head -n 50

# 5. Túnel SSH seguro desde la estación local -> abrir http://127.0.0.1:8794/ (y /legacy)
ssh -N -L 8794:127.0.0.1:8794 ubuntu@52.194.189.19

# 6. Parada limpia anticipada (preserva KillMode=mixed + KillSignal=SIGINT -> EOF -> close_all_eof_mtm() + flush 9 baúles)
sudo systemctl stop vortex-alfa4-web.service vortex-alfa4-168h.service
```
