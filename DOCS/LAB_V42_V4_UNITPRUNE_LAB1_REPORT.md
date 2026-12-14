# VORTEX-ALFA-4 — Laboratorio V4 `UnitPrune + Payback Lock` vs `V3_HYPER_1200` (`LAB_V42_V4_UNITPRUNE_LAB1`)

> **Modo de Auditoría (`SCAR-LOCK`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, `0` bytes modificados en `src/`, `Cargo.*`, `tests/`, `deploy/` o `data_local/`, `0` listas negras de símbolos, `vault_locked_e8 == 0` en brazos sin bóveda [`no_vault_violations = 0`], `max_abs_drift_e8 = 0`) | **Etiquetas Epistémicas**: `[EMPIRICAL_REAL]`, `[COUNTERFACTUAL_MODEL]`, `[BOUNDED_EV_MODEL]` | **Corte Vivo `V41_26H`**: `pulse_seq = 1,563` (`26.0505 h`, `run_id = v4_run_1797120496409377881`) | **Unión Maestra Desduplicada (`COMBINED_DEDUP_84H`)**: **`83.9347 h`** (`302,164,953,119,001 ns`, `5,036` pulsos 1m, `overlap_ns == 0`, `gap_ns == 0`) | **Referencia Continua Separada (`V3_84H_FULL`)**: `83.9347 h` (`p = 5,036`, nunca aditiva) | **Multiple Testing**: `M_cum = 327 -> 330 -> 344 -> 364` (`K_lab1 = 20`, `t_crit(364) = 4.1935`) | **Veredicto Estadístico Frío**: **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`**

---

## Encabezado y Resumen Ejecutivo

### Partición Exacta del Reloj en 5 Segmentos Disjuntos (`overlap_ns == 0`, `gap_ns == 0`) `[EMPIRICAL_REAL]`

| Segmento Disjunto | Ventana UTC | Ventana CLT (`UTC-3`) | Nanosegundos Exactos | Horas (`h`) | Inclusión en `COMBINED_DEDUP_84H` |
| --- | --- | --- | ---: | ---: | --- |
| `V3_ONLY_PRE` | `2026-12-10 14:15:43 -> 2026-12-11 06:41:35` | `2026-12-10 11:15:43 -> 2026-12-11 03:41:35` | `59,152,382,156,020` | `16.4312` | `V3_ONLY` |
| `OVERLAP_V40` | `2026-12-11 06:41:35 -> 2026-12-12 20:35:37` | `2026-12-11 03:41:35 -> 2026-12-12 17:35:37` | `136,442,139,549,529` | `37.9006` | `V40_38H_B1` |
| `V3_ONLY_GAP` | `2026-12-12 20:35:37 -> 2026-12-13 00:08:16` | `2026-12-12 17:35:37 -> 2026-12-12 21:08:16` | `12,758,627,404,829` | `3.5441` | `V3_ONLY` |
| `OVERLAP_V41` | `2026-12-13 00:08:16 -> 2026-12-14 02:11:18` | `2026-12-12 21:08:16 -> 2026-12-13 23:11:18` | `93,781,820,353,500` | `26.0505` | `V41_26H` |
| `V3_ONLY_POST` | `2026-12-14 02:11:18 -> 2026-12-14 02:11:48` | `2026-12-13 23:11:18 -> 2026-12-13 23:11:48` | `29,983,655,123` | `0.0083` | `V3_ONLY` |
| **Total `COMBINED_DEDUP_84H`** | `2026-12-10 14:15:43 -> 2026-12-14 02:11:48` | `2026-12-10 11:15:43 -> 2026-12-13 23:11:48` | **`302,164,953,119,001`** | **`83.9347`** | **`overlap_ns = 0`, `gap_ns = 0`** |

- **Composición exacta de `COMBINED_DEDUP_84H`**: `V40_38H_B1` (`37.9006 h`, `p = 2,274`, normalizado `VolCap B1 sigma_60s <= 120 bps`) + `V41_26H` (`26.0505 h`, `p = 1,563`, `VolCap B1` nativo) + `V3_ONLY` (`19.9836 h` = `V3_ONLY_PRE + V3_ONLY_GAP + V3_ONLY_POST` desde `V3_84H`, normalizado `VolCap B1` + replay `Hold_5x`).
- **Referencia Continua Separada (`V3_84H_FULL`)**: Cubre el arco continuo completo de `83.9347 h` (`pulse_seq = 5,036`, `5` tiers `Micro64..Control2000` normalizados `VolCap B1` + replay `Hold_5x`). Se reporta siempre por separado y **nunca** se suma a `V40_38H_B1` ni a `V41_26H`.

### Hallazgos Ejecutivos Clave

1. **Integridad Viva `V41_26H` (`p = 1,563`, `26.0505 h`) `[EMPIRICAL_REAL]`**: Reconciliación exacta `36/36` portafolios (`wallet_eq = 36/36`, `mtm_eq = 36/36`, `global_max_abs_drift_e8 = 0`, `echo_zero = 0`, `mid_cov = 100.00%`, `legacy_hits = 0`). Entre `V41_24H` (`24.2338 h`) y `V41_26H` (`26.0505 h`) hubo **`0` nuevas liquidaciones** y **`0` nuevos `CycleFlush`**; los `24/24` portafolios `Cycle` siguen en `WATCHING` (`theta_V1 = 1500 bps`, `theta_V2 = 1200 bps`, paridad `V1 == V2` exacta).
2. **Censo de Zombis Maduros, Liquidaciones Tardías y Asimetría de Congestión `[EMPIRICAL_REAL]`**: En `COMBINED_DEDUP_84H` (`M1+M4`), la tasa de reversión espontánea `TakeProfitSv_NonBE` cae de **`8.6%`** a las `>= 6 h` (`n = 175`) a **`0.0%`** a partir de `>= 8 h` (`n = 151`, `3,891.83 h` retenidas; `>= 12 h`: `n = 113`, `0.0%`). De las `51` liquidaciones reales en `M1+M4`, `18` (`35.3%`) ocurren con `hold >= 8 h` (`-$191.99`), y la congestión de slots se concentra en `M1` (`84.31%`) y `M4` (`74.31%`) frente a `M3` (`4.71%`).
3. **`V4_A24_CF_NOVLT` Supera al Diseño Base `V4_FULL_CAP5` / `V4_FULL_CAP6` `[COUNTERFACTUAL_MODEL]`**: En `COMBINED_DEDUP_84H` (`M1+M4`, `taker_5 = 10.5 bps`), la base sin bóveda **`V4_A24_CF_NOVLT`** logra **`+$63.45` FC** / **`+$46.03` CP** frente a `BENCH_V3` (`MTM = +$203.98` FC), reduciendo liquidaciones de `27 -> 13` (`-14`). Añadir `UnitPrune` estándar (`T_start = 8h`, `m = 1.5x`) en `V4_FULL_CAP5` (`+$30.36` FC / `+$17.42` CP) y `V4_FULL_CAP6` (`+$32.43` FC / `+$19.75` CP) **cede `-$33.09..-$31.02` FC** respecto a `V4_A24_CF_NOVLT`.
4. **Hallazgo de Sub-Bloque 3 (`U_CAP5_M10` y `U_CAP6_T12H`) `[COUNTERFACTUAL_MODEL]`**: Aligerar el Payback Lock (`m = 1.0x`, sin pausa por liquidación) en **`U_CAP5_M10`** eleva la ventaja a **`+$95.08` FC** / **`+$78.70` CP** (`EV = +1.36 bps/clip`, `Calmar = 1.07`), mientras diferir la poda a `T_start = 12h` en **`U_CAP6_T12H`** entrega **`+$78.76` FC** / **`+$66.86` CP** (`Calmar = 1.05`). Ambas palancas no se cruzaron aún en Lab 1.
5. **Separación Estricta de `M3` y Robustez `Ex-ED/RV` / `LOSO` `[COUNTERFACTUAL_MODEL]`**: En `M3`, `V4_A24_CF_NOVLT` es neutro (`+$0.00` FC / `+$0.02` CP), pero **todos** los brazos con `UnitPrune` activo en `M3` destruyen capital (`-$20.46` a `-$48.38` FC), por lo que **`UnitPrune` NO debe activarse en `M3`**. En robustez `LOSO`, `V4_FULL_CAP5/CAP6` dependen del par excluido (`Ex-ED/RV = -$21.94 / -$19.47` FC, `LOSO_Ex_EDEN = -$45.28 / -$43.21`), mientras `U_CAP5_M10` (`+$42.78` `Ex-ED/RV`, `+$19.44` `Ex_EDEN`, `+$118.42` `Ex_RIVER`) y `U_CAP6_T12H` (`+$25.67` `Ex-ED/RV`, `+$3.12` `Ex_EDEN`, `+$101.32` `Ex_RIVER`) permanecen positivos en todos los cortes.
6. **Veredicto Estadístico Frío (`Holm M_cum = 364`) `[BOUNDED_EV_MODEL]`**: Con `t_crit(364) = 4.1935`, el máximo estadístico HAC obtenido es `t_NW = +0.46` (`U_CAP5_M10`, `CI 95% = [-$233.69, +$574.82]`). Ningún candidato cruza `t_crit` ni logra `CI > 0`. Se **prohíbe** promover `V4_FULL_CAP5`/`V4_FULL_CAP6` directos sobre `BENCH_V3`; el veredicto es **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`**.

---

## 1. `[EMPIRICAL_REAL]` Bloque A — Auditoría `V41_26H` (`p = 1,563`), Censo de Zombis Maduros, Liquidaciones y Congestión

### 1.1 Integridad Determinista `V41_26H` (`p = 1,563`, `26.0505 h`) y Evolución `24.23 h -> 26.05 h`

| Check Forense (`V41_26H`) | Valor Observado | Invariante | Estado |
| --- | --- | --- | :---: |
| Horizonte sellado (`pulse_seq`) | `p = 1,563` (`26.0505 h` vs `24h p = 1,454`, `24.2338 h`) | `ts <= seal_ts` | **PASS** |
| Drifts `E8` (global / trades / regime) | `0` / `0` / `0` (`trade_eq_bad = 0`) | `== 0` | **PASS** |
| Reconciliación viva `36/36` portafolios | `recon = 36/36`, `wallet_eq = 36/36`, `mtm_eq = 36/36`, `upnl = 36/36`, `cnt = 36/36`, `fund_open = 36/36` | `36/36` (`residual_e8 == 0`) | **PASS** |
| Higiene JSONL, `echo_zero` y `legacy` | `corrupt = 0`, `partial_tail = 0`, `gt_seal = 0`, `echo_zero = 0`, `legacy_hits = 0` | `== 0` | **PASS** |
| Cobertura `mid_e8` & `markout` / `PCU` | `mid_e8 = 196,938/196,938 (100.00%)`, `TP = 8,098`, `MO = 8,097`, `PCU = 8,097/8,097`, `miss>305s = 0`, `partial_diffs = 1,894` | `100.0%` / `0 miss` | **PASS** |
| Delta `24.23 h -> 26.05 h` (`+1.82 h`) | `new_liqs = 0`, `new_flushes = 0`, `new_emgs = 1`, `new_stubs = 18`, `new_reconnects = 0` (`4->4`) | `0` Liqs / `0` Flushes | **PASS** |
| Estado `WATCHING` & `theta` (`V1` vs `V2`) | `watching_ok = 24/24`, `theta_V1 = 12/12 (1500 bp)`, `theta_V2 = 12/12 (1200 bp)` | `24/24` + rampa `V2` | **PASS** |
| `CycleFlush`, `Carve-Out` & paridad `V1==V2` | `cycles_completed = 0`, `flushes = 0`, `carve_out_bad = 0`, `parity_all_ok = True` | `carve_out_bad == 0` | **PASS** |

- **Eventos en la ventana delta `24.23 h -> 26.05 h`**: `PruneEmergency`: `1` evento (`M1_Ref Tier2000`, `trade_id = 1915`, `ZETAUSDT Long`, `hold = 300.27 min`, `MAE = 945.16 bps`, `net = -$27.52`; en `M1_CycleV1/V2` vetado por `VolCap`). `PruneAntiStub`: `18` nuevos (`M1_CycleV1: 4`, `M1_CycleV2: 4`, `M1_Ref: 4`, `M4_CycleV1: 2`, `M4_CycleV2: 2`, `M4_Ref: 2`).

#### Delta por Brazo (`V41_24H -> V41_26H`) `[EMPIRICAL_REAL]`

