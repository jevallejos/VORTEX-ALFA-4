# VORTEX-ALFA-4.3 Phase 4.3-C — Matriz 6x4 (`M3 -> M5 -> M4`), Purga `M1`/`CycleV1` y Sensores `BG-04/05/06`

> **Estado**: `OFFLINE_READY` (`feat/v43-chassis`, Zero-Deploy) | **Clasificacion**: `DIAGNOSTIC_ABLATION_ONLY` | **Matriz**: `6` brazos x `4` tiers = `24` portafolios (`7` diferenciales causales, `M_CUM_REF = 334`, `t_crit = 4.1739`) | **Universo**: `24` simbolos exactos (`BTCUSDT` oraculo + `23` operables, `MAX_TRACKED_SYMS = 24`) | **Leyes D**: `73` `.rs`, `MAX_SRC_LINES = 331 <= 350`, `FILES_OVER_350 = 0`, `WEB_PY_FILES = 22`, `MAX_WEB_PY_LINES = 424 <= 450`, `3` deps / `0` dev-deps, `global_max_abs_drift_e8 = 0`, `0` BOM / `0` CRLF / `0` `__pycache__`.

---

## 1. Inventario de Archivos y Auditoria `MAX_SRC_LINES <= 350`

### 1.1 Cambios por Capa (Working Tree `feat/v43-chassis`)

