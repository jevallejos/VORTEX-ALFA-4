# VORTEX-ALFA-4.3.1 — Auditoria Forense del Baul V4.3-J y Propuesta Quirurgica de Telemetria

> **Fecha**: `2026-12-23` | **Modo**: `100% READ-ONLY` (`src/`, `tests/`, `scripts/`, `deploy/`, `Cargo.*`, `data_local/audit_v43j_win_ceilings_17h/vault_v4_168h`) | **Reglas**: `K = 0`, `drift_e8 == 0`, `0` allocs hot-path | **Target**: `t3.small` (`1.9 GiB RAM`, `40%` 1 vCPU, presupuesto disco `<= +30.00 MiB / 168 h`)

---

## 0. Resumen Ejecutivo

Inspeccion directa del snapshot vivo `V4.3-J` (`17.0503 h` / `61,381 s` uptime, `pulse_seq 1..1023`, `16×4 = 64` portafolios, `125.91 MiB` -> **`1,237.90 MiB/168h`**) y del codigo Rust/Feeder/Web:

- **10 bugs silenciosos verificados** (destacan: **`BUG-01`** colision `trade_id` open-time vs close-time con **`0/23` (`0.0%`)** matches reales en `flight_blackbox_60s` y **`93.62%`** colisiones falsas en `open_snap_15m`; **`BUG-02`** `exit_qwait=-` permanente en `BG-06`/Web porque `PostTpFirstHit60sRecord` omite `exit_queue_wait_ms`; **`BUG-03`/`BUG-04`** `actual_red_cost_e8=0` en `87/87` flushes, `reds_closed` mezcla verdes+rojas, y `CycleFlushV2` pisa `cycle_start_w_op_e8` antes de emitir; **`BUG-05`..`10`** MID vs BBO en `BG-01`, `dual_clock_gap_ns=0` en `54%` TP, sesgo `91%` a `Tier100` en `queue_abort`, sobreconteo `BC-01`, `mid` en `fast_dd_500bp`, cancelaciones FIFO silenciosas).
- **Paquete TIER-1 (7 metricas irrecuperables en Python para R1..R5)**: **`+44.75 KiB` RAM** (`45,824 B` `#[repr(C)]`), **`+28.04 MiB/168h`** peor caso (**`+25.38 MiB/168h`** con `skip_serializing_if` en `BZ-02`) **`<= +30.00 MiB/168h`**, **`0` sockets WS nuevos**, **`0` allocs hot-path**, y **`100%` Ley 3 PASS** (`<= 344/350 L` Rust, `<= 392/400 L` Web).
- **Paquete TIER-2 (4 items diferidos)**: `BV-08 ETHUSDT` (`26` archivos, `12` suites Rust, `+10–20%` CPU feeder, `+6.03 MiB/168h`), `BG-01-120S` (post-Stage-2 SCAR-LOCK), `BZ-03` y `BG-06B`.

---

## 1. Radiografia Real del Baul V4.3-J (Peso MiB/h, Proyeccion 168h/336h y Nulos/Anomalias)

Span: `2026-12-23T07:42:52.237Z` -> `2026-12-24T00:45:53.352Z` (`uptime_secs = 61,381 s` = `17.0503 h`, `119,162,001` eventos, `global_max_abs_drift_e8 = 0`, `391` abiertas en `latest_state.json`, `0` `IsolatedLiquidation`, `7` `PruneEmergency` en `ENAUSDT Short` = `-$175.39`, `212` abiertas `>= 8h`, peor `open_snap_15m = -1,186.74 bps`).

### Tabla 1A — Peso Real y Salud por Tipo de Archivo (`16` Arms + Raiz)

