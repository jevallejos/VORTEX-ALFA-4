# VORTEX-ALFA-4.1 — Certificación `V1/V2 + V3_HYPER_1200` y Auditoría `Baby Immunity` (`LAB_V42_V1V2_HYPER1200_CERT`)

> **Modo de Auditoría (`SCAR-LOCK`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, `0` bytes modificados en `src/`, `Cargo.*`, `tests/`, `deploy/` o `data_local/`, `0` listas negras de símbolos en reglas/simuladores/censos/gates) | **Etiquetas Epistémicas**: `[EMPIRICAL_REAL]`, `[COUNTERFACTUAL_MODEL]`, `[RUST_CODE_AUDIT]` | **Corte Vivo `V41_28H`**: `data_local/audit_v41_28h/vault_v4_168h/` (`run_id = v4_run_1797120496409377881`, `pulse_seq = 1,692`, **`28.2005 h`**) | **Unión Maestra Desduplicada (`COMBINED_DEDUP_86H`)**: **`86.0847 h`** (`309,905,034,100,382 ns`, `5,165` pulsos 1m, `overlap_ns == 0`, `gap_ns == 0`) | **Referencia Continua Separada (`V3_86H_FULL`)**: `86.0847 h` (`p = 5,165`, nunca aditiva) | **Multiple Testing**: `M_cum = 327 -> 344 -> 364 -> 368` (`K_hyper = 0`, `t_crit(327) = 4.1691`, `t_crit(344) = 4.1806`, `t_crit(364) = 4.1935`, `t_crit(368) = 4.1959`) | **Veredicto `V1/V2 + Hyper1200`**: **`HOLD_V1V2`** | **Recomendación `Baby Immunity`**: **`KEEP_30M`**

---

## 1. Encabezado y Resumen Ejecutivo

### 1.1 Síntesis de Veredictos Congelados (`HOLD_V1V2` & `KEEP_30M`)

1. **Veredicto Binario `V1/V2 + Hyper1200` -> `HOLD_V1V2` (`slip = +5.0 bps` sobre `Taker 5.5 bps`, `M1+M4`) `[COUNTERFACTUAL_MODEL]`**: Sobre `COMBINED_DEDUP_86H` (`86.0847 h` = `V40_38H_B1` + `V41_28H` + `V3_ONLY`), activar `V3_HYPER_1200` (`cap_e8 = max(floor(0.15 * avg_win), floor(12.00 bps * W_op))`, `FR < 15%`, `closed_qty == 0`, `age > 30m`) produce: **`ΔV1`**: `dMTM = +$65.86` FC / `+$67.81` CP (`dReal = +$51.80` FC, `Liqs evitadas = 19`, `Stubs = 52`, `TP_Sac = 0.109%` non-BE / `0.109%` emp / `0.108%` incl-BE, `M3 dMTM = +$0.50`, `drift = 0`, `deadlocks = 0`); **`ΔV2`**: `dMTM = +$65.86` FC / `+$67.81` CP (`dReal = +$51.80` FC, `Liqs evitadas = 19`, `Stubs = 52`, `TP_Sac = 0.109%` non-BE, `M3 dMTM = +$0.50`, `drift = 0`, `deadlocks = 0`).
2. **Recomendación Independiente `Baby Immunity` -> `KEEP_30M` (`T_baby = 30m`) `[EMPIRICAL_REAL]` + `[COUNTERFACTUAL_MODEL]`**: Se auditan curvas empíricas de reversión por edad (`0-30m`, `30-45m`, `45-60m`, `60-90m`, `90-120m`, `120-240m`, `>240m` + bandas incrementales `30-XXm`) y el barrido contrafactual `T_baby in {30, 45, 60, 90, 120} min` para `V1_HYPER1200` y `V2_HYPER1200` (`Fixed-Clip` y `Compounded`), evaluando explícitamente las 4 condiciones de compuerta en la Sección 4.3.
3. **Certificación Viva `V41_28H` (`p = 1,692`, `28.2005 h`, delta `26.05 h -> 28.20 h`) `[EMPIRICAL_REAL]`**: Reconciliación exacta `36/36` portafolios (`residual_e8 == 0`), `global_max_abs_drift_e8 = 0`, `echo_zero = 0`, `mid_cov = 100.00%`, `legacy_hits = 0`, paridad `V1 == V2` exacta en `M3/M1/M4`, `8` stubs con `net > 0`.
4. **Divulgación Estadística Emparejada (`Holm M_cum = 368`) `[COUNTERFACTUAL_MODEL]`**: `ΔV1`: `t_NW = +2.14` vs `t_crit(368) = 4.1959` (`CI 95% = [+$20.95, +$135.55]`); `ΔV2`: `t_NW = +2.14` vs `t_crit(368) = 4.1959` (`CI 95% = [+$20.95, +$135.55]`). La referencia continua separada `V3_86H_FULL` (`86.0847 h`) se reporta estrictamente aparte y nunca se suma a `V40_38H_B1` ni a `V41_28H`.

### 1.2 Partición Exacta del Reloj en 5 Segmentos Disjuntos (`overlap_ns == 0`, `gap_ns == 0`) `[EMPIRICAL_REAL]`

| Segmento Disjunto | Ventana UTC | Ventana CLT (`UTC-3`) | Nanosegundos Exactos | Horas (`h`) | Inclusión en `COMBINED_DEDUP_86H` |
| --- | --- | --- | ---: | ---: | --- |
| `V3_ONLY_PRE` | `2026-12-10 14:15:43 -> 2026-12-11 06:41:35` | `2026-12-10 11:15:43 -> 2026-12-11 03:41:35` | `59,152,382,156,020` | `16.431217` | `V3_ONLY` |
| `OVERLAP_V40` | `2026-12-11 06:41:35 -> 2026-12-12 20:35:37` | `2026-12-11 03:41:35 -> 2026-12-12 17:35:37` | `136,442,139,549,529` | `37.900594` | `V40_38H_B1` |
| `V3_ONLY_GAP` | `2026-12-12 20:35:37 -> 2026-12-13 00:08:16` | `2026-12-12 17:35:37 -> 2026-12-12 21:08:16` | `12,758,627,404,829` | `3.544063` | `V3_ONLY` |
| `OVERLAP_V41` | `2026-12-13 00:08:16 -> 2026-12-14 04:20:18` | `2026-12-12 21:08:16 -> 2026-12-14 01:20:18` | `101,521,900,145,475` | `28.200528` | `V41_28H` |
| `V3_ONLY_POST` | `2026-12-14 04:20:18 -> 2026-12-14 04:20:48` | `2026-12-14 01:20:18 -> 2026-12-14 01:20:48` | `29,984,844,529` | `0.008329` | `V3_ONLY` |
| **Total `COMBINED_DEDUP_86H`** | `2026-12-10 14:15:43 -> 2026-12-14 04:20:48` | `2026-12-10 11:15:43 -> 2026-12-14 01:20:48` | **`309,905,034,100,382`** | **`86.084732`** | **`overlap_ns = 0`, `gap_ns = 0`** |

- **Composición exacta de `COMBINED_DEDUP_86H`**: `V40_38H_B1` (`37.900594 h`, `p = 2,274`, `136,442,139,549,529 ns`, normalizado `VolCap B1 <= 120 bps`) + `V41_28H` (`28.200528 h`, `p = 1,692`, `101,521,900,145,475 ns`, `VolCap B1` nativo) + `V3_ONLY` (`19.983610 h`, `71,940,994,405,378 ns` = `V3_ONLY_PRE + V3_ONLY_GAP + V3_ONLY_POST` desde `V3_86H`, normalizado `VolCap B1` + replay `Hold_5x`).
- **Referencia Continua Separada (`V3_86H_FULL`)**: `86.084732 h` (`pulse_seq = 5,165`). Se reporta siempre por separado y **nunca** se suma a `V40_38H_B1` ni a `V41_28H`.

### 1.3 Integridad Determinista y Salud `V41_28H` (`p = 1,692`, Delta `26.05 h -> 28.20 h`) `[EMPIRICAL_REAL]`

| Check Forense (`V41_28H`) | Valor Observado | Invariante | Estado |
| --- | --- | --- | :---: |
| Horizonte sellado (`pulse_seq`) | `p = 1,692` (`28.2005 h` vs `1,563` / `26.0505 h`, `Δ = +2.1500 h`) | `ts <= latest_state.ts_ns` | **PASS** |
| Drifts `E8` (global / trades / regime) | `0` / `0` / `0` (`trade_eq_bad = 0`) | `== 0` | **PASS** |
| Reconciliación viva `36/36` portafolios | `recon = 36/36`, `wallet_eq = 36/36`, `mtm_eq = 36/36`, `upnl = 36/36`, `cnt = 36/36`, `fund_open = 36/36` | `36/36` (`residual_e8 == 0`) | **PASS** |
| Higiene JSONL, `echo_zero` y `legacy` | `corrupt = 0`, `partial_tail = 0`, `gt_seal = 0`, `echo_zero = 0`, `legacy_hits = 0` | `== 0` | **PASS** |
| Cobertura `mid_e8`, `markout` y `post_close_update` | `mid_e8 = 213,192/213,192 (100.00%)`, `TP = 8,843`, `MO = 8,843`, `PCU = 8,837/8,837`, `miss>305s = 0`, `partial_diffs = 2,014` | `100.00%` / `0 miss` | **PASS** |
| Delta `26.05 h -> 28.20 h` & Stubs `net > 0` | `new_liqs = 0`, `new_emgs = 15`, `new_stubs = 3`, `new_flushes = 0`, `new_reconnects = 0` (`36->36`), `stubs_net_gt_0 = 8` | Integridad continua | **PASS** |
| Estado `WATCHING` & `theta` (`V1` vs `V2`) | `watching_ok = 24/24`, `theta_V1 = 12/12 (1500 bp)`, `theta_V2 = 12/12 (1400 bp)` | `24/24` + rampa `V2` | **PASS** |
| Paridad `V1 == V2` & `Liq-Debt Carve-Out` | `cycles_completed = 0`, `flushes = 0`, `carve_out_bad = 0`, `True` | `carve_out_bad == 0` & `V1 == V2` | **PASS** |

#### Delta de Trades `26.05 h -> 28.20 h` por Brazo (`[EMPIRICAL_REAL]`)

| Brazo | `Trades +` | `TakeProfitSv +` | `IsolatedLiq +` | `PruneEmergency +` | `PruneAntiStub +` | `Stubs Net>0` | `Net Delta$` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `M3_Ref` | 10 | 10 | 0 | 0 | 0 | 0 | `+$1.35` |
| `M3_CycleV1` | 10 | 10 | 0 | 0 | 0 | 0 | `+$1.35` |
| `M3_CycleV2` | 10 | 10 | 0 | 0 | 0 | 0 | `+$1.35` |
| `M1_Ref` | 165 | 154 | 0 | 10 | 1 | 1 | `-$162.31` |
| `M1_CycleV1` | 57 | 56 | 0 | 0 | 1 | 1 | `+$6.99` |
| `M1_CycleV2` | 57 | 56 | 0 | 0 | 1 | 1 | `+$6.99` |
| `M4_Ref` | 146 | 141 | 0 | 5 | 0 | 0 | `-$111.25` |
| `M4_CycleV1` | 154 | 154 | 0 | 0 | 0 | 0 | `+$20.83` |
| `M4_CycleV2` | 154 | 154 | 0 | 0 | 0 | 0 | `+$20.83` |

#### Detalle de `PruneAntiStub` con `net > 0` (`[EMPIRICAL_REAL]`)

| Brazo | Tier | `trade_id` | Símbolo | Lado | Edad | `FR%` | `Net$` | `Net bps` |
| --- | --- | ---: | --- | :---: | ---: | ---: | ---: | ---: |
| `M1_CycleV1` | `Tier100` | `855` | `RIVERUSDT` | `Short` | `117.76 m` | `14.00%` | `+$0.00` | `+0.86 bps` |
| `M1_CycleV1` | `Tier200` | `856` | `RIVERUSDT` | `Short` | `117.76 m` | `6.99%` | `+$0.00` | `+0.86 bps` |
| `M1_CycleV1` | `Tier2000` | `1262` | `IOTXUSDT` | `Long` | `1,544.34 m` | `8.73%` | `+$1.02` | `+177.28 bps` |
| `M1_CycleV2` | `Tier100` | `855` | `RIVERUSDT` | `Short` | `117.76 m` | `14.00%` | `+$0.00` | `+0.86 bps` |
| `M1_CycleV2` | `Tier200` | `856` | `RIVERUSDT` | `Short` | `117.76 m` | `6.99%` | `+$0.00` | `+0.86 bps` |
| `M1_CycleV2` | `Tier2000` | `1262` | `IOTXUSDT` | `Long` | `1,544.34 m` | `8.73%` | `+$1.02` | `+177.28 bps` |
| `M1_Ref` | `Tier2000` | `1073` | `RIVERUSDT` | `Long` | `94.32 m` | `11.82%` | `+$0.01` | `+1.45 bps` |
| `M1_Ref` | `Tier2000` | `1984` | `IOTXUSDT` | `Long` | `1,545.38 m` | `8.73%` | `+$0.41` | `+72.39 bps` |

---

## 2. `[RUST_CODE_AUDIT]` Bloque 1 — Auditoría de Paridad Bit-a-Bit contra Código Rust Productivo

### 2.1 Inventario Exacto `archivo:línea` en `src/` (Solo Lectura)