| Capa | Accion | Archivos Exactos | Proposito Principal |
|---|---|---|---|
| **Rust Domain** | Creado (`1`) | `src/domain/signals/ablation_signals_bg05.rs` (`283` L) | Estado causal zero-alloc `SymbolBg05State` (`BG-05`) y `resolve_book_l5_e8` |
| **Rust Domain** | Eliminados (`3`) | `src/domain/arms/m1_anti_loss_sv.rs`, `src/domain/arms/m1_cycle_variants.rs`, `src/domain/arms/m4_cycle_variants.rs` | Purga integral de `M1` (`HIVOL_12`) y `CycleFlushVariant::V1` |
| **Rust Domain** | Modificados (`12`) | `src/domain/arms/{mod.rs, universes.rs, m2_steroids_core.rs, m3_sprt_bounded.rs, m3_cycle_variants.rs, fortress_v3_variants.rs}`, `src/domain/{cycle_flush.rs, cycle_flush_types.rs}`, `src/domain/signals/{mod.rs, ablation_enums.rs, ablation_signals.rs, ablation_types.rs}` | `ArmId::COUNT = 6` (`M3->M5->M4`), `M5_HEAVY_17`, `all_v43_tradeable_union()`, `CycleFlushVariant::V2` unico, `de_i128`/`de_opt_i128`, wiring `SymbolBg05State` |
| **Rust Application** | Creado (`1`) | `src/application/ablation_bg01_eval.rs` (`280` L) | `Bg01Slot` (`128 B`), `eval_bg04_bg06_tick`, `build_bg01_record`, `PostTpFirstHit60sRecord` |
| **Rust Application** | Modificados (`12`) | `src/application/{mod.rs, ablation_bg01_tracker.rs, ablation_cycle_flush.rs, ablation_metrics.rs, ablation_policy.rs, ablation_policy_ops.rs, ablation_runner.rs, ablation_runner_step.rs, ablation_telemetry.rs, ablation_v43_sensors.rs, ablation_vault.rs, ablation_vault_types.rs}` | `Bg01Tracker` multi-brazo (`6x128`), `M_CUM_REF = 334`, `7` diferenciales, `ExitMicroSnap` (`48 B`), `exit_queue_wait_ms`, desacople de `--no-post-close-telemetry` |
| **Rust Tests** | Creado (`1`) | `tests/v43_c_matrix_and_bg_sensors_tests.rs` (`1,294` L, `8/8` tests) | Suite forense 4.3-C (`6x4`, paridad M3/M5, BG-01/04/05/06, roundtrip `i128`) |
| **Rust Tests** | Modificados (`17`) | `tests/{hyper1200_v1v2_parity.rs, paper_live_ablation_tests.rs, v13_1_redteam_edge_tests.rs, v13_1_survival_hotfix_tests.rs, v13_foundation_isolation_tests.rs, v13_prompt0_infra_tests.rs, v13_prompt1_m3_treasury_tests.rs, v13_prompt2_m1_hivol_tests.rs, v13_prompt3_m4_18coins_tests.rs, v41_b_cycle_engine_tests.rs, v41_chassis_forensic_tests.rs, v421_forensic_antiliq_tests.rs, v42_chassis_forensic_tests.rs, v42_fortress_v3_tests.rs, v43_chassis_telemetry_tests.rs, v4_cycle_flush_tests.rs, v4_redteam_edge_tests.rs}` | Adaptacion de fixtures y contratos al nuevo espacio `6x4`, purga `M1`/`CycleV1` y `M_CUM_REF = 334` |
| **Python Web Obs.** | Creados (`3`) | `scripts/web_observatory/{bg01_metrics.py, test_v4_web_observatory.py, vault_history.py}` | Acumulador `BG01_1T`/`BG04`/`BG06`, compatibilidad historica V4.1/V4.2.1 y tests HTTP/`tracemalloc` |
| **Python Web Obs.** | Modificados (`18`) | `scripts/vortex_paper_ablation_web.py`, `scripts/web_observatory/{__init__.py, goal_metrics.py, http_server.py, klines_cache.py, ui_app_js.py, ui_charts_js.py, ui_common_js.py, ui_legacy_js.py, ui_legacy_template.py, ui_matrix.py, ui_templates.py, vault_arm_cache.py, vault_builders.py, vault_payload.py, vault_records.py, vault_store.py, vault_trades_query.py}` | Matriz dinamica `6x4` (`M3->M5->M4`), `M_CUM_V4 = 334`, `t_crit = 4.1739`, campos `BG-04/05/06`, `/api/audit` y UI Tab 4/5 |
| **Python Runtime/Cert** | Modificados (`4`) | `scripts/live_feeder_bybit.py`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/{certify_v4_e2e.py, test_v4_integration.py}` | `V43_SYMBOLS` (`24`), `bid_l5_e8`/`ask_l5_e8`, Telegram `6` brazos (`DEFAULT_INCLUDE_TP_ARMS`), certificador E2E/Chaos `6x4` |
| **Deploy `deploy/v4/`** | Modificados (`6`) | `deploy/v4/{install_v4_tokio.sh, run_v4_168h.sh, run_v4_web.sh, vortex-alfa4-168h.service, vortex-alfa4-tg.service, vortex-alfa4-web.service}` | Etiquetado `VORTEX-ALFA-4.3`, `--universe v43`, `6` baules, filtro TG `M3CycleV2,M5HeavyCycleV2,M4FortressV3` |

### 1.2 Auditoria de Tamano de Fuentes (`src/**/*.rs` y Web Observatory Python)

- **Rust Production Core**: `TOTAL_SRC_RS = 73`, `MAX_SRC_LINES = 331`, `FILES_OVER_350 = 0` (`cargo fmt --all -- --check` OK).
- **Web Observatory Python**: `WEB_PY_FILES = 22` (`21` modulos en `scripts/web_observatory/` + `1` fachada `scripts/vortex_paper_ablation_web.py` de `402` L), `MAX_WEB_PY_LINES = 424` (`scripts/web_observatory/vault_store.py`), `WEB_OVER_450 = 0`.

| Rank | Archivo `src/**/*.rs` | Lineas | Margen vs `350` |
|---:|---|---:|---:|
| 1 | `src/domain/types.rs` | `331` | `-19` |
| 2 | `src/application/ablation_flight_recorder.rs` | `331` | `-19` |
| 3 | `src/application/ablation_market_1m.rs` | `330` | `-20` |
| 4 | `src/domain/signals/ablation_signals.rs` | `327` | `-23` |
| 5 | `src/application/ablation_trade_traj.rs` | `322` | `-28` |
| 6 | `src/application/ablation_metrics.rs` | `321` | `-29` |
| 7 | `src/application/ablation_vault.rs` | `320` | `-30` |
| 8 | `src/application/ablation_cycle_flush.rs` | `319` | `-31` |
| 9 | `src/domain/signals/ablation_types.rs` | `319` | `-31` |
| 10 | `src/application/ablation_vault_summary.rs` | `315` | `-35` |

---

## 2. Contratos `#[repr(C)]` y `size_of` Exactos

### 2.1 Inventario Completo de Structs `#[repr(C)]` y Aserciones Compile-Time