| Tipo de Archivo | Files | Rows | MiB (17.05h) | % Tot | MiB/h | Proy. 168h (MiB) | Proy. 336h (MiB) | Tasa de Nulos / Anomalias Detectadas |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `regime_1m.jsonl` | 16 | 16,368 (`65,472` tier) | 58.55 | 46.5% | 3.434 | 576.86 | 1,153.72 | `storm_shield_vetoes`, `vol_cap_vetoes`, `max_abs_drift_e8` 100% `0`; 13 arms no-Ref pesan `2.45×` mas por `cycle_flush` 26 claves/min (`~311 MiB/168h`). |
| `events.jsonl` | 16 | 161,782 | 34.71 | 27.6% | 2.036 | 342.05 | 684.11 | 11 tipos; `queue_abort` `41.5%` bytes (sesgo `91%` T100), `slot_veto_signal` `30.1%`, `feeder_status` `17.4%` (**replicado 16× = `55.82 MiB/168h` redundantes**). |
| `market_1m.jsonl` | 1 | 1,023 (`24,552` sym) | 14.73 | 11.7% | 0.864 | 145.10 | 290.21 | 23 campos 100% non-null; `mid_e8 == close_mid_e8` 100% duplicado; `BTCUSDT` loguea `sigma_60s_bps=0` y `max_hawkes_rho_1m=0`. |
| `trades.jsonl` | 16 | 6,124 | 13.30 | 10.6% | 0.780 | 131.01 | 262.02 | 73 campos; `drift_e8=0` 100%; `sec_to_mae_1500_bp` 100% null; `partial_fills == partial_fills_count` y `signal_ts_ns == order_sent_ts_ns` 100%; `dual_clock_gap_ns=0` en `54.0%` TP; `exit_queue_wait_ms >0` en `93.1%`. |
| `open_snap_15m.jsonl` | 16 | 1,088 (`16,376` pos) | 4.32 | 3.4% | 0.253 | 42.57 | 85.14 | 14 campos 100% non-null; `open_fund_e8` 55.1% != 0; **CRITICO**: `trade_id` open-time -> **`93.62%` colisiones falsas** (`135/2,312` matches reales). |
| `latest_state.json` | 1 | 1 (`64` snaps, `391` open) | 0.31 | 0.2% | 0.000 (fijo) | 0.31 | 0.31 | `cycle_*` y `open_positions` presentes; `sl_px_e8` 100% null; `open_positions[]` omite `trade_id`, `open_fund_e8`, `open_fee_e8`, `fill_ratio_bps`, `mae_bps`. |
| **TOTAL BAUL** | **66** | **186,386** | **125.91** | **100%** | **7.367** | **1,237.90** | **2,475.50** | `M4_TargetV3` ≡ `M4_TargetV4` byte-a-byte en trades/events/open_snap (`0` flushes `>=+100 bps`); `post_close_update=0`, `dd_rung=0`. |

### Tabla 1B — Desglose de `events.jsonl` y Joins `trade_id`

| `event_type` | Rows | Bytes (%) | Proy. 168h (MiB) | Join Real con `trades.jsonl` | Anomalia Principal |
|---|---:|---:|---:|---|---|
| `queue_abort` | 95,327 | 15.09M (41.5%) | 141.79 | N/A | Solo `27.57%` de `345,774` reales (`Tier100` 100%, resto `1–7%`); falta `side`/`limit_px_e8`; `cancelled_orders=1` 100%. |
| `slot_veto_signal` | 39,930 | 10.94M (30.1%) | 102.82 | N/A | `side_cap` 96.4% / `slot_cap` 3.6%; 4 tiers equilibrados (`9.8k–10.2k`). |
| `feeder_status` | 17,520 | 6.34M (17.4%) | 59.54 | N/A | `1,095` eventos globales replicados 16× (`engine_rss<=10.06 MiB`, `feeder_rss<=64.82 MiB`). |
| `markout_update` | 6,124 | 2.21M (6.1%) | 20.76 | **6,124/6,124 (100%)** | `completed=True` 100%; join 1:1 sano. |
| `post_tp_first_hit_60s` | 1,476 | 1.08M (3.0%) | 10.17 | **1,476/1,476 (100% T100 TP)** | Sin `exit_queue_wait_ms` (`0/1,476`); `first_hit_10_20`/`ms` 100% duplican `run_10_20_hit`/`ms`; `eof_truncated=False`. |
| `flight_blackbox_60s` | 23 | 0.33M (0.9%) | 3.10 | **0/23 (0.0% real!!)** | **23/23 colisiones falsas** (`open_trade_id`); 7 cerraron `PruneEmergency` con otro `tid`, 16 siguen abiertas. |
| `funding_settlement` | 813 | 0.19M (0.5%) | 1.80 | Sin `trade_id` | 100% non-null; emparejamiento solo por `(arm, tier, symbol, ts)`. |
| `prune_action` | 433 | 0.15M (0.4%) | 1.39 | Sin `trade_id` | `AntiStub`:213, `BreakevenDecay`:213, `Emergency`:7; `fill_ratio` usa denom `effective_clip_e8` (vs `target_notional_e8`). |
| `cycle_flush` | 87 | 0.05M (0.15%) | 0.51 | `sum(reds_closed)=133` == trades | `actual_red_cost_e8=0` **87/87**; faltan `open_count_at_flush` y `taker_fee_paid_at_flush_e8`; `reds_closed` incluye 43 verdes. |
| `manual_command_ack` | 46 | 0.02M (0.05%) | 0.16 | `trade_id` **46/46 null** | `SetManualTarget`:39, `ManualCycleFlush`:7; `closed_count=0`, `reserve_reimbursed_e8=0`. |
| `shield_veto_signal` | 3 | 1.1 KiB | 0.01 | N/A | 3 `dir_drift` (`STRKUSDT Short`, `656.0 bps`) en `M4Manual`/`TargetV3`/`TargetV4` `Tier100`. |