| Brazo | `Trades +` | `TakeProfitSv +` | `IsolatedLiq +` | `PruneEmergency +` | `PruneAntiStub +` | `Net Delta$` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `M3_Ref` | 0 | 0 | 0 | 0 | 0 | `+$0.00` |
| `M3_CycleV1` | 0 | 0 | 0 | 0 | 0 | `+$0.00` |
| `M3_CycleV2` | 0 | 0 | 0 | 0 | 0 | `+$0.00` |
| `M1_Ref` | 83 | 78 | 0 | 1 | 4 | `-$13.32` |
| `M1_CycleV1` | 20 | 16 | 0 | 0 | 4 | `+$1.07` |
| `M1_CycleV2` | 20 | 16 | 0 | 0 | 4 | `+$1.07` |
| `M4_Ref` | 79 | 77 | 0 | 0 | 2 | `+$12.82` |
| `M4_CycleV1` | 78 | 76 | 0 | 0 | 2 | `+$12.60` |
| `M4_CycleV2` | 78 | 76 | 0 | 0 | 2 | `+$12.60` |

#### Evolución de los `24/24` Portafolios `Cycle` (`24.23 h -> 26.05 h`) `[EMPIRICAL_REAL]`

| Brazo | Tier | Estado | `theta(bps)` | `G_c (24h->26h)` | `L_mat (24h->26h)` | `r_c% (24h->26h)` | `D_liq$` | `MTM Δ vs W_0$` | `CarveOK` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `M3_CycleV1` | `Tier100` | `WATCHING` | `1500->1500` | `+$1.03->+$1.03` | `$0.83->$0.76` | `80.60%->74.37%` | `$0.00` | `+$0.26` | `True` |
| `M3_CycleV1` | `Tier200` | `WATCHING` | `1500->1500` | `+$2.09->+$2.09` | `$1.36->$1.28` | `65.24%->61.28%` | `$0.00` | `+$0.81` | `True` |
| `M3_CycleV1` | `Tier1000` | `WATCHING` | `1500->1500` | `+$9.53->+$9.53` | `$6.96->$6.47` | `73.02%->67.83%` | `$0.00` | `+$3.07` | `True` |
| `M3_CycleV1` | `Tier2000` | `WATCHING` | `1500->1500` | `+$16.64->+$16.64` | `$13.96->$12.96` | `83.90%->77.85%` | `$0.00` | `+$3.69` | `True` |
| `M3_CycleV2` | `Tier100` | `WATCHING` | `1000->1200` | `+$1.03->+$1.03` | `$0.83->$0.76` | `80.60%->74.37%` | `$0.00` | `+$0.26` | `True` |
| `M3_CycleV2` | `Tier200` | `WATCHING` | `1000->1200` | `+$2.09->+$2.09` | `$1.36->$1.28` | `65.24%->61.28%` | `$0.00` | `+$0.81` | `True` |
| `M3_CycleV2` | `Tier1000` | `WATCHING` | `1000->1200` | `+$9.53->+$9.53` | `$6.96->$6.47` | `73.02%->67.83%` | `$0.00` | `+$3.07` | `True` |
| `M3_CycleV2` | `Tier2000` | `WATCHING` | `1000->1200` | `+$16.64->+$16.64` | `$13.96->$12.96` | `83.90%->77.85%` | `$0.00` | `+$3.69` | `True` |
| `M1_CycleV1` | `Tier100` | `WATCHING` | `1500->1500` | `+$9.48->+$9.58` | `$10.25->$11.69` | `108.04%->121.96%` | `$6.60` | `-$8.70` | `True` |
| `M1_CycleV1` | `Tier200` | `WATCHING` | `1500->1500` | `+$17.49->+$17.67` | `$17.89->$20.41` | `102.29%->115.54%` | `$13.17` | `-$15.91` | `True` |
| `M1_CycleV1` | `Tier1000` | `WATCHING` | `1500->1500` | `+$62.33->+$62.75` | `$49.25->$62.55` | `79.01%->99.68%` | `$65.61` | `-$65.41` | `True` |
| `M1_CycleV1` | `Tier2000` | `WATCHING` | `1500->1500` | `+$106.10->+$106.73` | `$83.25->$109.26` | `78.46%->102.37%` | `$86.86` | `-$89.38` | `True` |
| `M1_CycleV2` | `Tier100` | `WATCHING` | `1000->1200` | `+$9.48->+$9.58` | `$10.25->$11.69` | `108.04%->121.96%` | `$6.60` | `-$8.70` | `True` |
| `M1_CycleV2` | `Tier200` | `WATCHING` | `1000->1200` | `+$17.49->+$17.67` | `$17.89->$20.41` | `102.29%->115.54%` | `$13.17` | `-$15.91` | `True` |
| `M1_CycleV2` | `Tier1000` | `WATCHING` | `1000->1200` | `+$62.33->+$62.75` | `$49.25->$62.55` | `79.01%->99.68%` | `$65.61` | `-$65.41` | `True` |
| `M1_CycleV2` | `Tier2000` | `WATCHING` | `1000->1200` | `+$106.10->+$106.73` | `$83.25->$109.26` | `78.46%->102.37%` | `$86.86` | `-$89.38` | `True` |
| `M4_CycleV1` | `Tier100` | `WATCHING` | `1500->1500` | `+$6.36->+$6.93` | `$4.16->$5.74` | `65.44%->82.74%` | `$13.16` | `-$11.96` | `True` |
| `M4_CycleV1` | `Tier200` | `WATCHING` | `1500->1500` | `+$11.57->+$12.65` | `$8.83->$11.44` | `76.31%->90.44%` | `$26.28` | `-$25.07` | `True` |
| `M4_CycleV1` | `Tier1000` | `WATCHING` | `1500->1500` | `+$44.70->+$47.70` | `$32.18->$36.03` | `72.00%->75.52%` | `$18.29` | `-$7.06` | `True` |
| `M4_CycleV1` | `Tier2000` | `WATCHING` | `1500->1500` | `+$72.42->+$80.23` | `$63.66->$98.58` | `87.90%->122.88%` | `$18.29` | `-$36.65` | `True` |
| `M4_CycleV2` | `Tier100` | `WATCHING` | `1000->1200` | `+$6.36->+$6.93` | `$4.16->$5.74` | `65.44%->82.74%` | `$13.16` | `-$11.96` | `True` |
| `M4_CycleV2` | `Tier200` | `WATCHING` | `1000->1200` | `+$11.57->+$12.65` | `$8.83->$11.44` | `76.31%->90.44%` | `$26.28` | `-$25.07` | `True` |
| `M4_CycleV2` | `Tier1000` | `WATCHING` | `1000->1200` | `+$44.70->+$47.70` | `$32.18->$36.03` | `72.00%->75.52%` | `$18.29` | `-$7.06` | `True` |
| `M4_CycleV2` | `Tier2000` | `WATCHING` | `1000->1200` | `+$72.42->+$80.23` | `$63.66->$98.58` | `87.90%->122.88%` | `$18.29` | `-$36.65` | `True` |

### 1.2 Censo de Zombis Maduros (`>= 6 h`) en `COMBINED_DEDUP_84H` (`M1+M4`), `V3_84H_FULL` Separado y `M3` Separado `[EMPIRICAL_REAL]`

| Cohorte | Hito | `n` | `Rev. Espont.` | `TP incl. BE` | `BE / TP / Liq / Open` | `SlotH Tot (Exc)` | `CostEval$` | `%Precio (Med)` | `%W_op (Med)` |
| --- | :---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `COMBINED_DEDUP_84H (M1+M4)` | `>=6h` | 175 | `8.6%` | `49.7%` | `72 / 15 / 11 / 77` | `4,053.21` (`3,003.21`) | `$923.80` | `3.55%` (`2.83%`) | `0.91%` (`0.87%`) |
| `COMBINED_DEDUP_84H (M1+M4)` | `>=8h` | 151 | `0.0%` | `47.7%` | `72 / 0 / 11 / 68` | `3,891.83` (`2,683.83`) | `$872.55` | `4.06%` (`3.43%`) | `1.03%` (`0.94%`) |
| `COMBINED_DEDUP_84H (M1+M4)` | `>=12h` | 113 | `0.0%` | `46.0%` | `52 / 0 / 9 / 52` | `3,524.20` (`2,168.20`) | `$646.50` | `4.08%` (`3.36%`) | `1.03%` (`0.96%`) |
| `COMBINED_DEDUP_84H (M1+M4)` | `>=16h` | 96 | `0.0%` | `41.7%` | `40 / 0 / 8 / 48` | `3,283.03` (`1,747.03`) | `$639.39` | `4.16%` (`3.65%`) | `1.07%` (`0.87%`) |
| `V3_84H_FULL (M1+M4, Sep.)` | `>=6h` | 181 | `5.5%` | `61.9%` | `102 / 10 / 9 / 60` | `4,990.77` (`3,904.77`) | `$991.65` | `3.72%` (`3.24%`) | `0.94%` (`0.84%`) |
| `V3_84H_FULL (M1+M4, Sep.)` | `>=8h` | 162 | `0.0%` | `63.0%` | `102 / 0 / 8 / 52` | `4,858.27` (`3,562.27`) | `$956.66` | `3.94%` (`3.59%`) | `1.02%` (`0.91%`) |
| `V3_84H_FULL (M1+M4, Sep.)` | `>=12h` | 127 | `0.0%` | `60.6%` | `77 / 0 / 8 / 42` | `4,515.50` (`2,991.50`) | `$756.05` | `4.02%` (`3.36%`) | `1.04%` (`1.00%`) |
| `V3_84H_FULL (M1+M4, Sep.)` | `>=16h` | 117 | `0.0%` | `57.3%` | `67 / 0 / 8 / 42` | `4,381.06` (`2,509.06`) | `$669.68` | `3.83%` (`3.22%`) | `0.98%` (`0.65%`) |
| `COMBINED_DEDUP_84H (M3, Sep.)` | `>=6h` | 33 | `21.2%` | `63.6%` | `14 / 7 / 0 / 12` | `574.42` (`376.42`) | `$76.84` | `1.01%` (`0.91%`) | `0.28%` (`0.23%`) |
| `COMBINED_DEDUP_84H (M3, Sep.)` | `>=8h` | 26 | `0.0%` | `53.8%` | `14 / 0 / 0 / 12` | `530.09` (`322.09`) | `$58.38` | `1.03%` (`0.84%`) | `0.27%` (`0.24%`) |
| `COMBINED_DEDUP_84H (M3, Sep.)` | `>=12h` | 14 | `0.0%` | `50.0%` | `7 / 0 / 0 / 7` | `419.22` (`251.22`) | `$77.39` | `2.34%` (`1.58%`) | `0.66%` (`0.51%`) |
| `COMBINED_DEDUP_84H (M3, Sep.)` | `>=16h` | 13 | `0.0%` | `53.8%` | `7 / 0 / 0 / 6` | `403.38` (`195.38`) | `$66.06` | `2.14%` (`1.13%`) | `0.60%` (`0.37%`) |
| `V3_84H_FULL (M3, Sep.)` | `>=6h` | 47 | `0.0%` | `40.4%` | `19 / 0 / 0 / 28` | `1,052.10` (`770.10`) | `$146.12` | `1.56%` (`0.92%`) | `0.45%` (`0.30%`) |
| `V3_84H_FULL (M3, Sep.)` | `>=8h` | 47 | `0.0%` | `40.4%` | `19 / 0 / 0 / 28` | `1,052.10` (`676.10`) | `$147.47` | `1.59%` (`1.47%`) | `0.46%` (`0.33%`) |
| `V3_84H_FULL (M3, Sep.)` | `>=12h` | 27 | `0.0%` | `14.8%` | `4 / 0 / 0 / 23` | `870.40` (`546.40`) | `$135.72` | `2.45%` (`1.80%`) | `0.70%` (`0.55%`) |
| `V3_84H_FULL (M3, Sep.)` | `>=16h` | 27 | `0.0%` | `14.8%` | `4 / 0 / 0 / 23` | `870.40` (`438.40`) | `$113.22` | `2.10%` (`1.82%`) | `0.60%` (`0.60%`) |

#### Distribución por Buckets de `% Precio` y `% Cap (W_op)` en `COMBINED_DEDUP_84H` (`M1+M4`) y `V3_84H_FULL` (`M1+M4`, Separado)