| Struct / Contenedor | Archivo y Lineas | Asercion Compile-Time (`const _: ()`) | Tamano Exacto (B) | Presupuesto / Asignacion |
|---|---|---|---:|---|
| `Bg01Slot` | `src/application/ablation_bg01_eval.rs:46-73` | `size_of::<Bg01Slot>() == 128 && <= 160` | `128` | `<= 160 B`; `Copy`, zero heap |
| `Bg01ArmTray` | `src/application/ablation_bg01_tracker.rs:13-19` | `size_of::<Bg01ArmTray>() <= 20_480` | `16,400` | `[Bg01Slot; 128]` + `usize` + `8 B` pad (align `16`) |
| `[Bg01ArmTray; ArmId::COUNT]` | `src/application/ablation_bg01_tracker.rs:19,121-125` | `size_of::<[Bg01ArmTray; 6]>() <= 122_880` | `98,400` | `1` sola `Box::new` al arranque en `Bg01Tracker::new()` |
| `EntryMicroSnap` | `src/application/ablation_v43_sensors.rs:12-23` | `size_of::<EntryMicroSnap>() == 32` | `32` | `2*i64 + 4*f32`; inline en `OpenPosition` / `trades` |
| `QueueFillRealism` | `src/application/ablation_v43_sensors.rs:26-34` | `size_of::<QueueFillRealism>() == 12` | `12` | `u32 + f32 + u16 + 2 B` pad |
| `ExitMicroSnap` | `src/application/ablation_v43_sensors.rs:37-56` | `size_of::<ExitMicroSnap>() == 48 && <= 48` | `48` | `i128 + 7*f32 + 4 B` pad (`BG-02` + `BG-05`) |
| `TpCeilingDiag` | `src/application/ablation_v43_sensors.rs:59-67` | `size_of::<TpCeilingDiag>() == 12` | `12` | `2*f32 + u8 + 3 B` pad (`BG-03`) |
| `PostCloseSlot` | `src/application/ablation_post_close.rs:25-43` | `size_of::<PostCloseSlot>() == 96` | `96` | `0 B` heap cuando `--no-post-close-telemetry` |
| `FlightSample1s` | `src/application/ablation_flight_recorder.rs:19-33` | `size_of::<FlightSample1s>() <= 96` | `72` | `24 * 60` anillo fijo (`103,680 B` `Box` unica) |
| `MarketBar1mSlot` | `src/application/ablation_market_1m_types.rs:20-44` | `size_of::<MarketBar1mSlot>() <= 256` | `240` | `13*i128 + f64 + i64 + u32 + 2*f32 + 2*u8 + 2 B` pad |
| `TradeTrajectory5` | `src/application/ablation_trade_traj.rs:28-54` | `size_of::<TradeTrajectory5>() <= 64` | `56` | `Copy`, `DrawdownLadder` + `30m` snap |

### 2.2 Fix `de_i128` / `de_opt_i128` para `#[serde(flatten)]` y `#[serde(tag = ...)]`

- **Problema raiz**: En `serde_json`, `#[serde(flatten)]` (usado en `ClosedTradeRecord` [`src/application/ablation_telemetry.rs:107`] y `VaultTradeRecord` [`src/application/ablation_vault_types.rs:104`] sobre `ExitMicroSnap`) y `#[serde(tag = "event_type")]` (en `VaultEventRecord` [`src/application/ablation_vault_events.rs:15`] sobre `PostTpFirstHit60s`) almacenan campos temporalmente en `serde::__private::de::Content`, cuyo deserializador falla al invocar `deserialize_i128`/`deserialize_u128` nativos de `i128`/`Option<i128>`.
- **Solucion zero-alloc (`src/domain/signals/ablation_enums.rs:108-164`)**:
  - `I128Visitor` + `de_i128` (`ablation_enums.rs:108-136`): usa `d.deserialize_any(I128Visitor)` aceptando `visit_i64`, `visit_u64`, `visit_i128` y `visit_u128` (con rango validado). Aplicado a `ExitMicroSnap.exit_opp_l5_e8` (`ablation_v43_sensors.rs:41-45`) y `LiveEvent::BookL2.{bid_l5_e8, ask_l5_e8}` (`ablation_types.rs:147-150`).
  - `OptI128Visitor` + `de_opt_i128` (`ablation_enums.rs:138-164`): usa `d.deserialize_option(OptI128Visitor)` manejando `None`/`Unit -> Ok(None)` y `Some -> de_i128(d).map(Some)`. Aplicado a `PostTpFirstHit60sRecord.stop10_hit_same_l5_e8` (`ablation_bg01_eval.rs:149-153`).
- **Invariante**: Preserva cero asignaciones en el hot path, aritmetica exacta `i128` E8 (`global_max_abs_drift_e8 == 0`) y roundtrip tipado de `trades.jsonl` y `events.jsonl` validado en `point6c_vault_typed_serde_roundtrip_exposes_no_i128_flatten_or_tag_failure` (`tests/v43_c_matrix_and_bg_sensors_tests.rs:1245-1294`).