---

## 2. Bugs o Huecos Silenciosos en Telemetria Existente

| ID | Bug / Hueco | `file:line` Exacto | Evidencia en Snapshot V4.3-J (17.05h) | Fix Minimo (0 Bloat / K=0) |
|---|---|---|---|---|
| **BUG-01** | Colision `trade_id` open-time vs close-time (`TID-MISMATCH`) | `ablation_runner_step.rs:173-185`, `ablation_vault_summary.rs:168`, `ablation_forensics.rs:176`, `ablation_vault.rs:145-146`, `ablation_manual_cmd.rs:155,233` | `flight_blackbox_60s`: **`0/23` (`0%`)** matches reales (`M4FortressV3 T100 tid=365 ENAUSDT` choca con `ALGOUSDT TP`); `open_snap_15m`: **`1,980/2,115` (`93.62%`)** colisiones falsas; `manual_command_ack.trade_id` siempre `null` desde UI. | Conservar `open_trade_id` en `ClosedTradeBundle` (`ablation_forensics.rs:176`) y emitirlo como `trade_id` canonico en `on_trade_closed` (`ablation_vault.rs:145-146`) y `ManualAckEvent` (`:233`). (`+0 B`). |
| **BUG-02** | `exit_qwait=-` permanente en `BG-06` y Web Observatory | `ablation_vault.rs:180-189`, `ablation_bg01_eval.rs:46-72,102-145,247-279`, `vault_arm_cache.py:167-168`, `bg01_metrics.py:114-116,215-224`, `_test_v43_fixtures.py:130-131` | `trades.jsonl` tiene `exit_queue_wait_ms > 0` en `1,471/1,476` T100 TP (media `703,932 ms`, p50 `44,060 ms`), pero `0/1,476` `post_tp_first_hit_60s` lo incluyen -> `eqw_n=0` -> `exit_qwait=-` y Tab 5 `eq=-` (mocks ocultaron el fallo). | Añadir `exit_queue_wait_ms: u32` en `Bg01Slot` usando 4 B de `_pad: [u8; 7]` (**`+0 B` RAM**) y en `PostTpFirstHit60sRecord` (`+0.37 MiB/168h`). Opcional: fallback 4 L en `vault_arm_cache.py`. |
| **BUG-03** | `TargetMtmAll`/`Manual` anulan `actual_red_cost_e8`, sobrecargan `reds_closed` y pisan `cycle_op_gain_e8` | `ablation_target_cycle.rs:138,227,235`, `ablation_manual_state.rs:247,252,259` | **`87/87` (`100%`)** flushes con `actual_red_cost_e8=0` pese a 133 cierres (`gross=-$7.16`, `fee_out=$12.92`, `net=-$25.50`); `reds_closed=133` cuenta **90 rojas + 43 verdes**; `g == op_gain == net_post` en `80/80` `TargetMtmAll`. | Acumular `red_cnt`, `green_cnt`, `red_cost_e8` en el loop de cierre; eliminar sobreescritura en `ablation_target_cycle.rs:138` y preservar `w_before - w_base`. (`+0 B`). |
| **BUG-04** | `CycleFlushV2` emite `cycle_start_w_op_e8` del ciclo siguiente | `ablation_cycle_flush.rs:248,254,278` | L248 sobreescribe `self.state.cycle_start_w_op_e8` con `w_post_sweep` antes de copiar `st.cycle_start_w_op_e8` al evento en L278 (`0` eventos V2 en 17h por `<24h`, bug latente confirmado). | Guardar `let w_base = self.state.cycle_start_w_op_e8;` antes de `settle_and_complete` (L238) y emitir `w_base`. (`+0 B`, 2 L). |
| **BUG-05** | `BG-01` usa MID (`mo_*`/`mfe`/`mae`) vs `BG-04`/`06` en BBO | `ablation_bg01_tracker.rs:70-85` vs `ablation_bg01_eval.rs:166-170` | En `n=1,476`: `45` (`3.05%`) tienen `mfe(MID)>=+20` sin `plus_b`; `29` (`1.96%`) disparan `stop10(BBO<=-10)` con `mae(MID)>-10`; Timeouts (`34%–60%`) sesgados `+0.5*spread_60s`. | Añadir 4 campos BBO reales (`BG-01B`, Tabla 3) conservando los campos MID existentes por retrocompat Stage-2. |
| **BUG-06** | Sobreescritura `tp_placed_ts_ns` y reset `exit_queue_wait_ms` en partial exits | `ablation_forensics.rs:143-147`, `ablation_hooks.rs:78,108-135`, `ablation_policy.rs:295-303` | **`3,123/5,783` (`54.0%`)** TP tienen `dual_clock_gap_ns=0` por `recv_ns` compartido en batch `publicTrade`; `exit_queue_wait_ms` p50 invertido `4.2×` (`T2000=10.0s` vs `T100=42.3s`, colapsa `68.8s->2.0s` en partials). | `m.0.tp_placed_ts_ns.get_or_insert(ts_ns)` en `ablation_forensics.rs:145` (`+0 B`); diferir `tp_first_touch_to_fill_ms` a `BG-06B` TIER-2. |
| **BUG-07** | Sesgo `91%` a `Tier100` en `queue_abort` por dedup por brazo | `ablation_runner_step.rs:104,256-265` | Ledger suma `345,774` vs `events.jsonl` `95,327` (`27.6%`): `T100` `100%`, `T200` `1.61%`, `T1000` `7.32%`, `T2000` `1.02%` (`qa_logged_buf[arm_idx]` silencia tiers no-100). | **NO** abrir a 4 tiers (`+515 MiB/168h`). Explicitar filtro `tier == Tier100` (ahorra `~12.5 MiB/168h` ruido parcial) y usar `PA-01`. |
| **BUG-08** | `BC-01` sobrecontabiliza `imbalance_penalty` y pre-`VolCap` | `ablation_policy_ops.rs:193-201` vs `ablation_shield_veto.rs:66-77` | `record_capacity_veto` suma en ticks crudos incluyendo `v.is_imbalance_penalty` y entradas luego vetadas por `VolCap`, rompiendo paridad con `slot_veto_signal`. | Guarda `&& !v.is_imbalance_penalty && !pol.max_entry_sigma_60s_bps().is_some_and(sig_bad)` en `ablation_policy_ops.rs:196` (`+0 B`, 2 L). |
| **BUG-09** | `fast_dd_500bp` usa `mid` + `IsolatedLiquidation` bajo dedup 300s en `Ref` | `ablation_runner_step.rs:117,181-185`, `ablation_vault_sensors.rs:173-196,226-235` | `sec_to_mae_500_bp` usa `bbo_exit_px`, pero `FlightBlackbox` recibe `lp=mid` (puede grabar `mae_bps<500`); en 3 `Ref` sin cooldown 30m, una re-liquidacion `<300s` seria silenciada. | Pasar `bbo_exit_px` a `on_fast_dd_500bp_check` y omitir dedup 300s solo en `FlightTrigger::IsolatedLiquidation` (`+0 B`). |
| **BUG-10** | Cancelaciones FIFO silenciosas + `stop10_hit` tras `+20` | `ablation_hooks.rs:206-217`, `ablation_fifo.rs:148-150`, `ablation_bg01_eval.rs:206-216` | `cancel_stale_entries_if_needed` (`>=2s`) y rechazos `post_only` tienen `0` contadores; `stop10_hit` (`647`) excede `Minus10` (`632`) en `15` trades post-`+20`. | Contadores `PA-02` (Tabla 3) + filtro `run_10_20_hit == "minus_a"` en Python (o guarda `s.run_hit[3] == 0` en L209). |

