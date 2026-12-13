# VORTEX-ALFA-4 — Auditoría Cruzada Forense V3 (`47.80 h`) sobre Código Fuente y Baúles V4 (`29.50 h`)

> **Estado**: Auditoría Cruzada SCAR-LOCK en Solo Lectura (`0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `8` scripts congelados previos) | **Commit Auditado (`src/`)**: `f73f35b` (`main`, `50` archivos `.rs`) | **Snapshot Principal**: [`data_local/audit_v4_29h/`](../data_local/audit_v4_29h) (`run_id = v4_run_1796971295642423523`, `pulse_seq = 1770`, `obs_h = 29.5003 h`, `2026-12-11 06:41:36 .. 2026-12-12 12:11:37 UTC`, `14,828` trades sellados, `drift_e8 = 0`, LITE `QA = 0`) | **Snapshots Streaming `echo_zero`**: [`data_local/audit_v4_18h/`](../data_local/audit_v4_18h) (`18.05 h`, `p=1083`), [`audit_v4_14h/`](../data_local/audit_v4_14h), [`audit_v4_19h/`](../data_local/audit_v4_19h) | **Script Nuevo**: [`audit_v3_cross_findings_v4.py`](../scripts/research/audit_v3_cross_findings_v4.py) (`6/6 --self-test`, `exit 0`, stdlib pura, `O(1)` RAM) | **Objetivo**: Requisitos bloqueantes Blueprint V4.1 (corte V4.0 sellado `56.00 h`, domingo `2026-12-13 11:42 CLT`)

---

## 1. Veredicto Ejecutivo y Matriz de Indemnidad de Estudios Previos V4

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA**:
> - **`[CODE_AUDIT]`**: Inspección estática directa de `src/` (`HEAD f73f35b`), historial `git` (`c2397c7 -> 9c0f70c`), y de los `8` scripts congelados en [`scripts/research/`](../scripts/research) con citas exactas `file:line`.
> - **`[EMPIRICAL_REAL]`**: Mediciones causales selladas en memoria (`close_ts_ns <= ls_ts`, `ts_ns <= ls_ts`) sin mutar disco sobre [`data_local/audit_v4_29h/`](../data_local/audit_v4_29h) (`29.5003 h`, `+9` trades y `+1` `markout_update` trailing recortados) y en streaming `O(1)` RAM sobre [`audit_v4_18h/`](../data_local/audit_v4_18h) / `14h` / `19h`.
> - **`[INFERENCE]`**: Implicaciones operativas de diseño y parches propuestos para Blueprint V4.1 (`post_close_update`, aislamiento de universo, congelamiento `M3_Ref`).
> - **`[UNKNOWN]` / `[UNKNOWN hasta 56h]` / `[UNKNOWN_NO_V3_LOCAL_VAULT]`**: Magnitudes que no pueden observarse sin el corte V4.0 `56.00 h` (`CycleFlush` lleva `0` eventos a `29.50 h`) o sin un snapshot local de VORTEX-ALFA-3 (no existe baúl V3 en disco para paridad tick-a-tick contra `sniper-tokio`).

### 1.1 Veredicto Ejecutivo de los 4 Hallazgos Cruzados V3 -> V4

| # | Hallazgo Importado de V3 (`47.80 h`) | Estado en V4 (`HEAD f73f35b` + `audit_v4_29h/` / `18h/`) | Impacto Real en V4 y Requisito Blueprint V4.1 |
|---|---|---|---|
| **1** | **Bug `Some(si)` cross-symbol en `markout_update`** | **`[CODE_AUDIT]` + `[EMPIRICAL_REAL]`**: **YA CORREGIDO en commit V4.0 `9c0f70c`** (`ablation_runner.rs:261-262` y `:320` usan `self.spec_reg.index_of(&b.record.symbol)`). En `audit_v4_29h/`: **`0 / 14,826`** eventos `> 2,000 bps` y **`0 / 7,718` (`0%`)** corruptos en `TakeProfitSv`. **Nuevo hallazgo V4**: `17` cierres no-TP (`> 500 bps`) muestran **distorsión VWAP multi-tramo** (`ref_px_e8 = exit_px_e8` promedia TP parciales previos con liquidación/prune final, hasta `-1,846.3 bps` @1s en `EDENUSDT`). | `latest_state.json` (`MarkoutTracker` post-entrada) y `drift_e8 == 0` intactos (`0` corrupción). Para V4.1 (`post_close_update`): parchear 3 riesgos residuales (`self.spec_syms`, `bbo`/`sg` por fill en `ArmRuntime::fills`, `b_lpx` filtrado) + emitir `last_exit_px_e8` en lugar de VWAP mezclado. |
| **2** | **Bloat `echo_zero` (`queue_abort` `c==0`) y `feeder_status == 0`** | **`[CODE_AUDIT]` + `[EMPIRICAL_REAL]`**: **100% REPRODUCIDO EN V4**. `audit_v4_29h/` es LITE (`grep -v '"queue_abort"'`, `QA = 0`, aunque `ledger_qa = 313,126`). En el snapshot completo `audit_v4_18h/`: `914,379` `queue_abort`, de los cuales **`820,896` (`89.78%`) son `cancelled_orders == 0`** (`127.82 / 146.13 MB = 87.47%` ahorrables; consistente en `14h` `89.95%` y `19h` `89.80%`). **`feeder_status == 0`** estructural (`0` call-sites en `cli_paper_live.rs` / `src/`). | Agregar guarda `if cancelled == 0 { return None; }` en `ablation_hooks.rs:212-214` (reduce ~87.5% del disco de `events.jsonl` y evita supresión multi-tier por `qa_logged[arm_idx]`). Opcional: emitir `FeederStatus` en V4.1 para diferenciar caídas de feed vs sequía de mercado. |
| **3** | **Spillover `EXTRA_6 -> STANDARD_12` (`M4_Ref` / `M4_CycleV1` vs `M3_Ref`)** | **`[EMPIRICAL_REAL]`**: Confirmado severo en V4 a `29.50 h`. Vetos `slot_cap` suben **`8.577x`** en `M4_Ref` (`424,709` vs `49,519`) y **`5.792x`** en `M4_CycleV1` (`286,794`). Los trades en `STANDARD_12` caen **`-35.02%`** (`154` vs `237`) en `M4_Ref` y **`-37.55%`** (`148` vs `237`) en `M4_CycleV1`, con pérdida de `-$17.50` / `-$18.90` en `Closed Net$` y `-$34.07` / `-$35.46` en `EqMTM_sub`. `CycleFlush = 0` (`[UNKNOWN hasta 56h]`). | Confirmado que mezclar `EXTRA_6` y `STANDARD_12` bajo `MAX_TOTAL_SLOTS = 10` / `V13_MAX_SAME_SIDE_SLOTS = 5` canibaliza `STANDARD_12`. Para V4.1, evaluar particionamiento/aislamiento de slots por sub-universo antes de escalar `UNIVERSE_18`. |
| **4** | **Paradoja Glosten-Milgrom & Desduplicación `M3_Ref` (Mediana/IQR)** | **`[EMPIRICAL_REAL]`**: En la celda extrema `sig60 >= 25 & |s_3f| >= 0.60`, la **mediana (`p50`) de `mk60` es `<= 0` o cercana a `0` en los `5` brazos canónicos** (`M3_Ref`: `p50_raw = -1.63`, `p50_ded = -1.34`, `IQR = 70.28 / 57.33`, `n_raw = 21`, `n_eff = 8`, inflación `2.62x`), mientras la media positiva (`+7.19..+15.91`) obedece a cola derecha extrema (`p75 = +42..+47`). Globalmente `M3_Ref` (`n_raw = 231`, `n_eff = 120`, `1.93x`) tiene `p50_ded = +0.98 bps` (`+0.78 bps` ALL-clean), `WR = 97.5%`, `Net = +$50.38`. | **Dictamen `NO-GO` confirmado**: mantener **`M3_Ref` congelado** (sin tocar su TP en V4.1). Las reglas de upside `g_sweet` (`sig60 < 25 & |s_3f| < 0.60`, donde `M1`/`M4` sí tienen `p50_ded = +4.65..+6.63 bps` e `IQR = 21.5..23.7`) aplican exclusivamente a los universos HiVol/Expanded. |

### 1.2 Matriz de Indemnidad de los 8 Scripts Congelados (`scripts/research/`) `[CODE_AUDIT]`

| # | Script Congelado | ¿Lee `markout_update`? | Filtro `exit_reason` en Cálculos de Markout (`file:line`) | Dictamen |
|---|---|---|---|---|
| 1 | [`audit_v4_14h_v41_feasibility.py`](../scripts/research/audit_v4_14h_v41_feasibility.py) | **SÍ** (`events.jsonl:203`) | Tablas 2A/2B/2C/2D (`:362,:381,:447,:470`), 3B (`:524`), 4A (`:647`): estrictamente `TakeProfitSv`. **Excepción en `section_4_m3_audit` (`:587,:593,:612-615`)**: **SIN FILTRO (`sub = tr`)**. | **CONTAMINADO (aislado únicamente en `section_4_m3_audit`)**: promedió `1` `PruneAntiStub` del mismo símbolo (`Control2000 tid=86 LINKUSDT Long`, `mk60 = -7.82 bps`), sesgando `M3_Ref Control2000` (`+0.49 -> +0.34 bps`) y `M3_Ref ALL` (`+0.76 -> +0.71 bps`, `n=162 -> 163`) en [`V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md`](./V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md). |
| 2 | [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py) | **NO** (`0` hits) | Solo lee precios mark de `funding_settlement` y `liquidation` (`:497,:510-519`). | **100% INDEMNE** (no usa `markout_update`). |
| 3 | [`lab_v2_convex12_first_pass.py`](../scripts/research/lab_v2_convex12_first_pass.py) | **NO** (`0` hits) | Solo lee conteos de eventos y precios mark `EDENUSDT` (`:311-319,:335-343`). | **100% INDEMNE** (no usa `markout_update`). |
| 4 | [`lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py) | **NO** (`0` hits) | Solo lee conteos diagnósticos `ev_counts` (`:673-681,:934`). | **100% INDEMNE** (no usa `markout_update`). |
| 5 | [`lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) | **SÍ** (`events.jsonl:1101`) | **100% `TakeProfitSv`** en Capa 1 `g_sweet` (`:1667,:1747,:1767`), `M3_Ref` (`:1787-1794,:1804` — ya corregido respecto al script 14h), y Capa 5 Ladder (`:3485,:3507-3514,:3609-3616`). Paridad no-numérica usa todos los trades (`:1329-1361`). | **100% INDEMNE** (strict `TakeProfitSv` en todas las métricas de EV y markout). |
| 6 | [`audit_v4_22h_delta.py`](../scripts/research/audit_v4_22h_delta.py) | **SÍ** (`events.jsonl:403`) | **100% `TakeProfitSv`** en Tabla 1E `M3_Ref` (`:565,:572-575`). | **100% INDEMNE**. |
| 7 | [`audit_v4_29h_post_unlock.py`](../scripts/research/audit_v4_29h_post_unlock.py) | **SÍ** (`events.jsonl:583`) | **100% `TakeProfitSv`** en Tabla 2E `M3_Ref` (`:968,:975-978`). | **100% INDEMNE**. |
| 8 | [`lab_win_upside_29h.py`](../scripts/research/lab_win_upside_29h.py) | **SÍ** (`events.jsonl:598`) | **100% `TakeProfitSv`** vía `collect_tps` (`:797`) en Sec 2/3/4 y en Sec 6 Familia 4 `fill_ratio` (`:1829,:1833-1834,:1843` separa explícitamente `b_all` para `Cat%` y `b_tps`/`b_mk` para markout). | **100% INDEMNE**. |

*(Ninguno de los 8 scripts consume `latest_state.json["snapshots"][i]["markout_1s/5s/15s_bps"]`.)*

---

## 2. Auditoría de Código (`src/`) y Baúles (`audit_v4_29h/`): `Some(si)` Cross-Symbol y Distorsión VWAP

### 2.1 Auditoría de `on_trade_closed(...)` y Resolución de `sym_idx` `[CODE_AUDIT]`

En el baseline V1.3.1 (`c2397c7`), [`ablation_runner.rs`](../src/application/ablation_runner.rs) pasaba `Some(si)` (índice del símbolo del tick actual) a `v.on_trade_closed(...)`. Sin embargo, **el commit V4.0 `9c0f70c` (`feat(v4): implement 9-arm Cycle-Flush ablation lab`) ya corrigió ambos call-sites en `src/`**:

1. [`src/application/ablation_runner.rs:258-264`](../src/application/ablation_runner.rs#L258-L264) (`AblationRunner::step_arms`):
   ```rust
   for b in &closed {
       on_trade(&b.record)?;
       if let Some(v) = self.vaults.as_mut() {
           let b_si = self.spec_reg.index_of(&b.record.symbol);
           v.on_trade_closed(arm_idx, b_si, b, lpx)?;
       }
   }
   ```
   Aquí `si` (`line 180`) es el símbolo del evento entrante, pero NO se usa para `on_trade_closed`; se resuelve `b_si = self.spec_reg.index_of(&b.record.symbol)`.
2. [`src/application/ablation_runner.rs:317-322`](../src/application/ablation_runner.rs#L317-L322) (`AblationRunner::finish_with`):
   ```rust
   for b in arm.close_eof_all(&self.books, self.last_recv_ns)? {
       on_trade(&b.record)?;
       if let Some(v) = self.vaults.as_mut() {
           v.on_trade_closed(arm_idx, self.spec_reg.index_of(&b.record.symbol), &b, None)?;
       }
   }
   ```
   Existen exactamente estos **`2` call-sites** en todo `src/`. Además, [`ablation_runner.rs:190-192`](../src/application/ablation_runner.rs#L190-L192) llama a `v.on_book_mid(si, m, ts.0)` en el mismo espacio de índices `SpecRegistry` que `b_si`.

### 2.2 Análisis Ruta por Ruta de `ExitReason` y Cierres Cross-Symbol vía `release_eligible` `[CODE_AUDIT]`

En [`src/application/ablation_fifo.rs:158-268`](../src/application/ablation_fifo.rs#L158-L268), tanto `on_book` (`:167`) como `on_trade` (`:179`) ejecutan `self.release_eligible(r, e, &mut fills)` (`:206-219`), que libera **todos** los `InFlightCmd` vencidos de **cualquier símbolo** tras el RTT. Dentro de `exec_cmd` (`:220-268`), `Place`, `Cancel` y `Amend` nunca emiten fills; **solo `WireAction::TakerClose` (`:249-265`) genera un `FillReport` en `release_eligible`** (usando correctamente el BBO de su propio símbolo `self.books.get(&s)`):

| `ExitReason` (`ablation_enums.rs:61-74`) | Origen y Tipo de Orden | ¿Puede cerrar en tick de OTRO símbolo? | ¿Hereda `Some(si)` en `HEAD f73f35b`? |
|---|---|---|---|
| `TakeProfitSv` | Maker `post_only` vía `tp_set` (`ablation_hooks.rs:72-73`) o requote L1 (`ablation_pruning.rs:270-276`). Sin fallback taker. | **NO** — `on_trade` exige `o.symbol == s` (`ablation_fifo.rs:184`). | **NO** |
| `PruneEmergency` | Taker `WireAction::TakerClose` vía `trigger_emergency_close` (`ablation_pruning.rs:148-149`, L2A/L2B en brazos `Ref`). | **SÍ** — `release_eligible` lo ejecuta en el primer `BookL2`/`Trade` tras RTT. | **NO** (corregido con `b_si` en `9c0f70c`). |
| `PruneAntiStub` | Maker `send_stub_maker` (`:112-127`, 60s) -> Taker fallback `submit_taker_close` (`:215-225`). | **Maker: NO. Taker fallback: SÍ** (vía `release_eligible`). | **NO** (corregido con `b_si`). *Nota: ver riesgo parcial en `fills:157-165`.* |
| `IsolatedLiquidation` | Síncrono directo en ledger (`ablation_runner.rs:250-257`, `ablation_ledger.rs:298-319`), sin pasar por FIFO. | **NO** — evaluado únicamente con `lpx` del símbolo del tick `sym`. | **NO** |
| `CycleFlushV1` / `CycleFlushV2` | Taker inmediato `submit_taker_close` sobre todos los rojos (`ablation_cycle_flush.rs:159,226-229`). | **SÍ** — múltiples rojos en cola liberados por el primer tick elegible tras RTT. | **NO** (`9c0f70c` creó `CycleFlush` y corrigió `b_si` simultáneamente). |
| `CycleFlushV3` | Fase 1 (`<30s`): Maker `send_maker` (`ablation_cycle_flush.rs:191-193,231-233`). Fase 2 (`>=30s` `EXECUTING_MAKER -> Taker`): `cancel_sym_all` + `submit_taker_close` (`:180-196`). | **Fase 1 Maker: NO. Fase 2 Taker: SÍ** (vía `release_eligible`). | **NO** (`b_si` en `ablation_runner.rs:261-262`). |
| `EndOfStreamMtm` | Cierre batch en `finish_with` (`ablation_runner.rs:317`, `ablation_ledger.rs:320-332`). | N/A (EOF). | **NO** (`ablation_runner.rs:320`). |

### 2.3 Verificación Empírica en `audit_v4_29h/` (`14,828` trades, `14,826` `markout_update`) `[EMPIRICAL_REAL]`

El escaneo exhaustivo de los `9` baúles sellados de `audit_v4_29h/` confirma:
- **Integridad de cruce**: `14,826 / 14,826` (`100.0%`) pares `(tier, trade_id)` coinciden exactamente en `arm`, `symbol`, `side`, `ref_ts_ns == close_ts_ns`, `ref_px_e8 == exit_px_e8` y `completed == True`. Quedan solo `2` trades in-flight (`<= 65s`, `mature_missing = 0`).
- **Corrupción cross-symbol `> 2,000 bps`**: **`0 / 14,826` (`0` casos)** en los `9` baúles (`TakeProfitSv = 0 / 7,718`).
- **Umbral sensible `> 500 bps`**: **`31 / 14,826`** eventos en total, clasificados exactamente en **2 causas legítimas/intrínsecas (cero intercambio de símbolos)**:
  1. **`REAL_VOL_MOVE_TP` (`14` eventos)**: Todos pertenecen al mismo impulso de mercado `EDENUSDT Long TakeProfitSv` (`mo1 = +103.9..+110.7`, `mo5 = -21.0..-42.2`, `mo15 = +239.8..+276.4`, `mo60 = +588.6..+636.5 bps`) replicado entre `M1_CycleV1..V3`, `M1_Ref` y `M4_Ref`. Cero salto instantáneo a `1s`.
  2. **`VWAP_PARTIAL_EXIT_ARTIFACT` (`17` eventos)**: **`9` `IsolatedLiquidation`** (`3` en `M1_CycleV1..V3` + `6` en `M4_CycleV1..V3`) y **`8` `PruneEmergency`** (`4` en `M1_Ref` + `4` en `M4_Ref`). Causa raíz verificada en [`ablation_telemetry.rs:148-151`](../src/application/ablation_telemetry.rs#L148-L151) y [`ablation_markout_queue.rs:37`](../src/application/ablation_markout_queue.rs#L37): cuando una posición tuvo salidas TP parciales previas (`acc.closed_qty_e8 > 0`), `exit_px_e8` registra el **VWAP mezclado** entre los TPs parciales y la salida final por liquidación/prune (`vwap_ret = -123.1 bps` frente a `mae = 1951.7 bps`), por lo que `TradeMarkoutQueue` mide el primer `mid_e8` a `+1s` contra un `ref_px_e8` desplazado, fabricando un salto artificial de hasta **`-1,846.29 bps`** en el mismo símbolo (`EDENUSDT`).

**Top-10 peores outliers (`> 500 bps`) en `audit_v4_29h/`:**

| # | Brazo | Tier | `tid` | Símbolo / Lado | `ExitReason` | `entry_px_e8` -> `ref_px_e8` (VWAP) | `mae_bps` | `(mo1, mo5, mo15, mo60)` bps | Clasificación |
|---:|---|---|---:|---|---|---|---:|---|---|
| 1 | `M1_CycleV1` | `Tier500` | 1308 | `EDENUSDT` Short | `IsolatedLiquidation` | `7906000 -> 8003349` | `1951.7` | `(-1846.3, -1786.9, -1780.1, -1809.4)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 2 | `M1_CycleV2` | `Tier500` | 1308 | `EDENUSDT` Short | `IsolatedLiquidation` | `7906000 -> 8003349` | `1951.7` | `(-1846.3, -1786.9, -1780.1, -1809.4)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 3 | `M1_CycleV3` | `Tier500` | 1308 | `EDENUSDT` Short | `IsolatedLiquidation` | `7906000 -> 8003349` | `1951.7` | `(-1846.3, -1786.9, -1780.1, -1809.4)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 4 | `M4_CycleV1` | `Tier500` | 1074 | `EDENUSDT` Short | `IsolatedLiquidation` | `10164000 -> 11064197` | `1956.4` | `(-989.0, -924.9, -914.9, -939.8)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 5 | `M4_CycleV2` | `Tier500` | 1074 | `EDENUSDT` Short | `IsolatedLiquidation` | `10164000 -> 11064197` | `1956.4` | `(-989.0, -924.9, -914.9, -939.8)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 6 | `M4_CycleV3` | `Tier500` | 1074 | `EDENUSDT` Short | `IsolatedLiquidation` | `10164000 -> 11064197` | `1956.4` | `(-989.0, -924.9, -914.9, -939.8)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 7 | `M1_Ref` | `Tier500` | 1023 | `RIVERUSDT` Short | `PruneEmergency` | `97600000 -> 99385190` | `948.8` | `(-718.4, -730.0, -831.1, -607.2)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 8 | `M1_Ref` | `Tier500` | 1674 | `EDENUSDT` Short | `PruneEmergency` | `10164000 -> 10593279` | `944.5` | `(-506.2, -709.1, -772.4, -801.2)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 9 | `M4_Ref` | `Tier500` | 1266 | `EDENUSDT` Short | `PruneEmergency` | `10164000 -> 10595571` | `944.5` | `(-503.9, -706.8, -770.1, -798.9)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |
| 10 | `M1_Ref` | `Control2000` | 2077 | `EDENUSDT` Long | `PruneEmergency` | `11809000 -> 11606518` | `947.6` | `(-786.6, -763.4, -765.5, -395.1)` | `VWAP_PARTIAL_EXIT_ARTIFACT` |

**Impacto en `latest_state.json` y `PortfolioLedger`**: **`0%`**. `latest_state.json` (`ablation_metrics.rs:223-225`) lee únicamente `ArmRuntime.markouts: MarkoutTracker` (markouts **post-entrada** alimentados en `ablation_policy.rs:138`, donde todos los valores están en rango limpio `< 100 bps`). `PortfolioLedger` (`ablation_ledger.rs`) no tiene dependencia alguna sobre `TradeMarkoutQueue`, manteniendo `global_max_abs_drift_e8 = 0`.

### 2.4 Riesgos Residuales en `HEAD f73f35b` y Parche Requerido Antes de `post_close_update` (V4.1) `[CODE_AUDIT]` + `[INFERENCE]`

Antes de conectar `post_close_update` en V4.1, se requieren `4` correcciones quirúrgicas:
1. **Eliminar fallback de índice legado `operable_symbol_index`** (`ablation_markout_queue.rs:106` -> `ablation_vault.rs:103-132`): `operable_symbol_index` usa el orden estático de `12` símbolos (inconsistente con `SpecRegistry` `0..23` y devuelve `None` para `HIVOL_12`/`EXTRA_6`). Resolver `resolved_si = self.spec_syms.iter().position(|s| s == &bundle.record.symbol)` dentro de `AblationVaultHub::on_trade_closed` (con fallback a `sym_idx` solo si `self.spec_syms.is_empty()` en tests).
2. **Separar `last_exit_px_e8` de `exit_px_e8` VWAP** (`ablation_telemetry.rs:140-185` -> `ablation_markout_queue.rs:37`): usar el precio real de cierre del último tramo (`xpx`) como `ref_px_e8` en `TradeMarkoutQueue` / `post_close_update` para erradicar la distorsión VWAP en cierres con TP parciales previos.
3. **Resolución por-fill de `(bbo, sg, si)` en `ArmRuntime::fills`** (`ablation_policy.rs:117-169`, `ablation_runner.rs:249`): actualmente `fills` recibe el `(si, bbo, sg)` del tick actual para todo `&[FillReport]`, lo que expone a `sync_unified_tp_after_partial_exit` (`:157-165`) a usar el BBO de otro símbolo si un `TakerClose` parcial de `PruneAntiStub` se libera vía `release_eligible` en otro tick. Pasar `&self.books` y resolver `books.get(s).copied()` por cada fill.
4. **Filtrar `lpx` en `on_trade_closed`** (`ablation_runner.rs:262`): pasar `let b_lpx = lpx.filter(|_| b.record.symbol == sym);` por seguridad defensiva si alguna vez se extendiera `liq_mark_px` fuera de `IsolatedLiquidation`.

---

## 3. Auditoría `echo_zero` (`queue_abort`) y `feeder_status == 0`

### 3.1 Causa Raíz Exacta en `src/` `[CODE_AUDIT]`

1. **`echo_zero` (`VaultEventRecord::QueueAbort { cancelled_orders: 0 }`)**:
   - [`ablation_hooks.rs:207-214`](../src/application/ablation_hooks.rs#L207-L214) (`abort_resting_queue_if_needed`) busca una orden `Entry` en `fifo.resting_for_symbol(s)` **sin excluir órdenes que ya poseen un `WireAction::Cancel { order_id }` pendiente en `fifo.in_flight`**.
   - Acto seguido llama a `fifo.cancel_entries_for_symbol(s, ts.0, ts.1)` ([`ablation_fifo.rs:301, 315-342`](../src/application/ablation_fifo.rs#L315-L342)), la cual **sí filtra `!has_c(id)`** (`:325`) y devuelve `0`, pero [`ablation_hooks.rs:214`](../src/application/ablation_hooks.rs#L214) retorna incondicionalmente `Some((reason, 0))` y `AblationVaultHub::on_queue_abort` ([`ablation_vault.rs:159-178`](../src/application/ablation_vault.rs#L159-L178)) escribe el JSONL con `cancelled_orders: 0` (mientras `ledger.queue_aborts_count += 0` no se infla).
   - **4 amplificadores verificados en `src/`**:
     1. *Ventana RTT de `4 ms`* (`ablation_fifo.rs:146-156, 213, 243`): la orden sigue en `fifo.resting` hasta que `release_eligible` ejecuta `Cancel`.
     2. *Ticks no-Bybit (`OracleBbo`, `OracleTrade`, `FundingTick`)* (`ablation_runner.rs:204-247` vs `:287-294`): `step_arms` corre `maybe_abort_resting_queue` en eventos Binance (`OracleBbo`/`OracleTrade`, que disparan `OracleToxic` / `AdverseQueueDepletion`), pero `match ev` **solo llama a `fifo.on_book` / `fifo.on_trade` (`release_eligible`) en `BookL2` / `Trade` Bybit**. Así, incluso vencido el RTT, cada evento Binance previo al siguiente tick Bybit repite `cancelled_orders: 0`.
     3. *Cancel previo en el mismo tick* (`ablation_runner.rs:275-286`): `run_cycle_flush`, `run_pruning` o `cancel_stale_entries` envían `Cancel` justo antes de `:287`.
     4. *Supresión multi-tier* (`ablation_runner.rs:195, 288-293`): `qa_logged` es por brazo (`[false; 9]`), de modo que si `Micro64` (tier `0`) emite `cancelled_orders: 0`, bloquea el log de una cancelación real `>= 1` de `Tier500`/`Control2000` en ese mismo tick.
   - **Parche mínimo V4.1** (`ablation_hooks.rs:212-214`): `if cancelled == 0 { return None; }` (y opcionalmente mover `qa_logged` por `(arm, tier)` o solo marcar `qa_logged` cuando `n > 0`).

2. **`feeder_status == 0`**:
   - `VaultEventRecord::FeederStatus` (`ablation_vault_types.rs:175-180`) y `AblationRunner::record_feeder_status` (`ablation_runner.rs:96-101`) existen, pero tienen **`0` call-sites en `src/interfaces/cli_paper_live.rs:136-196`** y en todo `src/application/` (solo `tests/v13_prompt0_infra_tests.rs:1171` lo invoca). `LiveEvent` no posee variante `FeederStatus` y [`live_feeder_bybit.py:245-260`](../scripts/live_feeder_bybit.py#L245-L260) imprime `[feeder health]` únicamente a `sys.stderr`.

### 3.2 Medición Streaming `O(1)` RAM en Baúles Locales `[EMPIRICAL_REAL]`

> [!NOTE]
> `data_local/audit_v4_29h/` fue descargado en modo **LITE** (`grep -v '"queue_abort"'`), por lo que sus `events.jsonl` registran `QA == 0` (`5.83 MB` totales) mientras `latest_state.json` reporta `ledger_qa = 313,126`. La medición empírica de `echo_zero` se ejecutó en streaming `O(1)` RAM sobre el snapshot completo `audit_v4_18h/` (y se contrastó con `audit_v4_14h/` y `audit_v4_19h/`).

| Snapshot Local | Pulsos | Eventos Sellados | `queue_abort` Total | `cancelled == 0` (`echo_zero`) | `cancelled >= 1` | `% echo_zero` | `feeder_status` | `MB` Ahorrables / Totales |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`audit_v4_18h` (FULL primario)** | `1,083` | `924,819` | `914,379` | **`820,896`** | `93,483` | **`89.78%`** | **`0`** | **`127.82 / 146.13 MB` (`87.47%`)** |
| `audit_v4_14h` (FULL secundario) | `940` | `869,116` | `859,551` | `773,156` | `86,395` | `89.95%` | `0` | `120.37 / 137.26 MB` (`87.69%`) |
| `audit_v4_19h` (FULL secundario) | `1,332` | `1,024,891` | `1,013,310` | `909,953` | `103,357` | `89.80%` | `0` | `141.77 / 162.03 MB` (`87.50%`) |
| `audit_v4_29h` (**LITE**) | `1,770` | `16,743` | `0` *(filtrado LITE)* | `0` *(LITE)* | `0` *(LITE)* | N/A (`313,126` en ledger) | **`0`** | `0.00 / 5.83 MB` |

Desglose en `audit_v4_18h/` por motivo: `OracleToxic` = `780,942` (`c==0`) vs `76,791` (`c>=1`, **`91.05%` echo_zero**); `AdverseQueueDepletion` = `39,954` (`c==0`) vs `16,692` (`c>=1`, **`70.53%` echo_zero**). Desglose por familia de brazos en `18h`: `M3_Ref` `91.04%` (`71,522 / 78,564`), `M1_Ref` `89.62%`, `M1_CycleV1..V3` `89.56%`, `M4_Ref` `89.89%`, `M4_CycleV1..V3` `89.67%`. *(Confirmación empírica de supresión multi-tier: en `18h`, `ledger_qa = 241,544` vs `93,483` eventos `c>=1` registrados.)*

---

## 4. Cruces Cuantitativos V3 vs V4 (`audit_v4_29h/`, `29.5003 h`)

### 4.1 Spillover de `EXTRA_6` sobre `STANDARD_12` en `M4_Ref` y `M4_CycleV1` vs `M3_Ref` `[EMPIRICAL_REAL]`

Universos exactos leídos de [`src/domain/arms/universes.rs:10-78`](../src/domain/arms/universes.rs#L10-L78):
- **`STANDARD_12` (`12`)**: `ADAUSDT`, `AVAXUSDT`, `DOGEUSDT`, `DOTUSDT`, `LINKUSDT`, `NEARUSDT`, `PENDLEUSDT`, `SOLUSDT`, `SUIUSDT`, `UNIUSDT`, `XLMUSDT`, `XRPUSDT`.
- **`EXTRA_6` (`6`)**: `EDENUSDT`, `ENAUSDT`, `STRKUSDT`, `1000PEPEUSDT`, `AAVEUSDT`, `ALGOUSDT` (disjuntos de `STANDARD_12`, formando `UNIVERSE_18`).

Topes de concurrencia en [`ablation_types.rs:25-27`](../src/domain/signals/ablation_types.rs#L25-L27) y [`common_layers.rs:12-45`](../src/domain/arms/common_layers.rs#L12-L45): `MAX_TOTAL_SLOTS = 10`, `V13_MAX_SAME_SIDE_SLOTS = 5`, `V13_MAX_DIR_IMBALANCE = 4`, penalidad convexa `is_imbalance_penalty` desde `side_imbalance >= 3`. La atribución de `Open Funding$` desde eventos `funding_settlement` desde `entry_ts_ns` hasta `ls_ts` reconcilia al nanodólar (`max_diff_e8 == 0`) contra `snap["funding_e8"] - sum(closed.funding_e8)` en los `9` portafolios analizados.

| Tier | Brazo | `slot_cap` Vetos (`M4/M3`) | `S12` Trades (`TP/St/Em/Lq`) | `S12` $\Delta$ Trades vs `M3` | `S12` Closed Net\$ | `S12` Z / uPnL\$ / OpFund\$ | `S12` `EqAdj$` ($\Delta$ vs `M3`) | `E6` Trades (`TP/St/Em/Lq`) | `E6` Closed Net\$ / `EqAdj$` | `Snap Eq-W0$` |
|---|---|---:|---|---:|---:|---|---:|---|---:|---:|
| `Micro64` | `M3_Ref` | `14,298` (`1.00x`) | `78` (`78/0/0/0`) | — | `+$1.31` | `3` / `-$0.45` / `-$0.004` | `+$0.87` | `0` | `$0.00` / `$0.00` | `+$0.86` |
| `Micro64` | `M4_Ref` | `146,458` (**`10.24x`**) | `50` (`50/0/0/0`) | **`-28` (`-35.90%`)** | `+$0.81` | `3` / `-$0.82` / `-$0.006` | `-$0.00` (**`-$0.87`**) | `550` (`541/0/9/0`) | `-$1.84` / `-$3.56` | `-$3.59` |
| `Micro64` | `M4_CycleV1` | `95,678` (**`6.69x`**) | `48` (`48/0/0/0`) | **`-30` (`-38.46%`)** | `+$0.76` | `3` / `-$0.82` / `-$0.006` | `-$0.05` (**`-$0.91`**) | `465` (`462/1/0/2`) | `+$1.06` / `-$1.32` | `-$1.39` |
| `Tier500` | `M3_Ref` | `16,830` (`1.00x`) | `78` (`77/1/0/0`) | — | `+$10.00` | `3` / `-$2.26` / `-$0.026` | `+$7.76` | `0` | `$0.00` / `$0.00` | `+$7.72` |
| `Tier500` | `M4_Ref` | `146,372` (**`8.70x`**) | `50` (`49/1/0/0`) | **`-28` (`-35.90%`)** | `+$6.33` | `3` / `-$5.49` / `-$0.042` | `+$0.87` (**`-$6.88`**) | `530` (`520/1/9/0`) | `+$20.91` / `+$9.23` | `+$10.06` |
| `Tier500` | `M4_CycleV1` | `95,471` (**`5.67x`**) | `48` (`47/1/0/0`) | **`-30` (`-38.46%`)** | `+$5.99` | `3` / `-$5.48` / `-$0.042` | `+$0.55` (**`-$7.21`**) | `446` (`439/5/0/2`) | `+$21.93` / `+$7.06` | `+$7.47` |
| `Control2000` | `M3_Ref` | `18,391` (`1.00x`) | `81` (`76/5/0/0`) | — | `+$39.12` | `1` / `-$8.32` / `-$0.099` | `+$30.89` | `0` | `$0.00` / `$0.00` | `+$30.76` |
| `Control2000` | `M4_Ref` | `131,879` (**`7.17x`**) | `54` (`50/4/0/0`) | **`-27` (`-33.33%`)** | `+$25.80` | `2` / `-$21.38` / `-$0.166` | `+$4.58` (**`-$26.32`**) | `507` (`492/6/9/0`) | `-$26.55` / `-$59.58` | `-$55.41` |
| `Control2000` | `M4_CycleV1` | `95,645` (**`5.20x`**) | `52` (`48/4/0/0`) | **`-29` (`-35.80%`)** | `+$24.78` | `2` / `-$21.38` / `-$0.166` | `+$3.56` (**`-$27.33`**) | `435` (`426/7/0/2`) | `+$95.69` / `+$63.04` | `+$66.20` |
| **`AGG (3 Tiers)`** | **`M3_Ref`** | `49,519` (`1.00x`) | `237` (`231/6/0/0`) | — | **`+$50.43`** | `7` / `-$11.04` / `-$0.128` | **`+$39.52`** | `0` | `$0.00` / `$0.00` | `+$39.34` |
| **`AGG (3 Tiers)`** | **`M4_Ref`** | `424,709` (**`8.58x`**) | `154` (`149/5/0/0`) | **`-83` (`-35.02%`)** | **`+$32.93`** (`-$17.50`) | `8` / `-$27.69` / `-$0.215` | **`+$5.45` (`-$34.07`)** | `1,587` (`1553/7/27/0`) | `-$7.48` / `-$53.91` | `-$48.93` |
| **`AGG (3 Tiers)`** | **`M4_CycleV1`** | `286,794` (**`5.79x`**) | `148` (`143/5/0/0`) | **`-89` (`-37.55%`)** | **`+$31.53`** (`-$18.90`) | `8` / `-$27.68` / `-$0.215` | **`+$4.06` (`-$35.46`)** | `1,346` (`1327/13/0/6`) | `+$118.68` / `+$68.79` | `+$72.29` |

*Nota sobre el contagio de slots y `[UNKNOWN hasta 56h]`*: En `STANDARD_12`, `M4_Ref` y `M4_CycleV1` pierden `-$17.50` / `-$18.90` en `Closed Net$` (`-35.02%` / `-37.55%` menos cierres) y además cargan un zombi adicional en `AVAXUSDT Short` (`-$16.74` uPnL, ausente en `M3_Ref` por asimetría de slots `nl - ns`) en lugar de `PENDLEUSDT Long` (`-$0.08`), explicando el delta completo `-$34.16` / `-$35.54` en `EqL0` (`-$34.07` / `-$35.46` ajustado por funding abierto). Dado que `CycleFlush` suma **`0` ejecuciones a `29.50 h`**, la interacción post-flush sobre `STANDARD_12` permanece **`[UNKNOWN hasta 56h]`**.

### 4.2 Paradoja Glosten-Milgrom (`sig60 >= 25 x |s_3f| >= 0.60`) y Desduplicación `M3_Ref` `[EMPIRICAL_REAL]`

Desduplicando cierres co-ocurrentes entre tiers por evento único de mercado `(symbol, side, close_ts_ns // 1e9)`:

**Tabla 4.2A — Desglose Completo `M3_Ref` (`TP-only` vs `ALL-clean`, Raw vs Dedup `n_eff`):**

| Subconjunto `M3_Ref` | Celda | `n_raw` | `n_eff` (Infl.) | `non-TP%` | `RAW` Mean / `p50` / `IQR [p25,p75]` / `Tr5` | `DEDUP` Mean / `p50` / `IQR [p25,p75]` / `Tr5` | `mfe p90` / `mae (mean/p95)` |
|---|---|---:|---:|---:|---|---|---|
| `TP-only` | `ALL` | `231` | `120` (`1.93x`) | `0.0%` | `+1.03` / **`+0.71`** / `13.86 [-7.63,+6.23]` / `+0.28` | `+1.76` / **`+0.98`** / `14.46 [-6.86,+7.59]` / `+1.17` | `20.3` / `36.1 / 179.8` |
| `TP-only` | `sig<25 & |s|<0.60` | `111` | `54` (`2.06x`) | `0.0%` | `-0.25` / `+0.71` / `13.77 [-7.63,+6.14]` / `-0.41` | `-0.11` / `+0.78` / `14.25 [-7.86,+6.40]` / `-0.35` | `16.3` / `19.8 / 57.8` |
| `TP-only` | `sig<25 & |s|>=0.60` | `86` | `51` (`1.69x`) | `0.0%` | `+0.70` / `+2.20` / `15.06 [-8.83,+6.23]` / `+0.74` | `+1.56` / `+2.31` / `11.42 [-4.31,+7.11]` / `+1.59` | `20.3` / `43.2 / 233.3` |
| `TP-only` | `sig>=25 & |s|<0.60` | `13` | `8` (`1.62x`) | `0.0%` | `+4.28` / `+0.93` / `8.74 [-2.55,+6.19]` / `+4.28` | `+3.64` / `+0.75` / `13.49 [-3.64,+9.85]` / `+3.64` | `23.2` / `91.5 / 184.1` |
| `TP-only` | **`sig>=25 & |s|>=0.60`** | **`21`** | **`8` (`2.62x`)** | `0.0%` | `+7.19` / **`-1.63`** / `70.28 [-25.48,+44.80]` / `+5.97` | `+12.40` / **`-1.34`** / `57.33 [-10.83,+46.50]` / `+12.40` | `24.3` / `58.3 / 168.2` |
| `ALL-clean` | `ALL` | `237` | `126` (`1.88x`) | `2.5%` | `+0.90` / **`+0.64`** / `13.81 [-7.58,+6.23]` / `+0.15` | `+1.44` / **`+0.78`** / `13.30 [-6.89,+6.42]` / `+0.87` | `20.3` / `38.4 / 191.2` |
| `ALL-clean` | **`sig>=25 & |s|>=0.60`** | **`21`** | **`8` (`2.62x`)** | `0.0%` | `+7.19` / **`-1.63`** / `70.28 [-25.48,+44.80]` / `+5.97` | `+12.40` / **`-1.34`** / `57.33 [-10.83,+46.50]` / `+12.40` | `24.3` / `58.3 / 168.2` |

**Tabla 4.2B — Celda Extrema `sig60 >= 25 & |s_3f| >= 0.60` y Contraste `sig60 < 25 & |s_3f| < 0.60` en los `5` Brazos Canónicos:**

| Brazo | Filtro | `n_tr` (`n_eff`) | Infl. | `non-TP%` | `RAW` Mean / **`p50`** / `IQR` / `Tr5` | `DEDUP` Mean / **`p50`** / `[p25, p75]` (`IQR`) / `Tr5` | `mfe p90` / `mae (m/p95)` |
|---|---|---:|---:|---:|---|---|---|
| `M3_Ref` | `TP-only` (`>=25 & >=0.60`) | `21` (`8`) | `2.62x` | `0.0%` | `+7.19` / **`-1.63`** / `70.28` / `+5.97` | `+12.40` / **`-1.34`** / `[-10.83,+46.50]` (`57.33`) / `+12.40` | `24.3` / `58.3 / 168.2` |
| `M1_Ref` | `TP-only` (`>=25 & >=0.60`) | `443` (`236`) | `1.88x` | `0.0%` | `+10.80` / **`+0.00`** / `70.13` / `+9.23` | `+9.58` / **`+0.61`** / `[-25.47,+42.49]` (`67.96`) / `+7.92` | `24.8` / `57.6 / 240.0` |
| `M1_CycleV1` | `TP-only` (`>=25 & >=0.60`) | `376` (`213`) | `1.77x` | `0.0%` | `+13.93` / **`-0.25`** / `67.99` / `+11.27` | `+14.57` / **`+0.70`** / `[-22.25,+43.78]` (`66.03`) / `+12.09` | `26.6` / `69.6 / 280.1` |
| `M4_Ref` | `TP-only` (`>=25 & >=0.60`) | `266` (`138`) | `1.93x` | `0.0%` | `+9.36` / **`-1.56`** / `84.34` / `+6.49` | `+3.40` / **`-1.62`** / `[-38.48,+43.69]` (`82.17`) / `+2.30` | `21.1` / `47.5 / 225.7` |
| `M4_CycleV1` | `TP-only` (`>=25 & >=0.60`) | `229` (`115`) | `1.99x` | `0.0%` | `+13.81` / **`-1.28`** / `68.92` / `+10.33` | `+15.91` / **`-1.37`** / `[-23.36,+43.62]` (`66.98`) / `+13.05` | `21.3` / `68.8 / 280.1` |
| `M1_Ref` | `ALL-clean` (`>=25 & >=0.60`) | `447` (`238`) | `1.88x` | `0.9%` | `+11.74` / **`+0.00`** / `71.03` / `+10.22` | `+9.05` / **`+0.61`** / `[-25.47,+42.54]` (`68.01`) / `+8.07` | `24.8` / `66.2 / 280.1` |
| `M1_CycleV1` | `ALL-clean` (`>=25 & >=0.60`) | `378` (`215`) | `1.76x` | `0.5%` | `+9.01` / **`-0.46`** / `67.40` / `+10.84` | `+5.92` / **`+0.53`** / `[-22.27,+43.62]` (`65.89`) / `+11.32` | `26.6` / `75.1 / 280.3` |
| `M4_Ref` | `ALL-clean` (`>=25 & >=0.60`) | `274` (`142`) | `1.93x` | `2.9%` | `+11.27` / **`-1.05`** / `81.10` / `+8.76` | `+2.81` / **`-1.62`** / `[-38.48,+45.85]` (`84.34`) / `+2.57` | `20.9` / `73.9 / 369.6` |
| `M4_CycleV1` | `ALL-clean` (`>=25 & >=0.60`) | `232` (`116`) | `2.00x` | `1.3%` | `+13.86` / **`-1.16`** / `66.14` / `+10.43` | `+15.93` / **`-1.32`** / `[-23.30,+43.54]` (`66.84`) / `+13.09` | `21.3` / `93.0 / 281.2` |
| *Ref `g_sweet` (`M1_Ref`)* | *`TP-only` (`<25 & <0.60`)* | `269` (`151`) | `1.78x` | `0.0%` | `+8.02` / **`+5.90`** / `22.30` / `+6.35` | `+7.55` / **`+6.34`** / `[-5.09,+16.42]` (`21.51`) | — |
| *Ref `g_sweet` (`M4_Ref`)* | *`TP-only` (`<25 & <0.60`)* | `312` (`156`) | `2.00x` | `0.0%` | `+6.10` / **`+5.30`** / `23.04` / `+5.34` | `+6.14` / **`+4.78`** / `[-6.36,+16.46]` (`22.81`) | — |

**Dictamen Explícito `M3_Ref`**: **NO-GO para modificar su TP en V4.1 (`M3_Ref` permanece congelado)**. La media positiva en `sig>=25 & |s|>=0.60` (`+7.19` raw / `+12.40` dedup) es un espejismo de asimetría derecha (`n_eff = 8`, inflación `2.62x`, `IQR = 70.28 / 57.33`, mediana **`-1.63 / -1.34 bps`**), mientras que en el total (`n_eff = 120`) la mediana dedup es apenas `+0.98 bps` (`+0.78 bps` `ALL-clean`) sobre un brazo ya sano (`WR = 97.5%`, `Net = +$50.38`, `Eq-W0 = +$39.34`).

### 4.3 Tabla de Paridad Estructural (`M3_Ref`, `M1_Ref`, `M4_Ref` @ `29.5003 h`) y Presupuesto `M_cum`

Ventana UTC exacta `[EMPIRICAL_REAL]`: **`2026-12-11 06:41:36 UTC` .. `2026-12-12 12:11:37 UTC`** (`t0_ns = 1796971296038968486`, `ls_ts = 1797077497269032873`, `pulse_seq = 1770`). Comparación tick-a-tick con `sniper-tokio` V3: **`[UNKNOWN_NO_V3_LOCAL_VAULT]`**.

| Brazo | Tier | Trades (`TP/St/Em/Lq`) | `WR%` | Ledger Net\$ | Zombies | Open uPnL\$ | `EqMTM-W0$` | Vault\$ | `QA` Ledger | `SlotCap` Vetos | `drift_e8` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | `Micro64` | `78` (`78/0/0/0`) | `100.0%` | `+$1.31` | `3` | `-$0.45` | `+$0.86` | `$0.00` | `7,697` | `14,298` | `0` |
| `M3_Ref` | `Tier500` | `78` (`77/1/0/0`) | `98.7%` | `+$9.98` | `3` | `-$2.26` | `+$7.72` | `$0.00` | `7,418` | `16,830` | `0` |
| `M3_Ref` | `Control2000` | `81` (`76/5/0/0`) | `93.8%` | `+$39.09` | `1` | `-$8.32` | `+$30.76` | `$0.00` | `7,413` | `18,391` | `0` |
| **`M3_Ref`** | **`AGG`** | **`237` (`231/6/0/0`)** | **`97.5%`** | **`+$50.38`** | **`7`** | **`-$11.04`** | **`+$39.34`** | **`$0.00`** | **`22,528`** | **`49,519`** | **`0`** |
| `M1_Ref` | `Micro64` | `898` (`886/0/12/0`) | `98.7%` | `-$2.86` | `8` | `-$3.36` | `-$6.22` | `$0.00` | `14,749` | `116,592` | `0` |
| `M1_Ref` | `Tier500` | `769` (`751/4/14/0`) | `97.8%` | `+$4.65` | `8` | `-$17.90` | `-$13.26` | `$0.00` | `12,310` | `103,096` | `0` |
| `M1_Ref` | `Control2000` | `743` (`723/8/12/0`) | `97.4%` | `+$4.38` | `8` | `-$41.95` | `-$37.56` | `$0.00` | `11,708` | `102,669` | `0` |
| **`M1_Ref`** | **`AGG`** | **`2,410` (`2360/12/38/0`)** | **`98.0%`** | **`+$6.17`** | **`24`** | **`-$63.21`** | **`-$57.04`** | **`$0.00`** | **`38,767`** | **`322,357`** | **`0`** |
| `M4_Ref` | `Micro64` | `600` (`591/0/9/0`) | `98.5%` | `-$1.04` | `7` | `-$2.55` | `-$3.59` | `$0.00` | `13,235` | `146,458` | `0` |
| `M4_Ref` | `Tier500` | `580` (`569/2/9/0`) | `98.1%` | `+$27.27` | `8` | `-$17.21` | `+$10.06` | `$5.29` | `13,061` | `146,372` | `0` |
| `M4_Ref` | `Control2000` | `561` (`542/10/9/0`) | `96.8%` | `-$0.98` | `5` | `-$54.43` | `-$55.41` | `$0.00` | `13,450` | `131,879` | `0` |
| **`M4_Ref`** | **`AGG`** | **`1,741` (`1702/12/27/0`)** | **`97.8%`** | **`+$25.25`** | **`20`** | **`-$74.18`** | **`-$48.93`** | **`$5.29`** | **`39,746`** | **`424,709`** | **`0`** |

**Presupuesto Estadístico `M_cum` (Holm-Bonferroni $\alpha = 0.01$, `src/domain/stats.rs`)**:
- Base chasis: `M = 170` -> `t_crit = 4.0175`.
- V4.0 sellada (`56.00 h`): `M_cum = 321` -> `t_crit = 4.1649`.
- **V4.1 planificada live (`3 Ref + 2 V x 3` familias `M3/M1/M4`)**: **`M_cum = 327` -> `t_crit = 4.1691` (techo presupuestado `4.170`)**.
- Nota offline exploratoria: los escaneos offline de [`LAB_WIN_UPSIDE_29H.md`](./LAB_WIN_UPSIDE_29H.md) (`K_lab = 266`) elevarían el acumulado exploratorio a `M_cum = 587` (`t_crit = 4.3006`).

---

## 5. Checklist Bloqueante Integrada al Blueprint V4.1 (Corte V4.0 `56.00 h`, Domingo `2026-12-13 11:42 CLT`) y Evidencia Cruda

1. **[BLOQUEANTE `post_close_update` — Hardening previo]** `[INFERENCE]`:
   - (a) Resolver `resolved_si` desde `self.spec_syms` en `ablation_vault.rs:103-132` (eliminar dependencia de `operable_symbol_index`).
   - (b) Usar `last_exit_px_e8` (precio del cierre final, no el VWAP multi-tramo `exit_px_e8`) en `PendingTradeMarkout::new` (`ablation_markout_queue.rs:37`).
   - (c) Pasar `&self.books` por símbolo en `ArmRuntime::fills` (`ablation_policy.rs:117-169`) y filtrar `b_lpx` en `ablation_runner.rs:262`.
2. **[BLOQUEANTE I/O — Eliminación de `echo_zero` (`-87.5%` bytes)]** `[CODE_AUDIT]`:
   - En `ablation_hooks.rs:212-214`, retornar `None` si `cancelled == 0`; evitar que `Micro64` `c==0` silencie cancelaciones reales en `qa_logged[arm_idx]` (`ablation_runner.rs:195,288-293`).
   - Opcional recomendado: conectar `runner.record_feeder_status(...)` en `cli_paper_live.rs` para auditoría explícita de feed.
3. **[BLOQUEANTE ARQUITECTÓNICO — Spillover `EXTRA_6 -> STANDARD_12` y Freeze `M3_Ref`]** `[EMPIRICAL_REAL]`:
   - Mantener **`M3_Ref` congelado (`NO-GO` para tocar TP)** en V4.1.
   - Evaluar aislamiento de presupuesto/slots entre `STANDARD_12` y `EXTRA_6` en `UNIVERSE_18` al llegar al corte `56.00 h` (`[UNKNOWN hasta 56h]` para el comportamiento post-`CycleFlush`).
   - Presupuesto estadístico bloqueado V4.1 live: **`M_cum = 327` (`t_crit = 4.170` / `4.1691` exacto)**.

### Evidencia Cruda de Ejecución y SCAR-LOCK

```text
python scripts/research/audit_v3_cross_findings_v4.py --self-test
[PASS 1/6] test_cross_symbol_and_vwap_detector
[PASS 2/6] test_streaming_o1_echo_zero
[PASS 3/6] test_causal_sealing_in_memory
[PASS 4/6] test_median_iqr_trim5_and_dedup_neff
[PASS 5/6] test_universes_rs_parsing
[PASS 6/6] test_t_crit_holm_exact
ALL 6/6 SELF-TESTS PASSED
```

- Ejecución completa: `python scripts/research/audit_v3_cross_findings_v4.py` -> **`exit 0`**, **`0 Traceback`**, `14,828` trades sellados, `14,826` markouts emparejados (`0` `> 2,000 bps`), `914,379` `queue_abort` escaneados en streaming `O(1)` (`89.78%` `echo_zero`, `fs = 0`).
- **SCAR-LOCK**: `0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `8` scripts congelados previos; `100%` UTF-8 sin BOM + LF.