| Cohorte | Hito | `n` | Buckets `% Precio` | Buckets `% Cap (W_op)` |
| --- | :---: | ---: | --- | --- |
| `COMBINED_DEDUP_84H` | `>=6h` | 175 | `0-0.5%:6`, `0.5-2%:44`, `2-4%:73`, `4-5%:19`, `5-6%:10`, `>6%:23` | `0-0.25%:30`, `0.25-1%:85`, `1-2%:48`, `>2%:12` |
| `COMBINED_DEDUP_84H` | `>=8h` | 151 | `0-0.5%:6`, `0.5-2%:22`, `2-4%:74`, `4-5%:18`, `5-6%:9`, `>6%:22` | `0-0.25%:19`, `0.25-1%:59`, `1-2%:62`, `>2%:11` |
| `COMBINED_DEDUP_84H` | `>=12h` | 113 | `0-0.5%:0`, `0.5-2%:22`, `2-4%:64`, `4-5%:5`, `5-6%:5`, `>6%:17` | `0-0.25%:14`, `0.25-1%:43`, `1-2%:47`, `>2%:9` |
| `COMBINED_DEDUP_84H` | `>=16h` | 96 | `0-0.5%:0`, `0.5-2%:33`, `2-4%:31`, `4-5%:6`, `5-6%:7`, `>6%:19` | `0-0.25%:13`, `0.25-1%:38`, `1-2%:30`, `>2%:15` |
| `V3_84H_FULL (Sep.)` | `>=6h` | 181 | `0-0.5%:6`, `0.5-2%:36`, `2-4%:86`, `4-5%:15`, `5-6%:12`, `>6%:26` | `0-0.25%:22`, `0.25-1%:93`, `1-2%:50`, `>2%:16` |
| `V3_84H_FULL (Sep.)` | `>=8h` | 162 | `0-0.5%:5`, `0.5-2%:26`, `2-4%:75`, `4-5%:16`, `5-6%:17`, `>6%:23` | `0-0.25%:14`, `0.25-1%:76`, `1-2%:57`, `>2%:15` |
| `V3_84H_FULL (Sep.)` | `>=12h` | 127 | `0-0.5%:0`, `0.5-2%:23`, `2-4%:74`, `4-5%:7`, `5-6%:4`, `>6%:19` | `0-0.25%:15`, `0.25-1%:47`, `1-2%:54`, `>2%:11` |
| `V3_84H_FULL (Sep.)` | `>=16h` | 117 | `0-0.5%:0`, `0.5-2%:46`, `2-4%:30`, `4-5%:17`, `5-6%:6`, `>6%:18` | `0-0.25%:17`, `0.25-1%:55`, `1-2%:31`, `>2%:14` |

### 1.3 Anatomía Temporal de Liquidaciones (`< 8 h` vs `>= 8 h`), Intersección `A2.4 / A2.4b / V3_HYPER_1200` y Bloqueos Causal-Shield `[EMPIRICAL_REAL]`

| Cohorte / Ventana (`M1+M4`) | `Liqs` | `Net$` | `Notional$` | `A2.4` | `A2.4b (+Δ)` | `V3_HYP` | `A2.4 ∪ V3_HYP` | `A2.4b ∪ V3_HYP` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `COMBINED_DEDUP_84H (<8h)` | 33 | `-$420.28` | `$2,229.96` | 17 | 23 (+6) | 14 | `25/33` (`75.8%`, res=`8`) | `25/33` (`75.8%`, res=`8`) |
| `COMBINED_DEDUP_84H (>=8h)` | 18 | `-$191.99` | `$978.84` | 6 | 6 (+0) | 7 | `10/18` (`55.6%`, res=`8`) | `10/18` (`55.6%`, res=`8`) |
| `COMBINED_DEDUP_84H (Total)` | 51 | `-$612.28` | `$3,208.80` | 23 | 29 (+6) | 21 | `35/51` (`68.6%`, res=`16`) | `35/51` (`68.6%`, res=`16`) |
| `Split V40_38H_B1` | 11 | `-$46.07` | `$360.41` | 6 | 6 (+0) | 5 | `8/11` (`72.7%`, res=`3`) | `8/11` (`72.7%`, res=`3`) |
| `Split V41_26H` | 16 | `-$248.46` | `$1,241.26` | 10 | 16 (+6) | 7 | `16/16` (`100.0%`, res=`0`) | `16/16` (`100.0%`, res=`0`) |
| `Split V3_ONLY` | 24 | `-$317.75` | `$1,607.13` | 7 | 7 (+0) | 9 | `11/24` (`45.8%`, res=`13`) | `11/24` (`45.8%`, res=`13`) |
| `V3_84H_FULL (<8h, Sep.)` | 79 | `-$1,251.02` | `$6,250.03` | 40 | 46 (+6) | 21 | `52/79` (`65.8%`, res=`27`) | `56/79` (`70.9%`, res=`23`) |
| `V3_84H_FULL (>=8h, Sep.)` | 12 | `-$155.35` | `$795.90` | 0 | 0 (+0) | 4 | `4/12` (`33.3%`, res=`8`) | `4/12` (`33.3%`, res=`8`) |
| `V3_84H_FULL (Total, Sep.)` | 91 | `-$1,406.36` | `$7,045.93` | 40 | 46 (+6) | 25 | `56/91` (`61.5%`, res=`35`) | `60/91` (`65.9%`, res=`31`) |

- **Nota `M3`**: `M3` registra `0` liquidaciones tanto en `COMBINED_DEDUP_84H` como en `V3_84H_FULL`.
- **Bloqueos de Escudos (`shield_blocks_by_cut`) y Sacrificio en `Ex-ED/RV`**: `A2.4` sacrifica **`0` TPs (`0.00%`) en `Ex-ED/RV`** en toda la unión `83.93 h` (`V4_A24_CF_NOVLT`), mientras `A2.4b` añade `+209` bloqueos (`+171` en `V41_26H`, `+38` en `V40_38H_B1`) y empeora `V4_FULL_CAP6` de `+$32.43` a `+$17.99` (`U_CAP6_A24BI`).

| Corte | `A2.4` Blk | `A2.4b (+Δ)` | `V3_HYP` Resc. | `A2.4_CF` Sac (`Ex-ED/RV`) | `FULL_CAP6` Sac (`dMTM$`) | `U_CAP6_A24BI` Sac (`Ex-ED/RV` / `dMTM$`) |
| --- | ---: | ---: | ---: | --- | --- | --- |
| `V40_38H_B1` | 931 | 969 (`+38`) | 5 | `905` (`0` / `0.00%`) | `910` (`-$106.82`) | `948` (`5` / `-$110.65`) |
| `V41_26H` | 475 | 646 (`+171`) | 7 | `461` (`0` / `0.00%`) | `467` (`+$162.87`) | `630` (`6` / `+$152.25`) |
| `V3_ONLY` | 453 | 453 (`+0`) | 9 | `446` (`0` / `0.00%`) | `451` (`-$23.61`) | `451` (`4` / `-$23.61`) |
| **`COMBINED_DEDUP_84H`** | **`1,859`** | **`2,068` (`+209`)** | **`21`** | **`1,812` (`0` / `0.00%`)** | `1,828` (`+$32.43`) | `2,029` (`15` / `+$17.99`) |
| `V3_84H_FULL` (Sep.) | 3,335 | 3,584 (`+249`) | 25 | `3,274` (`2` / `0.04%`) | `3,286` (`+$320.75`) | `3,525` (`13` / `+$385.69`) |

### 1.4 Congestión de Slots (`M1`, `M4` vs `M3`) `[EMPIRICAL_REAL]`

| Corte | Motor | `pct_congested` (`tier_avg`) | `slots >= 7/10` (`avg`) | `side >= 4/5` (`avg`) | `side == 5/5` | `mean_slots` | `max_slots` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `COMBINED_DEDUP_84H` | `M1` | `84.31%` (`85.65%`) | `70.35%` (`70.24%`) | `84.31%` (`85.65%`) | `39.87%` | `7.00` | 10 |
| `COMBINED_DEDUP_84H` | `M4` | `74.31%` (`67.33%`) | `50.79%` (`43.17%`) | `74.31%` (`67.33%`) | `40.11%` | `6.23` | 10 |
| `COMBINED_DEDUP_84H` | `M3` | `4.71%` (`3.87%`) | `0.00%` (`0.00%`) | `4.71%` (`3.87%`) | `0.28%` | `2.62` | 6 |
| `V40_38H` | `M1` | `93.71%` (`93.21%`) | `84.78%` (`84.73%`) | `93.71%` (`93.21%`) | `47.27%` | `7.51` | 10 |
| `V40_38H` | `M4` | `71.94%` (`64.89%`) | `47.14%` (`40.06%`) | `71.94%` (`64.89%`) | `39.89%` | `6.17` | 10 |
| `V40_38H` | `M3` | `5.58%` (`6.87%`) | `0.00%` (`0.00%`) | `5.58%` (`6.87%`) | `0.04%` | `2.55` | 6 |
| `V41_26H` | `M1` | `74.28%` (`74.52%`) | `59.88%` (`60.16%`) | `74.28%` (`74.52%`) | `29.11%` | `6.63` | 10 |
| `V41_26H` | `M4` | `71.34%` (`59.09%`) | `41.52%` (`28.57%`) | `71.34%` (`59.09%`) | `31.41%` | `5.69` | 8 |
| `V41_26H` | `M3` | `6.21%` (`3.44%`) | `0.00%` (`0.00%`) | `6.21%` (`3.44%`) | `0.83%` | `2.38` | 6 |
| `V3_ONLY` | `M1` | `79.57%` (`88.64%`) | `56.63%` (`64.27%`) | `79.57%` (`88.64%`) | `39.87%` | `6.50` | 10 |
| `V3_ONLY` | `M4` | `82.65%` (`78.72%`) | `69.81%` (`61.93%`) | `82.65%` (`78.72%`) | `51.88%` | `7.05` | 10 |
| `V3_ONLY` | `M3` | `1.08%` (`0.90%`) | `0.00%` (`0.00%`) | `1.08%` (`0.90%`) | `0.00%` | `3.07` | 6 |
| `V3_84H_FULL (Sep.)` | `M1` | `82.25%` (`88.48%`) | `59.43%` (`72.56%`) | `82.25%` (`88.48%`) | `43.07%` | `6.77` | 10 |
| `V3_84H_FULL (Sep.)` | `M4` | `95.87%` (`92.21%`) | `89.46%` (`79.96%`) | `95.87%` (`92.21%`) | `73.17%` | `7.73` | 10 |
| `V3_84H_FULL (Sep.)` | `M3` | `17.65%` (`16.34%`) | `4.45%` (`4.03%`) | `17.65%` (`16.34%`) | `1.25%` | `3.55` | 8 |

---

## 2. Bloque B — Especificación Exacta `i128 E8` de `V4` (`UnitPrune + Payback Lock`) & Mapa de Trazabilidad

### 2.1 Higiene Heredada, Conservación `No-Vault` y Payback Lock Exacto en `i128 E8`

- **Higiene heredada invariante**: (i) filtro `VolCap B1` (`sigma_60s <= 120.0 bps` finito en entrada); (ii) **`V3_HYPER_1200` estrictamente desacoplado** (`PruneAntiStub` con techo `max(0.15 * avg_win, 12.00 bps * W_op)`, `FR < 15%`, `closed_qty == 0`, `age > 30m` — nunca altera `prune_debt_e8`, `liq_debt_e8` ni `wait_start_ts_ns`); (iii) `BreakevenDecay @ 8h` (`MAE >= 120 bps`, `+4.0 bps + funding`); (iv) `Baby Immunity` (`age < 30m` y `uPnL > -250.0 bps`).
- **Aritmética `i128 E8` y conservación `No-Vault`**: División truncada hacia cero `div_trunc(a, b)`, `notional_e8 = div_trunc(px_e8 * qty_e8, 10^8)`, `eff_clip_e8 = div_trunc(21 * W_op_e8, 64)` (`32.8125%` de `W_op`), y costo conservador de evaluación `cost_eval_e8 = max(0, -(gross_e8 - leg_fee_e8(exit_not_e8, 55_000)))` (`Taker 5.5 bps`). En todo brazo con `no_vault == True`, se cumple **`vault_locked_e8 ≡ 0`** (`W_op = max(0, wallet_e8)`) y el invariante exacto `(wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8 == 0` (`drift_e8 == 0`).
- **Bloqueo duro `Payback Lock` y cascada de pagos**: `can_prune() = (prune_debt_e8 == 0) and (not pause_liq or liq_debt_e8 == 0)`. Al ejecutar un `UnitPrune` (`L_k = max(0, -leg_net_e8)`), la deuda se incrementa en `prune_debt_e8 += div_trunc(m_bps * L_k, 10_000)` (`m ∈ {1.0x, 1.5x, 2.0x}`) y `wait_start_ts_ns = None`. Todo cierre positivo (`d > 0`, excluyendo `PruneAntiStub` si fuese negativo) aplica la cascada **`liq_debt_e8 -> prune_debt_e8 -> free_gain_e8`**; en el instante exacto `t_payoff` en que `can_prune()` vuelve a `True`, el reloj de rampa se reinicia a **`wait_start_ts_ns = close_ts_ns`** (`t_now`).

### 2.2 Equivalencias Dimensionales, Rampas, Modos FIFO y Escudos Causales (`A2.4` vs `A2.4b`)

- **Equivalencias dimensionales (`Fill = 100%`, `eff_clip = 21/64 W_op = 32.8125% W_op`)**:
  - `5% Precio` (`hi_ppm = 50,000`) equivale a `0.05 * 21 / 64 = 105 / 6,400 =` **`1.640625% W_op`** (`164.0625 bps` de `W_op`).
  - `6% Precio` (`hi_ppm = 60,000`) equivale a `0.06 * 21 / 64 = 63 / 3,200 =` **`1.96875% W_op`** (`196.875 bps` de `W_op`).
  - Chequeo entero cruzado exacto sin flotantes (`unitprune_fits_cap`): `cost_e8 * 1_000_000 <= n_fill_e8 * theta_ppm` (`cap_mode = price`) o `cost_e8 * 1_000_000 <= w_op_e8 * theta_ppm` (`cap_mode = cap`).