| Ubicación (`archivo:línea`) | Símbolo / Bloque | Contrato Exacto Verificado en Rust |
| --- | --- | --- |
| [`src/application/ablation_pruning.rs:L88-110`](../src/application/ablation_pruning.rs#L88-110) | `eval_pos_metrics` | Calcula `cost_e8 = (-upnl_e8).max(0)` sobre `position_mtm_e8`, `age_ns` y `pos_total_fill_ratio`. |
| [`src/application/ablation_pruning.rs:L153-315`](../src/application/ablation_pruning.rs#L153-315) | `evaluate_surgical_pruning` | Calcula `eff_clip`, `avg_win`, `max_stub_cost = avg_win.max(0).saturating_mul(15) / 100` (L166-171) y despacha L0/L1/L2. |
| [`src/application/ablation_pruning.rs:L240-244`](../src/application/ablation_pruning.rs#L240-244) | `Guardas Nivel 0 AntiStub` | `p.partial_exit.closed_qty_e8 == 0 && fr < STUB_FILL_RATIO_MAX && age_ns > STUB_MIN_AGE_NS && cost_e8 <= max_stub_cost` (`maker_bbo_evict`, fallback taker 60s L215-233). |
| [`src/application/ablation_pruning_state.rs:L13-15`](../src/application/ablation_pruning_state.rs#L13-15) | `Constantes Nivel 0 AntiStub` | `STUB_FILL_RATIO_MAX = 0.15`, `STUB_MIN_AGE_NS = 1_800_000_000_000` (30m), `STUB_MAKER_EVICT_TIMEOUT_NS = 60_000_000_000` (60s). |
| [`src/application/ablation_pruning_state.rs:L156-173`](../src/application/ablation_pruning_state.rs#L156-173) | `total_entry_qty_e8 / pos_total_fill_ratio` | Calcula nocional total de entrada (`qty + closed_qty`) sobre `effective_clip_e8`, acotado en `[0.0, 1.0]`. |
| [`src/application/ablation_ledger.rs:L99-108`](../src/application/ablation_ledger.rs#L99-108) | `w_op_e8 / effective_clip_e8` | `w_op_e8` (capital operativo de ciclo o treasury) y `effective_clip_e8 = w_op_e8 * 21 / 64` (32.8125% W_op). |
| [`src/application/ablation_ledger.rs:L109-118`](../src/application/ablation_ledger.rs#L109-118) | `apply_cycle_vault_transfer` | Aplica sweep a bóveda en liquidación de ciclo, actualiza `w_op_e8`, `compound_e8` y verifica `drift_e8 == 0`. |
| [`src/application/ablation_ledger.rs:L154-157`](../src/application/ablation_ledger.rs#L154-157) | `calc_fee` | Calcula comisión por pata vía `NotionalE8` y `leg_fee_e8(..., fee_schedule.leg_bps(is_taker))`. |
| [`src/application/ablation_ledger.rs:L166-185`](../src/application/ablation_ledger.rs#L166-185) | `close_position` | Contabilidad de cierre completo: `net = gross - entry_fees_e8 - exit_fee - funding_cost_e8`, actualiza `wins`/`sum_wins_e8`. |
| [`src/application/ablation_ledger.rs:L204-239`](../src/application/ablation_ledger.rs#L204-239) | `apply_entry_fill` | Debita comisión de entrada de `wallet_e8`, calcula margen `notional / 5` y acumula `entry_fees_e8` y `drift_e8`. |
| [`src/application/ablation_ledger.rs:L280-299`](../src/application/ablation_ledger.rs#L280-299) | `apply_funding_settlement` | Asienta funding sobre `wallet_e8`, `cumulative_funding_e8`, `p.funding_cost_e8` y verifica `drift_e8`. |
| [`src/application/ablation_ledger.rs:L335-340`](../src/application/ablation_ledger.rs#L335-340) | `position_mtm_e8` | MTM de posición abierta: `bbo_px` -> `gross_e8 - calc_fee(px, qty, true)` (Taker 5.5 bps VIP-0; sin `entry_fees_e8` ni `funding_cost_e8`). |
| [`src/application/ablation_hooks.rs:L168-181`](../src/application/ablation_hooks.rs#L168-181) | `gross_e8 / bbo_px` | `gross_e8` en `i128` truncando hacia cero `/ SCALE_E8` y `bbo_px` (`bid` para Long, `ask` para Short). |
| [`src/domain/fees.rs:L24-31, L74-95`](../src/domain/fees.rs#L24-31) | `bybit_vip0 / leg_fee_e8` | Maker `2.00 bps` / Taker `5.50 bps` VIP-0 y redondeo techo `(notional_e8 * fee_bps_scaled + FEE_DENOM - 1) / FEE_DENOM`. |
| [`src/application/ablation_cycle_flush.rs:L272-300`](../src/application/ablation_cycle_flush.rs#L272-300) | `on_ledger_fill` | Enruta `IsolatedLiquidation -> D_liq` (`L286-287`) y todo otro cierre (`PruneAntiStub` incl.) -> `G_c` (`L288-290`). |
| [`src/domain/cycle_flush_types.rs:L12-13, L165-171, L265-292`](../src/domain/cycle_flush_types.rs#L12-13) | `compute_cycle_settlement / is_protected_baby_red` | `BABY_IMMUNITY_MAX_AGE_NS = 30m`, `>-250 bps` (disjunto de `>30m`) y HWM lock `max_sweep_e8 = (op_after_flush - w0).max(0)`. |
| [`src/domain/cycle_flush.rs:L106-126`](../src/domain/cycle_flush.rs#L106-126) | `settle_and_complete` | Liquida ciclo con `compute_cycle_settlement`, reduce `liq_debt_e8`, acumula `debt_paid_e8` y reinicia ciclo. |

### 2.2 Análisis Formal: `SIM_COST_EVAL` vs `RUST_EXACT_UPNL` vs `ROUNDTRIP_FUND_COST`

- **`RUST_EXACT_UPNL`** (`src/application/ablation_ledger.rs:335-340`, `src/application/ablation_pruning.rs:96-97`): `position_mtm_e8` fija `px = bbo_px(books, p)` (`bid` para `Long`, `ask` para `Short`, `ablation_hooks.rs:175-181`), calcula `gross = gross_e8(p.side, p.entry_px_e8, px, p.qty_e8)` (`ablation_hooks.rs:168-174`) y descuenta únicamente la pata de salida `fee = calc_fee(px, p.qty_e8, true)` (`Taker 5.50 bps` VIP-0 vía `leg_fee_e8` en `fees.rs:24-31, 74-95`). `eval_pos_metrics` toma `cost_e8 = (-upnl_e8).max(0)`. Por construcción exacta, **`position_mtm_e8` NO descuenta `entry_fees_e8` ni `funding_cost_e8`**.
- **`SIM_COST_EVAL`**: Cota entera `i128 E8` del simulador Python (`cost_eval_e8 = max(0, -(gross_e8 - leg_fee_e8(exit_not_e8, 55_000)))`), que coincide algebraicamente con `RUST_EXACT_UPNL` al evaluar la guarda `cost_e8 <= max_stub_cost`, mientras que la contabilidad realizada al cerrar replica `close_position` (`ablation_ledger.rs:166-185`) descontando `entry_fees_e8`, `exit_fee` (`+ slip`) y `funding_cost_e8`.
- **`ROUNDTRIP_FUND_COST`**: Evaluación extendida que incluye `entry_fees_e8 + funding_cost_e8` dentro de `cost_e8` durante el chequeo de umbral. La tabla siguiente cuantifica la invarianza entre las tres definiciones sobre los datos reales:

| Modo de Costo | Modelo | Corte | `Stubs_Pruned` | `Liqs (Av)` | `Real$` | `MTM$` | `ΔMTM$` | `TP_Sac%` | `Δ vs SIM_COST_EVAL` | `Paridad` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SIM_COST_EVAL` | `V1_HYPER1200` | `COMBINED_DEDUP_86H` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | `100.00%` |
| `SIM_COST_EVAL` | `V2_HYPER1200` | `COMBINED_DEDUP_86H` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | `100.00%` |
| `RUST_EXACT_UPNL` | `V1_HYPER1200` | `COMBINED_DEDUP_86H` | 55 | 18 | `+$1,031.22` | `+$444.14` | `+$62.73` | `0.065%` | `-$3.64` | `99.99%` |
| `RUST_EXACT_UPNL` | `V2_HYPER1200` | `COMBINED_DEDUP_86H` | 55 | 18 | `+$1,031.22` | `+$444.14` | `+$62.73` | `0.065%` | `-$3.64` | `99.99%` |
| `ROUNDTRIP_FUND_COST` | `V1_HYPER1200` | `COMBINED_DEDUP_86H` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | `100.00%` |
| `ROUNDTRIP_FUND_COST` | `V2_HYPER1200` | `COMBINED_DEDUP_86H` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | `100.00%` |

### 2.3 Acople `PruneAntiStub -> G_c`, Bloqueo HWM y Disyunción `Baby Immunity` vs `AntiStub`

- **Enrutamiento `PruneAntiStub -> G_c`** (`src/application/ablation_cycle_flush.rs:272-300`): En `on_ledger_fill`, solo `ExitReason::IsolatedLiquidation` incrementa `liq_debt_e8` (`D_liq`, `L286-287`). Todo otro cierre (`!fl && !is_liq`, incluido `PruneAntiStub`) enruta `delta = l.realized_net_e8()? - prev` hacia `c.state.on_operational_delta(delta)` (`G_c`, `L288-290`), preservando `D_liq` intacta.
- **Bloqueo HWM en `compute_cycle_settlement`** (`src/domain/cycle_flush_types.rs:265-292`, `src/domain/cycle_flush.rs:106-126`, `src/application/ablation_ledger.rs:109-118`): `max_sweep_e8 = op_after_flush_e8.saturating_sub(w0_e8).max(0)` impide transferir fondos a bóveda mientras `wallet_e8 < w0_e8`, y `rem_surplus_e8 / 2` garantiza truncamiento entero conservador con `drift_e8 == 0`.
- **Disyunción temporal `Baby Immunity` vs `AntiStub`**: `BABY_IMMUNITY_MAX_AGE_NS = 30 * NS_PER_MIN` (`cycle_flush_types.rs:12-13, 165-171`) protege pérdidas jóvenes con `0 <= age_ns < 30m` y `upnl_bps > -250.0`. `AntiStub` (`ablation_pruning_state.rs:14`, `ablation_pruning.rs:242`) exige `age_ns > STUB_MIN_AGE_NS` (`> 30m`). Ambos conjuntos temporales son **estrictamente disjuntos** (`[0, 30m) ∩ (30m, +∞) = ∅`).

### 2.4 Mapa Exacto de Diff Futuro para `V1/V2 + Hyper1200` (4 Leyes D)

- **Cumplimiento de las 4 Leyes D**: `Cargo.toml` mantiene `3` dependencias (`thiserror`, `serde`, `serde_json`, `0` dev-deps), `src/**/*.rs <= 350` líneas por archivo (con `ablation_pruning_state.rs` absorbiendo el helper entero para no superar `350` L en `ablation_pruning.rs`), `0` allocs adicionales en hot path, `0` `unwrap`/`expect`/`panic!`/`unsafe` (`src/lib.rs:1-2`), y `0` tokens purgados V4.0.

| Archivo Rust (`src/`) — Diff Futuro | Actual (L) | Δ Est. | Proyectado (L) | Tope Ley 3 | Margen | Cambio Exacto Requerido |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `src/domain/arms/mod.rs` | 253 | `+6` | **259** | 350 | `91` | `trait ArmPolicy`: añadir `fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> { None }` |
| `src/domain/arms/m2_steroids_core.rs` | 266 | `+18` | **284** | 350 | `66` | Constante `V3_HYPER_1200_CAP_WOP_SCALED = 120_000` (`12.00 bps W_op`) y soporte `V1`/`V2` |
| `src/domain/arms/m1_cycle_variants.rs` | 101 | `+3` | **104** | 350 | `246` | Exponer `Some(V3_HYPER_1200_CAP_WOP_SCALED)` en `M1CycleV1` / `M1CycleV2` |
| `src/domain/arms/m4_cycle_variants.rs` | 101 | `+3` | **104** | 350 | `246` | Exponer `Some(V3_HYPER_1200_CAP_WOP_SCALED)` en `M4CycleV1` / `M4CycleV2` |
| `src/domain/arms/m3_cycle_variants.rs` | 101 | `+0` | **101** | 350 | `249` | M3 permanece intacto (`None`; sin Hyper1200) |
| `src/application/ablation_pruning_state.rs` | 218 | `+14` | **232** | 350 | `118` | Helper puro `compute_max_stub_cost_e8(avg_win, w_op_e8, hyper_wop_scaled)` (0 allocs) |
| `src/application/ablation_pruning.rs` | 336 | `+4` | **340** | 350 | `10` | Invocar `compute_max_stub_cost_e8` en `L171` (sin pasar de `350` L) |
| `src/application/ablation_cycle_flush.rs` | 319 | `+0` | **319** | 350 | `31` | Cero cambios: `PruneAntiStub -> G_c` (`L272-300`) sin tocar |
| `src/domain/cycle_flush_types.rs` | 292 | `+0` | **292** | 350 | `58` | Cero cambios: `BABY_IMMUNITY_MAX_AGE_NS` en `30m` y HWM lock (`L265-292`) |
| `src/domain/cycle_flush.rs` | 191 | `+0` | **191** | 350 | `159` | Cero cambios: `settle_and_complete` (`L106-126`) |
| `src/application/ablation_ledger.rs` | 346 | `+0` | **346** | 350 | `4` | Cero cambios: `effective_clip_e8`, `position_mtm_e8`, `w_op_e8` intactos |

---

## 3. `[COUNTERFACTUAL_MODEL]` Bloque 2A — Matriz Completa `V1/V2 + Hyper1200` (`slip = +5.0 bps`)

### 3.1 `COMBINED_DEDUP_86H` (`M1+M4`, `Fixed-Clip` y `Compounded NET_50_50`)

#### Vista `Fixed-Clip Normalized` — `COMBINED_DEDUP_86H` (`M1+M4`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+1.97` | `+$841.59` | `+$251.59` | **`+$0.00`** | `$110.95` | `6.59%` (`16.11%`) | `0.73` | `49 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V1_HYPER1200` | `+2.49` | `+$893.39` | `+$317.46` | **`+$65.86`** | `$123.66` | `6.25%` (`16.11%`) | `0.93` | `30 (19)` | `52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | 10 | `0` | 0 |
| `DELTA_V1` | `+0.52` | `+$51.80` | `+$65.86` | **`+$65.86`** | `+$12.71` | `-0.33%` (`+0.00%`) | `+0.20` | `-19 (19)` | `+52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | +0 | `0` | 0 |
| `V2_BASE` | `+1.97` | `+$841.59` | `+$251.59` | **`+$0.00`** | `$110.95` | `6.59%` (`16.11%`) | `0.73` | `49 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V2_HYPER1200` | `+2.49` | `+$893.39` | `+$317.46` | **`+$65.86`** | `$123.66` | `6.25%` (`16.11%`) | `0.93` | `30 (19)` | `52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | 10 | `0` | 0 |
| `DELTA_V2` | `+0.52` | `+$51.80` | `+$65.86` | **`+$65.86`** | `+$12.71` | `-0.33%` (`+0.00%`) | `+0.20` | `-19 (19)` | `+52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | +0 | `0` | 0 |

#### Vista `Compounded NET_50_50` — `COMBINED_DEDUP_86H` (`M1+M4`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+1.99` | `+$872.77` | `+$263.49` | **`+$0.00`** | `$115.04` | `6.73%` (`16.33%`) | `0.75` | `49 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V1_HYPER1200` | `+2.50` | `+$926.43` | `+$331.30` | **`+$67.81`** | `$128.09` | `6.39%` (`16.33%`) | `0.95` | `30 (19)` | `52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | 10 | `0` | 0 |
| `DELTA_V1` | `+0.51` | `+$53.66` | `+$67.81` | **`+$67.81`** | `+$13.05` | `-0.34%` (`+0.00%`) | `+0.20` | `-19 (19)` | `+52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | +0 | `0` | 0 |
| `V2_BASE` | `+1.99` | `+$872.77` | `+$263.49` | **`+$0.00`** | `$115.04` | `6.73%` (`16.33%`) | `0.75` | `49 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V2_HYPER1200` | `+2.50` | `+$926.43` | `+$331.30` | **`+$67.81`** | `$128.09` | `6.39%` (`16.33%`) | `0.95` | `30 (19)` | `52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | 10 | `0` | 0 |
| `DELTA_V2` | `+0.51` | `+$53.66` | `+$67.81` | **`+$67.81`** | `+$13.05` | `-0.34%` (`+0.00%`) | `+0.20` | `-19 (19)` | `+52` | `0.109%` (`0.109%` / `0.108%`) | `0.00%` | `+987.40 h` | +0 | `0` | 0 |

### 3.2 Splits Disjuntos (`V40_38H_B1`, `V41_28H`, `V3_ONLY`) y Referencia Separada `V3_86H_FULL` (`M1+M4`)

> **Regla anti-doble-conteo**: `V40_38H_B1 + V41_28H + V3_ONLY == COMBINED_DEDUP_86H` (`overlap_ns == 0`). `V3_86H_FULL` es referencia continua separada y nunca se suma a `V40_38H_B1` ni a `V41_28H`.

#### `V40_38H_B1` — Split Disjunto `OVERLAP_V40` (normalizado `VolCap B1`) (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+5.38` | `+$486.02` | `+$229.60` | **`+$0.00`** | `$0.00` | `3.56%` (`10.86%`) | `1.26` | `11 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V1_HYPER1200` | `+5.73` | `+$496.10` | `+$244.55` | **`+$14.95`** | `$0.00` | `3.51%` (`10.86%`) | `1.36` | `7 (4)` | `17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | 0 | `0` | 0 |
| `DELTA_V1` | `+0.35` | `+$10.08` | `+$14.95` | **`+$14.95`** | `+$0.00` | `-0.05%` (`+0.00%`) | `+0.10` | `-4 (4)` | `+17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | +0 | `0` | 0 |
| `V2_BASE` | `+5.38` | `+$486.02` | `+$229.60` | **`+$0.00`** | `$0.00` | `3.56%` (`10.86%`) | `1.26` | `11 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V2_HYPER1200` | `+5.73` | `+$496.10` | `+$244.55` | **`+$14.95`** | `$0.00` | `3.51%` (`10.86%`) | `1.36` | `7 (4)` | `17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | 0 | `0` | 0 |
| `DELTA_V2` | `+0.35` | `+$10.08` | `+$14.95` | **`+$14.95`** | `+$0.00` | `-0.05%` (`+0.00%`) | `+0.10` | `-4 (4)` | `+17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | +0 | `0` | 0 |

#### `V40_38H_B1` — Split Disjunto `OVERLAP_V40` (normalizado `VolCap B1`) (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+5.33` | `+$511.32` | `+$239.08` | **`+$0.00`** | `$0.00` | `3.77%` (`11.55%`) | `1.24` | `11 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V1_HYPER1200` | `+5.67` | `+$521.85` | `+$254.62` | **`+$15.54`** | `$0.00` | `3.72%` (`11.55%`) | `1.33` | `7 (4)` | `17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | 0 | `0` | 0 |
| `DELTA_V1` | `+0.34` | `+$10.53` | `+$15.54` | **`+$15.54`** | `+$0.00` | `-0.05%` (`+0.00%`) | `+0.10` | `-4 (4)` | `+17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | +0 | `0` | 0 |
| `V2_BASE` | `+5.33` | `+$511.32` | `+$239.08` | **`+$0.00`** | `$0.00` | `3.77%` (`11.55%`) | `1.24` | `11 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V2_HYPER1200` | `+5.67` | `+$521.85` | `+$254.62` | **`+$15.54`** | `$0.00` | `3.72%` (`11.55%`) | `1.33` | `7 (4)` | `17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | 0 | `0` | 0 |
| `DELTA_V2` | `+0.34` | `+$10.53` | `+$15.54` | **`+$15.54`** | `+$0.00` | `-0.05%` (`+0.00%`) | `+0.10` | `-4 (4)` | `+17` | `0.063%` (`0.063%` / `0.063%`) | `0.00%` | `+115.76 h` | +0 | `0` | 0 |

#### `V41_28H` — Split Disjunto `OVERLAP_V41` (`VolCap B1` nativo) (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `-6.53` | `+$123.37` | `-$210.20` | **`+$0.00`** | `$0.00` | `7.11%` (`16.11%`) | `-0.45` | `16 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V1_HYPER1200` | `-5.74` | `+$139.52` | `-$184.87` | **`+$25.34`** | `$0.00` | `6.79%` (`16.11%`) | `-0.41` | `9 (7)` | `10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | 0 | `0` | 0 |
| `DELTA_V1` | `+0.79` | `+$16.15` | `+$25.34` | **`+$25.34`** | `+$0.00` | `-0.32%` (`+0.00%`) | `+0.04` | `-7 (7)` | `+10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | +0 | `0` | 0 |
| `V2_BASE` | `-6.53` | `+$123.37` | `-$210.20` | **`+$0.00`** | `$0.00` | `7.11%` (`16.11%`) | `-0.45` | `16 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V2_HYPER1200` | `-5.74` | `+$139.52` | `-$184.87` | **`+$25.34`** | `$0.00` | `6.79%` (`16.11%`) | `-0.41` | `9 (7)` | `10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | 0 | `0` | 0 |
| `DELTA_V2` | `+0.79` | `+$16.15` | `+$25.34` | **`+$25.34`** | `+$0.00` | `-0.32%` (`+0.00%`) | `+0.04` | `-7 (7)` | `+10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | +0 | `0` | 0 |

#### `V41_28H` — Split Disjunto `OVERLAP_V41` (`VolCap B1` nativo) (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `-6.62` | `+$120.75` | `-$216.29` | **`+$0.00`** | `$0.00` | `7.28%` (`16.33%`) | `-0.45` | `16 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V1_HYPER1200` | `-5.82` | `+$137.60` | `-$190.30` | **`+$25.99`** | `$0.00` | `6.95%` (`16.33%`) | `-0.41` | `9 (7)` | `10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | 0 | `0` | 0 |
| `DELTA_V1` | `+0.80` | `+$16.85` | `+$25.99` | **`+$25.99`** | `+$0.00` | `-0.33%` (`+0.00%`) | `+0.04` | `-7 (7)` | `+10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | +0 | `0` | 0 |
| `V2_BASE` | `-6.62` | `+$120.75` | `-$216.29` | **`+$0.00`** | `$0.00` | `7.28%` (`16.33%`) | `-0.45` | `16 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V2_HYPER1200` | `-5.82` | `+$137.60` | `-$190.30` | **`+$25.99`** | `$0.00` | `6.95%` (`16.33%`) | `-0.41` | `9 (7)` | `10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | 0 | `0` | 0 |
| `DELTA_V2` | `+0.80` | `+$16.85` | `+$25.99` | **`+$25.99`** | `+$0.00` | `-0.33%` (`+0.00%`) | `+0.04` | `-7 (7)` | `+10` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+55.39 h` | +0 | `0` | 0 |

#### `V3_ONLY` — Split Disjunto `V3_ONLY` (`PRE + GAP + POST`, `VolCap B1` + `Hold_5x`) (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+4.41` | `+$232.20` | `+$232.20` | **`+$0.00`** | `$110.95` | `2.97%` (`12.27%`) | `1.04` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V1_HYPER1200` | `+4.90` | `+$257.78` | `+$257.78` | **`+$25.58`** | `$123.66` | `2.97%` (`12.14%`) | `1.15` | `14 (8)` | `25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | 10 | `0` | 0 |
| `DELTA_V1` | `+0.49` | `+$25.58` | `+$25.58` | **`+$25.58`** | `+$12.71` | `+0.00%` (`-0.13%`) | `+0.11` | `-8 (8)` | `+25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | +0 | `0` | 0 |
| `V2_BASE` | `+4.41` | `+$232.20` | `+$232.20` | **`+$0.00`** | `$110.95` | `2.97%` (`12.27%`) | `1.04` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V2_HYPER1200` | `+4.90` | `+$257.78` | `+$257.78` | **`+$25.58`** | `$123.66` | `2.97%` (`12.14%`) | `1.15` | `14 (8)` | `25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | 10 | `0` | 0 |
| `DELTA_V2` | `+0.49` | `+$25.58` | `+$25.58` | **`+$25.58`** | `+$12.71` | `+0.00%` (`-0.13%`) | `+0.11` | `-8 (8)` | `+25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | +0 | `0` | 0 |

#### `V3_ONLY` — Split Disjunto `V3_ONLY` (`PRE + GAP + POST`, `VolCap B1` + `Hold_5x`) (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+4.40` | `+$240.69` | `+$240.69` | **`+$0.00`** | `$115.04` | `3.01%` (`13.17%`) | `1.06` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V1_HYPER1200` | `+4.88` | `+$266.98` | `+$266.98` | **`+$26.29`** | `$128.09` | `3.01%` (`13.02%`) | `1.18` | `14 (8)` | `25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | 10 | `0` | 0 |
| `DELTA_V1` | `+0.48` | `+$26.29` | `+$26.29` | **`+$26.29`** | `+$13.05` | `+0.00%` (`-0.15%`) | `+0.12` | `-8 (8)` | `+25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | +0 | `0` | 0 |
| `V2_BASE` | `+4.40` | `+$240.69` | `+$240.69` | **`+$0.00`** | `$115.04` | `3.01%` (`13.17%`) | `1.06` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 10 | `0` | 0 |
| `V2_HYPER1200` | `+4.88` | `+$266.98` | `+$266.98` | **`+$26.29`** | `$128.09` | `3.01%` (`13.02%`) | `1.18` | `14 (8)` | `25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | 10 | `0` | 0 |
| `DELTA_V2` | `+0.48` | `+$26.29` | `+$26.29` | **`+$26.29`** | `+$13.05` | `+0.00%` (`-0.15%`) | `+0.12` | `-8 (8)` | `+25` | `0.197%` (`0.197%` / `0.194%`) | `0.00%` | `+816.25 h` | +0 | `0` | 0 |

#### `V3_86H_FULL` — Referencia Continua Separada — NUNCA sumar a `V40`/`V41` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `-1.82` | `-$50.47` | `-$256.50` | **`+$0.00`** | `$105.89` | `8.89%` (`29.74%`) | `-0.38` | `84 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 13 | `0` | 0 |
| `V1_HYPER1200` | `-1.41` | `-$2.75` | `-$198.20` | **`+$58.31`** | `$105.93` | `8.59%` (`28.06%`) | `-0.31` | `63 (21)` | `86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | 13 | `0` | 0 |
| `DELTA_V1` | `+0.41` | `+$47.72` | `+$58.31` | **`+$58.31`** | `+$0.04` | `-0.29%` (`-1.68%`) | `+0.08` | `-21 (21)` | `+86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | +0 | `0` | 0 |
| `V2_BASE` | `-1.84` | `-$68.29` | `-$259.90` | **`+$0.00`** | `$94.70` | `9.00%` (`28.03%`) | `-0.38` | `84 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 15 | `0` | 0 |
| `V2_HYPER1200` | `-1.44` | `-$21.94` | `-$203.02` | **`+$56.88`** | `$114.22` | `8.70%` (`28.06%`) | `-0.31` | `63 (21)` | `86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | 15 | `0` | 0 |
| `DELTA_V2` | `+0.40` | `+$46.35` | `+$56.88` | **`+$56.88`** | `+$19.52` | `-0.30%` (`+0.03%`) | `+0.07` | `-21 (21)` | `+86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | +0 | `0` | 0 |

#### `V3_86H_FULL` — Referencia Continua Separada — NUNCA sumar a `V40`/`V41` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `-0.95` | `+$47.81` | `-$141.75` | **`+$0.00`** | `$132.64` | `7.43%` (`29.51%`) | `-0.25` | `84 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 12 | `0` | 0 |
| `V1_HYPER1200` | `-1.19` | `+$22.44` | `-$176.92` | **`-$35.17`** | `$121.10` | `8.47%` (`29.16%`) | `-0.28` | `63 (21)` | `86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | 12 | `0` | 0 |
| `DELTA_V1` | `-0.24` | `-$25.37` | `-$35.17` | **`-$35.17`** | `-$11.54` | `+1.04%` (`-0.35%`) | `-0.02` | `-21 (21)` | `+86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | +0 | `0` | 0 |
| `V2_BASE` | `-0.98` | `+$29.28` | `-$146.48` | **`+$0.00`** | `$119.71` | `7.43%` (`27.59%`) | `-0.26` | `84 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 14 | `0` | 0 |
| `V2_HYPER1200` | `-1.22` | `+$4.25` | `-$181.09` | **`-$34.61`** | `$126.04` | `8.52%` (`27.79%`) | `-0.28` | `63 (21)` | `86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | 14 | `0` | 0 |
| `DELTA_V2` | `-0.24` | `-$25.03` | `-$34.61` | **`-$34.61`** | `+$6.33` | `+1.09%` (`+0.21%`) | `-0.02` | `-21 (21)` | `+86` | `0.291%` (`0.291%` / `0.289%`) | `0.00%` | `+1,623.22 h` | +0 | `0` | 0 |

### 3.3 Separación Estricta `M3` y Desglose Individual `M1`, `M3`, `M4`

#### Cohorte `M3` Completamente por Separado (`COMBINED_DEDUP_86H`, Splits Disjuntos y `V3_86H_FULL`)

##### `M3` en `COMBINED_DEDUP_86H` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+8.58` | `+$140.97` | `+$129.82` | **`+$0.00`** | `$52.69` | `1.98%` (`1.70%`) | `2.13` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V1_HYPER1200` | `+8.61` | `+$141.47` | `+$130.32` | **`+$0.50`** | `$52.94` | `1.97%` (`1.70%`) | `2.14` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V1` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |
| `V2_BASE` | `+8.58` | `+$140.97` | `+$129.82` | **`+$0.00`** | `$52.69` | `1.98%` (`1.70%`) | `2.13` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V2_HYPER1200` | `+8.61` | `+$141.47` | `+$130.32` | **`+$0.50`** | `$52.94` | `1.97%` (`1.70%`) | `2.14` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V2` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |

##### `M3` en `COMBINED_DEDUP_86H` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+8.60` | `+$142.01` | `+$131.13` | **`+$0.00`** | `$53.12` | `1.98%` (`1.70%`) | `2.14` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V1_HYPER1200` | `+8.63` | `+$142.51` | `+$131.63` | **`+$0.50`** | `$53.37` | `1.98%` (`1.70%`) | `2.15` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V1` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |
| `V2_BASE` | `+8.60` | `+$142.01` | `+$131.13` | **`+$0.00`** | `$53.12` | `1.98%` (`1.70%`) | `2.14` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V2_HYPER1200` | `+8.63` | `+$142.51` | `+$131.63` | **`+$0.50`** | `$53.37` | `1.98%` (`1.70%`) | `2.15` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V2` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |

##### `M3` en `V40_38H_B1` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+9.53` | `+$56.89` | `+$56.89` | **`+$0.00`** | `$27.53` | `1.34%` (`1.70%`) | `1.66` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 3 | `0` | 0 |
| `V1_HYPER1200` | `+9.54` | `+$56.97` | `+$56.97` | **`+$0.08`** | `$27.57` | `1.34%` (`1.70%`) | `1.66` | `0 (0)` | `1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | 3 | `0` | 0 |
| `DELTA_V1` | `+0.01` | `+$0.08` | `+$0.08` | **`+$0.08`** | `+$0.04` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | +0 | `0` | 0 |
| `V2_BASE` | `+9.53` | `+$56.89` | `+$56.89` | **`+$0.00`** | `$27.53` | `1.34%` (`1.70%`) | `1.66` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 3 | `0` | 0 |
| `V2_HYPER1200` | `+9.54` | `+$56.97` | `+$56.97` | **`+$0.08`** | `$27.57` | `1.34%` (`1.70%`) | `1.66` | `0 (0)` | `1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | 3 | `0` | 0 |
| `DELTA_V2` | `+0.01` | `+$0.08` | `+$0.08` | **`+$0.08`** | `+$0.04` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | +0 | `0` | 0 |

##### `M3` en `V40_38H_B1` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+9.52` | `+$57.47` | `+$57.47` | **`+$0.00`** | `$27.81` | `1.34%` (`1.70%`) | `1.67` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 3 | `0` | 0 |
| `V1_HYPER1200` | `+9.53` | `+$57.55` | `+$57.55` | **`+$0.08`** | `$27.85` | `1.34%` (`1.70%`) | `1.67` | `0 (0)` | `1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | 3 | `0` | 0 |
| `DELTA_V1` | `+0.01` | `+$0.08` | `+$0.08` | **`+$0.08`** | `+$0.04` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | +0 | `0` | 0 |
| `V2_BASE` | `+9.52` | `+$57.47` | `+$57.47` | **`+$0.00`** | `$27.81` | `1.34%` (`1.70%`) | `1.67` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 3 | `0` | 0 |
| `V2_HYPER1200` | `+9.53` | `+$57.55` | `+$57.55` | **`+$0.08`** | `$27.85` | `1.34%` (`1.70%`) | `1.67` | `0 (0)` | `1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | 3 | `0` | 0 |
| `DELTA_V2` | `+0.01` | `+$0.08` | `+$0.08` | **`+$0.08`** | `+$0.04` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+1` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+15.20 h` | +0 | `0` | 0 |

##### `M3` en `V41_28H` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+5.62` | `+$31.11` | `+$19.97` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.79` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V1_HYPER1200` | `+5.62` | `+$31.11` | `+$19.97` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.79` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `DELTA_V1` | `+0.00` | `+$0.00` | `+$0.00` | **`+$0.00`** | `+$0.00` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | +0 | `0` | 0 |
| `V2_BASE` | `+5.62` | `+$31.11` | `+$19.97` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.79` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V2_HYPER1200` | `+5.62` | `+$31.11` | `+$19.97` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.79` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `DELTA_V2` | `+0.00` | `+$0.00` | `+$0.00` | **`+$0.00`** | `+$0.00` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | +0 | `0` | 0 |

##### `M3` en `V41_28H` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+5.70` | `+$31.24` | `+$20.37` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.80` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V1_HYPER1200` | `+5.70` | `+$31.24` | `+$20.37` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.80` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `DELTA_V1` | `+0.00` | `+$0.00` | `+$0.00` | **`+$0.00`** | `+$0.00` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | +0 | `0` | 0 |
| `V2_BASE` | `+5.70` | `+$31.24` | `+$20.37` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.80` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `V2_HYPER1200` | `+5.70` | `+$31.24` | `+$20.37` | **`+$0.00`** | `$0.00` | `0.77%` (`0.97%`) | `0.80` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 0 | `0` | 0 |
| `DELTA_V2` | `+0.00` | `+$0.00` | `+$0.00` | **`+$0.00`** | `+$0.00` | `+0.00%` (`+0.00%`) | `+0.00` | `+0 (0)` | `+0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | +0 | `0` | 0 |

##### `M3` en `V3_ONLY` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+9.45` | `+$52.96` | `+$52.96` | **`+$0.00`** | `$25.15` | `1.01%` (`1.05%`) | `1.39` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+9.53` | `+$53.38` | `+$53.38` | **`+$0.42`** | `$25.36` | `1.00%` (`1.04%`) | `1.41` | `0 (0)` | `3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.08` | `+$0.42` | `+$0.42` | **`+$0.42`** | `+$0.21` | `+0.00%` (`-0.01%`) | `+0.02` | `+0 (0)` | `+3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | +0 | `0` | 0 |
| `V2_BASE` | `+9.45` | `+$52.96` | `+$52.96` | **`+$0.00`** | `$25.15` | `1.01%` (`1.05%`) | `1.39` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+9.53` | `+$53.38` | `+$53.38` | **`+$0.42`** | `$25.36` | `1.00%` (`1.04%`) | `1.41` | `0 (0)` | `3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.08` | `+$0.42` | `+$0.42` | **`+$0.42`** | `+$0.21` | `+0.00%` (`-0.01%`) | `+0.02` | `+0 (0)` | `+3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | +0 | `0` | 0 |

##### `M3` en `V3_ONLY` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+9.45` | `+$53.29` | `+$53.29` | **`+$0.00`** | `$25.31` | `1.01%` (`1.05%`) | `1.40` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+9.53` | `+$53.71` | `+$53.71` | **`+$0.42`** | `$25.52` | `1.01%` (`1.05%`) | `1.41` | `0 (0)` | `3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.08` | `+$0.42` | `+$0.42` | **`+$0.42`** | `+$0.21` | `+0.00%` (`-0.01%`) | `+0.02` | `+0 (0)` | `+3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | +0 | `0` | 0 |
| `V2_BASE` | `+9.45` | `+$53.29` | `+$53.29` | **`+$0.00`** | `$25.31` | `1.01%` (`1.05%`) | `1.40` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+9.53` | `+$53.71` | `+$53.71` | **`+$0.42`** | `$25.52` | `1.01%` (`1.05%`) | `1.41` | `0 (0)` | `3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.08` | `+$0.42` | `+$0.42` | **`+$0.42`** | `+$0.21` | `+0.00%` (`-0.01%`) | `+0.02` | `+0 (0)` | `+3` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+255.75 h` | +0 | `0` | 0 |

##### `M3` en `V3_86H_FULL` (Ref. Sep.) (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+5.90` | `+$147.26` | `+$100.65` | **`+$0.00`** | `$43.84` | `1.77%` (`2.60%`) | `1.51` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+5.99` | `+$148.83` | `+$102.22` | **`+$1.57`** | `$44.01` | `1.77%` (`2.60%`) | `1.54` | `0 (0)` | `6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.09` | `+$1.57` | `+$1.57` | **`+$1.57`** | `+$0.17` | `+0.00%` (`+0.00%`) | `+0.02` | `+0 (0)` | `+6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | +0 | `0` | 0 |
| `V2_BASE` | `+5.82` | `+$146.04` | `+$99.44` | **`+$0.00`** | `$42.61` | `1.77%` (`2.60%`) | `1.49` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+6.02` | `+$149.36` | `+$102.76` | **`+$3.32`** | `$44.17` | `1.77%` (`2.59%`) | `1.54` | `0 (0)` | `6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.19` | `+$3.32` | `+$3.32` | **`+$3.32`** | `+$1.56` | `+0.00%` (`-0.01%`) | `+0.05` | `+0 (0)` | `+6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | +0 | `0` | 0 |

##### `M3` en `V3_86H_FULL` (Ref. Sep.) (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+5.91` | `+$150.04` | `+$102.40` | **`+$0.00`** | `$44.73` | `1.80%` (`2.64%`) | `1.51` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+5.97` | `+$151.01` | `+$103.36` | **`+$0.96`** | `$44.63` | `1.80%` (`2.65%`) | `1.52` | `0 (0)` | `6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.06` | `+$0.97` | `+$0.96` | **`+$0.96`** | `-$0.10` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | +0 | `0` | 0 |
| `V2_BASE` | `+5.81` | `+$148.18` | `+$100.55` | **`+$0.00`** | `$43.19` | `1.81%` (`2.65%`) | `1.48` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+6.00` | `+$151.57` | `+$103.91` | **`+$3.37`** | `$44.77` | `1.80%` (`2.65%`) | `1.53` | `0 (0)` | `6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.19` | `+$3.39` | `+$3.37` | **`+$3.37`** | `+$1.58` | `+0.00%` (`+0.00%`) | `+0.05` | `+0 (0)` | `+6` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+438.25 h` | +0 | `0` | 0 |

#### Desglose Individual por Motor (`M1`, `M3`, `M4`) en `COMBINED_DEDUP_86H`

##### Motor `M1` — `COMBINED_DEDUP_86H` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+1.70` | `+$479.05` | `+$113.45` | **`+$0.00`** | `$75.28` | `8.45%` (`13.90%`) | `0.52` | `27 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+1.95` | `+$485.87` | `+$130.17` | **`+$16.72`** | `$79.26` | `8.35%` (`13.87%`) | `0.58` | `17 (10)` | `30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.25` | `+$6.81` | `+$16.72` | **`+$16.72`** | `+$3.97` | `-0.10%` (`-0.04%`) | `+0.07` | `-10 (10)` | `+30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | +0 | `0` | 0 |
| `V2_BASE` | `+1.70` | `+$479.05` | `+$113.45` | **`+$0.00`** | `$75.28` | `8.45%` (`13.90%`) | `0.52` | `27 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+1.95` | `+$485.87` | `+$130.17` | **`+$16.72`** | `$79.26` | `8.35%` (`13.87%`) | `0.58` | `17 (10)` | `30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.25` | `+$6.81` | `+$16.72` | **`+$16.72`** | `+$3.97` | `-0.10%` (`-0.04%`) | `+0.07` | `-10 (10)` | `+30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | +0 | `0` | 0 |

##### Motor `M1` — `COMBINED_DEDUP_86H` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+1.74` | `+$499.92` | `+$121.51` | **`+$0.00`** | `$78.66` | `8.65%` (`14.38%`) | `0.54` | `27 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+1.99` | `+$507.07` | `+$138.86` | **`+$17.35`** | `$82.80` | `8.55%` (`14.35%`) | `0.60` | `17 (10)` | `30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.25` | `+$7.15` | `+$17.35` | **`+$17.35`** | `+$4.14` | `-0.10%` (`-0.03%`) | `+0.07` | `-10 (10)` | `+30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | +0 | `0` | 0 |
| `V2_BASE` | `+1.74` | `+$499.92` | `+$121.51` | **`+$0.00`** | `$78.66` | `8.65%` (`14.38%`) | `0.54` | `27 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+1.99` | `+$507.07` | `+$138.86` | **`+$17.35`** | `$82.80` | `8.55%` (`14.35%`) | `0.60` | `17 (10)` | `30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.25` | `+$7.15` | `+$17.35` | **`+$17.35`** | `+$4.14` | `-0.10%` (`-0.03%`) | `+0.07` | `-10 (10)` | `+30` | `0.194%` (`0.194%` / `0.193%`) | `0.00%` | `+413.88 h` | +0 | `0` | 0 |

##### Motor `M3` — `COMBINED_DEDUP_86H` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+8.58` | `+$140.97` | `+$129.82` | **`+$0.00`** | `$52.69` | `1.98%` (`1.70%`) | `2.13` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V1_HYPER1200` | `+8.61` | `+$141.47` | `+$130.32` | **`+$0.50`** | `$52.94` | `1.97%` (`1.70%`) | `2.14` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V1` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |
| `V2_BASE` | `+8.58` | `+$140.97` | `+$129.82` | **`+$0.00`** | `$52.69` | `1.98%` (`1.70%`) | `2.13` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V2_HYPER1200` | `+8.61` | `+$141.47` | `+$130.32` | **`+$0.50`** | `$52.94` | `1.97%` (`1.70%`) | `2.14` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V2` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |

##### Motor `M3` — `COMBINED_DEDUP_86H` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+8.60` | `+$142.01` | `+$131.13` | **`+$0.00`** | `$53.12` | `1.98%` (`1.70%`) | `2.14` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V1_HYPER1200` | `+8.63` | `+$142.51` | `+$131.63` | **`+$0.50`** | `$53.37` | `1.98%` (`1.70%`) | `2.15` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V1` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |
| `V2_BASE` | `+8.60` | `+$142.01` | `+$131.13` | **`+$0.00`** | `$53.12` | `1.98%` (`1.70%`) | `2.14` | `0 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 8 | `0` | 0 |
| `V2_HYPER1200` | `+8.63` | `+$142.51` | `+$131.63` | **`+$0.50`** | `$53.37` | `1.98%` (`1.70%`) | `2.15` | `0 (0)` | `4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | 8 | `0` | 0 |
| `DELTA_V2` | `+0.03` | `+$0.50` | `+$0.50` | **`+$0.50`** | `+$0.25` | `+0.00%` (`+0.00%`) | `+0.01` | `+0 (0)` | `+4` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+270.95 h` | +0 | `0` | 0 |

##### Motor `M4` — `COMBINED_DEDUP_86H` (`Fixed-Clip`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+2.27` | `+$362.54` | `+$138.14` | **`+$0.00`** | `$35.66` | `5.14%` (`16.11%`) | `1.02` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+3.08` | `+$407.52` | `+$187.28` | **`+$49.14`** | `$44.40` | `4.57%` (`16.11%`) | `1.48` | `13 (9)` | `22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.81` | `+$44.99` | `+$49.14` | **`+$49.14`** | `+$8.74` | `-0.57%` (`+0.00%`) | `+0.46` | `-9 (9)` | `+22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | +0 | `0` | 0 |
| `V2_BASE` | `+2.27` | `+$362.54` | `+$138.14` | **`+$0.00`** | `$35.66` | `5.14%` (`16.11%`) | `1.02` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+3.08` | `+$407.52` | `+$187.28` | **`+$49.14`** | `$44.40` | `4.57%` (`16.11%`) | `1.48` | `13 (9)` | `22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.81` | `+$44.99` | `+$49.14` | **`+$49.14`** | `+$8.74` | `-0.57%` (`+0.00%`) | `+0.46` | `-9 (9)` | `+22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | +0 | `0` | 0 |

##### Motor `M4` — `COMBINED_DEDUP_86H` (`Compounded NET_50_50`)

| Modelo / Delta | `EV (bp/clip)` | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `MaxDD% (worst%)` | `Calmar` | `Liqs (Evitadas)` | `Stubs_Pruned` | `TP_Sac%` (`non-BE / emp / incl-BE`) | `M3_Sac%` | `SlotH_Freed` | `CycleFlushes` | `max\|drift\|_e8` | `Deadlocks` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `V1_BASE` | `+2.27` | `+$372.85` | `+$141.98` | **`+$0.00`** | `$36.39` | `5.23%` (`16.33%`) | `1.03` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V1_HYPER1200` | `+3.07` | `+$419.36` | `+$192.44` | **`+$50.46`** | `$45.29` | `4.65%` (`16.33%`) | `1.50` | `13 (9)` | `22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | 5 | `0` | 0 |
| `DELTA_V1` | `+0.80` | `+$46.52` | `+$50.46` | **`+$50.46`** | `+$8.90` | `-0.59%` (`+0.00%`) | `+0.47` | `-9 (9)` | `+22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | +0 | `0` | 0 |
| `V2_BASE` | `+2.27` | `+$372.85` | `+$141.98` | **`+$0.00`** | `$36.39` | `5.23%` (`16.33%`) | `1.03` | `22 (0)` | `0` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+0.00 h` | 5 | `0` | 0 |
| `V2_HYPER1200` | `+3.07` | `+$419.36` | `+$192.44` | **`+$50.46`** | `$45.29` | `4.65%` (`16.33%`) | `1.50` | `13 (9)` | `22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | 5 | `0` | 0 |
| `DELTA_V2` | `+0.80` | `+$46.52` | `+$50.46` | **`+$50.46`** | `+$8.90` | `-0.59%` (`+0.00%`) | `+0.47` | `-9 (9)` | `+22` | `0.000%` (`0.000%` / `0.000%`) | `0.00%` | `+573.52 h` | +0 | `0` | 0 |

### 3.4 Comparativa Explícita `SIM_COST_EVAL` vs `RUST_EXACT_UPNL` (+ `ROUNDTRIP_FUND_COST`)

| Definición de Costo | Modelo | Corte | Vista | `Stubs` | `Liqs Av` | `Real$` | `MTM$` | `ΔMTM$` | `TP_Sac%` | `Δ vs SIM_COST_EVAL` | Observación |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `SIM_COST_EVAL` | `V1_HYPER1200` | `COMBINED_DEDUP_86H` | `fixed_clip` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | sac_nbe=7 / sac_all=11 |
| `SIM_COST_EVAL` | `V2_HYPER1200` | `COMBINED_DEDUP_86H` | `fixed_clip` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | sac_nbe=7 / sac_all=11 |
| `RUST_EXACT_UPNL` | `V1_HYPER1200` | `COMBINED_DEDUP_86H` | `fixed_clip` | 55 | 18 | `+$1,031.22` | `+$444.14` | `+$62.73` | `0.065%` | `-$3.64` | sac_nbe=7 / sac_all=11 |
| `RUST_EXACT_UPNL` | `V2_HYPER1200` | `COMBINED_DEDUP_86H` | `fixed_clip` | 55 | 18 | `+$1,031.22` | `+$444.14` | `+$62.73` | `0.065%` | `-$3.64` | sac_nbe=7 / sac_all=11 |
| `ROUNDTRIP_FUND_COST` | `V1_HYPER1200` | `COMBINED_DEDUP_86H` | `fixed_clip` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | sac_nbe=7 / sac_all=11 |
| `ROUNDTRIP_FUND_COST` | `V2_HYPER1200` | `COMBINED_DEDUP_86H` | `fixed_clip` | 56 | 19 | `+$1,034.86` | `+$447.78` | `+$66.36` | `0.065%` | `+$0.00` | sac_nbe=7 / sac_all=11 |

### 3.5 Desglose por Tier (`V41_28H` 4 Tiers, `V40_38H_B1` 3 Tiers, `V3_ONLY` & `V3_86H_FULL` 5 Tiers)

| Corte | Tier | Vista | Modelo / Delta | `Real$` | `MTM$` | `ΔMTM$` | `Vault$` | `Liqs (Av)` | `Stubs` | `TP_Sac%` | `Flushes` | `drift_e8` |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `V41_28H` | `Tier100` | `fixed_clip` | `V1_BASE` | `-$1.24` | `-$18.83` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `fixed_clip` | `V1_HYPER1200` | `-$1.17` | `-$18.76` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `fixed_clip` | `DELTA_V1` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `fixed_clip` | `V2_BASE` | `-$1.24` | `-$18.83` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `fixed_clip` | `V2_HYPER1200` | `-$1.17` | `-$18.76` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `fixed_clip` | `DELTA_V2` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `fixed_clip` | `V1_BASE` | `+$47.49` | `-$59.39` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `fixed_clip` | `V1_HYPER1200` | `+$47.88` | `-$55.17` | **`+$4.22`** | `$0.00` | `2 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `fixed_clip` | `DELTA_V1` | `+$0.39` | `+$4.22` | **`+$4.22`** | `$0.00` | `-1 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `fixed_clip` | `V2_BASE` | `+$47.49` | `-$59.39` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `fixed_clip` | `V2_HYPER1200` | `+$47.88` | `-$55.17` | **`+$4.22`** | `$0.00` | `2 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `fixed_clip` | `DELTA_V2` | `+$0.39` | `+$4.22` | **`+$4.22`** | `$0.00` | `-1 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `fixed_clip` | `V1_BASE` | `-$5.12` | `-$35.93` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `fixed_clip` | `V1_HYPER1200` | `-$5.05` | `-$35.86` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `fixed_clip` | `DELTA_V1` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `fixed_clip` | `V2_BASE` | `-$5.12` | `-$35.93` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `fixed_clip` | `V2_HYPER1200` | `-$5.05` | `-$35.86` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `fixed_clip` | `DELTA_V2` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `fixed_clip` | `V1_BASE` | `+$113.35` | `-$76.08` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `fixed_clip` | `V1_HYPER1200` | `+$128.97` | `-$55.11` | **`+$20.97`** | `$0.00` | `1 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `fixed_clip` | `DELTA_V1` | `+$15.61` | `+$20.97` | **`+$20.97`** | `$0.00` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `fixed_clip` | `V2_BASE` | `+$113.35` | `-$76.08` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `fixed_clip` | `V2_HYPER1200` | `+$128.97` | `-$55.11` | **`+$20.97`** | `$0.00` | `1 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `fixed_clip` | `DELTA_V2` | `+$15.61` | `+$20.97` | **`+$20.97`** | `$0.00` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `compounded` | `V1_BASE` | `-$1.67` | `-$19.44` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `compounded` | `V1_HYPER1200` | `-$1.60` | `-$19.37` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `compounded` | `DELTA_V1` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `compounded` | `V2_BASE` | `-$1.67` | `-$19.44` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `compounded` | `V2_HYPER1200` | `-$1.60` | `-$19.37` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier100` | `compounded` | `DELTA_V2` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `compounded` | `V1_BASE` | `+$46.33` | `-$61.32` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `compounded` | `V1_HYPER1200` | `+$46.76` | `-$57.12` | **`+$4.20`** | `$0.00` | `2 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `compounded` | `DELTA_V1` | `+$0.44` | `+$4.20` | **`+$4.20`** | `$0.00` | `-1 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `compounded` | `V2_BASE` | `+$46.33` | `-$61.32` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `compounded` | `V2_HYPER1200` | `+$46.76` | `-$57.12` | **`+$4.20`** | `$0.00` | `2 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier1000` | `compounded` | `DELTA_V2` | `+$0.44` | `+$4.20` | **`+$4.20`** | `$0.00` | `-1 (1)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `compounded` | `V1_BASE` | `-$5.93` | `-$36.89` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `compounded` | `V1_HYPER1200` | `-$5.86` | `-$36.82` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `compounded` | `DELTA_V1` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `compounded` | `V2_BASE` | `-$5.93` | `-$36.89` | **`+$0.00`** | `$0.00` | `5 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `compounded` | `V2_HYPER1200` | `-$5.86` | `-$36.82` | **`+$0.07`** | `$0.00` | `3 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier200` | `compounded` | `DELTA_V2` | `+$0.07` | `+$0.07` | **`+$0.07`** | `$0.00` | `-2 (2)` | 2 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `compounded` | `V1_BASE` | `+$113.27` | `-$78.27` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `compounded` | `V1_HYPER1200` | `+$129.54` | `-$56.62` | **`+$21.65`** | `$0.00` | `1 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `compounded` | `DELTA_V1` | `+$16.27` | `+$21.65` | **`+$21.65`** | `$0.00` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `compounded` | `V2_BASE` | `+$113.27` | `-$78.27` | **`+$0.00`** | `$0.00` | `3 (0)` | 0 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `compounded` | `V2_HYPER1200` | `+$129.54` | `-$56.62` | **`+$21.65`** | `$0.00` | `1 (2)` | 4 | `0.000%` | 0 | `0` |
| `V41_28H` | `Tier2000` | `compounded` | `DELTA_V2` | `+$16.27` | `+$21.65` | **`+$21.65`** | `$0.00` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Control2000` | `fixed_clip` | `V1_BASE` | `+$421.83` | `+$242.35` | **`+$0.00`** | `$21.50` | `3 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `fixed_clip` | `V1_HYPER1200` | `+$432.93` | `+$255.39` | **`+$13.05`** | `$21.50` | `0 (3)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `fixed_clip` | `DELTA_V1` | `+$11.10` | `+$13.05` | **`+$13.05`** | `$0.00` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Control2000` | `fixed_clip` | `V2_BASE` | `+$421.83` | `+$242.35` | **`+$0.00`** | `$21.50` | `3 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `fixed_clip` | `V2_HYPER1200` | `+$432.93` | `+$255.39` | **`+$13.05`** | `$21.50` | `0 (3)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `fixed_clip` | `DELTA_V2` | `+$11.10` | `+$13.05` | **`+$13.05`** | `$0.00` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Micro64` | `fixed_clip` | `V1_BASE` | `+$10.73` | `+$2.19` | **`+$0.00`** | `$0.62` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `fixed_clip` | `V1_HYPER1200` | `+$10.71` | `+$2.26` | **`+$0.07`** | `$0.62` | `4 (0)` | 2 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `fixed_clip` | `DELTA_V1` | `-$0.02` | `+$0.07` | **`+$0.07`** | `$0.00` | `0 (0)` | 2 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Micro64` | `fixed_clip` | `V2_BASE` | `+$10.73` | `+$2.19` | **`+$0.00`** | `$0.62` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `fixed_clip` | `V2_HYPER1200` | `+$10.71` | `+$2.26` | **`+$0.07`** | `$0.62` | `4 (0)` | 2 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `fixed_clip` | `DELTA_V2` | `-$0.02` | `+$0.07` | **`+$0.07`** | `$0.00` | `0 (0)` | 2 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Tier500` | `fixed_clip` | `V1_BASE` | `+$110.35` | `+$41.95` | **`+$0.00`** | `$5.41` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `fixed_clip` | `V1_HYPER1200` | `+$109.42` | `+$43.86` | **`+$1.91`** | `$5.45` | `3 (1)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `fixed_clip` | `DELTA_V1` | `-$0.93` | `+$1.91` | **`+$1.91`** | `$0.04` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Tier500` | `fixed_clip` | `V2_BASE` | `+$110.35` | `+$41.95` | **`+$0.00`** | `$5.41` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `fixed_clip` | `V2_HYPER1200` | `+$109.42` | `+$43.86` | **`+$1.91`** | `$5.45` | `3 (1)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `fixed_clip` | `DELTA_V2` | `-$0.93` | `+$1.91` | **`+$1.91`** | `$0.04` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Control2000` | `compounded` | `V1_BASE` | `+$441.63` | `+$251.30` | **`+$0.00`** | `$21.72` | `3 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `compounded` | `V1_HYPER1200` | `+$453.27` | `+$264.73` | **`+$13.43`** | `$21.72` | `0 (3)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `compounded` | `DELTA_V1` | `+$11.64` | `+$13.43` | **`+$13.43`** | `$0.00` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Control2000` | `compounded` | `V2_BASE` | `+$441.63` | `+$251.30` | **`+$0.00`** | `$21.72` | `3 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `compounded` | `V2_HYPER1200` | `+$453.27` | `+$264.73` | **`+$13.43`** | `$21.72` | `0 (3)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Control2000` | `compounded` | `DELTA_V2` | `+$11.64` | `+$13.43` | **`+$13.43`** | `$0.00` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Micro64` | `compounded` | `V1_BASE` | `+$11.10` | `+$2.07` | **`+$0.00`** | `$0.63` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `compounded` | `V1_HYPER1200` | `+$11.08` | `+$2.15` | **`+$0.08`** | `$0.63` | `4 (0)` | 2 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `compounded` | `DELTA_V1` | `-$0.02` | `+$0.08` | **`+$0.08`** | `$0.00` | `0 (0)` | 2 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Micro64` | `compounded` | `V2_BASE` | `+$11.10` | `+$2.07` | **`+$0.00`** | `$0.63` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `compounded` | `V2_HYPER1200` | `+$11.08` | `+$2.15` | **`+$0.08`** | `$0.63` | `4 (0)` | 2 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Micro64` | `compounded` | `DELTA_V2` | `-$0.02` | `+$0.08` | **`+$0.08`** | `$0.00` | `0 (0)` | 2 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Tier500` | `compounded` | `V1_BASE` | `+$116.07` | `+$43.18` | **`+$0.00`** | `$5.46` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `compounded` | `V1_HYPER1200` | `+$115.05` | `+$45.29` | **`+$2.11`** | `$5.50` | `3 (1)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `compounded` | `DELTA_V1` | `-$1.02` | `+$2.11` | **`+$2.11`** | `$0.04` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V40_38H_B1` | `Tier500` | `compounded` | `V2_BASE` | `+$116.07` | `+$43.18` | **`+$0.00`** | `$5.46` | `4 (0)` | 0 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `compounded` | `V2_HYPER1200` | `+$115.05` | `+$45.29` | **`+$2.11`** | `$5.50` | `3 (1)` | 8 | `0.000%` | 1 | `0` |
| `V40_38H_B1` | `Tier500` | `compounded` | `DELTA_V2` | `-$1.02` | `+$2.11` | **`+$2.11`** | `$0.04` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Control2000` | `fixed_clip` | `V1_BASE` | `+$154.81` | `+$154.81` | **`+$0.00`** | `$74.60` | `5 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `fixed_clip` | `V1_HYPER1200` | `+$167.01` | `+$167.01` | **`+$12.20`** | `$80.70` | `2 (3)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `fixed_clip` | `DELTA_V1` | `+$12.20` | `+$12.20` | **`+$12.20`** | `$6.10` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Control2000` | `fixed_clip` | `V2_BASE` | `+$154.81` | `+$154.81` | **`+$0.00`** | `$74.60` | `5 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `fixed_clip` | `V2_HYPER1200` | `+$167.01` | `+$167.01` | **`+$12.20`** | `$80.70` | `2 (3)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `fixed_clip` | `DELTA_V2` | `+$12.20` | `+$12.20` | **`+$12.20`** | `$6.10` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Micro64` | `fixed_clip` | `V1_BASE` | `+$8.58` | `+$8.58` | **`+$0.00`** | `$4.27` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `fixed_clip` | `V1_HYPER1200` | `+$8.58` | `+$8.58` | **`+$0.00`** | `$4.27` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `fixed_clip` | `DELTA_V1` | `+$0.00` | `+$0.00` | **`+$0.00`** | `$0.00` | `0 (0)` | 0 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Micro64` | `fixed_clip` | `V2_BASE` | `+$8.58` | `+$8.58` | **`+$0.00`** | `$4.27` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `fixed_clip` | `V2_HYPER1200` | `+$8.58` | `+$8.58` | **`+$0.00`** | `$4.27` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `fixed_clip` | `DELTA_V2` | `+$0.00` | `+$0.00` | **`+$0.00`** | `$0.00` | `0 (0)` | 0 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier1000` | `fixed_clip` | `V1_BASE` | `+$56.99` | `+$56.99` | **`+$0.00`** | `$26.72` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `fixed_clip` | `V1_HYPER1200` | `+$62.58` | `+$62.58` | **`+$5.59`** | `$29.51` | `2 (2)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `fixed_clip` | `DELTA_V1` | `+$5.59` | `+$5.59` | **`+$5.59`** | `$2.79` | `-2 (2)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier1000` | `fixed_clip` | `V2_BASE` | `+$56.99` | `+$56.99` | **`+$0.00`** | `$26.72` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `fixed_clip` | `V2_HYPER1200` | `+$62.58` | `+$62.58` | **`+$5.59`** | `$29.51` | `2 (2)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `fixed_clip` | `DELTA_V2` | `+$5.59` | `+$5.59` | **`+$5.59`** | `$2.79` | `-2 (2)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier200` | `fixed_clip` | `V1_BASE` | `+$5.73` | `+$5.73` | **`+$0.00`** | `$3.39` | `6 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `fixed_clip` | `V1_HYPER1200` | `+$7.13` | `+$7.13` | **`+$1.40`** | `$4.01` | `5 (1)` | 5 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `fixed_clip` | `DELTA_V1` | `+$1.40` | `+$1.40` | **`+$1.40`** | `$0.62` | `-1 (1)` | 5 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier200` | `fixed_clip` | `V2_BASE` | `+$5.73` | `+$5.73` | **`+$0.00`** | `$3.39` | `6 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `fixed_clip` | `V2_HYPER1200` | `+$7.13` | `+$7.13` | **`+$1.40`** | `$4.01` | `5 (1)` | 5 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `fixed_clip` | `DELTA_V2` | `+$1.40` | `+$1.40` | **`+$1.40`** | `$0.62` | `-1 (1)` | 5 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier500` | `fixed_clip` | `V1_BASE` | `+$59.04` | `+$59.04` | **`+$0.00`** | `$27.12` | `3 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `fixed_clip` | `V1_HYPER1200` | `+$65.85` | `+$65.85` | **`+$6.81`** | `$30.53` | `1 (2)` | 7 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `fixed_clip` | `DELTA_V1` | `+$6.81` | `+$6.81` | **`+$6.81`** | `$3.41` | `-2 (2)` | 7 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier500` | `fixed_clip` | `V2_BASE` | `+$59.04` | `+$59.04` | **`+$0.00`** | `$27.12` | `3 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `fixed_clip` | `V2_HYPER1200` | `+$65.85` | `+$65.85` | **`+$6.81`** | `$30.53` | `1 (2)` | 7 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `fixed_clip` | `DELTA_V2` | `+$6.81` | `+$6.81` | **`+$6.81`** | `$3.41` | `-2 (2)` | 7 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Control2000` | `compounded` | `V1_BASE` | `+$158.82` | `+$158.82` | **`+$0.00`** | `$76.57` | `5 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `compounded` | `V1_HYPER1200` | `+$171.48` | `+$171.48` | **`+$12.67`** | `$82.90` | `2 (3)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `compounded` | `DELTA_V1` | `+$12.67` | `+$12.67` | **`+$12.67`** | `$6.33` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Control2000` | `compounded` | `V2_BASE` | `+$158.82` | `+$158.82` | **`+$0.00`** | `$76.57` | `5 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `compounded` | `V2_HYPER1200` | `+$171.48` | `+$171.48` | **`+$12.67`** | `$82.90` | `2 (3)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Control2000` | `compounded` | `DELTA_V2` | `+$12.67` | `+$12.67` | **`+$12.67`** | `$6.33` | `-3 (3)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Micro64` | `compounded` | `V1_BASE` | `+$8.85` | `+$8.85` | **`+$0.00`** | `$4.40` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `compounded` | `V1_HYPER1200` | `+$8.85` | `+$8.85` | **`+$0.00`** | `$4.40` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `compounded` | `DELTA_V1` | `+$0.00` | `+$0.00` | **`+$0.00`** | `$0.00` | `0 (0)` | 0 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Micro64` | `compounded` | `V2_BASE` | `+$8.85` | `+$8.85` | **`+$0.00`** | `$4.40` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `compounded` | `V2_HYPER1200` | `+$8.85` | `+$8.85` | **`+$0.00`** | `$4.40` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Micro64` | `compounded` | `DELTA_V2` | `+$0.00` | `+$0.00` | **`+$0.00`** | `$0.00` | `0 (0)` | 0 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier1000` | `compounded` | `V1_BASE` | `+$58.78` | `+$58.78` | **`+$0.00`** | `$27.60` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `compounded` | `V1_HYPER1200` | `+$64.44` | `+$64.44` | **`+$5.66`** | `$30.43` | `2 (2)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `compounded` | `DELTA_V1` | `+$5.66` | `+$5.66` | **`+$5.66`** | `$2.83` | `-2 (2)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier1000` | `compounded` | `V2_BASE` | `+$58.78` | `+$58.78` | **`+$0.00`** | `$27.60` | `4 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `compounded` | `V2_HYPER1200` | `+$64.44` | `+$64.44` | **`+$5.66`** | `$30.43` | `2 (2)` | 8 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier1000` | `compounded` | `DELTA_V2` | `+$5.66` | `+$5.66` | **`+$5.66`** | `$2.83` | `-2 (2)` | 8 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier200` | `compounded` | `V1_BASE` | `+$5.57` | `+$5.57` | **`+$0.00`** | `$3.25` | `6 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `compounded` | `V1_HYPER1200` | `+$7.01` | `+$7.01` | **`+$1.44`** | `$3.90` | `5 (1)` | 5 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `compounded` | `DELTA_V1` | `+$1.44` | `+$1.44` | **`+$1.44`** | `$0.64` | `-1 (1)` | 5 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier200` | `compounded` | `V2_BASE` | `+$5.57` | `+$5.57` | **`+$0.00`** | `$3.25` | `6 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `compounded` | `V2_HYPER1200` | `+$7.01` | `+$7.01` | **`+$1.44`** | `$3.90` | `5 (1)` | 5 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier200` | `compounded` | `DELTA_V2` | `+$1.44` | `+$1.44` | **`+$1.44`** | `$0.64` | `-1 (1)` | 5 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier500` | `compounded` | `V1_BASE` | `+$61.97` | `+$61.97` | **`+$0.00`** | `$28.53` | `3 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `compounded` | `V1_HYPER1200` | `+$68.90` | `+$68.90` | **`+$6.93`** | `$31.99` | `1 (2)` | 7 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `compounded` | `DELTA_V1` | `+$6.93` | `+$6.93` | **`+$6.93`** | `$3.46` | `-2 (2)` | 7 | `0.000%` | 0 | `0` |
| `V3_ONLY` | `Tier500` | `compounded` | `V2_BASE` | `+$61.97` | `+$61.97` | **`+$0.00`** | `$28.53` | `3 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `compounded` | `V2_HYPER1200` | `+$68.90` | `+$68.90` | **`+$6.93`** | `$31.99` | `1 (2)` | 7 | `0.000%` | 3 | `0` |
| `V3_ONLY` | `Tier500` | `compounded` | `DELTA_V2` | `+$6.93` | `+$6.93` | **`+$6.93`** | `$3.46` | `-2 (2)` | 7 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Control2000` | `fixed_clip` | `V1_BASE` | `+$160.14` | `+$75.16` | **`+$0.00`** | `$92.21` | `15 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `fixed_clip` | `V1_HYPER1200` | `+$189.05` | `+$109.97` | **`+$34.81`** | `$91.69` | `9 (6)` | 30 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `fixed_clip` | `DELTA_V1` | `+$28.91` | `+$34.81` | **`+$34.81`** | `-$0.52` | `-6 (6)` | 30 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Control2000` | `fixed_clip` | `V2_BASE` | `+$150.79` | `+$65.81` | **`+$0.00`** | `$84.53` | `15 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `fixed_clip` | `V2_HYPER1200` | `+$183.22` | `+$104.14` | **`+$38.33`** | `$84.38` | `9 (6)` | 30 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `fixed_clip` | `DELTA_V2` | `+$32.43` | `+$38.33` | **`+$38.33`** | `-$0.14` | `-6 (6)` | 30 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Micro64` | `fixed_clip` | `V1_BASE` | `+$0.25` | `-$7.46` | **`+$0.00`** | `$0.91` | `17 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Micro64` | `fixed_clip` | `V1_HYPER1200` | `+$0.29` | `-$7.37` | **`+$0.09`** | `$0.92` | `15 (2)` | 4 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Micro64` | `fixed_clip` | `DELTA_V1` | `+$0.04` | `+$0.09` | **`+$0.09`** | `$0.02` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Micro64` | `fixed_clip` | `V2_BASE` | `-$2.67` | `-$6.24` | **`+$0.00`** | `$1.36` | `17 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Micro64` | `fixed_clip` | `V2_HYPER1200` | `-$2.58` | `-$6.14` | **`+$0.10`** | `$1.38` | `15 (2)` | 4 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Micro64` | `fixed_clip` | `DELTA_V2` | `+$0.10` | `+$0.10` | **`+$0.10`** | `$0.02` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier1000` | `fixed_clip` | `V1_BASE` | `+$28.90` | `-$59.86` | **`+$0.00`** | `$44.94` | `16 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `fixed_clip` | `V1_HYPER1200` | `+$30.40` | `-$52.82` | **`+$7.03`** | `$45.90` | `10 (6)` | 26 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `fixed_clip` | `DELTA_V1` | `+$1.50` | `+$7.03` | **`+$7.03`** | `$0.95` | `-6 (6)` | 26 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier1000` | `fixed_clip` | `V2_BASE` | `+$25.38` | `-$63.37` | **`+$0.00`** | `$41.55` | `16 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `fixed_clip` | `V2_HYPER1200` | `+$28.03` | `-$55.19` | **`+$8.18`** | `$61.02` | `10 (6)` | 26 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `fixed_clip` | `DELTA_V2` | `+$2.64` | `+$8.18` | **`+$8.18`** | `$19.47` | `-6 (6)` | 26 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier200` | `fixed_clip` | `V1_BASE` | `-$16.38` | `-$45.45` | **`+$0.00`** | `$5.42` | `18 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Tier200` | `fixed_clip` | `V1_HYPER1200` | `-$7.23` | `-$36.29` | **`+$9.16`** | `$5.42` | `17 (1)` | 8 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Tier200` | `fixed_clip` | `DELTA_V1` | `+$9.16` | `+$9.16` | **`+$9.16`** | `$0.00` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier200` | `fixed_clip` | `V2_BASE` | `-$16.35` | `-$35.15` | **`+$0.00`** | `$4.17` | `18 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier200` | `fixed_clip` | `V2_HYPER1200` | `-$13.39` | `-$32.19` | **`+$2.97`** | `$5.60` | `17 (1)` | 8 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier200` | `fixed_clip` | `DELTA_V2` | `+$2.97` | `+$2.97` | **`+$2.97`** | `$1.43` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier500` | `fixed_clip` | `V1_BASE` | `-$76.13` | `-$118.25` | **`+$0.00`** | `$6.24` | `18 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `fixed_clip` | `V1_HYPER1200` | `-$66.43` | `-$109.46` | **`+$8.79`** | `$6.00` | `12 (6)` | 24 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `fixed_clip` | `DELTA_V1` | `+$9.69` | `+$8.79` | **`+$8.79`** | `-$0.24` | `-6 (6)` | 24 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier500` | `fixed_clip` | `V2_BASE` | `-$79.39` | `-$121.52` | **`+$0.00`** | `$5.71` | `18 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `fixed_clip` | `V2_HYPER1200` | `-$67.85` | `-$110.88` | **`+$10.63`** | `$6.00` | `12 (6)` | 24 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `fixed_clip` | `DELTA_V2` | `+$11.54` | `+$10.63` | **`+$10.63`** | `$0.30` | `-6 (6)` | 24 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Control2000` | `compounded` | `V1_BASE` | `+$175.73` | `+$89.68` | **`+$0.00`** | `$99.28` | `15 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `compounded` | `V1_HYPER1200` | `+$210.80` | `+$130.40` | **`+$40.72`** | `$102.44` | `9 (6)` | 30 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `compounded` | `DELTA_V1` | `+$35.07` | `+$40.72` | **`+$40.72`** | `$3.15` | `-6 (6)` | 30 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Control2000` | `compounded` | `V2_BASE` | `+$166.34` | `+$80.28` | **`+$0.00`** | `$90.68` | `15 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `compounded` | `V2_HYPER1200` | `+$198.02` | `+$117.63` | **`+$37.34`** | `$92.15` | `9 (6)` | 30 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Control2000` | `compounded` | `DELTA_V2` | `+$31.68` | `+$37.34` | **`+$37.34`** | `$1.47` | `-6 (6)` | 30 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Micro64` | `compounded` | `V1_BASE` | `+$6.60` | `-$11.92` | **`+$0.00`** | `$0.84` | `17 (0)` | 0 | `0.000%` | 2 | `0` |
| `V3_86H_FULL` | `Micro64` | `compounded` | `V1_HYPER1200` | `+$6.63` | `-$11.83` | **`+$0.09`** | `$0.84` | `15 (2)` | 4 | `0.000%` | 2 | `0` |
| `V3_86H_FULL` | `Micro64` | `compounded` | `DELTA_V1` | `+$0.04` | `+$0.09` | **`+$0.09`** | `$0.00` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Micro64` | `compounded` | `V2_BASE` | `+$3.85` | `-$10.45` | **`+$0.00`** | `$0.84` | `17 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Micro64` | `compounded` | `V2_HYPER1200` | `+$3.79` | `-$10.51` | **`-$0.07`** | `$0.84` | `15 (2)` | 4 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Micro64` | `compounded` | `DELTA_V2` | `-$0.07` | `-$0.07` | **`-$0.07`** | `$0.00` | `-2 (2)` | 4 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier1000` | `compounded` | `V1_BASE` | `+$107.16` | `+$40.86` | **`+$0.00`** | `$64.86` | `16 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `compounded` | `V1_HYPER1200` | `+$38.42` | `-$44.79` | **`-$85.64`** | `$50.69` | `10 (6)` | 26 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `compounded` | `DELTA_V1` | `-$68.74` | `-$85.64` | **`-$85.64`** | `-$14.17` | `-6 (6)` | 26 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier1000` | `compounded` | `V2_BASE` | `+$103.27` | `+$36.97` | **`+$0.00`** | `$61.26` | `16 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `compounded` | `V2_HYPER1200` | `+$38.96` | `-$44.05` | **`-$81.02`** | `$66.55` | `10 (6)` | 26 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier1000` | `compounded` | `DELTA_V2` | `-$64.31` | `-$81.02` | **`-$81.02`** | `$5.28` | `-6 (6)` | 26 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier200` | `compounded` | `V1_BASE` | `-$15.85` | `-$43.36` | **`+$0.00`** | `$6.05` | `18 (0)` | 0 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Tier200` | `compounded` | `V1_HYPER1200` | `-$15.43` | `-$43.03` | **`+$0.34`** | `$5.67` | `17 (1)` | 8 | `0.000%` | 3 | `0` |
| `V3_86H_FULL` | `Tier200` | `compounded` | `DELTA_V1` | `+$0.42` | `+$0.34` | **`+$0.34`** | `-$0.38` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier200` | `compounded` | `V2_BASE` | `-$16.80` | `-$34.81` | **`+$0.00`** | `$4.32` | `18 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier200` | `compounded` | `V2_HYPER1200` | `-$14.78` | `-$32.81` | **`+$2.00`** | `$5.18` | `17 (1)` | 8 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier200` | `compounded` | `DELTA_V2` | `+$2.02` | `+$2.00` | **`+$2.00`** | `$0.86` | `-1 (1)` | 8 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier500` | `compounded` | `V1_BASE` | `-$75.78` | `-$114.60` | **`+$0.00`** | `$6.33` | `18 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `compounded` | `V1_HYPER1200` | `-$66.97` | `-$104.31` | **`+$10.29`** | `$6.09` | `12 (6)` | 24 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `compounded` | `DELTA_V1` | `+$8.81` | `+$10.29` | **`+$10.29`** | `-$0.24` | `-6 (6)` | 24 | `0.000%` | 0 | `0` |
| `V3_86H_FULL` | `Tier500` | `compounded` | `V2_BASE` | `-$79.20` | `-$117.94` | **`+$0.00`** | `$5.78` | `18 (0)` | 0 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `compounded` | `V2_HYPER1200` | `-$70.17` | `-$107.44` | **`+$10.51`** | `$6.09` | `12 (6)` | 24 | `0.000%` | 4 | `0` |
| `V3_86H_FULL` | `Tier500` | `compounded` | `DELTA_V2` | `+$9.04` | `+$10.51` | **`+$10.51`** | `$0.30` | `-6 (6)` | 24 | `0.000%` | 0 | `0` |

### 3.6 Top-15 Rescates y Tabla Exhaustiva 1-a-1 de TODOS los TPs Sacrificados

#### Top-15 Rescates (`V1/V2 + Hyper1200`)

| # | `UID/trade_id` | Corte | Brazo | Tier | Símbolo | Lado | Edad | `FR%` | `Base Kind` | `base_net$` | `hyper_net$` | `delta$` | Motivo |
| ---: | --- | --- | --- | --- | --- | :---: | ---: | ---: | --- | ---: | ---: | ---: | --- |
| 1 | `V41_28H\|M4_CycleV1\|Tier2000\|726` | `V41_28H` | `M4_CycleV1` | `Tier2000` | `EDENUSDT` | `Short` | `261.70 m` | `12.37%` | `IsolatedLiquidation` | `-$16.25` | `-$0.74` | **`+$15.51`** | AntiStubHyper1200 |
| 2 | `V40_38H\|M4_CycleV1\|Control2000\|771` | `V40_38H` | `M4_CycleV1` | `Control2000` | `EDENUSDT` | `Long` | `590.86 m` | `9.97%` | `IsolatedLiquidation` | `-$13.10` | `-$1.84` | **`+$11.27`** | AntiStubHyper1200 |
| 3 | `V3_86H\|M1_HiVol\|Control2000\|2776` | `V3_86H` | `M1_HiVol` | `Control2000` | `EDENUSDT` | `Short` | `130.25 m` | `3.10%` | `IsolatedLiquidation` | `-$4.10` | `-$0.61` | **`+$3.49`** | AntiStubHyper1200 |
| 4 | `V3_86H\|M1_HiVol\|Tier500\|2775` | `V3_86H` | `M1_HiVol` | `Tier500` | `EDENUSDT` | `Short` | `130.25 m` | `12.19%` | `IsolatedLiquidation` | `-$4.10` | `-$0.61` | **`+$3.49`** | AntiStubHyper1200 |
| 5 | `V3_86H\|M4_18Coins\|Control2000\|2058` | `V3_86H` | `M4_18Coins` | `Control2000` | `EDENUSDT` | `Short` | `130.25 m` | `3.11%` | `IsolatedLiquidation` | `-$4.10` | `-$0.61` | **`+$3.49`** | AntiStubHyper1200 |
| 6 | `V3_86H\|M4_18Coins\|Tier1000\|2057` | `V3_86H` | `M4_18Coins` | `Tier1000` | `EDENUSDT` | `Short` | `130.25 m` | `6.19%` | `IsolatedLiquidation` | `-$4.10` | `-$0.61` | **`+$3.49`** | AntiStubHyper1200 |
| 7 | `V3_86H\|M4_18Coins\|Tier500\|2056` | `V3_86H` | `M4_18Coins` | `Tier500` | `EDENUSDT` | `Short` | `130.25 m` | `12.45%` | `IsolatedLiquidation` | `-$4.10` | `-$0.61` | **`+$3.49`** | AntiStubHyper1200 |
| 8 | `V41_28H\|M1_CycleV1\|Tier1000\|OPEN\|72` | `V41_28H` | `M1_CycleV1` | `Tier1000` | `EDENUSDT` | `Short` | `684.54 m` | `6.99%` | `Open` | `-$3.83` | `-$0.90` | **`+$2.93`** | AntiStubHyper1200 |
| 9 | `V41_28H\|M1_CycleV1\|Tier2000\|OPEN\|80` | `V41_28H` | `M1_CycleV1` | `Tier2000` | `EDENUSDT` | `Short` | `684.54 m` | `3.50%` | `Open` | `-$3.83` | `-$0.90` | **`+$2.93`** | AntiStubHyper1200 |
| 10 | `V3_86H\|M1_HiVol\|Control2000\|3835` | `V3_86H` | `M1_HiVol` | `Control2000` | `STRKUSDT` | `Long` | `4,245.09 m` | `5.24%` | `OpenHold5x` | `-$3.58` | `-$0.83` | **`+$2.75`** | AntiStubHyper1200 |
| 11 | `V3_86H\|M4_18Coins\|Control2000\|2599` | `V3_86H` | `M4_18Coins` | `Control2000` | `STRKUSDT` | `Long` | `4,245.09 m` | `5.24%` | `OpenHold5x` | `-$3.58` | `-$0.83` | **`+$2.75`** | AntiStubHyper1200 |
| 12 | `V3_86H\|M4_18Coins\|Tier1000\|2598` | `V3_86H` | `M4_18Coins` | `Tier1000` | `STRKUSDT` | `Long` | `4,245.09 m` | `10.48%` | `OpenHold5x` | `-$3.58` | `-$0.83` | **`+$2.75`** | AntiStubHyper1200 |
| 13 | `V41_28H\|M4_CycleV1\|Tier1000\|366` | `V41_28H` | `M4_CycleV1` | `Tier1000` | `EDENUSDT` | `Short` | `84.34 m` | `3.13%` | `IsolatedLiquidation` | `-$2.06` | `-$0.77` | **`+$1.29`** | AntiStubHyper1200 |
| 14 | `V41_28H\|M4_CycleV1\|Tier2000\|367` | `V41_28H` | `M4_CycleV1` | `Tier2000` | `EDENUSDT` | `Short` | `84.34 m` | `1.56%` | `IsolatedLiquidation` | `-$2.06` | `-$0.77` | **`+$1.29`** | AntiStubHyper1200 |
| 15 | `V41_28H\|M4_CycleV1\|Tier2000\|OPEN\|157` | `V41_28H` | `M4_CycleV1` | `Tier2000` | `AAVEUSDT` | `Long` | `1,322.00 m` | `9.59%` | `Open` | `-$1.53` | `-$0.29` | **`+$1.24`** | AntiStubHyper1200 |

#### Tabla Exhaustiva 1-a-1 de TODOS los TPs Sacrificados (`n = 11`)

| # | `UID/trade_id` | Corte | Brazo | Tier | Símbolo | Lado | Edad | `FR%` | `base_net$` | `hyper_net$` | `delta$` | Motivo |
| ---: | --- | --- | --- | --- | --- | :---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | `V3_86H\|M1_HiVol\|Control2000\|2153` | `V3_86H` | `M1_HiVol` | `Control2000` | `EDENUSDT` | `Short` | `52.64 m` | `2.30%` | `+$0.02` | `-$1.01` | **`-$1.03`** | AntiStubHyper1200 |
| 2 | `V3_86H\|M1_HiVol\|Tier1000\|2152` | `V3_86H` | `M1_HiVol` | `Tier1000` | `EDENUSDT` | `Short` | `52.64 m` | `4.57%` | `+$0.02` | `-$1.01` | **`-$1.03`** | AntiStubHyper1200 |
| 3 | `V3_86H\|M1_HiVol\|Tier500\|2151` | `V3_86H` | `M1_HiVol` | `Tier500` | `EDENUSDT` | `Short` | `52.64 m` | `9.04%` | `+$0.02` | `-$0.58` | **`-$0.60`** | AntiStubHyper1200 |
| 4 | `V3_86H\|M1_HiVol\|Tier1000\|945` | `V3_86H` | `M1_HiVol` | `Tier1000` | `ZETAUSDT` | `Long` | `38.40 m` | `13.06%` | `+$0.05` | `-$0.54` | **`-$0.59`** | AntiStubHyper1200 |
| 5 | `V40_38H\|M1_CycleV1\|Control2000\|815` | `V40_38H` | `M1_CycleV1` | `Control2000` | `ALGOUSDT` | `Long` | `444.96 m` | `2.90%` | `+$0.02` | `-$0.25` | **`-$0.27`** | AntiStubHyper1200 |
| 6 | `V40_38H\|M1_CycleV1\|Tier500\|814` | `V40_38H` | `M1_CycleV1` | `Tier500` | `ALGOUSDT` | `Long` | `444.96 m` | `11.60%` | `+$0.02` | `-$0.25` | **`-$0.27`** | AntiStubHyper1200 |
| 7 | `V3_86H\|M1_HiVol\|Control2000\|1533` | `V3_86H` | `M1_HiVol` | `Control2000` | `IOTXUSDT` | `Short` | `511.65 m` | `1.57%` | `-$0.16` | `-$0.39` | **`-$0.23`** | AntiStubHyper1200 |
| 8 | `V3_86H\|M1_HiVol\|Tier200\|2425` | `V3_86H` | `M1_HiVol` | `Tier200` | `IOTXUSDT` | `Long` | `87.79 m` | `7.52%` | `+$0.03` | `-$0.13` | **`-$0.16`** | AntiStubHyper1200 |
| 9 | `V3_86H\|M1_HiVol\|Tier1000\|1532` | `V3_86H` | `M1_HiVol` | `Tier1000` | `IOTXUSDT` | `Short` | `517.58 m` | `1.62%` | `-$0.11` | `-$0.22` | **`-$0.12`** | AntiStubHyper1200 |
| 10 | `V3_86H\|M1_HiVol\|Tier200\|1530` | `V3_86H` | `M1_HiVol` | `Tier200` | `IOTXUSDT` | `Short` | `517.58 m` | `7.97%` | `-$0.11` | `-$0.03` | **`+$0.08`** | AntiStubHyper1200 |
| 11 | `V3_86H\|M1_HiVol\|Tier500\|1531` | `V3_86H` | `M1_HiVol` | `Tier500` | `IOTXUSDT` | `Short` | `517.58 m` | `3.22%` | `-$0.11` | `-$0.03` | **`+$0.08`** | AntiStubHyper1200 |

### 3.7 Verificación de Simetría `V1 == V2` en Acople `CycleFlush` (`24/24` en `V41_28H` + `12/12` en `V40_38H_B1`)

- **Resumen de Simetría `CycleFlush`**: `V41_28H = 24/24`, `V40_38H_B1 = 18/18`, `max_abs_drift_e8 = 0`, `deadlocks = 0`, `symmetry_v1_eq_v2 = True`.

| Corte | Brazo | Tier | Var | Modelo | `G_c$` | `D_liq$` | `r_c%` | `Amort_h` | `t_flush_proj` | `Vault$` | `Flushes` | `drift_e8` | `Deadlocks` | `V1==V2` |
| --- | --- | --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `V41_28H` | `M1_CycleV1` | `Tier100` | `V1` | `HYPER1200` | `+$9.37` | `$6.55` | `134.43%` | `224.53 h` | `252.74 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier100` | `V2` | `HYPER1200` | `+$9.37` | `$6.55` | `134.43%` | `242.59 h` | `270.79 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier1000` | `V1` | `HYPER1200` | `+$63.52` | `$65.66` | `89.71%` | `140.46 h` | `168.66 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier1000` | `V2` | `HYPER1200` | `+$63.52` | `$65.66` | `89.71%` | `152.50 h` | `180.70 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier200` | `V1` | `HYPER1200` | `+$17.34` | `$13.12` | `121.60%` | `200.41 h` | `228.61 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier200` | `V2` | `HYPER1200` | `+$17.34` | `$13.12` | `121.60%` | `216.73 h` | `244.94 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier2000` | `V1` | `HYPER1200` | `+$110.21` | `$86.94` | `89.60%` | `140.25 h` | `168.46 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M1_CycleV1` | `Tier2000` | `V2` | `HYPER1200` | `+$110.21` | `$86.94` | `89.60%` | `152.29 h` | `180.49 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier100` | `V1` | `HYPER1200` | `+$1.04` | `$0.00` | `49.23%` | `64.36 h` | `92.56 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier100` | `V2` | `HYPER1200` | `+$1.04` | `$0.00` | `49.23%` | `70.97 h` | `99.17 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier1000` | `V1` | `HYPER1200` | `+$10.19` | `$0.00` | `31.27%` | `30.60 h` | `58.80 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier1000` | `V2` | `HYPER1200` | `+$10.19` | `$0.00` | `31.27%` | `34.80 h` | `63.00 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier200` | `V1` | `HYPER1200` | `+$2.22` | `$0.00` | `27.92%` | `24.28 h` | `52.48 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier200` | `V2` | `HYPER1200` | `+$2.22` | `$0.00` | `27.92%` | `28.03 h` | `56.23 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier2000` | `V1` | `HYPER1200` | `+$17.67` | `$0.00` | `36.19%` | `39.84 h` | `68.03 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M3_CycleV1` | `Tier2000` | `V2` | `HYPER1200` | `+$17.67` | `$0.00` | `36.19%` | `44.69 h` | `72.89 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier100` | `V1` | `HYPER1200` | `+$8.09` | `$13.11` | `52.19%` | `69.92 h` | `98.12 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier100` | `V2` | `HYPER1200` | `+$8.09` | `$13.11` | `52.19%` | `76.93 h` | `105.13 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier1000` | `V1` | `HYPER1200` | `+$56.09` | `$16.25` | `72.19%` | `107.52 h` | `135.72 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier1000` | `V2` | `HYPER1200` | `+$56.09` | `$16.25` | `72.19%` | `117.21 h` | `145.41 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier200` | `V1` | `HYPER1200` | `+$14.77` | `$26.25` | `58.15%` | `81.13 h` | `109.33 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier200` | `V2` | `HYPER1200` | `+$14.77` | `$26.25` | `58.15%` | `88.94 h` | `117.14 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier2000` | `V1` | `HYPER1200` | `+$88.03` | `$0.00` | `85.85%` | `133.20 h` | `161.40 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V41_28H` | `M4_CycleV1` | `Tier2000` | `V2` | `HYPER1200` | `+$88.03` | `$0.00` | `85.85%` | `144.73 h` | `172.93 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M1_CycleV1` | `Control2000` | `V1` | `HYPER1200` | `+$231.67` | `$0.00` | `49.00%` | `78.17 h` | `116.07 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M1_CycleV1` | `Control2000` | `V2` | `HYPER1200` | `+$231.67` | `$0.00` | `49.00%` | `42.84 h` | `80.74 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M1_CycleV1` | `Micro64` | `V1` | `HYPER1200` | `+$11.28` | `$7.28` | `46.67%` | `72.65 h` | `110.55 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M1_CycleV1` | `Micro64` | `V2` | `HYPER1200` | `+$11.28` | `$7.28` | `46.67%` | `39.00 h` | `76.90 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M1_CycleV1` | `Tier500` | `V1` | `HYPER1200` | `+$65.55` | `$3.90` | `66.66%` | `120.01 h` | `157.91 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M1_CycleV1` | `Tier500` | `V2` | `HYPER1200` | `+$65.55` | `$3.90` | `66.66%` | `71.95 h` | `109.85 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M3_Ref` | `Control2000` | `V1` | `HYPER1200` | `+$1.45` | `$0.00` | `0.00%` | `20.52 h` | `24.00 h` | `$21.50` | 1 | `0` | 0 | `True` |
| `V40_38H_B1` | `M3_Ref` | `Control2000` | `V2` | `HYPER1200` | `+$1.45` | `$0.00` | `0.00%` | `20.52 h` | `24.00 h` | `$21.50` | 1 | `0` | 0 | `True` |
| `V40_38H_B1` | `M3_Ref` | `Micro64` | `V1` | `HYPER1200` | `+$0.04` | `$0.00` | `0.00%` | `24.29 h` | `25.88 h` | `$0.62` | 1 | `0` | 0 | `True` |
| `V40_38H_B1` | `M3_Ref` | `Micro64` | `V2` | `HYPER1200` | `+$0.04` | `$0.00` | `0.00%` | `24.29 h` | `25.88 h` | `$0.62` | 1 | `0` | 0 | `True` |
| `V40_38H_B1` | `M3_Ref` | `Tier500` | `V1` | `HYPER1200` | `+$0.34` | `$0.00` | `0.00%` | `22.29 h` | `24.00 h` | `$5.45` | 1 | `0` | 0 | `True` |
| `V40_38H_B1` | `M3_Ref` | `Tier500` | `V2` | `HYPER1200` | `+$0.34` | `$0.00` | `0.00%` | `22.29 h` | `24.00 h` | `$5.45` | 1 | `0` | 0 | `True` |
| `V40_38H_B1` | `M4_CycleV1` | `Control2000` | `V1` | `HYPER1200` | `+$156.80` | `$0.00` | `40.29%` | `57.53 h` | `95.43 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M4_CycleV1` | `Control2000` | `V2` | `HYPER1200` | `+$156.80` | `$0.00` | `40.29%` | `28.49 h` | `66.39 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M4_CycleV1` | `Micro64` | `V1` | `HYPER1200` | `+$9.63` | `$4.19` | `32.68%` | `39.51 h` | `77.41 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M4_CycleV1` | `Micro64` | `V2` | `HYPER1200` | `+$9.63` | `$4.19` | `32.68%` | `15.95 h` | `53.85 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M4_CycleV1` | `Tier500` | `V1` | `HYPER1200` | `+$49.65` | `$13.10` | `43.47%` | `65.06 h` | `102.96 h` | `$0.00` | 0 | `0` | 0 | `True` |
| `V40_38H_B1` | `M4_CycleV1` | `Tier500` | `V2` | `HYPER1200` | `+$49.65` | `$13.10` | `43.47%` | `33.73 h` | `71.63 h` | `$0.00` | 0 | `0` | 0 | `True` |

---

## 4. `[EMPIRICAL_REAL]` + `[COUNTERFACTUAL_MODEL]` Bloque 2B — Auditoría de `Baby Immunity`

### 4.1 Curvas Empíricas de Reversión por Edad (`COMBINED_DEDUP_86H` y `V3_86H_FULL` Separado; `M1+M4` vs `M3`) `[EMPIRICAL_REAL]`

> Estratos evaluados por separado: `uPnL > -250 bps` (candidatas a inmunidad) y control `uPnL <= -250 bps` (pérdidas profundas no inmunes), en bandas disjuntas (`0-30m` .. `>240m`) y bandas incrementales acumuladas (`30-XXm`).

| Cohorte | Motor | Estrato `uPnL` | Banda Edad | `n` | `P(TP)` | `P(BE)` | `P(Liq)` | `P(Open)` | `Avg_Net_Real$` | `Avg_uPnL_bps` | `Median_Time_To_TP` | `Residual_Slot_Hours` |
| --- | :---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `0-30m` | 855 | `83.39%` | `4.68%` | `2.57%` | `6.32%` | `-$0.08` | `-31.75` | `11.49 m` | `3.70` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `30-45m` | 236 | `82.63%` | `10.17%` | `0.00%` | `8.47%` | `+$0.19` | `-77.43` | `66.90 m` | `8.12` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `45-60m` | 73 | `73.97%` | `6.85%` | `0.00%` | `13.70%` | `+$0.16` | `-102.67` | `56.28 m` | `6.11` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `60-90m` | 175 | `73.14%` | `20.57%` | `1.14%` | `18.86%` | `+$0.15` | `-81.76` | `69.77 m` | `9.45` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `90-120m` | 130 | `80.00%` | `20.77%` | `0.00%` | `14.62%` | `+$0.17` | `-78.60` | `107.11 m` | `10.90` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `120-240m` | 339 | `62.54%` | `24.19%` | `0.59%` | `30.38%` | `+$0.08` | `-114.39` | `159.43 m` | `12.83` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `>240m` | 720 | `51.53%` | `45.14%` | `0.00%` | `45.28%` | `+$0.13` | `-147.04` | `333.74 m` | `10.72` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `30-45m (inc)` | 236 | `82.63%` | `10.17%` | `0.00%` | `8.47%` | `+$0.19` | `-77.43` | `66.90 m` | `8.12` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `30-60m` | 309 | `80.58%` | `9.39%` | `0.00%` | `9.71%` | `+$0.18` | `-83.40` | `64.68 m` | `7.64` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `30-90m` | 484 | `77.89%` | `13.43%` | `0.41%` | `13.02%` | `+$0.17` | `-82.81` | `66.90 m` | `8.30` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL > -250 bps` | `30-120m` | 614 | `78.34%` | `14.98%` | `0.33%` | `13.36%` | `+$0.17` | `-81.92` | `73.65 m` | `8.85` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `0-30m` | 43 | `67.44%` | `4.65%` | `13.95%` | `9.30%` | `-$0.69` | `-421.40` | `48.39 m` | `2.79` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `30-45m` | 29 | `17.24%` | `0.00%` | `65.52%` | `6.90%` | `-$14.09` | `-545.79` | `11.11 m` | `2.50` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `45-60m` | 35 | `71.43%` | `25.71%` | `8.57%` | `11.43%` | `-$0.13` | `-587.54` | `166.41 m` | `5.33` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `60-90m` | 69 | `37.68%` | `7.25%` | `24.64%` | `34.78%` | `-$4.18` | `-506.24` | `175.16 m` | `17.21` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `90-120m` | 75 | `50.67%` | `14.67%` | `25.33%` | `17.33%` | `-$6.03` | `-630.48` | `106.41 m` | `8.55` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `120-240m` | 217 | `44.24%` | `26.27%` | `22.12%` | `30.88%` | `-$3.93` | `-551.13` | `344.36 m` | `17.39` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `>240m` | 1186 | `23.44%` | `21.75%` | `8.68%` | `64.76%` | `-$2.33` | `-543.88` | `378.22 m` | `14.85` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `30-45m (inc)` | 29 | `17.24%` | `0.00%` | `65.52%` | `6.90%` | `-$14.09` | `-545.79` | `11.11 m` | `2.50` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `30-60m` | 64 | `46.88%` | `14.06%` | `34.38%` | `9.38%` | `-$6.63` | `-568.62` | `124.85 m` | `4.04` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `30-90m` | 133 | `42.11%` | `10.53%` | `29.32%` | `22.56%` | `-$5.56` | `-536.26` | `166.41 m` | `10.88` |
| `COMBINED_DEDUP_86H` | `M1+M4` | `uPnL <= -250 bps` | `30-120m` | 208 | `45.19%` | `12.02%` | `27.88%` | `20.67%` | `-$5.74` | `-570.23` | `145.63 m` | `10.04` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `0-30m` | 128 | `83.59%` | `10.94%` | `0.00%` | `4.69%` | `+$0.14` | `-16.82` | `32.02 m` | `3.46` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `30-45m` | 34 | `76.47%` | `11.76%` | `0.00%` | `20.59%` | `+$0.27` | `-38.88` | `234.47 m` | `15.79` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `45-60m` | 15 | `60.00%` | `0.00%` | `0.00%` | `40.00%` | `+$0.26` | `-38.28` | `158.86 m` | `3.50` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `60-90m` | 61 | `78.69%` | `22.95%` | `0.00%` | `9.84%` | `+$0.13` | `-56.13` | `92.03 m` | `5.95` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `90-120m` | 37 | `62.16%` | `10.81%` | `0.00%` | `35.14%` | `+$0.22` | `-42.45` | `174.47 m` | `14.73` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `120-240m` | 123 | `69.11%` | `29.27%` | `0.00%` | `19.51%` | `+$0.16` | `-76.46` | `206.45 m` | `12.97` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `>240m` | 311 | `68.81%` | `63.02%` | `0.00%` | `27.01%` | `+$0.12` | `-118.19` | `498.69 m` | `10.60` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `30-45m (inc)` | 34 | `76.47%` | `11.76%` | `0.00%` | `20.59%` | `+$0.27` | `-38.88` | `234.47 m` | `15.79` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `30-60m` | 49 | `71.43%` | `8.16%` | `0.00%` | `26.53%` | `+$0.27` | `-38.70` | `197.51 m` | `12.03` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `30-90m` | 110 | `75.45%` | `16.36%` | `0.00%` | `17.27%` | `+$0.19` | `-48.37` | `158.86 m` | `8.66` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL > -250 bps` | `30-120m` | 147 | `72.11%` | `14.97%` | `0.00%` | `21.77%` | `+$0.19` | `-46.88` | `169.84 m` | `10.19` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `0-30m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `30-45m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `45-60m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `60-90m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `90-120m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `120-240m` | 3 | `100.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.32` | `-391.48` | `146.45 m` | `2.44` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `>240m` | 69 | `10.14%` | `5.80%` | `0.00%` | `86.96%` | `+$0.14` | `-341.99` | `1,349.90 m` | `50.93` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `30-45m (inc)` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `30-60m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `30-90m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `COMBINED_DEDUP_86H` | `M3` | `uPnL <= -250 bps` | `30-120m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `0-30m` | 1020 | `82.16%` | `7.06%` | `3.73%` | `6.27%` | `-$0.34` | `-50.61` | `13.27 m` | `4.42` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `30-45m` | 210 | `80.95%` | `13.33%` | `0.48%` | `11.43%` | `-$0.23` | `-99.72` | `66.90 m` | `10.72` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `45-60m` | 94 | `77.66%` | `15.96%` | `0.00%` | `11.70%` | `+$0.03` | `-91.76` | `58.33 m` | `6.74` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `60-90m` | 238 | `83.61%` | `26.89%` | `0.84%` | `10.92%` | `+$0.21` | `-83.13` | `76.39 m` | `10.49` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `90-120m` | 129 | `81.40%` | `26.36%` | `0.78%` | `14.73%` | `+$0.07` | `-109.00` | `104.76 m` | `13.20` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `120-240m` | 367 | `74.93%` | `29.70%` | `0.54%` | `19.62%` | `+$0.09` | `-105.77` | `114.47 m` | `16.59` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `>240m` | 1443 | `67.22%` | `65.21%` | `0.00%` | `30.35%` | `-$0.05` | `-158.91` | `435.06 m` | `13.82` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `30-45m (inc)` | 210 | `80.95%` | `13.33%` | `0.48%` | `11.43%` | `-$0.23` | `-99.72` | `66.90 m` | `10.72` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `30-60m` | 304 | `79.93%` | `14.14%` | `0.33%` | `11.51%` | `-$0.15` | `-97.26` | `66.14 m` | `9.49` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `30-90m` | 542 | `81.55%` | `19.74%` | `0.55%` | `11.25%` | `+$0.01` | `-91.05` | `69.77 m` | `9.93` |
| `V3_86H_FULL` | `M1+M4` | `uPnL > -250 bps` | `30-120m` | 671 | `81.52%` | `21.01%` | `0.60%` | `11.92%` | `+$0.02` | `-94.51` | `90.45 m` | `10.56` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `0-30m` | 49 | `85.71%` | `6.12%` | `10.20%` | `0.00%` | `-$0.02` | `-664.10` | `48.39 m` | `1.92` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `30-45m` | 74 | `51.35%` | `0.00%` | `47.30%` | `0.00%` | `-$9.58` | `-643.42` | `29.80 m` | `1.44` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `45-60m` | 40 | `52.50%` | `12.50%` | `10.00%` | `30.00%` | `-$3.05` | `-464.05` | `58.11 m` | `6.08` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `60-90m` | 122 | `41.80%` | `9.02%` | `33.61%` | `22.13%` | `-$4.81` | `-556.60` | `76.74 m` | `12.99` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `90-120m` | 94 | `46.81%` | `14.89%` | `28.72%` | `20.21%` | `-$9.83` | `-634.18` | `187.38 m` | `13.11` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `120-240m` | 367 | `49.86%` | `37.33%` | `18.53%` | `27.25%` | `-$3.55` | `-534.74` | `624.33 m` | `18.10` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `>240m` | 4567 | `34.71%` | `34.07%` | `13.14%` | `50.34%` | `-$3.13` | `-682.75` | `989.90 m` | `24.61` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `30-45m (inc)` | 74 | `51.35%` | `0.00%` | `47.30%` | `0.00%` | `-$9.58` | `-643.42` | `29.80 m` | `1.44` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `30-60m` | 114 | `51.75%` | `4.39%` | `34.21%` | `10.53%` | `-$7.78` | `-580.48` | `58.11 m` | `3.07` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `30-90m` | 236 | `46.61%` | `6.78%` | `33.90%` | `16.53%` | `-$6.35` | `-568.14` | `58.21 m` | `8.20` |
| `V3_86H_FULL` | `M1+M4` | `uPnL <= -250 bps` | `30-120m` | 330 | `46.67%` | `9.09%` | `32.42%` | `17.58%` | `-$7.31` | `-586.95` | `87.38 m` | `9.60` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `0-30m` | 138 | `82.61%` | `10.87%` | `0.00%` | `14.49%` | `+$0.17` | `-14.92` | `60.76 m` | `7.57` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `30-45m` | 36 | `88.89%` | `25.00%` | `0.00%` | `11.11%` | `+$0.15` | `-41.33` | `40.60 m` | `14.87` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `45-60m` | 14 | `57.14%` | `0.00%` | `0.00%` | `35.71%` | `+$0.06` | `-105.31` | `27.84 m` | `7.77` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `60-90m` | 77 | `77.92%` | `19.48%` | `0.00%` | `19.48%` | `+$0.19` | `-35.62` | `156.93 m` | `8.46` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `90-120m` | 23 | `60.87%` | `39.13%` | `0.00%` | `39.13%` | `+$0.14` | `-94.10` | `454.40 m` | `26.57` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `120-240m` | 168 | `63.10%` | `28.57%` | `0.00%` | `34.52%` | `+$0.18` | `-88.64` | `114.47 m` | `17.04` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `>240m` | 675 | `35.41%` | `35.26%` | `0.00%` | `64.59%` | `+$0.06` | `-150.73` | `274.40 m` | `14.68` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `30-45m (inc)` | 36 | `88.89%` | `25.00%` | `0.00%` | `11.11%` | `+$0.15` | `-41.33` | `40.60 m` | `14.87` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `30-60m` | 50 | `80.00%` | `18.00%` | `0.00%` | `18.00%` | `+$0.13` | `-59.24` | `32.57 m` | `12.88` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `30-90m` | 127 | `78.74%` | `18.90%` | `0.00%` | `18.90%` | `+$0.16` | `-44.92` | `115.65 m` | `10.20` |
| `V3_86H_FULL` | `M3` | `uPnL > -250 bps` | `30-120m` | 150 | `76.00%` | `22.00%` | `0.00%` | `22.00%` | `+$0.16` | `-52.46` | `162.88 m` | `12.71` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `0-30m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `30-45m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `45-60m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `60-90m` | 5 | `0.00%` | `0.00%` | `0.00%` | `100.00%` | `+$0.00` | `-280.77` | `0.00 m` | `60.09` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `90-120m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `120-240m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `>240m` | 681 | `6.46%` | `6.46%` | `0.00%` | `93.54%` | `+$0.09` | `-373.24` | `1,049.90 m` | `31.86` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `30-45m (inc)` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `30-60m` | 0 | `0.00%` | `0.00%` | `0.00%` | `0.00%` | `+$0.00` | `+0.00` | `0.00 m` | `0.00` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `30-90m` | 5 | `0.00%` | `0.00%` | `0.00%` | `100.00%` | `+$0.00` | `-280.77` | `0.00 m` | `60.09` |
| `V3_86H_FULL` | `M3` | `uPnL <= -250 bps` | `30-120m` | 5 | `0.00%` | `0.00%` | `0.00%` | `100.00%` | `+$0.00` | `-280.77` | `0.00 m` | `60.09` |

### 4.2 Barrido Contrafactual `T_baby ∈ {30m, 45m, 60m, 90m, 120m}` (`V1_HYPER1200` y `V2_HYPER1200`) `[COUNTERFACTUAL_MODEL]`

| Modelo | Vista | `T_baby` | `CycleFlushes` | `Babies_Spared` | `Residual_Slots_PostFlush` | `r_mature% vs r_all%` | `MTM$` | `Real$` | `Vault$` | `MaxDD%` | `Calmar` | `Liqs` | `Babies_Spared_Liq` |
| --- | --- | :---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `V1_HYPER1200` | `fixed_clip` | `30m` | 18 | 3 | 3 | `47.93%` vs `48.58%` | `+$447.78` | `+$1,034.86` | `$176.60` | `4.24%` | `1.25` | 30 | 0 |
| `V1_HYPER1200` | `fixed_clip` | `45m` | 18 | 3 | 3 | `47.77%` vs `48.58%` | `+$447.78` | `+$1,034.86` | `$176.60` | `4.24%` | `1.25` | 30 | 0 |
| `V1_HYPER1200` | `fixed_clip` | `60m` | 18 | 4 | 4 | `47.61%` vs `48.58%` | `+$447.61` | `+$1,034.87` | `$176.60` | `4.24%` | `1.25` | 30 | 0 |
| `V1_HYPER1200` | `fixed_clip` | `90m` | 18 | 4 | 4 | `47.46%` vs `48.58%` | `+$447.61` | `+$1,034.87` | `$176.93` | `4.24%` | `1.25` | 30 | 0 |
| `V1_HYPER1200` | `fixed_clip` | `120m` | 18 | 2 | 2 | `47.30%` vs `48.58%` | `+$447.61` | `+$1,034.87` | `$177.49` | `4.24%` | `1.25` | 30 | 0 |
| `V1_HYPER1200` | `compounded` | `30m` | 18 | 3 | 3 | `48.12%` vs `48.77%` | `+$462.93` | `+$1,068.94` | `$181.46` | `4.34%` | `1.26` | 30 | 0 |
| `V1_HYPER1200` | `compounded` | `45m` | 18 | 3 | 3 | `47.96%` vs `48.77%` | `+$462.93` | `+$1,068.94` | `$181.46` | `4.34%` | `1.26` | 30 | 0 |
| `V1_HYPER1200` | `compounded` | `60m` | 18 | 4 | 4 | `47.80%` vs `48.77%` | `+$462.76` | `+$1,068.95` | `$181.47` | `4.34%` | `1.26` | 30 | 0 |
| `V1_HYPER1200` | `compounded` | `90m` | 18 | 4 | 4 | `47.65%` vs `48.77%` | `+$462.76` | `+$1,068.96` | `$181.81` | `4.34%` | `1.26` | 30 | 0 |
| `V1_HYPER1200` | `compounded` | `120m` | 18 | 2 | 2 | `47.49%` vs `48.77%` | `+$462.76` | `+$1,068.96` | `$182.38` | `4.34%` | `1.26` | 30 | 0 |
| `V2_HYPER1200` | `fixed_clip` | `30m` | 18 | 3 | 3 | `47.93%` vs `48.58%` | `+$447.78` | `+$1,034.86` | `$176.60` | `4.24%` | `1.25` | 30 | 0 |
| `V2_HYPER1200` | `fixed_clip` | `45m` | 18 | 3 | 3 | `47.77%` vs `48.58%` | `+$447.78` | `+$1,034.86` | `$176.60` | `4.24%` | `1.25` | 30 | 0 |
| `V2_HYPER1200` | `fixed_clip` | `60m` | 18 | 4 | 4 | `47.61%` vs `48.58%` | `+$447.61` | `+$1,034.87` | `$176.60` | `4.24%` | `1.25` | 30 | 0 |
| `V2_HYPER1200` | `fixed_clip` | `90m` | 18 | 4 | 4 | `47.46%` vs `48.58%` | `+$447.61` | `+$1,034.87` | `$176.93` | `4.24%` | `1.25` | 30 | 0 |
| `V2_HYPER1200` | `fixed_clip` | `120m` | 18 | 2 | 2 | `47.30%` vs `48.58%` | `+$447.61` | `+$1,034.87` | `$177.49` | `4.24%` | `1.25` | 30 | 0 |
| `V2_HYPER1200` | `compounded` | `30m` | 18 | 3 | 3 | `48.12%` vs `48.77%` | `+$462.93` | `+$1,068.94` | `$181.46` | `4.34%` | `1.26` | 30 | 0 |
| `V2_HYPER1200` | `compounded` | `45m` | 18 | 3 | 3 | `47.96%` vs `48.77%` | `+$462.93` | `+$1,068.94` | `$181.46` | `4.34%` | `1.26` | 30 | 0 |
| `V2_HYPER1200` | `compounded` | `60m` | 18 | 4 | 4 | `47.80%` vs `48.77%` | `+$462.76` | `+$1,068.95` | `$181.47` | `4.34%` | `1.26` | 30 | 0 |
| `V2_HYPER1200` | `compounded` | `90m` | 18 | 4 | 4 | `47.65%` vs `48.77%` | `+$462.76` | `+$1,068.96` | `$181.81` | `4.34%` | `1.26` | 30 | 0 |
| `V2_HYPER1200` | `compounded` | `120m` | 18 | 2 | 2 | `47.49%` vs `48.77%` | `+$462.76` | `+$1,068.96` | `$182.38` | `4.34%` | `1.26` | 30 | 0 |

### 4.3 Recomendación Binaria `Baby Immunity`: **`KEEP_30M`** (`T_baby = 30m`, 4 Condiciones)

| # | Condición | Criterio / Umbral | Evidencia Observada | Estado | Justificación |
| ---: | --- | --- | --- | :---: | --- |
| 1 | Mejora estricta MTM y Calmar (`V1 & V2`, FC & CP) | ΔMTM > 0 y ΔCalmar > 0 | 45m:+$0.00, 60m:-$0.17, 90m:-$0.17, 120m:-$0.17 | **FAIL** | Veredicto=KEEP_30M |
| 2 | Tasa de reversión `P(TP)` banda incremental `30-XXm` | >= 70.00% (`n > 0`) | 45m:81.85%, 60m:79.33%, 90m:77.44%, 120m:77.14% | **PASS** | Evaluación sobre cohort `MILD_RED` |
| 3 | Cero liquidaciones en bebés protegidos adicionales | spared_liqs == 0 | 45m:0, 60m:0, 90m:0, 120m:0 | **PASS** | Protección ante colas |
| 4 | Sin congestión post-flush ni degradación MaxDD | slots acotados y ΔDD <= +0.05% | 45m:3, 60m:4, 90m:4, 120m:2 | **PASS** | Capacidad y liquidez de slots |

---

## 5. `[COUNTERFACTUAL_MODEL]` Bloque 3 — Estrés de Fricción, Robustez (`Ex-ED/RV`, `LOSO`), Meseta Local y Estadística

### 5.1 Estrés de Fricción `slip ∈ {0.0, 5.0, 10.0} bps` (`5.5 / 10.5 / 15.5 bps` Total) — `COMBINED_DEDUP_86H`

| Delta | Vista | `0.0 bps` (`5.5 bp` tot: `dReal/dMTM/CI/t_NW`) | `5.0 bps` (`10.5 bp` tot: `dReal/dMTM/CI/t_NW`) | `10.0 bps` (`15.5 bp` tot: `dReal/dMTM/CI/t_NW`) | `Monotónica` |
| --- | --- | --- | --- | --- | :---: |
| `DELTA_V1` | `fixed_clip` | `+$52.74` / `+$66.80` / `[+$0.00, +$0.00]` / `+0.00` | `+$52.30` / `+$66.36` / `[+$20.95, +$135.55]` / `+2.14` | `+$51.87` / `+$65.93` / `[+$20.72, +$134.78]` / `+2.13` | `True` |
| `DELTA_V1` | `compounded` | `+$54.63` / `+$68.77` / `[+$0.00, +$0.00]` / `+0.00` | `+$54.16` / `+$68.31` / `[+$21.71, +$139.40]` / `+2.14` | `+$53.70` / `+$67.85` / `[+$21.47, +$138.59]` / `+2.13` | `True` |
| `DELTA_V2` | `fixed_clip` | `+$52.74` / `+$66.80` / `[+$0.00, +$0.00]` / `+0.00` | `+$52.30` / `+$66.36` / `[+$20.95, +$135.55]` / `+2.14` | `+$51.87` / `+$65.93` / `[+$20.72, +$134.78]` / `+2.13` | `True` |
| `DELTA_V2` | `compounded` | `+$54.63` / `+$68.77` / `[+$0.00, +$0.00]` / `+0.00` | `+$54.16` / `+$68.31` / `[+$21.71, +$139.40]` / `+2.14` | `+$53.70` / `+$67.85` / `[+$21.47, +$138.59]` / `+2.13` | `True` |

### 5.2 Robustez `Ex-ED/RV` y `LOSO` (`Ex-EDEN`, `Ex-RIVER`, `Ex-Top1`) para `ΔV1` y `ΔV2` (`slip = +5.0 bps`)

| Corte | Vista | Delta | `ΔMTM$` (All) | `Ex-ED/RV$` | `LOSO Ex-EDEN$` | `LOSO Ex-RIVER$` | `LOSO Ex-Top1$` (`Sym`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `COMBINED_DEDUP_86H` | `fixed_clip` | `DELTA_V1` | `+$66.36` | **`+$12.04`** | `+$13.35` | `+$65.06` | `+$13.35` (`EDENUSDT`) |
| `COMBINED_DEDUP_86H` | `fixed_clip` | `DELTA_V2` | `+$66.36` | **`+$12.04`** | `+$13.35` | `+$65.06` | `+$13.35` (`EDENUSDT`) |
| `COMBINED_DEDUP_86H` | `compounded` | `DELTA_V1` | `+$68.32` | **`+$12.47`** | `+$13.88` | `+$66.92` | `+$13.88` (`EDENUSDT`) |
| `COMBINED_DEDUP_86H` | `compounded` | `DELTA_V2` | `+$68.32` | **`+$12.47`** | `+$13.88` | `+$66.92` | `+$13.88` (`EDENUSDT`) |

### 5.3 Meseta Local `W_op ∈ {10.0, 12.0, 14.0} bps` (`K_hyper = 0`) — `COMBINED_DEDUP_86H`

| Delta | Vista | `Cap W_op` | `dReal$` | `dMTM$` | `Liqs Av` | `Stubs` | `TP_Sac%` | `Ex-ED/RV$` | `M3 dMTM$` | `Boot 95% CI` | `t_NW` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `DELTA_V1` | `fixed_clip` | `10.00 bps` | `+$45.13` | **`+$59.19`** | 16 | 53 | `0.065%` | `+$12.04` | `+$0.50` | `[+$17.61, +$115.45]` | `+2.36` |
| `DELTA_V1` | `fixed_clip` | `12.00 bps` | `+$52.30` | **`+$66.36`** | 19 | 56 | `0.065%` | `+$12.04` | `+$0.50` | `[+$20.95, +$135.55]` | `+2.14` |
| `DELTA_V1` | `fixed_clip` | `14.00 bps` | `+$53.54` | **`+$67.60`** | 20 | 57 | `0.065%` | `+$12.04` | `+$0.50` | `[+$22.28, +$135.25]` | `+2.18` |
| `DELTA_V2` | `fixed_clip` | `10.00 bps` | `+$45.13` | **`+$59.19`** | 16 | 53 | `0.065%` | `+$12.04` | `+$0.50` | `[+$17.61, +$115.45]` | `+2.36` |
| `DELTA_V2` | `fixed_clip` | `12.00 bps` | `+$52.30` | **`+$66.36`** | 19 | 56 | `0.065%` | `+$12.04` | `+$0.50` | `[+$20.95, +$135.55]` | `+2.14` |
| `DELTA_V2` | `fixed_clip` | `14.00 bps` | `+$53.54` | **`+$67.60`** | 20 | 57 | `0.065%` | `+$12.04` | `+$0.50` | `[+$22.28, +$135.25]` | `+2.18` |

### 5.4 Estadística Muestral Emparejada (`t_NW` frente a `t_crit(327/344/364/368)` y Bootstrap 95% CI)

> Umbrales Holm-Bonferroni: `t_crit(327) = 4.1691`, `t_crit(344) = 4.1806`, `t_crit(364) = 4.1935`, **`t_crit(368) = 4.1959`** (`boot_reps = 1,000`, `boot_seed = 20261214`).

| Delta | Vista | `Hours` | `nw_lag` | `nw_mean$/h` | `nw_se$/h` | `t_NW` | `>= t_crit(327/344/364/368)` | `Boot Mean$` | `Bootstrap 95% CI` | `CI > 0` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: | ---: | --- | :---: |
| `DELTA_V1` | `fixed_clip` | 86 | 3 | `+$0.75/h` | `$0.35/h` | **`+2.1383`** | `False` / `False` / `False` / `False` | `+$66.36` | `[+$20.95, +$135.55]` | `True` |
| `DELTA_V1` | `compounded` | 86 | 3 | `+$0.78/h` | `$0.36/h` | **`+2.1354`** | `False` / `False` / `False` / `False` | `+$68.32` | `[+$21.71, +$139.40]` | `True` |
| `DELTA_V2` | `fixed_clip` | 86 | 3 | `+$0.75/h` | `$0.35/h` | **`+2.1383`** | `False` / `False` / `False` / `False` | `+$66.36` | `[+$20.95, +$135.55]` | `True` |
| `DELTA_V2` | `compounded` | 86 | 3 | `+$0.78/h` | `$0.36/h` | **`+2.1354`** | `False` / `False` / `False` / `False` | `+$68.32` | `[+$21.71, +$139.40]` | `True` |

---

## 6. Bloque 4 — Compuerta Binaria de Decisión, Trazabilidad y Blueprint Mínimo Rust

### 6.1 Scorecard de los 6 Criterios Duros (`COMBINED_DEDUP_86H @ slip = +5.0 bps` -> **`HOLD_V1V2`**)

| # | Criterio Duro | Regla / Umbral | `ΔV1` (Estado) | `ΔV2` (Estado) | Global | Detalle |
| ---: | --- | --- | --- | --- | :---: | --- |
| 1 | C1: `ΔMTM > 0` y `ΔReal > 0` (`FC & CP`, `3/3` splits + `V3_86H_FULL`) | Positivo en COMBINED, 3/3 splits y V3_86H_FULL | `MTM:+$66.36/+$68.31 Real:+$52.30/+$54.16 (3/3, V3F=False)` (FAIL) | `MTM:+$66.36/+$68.31 Real:+$52.30/+$54.16 (3/3, V3F=False)` (FAIL) | **FAIL** | COMBINED_DEDUP_86H @ +5.0 bps |
| 2 | C2: Preservación de WINs y `M3` | `TP_Sac <= 0.10%`, `M3_Sac == 0%`, `M3 dMTM >= -$0.50` | `Sac=0.065% (nBE), M3_Sac=0.00%, M3=+$0.50/+$0.50` (PASS) | `Sac=0.065% (nBE), M3_Sac=0.00%, M3=+$0.50/+$0.50` (PASS) | **PASS** | Fixed-Clip & Compounded NET_50_50 |
| 3 | C3: Robustez fuera de `EDEN/RIVER` (`Ex-ED/RV` & `LOSO`) | `Ex-ED/RV > 0` y `LOSO Ex-EDEN > 0` (FC & CP) | `ExEDRV=+$12.04/+$12.47, ExED=+$13.35` (PASS) | `ExEDRV=+$12.04/+$12.47, ExED=+$13.35` (PASS) | **PASS** | LOSO Ex-RIVER & Ex-Top1 divulgados en §5.2 |
| 4 | C4: Estabilidad estadística, fricción y meseta `[10, 14] bps W_op` | Boot CI95% > 0 @ 5 & 10 bps + Mono + Meseta estable | `CI5=+$20.95, CI10=+$20.72, Mono=True/True, Plat=True` (PASS) | `CI5=+$20.95, CI10=+$20.72, Mono=True/True, Plat=True` (PASS) | **PASS** | t_NW V1=+2.14, V2=+2.14 (t_crit368=4.1959) |
| 5 | C5: Paridad Rust Exacta (`RUST_EXACT_UPNL` vs `SIM_COST_EVAL`) | Mismos criterios PASS/FAIL en V1 y V2 | `MATCH` (PASS) | `MATCH` (PASS) | **PASS** | C1..C4/C6 parity (HOLD_V1V2) |
| 6 | C6: Conservación `i128 E8` y `CycleFlush` (`drift==0`, `deadlocks==0`, `0 D_liq`) | drift==0, deadlocks==0, 0 D_liq corr., V41_28H OK | `drift=0, dl=0, dliq_corr=0` (PASS) | `drift=0, dl=0, V41=True` (PASS) | **PASS** | 100% portafolios V1 y V2 |

### 6.2 Decisión Independiente `Baby Immunity` -> **`KEEP_30M`** (`T_baby = 30m`)

- **Decisión congelada para `T_baby`**: **`KEEP_30M`** (`T_baby = 30m`). Evaluación independiente sobre las 4 condiciones de reversión, flujo post-flush, liquidez y MTM/Calmar en Sección 4.3.

### 6.3 Trazabilidad `Ecuación -> Función:Línea` (`scripts/research/lab_v42_v1v2_hyper1200_cert.py`) y Resumen `--self-test`

| Concepto / Ecuación | Descripción | Función | Ubicación Verificada |
| --- | --- | --- | --- |
| `div_trunc` | Signed i128 truncating division toward zero | `div_trunc` (`L184`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:184`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L184) |
| `notional_e8` | Exact E8 notional div_trunc(px * qty, E8) | `notional_e8` (`L194`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:194`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L194) |
| `gross_e8` | Exact E8 signed gross PnL | `gross_e8` (`L199`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:199`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L199) |
| `leg_fee_e8 / slippage_fee_e8` | Conservative ceiling VIP-0 & slippage fee in E8 | `slippage_fee_e8` (`L229`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:229`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L229) |
| `eff_clip_e8` | Effective 21/64 W_op clip in E8 | `eff_clip_e8` (`L235`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:235`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L235) |
| `compute_max_stub_cost_e8` | Hyper1200 cap max(15% * avg_win, 12.00 bps * W_op) | `compute_max_stub_cost_e8` (`L387`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:387`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L387) |
| `cost_eval_sim_e8` | Mid-price Taker 5.5bp unrealized exit cost | `cost_eval_sim_e8` (`L417`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:417`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L417) |
| `bbo_from_mid_spread_e8` | Executable BBO (bid_e8, ask_e8) from mid & spread_bps | `bbo_from_mid_spread_e8` (`L400`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:400`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L400) |
| `cost_eval_rust_exact_e8` | Rust-parity BBO position_mtm_e8 cost (ignores fee_in & funding) | `cost_eval_rust_exact_e8` (`L427`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:427`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L427) |
| `cost_eval_roundtrip_e8` | Round-trip exit cost including entry_fee_e8 & accrued_funding_e8 | `cost_eval_roundtrip_e8` (`L448`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:448`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L448) |
| `eval_hyper1200_point` | Single-point causal Hyper1200 gate (FR<15%, closed_qty==0, age>30m) | `eval_hyper1200_point` (`L470`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:470`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L470) |
| `apply_hyper1200_e8` | Causal E8 Hyper1200 cohort counterfactual evaluator | `apply_hyper1200_e8` (`L2384`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:2384`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L2384) |
| `is_protected_baby_red` | Parameterized Baby Immunity (age < T_baby & uPnL > -250 bps) | `is_protected_baby_red` (`L561`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:561`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L561) |
| `theta_v1_bps` | CycleFlush V1 loss-tolerance schedule (1500 [24..36h) -> 3500 @ 56h) | `theta_v1_bps` (`L576`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:576`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L576) |
| `theta_v2_bps` | CycleFlush V2 loss-tolerance schedule (1000 @ 24h -> 3500 @ 49h) | `theta_v2_bps` (`L587`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:587`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L587) |
| `compute_cycle_settlement` | CycleFlush V1/V2 HWM + NET_50_50 + Liq-Debt Carve-Out + odd //2 | `compute_cycle_settlement` (`L634`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:634`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L634) |
| `CycleLedgerE8.settle_cycle_flush` | Stateful E8 CycleFlush ledger (AntiStub->G_c, Liq->D_liq) | `CycleLedgerE8.settle_cycle_flush` (`L741`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:741`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L741) |
| `simulate_cycle_v1v2_on_cut` | Chronological CycleFlush V1/V2 simulator on cut | `simulate_cycle_v1v2_on_cut` (`L3251`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:3251`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L3251) |
| `lookup_prior` | Strictly causal pulse lookup (ts_obs < eval_ts_ns) | `lookup_prior` (`L928`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:928`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L928) |
| `compute_avg_win_e8` | Strictly causal avg_win_e8 (close_ts_ns < eval_ts_ns) | `compute_avg_win_e8` (`L2318`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:2318`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L2318) |
| `build_exact_clock_dedup_timeline` | 5-segment nanosecond clock dedup (overlap_ns==0, gap_ns==0) | `build_exact_clock_dedup_timeline` (`L1668`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:1668`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L1668) |
| `load_vault / prepare_normalized_records` | Sealed JSONL loader & VolCap B1 record normalizer | `prepare_normalized_records` (`L2057`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:2057`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L2057) |
| `run_self_tests / test_12_self_ast_audit` | 12 deterministic closed-form & AST self-tests | `run_self_tests` (`L7172`) | [`scripts/research/lab_v42_v1v2_hyper1200_cert.py:7172`](../scripts/research/lab_v42_v1v2_hyper1200_cert.py#L7172) |

#### Certificación `--self-test` (`12/12 PASS`)

| # | Prueba Determinista / Causal / AST | Estado |
| ---: | --- | :---: |
| 1 | `1. compute_max_stub_cost_e8 parity (tiers, W_op<W_0, aw<=0, None, div_trunc)` | **PASS** |
| 2 | `2. cost_eval_sim_e8 vs cost_eval_rust_exact_e8 (BBO) vs cost_eval_roundtrip_e8` | **PASS** |
| 3 | `3. eval_hyper1200_point boundary guards (FR=15% vs 14.9999%, closed_qty=1, age=30m vs +1ns)` | **PASS** |
| 4 | `4. Micro-dust ($0.26 @ -601.4bp) rescue vs V1/V2 reject & heavy stub reject` | **PASS** |
| 5 | `5. CycleFlush V1 & V2 conservation (drift==0, odd rem_surplus//2) & HWM lock` | **PASS** |
| 6 | `6. Negative PruneAntiStub -> G_c routing (never D_liq), Liq -> D_liq, HWM` | **PASS** |
| 7 | `7. Baby Immunity T_baby in {30..120}m guards & strict decoupling from Hyper1200` | **PASS** |
| 8 | `8. Live disk parity: 86.084732h 5-seg dedup, V41_28H (p=1692), V40_38H_B1 (3179/11)` | **PASS** |
| 9 | `9. Friction monotonicity (slippage_fee_e8 ceil, 0 >= 5 >= 10 bps Long & Short, V1 & V2)` | **PASS** |
| 10 | `10. Plateau [100k,120k,140k] monotonicity & V1/V2 theta schedule symmetry` | **PASS** |
| 11 | `11. Future-mutation causality (Hyper1200, lookup_prior, avg_win, CycleFlush, Baby)` | **PASS** |
| 12 | `12. Self-AST audit (UTF-8 no-BOM, LF-only, 0 net imports/calls, 0 symbol literals)` | **PASS** |

### 6.4 Blueprint Mínimo de Implementación Futura en Rust (`NO EJECUTADO EN src/`)

- **Compuertas congeladas**: `V1/V2 + Hyper1200 = HOLD_V1V2` | `Baby Immunity = KEEP_30M` (`T_baby = 30m`).
1. **`src/` SIN CAMBIOS (`HOLD_V1V2`)**: No desplegar la actualización en `src/` mientras `GO_UPDATE_V1V2` no sea aprobado.
2. **Conservación Leyes D**: Todos los archivos auditados permanecen intactos (`<= 350` L, `3` deps en `Cargo.toml`, `0` allocs nuevas, `0` `unwrap`/`expect`/`panic!`, `0` tokens purgados).
3. **`BABY_IMMUNITY_MAX_AGE_NS` (`src/domain/cycle_flush_types.rs:12`)**: Mantener intacto en `30 * NS_PER_MIN` (`30m`), preservando disyunción total frente a `STUB_MIN_AGE_NS` (`>30m`).