---

## 3. Ecuaciones BG-04, BG-05 y BG-06 con Mapeo `formula -> file:line`

### 3.1 BG-01 Multi-Brazo (`Tier100`, Desacoplado de `--no-post-close-telemetry`)

- `AblationVaultHub` (`src/application/ablation_vault.rs:38-39,93-94`) separa `post_close: Option<PostCloseTracker>` (`pc.then(...)`, desactivado con `--no-post-close-telemetry`) de `bg01: Bg01Tracker` (siempre activo con `6 x [Bg01Slot; 128]`).
- En cada cierre (`src/application/ablation_vault.rs:160-191`), si `r.exit_reason == ExitReason::TakeProfitSv && r.tier == CapitalTier::tier100()`, se registra `(arm_idx, sym_idx, trade_id, side, close_ts_ns, entry_px_e8, markout_ref_px_e8, tp_target_bps)` via `self.bg01.push_tp(...)` (`ablation_bg01_tracker.rs:128-142`); cualquier eviccion por anillo lleno emite `post_tp_first_hit_60s` con `eof_truncated = true` (`ablation_vault.rs:185-186`).
- En cada `BookL2` (`src/application/ablation_runner_step.rs:115-116`), `resolve_book_l5_e8` calcula `(bid_l5_e8, ask_l5_e8)` y `v.on_book_bbo_l5` actualiza `Bg01Tracker::on_book_bbo_l5` (`ablation_bg01_tracker.rs:145-163`), emitiendo al alcanzar `60 s` (`el >= 60 * S`) o al drenar en EOF (`drain_eof`, `ablation_vault.rs:290-296`, `ablation_bg01_tracker.rs:175-184`).

### 3.2 BG-04 — First-Passage Post-TP sobre BBO Ejecutable

- **Precio ejecutable BBO y guard (`src/application/ablation_bg01_eval.rs:157-180`)**:
  - Guard estricto: `bid > 0 && ask >= bid && s.exit_px_e8 > 0 && now >= s.close_ts_ns && el <= 60 * S` (`eval_bg04_bg06_tick`, `ablation_bg01_eval.rs:158-165`). Nunca usa `mid`; llamadas compatibles mid-only (`on_book_mid`, `ablation_bg01_tracker.rs:166-172`) pasan `(0, 0)` y no disparan BG-04.
  - Precio ejecutable para cerrar/evaluar la trayectoria post-TP:
    $$\text{exec\_px} = \begin{cases} \text{bid}, & \text{side} = \text{Long} \\ \text{ask}, & \text{side} = \text{Short} \end{cases}, \quad \text{sign} = \begin{cases} +1, & \text{Long} \\ -1, & \text{Short} \end{cases}$$
    Mapeo: `ablation_bg01_eval.rs:166-168`.
  - Excursion en bps desde precio de salida TP y desde precio de entrada:
    $$d_{\text{tp}} = \text{sign} \cdot \frac{\text{exec\_px} - \text{exit\_px}}{\text{exit\_px}} \cdot 10^4, \qquad d_{\text{ent}} = \text{sign} \cdot \frac{\text{exec\_px} - \text{entry\_px}}{\text{entry\_px}} \cdot 10^4$$
    Mapeo: `d_tp_bps` en `ablation_bg01_eval.rs:170`; `d_ent_bps` (si `entry_px_e8 > 0`) en `ablation_bg01_eval.rs:174-180`.
- **Mecanismo A (`tp_p4`, `tp_p8`, `tp_p12`, `ablation_bg01_eval.rs:12,182-192`)**:
  Para cada $b \in \{4.0, 8.0, 12.0\}$ con estado pendiente (`tp_p_hit[i] == 0`), primer toque:
  $$\text{outcome}_A(b) = \begin{cases} \texttt{hit\_up}, & d_{\text{tp}} \ge b \\ \texttt{hit\_entry}, & \text{has\_entry} \land d_{\text{ent}} \le 0.0 \\ \texttt{timeout}\ (60\,000\,\text{ms}), & \text{en otro caso hasta } 60\,\text{s} \end{cases}$$