> **Higiene opcional futura**: mover `feeder_status` a 1 archivo raiz ahorraria **`55.82 MiB/168h`** y purgar 4 claves duplicadas (`partial_fills_count`, `order_sent_ts_ns`, `market_1m.mid_e8`, `first_hit_10_20`/`ms`) otros `~8 MiB/168h`. No requerido para entrar en `<= +30 MiB/168h`.

---

## 3. Catalogo Priorizado de Metricas Nuevas Propuestas para 4.3.1

| ID | Campo y Tipo | Archivo/Struct Rust (lineas actuales / 350 L) | Linea V4.4 (R1..R5) | Por que NO es derivable en Python | Costo RAM (B) | Costo Disco (+MiB/168h) | Costo CPU/WS | Prioridad (TIER-1 / TIER-2) |
|---|---|---|---|---|---:|---:|---|---|
| **BG-01B** | `ret_60s_bbo_bps: f32`, `end_60s_spread_bps: f32`, `post_mfe_60s_bbo_bps: f32`, `post_mae_60s_bbo_bps: f32` (+ fix `exit_queue_wait_ms: u32`) | `ablation_bg01_eval.rs` (`280/350`), `ablation_bg01_tracker.rs` (`191/350`) / `Bg01Slot` (`128->144 B <= 160 B`) | **R1** | `market_1m` agrega `1,071` ticks/min solo en MID y su `spread_bps` de cierre desfasa hasta `59.99 s` vs `T+60s`; imposible calcular BBO y spread exactos en el `34%–60%` de Timeouts. | `+32,768` (`+32.0 KiB`) | **`+1.66`** (`+1.29` nuevos + `+0.37` fix) | `<50 ns/tick`, `0` WS | **TIER-1** |
| **PA-01** | `post_abort_15s` (`PostAbort15sSlot` `64 B` `#[repr(C)]`, 48 slots = `24×2`, `Tier100`, gate 15s, 3 arms canonicos = 23/23 pares): `side`, `reason` (`OracleToxic`/`AdverseQueueDepletion`/`StaleBehindBbo`), `limit_px_e8`, `wait_ms`, `q_ratio`, `u_bps`, `would_fill_ms`, `mo_5s_bbo_bps`, `mo_15s_bbo_bps`, `mfe_15s_bbo_bps`, `mae_15s_bbo_bps`, `done_mask` | Nuevo `ablation_post_abort.rs` (`~160/350`), `ablation_vault_events.rs` (`182/350`), `ablation_vault_sensors.rs` (`306/350`), `ablation_hooks.rs` (`259/350`) | **R4** | `queue_abort` omite `side` y `limit_px_e8`; incluso con ellos, barras MID 60s no pueden medir cruce limite ni adverse selection a `5s/15s` (`45:1`–`97:1` aborts/fill). | `+3,072` (`+3.0 KiB`) | **`+14.47`** (`50,587 ev × 300 B`; 16-arm dedup `+16.09`) | `O(1)` 2 slots/tick `<15 ns`, `0` WS | **TIER-1** |
| **PA-02** | `stale_entry_cancels_count: u64`, `post_only_rejects_count: u64` | `ablation_ledger.rs` (`273/350`), `ablation_fifo.rs` (`286/350`), `ablation_hooks.rs` (`259/350`) / `PortfolioLedger` | **R4** | Cancelaciones `>=2s` detras del BBO y rechazos `post_only` (`b_cross`) no emiten eventos ni contadores en disco. | `+1,024` (`16 B × 64`) | **`+0.00`** (`~4 KiB` fijo `latest_state`) | `2` sumas, `0` WS | **TIER-1** |
| **BZ-01** | `best_upnl_after_max_mae_bps: Option<i32>` | `ablation_trade_traj.rs` (`322/350`), `ablation_vault_types.rs` (`296/350`) / `TradeTrajectory5` (`64->64 B`) | **R3, R5** | `market_1m` no da orden High vs Low dentro del minuto de `age_at_max_mae_s` y solo mide MID (error `±spread_max/2` de `2–50+ bps`). | **`+0`** (`5 B` pad existente) | **`+1.90`** (`60,341 tr × 33 B`) | `1` cmp/tick, `0` WS | **TIER-1** |
| **BZ-02** | `best_bbo_after_8h_bps: Option<i32>`, `be_near_miss_cnt: u16` (solo `on_book_tick` BBO, histeresis bit 5) | `ablation_trade_traj.rs` (`322/350`), `ablation_vault_types.rs` (`296/350`) / `TradeTrajectory5` (`64->72 B`) | **R3, R5** | `market_1m` colapsa `~1,000` ticks/min en MID sin bid/ask ejecutable; imposible contar toques casi-BE (`[-10, 0) bps`) tras `8h` para evaluar cierre 1-a-1. | `+5,120` (`+8 B × 640`) | **`+2.76`** (`+0.10` c/ `skip_if`) | `2` cmps `age>=8h`, `0` WS | **TIER-1** |
| **RC-01** | `open_count_at_flush: usize`, `green_count_at_flush: usize`, `taker_fee_paid_at_flush_e8: i128`, `flush_gross_e8: i128` | `domain/cycle_flush_types.rs` (`308/350`), `ablation_cycle_flush.rs` (`335/350`), `ablation_target_cycle.rs` (`297/350`), `ablation_manual_state.rs` (`320/350`), `ablation_vault_events.rs` (`182/350`) | **R2** | `trades.jsonl` falla en: (1) `16.1%` flushes de 0 pos, (2) fills asincronos `CycleFlushV2` sin `cycle_num`, (3) `fee_out_e8` contaminado por partial TP previo, (4) verdes/babies sobrevivientes. | `+3,072` (`48 B × 64`) | **`+0.10`** (`857 fl × 120 B`) | `0` hot-path, `0` WS | **TIER-1** |
| **BV-07-OI** | `open_interest_e8: i128` (`FundingTick`) -> `close_oi_e8: Option<i128>` (`market_1m.jsonl`, carryover delta Bybit V5) | `ablation_market_1m_types.rs` (`280/350`), `ablation_market_1m.rs` (`280/350`), `domain/signals/ablation_types.rs` (`263/350`), `live_feeder_bybit.py` (`1,753 L`) / `MarketBar1mSlot` (`240->256 B <= 256 B`) | **R3** | Bybit V5 ya entrega `openInterest` en `tickers.{sym}` (hoy descartado); permite `dOI%` en cascadas sin `allLiquidation`. `i128` evita overflow en `1000PEPEUSDT`. | `+768` (`48 × 16 B`) | **`+7.15`** (`241,920 bar × 31 B`) | `0` sockets, `0` topics WS, `1` int parse | **TIER-1** |
| **TOTAL TIER-1** | **7 bloques (+ `BUG-01..10`)** | `<= 344/350 L` Rust / `<= 392/400 L` Web | **R1..R5** | **100% irrecuperables offline** | **`+45,824` (`+44.75 KiB`)** | **`+28.04`** (`+25.38` c/ `skip_if`) **`<= 30` PASS** | **`0` WS, `0` allocs** | **TIER-1** |
| **BV-08** | `ETHUSDT` 2º oraculo no-operable (`MAX_TRACKED_SYMS 24 -> 25`, `is_oracle_symbol()`) | `ablation_post_close.rs` (`280`), `ablation_storm_shield.rs` (`206`), `ablation_dir_drift.rs` (`280`, assert `139_776`), `universes.rs` (`89`), `ablation_signals.rs` (`288`), `ablation_runner.rs` (`305`) + **20 archivos** (`7` Py/Web/Cert + `12` `tests/`) | **R3** | Serie `ETHUSDT` (`mid/mark/L5/spread/sigma/OI`) no existe en `market_1m.jsonl`; separa beta altcoin-ETH vs BTC. | `+43 KiB` prod (`+235 KiB` c/ `post_close`) | `+6.03` (`+6.33` c/ OI) | `+5` streams WS alta frec., **`+10–20%` CPU feeder** | **TIER-2** (`26` archivos) |
| **BG-01-120S** | `ret_120s_bbo_bps: f32`, `ext_120s_hits: u8` (`+20/-10` y `tp_p8` a `120s`, manteniendo `60s`) | `ablation_bg01_eval.rs` (`280/350`), `ablation_bg01_tracker.rs` (`191/350`) / `Bg01Slot` (`144->160 B`) | **R1** | `market_1m` no da orden intra-minuto `60s..120s` ni BBO (`47.1%` M5H y `60.0%` M3 son Timeout 60s; pico 120s = `10/128` -> `0%` overflow). | `+32–64 KiB` | `+0.55` | `<20 ns/tick`, `0` WS | **TIER-2** (post-Stage-2) |
| **BZ-03** | `best_recovery_after_945bp_bps: Option<i32>` | `ablation_trade_traj.rs` (`322/350`), `ablation_vault_types.rs` (`296/350`) / `TradeTrajectory5` (`72->80 B`) | **R3, R5** | Rebote BBO tras `-944.5 bps` antes de caer mas profundo (`-1500`); valor marginal con `BZ-01` activo. | `+5,120` | `+0.15` (c/ `skip_if`) | `1` cmp/tick, `0` WS | **TIER-2** |
| **BG-06B** | `tp_first_touch_to_fill_ms: u32` | `ablation_ledger.rs` (`273/350`), `ablation_policy.rs` (`331/350`), `ablation_vault_types.rs` (`296/350`) | **R1, R4** | Espera exacta desde 1er toque TP al fill final sin reset en partials (`BUG-06`); util solo si R1 evalua escalonado pasivo. | `+5,120` | `+0.15` | `1` check/tick, `0` WS | **TIER-2** |