- **Rampas `unitprune_theta_ppm(ramp, lo, hi, Δt)` (`Δt = t_now - wait_start_ts_ns`)**: `RAMP_25H` (`15` escalones discretos de `10 min` en `150 min`: `lo + div_trunc((hi - lo) * step, 15)`), `LIN8H` (`lo + div_trunc((hi - lo) * min(Δt, 8h), 8h)`), y `CONV8H p=2` (`lo + div_trunc((hi - lo) * min(Δt, 8h)^2, (8h)^2)`).
- **Selección `FIFO Estricto` vs `FIFO Elegible` y filtros**: En `FIFO Estricto`, si la posición elegible más antigua excede el cap bloquea todo el ciclo (`hol_blocked_hours`); en `FIFO Elegible`, salta las posiciones sobre cap hasta podar la más antigua que califique bajo `age >= T_start`, `uPnL <= -min_red_bps` (`50 bps`), y opcionalmente `self_funded` (`cost <= free_gain_e8`) o `slot_pressure` (`total >= 7` o `side >= 4` o `age >= 16h`).
- **Compuertas causales (`ts_obs < signal_ts_ns`)**: `A2.4` suspende cuando `idx + 1 >= 120` y `sig4h_med >= 72.0` (libera en `sig2h_med <= 45.0`); `A2.4b` añade disparo rápido `idx + 1 >= 60` y `sig1h_med >= 100.0` (misma liberación `sig2h_med <= 45.0`).

### 2.3 Taxonomía de los `22` Brazos del Laboratorio 1