- **Mecanismo B (`run_5_15`, `run_8_15`, `run_10_15`, `run_10_20`, `ablation_bg01_eval.rs:13-14,193-205`)**:
  Para cada corredor $(-a, +b) \in \{(-5, +15), (-8, +15), (-10, +15), (-10, +20)\}$ con estado pendiente (`run_hit[i] == 0`), primer toque:
  $$\text{outcome}_B(-a, b) = \begin{cases} \texttt{plus\_b}, & d_{\text{tp}} \ge b \\ \texttt{minus\_a}, & d_{\text{tp}} \le -a \\ \texttt{timeout}\ (60\,000\,\text{ms}), & \text{en otro caso hasta } 60\,\text{s} \end{cases}$$
  - **Paridad `first_hit_10_20`**: `s.first_hit_u8 = s.run_hit[3]` y `s.first_hit_ms = s.run_ms[3]` (`ablation_bg01_eval.rs:204-205`), mapeando `PlusB <-> Plus20`, `MinusA <-> Minus10`, `Timeout <-> Timeout` en `build_bg01_record` (`ablation_bg01_eval.rs:220-258`).

### 3.3 BG-05 — Sensores Causales de Salida (`ExitMicroSnap`, `48 B`)

Todos viven en `SymbolBg05State` (`src/domain/signals/ablation_signals_bg05.rs:102-279`), alimentados desde `SignalEngine::on_event` por Bybit `Trade` (`src/domain/signals/ablation_signals.rs:174`), Binance `OracleTrade` (`ablation_signals.rs:260-264`), y Bybit `BookL2` (`ablation_signals.rs:276`), y capturados al cierre via `capture_exit_micro_snap` (`src/application/ablation_v43_sensors.rs:119-137`) en `ablation_policy.rs:121,187` y `ablation_policy_ops.rs:71`:

- **`exit_tfi_10s`** (`ablation_signals_bg05.rs:9,11,88-98,128-150,197-223`, `ablation_v43_sensors.rs:133`):
  Sobre el anillo circular fijo `[TfiTick; 512]` (alimentado por Bybit `Trade` y Binance `OracleTrade` con coalescing mismo `ts_ns` y signo), filtrando estrictamente ticks causales $t \in [\text{now} - 10\,\text{s},\ \text{now}]$:
  $$\text{TFI}_{10\text{s}}(\text{now}) = \operatorname{clamp}_{[-1, 1]}\!\left(\frac{V_{\text{buy}, 10\text{s}} - V_{\text{sell}, 10\text{s}}}{V_{\text{buy}, 10\text{s}} + V_{\text{sell}, 10\text{s}}}\right), \quad (0.0\ \text{si denom} \le 0)$$
- **`exit_sigma_15m_bps`** (`ablation_signals_bg05.rs:10,153-194,227-245`, `ablation_v43_sensors.rs:134`):
  Sobre el anillo de 16 cierres 1-minuto `mids_1m: [(i64, f64); 16]` (ultimo `mid = (bid + ask) * 5e-9` de cada minuto): mientras `mids_len < 16` devuelve `0.0`; con 16 puntos calcula 15 retornos logaritmicos consecutivos:
  $$\sigma_{15\text{m}} = 10^4 \cdot \sqrt{\sum_{k=1}^{15} \left(\ln \frac{P_k}{P_{k-1}}\right)^2}$$
- **`exit_er_5m`** (`ablation_signals_bg05.rs:249-267`, `ablation_v43_sensors.rs:135`):
  Kaufman Efficiency Ratio sobre los ultimos 6 puntos `1m` (5 intervalos; `0.0` si `mids_len < 6` o denominador `<= 0`):
  $$\text{ER}_{5\text{m}} = \operatorname{clamp}_{[0, 1]}\!\left(\frac{|P_{t} - P_{t-5}|}{\sum_{j=1}^{5} |P_{t-5+j} - P_{t-6+j}|}\right)$$
- **`exit_opp_l5_e8`** (`ablation_signals_bg05.rs:58-85,153-163,271-277`, `ablation_v43_sensors.rs:128`):
  `resolve_book_l5_e8` toma `bid_l5_e8`/`ask_l5_e8` precalculados si `> 0`, o suma `floor(px_i * qty_i / 1e8)` de los primeros 5 niveles; `opp_l5_e8(side)` devuelve `latest_ask_l5_e8` si cierra `Long`, o `latest_bid_l5_e8` si cierra `Short`.

### 3.4 BG-06 — Friccion de Ejecucion en Salida