---

## 4. Descartadas Explicitamente (Filtro Anti-Bloat)

| Candidato Evaluado | Regla Violada | Razon Tecnica Exacta |
|---|---|---|
| Tiempo por banda 1m, `age - age_at_max_mae_s`, velocidad `bps/h`, costo oportunidad `$/h` | Regla 1 (Derivable) | 100% derivables desde `trades.jsonl` + `market_1m.jsonl` + `open_snap_15m.jsonl`. |
| Retornos MID post-TP / post-`slot_veto_signal` / post-`shield_veto_signal` `>= 60s` (`1m..1h`) | Regla 1 (Derivable) | Reconstruibles en Python con `market_1m.jsonl` (misma resolucion y MID). |
| `stop10_before_plus20`, `is_multi_price_partial_exit`, latencia señal->fill, `babies_closed` (Target/Manual) | Regla 1 (Derivable) | Identicos a `run_10_20_hit=="minus_a"`, `exit_px_e8!=last_exit_px_e8`, `(first_fill-signal)/1e6`, `hold_ns<1800s`. |
| `ManualReserveDeposit` / `manual_reserve_e8` por trade (R5) | Regla 1 (Derivable) | Determinista desde `trades.jsonl` (cada 5º `net_e8>0`), `manual_command_ack` y `regime_1m.jsonl`. |
| `open_fund_e8`, `fill_ratio`, `BC-01`, `babies_spared`, `target_bps`, `realizable_equity_e8` | Ya existen | Verificados poblados en snapshot `17.05h`; solo requieren fixes `BUG-03`/`04`/`08`. |
| `BC-02`, `BC-03`, `BC-05`, `BC-06`, `BV-02`, y `allLiquidation.<SYM>` (`+24` streams WS) | Regla 2 (Prohibido) | Estacionados por bloat/riesgo WS; `BV-07-OI` (`dOI%`) + vol/Hawkes cubren cascadas con `0` topics WS extra. |
| `post_abort_15s` sin gate en 16 arms (`+244.6 MiB/168h`) o 4 tiers `queue_abort` (`+515 MiB/168h`) | Regla 3 (Bloat) | Excede `8×–17×` el presupuesto `+30 MiB/168h` por duplicacion inter-brazo; reemplazado por `PA-01` (`+14.47 MiB`). |
| Spread/L5 al toque `+b` (`+15/+20 bps`) en `BG-01` | Regla 3 (Bloat) | Salida `+b` es **Maker** (sin barrido L5 ni spread; `BG-04` ya usa BBO); añadir `20 B` rompe `Bg01Slot<=160 B`. |
| `BG-01` en 4 tiers, reactivar `PostCloseTracker` (`+4.5 MiB` RAM), `cycle_num` en `trades.jsonl` | Regla 3 (Bloat) | Trayectoria BBO es tier-invariante; `PostCloseTracker` duplica MID; `RC-01` resuelve R2 con `+0.10 MiB/168h`. |

