# VORTEX-ALFA-4 — Reporte Forense Fase V4.1-A: Chasis Rust Blindado y Baúl Zero-Alloc V4.1

> **Estado**: **FASE V4.1-A CERRADA Y CERTIFICADA (`DIAGNOSTIC_ABLATION_ONLY`)** | **Rama**: `main` | **Dependencias `Cargo.toml`**: `3` (`thiserror`, `serde`, `serde_json`, `0` dev-deps) | **Métricas `src/`**: `55` archivos `.rs` / `10,395` líneas (`MAX_SRC_LINES = 348` en [`src/domain/stats.rs`](../src/domain/stats.rs) `<= 350`; máx V4.1-A = `343` en [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs)) | **4 Leyes D**: `0` `unsafe`/`unwrap`/`expect`/`panic!`/`todo!`/`unimplemented!`/`#[allow(dead_code)]`, `100%` UTF-8 sin BOM + LF (`\n`) | **Compuertas**: `cargo fmt` `0`, `cargo clippy -D warnings` `0`, `76/76` tests Rust (`13` suites), `cargo build --release` `20.78s`, `py_compile` `0`, `42/42` Python `unittest` (`10.170s`), `FEEDER_STATUS_SELF_CHECK: OK` | **Reglas de Trading**: `0` cambios en `src/domain/arms/*`, `cycle_flush*.rs` ni `M_CUM_REF = 321`

---

## 1. Inventario de Archivos y Conteo Exacto de Líneas

### 1.1 Resumen Estructural de `src/` y Umbrales de la Ley 3 (Zero Deluge)