- **`exit_queue_wait_ms`** (`src/application/ablation_fifo_types.rs:106-124`, `src/application/ablation_v43_sensors.rs:141-151`, `src/application/ablation_policy.rs:189`):
  En `f_rep`, `queue_wait_ms = floor(max(0, fill_recv_ns - placed_ns) / 10^6) * [not is_taker]`. Al cerrar via `resolve_exit_queue_wait_ms(reason, is_taker, fifo_wait_ms)`:
  $$\text{exit\_queue\_wait\_ms} = \begin{cases} \text{fifo\_wait\_ms}, & \neg\,\text{is\_taker} \land \text{reason} = \texttt{TakeProfitSv} \\ 0, & \text{Taker TP},\ \texttt{Prune*},\ \texttt{CycleFlushV2},\ \texttt{IsolatedLiquidation},\ \texttt{EndOfStreamMtm} \end{cases}$$
- **`stop10_hit_spread_bps` y `stop10_hit_same_l5_e8`** (`src/application/ablation_bg01_eval.rs:147-153,206-216,248,277-278`):
  Solo en el **primer** tick dentro de los `60 s` post-TP donde `d_tp_bps <= -10.0` (`(done_mask & 8) == 0`), fija `done_mask |= 8` y congela:
  $$\text{stop10\_hit\_spread\_bps} = \frac{2 \cdot 10^4 \cdot (\text{ask} - \text{bid})}{\text{ask} + \text{bid}}, \qquad \text{stop10\_hit\_same\_l5\_e8} = \begin{cases} \text{bid\_l5\_e8}, & \text{Long} \\ \text{ask\_l5\_e8}, & \text{Short} \end{cases}$$
  Si nunca toca `-10 bps` en los `60 s`, `build_bg01_record` serializa ambos campos como JSON `null` explicito (`Option::None`).

---

## 4. Matriz Final `6x4 = 24` Portafolios, Purga `M1`/`CycleV1` y Union Exacta de `24` Simbolos

### 4.1 Los `6` Brazos Canonicos (`M3 -> M5 -> M4`) x `4` Tiers = `24` Portafolios

- **Tiers (`4`)**: `Tier100` (`$100`), `Tier200` (`$200`), `Tier1000` (`$1,000`), `Tier2000` (`$2,000`) (`CapitalTier::ALL`, `src/domain/signals/ablation_types.rs:34-40`).
- **Reglas invariantes**: `CycleV2` unificado (`LOCKED_24H`, rampa `1000 -> 3500 bps`, `BASE_V2_35`), `1B = NONE`, `0` cambios de estrategia vs SCAR-LOCK, `M_CUM_REF = 334` (`src/application/ablation_runner.rs:18`, `t_crit = 4.1739` en `scripts/web_observatory/__init__.py:7`).

| Orden | `ArmId` (Rust) | Vault / Web / Short | Universo | Arquitectura / Defensa |
|---:|---|---|---|---|
| 1 | `M3Ref` (`M3_REF`) | `M3_Ref` / `M3Ref` / `M3R` | `M3_11` (`11`) | `M2SteroidsConfig` + Option A+ + Podas `0/1/2A/2B` |
| 2 | `M3CycleV2` (`M3_CYCLE_V2`) | `M3_CycleV2` / `M3CycleV2` / `M3V2` | `M3_11` (`11`) | `CycleV2` (`BASE_V2_35`) + `Hyper1200` + `VolCap 120` + `NET_50_50` + `KEEP_30M` |
| 3 | `M5HeavyRef` (`M5_HEAVY_REF`) | `M5_Heavy_Ref` / `M5HeavyRef` / `M5R` | `M5_HEAVY_17` (`17`) | `M2SteroidsConfig` + Option A+ + Podas `0/1/2A/2B` (`1:1` sobre `M3_11`) |
| 4 | `M5HeavyCycleV2` (`M5_HEAVY_CYCLE_V2`) | `M5_Heavy_CycleV2` / `M5HeavyCycleV2` / `M5V2` | `M5_HEAVY_17` (`17`) | `CycleV2` (`BASE_V2_35`) + `Hyper1200` + `VolCap 120` + `NET_50_50` + `KEEP_30M` |
| 5 | `M4Ref` (`M4_REF`) | `M4_Ref` / `M4Ref` / `M4R` | `UNIVERSE_18` (`18`) | `M2SteroidsConfig` + Option A+ + Podas `0/1/2A/2B` (Control longitudinal) |
| 6 | `M4FortressV3` (`M4_FORTRESS_V3`) | `M4_FortressV3` / `M4FortressV3` / `M4F3` | `UNIVERSE_18` (`18`) | `CycleV2` (`BASE_V2_35`) + `Hyper1200` + `VolCap 120` + `StormShield A2.4 (72/40)` |