---

## 5. Matriz de Holgura 4 Leyes D (TIER-1 + Bugfixes P0)

Limites: Ley 3 (`<= 350 L` Rust `src/**/*.rs`, `<= 400 L` `scripts/web_observatory/*.py`), Ley 2 (`3` deps `Cargo.toml`, `0` dev-deps), Ley 4 (`0` `unsafe`/`unwrap`/`let _ =`/`#[allow(dead_code)]`, `drift_e8 == 0`):

| Archivo | Actual | Limite | Holgura | Delta TIER-1+P0 | Post-4.3.1 | Estado / Nota |
|---|---:|---:|---:|---:|---:|---|
| `src/application/ablation_cycle_flush.rs` | `335` | `350` | `+15` | `+9` | **`344`** | **TIGHT** (`BUG-04`+`RC-01`; extraer builder a `cycle_flush_types.rs` si `>345`). |
| `src/application/ablation_policy.rs` | `331` | `350` | `+19` | `+0` | **`331`** | **SIN CAMBIOS** (delegar en `ablation_forensics.rs`/`ablation_policy_ops.rs`). |
| `src/application/ablation_vault.rs` | `323` | `350` | `+27` | `+12` | **`335`** | **OK** (`BUG-01`, `BUG-02`, hook `PA-01`; logica en modulo nuevo). |
| `src/application/ablation_trade_traj.rs` | `322` | `350` | `+28` | `+20` | **`342`** | **TIGHT** (`BZ-01`+`BZ-02`, assert `<=72 B`; compactar `on_book_tick`). |
| `src/application/ablation_manual_state.rs` | `320` | `350` | `+30` | `+12` | **`332`** | **OK** (`BUG-03`+`RC-01`). |
| `src/application/ablation_manual_cmd.rs` | `312` | `350` | `+38` | `+4` | **`316`** | **OK** (`BUG-01` `ManualAckEvent.trade_id`). |
| `src/domain/cycle_flush_types.rs` | `308` | `350` | `+42` | `+12` | **`320`** | **OK** (`RC-01` 4 campos `#[serde(default)]`). |
| `src/application/ablation_vault_sensors.rs` | `306` | `350` | `+44` | `+14` | **`320`** | **OK** (`BV-07-OI`, `PA-01` push, `BUG-09` bypass dedup liq). |
| `src/application/ablation_target_cycle.rs` | `297` | `350` | `+53` | `+16` | **`313`** | **OK** (`BUG-03`+`RC-01`). |
| `src/application/ablation_vault_types.rs` | `296` | `350` | `+54` | `+10` | **`306`** | **OK** (`BZ-01`/`BZ-02` en `VaultTradeRecord`). |
| `src/application/ablation_policy_ops.rs` | `294` | `350` | `+56` | `+6` | **`300`** | **OK** (`BUG-08` guarda `BC-01`, metadata abort `PA-01`). |
| `src/application/ablation_fifo.rs` | `286` | `350` | `+64` | `+4` | **`290`** | **OK** (`PA-02` `post_only_rejects`). |
| `src/application/ablation_telemetry.rs` | `282` | `350` | `+68` | `+6` | **`288`** | **OK** (`BZ-01`/`BZ-02` en `ClosedTradeRecord`). |
| `src/application/ablation_bg01_eval.rs` | `280` | `350` | `+70` | `+22` | **`302`** | **OK** (`BUG-02`+`BG-01B`, `Bg01Slot 128->144 B <= 160 B`). |
| `src/application/ablation_market_1m.rs` | `280` | `350` | `+70` | `+12` | **`292`** | **OK** (`BV-07-OI` `last_oi_e8` carryover). |
| `src/application/ablation_market_1m_types.rs` | `280` | `350` | `+70` | `+8` | **`288`** | **OK** (`BV-07-OI`, `MarketBar1mSlot 240->256 B <= 256 B`). |
| `src/application/ablation_ledger.rs` | `273` | `350` | `+77` | `+6` | **`279`** | **OK** (`PA-02` 2 contadores `u64`). |
| `src/application/ablation_flight_recorder.rs` | `270` | `350` | `+80` | `+4` | **`274`** | **OK** (`BUG-09` bypass dedup `IsolatedLiquidation`). |
| `src/application/ablation_runner_step.rs` | `269` | `350` | `+81` | `+10` | **`279`** | **OK** (`BUG-07` T100 explicito, `BUG-09` `bbo`, `PA-01`). |
| `src/domain/signals/ablation_types.rs` | `263` | `350` | `+87` | `+4` | **`267`** | **OK** (`BV-07-OI` `de_i128` `open_interest_e8`). |
| `src/application/ablation_hooks.rs` | `259` | `350` | `+91` | `+12` | **`271`** | **OK** (`PA-01`/`PA-02` metadata abort/stale). |
| `src/application/ablation_forensics.rs` | `205` | `350` | `+145` | `+4` | **`209`** | **OK** (`BUG-01` `open_trade_id`, `BUG-06` `get_or_insert`). |
| `src/application/ablation_bg01_tracker.rs` | `191` | `350` | `+159` | `+10` | **`201`** | **OK** (`BUG-02`+`BG-01B` update BBO). |
| `src/application/ablation_vault_events.rs` | `182` | `350` | `+168` | `+10` | **`192`** | **OK** (`RC-01` + variante `PostAbort15s`). |
| `src/application/ablation_vault_events_ops.rs` | `156` | `350` | `+194` | `+6` | **`162`** | **OK** (`from_cycle_flush` `RC-01`). |
| `src/application/ablation_runner_sensors.rs` | `114` | `350` | `+236` | `+3` | **`117`** | **OK** (`BV-07-OI` forward). |
| `src/application/ablation_post_abort.rs` *(nuevo)* | `0` | `350` | `+350` | `+160` | **`160`** | **OK** (`PA-01`: `PostAbort15sSlot == 64 B`, 48 slots, 0 allocs). |
| `scripts/web_observatory/vault_store.py` | `376` | `400` | `+24` | `+1` | **`377`** | **OK** (fast-skip `"post_abort_15s"`). |
| `scripts/web_observatory/vault_arm_cache.py` | `309` | `400` | `+91` | `+6` | **`315`** | **OK** (fast-skip `"post_abort_15s"` + fallback opcional `eqw`). |
| `scripts/web_observatory/bg01_metrics.py` | `237` | `400` | `+163` | `+0` | **`237`** | **OK** (se auto-repara al emitir Rust `exit_queue_wait_ms`). |
| `scripts/live_feeder_bybit.py` | `1,753` | N/A | N/A | `+14` | **`1,767`** | **OK** (`BV-07-OI`: `TickerState.open_interest_e8` + carryover). |

**Dictamen Final**: Aprobar **`BUG-01..10` + TIER-1 (`BG-01B`, `PA-01/02`, `BZ-01/02`, `RC-01`, `BV-07-OI`)** para `V4.3.1` antes de la corrida continua `>= 7–14 dias` (`+44.75 KiB` RAM, `+28.04 MiB/168h <= 30 MiB`, `0` sockets WS nuevos, `MAX_SRC_LINES <= 344 <= 350`, `K = 0`, `drift_e8 == 0`), y diferir **TIER-2** (`BV-08 ETHUSDT`, `BG-01-120S`, `BZ-03`, `BG-06B`) para post-Stage-2 `168h`.