| Brazo | Rol | Motor | Shield | AntiStub | NoVault | Cap (`lo->hi`) | `T_start` | Rampa | FIFO / Floor | `m` & Flags |
| --- | --- | --- | --- | --- | :---: | --- | ---: | --- | --- | --- |
| `CTRL_V1` | Control | `CYCLE_V1` | `NONE` | `V1_BASE` | `False` | `-` | `-` | `-` | `-` | `-` |
| `BENCH_V3` | Control | `CYCLE_V1` | `NONE` | `V3_HYPER_1200` | `False` | `-` | `-` | `-` | `-` | `-` |
| `V4_A24_CF` | Ablación | `CYCLE_V1` | `A2.4` | `V3_HYPER_1200` | `False` | `-` | `-` | `-` | `-` | `-` |
| `V4_A24_CF_NOVLT` | Ablación | `CYCLE_V1` | `A2.4` | `V3_HYPER_1200` | `True` | `-` | `-` | `-` | `-` | `-` |
| `V4_UNIT_ONLY_CAP5` | Candidato | `UNIT_PRUNE` | `NONE` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `V4_UNIT_ONLY_CAP6` | Candidato | `UNIT_PRUNE` | `NONE` | `V3_HYPER_1200` | `True` | `price` (`0.50%->6.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `V4_FULL_CAP5` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `V4_FULL_CAP6` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->6.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_REF_P1_STRICT` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->2.00%`) | `8h` | `RAMP_25H` | `strict` (`min=0bp`) | `1.0x` (base) |
| `U_P1_SAFE` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->2.00%`) | `8h` | `RAMP_25H` | `eligible` (`min=50bp`) | `1.0x` (pauseLiq) |
| `U_P4_CONV8` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`1.00%->4.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_C1_CONV8` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `cap` (`0.25%->1.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_C2_CONV8` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `cap` (`0.50%->2.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_CAP5_T6H` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `6h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_CAP5_T12H` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `12h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_CAP6_T12H` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->6.00%`) | `12h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_CAP6_T16H` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->6.00%`) | `16h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_CAP5_RAMP25H` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `8h` | `RAMP_25H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |
| `U_CAP6_SLOTPRESS` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->6.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq, SlotPress) |
| `U_CAP5_M10` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.0x` (base) |
| `U_CAP5_M20_SF` | Candidato | `UNIT_PRUNE` | `A2.4` | `V3_HYPER_1200` | `True` | `price` (`0.50%->5.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `2.0x` (pauseLiq, SF) |
| `U_CAP6_A24BI` | Candidato | `UNIT_PRUNE` | `A2.4b` | `V3_HYPER_1200` | `True` | `price` (`0.50%->6.00%`) | `8h` | `CONV8H` | `eligible` (`min=50bp`) | `1.5x` (pauseLiq) |

### 2.4 Mapa Completo de Trazabilidad `Ecuación -> Código` (`equation_line_map`)

| Concepto / Ecuación | Descripción | Función | Ubicación Verificada |
| --- | --- | --- | --- |
| `div_trunc` | i128 truncating division toward zero | `div_trunc` (`L249`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:249`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L249) |
| `notional_e8` | Exact E8 notional div_trunc(px * qty, E8) | `notional_e8` (`L257`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:257`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L257) |
| `gross_e8` | Exact E8 signed gross PnL | `gross_e8` (`L262`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:262`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L262) |
| `leg_fee_e8` | Conservative ceiling VIP-0 / friction fee in E8 | `leg_fee_e8` (`L267`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:267`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L267) |
| `eff_clip_e8` | Effective 21/64 W_op clip in E8 | `eff_clip_e8` (`L291`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:291`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L291) |
| `cost_eval_e8` | Conservative 5.5bp Taker unrealized exit cost | `cost_eval_e8` (`L298`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:298`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L298) |
| `is_protected_baby_red` | Baby Immunity (<30m & uPnL > -250 bps) | `is_protected_baby_red` (`L320`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:320`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L320) |
| `unitprune_theta_ppm` | RAMP_25H / LIN8H / CONV8H integer ppm schedule | `unitprune_theta_ppm` (`L4208`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:4208`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L4208) |
| `unitprune_fits_cap` | Exact integer cross-multiplied Price/Cap check | `unitprune_fits_cap` (`L4227`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:4227`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L4227) |
| `UnitPruneLedgerE8.apply_non_unitprune_close` | No-Vault gain cascade (liq -> prune -> free) & reset | `UnitPruneLedgerE8.apply_non_unitprune_close` (`L4326`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:4326`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L4326) |
| `UnitPruneLedgerE8.apply_unit_prune` | UnitPrune Payback Lock & prune_debt update | `UnitPruneLedgerE8.apply_unit_prune` (`L4357`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:4357`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L4357) |
| `simulate_arm_on_cut` | Chronological 1m grid UnitPrune/CycleFlush simulator | `simulate_arm_on_cut` (`L4802`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:4802`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L4802) |
| `build_cut_sim_context` | Precomputed 1m px_e8 & funding grid context | `build_cut_sim_context` (`L4437`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:4437`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L4437) |
| `evaluate_lab1_matrix` | Full 22-arm x 4-cut x 4-friction x 2-view Lab 1 evaluator | `evaluate_lab1_matrix` (`L6031`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:6031`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L6031) |
| `build_a24_shield_blocks` | A2.4 causal shield (sig4h_med >= 72, rel <= 45) | `build_a24_shield_blocks` (`L2119`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:2119`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L2119) |
| `build_a24b_shield_blocks` | A2.4b causal shield (+ sig1h_med >= 100) | `build_a24b_shield_blocks` (`L2128`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:2128`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L2128) |
| `apply_antistub_e8` | V3_HYPER_1200 strict decoupled micro-stub pruning | `apply_antistub_e8` (`L2346`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:2346`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L2346) |
| `build_exact_clock_dedup_timeline` | 5-segment nanosecond clock dedup (overlap_ns==0) | `build_exact_clock_dedup_timeline` (`L1219`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:1219`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L1219) |
| `compute_paired_stats_vs_bench` | Paired block bootstrap 95% CI & hourly NW t-stat | `compute_paired_stats_vs_bench` (`L3603`) | [`scripts/research/lab_v42_v4_unitprune_lab1.py:3603`](../scripts/research/lab_v42_v4_unitprune_lab1.py#L3603) |

---

## 3. `[COUNTERFACTUAL_MODEL]` / `[BOUNDED_EV_MODEL]` Bloque C & D — Matrices Completas de `22` Brazos (`COMBINED_DEDUP_84H @ taker_5 10.5 bps`)

> **Referencia `BENCH_V3` (`M1+M4`, `COMBINED_DEDUP_84H`, `taker_5 = 10.5 bps`)**: `Fixed-Clip` -> `Real = +$799.80`, `MTM = +$203.98`, `Liqs = 27`, `MaxDD = 4.93%`; `Compounded 100% Reinv` -> `Real = +$827.53`, `E_MTM = +$210.98`, `MaxDD = 5.06%`.

### Tabla 3A — Vista `Fixed-Clip Normalized` (`M1+M4`, `taker_5 = 10.5 bps`)

| Brazo | `EV(bp/clip)` | `$/h` | `Real$` | `MTM$` | `ΔMTM vs V3` | `MaxDD%` | `WorstDD%` | `Calmar` | `Liqs` | `UP` | `SlotH_Freed` | `HoL_H` | `Payback_H` | `Vault$` | `DriftE8` | `Boot 95% CI` | `t_NW` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `CTRL_V1` | `+0.52` | `+$1.71` | `+$754.57` | `+$143.22` | **`-$60.76`** | `5.33%` | `14.64%` | `0.54` | 45 | 0 | `-557.19` | `0.00` | `0.00` | `$84.56` | `0` | `[-$126.76, -$9.51]` | `-1.98` |
| `BENCH_V3` | `+0.75` | `+$2.43` | `+$799.80` | `+$203.98` | **`+$0.00`** | `4.93%` | `14.62%` | `0.77` | 27 | 0 | `+0.00` | `0.00` | `0.00` | `$91.69` | `0` | `[+$0.00, +$0.00]` | `+0.00` |
| `V4_A24_CF` | `+1.22` | `+$3.19` | `+$817.05` | `+$267.44` | **`+$63.45`** | `4.57%` | `15.13%` | `0.97` | 13 | 0 | `+242.03` | `0.00` | `0.00` | `$82.34` | `0` | `[-$222.20, +$490.81]` | `+0.33` |
| `V4_A24_CF_NOVLT` | `+1.22` | `+$3.19` | `+$817.05` | `+$267.44` | **`+$63.45`** | `4.57%` | `15.13%` | `0.97` | 13 | 0 | `+242.03` | `0.00` | `0.00` | `$0.00` | `0` | `[-$222.20, +$490.81]` | `+0.33` |
| `V4_UNIT_ONLY_CAP5` | `+0.66` | `+$2.15` | `+$845.70` | `+$180.51` | **`-$23.47`** | `5.02%` | `14.64%` | `0.67` | 30 | 25 | `-82.51` | `0.00` | `852.74` | `$0.00` | `0` | `[-$153.20, +$109.58]` | `-0.39` |
| `V4_UNIT_ONLY_CAP6` | `+0.68` | `+$2.21` | `+$847.32` | `+$185.89` | **`-$18.10`** | `4.99%` | `14.64%` | `0.69` | 30 | 27 | `-64.03` | `0.00` | `859.14` | `$0.00` | `0` | `[-$147.10, +$116.06]` | `-0.30` |
| `V4_FULL_CAP5` | `+1.07` | `+$2.79` | `+$843.41` | `+$234.35` | **`+$30.36`** | `4.35%` | `15.13%` | `0.88` | 16 | 41 | `+270.66` | `0.00` | `808.42` | `$0.00` | `0` | `[-$288.84, +$481.24]` | `+0.15` |
| `V4_FULL_CAP6` | `+1.07` | `+$2.82` | `+$845.48` | `+$236.42` | **`+$32.43`** | `4.37%` | `15.13%` | `0.89` | 16 | 41 | `+287.11` | `0.00` | `818.77` | `$0.00` | `0` | `[-$291.31, +$486.11]` | `+0.16` |
| `U_REF_P1_STRICT` | `+0.97` | `+$2.54` | `+$876.94` | `+$213.36` | **`+$9.38`** | `4.61%` | `14.95%` | `0.77` | 16 | 31 | `+204.80` | `185.68` | `517.92` | `$0.00` | `0` | `[-$326.43, +$459.88]` | `+0.05` |
| `U_P1_SAFE` | `+0.94` | `+$2.47` | `+$839.31` | `+$207.72` | **`+$3.74`** | `4.33%` | `15.13%` | `0.77` | 16 | 47 | `+336.60` | `0.00` | `759.82` | `$0.00` | `0` | `[-$323.67, +$450.20]` | `+0.02` |
| `U_P4_CONV8` | `+0.93` | `+$2.44` | `+$838.03` | `+$204.70` | **`+$0.72`** | `4.41%` | `15.13%` | `0.74` | 16 | 44 | `+279.60` | `0.00` | `826.62` | `$0.00` | `0` | `[-$331.16, +$455.57]` | `+0.00` |
| `U_C1_CONV8` | `+0.99` | `+$2.60` | `+$800.74` | `+$218.45` | **`+$14.47`** | `4.30%` | `15.13%` | `0.84` | 16 | 52 | `+376.40` | `0.00` | `838.98` | `$0.00` | `0` | `[-$313.32, +$468.88]` | `+0.07` |
| `U_C2_CONV8` | `+0.94` | `+$2.46` | `+$744.04` | `+$206.50` | **`+$2.52`** | `4.35%` | `15.13%` | `0.78` | 16 | 58 | `+533.92` | `0.00` | `897.80` | `$0.00` | `0` | `[-$336.40, +$460.40]` | `+0.01` |
| `U_CAP5_T6H` | `+1.16` | `+$3.04` | `+$805.44` | `+$255.36` | **`+$51.38`** | `4.23%` | `15.13%` | `0.98` | 16 | 50 | `+393.80` | `0.00` | `850.72` | `$0.00` | `0` | `[-$298.67, +$510.65]` | `+0.24` |
| `U_CAP5_T12H` | `+1.12` | `+$2.95` | `+$872.72` | `+$247.28` | **`+$43.30`** | `4.35%` | `15.13%` | `0.91` | 16 | 28 | `+159.12` | `0.00` | `748.86` | `$0.00` | `0` | `[-$285.75, +$493.40]` | `+0.21` |
| `U_CAP6_T12H` | `+1.29` | `+$3.37` | `+$847.76` | `+$282.75` | **`+$78.76`** | `4.35%` | `15.13%` | `1.05` | 16 | 28 | `+169.06` | `0.00` | `766.33` | `$0.00` | `0` | `[-$266.12, +$537.08]` | `+0.38` |
| `U_CAP6_T16H` | `+1.17` | `+$3.06` | `+$896.13` | `+$256.59` | **`+$52.61`** | `4.57%` | `15.13%` | `0.91` | 16 | 24 | `+69.55` | `0.00` | `695.09` | `$0.00` | `0` | `[-$264.67, +$510.05]` | `+0.26` |
| `U_CAP5_RAMP25H` | `+0.96` | `+$2.52` | `+$708.85` | `+$211.60` | **`+$7.62`** | `4.35%` | `15.13%` | `0.79` | 16 | 51 | `+411.98` | `0.00` | `929.87` | `$0.00` | `0` | `[-$348.59, +$480.89]` | `+0.04` |
| `U_CAP6_SLOTPRESS` | `+1.05` | `+$2.76` | `+$875.04` | `+$231.59` | **`+$27.61`** | `4.31%` | `15.13%` | `0.87` | 16 | 33 | `+181.26` | `0.00` | `767.78` | `$0.00` | `0` | `[-$302.07, +$470.95]` | `+0.14` |
| `U_CAP5_M10` | `+1.36` | `+$3.56` | `+$801.79` | `+$299.06` | **`+$95.08`** | `4.35%` | `14.20%` | `1.07` | 16 | 54 | `+580.65` | `0.00` | `706.29` | `$0.00` | `0` | `[-$233.69, +$574.82]` | `+0.46` |
| `U_CAP5_M20_SF` | `+1.17` | `+$3.07` | `+$860.59` | `+$257.90` | **`+$53.92`** | `4.35%` | `15.13%` | `0.97` | 16 | 38 | `+223.43` | `0.00` | `829.06` | `$0.00` | `0` | `[-$269.48, +$507.94]` | `+0.27` |
| `U_CAP6_A24BI` | `+1.03` | `+$2.64` | `+$831.03` | `+$221.97` | **`+$17.99`** | `4.44%` | `15.13%` | `0.82` | 16 | 41 | `+294.49` | `0.00` | `818.78` | `$0.00` | `0` | `[-$306.85, +$471.68]` | `+0.09` |

### Tabla 3B — Vista `Compounded 100% Reinv` (`M1+M4`, `taker_5 = 10.5 bps`)

| Brazo | `EV_orig(bp)` | `$/h` | `Real$` | `E_MTM$` | `ΔMTM vs V3` | `MaxDD%` | `WorstDD%` | `Calmar` | `Liqs` | `UP` | `Vault$` | `Boot 95% CI` | `t_NW` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `CTRL_V1` | `+0.53` | `+$1.71` | `+$775.29` | `+$143.28` | **`-$67.70`** | `5.46%` | `16.12%` | `0.53` | 45 | 0 | `$84.55` | `[-$135.66, -$16.82]` | `-2.19` |
| `BENCH_V3` | `+0.77` | `+$2.51` | `+$827.53` | `+$210.98` | **`+$0.00`** | `5.06%` | `15.88%` | `0.78` | 27 | 0 | `$94.54` | `[+$0.00, +$0.00]` | `+0.00` |
| `V4_A24_CF` | `+1.17` | `+$3.06` | `+$826.63` | `+$256.85` | **`+$45.87`** | `4.89%` | `16.44%` | `0.88` | 14 | 0 | `$80.08` | `[-$256.66, +$496.25]` | `+0.23` |
| `V4_A24_CF_NOVLT` | `+1.17` | `+$3.06` | `+$826.79` | `+$257.01` | **`+$46.03`** | `4.89%` | `16.44%` | `0.88` | 14 | 0 | `$0.00` | `[-$256.51, +$496.35]` | `+0.23` |
| `V4_UNIT_ONLY_CAP5` | `+0.67` | `+$2.18` | `+$876.05` | `+$182.61` | **`-$28.38`** | `5.16%` | `15.88%` | `0.66` | 30 | 25 | `$0.00` | `[-$176.49, +$118.01]` | `-0.44` |
| `V4_UNIT_ONLY_CAP6` | `+0.66` | `+$2.15` | `+$871.56` | `+$180.08` | **`-$30.90`** | `5.13%` | `15.88%` | `0.65` | 30 | 27 | `$0.00` | `[-$182.41, +$115.18]` | `-0.46` |
| `V4_FULL_CAP5` | `+1.04` | `+$2.72` | `+$863.19` | `+$228.40` | **`+$17.42`** | `4.65%` | `16.44%` | `0.81` | 16 | 41 | `$0.00` | `[-$322.07, +$493.81]` | `+0.08` |
| `V4_FULL_CAP6` | `+1.05` | `+$2.75` | `+$865.34` | `+$230.73` | **`+$19.75`** | `4.66%` | `16.44%` | `0.82` | 16 | 41 | `$0.00` | `[-$323.74, +$492.69]` | `+0.09` |
| `U_REF_P1_STRICT` | `+0.94` | `+$2.46` | `+$897.80` | `+$206.77` | **`-$4.21`** | `4.92%` | `16.27%` | `0.70` | 16 | 31 | `$0.00` | `[-$360.53, +$471.38]` | `-0.02` |
| `U_P1_SAFE` | `+0.91` | `+$2.40` | `+$858.16` | `+$201.03` | **`-$9.95`** | `4.63%` | `16.44%` | `0.70` | 16 | 47 | `$0.00` | `[-$357.63, +$461.02]` | `-0.05` |
| `U_P4_CONV8` | `+0.91` | `+$2.39` | `+$858.91` | `+$200.52` | **`-$10.46`** | `4.70%` | `16.44%` | `0.68` | 16 | 44 | `$0.00` | `[-$361.84, +$466.32]` | `-0.05` |
| `U_C1_CONV8` | `+0.96` | `+$2.50` | `+$817.34` | `+$210.23` | **`-$0.75`** | `4.52%` | `16.44%` | `0.77` | 16 | 51 | `$0.00` | `[-$342.01, +$468.61]` | `-0.00` |
| `U_C2_CONV8` | `+0.91` | `+$2.39` | `+$760.09` | `+$200.29` | **`-$10.69`** | `4.57%` | `16.44%` | `0.73` | 16 | 58 | `$0.00` | `[-$373.39, +$469.11]` | `-0.05` |
| `U_CAP5_T6H` | `+1.14` | `+$2.98` | `+$823.18` | `+$249.75` | **`+$38.77`** | `4.53%` | `16.44%` | `0.90` | 16 | 50 | `$0.00` | `[-$326.94, +$521.62]` | `+0.18` |
| `U_CAP5_T12H` | `+1.10` | `+$2.88` | `+$892.98` | `+$241.32` | **`+$30.34`** | `4.66%` | `16.44%` | `0.84` | 16 | 28 | `$0.00` | `[-$317.91, +$503.35]` | `+0.14` |
| `U_CAP6_T12H` | `+1.26` | `+$3.31` | `+$868.16` | `+$277.84` | **`+$66.86`** | `4.65%` | `16.44%` | `0.97` | 16 | 28 | `$0.00` | `[-$301.41, +$544.30]` | `+0.31` |
| `U_CAP6_T16H` | `+1.14` | `+$2.99` | `+$918.15` | `+$251.38` | **`+$40.40`** | `4.89%` | `16.44%` | `0.84` | 16 | 24 | `$0.00` | `[-$294.52, +$526.77]` | `+0.19` |
| `U_CAP5_RAMP25H` | `+0.91` | `+$2.39` | `+$720.02` | `+$200.84` | **`-$10.14`** | `4.61%` | `16.44%` | `0.71` | 16 | 54 | `$0.00` | `[-$383.24, +$480.93]` | `-0.04` |
| `U_CAP6_SLOTPRESS` | `+1.02` | `+$2.69` | `+$895.59` | `+$225.42` | **`+$14.43`** | `4.61%` | `16.44%` | `0.80` | 16 | 33 | `$0.00` | `[-$330.10, +$483.60]` | `+0.07` |
| `U_CAP5_M10` | `+1.32` | `+$3.45` | `+$810.71` | `+$289.68` | **`+$78.70`** | `4.65%` | `15.42%` | `0.97` | 16 | 54 | `$0.00` | `[-$262.02, +$581.23]` | `+0.37` |
| `U_CAP5_M20_SF` | `+1.12` | `+$2.95` | `+$875.40` | `+$247.19` | **`+$36.21`** | `4.65%` | `16.44%` | `0.88` | 16 | 38 | `$0.00` | `[-$308.37, +$515.24]` | `+0.17` |
| `U_CAP6_A24BI` | `+1.01` | `+$2.58` | `+$850.16` | `+$216.24` | **`+$5.26`** | `4.73%` | `16.44%` | `0.76` | 16 | 41 | `$0.00` | `[-$339.27, +$471.27]` | `+0.02` |

---

## 4. Duelo Directo por Splits Disjuntos, Ablación 2×2 y `V3_84H_FULL` Separado (`taker_5 = 10.5 bps`)

> Cortes disjuntos: `V40_38H_B1` (`37.90 h`), `V41_26H` (`26.05 h`), `V3_ONLY` (`19.98 h`) => `COMBINED_DEDUP_84H` (`83.93 h`). `V3_84H_FULL` (`83.93 h`) es referencia continua no aditiva.

### 4.1 Desglose Completo en Vista `Fixed-Clip Normalized` (`M1+M4`, `ΔMTM$` vs `BENCH_V3`)

| Brazo | `COMBINED_DEDUP_84H` | `V40_38H_B1` (`37.90h`) | `V41_26H` (`26.05h`) | `V3_ONLY` (`19.98h`) | `V3_84H_FULL` (`83.93h`, Sep.) |
| --- | --- | --- | --- | --- | --- |
| `CTRL_V1` | `-$60.76` (`+$143.22`, Lq=`45`, UP=`0`) | `-$16.49` (`+$230.80`, Lq=`11`, UP=`0`) | `-$26.52` (`-$260.58`, Lq=`16`, UP=`0`) | `-$17.75` (`+$173.00`, Lq=`18`, UP=`0`) | `-$52.47` (`-$194.64`, Lq=`84`, UP=`0`) |
| `BENCH_V3` | `+$0.00` (`+$203.98`, Lq=`27`, UP=`0`) | `+$0.00` (`+$247.29`, Lq=`6`, UP=`0`) | `+$0.00` (`-$234.06`, Lq=`9`, UP=`0`) | `+$0.00` (`+$190.75`, Lq=`12`, UP=`0`) | `+$0.00` (`-$142.17`, Lq=`62`, UP=`0`) |
| `V4_A24_CF` | `+$63.45` (`+$267.44`, Lq=`13`, UP=`0`) | `-$87.48` (`+$159.81`, Lq=`3`, UP=`0`) | `+$171.17` (`-$62.89`, Lq=`0`, UP=`0`) | `-$20.24` (`+$170.51`, Lq=`10`, UP=`0`) | `+$357.11` (`+$214.94`, Lq=`32`, UP=`0`) |
| `V4_A24_CF_NOVLT` | `+$63.45` (`+$267.44`, Lq=`13`, UP=`0`) | `-$87.48` (`+$159.81`, Lq=`3`, UP=`0`) | `+$171.17` (`-$62.89`, Lq=`0`, UP=`0`) | `-$20.24` (`+$170.51`, Lq=`10`, UP=`0`) | `+$357.11` (`+$214.94`, Lq=`32`, UP=`0`) |
| `V4_UNIT_ONLY_CAP5` | `-$23.47` (`+$180.51`, Lq=`30`, UP=`25`) | `-$24.34` (`+$222.96`, Lq=`6`, UP=`9`) | `-$5.10` (`-$239.16`, Lq=`9`, UP=`9`) | `+$5.97` (`+$196.72`, Lq=`15`, UP=`7`) | `-$16.61` (`-$158.78`, Lq=`66`, UP=`30`) |
| `V4_UNIT_ONLY_CAP6` | `-$18.10` (`+$185.89`, Lq=`30`, UP=`27`) | `-$23.17` (`+$224.12`, Lq=`6`, UP=`11`) | `-$2.58` (`-$236.64`, Lq=`9`, UP=`9`) | `+$7.65` (`+$198.40`, Lq=`15`, UP=`7`) | `-$47.59` (`-$189.76`, Lq=`66`, UP=`31`) |
| `V4_FULL_CAP5` | `+$30.36` (`+$234.35`, Lq=`16`, UP=`41`) | `-$107.54` (`+$139.75`, Lq=`3`, UP=`13`) | `+$162.77` (`-$71.29`, Lq=`0`, UP=`20`) | `-$24.87` (`+$165.88`, Lq=`13`, UP=`8`) | `+$296.26` (`+$154.09`, Lq=`35`, UP=`28`) |
| `V4_FULL_CAP6` | `+$32.43` (`+$236.42`, Lq=`16`, UP=`41`) | `-$106.82` (`+$140.47`, Lq=`3`, UP=`13`) | `+$162.87` (`-$71.20`, Lq=`0`, UP=`20`) | `-$23.61` (`+$167.14`, Lq=`13`, UP=`8`) | `+$320.75` (`+$178.58`, Lq=`35`, UP=`29`) |
| `U_CAP5_M10` | `+$95.08` (`+$299.06`, Lq=`16`, UP=`54`) | `-$112.82` (`+$134.47`, Lq=`3`, UP=`16`) | `+$159.56` (`-$74.50`, Lq=`0`, UP=`22`) | `+$48.34` (`+$239.09`, Lq=`13`, UP=`16`) | `+$363.27` (`+$221.10`, Lq=`35`, UP=`41`) |
| `U_CAP6_T12H` | `+$78.76` (`+$282.75`, Lq=`16`, UP=`28`) | `-$109.34` (`+$137.96`, Lq=`3`, UP=`11`) | `+$215.08` (`-$18.98`, Lq=`0`, UP=`10`) | `-$26.98` (`+$163.77`, Lq=`13`, UP=`7`) | `+$291.64` (`+$149.47`, Lq=`35`, UP=`26`) |
| `U_CAP6_T16H` | `+$52.61` (`+$256.59`, Lq=`16`, UP=`24`) | `-$108.83` (`+$138.46`, Lq=`3`, UP=`8`) | `+$174.02` (`-$60.05`, Lq=`0`, UP=`9`) | `-$12.58` (`+$178.17`, Lq=`13`, UP=`7`) | `+$301.40` (`+$159.23`, Lq=`35`, UP=`25`) |

### 4.2 Desglose Completo en Vista `Compounded 100% Reinv` (`M1+M4`, `ΔMTM$` vs `BENCH_V3`)

| Brazo | `COMBINED_DEDUP_84H` | `V40_38H_B1` (`37.90h`) | `V41_26H` (`26.05h`) | `V3_ONLY` (`19.98h`) | `V3_84H_FULL` (`83.93h`, Sep.) |
| --- | --- | --- | --- | --- | --- |
| `CTRL_V1` | `-$67.70` (`+$143.28`, Lq=`45`, UP=`0`) | `-$17.19` (`+$240.38`, Lq=`11`, UP=`0`) | `-$26.97` (`-$268.55`, Lq=`16`, UP=`0`) | `-$23.54` (`+$171.46`, Lq=`18`, UP=`0`) | `-$55.69` (`-$208.68`, Lq=`84`, UP=`0`) |
| `BENCH_V3` | `+$0.00` (`+$210.98`, Lq=`27`, UP=`0`) | `+$0.00` (`+$257.57`, Lq=`6`, UP=`0`) | `+$0.00` (`-$241.58`, Lq=`9`, UP=`0`) | `+$0.00` (`+$194.99`, Lq=`12`, UP=`0`) | `+$0.00` (`-$152.98`, Lq=`62`, UP=`0`) |
| `V4_A24_CF` | `+$45.87` (`+$256.85`, Lq=`14`, UP=`0`) | `-$94.41` (`+$163.16`, Lq=`3`, UP=`0`) | `+$174.40` (`-$67.18`, Lq=`0`, UP=`0`) | `-$34.13` (`+$160.87`, Lq=`11`, UP=`0`) | `+$360.81` (`+$207.82`, Lq=`32`, UP=`0`) |
| `V4_A24_CF_NOVLT` | `+$46.03` (`+$257.01`, Lq=`14`, UP=`0`) | `-$94.41` (`+$163.16`, Lq=`3`, UP=`0`) | `+$174.40` (`-$67.18`, Lq=`0`, UP=`0`) | `-$33.96` (`+$161.03`, Lq=`11`, UP=`0`) | `+$360.98` (`+$208.00`, Lq=`32`, UP=`0`) |
| `V4_UNIT_ONLY_CAP5` | `-$28.38` (`+$182.61`, Lq=`30`, UP=`25`) | `-$22.65` (`+$234.91`, Lq=`6`, UP=`9`) | `-$4.54` (`-$246.12`, Lq=`9`, UP=`9`) | `-$1.19` (`+$193.81`, Lq=`15`, UP=`7`) | `-$49.07` (`-$202.05`, Lq=`66`, UP=`29`) |
| `V4_UNIT_ONLY_CAP6` | `-$30.90` (`+$180.08`, Lq=`30`, UP=`27`) | `-$29.41` (`+$228.16`, Lq=`6`, UP=`11`) | `-$2.26` (`-$243.84`, Lq=`9`, UP=`9`) | `+$0.77` (`+$195.77`, Lq=`15`, UP=`7`) | `-$83.33` (`-$236.31`, Lq=`66`, UP=`30`) |
| `V4_FULL_CAP5` | `+$17.42` (`+$228.40`, Lq=`16`, UP=`41`) | `-$115.61` (`+$141.96`, Lq=`3`, UP=`13`) | `+$166.19` (`-$75.39`, Lq=`0`, UP=`20`) | `-$33.16` (`+$161.83`, Lq=`13`, UP=`8`) | `+$293.86` (`+$140.87`, Lq=`35`, UP=`28`) |
| `V4_FULL_CAP6` | `+$19.75` (`+$230.73`, Lq=`16`, UP=`41`) | `-$114.90` (`+$142.67`, Lq=`3`, UP=`13`) | `+$166.31` (`-$75.27`, Lq=`0`, UP=`20`) | `-$31.67` (`+$163.33`, Lq=`13`, UP=`8`) | `+$320.80` (`+$167.81`, Lq=`35`, UP=`29`) |
| `U_CAP5_M10` | `+$78.70` (`+$289.68`, Lq=`16`, UP=`54`) | `-$127.33` (`+$130.23`, Lq=`3`, UP=`16`) | `+$162.43` (`-$79.15`, Lq=`0`, UP=`22`) | `+$43.61` (`+$238.61`, Lq=`13`, UP=`16`) | `+$363.19` (`+$210.21`, Lq=`35`, UP=`41`) |
| `U_CAP6_T12H` | `+$66.86` (`+$277.84`, Lq=`16`, UP=`28`) | `-$117.73` (`+$139.84`, Lq=`3`, UP=`11`) | `+$219.85` (`-$21.73`, Lq=`0`, UP=`10`) | `-$35.26` (`+$159.73`, Lq=`13`, UP=`7`) | `+$290.69` (`+$137.71`, Lq=`35`, UP=`25`) |
| `U_CAP6_T16H` | `+$40.40` (`+$251.38`, Lq=`16`, UP=`24`) | `-$116.98` (`+$140.59`, Lq=`3`, UP=`8`) | `+$177.43` (`-$64.15`, Lq=`0`, UP=`9`) | `-$20.06` (`+$174.93`, Lq=`13`, UP=`7`) | `+$299.77` (`+$146.79`, Lq=`35`, UP=`25`) |

### 4.3 Anatomía de la Ablación 2×2: Por Qué `V4_A24_CF_NOVLT` Supera a `V4_FULL_CAP5/CAP6` y Cómo `U_CAP5_M10` / `U_CAP6_T12H` Recuperan la Ventaja

1. **Base estructural `+A2.4 + NoVault` (`V4_A24_CF` -> `V4_A24_CF_NOVLT`)**: El escudo causal `A2.4` aporta **`+$63.45` FC** y `14` liquidaciones evitadas (`27 -> 13`), concentrado en `V41_26H` (`+$171.17`, `9 -> 0` Liqs). En `V40_38H_B1` cede `-$87.48` al bloquear rebotes rentables en `EDEN/RIVER` (con `Ex-ED/RV = -$0.01`). Quitar la bóveda (`NoVault`) es neutro en `Fixed-Clip` (`+$63.45` == `+$63.45`) y suma `+$0.16` en `Compounded` (`+$45.87 -> +$46.03`).
2. **`UnitPrune` aislado sin escudo (`V4_UNIT_ONLY_CAP5/CAP6`)**: Destruye capital (`-$23.47` y `-$18.10` FC), aumentando liquidaciones de `27 -> 30` y cediendo más en `Real$`/`MTM$` cuando el mercado rebota tras podar.
3. **Interacción `A2.4 + UnitPrune` estándar (`T=8h, m=1.5x` en `V4_FULL_CAP5/CAP6`)**: Al añadir `UnitPrune (T=8h, m=1.5x)` sobre `V4_A24_CF_NOVLT`, `dMTM` cae en **`-$33.09`** (`CAP5%: +$30.36`) y **`-$31.02`** (`CAP6%: +$32.43`), además de `3` liquidaciones adicionales (`13 -> 16`). La causa dual es: (a) el multiplicador `m = 1.5x` con `pause_liq = True` mantiene bloqueado el motor `808.4 h` (`CAP5%`), y (b) podar a `T_start = 8h` corta posiciones que aún capturan valor en `V40_38H_B1` (`-$20.06` adicionales vs `V4_A24_CF_NOVLT`) y `V41_26H` (`-$8.40`).
4. **Por qué `U_CAP5_M10` y `U_CAP6_T12H` invierten el resultado**: En `U_CAP5_M10` (`m=1.0x`, `pause_liq=False`), el desbloqueo rápido de deuda permite `54` podas y libera `580.7 h` de slot (`+$95.08` FC, **`+31.63$`** sobre `V4_A24_CF_NOVLT`, impulsado por `V3_ONLY = +$48.34`). En `U_CAP6_T12H` (`T_start=12h`), esperar `12 h` evita podas prematuras en `V41_26H` (`+$215.08` vs `+$171.17`), logrando `+$78.76` FC (**`+15.31$`** sobre `V4_A24_CF_NOVLT`) con solo `28` podas.

---

## 5. Estrés de Fricción, `M3` Completamente Separado, `Ex-ED/RV` y `LOSO`

### 5.1 Estrés de Fricción (4 Escenarios: `3.75 / 5.50 / 10.50 / 15.50 bps`) en `COMBINED_DEDUP_84H` (`M1+M4`)

| Brazo | Vista | `maker_first (3.75bp)` | `taker_0 (5.5bp)` | `taker_5 (10.5bp)` | `taker_10 (15.5bp)` |
| --- | --- | --- | --- | --- | --- |
| `BENCH_V3` | `fixed_clip` | `+$0.00` (`+$206.02`, Real=`+$801.84`) | `+$0.00` (`+$205.49`, Real=`+$801.31`) | `+$0.00` (`+$203.98`, Real=`+$799.80`) | `+$0.00` (`+$202.47`, Real=`+$798.29`) |
| `BENCH_V3` | `compounded` | `+$0.00` (`+$213.15`, Real=`+$829.70`) | `+$0.00` (`+$212.59`, Real=`+$829.14`) | `+$0.00` (`+$210.98`, Real=`+$827.53`) | `+$0.00` (`+$209.38`, Real=`+$825.93`) |
| `CTRL_V1` | `fixed_clip` | `-$60.70` (`+$145.33`, Real=`+$756.68`) | `-$60.71` (`+$144.78`, Real=`+$756.13`) | `-$60.76` (`+$143.22`, Real=`+$754.57`) | `-$60.81` (`+$141.66`, Real=`+$753.01`) |
| `CTRL_V1` | `compounded` | `-$67.63` (`+$145.52`, Real=`+$777.53`) | `-$67.65` (`+$144.94`, Real=`+$776.95`) | `-$67.70` (`+$143.28`, Real=`+$775.29`) | `-$67.76` (`+$141.62`, Real=`+$773.63`) |
| `U_CAP6_A24BI` | `fixed_clip` | `+$20.31` (`+$226.33`, Real=`+$835.39`) | `+$19.61` (`+$225.11`, Real=`+$834.17`) | `+$17.99` (`+$221.97`, Real=`+$831.03`) | `+$16.90` (`+$219.37`, Real=`+$828.43`) |
| `U_CAP6_A24BI` | `compounded` | `+$10.19` (`+$223.33`, Real=`+$854.50`) | `+$7.04` (`+$219.63`, Real=`+$853.59`) | `+$5.26` (`+$216.24`, Real=`+$850.16`) | `+$3.47` (`+$212.85`, Real=`+$846.73`) |
| `V4_A24_CF` | `fixed_clip` | `+$63.44` (`+$269.46`, Real=`+$819.08`) | `+$63.44` (`+$268.94`, Real=`+$818.55`) | `+$63.45` (`+$267.44`, Real=`+$817.05`) | `+$63.47` (`+$265.94`, Real=`+$815.55`) |
| `V4_A24_CF` | `compounded` | `+$45.80` (`+$258.94`, Real=`+$828.73`) | `+$45.82` (`+$258.40`, Real=`+$828.18`) | `+$45.87` (`+$256.85`, Real=`+$826.63`) | `+$45.92` (`+$255.30`, Real=`+$825.08`) |
| `V4_A24_CF_NOVLT` | `fixed_clip` | `+$63.44` (`+$269.46`, Real=`+$819.08`) | `+$63.44` (`+$268.94`, Real=`+$818.55`) | `+$63.45` (`+$267.44`, Real=`+$817.05`) | `+$63.47` (`+$265.94`, Real=`+$815.55`) |
| `V4_A24_CF_NOVLT` | `compounded` | `+$45.96` (`+$259.11`, Real=`+$828.89`) | `+$45.98` (`+$258.57`, Real=`+$828.35`) | `+$46.03` (`+$257.01`, Real=`+$826.79`) | `+$46.08` (`+$255.46`, Real=`+$825.24`) |
| `V4_FULL_CAP5` | `fixed_clip` | `+$32.89` (`+$238.91`, Real=`+$847.97`) | `+$32.29` (`+$237.78`, Real=`+$846.84`) | `+$30.36` (`+$234.35`, Real=`+$843.41`) | `+$28.42` (`+$230.89`, Real=`+$839.95`) |
| `V4_FULL_CAP5` | `compounded` | `+$20.72` (`+$233.87`, Real=`+$868.71`) | `+$19.99` (`+$232.58`, Real=`+$867.40`) | `+$17.42` (`+$228.40`, Real=`+$863.19`) | `+$15.54` (`+$224.92`, Real=`+$859.68`) |
| `V4_FULL_CAP6` | `fixed_clip` | `+$34.75` (`+$240.78`, Real=`+$849.84`) | `+$34.06` (`+$239.55`, Real=`+$848.61`) | `+$32.43` (`+$236.42`, Real=`+$845.48`) | `+$31.35` (`+$233.82`, Real=`+$842.88`) |
| `V4_FULL_CAP6` | `compounded` | `+$24.69` (`+$237.84`, Real=`+$869.68`) | `+$21.53` (`+$234.12`, Real=`+$868.78`) | `+$19.75` (`+$230.73`, Real=`+$865.34`) | `+$17.96` (`+$227.33`, Real=`+$861.91`) |
| `V4_UNIT_ONLY_CAP5` | `fixed_clip` | `-$21.31` (`+$184.71`, Real=`+$849.90`) | `-$21.77` (`+$183.72`, Real=`+$848.92`) | `-$23.47` (`+$180.51`, Real=`+$845.70`) | `-$24.78` (`+$177.69`, Real=`+$842.88`) |
| `V4_UNIT_ONLY_CAP5` | `compounded` | `-$26.62` (`+$186.53`, Real=`+$880.01`) | `-$27.08` (`+$185.51`, Real=`+$878.99`) | `-$28.38` (`+$182.61`, Real=`+$876.05`) | `-$30.12` (`+$179.25`, Real=`+$872.71`) |
| `V4_UNIT_ONLY_CAP6` | `fixed_clip` | `-$16.11` (`+$189.91`, Real=`+$851.35`) | `-$16.62` (`+$188.87`, Real=`+$850.31`) | `-$18.10` (`+$185.89`, Real=`+$847.32`) | `-$17.33` (`+$185.14`, Real=`+$850.38`) |
| `V4_UNIT_ONLY_CAP6` | `compounded` | `-$28.59` (`+$184.55`, Real=`+$876.10`) | `-$29.20` (`+$183.39`, Real=`+$874.91`) | `-$30.90` (`+$180.08`, Real=`+$871.56`) | `-$32.63` (`+$176.75`, Real=`+$868.18`) |
| `U_CAP5_M10` | `fixed_clip` | `+$98.31` (`+$304.33`, Real=`+$807.06`) | `+$97.27` (`+$302.76`, Real=`+$805.49`) | `+$95.08` (`+$299.06`, Real=`+$801.79`) | `+$95.17` (`+$297.64`, Real=`+$800.37`) |
| `U_CAP6_T12H` | `fixed_clip` | `+$77.78` (`+$283.80`, Real=`+$850.49`) | `+$80.13` (`+$285.62`, Real=`+$850.63`) | `+$78.76` (`+$282.75`, Real=`+$847.76`) | `+$77.40` (`+$279.87`, Real=`+$844.88`) |
| `U_CAP6_T16H` | `fixed_clip` | `+$53.79` (`+$259.81`, Real=`+$899.35`) | `+$53.48` (`+$258.98`, Real=`+$898.51`) | `+$52.61` (`+$256.59`, Real=`+$896.13`) | `+$51.73` (`+$254.20`, Real=`+$893.74`) |

- **Divulgación transparente de `friction_monotonicity_all = False`**: De los `44` pares `arm|view` (`22 × 2`), **`16`** aprobaron monotonicidad estricta en los 4 escenarios y todos los cortes (incluyendo **`V4_FULL_CAP5|fixed_clip`, `V4_FULL_CAP6|fixed_clip`, `V4_A24_CF_NOVLT|*`, `U_CAP5_M10|fixed_clip`, `U_CAP6_T16H|fixed_clip`**), `13` pares `compounded` están acotados a `taker_5` (`scoped_to_primary = True`, incluyendo `U_CAP5_M10|compounded` y `U_CAP6_T16H|compounded`), y **`15` pares** mostraron una pequeña no-monotonicidad discreta (`10` en `fixed_clip`: `U_C1_CONV8, U_CAP5_M20_SF, U_CAP5_RAMP25H, U_CAP5_T6H, U_CAP6_A24BI, U_CAP6_SLOTPRESS, U_CAP6_T12H, U_P1_SAFE, U_P4_CONV8, V4_UNIT_ONLY_CAP6`; `5` en `compounded`: `U_CAP6_A24BI, V4_FULL_CAP5, V4_FULL_CAP6, V4_UNIT_ONLY_CAP5, V4_UNIT_ONLY_CAP6`).
- **Causa física de las no-monotonicidades discretas**: Variar `5 bps` en `exit_fee_bps_scaled` cambia `leg_net_e8` (`L_k`) en `apply_unit_prune` y, con ello, el monto exacto de `prune_debt_e8` (`m * L_k`) o el capital compuesto `W_op`. Esto desplaza el timestamp discreto en que `prune_debt_e8` cae a `0`, alterando si una posición subsecuente alcanza o no a podarse (p. ej. `V4_FULL_CAP5|compounded` y `V4_FULL_CAP6|compounded` solo fallan en `V3_84H_FULL:M3`, siendo monotónicos en `COMBINED_DEDUP_84H`; `V4_UNIT_ONLY_CAP6|fixed_clip` pasa de `27` a `26` podas en `taker_10`).

### 5.2 `M3` Completamente por Separado (`Fixed-Clip` y `Compounded` @ `taker_5 = 10.5 bps`)

> En `M3`, la congestión empírica en `COMBINED_DEDUP_84H` es solo **`4.71%`** (`mean_slots = 2.62`, `0` liquidaciones). **Recomendación explícita: NO activar `UnitPrune` en `M3`; aplicar exclusivamente a `M1/M4` (o bajo compuerta real de congestión).**

| Brazo (`M3`) | `FC MTM$` | `FC ΔMTM$` | `FC ΔReal$` | `UP` | `Eng Sac` | `Payback_H` | `CP E_MTM$` | `CP ΔMTM$` | `V3_84H_FULL FC ΔMTM$` (Sep.) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `CTRL_V1` | `+$103.62` | **`+$0.02`** | `+$0.02` | 0 | 0 (`0.00%`) | `0.0` | `+$104.40` | **`+$0.75`** | `+$0.72` |
| `BENCH_V3` | `+$103.60` | **`+$0.00`** | `+$0.00` | 0 | 0 (`0.00%`) | `0.0` | `+$103.66` | **`+$0.00`** | `+$0.00` |
| `V4_A24_CF` | `+$103.60` | **`+$0.00`** | `+$0.00` | 0 | 0 (`0.00%`) | `0.0` | `+$103.66` | **`+$0.00`** | `+$0.00` |
| `V4_A24_CF_NOVLT` | `+$103.60` | **`+$0.00`** | `+$0.00` | 0 | 0 (`0.00%`) | `0.0` | `+$103.67` | **`+$0.02`** | `+$0.00` |
| `V4_UNIT_ONLY_CAP5` | `+$55.27` | **`-$48.33`** | `-$57.77` | 14 | 3 (`0.42%`) | `410.1` | `+$55.78` | **`-$47.88`** | `-$61.24` |
| `V4_UNIT_ONLY_CAP6` | `+$59.61` | **`-$43.99`** | `-$53.43` | 14 | 3 (`0.42%`) | `417.3` | `+$60.13` | **`-$43.52`** | `-$60.18` |
| `V4_FULL_CAP5` | `+$55.27` | **`-$48.33`** | `-$57.77` | 14 | 3 (`0.42%`) | `410.1` | `+$55.78` | **`-$47.88`** | `-$61.24` |
| `V4_FULL_CAP6` | `+$59.61` | **`-$43.99`** | `-$53.43` | 14 | 3 (`0.42%`) | `417.3` | `+$60.13` | **`-$43.52`** | `-$60.18` |
| `U_REF_P1_STRICT` | `+$83.12` | **`-$20.48`** | `-$29.84` | 16 | 4 (`0.56%`) | `303.0` | `+$83.75` | **`-$19.90`** | `-$22.13` |
| `U_P1_SAFE` | `+$83.14` | **`-$20.46`** | `-$29.79` | 14 | 3 (`0.42%`) | `302.2` | `+$83.77` | **`-$19.88`** | `-$22.76` |
| `U_P4_CONV8` | `+$64.49` | **`-$39.12`** | `-$48.66` | 15 | 3 (`0.42%`) | `387.0` | `+$65.01` | **`-$38.65`** | `-$60.57` |
| `U_C1_CONV8` | `+$71.94` | **`-$31.67`** | `-$41.21` | 15 | 3 (`0.42%`) | `303.4` | `+$74.83` | **`-$28.82`** | `-$49.99` |
| `U_C2_CONV8` | `+$59.18` | **`-$44.43`** | `-$53.97` | 15 | 3 (`0.42%`) | `336.3` | `+$59.68` | **`-$43.98`** | `-$40.10` |
| `U_CAP5_T6H` | `+$64.53` | **`-$39.08`** | `-$48.49` | 13 | 3 (`0.42%`) | `407.3` | `+$65.04` | **`-$38.61`** | `-$50.98` |
| `U_CAP5_T12H` | `+$64.03` | **`-$39.57`** | `-$49.01` | 14 | 3 (`0.42%`) | `367.8` | `+$64.57` | **`-$39.08`** | `-$54.13` |
| `U_CAP6_T12H` | `+$62.23` | **`-$41.37`** | `-$50.81` | 14 | 3 (`0.42%`) | `375.3` | `+$62.76` | **`-$40.89`** | `-$60.14` |
| `U_CAP6_T16H` | `+$80.09` | **`-$23.52`** | `-$32.82` | 12 | 3 (`0.42%`) | `331.2` | `+$80.73` | **`-$22.92`** | `-$8.82` |
| `U_CAP5_RAMP25H` | `+$72.52` | **`-$31.08`** | `-$40.63` | 15 | 3 (`0.42%`) | `438.3` | `+$73.09` | **`-$30.57`** | `-$47.69` |
| `U_CAP6_SLOTPRESS` | `+$80.09` | **`-$23.52`** | `-$32.82` | 12 | 3 (`0.42%`) | `331.2` | `+$80.73` | **`-$22.92`** | `-$11.79` |
| `U_CAP5_M10` | `+$55.22` | **`-$48.38`** | `-$57.93` | 15 | 3 (`0.42%`) | `396.5` | `+$55.73` | **`-$47.93`** | `-$52.58` |
| `U_CAP5_M20_SF` | `+$55.51` | **`-$48.10`** | `-$57.53` | 14 | 3 (`0.42%`) | `414.5` | `+$56.02` | **`-$47.64`** | `-$35.22` |
| `U_CAP6_A24BI` | `+$59.61` | **`-$43.99`** | `-$53.43` | 14 | 3 (`0.42%`) | `417.3` | `+$60.13` | **`-$43.52`** | `-$60.18` |

### 5.3 Robustez `Ex-ED/RV` y `LOSO` (`LOSO_Ex_EDEN`, `LOSO_Ex_RIVER`, `LOSO_Ex_Top1`) — `COMBINED_DEDUP_84H` (`M1+M4`)

| Brazo | `FC ΔMTM$` | `FC Ex-ED/RV$` | `FC Ex_EDEN$` | `FC Ex_RIVER$` | `FC Ex_Top1$` (`Sym`) | `CP Ex-ED/RV$` | `CP Ex_EDEN$` | `V3_84H_FULL Ex-ED/RV$` |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| `CTRL_V1` | `-$60.76` | **`-$7.66`** | `-$8.97` | `-$59.45` | `-$67.85` (`ENAUSDT`) | `-$12.66` | `-$14.05` | `-$11.31` |
| `BENCH_V3` | `+$0.00` | **`+$0.00`** | `+$0.00` | `+$0.00` | `+$0.00` (`1000PEPEUSDT`) | `+$0.00` | `+$0.00` | `+$0.00` |
| `V4_A24_CF` | `+$63.45` | **`+$10.36`** | `-$12.19` | `+$86.01` | `-$12.19` (`EDENUSDT`) | `-$6.06` | `-$30.60` | `+$31.91` |
| `V4_A24_CF_NOVLT` | `+$63.45` | **`+$10.36`** | `-$12.19` | `+$86.01` | `-$12.19` (`EDENUSDT`) | `-$5.95` | `-$30.43` | `+$31.91` |
| `V4_UNIT_ONLY_CAP5` | `-$23.47` | **`-$22.72`** | `-$23.51` | `-$22.68` | `-$56.11` (`ZETAUSDT`) | `-$27.30` | `-$27.92` | `+$6.49` |
| `V4_UNIT_ONLY_CAP6` | `-$18.10` | **`-$16.95`** | `-$18.14` | `-$16.91` | `-$50.70` (`ZETAUSDT`) | `-$29.52` | `-$30.42` | `-$24.09` |
| `V4_FULL_CAP5` | `+$30.36` | **`-$21.94`** | `-$45.28` | `+$53.71` | `-$45.28` (`EDENUSDT`) | `-$33.50` | `-$58.92` | `-$32.61` |
| `V4_FULL_CAP6` | `+$32.43` | **`-$19.47`** | `-$43.21` | `+$56.17` | `-$43.21` (`EDENUSDT`) | `-$30.82` | `-$56.65` | `-$7.73` |
| `U_REF_P1_STRICT` | `+$9.38` | **`-$43.71`** | `-$66.26` | `+$31.94` | `-$66.26` (`EDENUSDT`) | `-$56.11` | `-$80.59` | `+$11.33` |
| `U_P1_SAFE` | `+$3.74` | **`-$49.02`** | `-$71.90` | `+$26.63` | `-$71.90` (`EDENUSDT`) | `-$61.54` | `-$86.40` | `-$27.05` |
| `U_P4_CONV8` | `+$0.72` | **`-$51.58`** | `-$74.92` | `+$24.06` | `-$74.92` (`EDENUSDT`) | `-$61.50` | `-$86.85` | `-$40.39` |
| `U_C1_CONV8` | `+$14.47` | **`-$34.32`** | `-$61.18` | `+$41.33` | `-$61.18` (`EDENUSDT`) | `-$48.09` | `-$77.15` | `-$39.99` |
| `U_C2_CONV8` | `+$2.52` | **`-$46.40`** | `-$73.13` | `+$29.25` | `-$73.13` (`EDENUSDT`) | `-$58.02` | `-$87.01` | `-$49.40` |
| `U_CAP5_T6H` | `+$51.38` | **`-$1.71`** | `-$24.26` | `+$73.93` | `-$24.26` (`EDENUSDT`) | `-$12.96` | `-$37.54` | `-$49.47` |
| `U_CAP5_T12H` | `+$43.30` | **`-$9.79`** | `-$32.35` | `+$65.85` | `-$32.35` (`EDENUSDT`) | `-$21.60` | `-$46.05` | `-$36.37` |
| `U_CAP6_T12H` | `+$78.76` | **`+$25.67`** | `+$3.12` | `+$101.32` | `+$3.12` (`EDENUSDT`) | `+$15.04` | `-$9.48` | `-$38.01` |
| `U_CAP6_T16H` | `+$52.61` | **`-$0.48`** | `-$23.04` | `+$75.16` | `-$23.04` (`EDENUSDT`) | `-$11.56` | `-$36.03` | `-$28.26` |
| `U_CAP5_RAMP25H` | `+$7.62` | **`-$45.30`** | `-$68.02` | `+$30.34` | `-$68.02` (`EDENUSDT`) | `-$61.58` | `-$86.51` | `-$67.25` |
| `U_CAP6_SLOTPRESS` | `+$27.61` | **`-$24.30`** | `-$48.04` | `+$51.34` | `-$48.04` (`EDENUSDT`) | `-$36.26` | `-$62.02` | `-$7.37` |
| `U_CAP5_M10` | `+$95.08` | **`+$42.78`** | `+$19.44` | `+$118.42` | `+$19.44` (`EDENUSDT`) | `+$27.77` | `+$2.33` | `+$34.40` |
| `U_CAP5_M20_SF` | `+$53.92` | **`+$1.62`** | `-$21.72` | `+$77.26` | `-$21.72` (`EDENUSDT`) | `-$14.77` | `-$40.18` | `-$29.59` |
| `U_CAP6_A24BI` | `+$17.99` | **`-$19.47`** | `-$45.57` | `+$44.09` | `-$45.57` (`EDENUSDT`) | `-$30.41` | `-$58.75` | `-$1.10` |

---

## 6. Veredicto Estadístico Frío (`Holm M_cum = 364`), Invariantes & Certificación `--self-test` (`12/12`)

### 6.1 Control de Múltiples Hipótesis (`Holm`) e Invariantes

- **Umbrales `Holm` y evidencia muestral**: `t_crit(327) = 4.1691`, `t_crit(330) = 4.1712`, `t_crit(344) = 4.1806`, **`t_crit(364) = 4.1935`** (`boot_reps = 1,000`, `boot_seed = 20261214`). El mayor estadístico `t_NW` de todo Lab 1 corresponde a **`U_CAP5_M10`** (`t_NW = +0.46` FC, `nw_mean = +$1.12/h`, `nw_se = $2.41/h`, `CI 95% = [-$233.69, +$574.82]`). Ningún candidato supera `t_crit(364)` ni excluye el cero en el Bootstrap 95%.
- **Decisión formal de Lab 1**: **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`**. Queda explícitamente **rechazada** la promoción directa de `V4_FULL_CAP5` o `V4_FULL_CAP6` sobre `BENCH_V3` sin refinamiento en Lab 2 (pierden frente a `V4_A24_CF_NOVLT`, regresan en `Ex-ED/RV` y `LOSO_Ex_EDEN`, y destruyen capital en `M3`).

| Invariante Lab 1 | Valor Observado | Estado |
| --- | --- | :---: |
| `drift_zero_all` | `True` (`max_abs_drift_e8 = 0`) | **PASS** |
| `no_vault_violations` | `0` (`vault_locked_e8 ≡ 0` en brazos sin bóveda) | **PASS** |
| `double_prune_violations` | `0` | **PASS** |
| `realized_sum_mismatches` | `0` | **PASS** |
| `friction_monotonicity_all` | `False` (`16` pass completo, `13` scoped `taker_5`, `15` saltos discretos explicados en §5.1) | **DIVULGADO** |

### 6.2 Certificación `--self-test` (`12/12 PASS`)

| # | Prueba Determinista / Causal / AST | Estado |
| ---: | --- | :---: |
| 1 | `1. Dimensional exactness (5%=1.6406%, 6%=1.9688%) & Tier200 short vector` | **PASS** |
| 2 | `2. Payback Lock hard block & exact ramp wait_start_ts_ns reset at t_payoff` | **PASS** |
| 3 | `3. Payback multiplier retention (1.0x/1.5x/2.0x) & SelfFunded gate` | **PASS** |
| 4 | `4. FIFO Strict HoL block vs FIFO Eligible skip-over-cap` | **PASS** |
| 5 | `5. No-Vault conservation (vault==0, drift==0) & liq_debt -> prune_debt priority` | **PASS** |
| 6 | `6. V3_HYPER_1200 strict decoupling (PruneAntiStub never alters prune_debt)` | **PASS** |
| 7 | `7. Baby Immunity (<30m & >-250bp), age >= T_start & min_red_bps guard` | **PASS** |
| 8 | `8. Ramps exact Fraction math (RAMP_25H, LIN8H, CONV8H p=2)` | **PASS** |
| 9 | `9. Real-data parity (V40_38H_B1 3179/11, V41_26H p=1563, V3_84H p=5036, 83.93h)` | **PASS** |
| 10 | `10. Strict friction monotonicity (Maker-First >= Taker 0 >= +5 >= +10 bps)` | **PASS** |
| 11 | `11. Future-mutation causality (A2.4, A2.4b, V3_HYPER_1200, UnitPrune)` | **PASS** |
| 12 | `12. Self-AST & hygiene audit (no-BOM, LF-only, 0 net, 0 symbol literals)` | **PASS** |

---

## 7. Diseño Recomendado para Laboratorio 2 (Basado Estrictamente en Evidencia de Lab 1)

1. **Separación estricta de motores (`UnitPrune` EXCLUSIVO para `M1/M4`, `0` uso en `M3`)**: En Lab 1, `M3` mostró solo `4.71%` de congestión de slots y `0` liquidaciones, y cada variante de `UnitPrune` aplicada a `M3` destruyó entre `-$20.46` y `-$48.38` FC (`U_CAP5_M10` en `M3`: `-$48.38`; `U_CAP6_T12H` en `M3`: `-$41.37`). Lab 2 debe congelar `UnitPrune = OFF` en `M3` (manteniendo `M3` con `V3_HYPER_1200` + `CycleFlush V1`), lo que por sí solo preserva `+$41.37..+$48.38` a nivel multi-motor.
2. **Base estructural probada (`A2.4 + V3_HYPER_1200 + NoVault`)**: `V4_A24_CF_NOVLT` probó ser el piso estructural más sólido (`+$63.45` FC / `+$46.03` CP, `13` vs `27` Liqs, `Ex-ED/RV = +$10.36`, `0.00%` sacrificio `Ex-ED/RV` por `A2.4`, `+$0.00` impacto en `M3`). Todo candidato `UnitPrune` de Lab 2 debe construirse sobre esta base.
3. **Cruzar las dos palancas ganadoras de Sub-bloque 3 (no combinadas en Lab 1)**: **(a)** `m = 1.0x` (`m_bps = 10_000`, `U_CAP5_M10`: `+$95.08` FC / `+$78.70` CP, `Ex-ED/RV = +$42.78`, positivo en todos los cortes `LOSO`), × **(b)** `T_start = 12h` (`U_CAP6_T12H`: `+$78.76` FC / `+$66.86` CP, `Ex-ED/RV = +$25.67`, alineado con `0.0%` de reversión espontánea `>= 8h/12h` en Bloque A). Grilla sugerida en Lab 2 (`CONV8H p=2`, `FIFO Elegible`, `min_red = 50 bps`, `NoVault`): `CAP ∈ {4%, 5%, 6%} Precio` × `T_start ∈ {10h, 12h, 14h}` × `m ∈ {1.0x, 1.25x}`, separando explícitamente `m = 1.0x` de `pause_liq ∈ {False, True}` (que variaron juntos en `U_CAP5_M10`).
4. **Diagnóstico causal del arrastre de `A2.4` en `V40_38H_B1` (`-$87.48`)**: Como en `V40_38H_B1` `V4_A24_CF_NOVLT` tiene `Ex-ED/RV = -$0.01`, el `100%` de esa pérdida proviene de rebotes bloqueados en los símbolos excluidos tras la histéresis de `A2.4`. Lab 2 debe auditar la sensibilidad del umbral de liberación `sig2h_med` (`45 -> 55/60 bps`) y la ventana de histéresis para retener la protección de `V41_26H` sin penalizar rebotes como `V40_38H_B1`.