| Métrica / Archivo Crítico | Valor Medido | Umbral Contractual | Estado |
|---|---:|---:|---|
| Total archivos `.rs` en `src/` | `55` | — | Cumplido |
| Total líneas en `src/` | `10,395` | — | Cumplido |
| Máximo global en `src/` ([`src/domain/stats.rs`](../src/domain/stats.rs)) | `348` | `<= 350` | Cumplido |
| Máximo en archivos `src/` nuevos/modificados V4.1-A ([`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs)) | `343` | `<= 350` | Cumplido |
| [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) | `135` | `<= 180` | Cumplido |
| [`src/domain/volatility.rs`](../src/domain/volatility.rs) | `137` | `<= 250` | Cumplido |
| [`src/domain/portfolio_metrics.rs`](../src/domain/portfolio_metrics.rs) | `247` | `<= 250` | Cumplido |

### 1.2 Inventario Completo de Archivos Creados y Modificados en Fase V4.1-A (`19` archivos)

| # | Archivo | Acción | Líneas | Rol Técnico Exacto en Fase V4.1-A |
|---:|---|---|---:|---|
| `1` | [`src/application/ablation_io.rs`](../src/application/ablation_io.rs) | `CREADO` | `85` | Helpers de I/O JSONL bufferizado (`open_jsonl`, `open_vault_writers`, `write_jsonl_buffered`, `write_jsonl_line`, `flush_writers`) y escritura atómica con reintento (`write_json_pretty_atomic`). |
| `2` | [`src/application/ablation_post_close.rs`](../src/application/ablation_post_close.rs) | `CREADO` | `286` | Bloque 2A: `PostCloseSlot` (`#[repr(C)]`, `96 B`), `PostCloseTracker` (`24 × 2048` en heap = `4.50 MiB`), excursión tick-by-tick, barreras de primer paso y serializador zero-alloc `PostCloseEventRef` / `TierStr`. |
| `3` | [`src/application/ablation_vault_events.rs`](../src/application/ablation_vault_events.rs) | `CREADO` | `268` | Definición canónica de `VaultEventRecord` (incluyendo `PostCloseUpdate` y `FeederStatus`) extraída de `ablation_vault_types.rs` para preservar margen de Ley 3. |
| `4` | [`src/application/ablation_runner_step.rs`](../src/application/ablation_runner_step.rs) | `CREADO` | `145` | `AblationRunner::log_closed` (filtro `b_lpx` por símbolo) y `step_arms` (dispatch `FillMkt` por fill, `qa_logged` multi-tier, propagación `on_book_mid` al baúl). |
| `5` | [`src/application/mod.rs`](../src/application/mod.rs) | `MODIFICADO` | `20` | Registro de los `4` nuevos submódulos (`ablation_io`, `ablation_post_close`, `ablation_runner_step`, `ablation_vault_events`). |
| `6` | [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | `MODIFICADO` | `323` | Parche 5: variante `LiveEvent::FeederStatus` (`#[serde(rename = "feeder_status", alias = "FeederStatus")]`) y soporte en `recv_ns()`, `exch_ns()`, `symbol()`. |
| `7` | [`src/application/ablation_hooks.rs`](../src/application/ablation_hooks.rs) | `MODIFICADO` | `218` | Parche 4: supresión de `echo_zero` en `abort_resting_queue_if_needed` (`if cancelled == 0 { return None; }`). |
| `8` | [`src/application/ablation_telemetry.rs`](../src/application/ablation_telemetry.rs) | `MODIFICADO` | `301` | Parche 2: campo `last_exit_px_e8: i128` en `ClosedTradeRecord` y método `markout_ref_px_e8()` sin contaminación por VWAP `exit_px_e8`. |
| `9` | [`src/application/ablation_markout_queue.rs`](../src/application/ablation_markout_queue.rs) | `MODIFICADO` | `171` | Parches 1, 2 y 5: `push_closed` estricto (`sym_idx?`), `ref_px_e8: rec.markout_ref_px_e8()`, rotación in-place `VecDeque` + `shrink_to(256)` y `std::mem::take` en `drain_eof`. |
| `10` | [`src/application/ablation_forensics.rs`](../src/application/ablation_forensics.rs) | `MODIFICADO` | `340` | Parche 5 y Bloque 2B: `VaultSymbolRegime.mid_e8`, campos `vault_locked_e8`/`compound_e8`/`effective_clip_e8` en `ClosedTradeBundle` e ignorado limpio de `LiveEvent::FeederStatus` en `ingest_runner_event`. |
| `11` | [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | `MODIFICADO` | `343` | Parches 3 y 5: `FillMkt<'a>` y resolución BBO/$\sigma_{60\text{s}}$/símbolo por fill en `ArmRuntime::fills`; cálculo exacto de `compound_e8` y `effective_clip_e8` en `build_bundle`. |
| `12` | [`src/application/ablation_vault_types.rs`](../src/application/ablation_vault_types.rs) | `MODIFICADO` | `194` | Parches 2 y 5: serialización de `last_exit_px_e8` y fallback de `compound_e8`/`effective_clip_e8` para brazos `Cycle` en `VaultTradeRecord::from_bundle`. |
| `13` | [`src/application/ablation_vault.rs`](../src/application/ablation_vault.rs) | `MODIFICADO` | `336` | Parches 1, 4, 5 y Bloques 2A/2B: resolución `rsi` `24` símbolos, guardia `n == 0` en `on_queue_abort`, `on_feeder_status`, integración `PostCloseTracker`, `last_mids_e8` e I/O bufferizado con `flush_writers` por pulso/EOF. |
| `14` | [`src/application/ablation_vault_summary.rs`](../src/application/ablation_vault_summary.rs) | `MODIFICADO` | `339` | Parche 5 y Bloque 2B: `VaultTreasuryTierSummary::from_snap` (vía `extract_tier_vault_fields`) y `build_symbol_regimes` con `mid_e8` causal al `100%`. |
| `15` | [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | `MODIFICADO` | `237` | Parche 5: `record_feeder_status` y despacho temprano de `LiveEvent::FeederStatus` sin inflar `events_total`. |
| `16` | [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) | `MODIFICADO` | `234` | Parche 5: lectura de `LiveEvent::FeederStatus` hacia `runner.record_feeder_status` e I/O bufferizado con flush acotado por pulso/EOF en `trades_writer` y `pulse_writer`. |
| `17` | [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) | `MODIFICADO` | `1,493` | Parche 5: `emit_feeder_status` (`HEALTH` periódico y `RECONNECT` en Bybit/Binance) + flag `--no-feeder-status`, retrocompatible con cintas anteriores. |
| `18` | [`tests/v41_chassis_forensic_tests.rs`](../tests/v41_chassis_forensic_tests.rs) | `CREADO` | `1,781` | Suite dedicada de `8` tests de integración validando layout `96 B`, zero-alloc ring wrap, barreras/horizontes `post_close_update`, EOF parcial, `last_exit_px_e8`, `echo_zero`/multi-tier, `FillMkt` por fill, `mid_e8` sin trades y `FeederStatus` + `Cycle` `compound_e8`. |
| `19` | [`tests/v13_prompt0_infra_tests.rs`](../tests/v13_prompt0_infra_tests.rs) | `MODIFICADO` | `1,981` | Añadido `+1` brazo exhaustivo para `VaultEventRecord::PostCloseUpdate { .. }` en línea `1045`. |

### 1.3 Confirmación Explícita de Exclusiones Intactas (`100%` sin cambios)

Durante toda la Fase V4.1-A permanecieron **100% intactos** (`0` bytes modificados):
- Todos los brazos vigentes en [`src/domain/arms/`](../src/domain/arms/mod.rs) (`M3Ref`, `M1Ref`, `M1CycleV1..V3`, `M4Ref`, `M4CycleV1..V3`).
- El controlador y la FSM de `CycleFlush` ([`src/domain/cycle_flush.rs`](../src/domain/cycle_flush.rs), [`src/domain/cycle_flush_types.rs`](../src/domain/cycle_flush_types.rs), [`src/application/ablation_cycle_flush.rs`](../src/application/ablation_cycle_flush.rs)).
- [`Cargo.toml`](../Cargo.toml) (`3` dependencias: `thiserror = "2"`, `serde = { version = "1", features = ["derive"] }`, `serde_json = "1"`; `0` `dev-dependencies`).
- El contador canónico de pruebas múltiples `M_CUM_REF = 321` en [`src/application/ablation_runner.rs:17`](../src/application/ablation_runner.rs#L17).
- [`scripts/research/`](../scripts/research/), [`scripts/web_observatory/`](../scripts/web_observatory/), [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py), [`deploy/v4/`](../deploy/v4/), `data_local/` y [`scripts/tools/`](../scripts/tools/).

---

## 2. Especificación Matemática y Mapeo Exacto `fórmula -> file:line`

### 2.1 Parche 1 — Resolución Canónica de `24` Símbolos (`resolved_si`)

- **Defecto eliminado**: cierres de símbolos fuera de los primeros índices operables (`STANDARD_12`) podían quedar sin seguimiento o resolverse contra un fallback erróneo si el vector de símbolos de baúl difería del orden de registro.
- **Resolución canónica en `AblationVaultHub::on_trade_closed`** ([`src/application/ablation_vault.rs:127-128,144,148`](../src/application/ablation_vault.rs#L127-L148)):
  $$\text{rsi} = \left(\arg\max_{i \in [0, |\text{spec\_syms}|)} [\text{spec\_syms}[i] = r.\text{symbol}] \;\text{o}\; \text{sym\_idx}\right) \cap \{i \in \mathbb{N}_0 : i < 24\}$$
  implementado literalmente como `let pos = self.spec_syms.iter().position(|s| s == &r.symbol); let rsi = pos.or(sym_idx).filter(|&i| i < MAX_TRACKED_SYMS);` y propagado tanto a `v.markouts.push_closed(rsi, tid, r, f.close_ts_ns)` (línea `144`) como a `self.post_close.push_slot(...)` (línea `148`).
- **Eliminación de fallback en `TradeMarkoutQueue::push_closed`** ([`src/application/ablation_markout_queue.rs:99-108`](../src/application/ablation_markout_queue.rs#L99-L108)): eliminado el fallback hacia un índice genérico/operable (`operable_symbol_index`); ahora `let si = sym_idx?;` exige un índice válido antes de encolar `PendingTradeMarkout`.

### 2.2 Parche 2 — Precio Canónico del Último Tramo `last_exit_px_e8` frente al VWAP `exit_px_e8`

- **Defecto eliminado**: en cierres parciales escalonados, `exit_px_e8` almacenaba el VWAP acumulado entre todos los tramos de salida; usar dicho VWAP como precio de referencia en `t_close` generaba artefactos falsos de markout/post-close en el instante del cierre final.
- **Preservación exacta del último tramo en [`src/application/ablation_telemetry.rs:79,94-100,213`](../src/application/ablation_telemetry.rs#L79-L213)**:
  - `ClosedTradeRecord.last_exit_px_e8` se puebla en `build_ledger_close` con el precio entero exacto del último tramo de cierre: `last_exit_px_e8: i128::from(xpx)` (línea `213`), manteniendo intacto el campo contable `exit_px_e8` (VWAP cuando `acc.closed_qty_e8 > 0`, `xpx` si es cierre único).
  - `ClosedTradeRecord::markout_ref_px_e8(&self)` (líneas `94-100`):
    $$\text{ref\_px}_{e8} = \begin{cases} \min(\text{last\_exit\_px}_{e8},\, \text{i64::MAX}) & \text{si } \text{last\_exit\_px}_{e8} > 0 \\ \text{exit\_px}_{e8} & \text{en otro caso (retrocompatibilidad)} \end{cases}$$
- **Propagación integral**:
  - `PendingTradeMarkout::new`: `ref_px_e8: rec.markout_ref_px_e8()` ([`src/application/ablation_markout_queue.rs:37`](../src/application/ablation_markout_queue.rs#L37)).
  - `VaultTradeRecord`: `#[serde(default)] pub last_exit_px_e8: i128` (`ablation_vault_types.rs:24`) y asignación `last_exit_px_e8: r.last_exit_px_e8` ([`src/application/ablation_vault_types.rs:83`](../src/application/ablation_vault_types.rs#L83)).
  - `PostCloseTracker`: recibe `px = r.markout_ref_px_e8()` en [`src/application/ablation_vault.rs:153`](../src/application/ablation_vault.rs#L153).

### 2.3 Parche 3 — Resolución BBO / $\sigma_{60\text{s}}$ / Símbolo por Fill + Filtro `b_lpx`

- **Defecto eliminado**: un evento FIFO (p. ej. avance de reloj de evento de símbolo $A$) puede liberar fills pendientes de un símbolo distinto $B$ en el mismo brazo; reutilizar el BBO, $\sigma_{60\text{s}}$, `sym_idx` o precio de liquidación del evento disparador contaminaba el símbolo $B$.
- **Resolución aislada por fill (`FillMkt`)** ([`src/application/ablation_policy.rs:18,121-175`](../src/application/ablation_policy.rs#L18-L175)):
  - Definido `pub(crate) type FillMkt<'a> = (&'a SpecMap, &'a BboMap, &'a SpecRegistry, &'a SignalEngine);` (`:18`).
  - Dentro del bucle `for f in fs` de `ArmRuntime::fills` (`:129-173`), cada fill `f` resuelve sus propios parámetros sobre `s = &f.symbol`:
    - `f_bbo = books.get(s).copied()` (`:131`)
    - `f_sg = sig_eng.symbol_state(s).map_or(15.0, |st| st.sigma_60s_bps())` (`:132-134`)
    - `sreg.index_of(s)` para `self.markouts.push(f_si, t, sd, px)` (`:145-146`)
    - `spm.get(s)` para `place_entry_tp` (`:149-151`) y `sync_unified_tp_after_partial_exit` (`:168-169`).
- **Despacho y filtro `b_lpx` por símbolo de cierre** ([`src/application/ablation_runner_step.rs:21-22,93-94`](../src/application/ablation_runner_step.rs#L21-L94)):
  - `step_arms` pasa `fmkt = (&self.specs, &self.books, &self.spec_reg, &self.sig_eng)` a `arm.fills(&fills, fmkt, ts.1, &mut closed)` (líneas `93-94`).
  - `log_closed` filtra estrictamente el `liq_px` por coincidencia exacta de símbolo antes de entregarlo al baúl:
    ```rust
    let b_lpx = lpx_sym.and_then(|(s, p)| (b.record.symbol == s).then_some(p));
    v.on_trade_closed(arm_idx, sr.index_of(&b.record.symbol), b, b_lpx)?;
    ```
    ([`src/application/ablation_runner_step.rs:21-22`](../src/application/ablation_runner_step.rs#L21-L22)).

### 2.4 Parche 4 — Supresión de `echo_zero` + Deduplicación `qa_logged` Multi-Tier

- **Supresión de eventos `QueueAbort` con `0` órdenes canceladas (`echo_zero`)**:
  - En [`src/application/ablation_hooks.rs:197-215`](../src/application/ablation_hooks.rs#L197-L215), `abort_resting_queue_if_needed` mide `cancelled = fifo.cancel_entries_for_symbol(s, ts.0, ts.1) as u64` y corta de raíz con `if cancelled == 0 { return None; }` (`:213-215`).
  - En [`src/application/ablation_vault.rs:185-199`](../src/application/ablation_vault.rs#L185-L199), `AblationVaultHub::on_queue_abort` aplica guarda defensiva equivalente: `if n == 0 { return Ok(()); }` (`:194-196`).
- **Deduplicación multi-tier por brazo en [`src/application/ablation_runner_step.rs:46,134-141`](../src/application/ablation_runner_step.rs#L46-L141)**:
  - Se mantiene el vector `let mut qa_logged = vec![false; self.policies.len()];` (`:46`) por cada llamada a `step_arms`.
  - Cuando `arm.maybe_abort_resting_queue(sym, st, ts)` retorna `Some((rsn, n))`, solo el primer tier con `n > 0` del brazo `arm_idx` registra `QueueAbort` en el baúl de ese brazo (`if n > 0 && !qa_logged[arm_idx] { qa_logged[arm_idx] = true; ... }`), eliminando copias repetidas en `Micro64`/`Tier500`/`Control2000` dentro del mismo tick sin suprimir otros brazos.

### 2.5 Parche 5 — Higiene Rust, `Cycle` `compound_e8` y Telemetría `FeederStatus`

1. **Higiene de memoria en `TradeMarkoutQueue`** ([`src/application/ablation_markout_queue.rs:111-166`](../src/application/ablation_markout_queue.rs#L111-L166)):
   - `on_book_mid` realiza una rotación in-place sobre `self.queue: VecDeque<PendingTradeMarkout>` cuando `any_done` es verdadero (`n = self.queue.len()`, `pop_front` -> emitir si los 4 horizontes están completos, o `push_back` si restan horizontes, líneas `145-154`), evitando reconstrucciones innecesarias de `VecDeque`.
   - Al vaciarse la cola tras una ráfaga, si `self.queue.is_empty() && self.queue.capacity() > 1024`, ejecuta `self.queue.shrink_to(256)` (`:155-157`).
   - `drain_eof` transfiere propiedad sin copiar mediante `let old = std::mem::take(&mut self.queue);` (`:163`).
2. **I/O JSONL bufferizado con `flush` acotado por pulso y EOF**:
   - [`src/application/ablation_io.rs:28-55`](../src/application/ablation_io.rs#L28-L55): `write_jsonl_buffered` serializa vía `serde_json::to_writer(&mut *w, val)` + `b"\n"` sobre `BufWriter<File>` sin llamar a `flush()`, mientras `write_jsonl_line` (`:39-47`) se reserva para pulsos y `flush_writers` (`:50-55`) vacía los 3 escritores por baúl al unísono.
   - [`src/application/ablation_vault.rs:136,183,284-285,311`](../src/application/ablation_vault.rs#L136-L311): escrituras de `trades.jsonl` (`:136`), `events.jsonl` (`:183`) y `regime_1m.jsonl` (`:284`) son estrictamente bufferizadas y se flushean solo en `on_pulse` (`flush_writers(&mut v.writers)?`, `:285`) y en `finish` (`:311`).
   - [`src/interfaces/cli_paper_live.rs:159,166,185,190`](../src/interfaces/cli_paper_live.rs#L159-L190): `trades_writer` escribe con `write_jsonl_buffered` (`:159,185`) y hace `flush()` exclusivamente tras emitir cada pulso (`:166`) y al final de `finish_with` (`:190`).
3. **Exactitud de `compound_e8` y `effective_clip_e8` en brazos `Cycle`**:
   - [`src/application/ablation_policy.rs:73-86`](../src/application/ablation_policy.rs#L73-L86): en `ArmRuntime::build_bundle`, independientemente de si el brazo usa `Option A+` o `CycleFlush`, se calculan:
     $$\text{compound}_{e8} = \max\left(0,\; W_{\text{op},e8} - W_{0,e8}\right), \qquad \text{effective\_clip}_{e8} = \text{ledger.effective\_clip\_e8}()$$
     (`b.compound_e8 = l.w_op_e8().saturating_sub(l.initial_wallet_e8).max(0)` en `:84` y `b.effective_clip_e8 = l.effective_clip_e8()` en `:85`).
   - [`src/application/ablation_forensics.rs:84-88`](../src/application/ablation_forensics.rs#L84-L88): `ClosedTradeBundle` transporta `vault_locked_e8`, `compound_e8` y `effective_clip_e8`.
   - [`src/application/ablation_vault_types.rs:121-131`](../src/application/ablation_vault_types.rs#L121-L131): `VaultTradeRecord::from_bundle` usa `t.map_or(b.compound_e8, |x| x.compound_e8)` y cae a `b.effective_clip_e8` cuando `b.effective_clip_e8 > 0` (`r.tier.target_clip_e8()` como fallback seguro si es `<= 0`).
   - [`src/application/ablation_vault_summary.rs:69-80`](../src/application/ablation_vault_summary.rs#L69-L80) y [`src/application/ablation_metrics.rs:243-269`](../src/application/ablation_metrics.rs#L243-L269): `extract_tier_vault_fields` deriva para `CycleFlushTelemetry` `comp = c.w_op_e8.saturating_sub(t.initial_wallet_e8()).max(0)` y `clip = c.w_op_e8.saturating_mul(CLIP_NUM) / CLIP_DEN`.
4. **Cableado extremo a extremo de `FeederStatus` (Python -> Rust -> Vault `events.jsonl`)**:
   - [`scripts/live_feeder_bybit.py:371,1059,1206,1300,1463`](../scripts/live_feeder_bybit.py#L371): `emit_feeder_status` (`:371`) emite `{"type": "feeder_status", "recv_ns": ..., "exch_ns": ..., "status": ..., "detail": ...}` ante eventos `RECONNECT` en `run_bybit_feed` (`:1059,1195-1200`) y `run_binance_feed` (`:1206,1289-1294`) y latidos `HEALTH` periódicos en `run_health_logger` (`:1300,1314-1315`), con opt-out `--no-feeder-status` (`:1463`).
   - [`src/domain/signals/ablation_types.rs:204-261`](../src/domain/signals/ablation_types.rs#L204-L261): `LiveEvent::FeederStatus` acepta `"feeder_status"` y alias `"FeederStatus"`, con `exch_ns()` cayendo a `recv_ns` si `exch_ns <= 0` y `symbol()` retornando `""`.
   - [`src/application/ablation_forensics.rs:338`](../src/application/ablation_forensics.rs#L338): `ingest_runner_event` incluye `LiveEvent::FeederStatus { .. } => {}`.
   - [`src/application/ablation_runner.rs:105-133`](../src/application/ablation_runner.rs#L105-L133): `record_feeder_status` actualiza `self.last_recv_ns` y delega a `v.on_feeder_status(ts, st, dt)`; `process_event_with` intercepta `LiveEvent::FeederStatus` en `:124-132` antes de `self.events_total += 1`, manteniendo retrocompatibilidad total con cintas históricas sin `feeder_status` y sin alterar contadores de eventos de mercado.
   - [`src/interfaces/cli_paper_live.rs:148-155`](../src/interfaces/cli_paper_live.rs#L148-L155): el loop CLI enruta `LiveEvent::FeederStatus` directamente a `runner.record_feeder_status(recv_ns, status, detail)?`.
   - [`src/application/ablation_vault.rs:247-254`](../src/application/ablation_vault.rs#L247-L254): `on_feeder_status` escribe `VaultEventRecord::FeederStatus` (`ablation_vault_events.rs:81-86`) en `events.jsonl` de todos los baúles activos.

### 2.6 Bloque 2A — `post_close_update` Zero-Alloc (`TakeProfitSv` continuo)

- **Disparo exclusivo**: en `AblationVaultHub::on_trade_closed` ([`src/application/ablation_vault.rs:147-162`](../src/application/ablation_vault.rs#L147-L162)), únicamente cierres con `r.exit_reason == ExitReason::TakeProfitSv` y `rsi = Some(si)` (`si < 24`) insertan un slot en `self.post_close.push_slot(...)` usando `px = r.markout_ref_px_e8()` (`last_exit_px_e8`, nunca VWAP).
- **Excursión continua tick-by-tick y markouts a `5` horizontes** ([`src/application/ablation_post_close.rs:12,77-104`](../src/application/ablation_post_close.rs#L12-L104)):
  Para cada actualización de libro `BookL2` con punto medio $\text{mid}_{e8} > 0$ en instante $\text{now} \ge \text{close\_ts\_ns}$ ($\text{el} = \text{now} - \text{close\_ts\_ns}$):
  $$\text{mk}(\text{now}) = \text{side.sign\_f64()} \cdot \frac{\text{mid}_{e8} - \text{ref\_px}_{e8}}{\text{ref\_px}_{e8}} \cdot 10^4$$
  $$\text{post\_mfe\_bps} \leftarrow \max(\text{post\_mfe\_bps},\; \text{mk}), \qquad \text{post\_mae\_bps} \leftarrow \min(\text{post\_mae\_bps},\; \text{mk})$$
  - **Horizontes discretos** (`POST_CLOSE_HORIZONS_NS = [15s, 30s, 60s, 180s, 300s]`, `:12,97-102`): el primer tick con $\text{el} \ge \text{win}_h$ fija `mo_bps[h] = mk` y activa el bit `1 << h` en `done_mask`. Cuando `done_mask == 0x1F` (`:103`), el slot se marca completo (`completed: true`), se emite y se libera in-place.
- **Barreras de primer paso (`set_barrier`, `:69-75,89-96`)**:
  Cada barrera se evalúa causalmente tick a tick y es **inmutable** tras el primer cruce (`((self.barriers >> sh) & 3) != 0` ignora ticks posteriores):

  | Campo JSON | Shift (`sh`) | Barrera Superior (`Up`) | Barrera Inferior (`Down`) | Ventana Temporal | Timestamp Extra |
  |---|---:|---:|---:|---|---|
  | `hit_maker_p8` | `0` | `mk >= +8.0 bps` | `mk <= -10.0 bps` | Toda la ventana (`0..300 s`) | `hit_p8_ts_ms = clamp(el / 1e6, 0, u32::MAX)` (`BIT_HAS_P8_TS = 0x40`) |
  | `hit_corr_m5_p15` | `2` | `mk >= +15.0 bps` | `mk <= -5.0 bps` | `el <= 60 s` (`CORR_WINDOW_NS`) | — |
  | `hit_corr_m8_p15` | `4` | `mk >= +15.0 bps` | `mk <= -8.0 bps` | `el <= 60 s` (`CORR_WINDOW_NS`) | — |

- **Drenaje en EOF y Evicción por Capacidad**:
  - En EOF (`AblationVaultHub::finish`, [`src/application/ablation_vault.rs:304`](../src/application/ablation_vault.rs#L304) -> `PostCloseTracker::drain_eof`, [`ablation_post_close.rs:190-206`](../src/application/ablation_post_close.rs#L190-L206)), todo slot activo no completado (`done_mask != 0x1F`) se emite con `completed: false` y sus horizontes no vencidos serializados como `None` (`null` en JSON).
  - Si un anillo por símbolo supera `POST_CLOSE_RING_CAP = 2048` slots vivos simultáneos, `push_slot` (`:154-158`) evicta el slot más antiguo con `completed: false`.
  - Esquema completo (`21` campos JSON, incluyendo `event_type = "post_close_update"`) definido en [`src/application/ablation_vault_events.rs:59-80`](../src/application/ablation_vault_events.rs#L59-L80) y serializado sin asignaciones vía [`src/application/ablation_post_close.rs:229-286`](../src/application/ablation_post_close.rs#L229-L286).

### 2.7 Bloque 2B — `mid_e8` Causal al `100%` en `regime_1m.jsonl`

- **Esquema**: [`src/application/ablation_forensics.rs:36`](../src/application/ablation_forensics.rs#L36) agrega `#[serde(default)] pub mid_e8: Option<i128>` a `VaultSymbolRegime`.
- **Cálculo causal en [`src/application/ablation_vault.rs:166-168,268,275`](../src/application/ablation_vault.rs#L166-L275) y [`src/application/ablation_vault_summary.rs:215-244`](../src/application/ablation_vault_summary.rs#L215-L244)**:
  1. Cada `BookL2` válido (`si < 24 && mid_e8 > 0`) actualiza en sitio `self.last_mids_e8[si] = Some(i128::from(mid_e8))` (`ablation_vault.rs:166-168`).
  2. En cada pulso (`on_pulse`, `:275`), `build_symbol_regimes` calcula por cada símbolo activo del brazo:
     $$\text{mid}_{e8} = \begin{cases} \lfloor (b + a) / 2 \rfloor \equiv (\text{i128}(b) + \text{i128}(a)) \gg 1 & \text{si } \text{latest\_bbo}() = (b, a)\ \text{con}\ b > 0,\ a \ge b \\ \text{last\_mids}[si] & \text{fallback causal si } \text{latest\_bbo}() \text{ ausente} \end{cases}$$
  3. Garantiza cobertura `100%` de `mid_e8` en `regime_1m.jsonl` incluso en minutos o brazos con **`0` trades**.

---

## 3. Auditoría Zero-Alloc, Layout en Memoria y RAM

### 3.1 Layout Exacto `#[repr(C)]` de `PostCloseSlot` ([`src/application/ablation_post_close.rs:25-43`](../src/application/ablation_post_close.rs#L25-L43))

| Offset (B) | Campo | Tipo | Tamaño (B) | Alineación | Propósito |
|---:|---|---|---:|---:|---|
| `0` | `close_ts_ns` | `i64` | `8` | `8` | Timestamp `ref_ts_ns` del cierre `TakeProfitSv` |
| `8` | `trade_id` | `u64` | `8` | `8` | ID secuencial de trade dentro del baúl del brazo |
| `16` | `ref_px_e8` | `i64` | `8` | `8` | Precio del último tramo (`last_exit_px_e8`, nunca VWAP) |
| `24` | `mo_bps` | `[f64; 5]` | `40` | `8` | Markouts discretos `[15s, 30s, 60s, 180s, 300s]` |
| `64` | `post_mfe_bps` | `f64` | `8` | `8` | Máxima excursión favorable acumulada (`>= 0`) |
| `72` | `post_mae_bps` | `f64` | `8` | `8` | Mínima excursión adversa acumulada (`<= 0`) |
| `80` | `hit_p8_ts_ms` | `u32` | `4` | `4` | Milisegundos desde `close_ts_ns` al primer cruce `+8/-10` |
| `84` | `tier_usd` | `u32` | `4` | `4` | Capital nominal del tier (`64`, `200`, `500`, `1000`, `2000`) |
| `88` | `arm_idx` | `u8` | `1` | `1` | Índice del brazo en `AblationVaultHub` |
| `89` | `sym_idx` | `u8` | `1` | `1` | Índice canónico del símbolo (`0..23`) |
| `90` | `side_u8` | `u8` | `1` | `1` | `0 = Long`, `1 = Short` |
| `91` | `done_mask` | `u8` | `1` | `1` | Máscara de horizontes cumplidos (`0x1F` = 5/5) |
| `92` | `barriers` | `u8` | `1` | `1` | Bits `0..1` (`p8`), `2..3` (`m5_p15`), `4..5` (`m8_p15`), `0x40` (`HAS_P8_TS`), `0x80` (`ACTIVE`) |
| `93` | `_pad` | `[u8; 3]` | `3` | `1` | Padding explícito a múltiplo de `align = 8` |
| **Total** | **`PostCloseSlot`** | **`#[repr(C)]`** | **`96 B`** | **`8`** | Validado por `const _: () = assert!(std::mem::size_of::<PostCloseSlot>() == 96);` (`:43`) |

### 3.2 Presupuesto Exacto de RAM y Política Zero-Alloc en Ruta Caliente

- **Asignación única en arranque (`PostCloseTracker::new()`, `:125-138`)**:
  $$\text{RAM}_{\text{ring}} = \text{MAX\_TRACKED\_SYMS} \times \text{POST\_CLOSE\_RING\_CAP} \times \text{size\_of}(\text{PostCloseSlot}) = 24 \times 2048 \times 96\ \text{B} = 4,718,592\ \text{B} = 4.50\ \text{MiB}$$
  Alojado íntegramente en heap mediante `Box<[SymbolRing]>` y `Box<[PostCloseSlot]>` (con potencia de dos validada en compilación `assert!(POST_CLOSE_RING_CAP.is_power_of_two())`, `:16`) — **cero arreglos gigantes en stack**.
- **`0` asignaciones en heap en ruta caliente**:
  - `push_slot` (`:140-166`): indexación modular por bitmask `(tail as usize) & RING_MASK` sobre memoria preasignada.
  - `on_book_mid` (`:168-188`): mutación in-place de `ring.slots[(seq as usize) & RING_MASK]` y avance directo de `ring.head`.
  - `write_post_close_slot` (`:268-286`): serializa directamente usando `PostCloseEventRef<'a>` (préstamo de `symbol: &str` y `slot: &PostCloseSlot`) y `TierStr(u32)` (`:215-227`) sobre el `BufWriter<File>` mediante `write_jsonl_buffered`, sin construir `String` ni `VaultEventRecord` propios en el path caliente.
- **Amortiguación de colas e I/O**:
  - `TradeMarkoutQueue::on_book_mid` rota in-place y libera picos transitorios (`shrink_to(256)` cuando `is_empty() && capacity() > 1024`).
  - Todas las escrituras JSONL (`trades.jsonl`, `events.jsonl`, `regime_1m.jsonl`, `trades_writer`) van bufferizadas y ejecutan `flush` únicamente en cada pulso (`60 s`) y al cierre `EOF`.

---

## 4. Cumplimiento Estricto de las 4 Leyes D y Alcance V4.1-A

| Ley / Regla | Criterio de Auditoría | Resultado Medido en V4.1-A |
|---|---|---|
| **Ley 1 — Zero Duplication / SSOT** | Core estadístico/contable (`stats.rs`, `normal_dist.rs`, `types.rs`, `error.rs`, `ledger.rs`, `fees.rs`) inmutable; sin duplicar extractores ni esquemas | `100%` cumplido. [`extract_tier_vault_fields`](../src/application/ablation_metrics.rs#L243-L269) unifica `VaultRegimeTier` y `VaultTreasuryTierSummary`; `PostCloseSlot` alimenta tanto el serializador zero-alloc como `VaultEventRecord::PostCloseUpdate`. |
| **Ley 2 — Zero Deviation** | `Cargo.toml` con `3` deps (`0` dev-deps), `0` constantes calendario hardcodeadas, `0` listas negras por símbolo, `0` cambios fuera de alcance | `100%` cumplido. [`Cargo.toml`](../Cargo.toml) conserva solo `thiserror`, `serde`, `serde_json` (`0` dev-deps); `src/domain/arms/*`, `cycle_flush*.rs`, `M_CUM_REF = 321`, `scripts/research/*`, `scripts/web_observatory/*`, `vortex_alfa4_telegram.py`, `deploy/v4/*`, `data_local/*` y `scripts/tools/*` intactos. |
| **Ley 3 — Zero Deluge** | Todo `src/**/*.rs` `<= 350` líneas (`cli.rs <= 180`, `volatility.rs <= 250`, `portfolio_metrics.rs <= 250`) tras `cargo fmt --all` | `100%` cumplido. `55` archivos `.rs` (`10,395` L totales), `MAX_SRC_LINES = 348` (`stats.rs`), máx V4.1-A = `343` (`ablation_policy.rs`), `cli.rs = 135`, `volatility.rs = 137`, `portfolio_metrics.rs = 247`. |
| **Ley 4 — Zero Disguise** | `#![forbid(unsafe_code)]`, `#![deny(clippy::unwrap_used, expect_used, panic)]`, `0` `todo!`/`unimplemented!`/`#[allow(dead_code)]`, `100%` UTF-8 sin BOM + LF | `100%` cumplido. [`src/lib.rs`](../src/lib.rs) intacto; `LAW4_FORBIDDEN_HITS = []`; `ENCODING_ISSUES = []` en `src/`, `tests/`, `scripts/` y `DOCS/`. |

---

## 5. Evidencia Cruda Completa de Verificación

### 5.1 Compuertas Rust (`fmt`, `clippy -D warnings`, `test --all-targets`, `build --release`)

```text
> cargo fmt --all -- --check
PASS (exit 0)

> cargo clippy --all-targets -- -D warnings
PASS (exit 0, 0 warnings)

> cargo test --all-targets
adversarial_math_tests.rs:           11 passed; 0 failed; 0 ignored
edge_cases_and_drift_tests.rs:        6 passed; 0 failed; 0 ignored
paper_live_ablation_tests.rs:        12 passed; 0 failed; 0 ignored
v13_1_redteam_edge_tests.rs:          5 passed; 0 failed; 0 ignored
v13_1_survival_hotfix_tests.rs:       6 passed; 0 failed; 0 ignored
v13_foundation_isolation_tests.rs:    3 passed; 0 failed; 0 ignored
v13_prompt0_infra_tests.rs:           3 passed; 0 failed; 0 ignored
v13_prompt1_m3_treasury_tests.rs:     4 passed; 0 failed; 0 ignored
v13_prompt2_m1_hivol_tests.rs:        4 passed; 0 failed; 0 ignored
v13_prompt3_m4_18coins_tests.rs:      4 passed; 0 failed; 0 ignored
v41_chassis_forensic_tests.rs:        8 passed; 0 failed; 0 ignored
v4_cycle_flush_tests.rs:              5 passed; 0 failed; 0 ignored
v4_redteam_edge_tests.rs:             5 passed; 0 failed; 0 ignored
lib/bin unit tests:                   0 passed; 0 failed; 0 ignored
TOTAL:                               76 passed; 0 failed; 0 ignored (13 integration suites, exit 0)

> cargo build --release
PASS (exit 0, 20.78s)
```

### 5.2 Cobertura Dedicada en [`tests/v41_chassis_forensic_tests.rs`](../tests/v41_chassis_forensic_tests.rs) (`8/8 PASS`)

| # | Test (`fn`) | Línea | Invariante Certificado |
|---:|---|---:|---|
| `1` | `test_post_close_slot_size_le_96_and_zero_alloc_ring_wrap` | `263` | `size_of::<PostCloseSlot>() == 96`, `align <= 8`, wrap modular exacto en `POST_CLOSE_RING_CAP = 2048` con evicción ordenada (`completed: false`). |
| `2` | `test_post_close_tick_by_tick_barriers_exact_order` | `347` | Trayectoria tick-by-tick `post_mfe_bps`/`post_mae_bps`, `hit_maker_p8` + `hit_p8_ts_ms`, `hit_corr_m5_p15`, `hit_corr_m8_p15` (ventana `<= 60s`), `5` horizontes y encolado exclusivo en `TakeProfitSv`. |
| `3` | `test_post_close_eof_partial_horizons_none` | `608` | Drenaje en EOF emite slots activos pendientes con `completed: false` y horizontes no transcurridos como `None` (`null` JSON). |
| `4` | `test_last_exit_px_eliminates_vwap_partial_exit_artifact` | `729` | En cierres parciales escalonados, `last_exit_px_e8` conserva el último tramo y `MarkoutUpdate`/`PostCloseUpdate` usan `markout_ref_px_e8()` sin sesgo por VWAP `exit_px_e8`. |
| `5` | `test_echo_zero_queue_abort_suppressed_and_multitier_preserved` | `921` | `echo_zero` (`cancelled == 0`) suprimido al `100%`, deduplicación `qa_logged` multi-tier (`1` evento por brazo/tick) preservando eventos de otros brazos. |
| `6` | `test_per_fill_bbo_isolation_cross_symbol_release` | `1239` | Fills cruzados de otro símbolo resuelven su propio `books.get(s)`, `sigma_60s_bps()`, `sreg.index_of(s)` y `b_lpx` sin contaminación del símbolo disparador. |
| `7` | `test_regime_1m_emits_mid_e8_100pct_even_without_trades` | `1433` | `regime_1m.jsonl` emite `mid_e8` (`100%` cobertura causal) mediante `latest_bbo` o `last_mids_e8` incluso con `0` trades. |
| `8` | `test_feeder_status_wired_and_cycle_compound_e8_accurate` | `1541` | `LiveEvent::FeederStatus` (wire `type = "feeder_status"`) registrado en `events.jsonl` sin inflar `events_total`, junto con `compound_e8` exacto en brazos `Cycle`. |

### 5.3 Compuertas Python y Auditoría Estática de las 4 Leyes D + Codificación

```text
> python -m py_compile scripts/live_feeder_bybit.py
PASS (exit 0)

> python -m unittest discover -s scripts/tools -p "test_*.py" -v
Ran 42 tests in 10.170s
OK (exit 0)

> feeder_status self-check
FEEDER_STATUS_SELF_CHECK: OK

> Static 4-Laws-D & Encoding Audit (src/, tests/, scripts/, DOCS/)
MAX_SRC_LINES = 348 (<= 350)
LAW4_FORBIDDEN_HITS = []
ENCODING_ISSUES = []
```

---

## 6. Handoff Exacto a Fase V4.1-B

Con el chasis Rust y el baúl zero-alloc V4.1-A certificados sin tocar reglas de trading, **Fase V4.1-B** implementa la especificación congelada en [`GATE_V4_38H_PRE_V41.md`](./GATE_V4_38H_PRE_V41.md#L293-L307):

1. **Migración de la matriz de `9` brazos × `3` tiers (`27` portafolios)**:
   - Activar `M3` (`STANDARD_12`), `M1` (`HIVOL_12`) y `M4` (`UNIVERSE_18`) × `{Ref, CycleV1, CycleV2}`, incorporando **`M3CycleV1`** y **`M3CycleV2`**.
   - **Retirar `CycleV3`** (`M1CycleV3`, `M4CycleV3`, estado `ARMED`, `entry_freeze` y rampa `600_000`) tras quedar falsado en `0/6` suites en el gate `37.90 h -> 72.00 h`.
2. **Liquidación de Ciclo con `Liq-Debt Carve-Out` (`NET_50_50`)**:
   - Excluir la deuda realizada por liquidación (`Debt_Liq`) del denominador operativo de ciclo (`G_c = W_op + uPnL - W_0 + Debt_Liq`) manteniendo liquidación `50% / r_c / (50% - r_c)` y piso `G_min = 1.0%` para erradicar el bloqueo `rc > 100%` (`835/835 min -> 0/835 min`).
3. **Inmunidad Bebé (`Baby Immunity`) en selección y poda de `CycleFlush`**:
   - Excluir posiciones con **`age_ns < 30m` Y `uPnL_bps > -250 bps`** del corte de *clip* durante el `CycleFlush`.
4. **Guardia Anti-Liq pre-entrada (`sigma_60s <= 120 bps`)**:
   - Bloquear nuevas entradas cuando `sigma_60s_bps > 120.0` (regla universal sin listas negras por símbolo).
   - Mantener desactivadas `Q_FIX_{1,2,4}h` (conservar solo `EMERGENCY_SYMBOL_COOLDOWN_NS = 30m`) y `E6_cap {3,4,5}` (`10` slots compartidos sin tope artificial en `EXTRA_6`).
5. **Política de TP y Contabilidad de Pruebas Múltiples (`M_cum = 327`)**:
   - Conservar **`TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE`** (`M3` siempre en TP estándar; `PostCloseUpdate` ya operativo en V4.1-A recolectando trayectorias continuas para futura calibración V4.2).
   - Actualizar `M_CUM_REF` en [`src/application/ablation_runner.rs:17`](../src/application/ablation_runner.rs#L17) de `321` (`t_crit = 4.1649`) a **`M_cum = 327`** (**`t_crit = 4.170`**).
6. **Actualización de Capa Satélite (intacta en V4.1-A)**:
   - [`scripts/web_observatory/`](../scripts/web_observatory/): adaptar el registro de brazos a `M3/M1/M4 × {Ref, CycleV1, CycleV2}` (retirando `CycleV3`), `M_cum = 327`, métricas `Liq-Debt Carve-Out`, `mid_e8`, `post_close_update` y `feeder_status`.
   - [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py): alinear alertas y heartbeat `4h`/EOF con los `9` brazos V4.1-B (sin `CycleV3` ni `ARMED`/`DISARMED`).
   - [`deploy/v4/`](../deploy/v4/): validar scripts de lanzamiento y servicios `systemd` para la ejecución de producción V4.1-B en `sniper-tokio-v4`.