- **7 Diferenciales Causales Pareados (`src/application/ablation_metrics.rs:132-145,309-316`)**:
  1. `m3_v2_minus_m3_ref`: `M3CycleV2 - M3Ref`
  2. `m5_heavy_v2_minus_m5_heavy_ref`: `M5HeavyCycleV2 - M5HeavyRef`
  3. `m5_heavy_v2_minus_m3_v2`: `M5HeavyCycleV2 - M3CycleV2`
  4. `m5_heavy_ref_minus_m3_ref`: `M5HeavyRef - M3Ref`
  5. `m4_fortress_v3_minus_m4_ref`: `M4FortressV3 - M4Ref`
  6. `m4_ref_minus_m3_ref`: `M4Ref - M3Ref`
  7. `m4_fortress_v3_minus_m3_v2`: `M4FortressV3 - M3CycleV2`

### 4.2 Purga `M1` / `CycleV1` y Union Exacta de `24` Simbolos (`MAX_TRACKED_SYMS = 24`)

- **Purga completa**: Eliminados `M1Ref`, `M1CycleV1`, `M1CycleV2`, `M1FortressV3`, `HIVOL_12`, `FILUSDT`, `IOTXUSDT`, `NMRUSDT`, `RIVERUSDT`, `ZETAUSDT` y `CycleFlushVariant::V1` (`M3CycleV1`, `M4CycleV1`) del codigo activo Rust (`src/domain/arms/mod.rs`, `src/domain/cycle_flush_types.rs`). Nota: El Web Observatory preserva lectura historica de baules V4.1/V4.2.1 via `scripts/web_observatory/vault_history.py`, rechazando con HTTP `400` cualquier consulta a brazos/simbolos purgados en runtime V4.3.
- **Conjuntos exactos (`src/domain/arms/universes.rs:7-74`, `DOCS/v43_m5_heavy_universe_ex_ante.json`)**:
  - `ORACLE_SYMBOL` (`1`, nunca operable): `BTCUSDT`.
  - `M3_11` (`11`, excluye `PENDLEUSDT`): `ADAUSDT, AVAXUSDT, DOGEUSDT, DOTUSDT, LINKUSDT, NEARUSDT, SOLUSDT, SUIUSDT, UNIUSDT, XLMUSDT, XRPUSDT`.
  - `M5_HEAVY_EXTRA_6` (`6`, agregados a `M3_11` para formar `M5_HEAVY_17`): `AAVEUSDT, LTCUSDT, INJUSDT, HBARUSDT, APTUSDT, OPUSDT` (del scan `v43_m5_heavy_universe_ex_ante.json`: `M5_HEAVY_FINAL` = `M3_11 + AAVEUSDT` [`N_eff_eigen = 2.8884` vs `M3_11 = 2.6827` y `M4_CURRENT_18 = 5.3975`], mas `5` `OBSERVE_ONLY` [`LTCUSDT, OPUSDT, INJUSDT, HBARUSDT, APTUSDT`]; `verdict = OBSERVE_ONLY_FALLBACK`).
  - `UNIVERSE_18` (`18`, control longitudinal): `M3_11` + `PENDLEUSDT` + `EXTRA_6` (`EDENUSDT, ENAUSDT, STRKUSDT, 1000PEPEUSDT, AAVEUSDT, ALGOUSDT`).
  - **Union Exacta (`all_v43_tradeable_union()` = `23` operables + `BTCUSDT` = `24` = `MAX_TRACKED_SYMS`)**: `1000PEPEUSDT, AAVEUSDT, ADAUSDT, ALGOUSDT, APTUSDT, AVAXUSDT, BTCUSDT [Oracle], DOGEUSDT, DOTUSDT, EDENUSDT, ENAUSDT, HBARUSDT, INJUSDT, LINKUSDT, LTCUSDT, NEARUSDT, OPUSDT, PENDLEUSDT, SOLUSDT, STRKUSDT, SUIUSDT, UNIUSDT, XLMUSDT, XRPUSDT`.

---

## 5. Evidencia Verbatim de Compuertas (Gates 1, 2 y 3)

### Gate 1 — Rust Format, Clippy, Test Suite y Release Build

- `cargo fmt --all -- --check`: **OK** (verificado `FMT_RC=0`).
- `cargo clippy --all-targets -- -D warnings`: **OK** (verificado `CLIPPY_RC=0`).
- `cargo test --all-targets`: **22/22 targets PASS**, incluyendo `tests/v43_c_matrix_and_bg_sensors_tests.rs` **8/8 PASS** (verificado localmente en `0.33s`: `point1_matrix_6x4_24_symbols_mcum334_7_diffs_and_zero_drift`, `point2_m5_heavy_1to1_parity_on_m3_11_and_exclusive_extra6_firing`, `point3_bg01_tier100_all_6_arms_under_no_post_close_and_zero_other_tiers`, `point4_bg04_matrices_a_b_executable_bbo_vs_mid_long_and_short_and_slot_size`, `point5_bg05_closed_form_tfi_sigma15m_er5m_opp_l5_zero_lookahead`, `point6_bg06_queue_wait_ms_and_stop10_spread_same_l5_capture_and_null`, `point6b_cycle_flush_v2_exit_queue_wait_ms_is_zero`, `point6c_vault_typed_serde_roundtrip_exposes_no_i128_flatten_or_tag_failure`).
- `cargo build --release --bin vortex-alfa`: **OK** (reportado PASS en Gate 1).

### Gate 2 — Python Integration, Web Observatory & Offline Certifier E2E / Chaos

- `python -B -m unittest -v scripts/tools/test_v4_integration.py scripts/web_observatory/test_v4_web_observatory.py`: **14/14 OK** en `4.245s`; Web Observatory `tracemalloc` peak = **`1.273 MiB < 25 MiB`** (verificado `4/4 OK` en `2.801s` con `peak=1.273 MiB` en `scripts/web_observatory/test_v4_web_observatory.py`).
- `python -B scripts/tools/certify_v4_e2e.py --offline-only`:
  - **`[CERT A PASS]`**: `v3_hits=0, v40_hits=0, hardcode_matrix_hits=0, v43_purge_hits=0, portfolios=24, m_cum_ref=334, bg01_counts=2x6, tracemalloc_peak_mib=0.814`.
  - **`[CERT C PASS]`**: Chaos `1..4` PASS, `tracemalloc_peak_mib=0.692`, `drift_e8=0`.

### Gate 3 — Invariantes de Higiene, Leyes D y Zero-Deploy

```text
TOTAL_SRC_RS=73
MAX_SRC_LINES=331
FILES_OVER_350=0
WEB_PY_FILES=22
MAX_WEB_PY_LINES=424
WEB_OVER_450=0
CARGO_DEPS=['thiserror','serde','serde_json']
DEV_DEPS=[]
CARGO_DIFF_BYTES=0
EXCLUDED_DIFF_BYTES=0
FORBIDDEN_SRC_HITS=0
BOM_FILES=0
CRLF_FILES=0
PYCACHE_DIRS=0
GIT_COMMITS=0
GIT_PUSHES=0
```

---

## 6. Checklist de Handoff Operativo (Zero-Deploy)

- [x] **Branch offline-ready**: `feat/v43-chassis` compilado, formateado (`LF`, UTF-8 sin BOM), sin `__pycache__`, `0` cambios en `Cargo.toml`/`Cargo.lock`.
- [x] **CLI `vortex-alfa` listo (`src/interfaces/cli_paper_live.rs`)**:
  ```bash
  ./target/release/vortex-alfa paper-live-ablation \
    --input - --rtt-ms 4.0 --pulse-secs 60 --tiers 100,200,1000,2000 \
    --vault-dir data_local/vault_v4_168h --out-jsonl /dev/null \
    --summary-json data_local/v4_168h_summary.json --no-post-close-telemetry
  ```
- [x] **Feeder (`scripts/live_feeder_bybit.py`)**: `--universe v43` (`24` simbolos) con `bid_l5_e8`/`ask_l5_e8` en `BookL2` y `feeder_rss_kib` en `feeder_status` (`RSS_15M`).
- [x] **Web Observatory `:8794` (`scripts/web_observatory/`)**: Matriz dinamica `6x4` (`/matrix`), `BG01_1T` (`BG-04` + `BG-06`), sensores `BG-05` en Tab 4 (`exit_tfi_10s`, `exit_sigma_15m_bps`, `exit_er_5m`, `exit_opp_l5_e8`, `exit_queue_wait_ms`), `0` CDNs, retrocompatibilidad V4.1/V4.2.1 (`vault_history.py`).
- [x] **Telegram (`scripts/vortex_alfa4_telegram.py`)**: `--tiers Tier100 --heartbeat-secs 0 --include-tp-arm M3CycleV2,M5HeavyCycleV2,M4FortressV3` (sin resumen EOF por defecto, `flight_blackbox_60s` y `shield_veto_signal` ignorados).
- [x] **Confirmacion Zero-Deploy / Sin Mutaciones Prohibidas**: `0` despliegues a `sniper-tokio*`, `0` cambios en `data_local/` o `scripts/research/`, `0` `git commit`, `0` `git push`.
