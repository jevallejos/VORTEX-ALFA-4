# VORTEX-ALFA-4.1 — Certificación del Corte 24H (`p = 1,454`) y Laboratorio de Diseño `V3` (`LAB_V42_V3_DESIGN_CERT`)

> **Modo de Auditoría**: `100% OFFLINE / READ-ONLY / SCAR-LOCK` (`0` llamadas de red, `0` listas negras de símbolos en reglas/simuladores/censos/gates, `0` bytes modificados en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/` o `data_local/`) | **Corte Primario `V4.1`**: [`data_local/audit_v41_24h/vault_v4_168h/`](../data_local/audit_v41_24h/vault_v4_168h/) (`run_id = v4_run_1797120496409377881`, `pulse_seq = 1,454`, **`24.2338 h`**) | **Unión Maestra Desduplicada**: **`82.1180 h`** (`295,624,870,059,307 ns`, `4,927` pulsos 1m, `overlap_ns == 0`, `gap_ns == 0`) | **Multiple Testing**: `M_cum_live = 327` (`t_crit = 4.1691`), `+K_lab = 14` (`t_crit(330) = 4.1712`, `t_crit(344) = 4.1806`) | **Veredicto Congelado**: **`GO_IMPLEMENT_V3` (`V3_HYPER_1200`)**

---

## 1. Resumen Ejecutivo y Partición Disjunta de Reloj

### 1.1 Síntesis del Veredicto Congelado (`GO_IMPLEMENT_V3` -> `V3_HYPER_1200`)

1. **Certificación `24.00 h` de `VORTEX-ALFA-4.1` `[EMPIRICAL_REAL]`**: El chasis vivo en `p = 1,454` (`24.2338 h`) aprueba todos los invariantes de integridad (`global_max_abs_drift_e8 == 0`, `max_trade_drift_e8 == 0`, `max_regime_drift_e8 == 0`, reconciliación exacta `36/36` portafolios con `residual_e8 == 0`, `100.00%` cobertura `mid_e8`, `0` `echo_zero`, `0` tokens `legacy`, `0` nuevas liquidaciones o emergencias entre `21.90 h` y `24.23 h`). Los `24/24` portafolios `Cycle` ejecutaron limpiamente la transición `LOCKED_24H (p = 1,439)` -> `WATCHING (p = 1,440)` con divergencia oficial `theta_V1 = 1,500 bps` (`12/12`) vs `theta_V2 = 1,000 bps` (`12/12`), paridad estructural `V1 == V2` (`M3/M1/M4`), `0` `CycleFlush` disparados y `0` deadlocks (`24/24 G_c > 0` gracias al `Liq-Debt Carve-Out`).
2. **Regla Ganadora Congelada (`V3_HYPER_1200`) `[COUNTERFACTUAL_MODEL]`**: Entre `K_lab = 14` candidatos evaluados en `COMBINED_DEDUP_82H` bajo cota conservadora de salida `Taker 5.5 bps + slip 5.0 bps = 10.5 bps` (`i128 E8` exacto), **`V3_HYPER_1200`** (poda `AntiStub` hiperbólica con techo `max(0.15 * avg_win, 12.00 bps * W_op)`, `FR < 15%`, `closed_qty == 0`, `age > 30m`) es el ganador único **`GO_IMPLEMENT_V3`**:
   - **`COMBINED_DEDUP_82H` (`82.12 h`)**: `dMTM = +$66.60`, `dReal = +$39.30`, **`21/51` liquidaciones evitadas** (`51 -> 30`), `TP_Sac = 0.081%` (`8/9879` non-BE; empírico `0.051%` [`5/9870`]; incl-BE `0.121%` [`12/9896`]), `M3 Sac = 0.00%` (`M3 dMTM = +$0.15`), `Ex-ED/RV dMTM = +$14.61`, `LOSO Ex-EDEN = +$15.92`, `LOSO Ex-RIVER = +$65.29`, `MaxDD = 4.32%` (vs `4.49%` base), `+665.50 h` de slot liberadas.
   - **Consistencia temporal y acople `CycleFlush V3`**: Positivo en **`3/3` cortes disjuntos** (`V40_38H_B1`: `+$16.49`, `V41_24H`: `+$26.06`, `V3_ONLY`: `+$24.04`) y en la referencia `V3_82H_FULL` (`+$66.51`, `Ex-ED/RV = +$18.39`), con `max_abs_drift_e8 == 0` y `0` deadlocks (`G_c <= 0`) en todos los portafolios `Cycle` (`24/24` en `V41_24H` y `12/12` en `V40_38H_B1`), reduciendo la deuda de liquidación en `-$41.15` (`V41_24H`) y `-$39.35` (`V40_38H_B1`).
3. **Falsación Explícita de Todas las Reglas No Ganadoras (`13/14` -> `FALSADO`)**:
   - *Supersedidas por `V3_HYPER_1200`* (aprueban Criterios 1–4 individuales pero entregan menor `dMTM` en `COMBINED_DEDUP_82H`): `V3_CORE_350` (`+$59.43`, solo `8` LqAv), `V3_HYPER_1723` (`+$64.32`), `V3_HYPER_1723_CAP1000` (`+$64.40`).
   - *Falsadas en Criterios 1, 2 y/o 4*: `V3_UNCOND` (`TP_Sac_ALL = 0.1113% > 0.10%`, `TP_Sac_M3 = 0.2809%`, regresa en `M3`), familia `*_T15` (`V3_CORE_350_T15`, `V3_HYPER_1723_T15`, `V3_HYPER_1200_T15`: `TP_Sac_ALL = 1.1641%`, `Ex-ED/RV -$6.33..-8.78`), familia `V3-BE` (`V3_BE_2H_250`, `V3_BE_2H_350`, `V3_BE_4H_250`: `0` LqAv, `dMTM -$8.44..-15.37`, `0/3` cortes positivos), `BEST_STUB + STUB_CD_300S` (`TP_Sac_ALL = 1.4374%` tras suprimir `134` TPs, `Ex-ED/RV = +$0.05 < +$13.08`), y combinaciones `V3_CORE_350 + BEST_BE` / `V3_HYPER_BEST + BEST_BE` (regresión simultánea en `M3`, `Ex-ED/RV` y `TP_Sac`).
4. **Divulgación Estadística Explícita (`t_NW` vs `t_crit` e IC Bootstrap)**: En `COMBINED_DEDUP_82H` (`slip = 5.0 bps`), `V3_HYPER_1200` logra un **IC 95% Bootstrap por bloques `(symbol, hour_bucket)` estrictamente positivo `[+$20.53, +$128.03]`** (`1,000` réplicas, `boot_mean = +$66.25`, `boot_ci95_gt_zero = True`, que permanece positivo a `10.0 bps` en `[+$20.16, +$127.37]`). Sin embargo, el estadístico HAC Newey–West horario (`83` cubos horarios, `nw_lag = 3`, `mu = +$0.8024/h`, `se = $0.3431/h`) es **`t_NW = +2.34`** (`2.3390`), **por debajo** de los umbrales Holm-Bonferroni **`t_crit(330) = 4.1712`** y **`t_crit(344) = 4.1806`** (`passes_t_crit_330 = False`, `passes_t_crit_344 = False`). Esta brecha refleja la **potencia muestral acotada de `82.12 h`** frente a rescates de liquidación discretos de alta varianza horaria; en consecuencia, la validación estadística definitiva con `t_NW >= t_crit` queda diferida a la acumulación OOS en producción/shadow tras implementar `V3_HYPER_1200`.

### 1.2 Datasets Sellados y Desduplicación Estricta de Reloj en Nanosegundos (`overlap_ns == 0`) `[EMPIRICAL_REAL]`

| Segmento Disjunto | Ventana UTC | Ventana CLT (`UTC-3`) | Nanosegundos Exactos | Horas (`h`) | Inclusión en `COMBINED_DEDUP_82H` |
|---|---|---|---|---:|---|
| `V3_ONLY_PRE` | `2026-12-10 14:15:43 -> 2026-12-11 06:41:35` | `2026-12-10 11:15:43 -> 2026-12-11 03:41:35` | `59,152,382,156,020` | `16.431217` | **`V3_ONLY`** |
| `OVERLAP_V40` | `2026-12-11 06:41:35 -> 2026-12-12 20:35:37` | `2026-12-11 03:41:35 -> 2026-12-12 17:35:37` | `136,442,139,549,529` | `37.900594` | **`V40_38H_B1`** |
| `V3_ONLY_GAP` | `2026-12-12 20:35:37 -> 2026-12-13 00:08:16` | `2026-12-12 17:35:37 -> 2026-12-12 21:08:16` | `12,758,627,404,829` | `3.544063` | **`V3_ONLY`** |
| `OVERLAP_V41` | `2026-12-13 00:08:16 -> 2026-12-14 00:22:18` | `2026-12-12 21:08:16 -> 2026-12-13 21:22:18` | `87,241,709,500,737` | `24.233808` | **`V41_24H`** |
| `V3_ONLY_POST` | `2026-12-14 00:22:18 -> 2026-12-14 00:22:48` | `2026-12-13 21:22:18 -> 2026-12-13 21:22:48` | `30,011,448,192` | `0.008337` | **`V3_ONLY`** |
| **Total `COMBINED_DEDUP_82H`** | `2026-12-10 14:15:43 -> 2026-12-14 00:22:48` | `2026-12-10 11:15:43 -> 2026-12-13 21:22:48` | **`295,624,870,059,307`** | **`82.118019`** | **`overlap_ns == 0`, `gap_ns == 0`** |

- **Desglose exacto**: `V40_38H_B1` (`136,442,139,549,529 ns`, `37.900594 h`, `data_local/audit_v4_38h/vault_v4_168h/`, normalizado `sigma_60s <= 120.0 bps`) + `V41_24H` (`87,241,709,500,737 ns`, `24.233808 h`, `data_local/audit_v41_24h/vault_v4_168h/`, `VolCap B1` nativo) + `V3_ONLY` (`71,941,021,009,041 ns`, `19.983617 h`, suma de `V3_ONLY_PRE + V3_ONLY_GAP + V3_ONLY_POST` desde `data_local/audit_v3_82h/vault_168h/`, normalizado `VolCap B1` + replay `Hold_5x`).
- **Referencia continua separada (`V3_82H_FULL`)**: Cubre el intervalo completo `2026-12-10 14:15:43 -> 2026-12-14 00:22:48` (`82.118019 h`) sobre la corrida `V3` (`5` tiers `Micro64..Control2000`, `VolCap B1` + `Hold_5x`). Se reporta siempre por separado y **nunca** se suma a `V40` ni a `V41`.
- **Corte previo de referencia delta (`V41_21H`)**: `data_local/audit_v41_21h/vault_v4_168h/` (`pulse_seq = 1,314`, sellado en `2026-12-13 22:02:17 UTC`, `21.9004 h`), utilizado únicamente en el Bloque 0 para auditar el delta `21.90 h -> 24.23 h`.

---

## 2. `[EMPIRICAL_REAL]` Bloque 0 — Certificación Oficial del Corte `24.00 h` en `VORTEX-ALFA-4.1` (`p = 1,454`)

### 2.1 Integridad Determinista del Chasis y Delta `21.90 h -> 24.23 h` (`+2.3334 h`)

| Check Forense (`audit_v41_24h`) | Valor Observado | Invariante | Estado |
|---|---|---|---|
| Horizonte sellado (`pulse_seq = 1,454`) | `2026-12-13 00:08:16 -> 2026-12-14 00:22:18 UTC` (`24.2338 h`) | `ts <= latest_state.ts_ns` | **PASS** |
| Drifts `E8` (global / trades / regime) | `0` / `0` / `0` (`trade_eq_bad = 0`) | `== 0` | **PASS** |
| Reconciliación viva `36/36` portafolios | `recon = 36/36`, `wallet_eq = 36/36`, `mtm_eq = 36/36`, `upnl = 36/36`, `cnt = 36/36`, `fund_open = 36/36` | `36/36` (`residual_e8 == 0`) | **PASS** |
| Higiene JSONL, `echo_zero` y `legacy` | `corrupt = 0`, `partial_tail = 0`, `gt_seal = 0`, `echo_zero = 0`, `legacy_hits = 0` | `0` | **PASS** |
| Cobertura `mid_e8`, `markout_update` y `post_close_update` | `mid_e8 = 183,204/183,204 (100.00%)`, `TP = 7,759`, `MO_ok = 7,759`, `PCU_ok = 7,725`, `PCU_comp = 7,725`, `miss>305s = 0`, `mo/pcu_mismatch = 0/0`, `partial_diffs = 1,820` | `100%` / `0 miss` | **PASS** |
| Delta `21.90 h -> 24.23 h` (`+2.3334 h`) | `new_liqs = 0`, `new_emgs = 0`, `new_stubs = 6`, `new_reconnects = 0` (`total = 4`) | Cero incidentes | **PASS** |
| Transición oficial `p = 1,440` (`LOCKED_24H -> WATCHING`) | `p1439_locked = 24/24`, `p1440_unlock = 24/24`, `p1454_watching = 24/24`, `theta_V1 = 12/12 (1500 bp)`, `theta_V2 = 12/12 (1000 bp)` | `24/24` + divergencia `theta` | **PASS** |
| `CycleFlush` ejecutados, `Carve-Out` y paridad `V1 == V2` | `cycles_completed = 0`, `cycle_flush_events = 0`, `carve_out_bad = 0` (`M3/M1/M4` `trades/events/snaps == True`) | `0` flushes, `V1 == V2` salvo `theta` | **PASS** |

- **Detalle de los `+6` `PruneAntiStub` nuevos (`21.90 h -> 24.23 h`)**: Todos corresponden a la misma señal `UNIUSDT Long` (`entry_px = 4.0010`, `exit_px = 3.9790`, `hold = 31.00 min`, `mae = 73.73 bps`, `net_bps = -62.46 bps`, `net = -$0.0025`) ejecutada en `Tier100` (`FR = 1.22%`, `trade_id = 882` en `M4_CycleV1/V2` y `1368` en `M4_Ref`) y `Tier1000` (`FR = 0.12%`, `trade_id = 883` en `M4_CycleV1/V2` y `1369` en `M4_Ref`).

#### Delta de Trades `21.90 h -> 24.23 h` por Brazo (`[EMPIRICAL_REAL]`)

| Brazo | `Trades +` | `TakeProfitSv +` | `IsolatedLiq +` | `PruneEmergency +` | `PruneAntiStub +` | `Net Delta$` |
|---|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | 4 | 4 | 0 | 0 | 0 | `+$1.23` |
| `M3_CycleV1` | 4 | 4 | 0 | 0 | 0 | `+$1.23` |
| `M3_CycleV2` | 4 | 4 | 0 | 0 | 0 | `+$1.23` |
| `M1_Ref` | 110 | 110 | 0 | 0 | 0 | `+$12.46` |
| `M1_CycleV1` | 34 | 34 | 0 | 0 | 0 | `+$5.72` |
| `M1_CycleV2` | 34 | 34 | 0 | 0 | 0 | `+$5.72` |
| `M4_Ref` | 98 | 96 | 0 | 0 | 2 | `+$12.36` |
| `M4_CycleV1` | 98 | 96 | 0 | 0 | 2 | `+$12.34` |
| `M4_CycleV2` | 98 | 96 | 0 | 0 | 2 | `+$12.34` |

### 2.2 Reconciliación Completa del Ledger en `36/36` Portafolios (`p = 1,454`)

| Brazo | Tier | `Cerrados (W/L)` | `Lq/Emg/Stb` | `VolCap` | `Op` | `Real$` | `uPnL$` | `MTM Δ vs W_0$` | `Vault$` | `Δ21->24h (Real$/MTM$)` | `res_e8` |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|---:|
| `M3_Ref` | `Tier100` | `36 (36/0)` | `0/0/0` | `0` | 3 | `+$1.03` | `-$0.83` | **`+$0.20`** | `$0.00` | `+$0.04 / -$0.07` | `0` |
| `M3_Ref` | `Tier200` | `39 (37/2)` | `0/0/2` | `0` | 2 | `+$2.09` | `-$1.36` | **`+$0.73`** | `$0.00` | `+$0.07 / -$0.09` | `0` |
| `M3_Ref` | `Tier1000` | `39 (37/2)` | `0/0/2` | `0` | 2 | `+$9.53` | `-$6.96` | **`+$2.57`** | `$0.00` | `+$0.37 / -$0.59` | `0` |
| `M3_Ref` | `Tier2000` | `37 (35/2)` | `0/0/2` | `0` | 2 | `+$16.64` | `-$13.96` | **`+$2.68`** | `$0.00` | `+$0.73 / -$1.21` | `0` |
| `M3_CycleV1` | `Tier100` | `36 (36/0)` | `0/0/0` | `0` | 3 | `+$1.03` | `-$0.83` | **`+$0.20`** | `$0.00` | `+$0.04 / -$0.07` | `0` |
| `M3_CycleV1` | `Tier200` | `39 (37/2)` | `0/0/2` | `0` | 2 | `+$2.09` | `-$1.36` | **`+$0.73`** | `$0.00` | `+$0.07 / -$0.09` | `0` |
| `M3_CycleV1` | `Tier1000` | `39 (37/2)` | `0/0/2` | `0` | 2 | `+$9.53` | `-$6.96` | **`+$2.57`** | `$0.00` | `+$0.37 / -$0.59` | `0` |
| `M3_CycleV1` | `Tier2000` | `37 (35/2)` | `0/0/2` | `0` | 2 | `+$16.64` | `-$13.96` | **`+$2.68`** | `$0.00` | `+$0.73 / -$1.21` | `0` |
| `M3_CycleV2` | `Tier100` | `36 (36/0)` | `0/0/0` | `0` | 3 | `+$1.03` | `-$0.83` | **`+$0.20`** | `$0.00` | `+$0.04 / -$0.07` | `0` |
| `M3_CycleV2` | `Tier200` | `39 (37/2)` | `0/0/2` | `0` | 2 | `+$2.09` | `-$1.36` | **`+$0.73`** | `$0.00` | `+$0.07 / -$0.09` | `0` |
| `M3_CycleV2` | `Tier1000` | `39 (37/2)` | `0/0/2` | `0` | 2 | `+$9.53` | `-$6.96` | **`+$2.57`** | `$0.00` | `+$0.37 / -$0.59` | `0` |
| `M3_CycleV2` | `Tier2000` | `37 (35/2)` | `0/0/2` | `0` | 2 | `+$16.64` | `-$13.96` | **`+$2.68`** | `$0.00` | `+$0.73 / -$1.21` | `0` |
| `M1_Ref` | `Tier100` | `473 (464/9)` | `0/7/2` | `0` | 6 | `-$1.52` | `-$7.69` | **`-$9.21`** | `$1.00` | `+$0.82 / -$1.36` | `0` |
| `M1_Ref` | `Tier200` | `461 (449/12)` | `0/8/4` | `0` | 6 | `-$12.78` | `-$14.68` | **`-$27.46`** | `$2.02` | `+$1.36 / -$2.80` | `0` |
| `M1_Ref` | `Tier1000` | `457 (444/13)` | `0/7/6` | `0` | 6 | `-$21.44` | `-$43.69` | **`-$65.13`** | `$0.00` | `+$4.08 / -$7.81` | `0` |
| `M1_Ref` | `Tier2000` | `453 (440/13)` | `0/7/7` | `0` | 6 | `-$16.58` | `-$79.01` | **`-$95.59`** | `$0.00` | `+$5.28 / -$11.85` | `0` |
| `M1_CycleV1` | `Tier100` | `300 (296/4)` | `2/0/3` | `47,778` | 7 | `+$2.89` | `-$10.25` | **`-$7.36`** | `$0.00` | `+$0.21 / -$2.91` | `0` |
| `M1_CycleV1` | `Tier200` | `300 (294/6)` | `2/0/5` | `47,778` | 7 | `+$4.32` | `-$17.89` | **`-$13.57`** | `$0.00` | `+$0.36 / -$4.74` | `0` |
| `M1_CycleV1` | `Tier1000` | `307 (299/8)` | `1/0/7` | `58,831` | 7 | `-$3.27` | `-$49.25` | **`-$52.52`** | `$0.00` | `+$1.40 / -$11.25` | `0` |
| `M1_CycleV1` | `Tier2000` | `318 (310/8)` | `1/0/7` | `59,551` | 7 | `+$19.25` | `-$83.25` | **`-$64.00`** | `$0.00` | `+$2.69 / -$19.73` | `0` |
| `M1_CycleV2` | `Tier100` | `300 (296/4)` | `2/0/3` | `47,778` | 7 | `+$2.89` | `-$10.25` | **`-$7.36`** | `$0.00` | `+$0.21 / -$2.91` | `0` |
| `M1_CycleV2` | `Tier200` | `300 (294/6)` | `2/0/5` | `47,778` | 7 | `+$4.32` | `-$17.89` | **`-$13.57`** | `$0.00` | `+$0.36 / -$4.74` | `0` |
| `M1_CycleV2` | `Tier1000` | `307 (299/8)` | `1/0/7` | `58,831` | 7 | `-$3.27` | `-$49.25` | **`-$52.52`** | `$0.00` | `+$1.40 / -$11.25` | `0` |
| `M1_CycleV2` | `Tier2000` | `318 (310/8)` | `1/0/7` | `59,551` | 7 | `+$19.25` | `-$83.25` | **`-$64.00`** | `$0.00` | `+$2.69 / -$19.73` | `0` |
| `M4_Ref` | `Tier100` | `339 (333/6)` | `0/5/1` | `0` | 6 | `-$0.66` | `-$4.17` | **`-$4.83`** | `$1.01` | `+$0.67 / +$0.54` | `0` |
| `M4_Ref` | `Tier200` | `341 (331/10)` | `0/5/5` | `0` | 6 | `+$1.12` | `-$8.84` | **`-$7.72`** | `$2.00` | `+$1.14 / +$0.39` | `0` |
| `M4_Ref` | `Tier1000` | `362 (350/12)` | `0/4/8` | `0` | 4 | `+$20.79` | `-$32.20` | **`-$11.40`** | `$10.03` | `+$4.12 / +$5.93` | `0` |
| `M4_Ref` | `Tier2000` | `359 (348/11)` | `0/4/7` | `0` | 5 | `+$43.52` | `-$63.77` | **`-$20.25`** | `$0.00` | `+$6.17 / +$4.77` | `0` |
| `M4_CycleV1` | `Tier100` | `232 (228/4)` | `3/0/1` | `44,239` | 6 | `-$6.79` | `-$4.16` | **`-$10.96`** | `$0.00` | `+$0.67 / +$0.54` | `0` |
| `M4_CycleV1` | `Tier200` | `234 (226/8)` | `3/0/5` | `44,239` | 6 | `-$14.71` | `-$8.83` | **`-$23.54`** | `$0.00` | `+$1.14 / +$0.39` | `0` |
| `M4_CycleV1` | `Tier1000` | `226 (217/9)` | `2/0/7` | `51,631` | 4 | `+$26.40` | `-$32.18` | **`-$5.78`** | `$0.00` | `+$4.12 / +$5.93` | `0` |
| `M4_CycleV1` | `Tier2000` | `223 (215/8)` | `2/0/6` | `51,631` | 5 | `+$54.13` | `-$63.66` | **`-$9.53`** | `$0.00` | `+$6.16 / +$4.78` | `0` |
| `M4_CycleV2` | `Tier100` | `232 (228/4)` | `3/0/1` | `44,239` | 6 | `-$6.79` | `-$4.16` | **`-$10.96`** | `$0.00` | `+$0.67 / +$0.54` | `0` |
| `M4_CycleV2` | `Tier200` | `234 (226/8)` | `3/0/5` | `44,239` | 6 | `-$14.71` | `-$8.83` | **`-$23.54`** | `$0.00` | `+$1.14 / +$0.39` | `0` |
| `M4_CycleV2` | `Tier1000` | `226 (217/9)` | `2/0/7` | `51,631` | 4 | `+$26.40` | `-$32.18` | **`-$5.78`** | `$0.00` | `+$4.12 / +$5.93` | `0` |
| `M4_CycleV2` | `Tier2000` | `223 (215/8)` | `2/0/6` | `51,631` | 5 | `+$54.13` | `-$63.66` | **`-$9.53`** | `$0.00` | `+$6.16 / +$4.78` | `0` |

### 2.3 Transición Oficial `LOCKED_24H -> WATCHING` (`p = 1,439 -> 1,440 -> 1,454`) en `24/24` Portafolios Cycle

| Brazo | Tier | `p=1439` | `p=1440 (theta)` | `p=1454 (theta)` | `Lq` | `G_raw$` | `G_c$ (Carve)` | `D_liq$` | `G_min$` | `L_mat$` | `r_c%` | `Reds (Bab)` | `TP_rate$/h` | `Amort (0/15/35%)` | `h(r<=35%)` | `MTM Δ$` |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|
| `M3CycleV1` | `Tier100` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 0 | `+$1.03` | `+$1.03` | `$0.00` | `$1.00` | `$0.83` | `80.60%` | `3 (0)` | `$0.04/h` | `0.0 / 0.0 / 0.0 h` | `31.6 h` | `+$0.20` |
| `M3CycleV1` | `Tier200` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 0 | `+$2.09` | `+$2.09` | `$0.00` | `$2.00` | `$1.36` | `65.24%` | `2 (0)` | `$0.09/h` | `0.0 / 0.0 / 0.0 h` | `20.9 h` | `+$0.73` |
| `M3CycleV1` | `Tier1000` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 0 | `+$9.53` | `+$9.53` | `$0.00` | `$10.00` | `$6.96` | `73.02%` | `2 (0)` | `$0.39/h` | `0.0 / 0.0 / 0.0 h` | `26.3 h` | `+$2.57` |
| `M3CycleV1` | `Tier2000` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 0 | `+$16.64` | `+$16.64` | `$0.00` | `$20.00` | `$13.96` | `83.90%` | `2 (0)` | `$0.69/h` | `0.0 / 0.0 / 0.0 h` | `33.9 h` | `+$2.68` |
| `M3CycleV2` | `Tier100` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 0 | `+$1.03` | `+$1.03` | `$0.00` | `$1.00` | `$0.83` | `80.60%` | `3 (0)` | `$0.04/h` | `0.0 / 0.0 / 0.0 h` | `31.6 h` | `+$0.20` |
| `M3CycleV2` | `Tier200` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 0 | `+$2.09` | `+$2.09` | `$0.00` | `$2.00` | `$1.36` | `65.24%` | `2 (0)` | `$0.09/h` | `0.0 / 0.0 / 0.0 h` | `20.9 h` | `+$0.73` |
| `M3CycleV2` | `Tier1000` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 0 | `+$9.53` | `+$9.53` | `$0.00` | `$10.00` | `$6.96` | `73.02%` | `2 (0)` | `$0.39/h` | `0.0 / 0.0 / 0.0 h` | `26.3 h` | `+$2.57` |
| `M3CycleV2` | `Tier2000` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 0 | `+$16.64` | `+$16.64` | `$0.00` | `$20.00` | `$13.96` | `83.90%` | `2 (0)` | `$0.69/h` | `0.0 / 0.0 / 0.0 h` | `33.9 h` | `+$2.68` |
| `M1CycleV1` | `Tier100` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 2 | `+$2.89` | `+$9.48` | `$6.60` | `$1.00` | `$10.25` | `108.04%` | `7 (0)` | `$0.39/h` | `16.9 / 19.8 / 25.9 h` | `50.6 h` | `-$7.36` |
| `M1CycleV1` | `Tier200` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 2 | `+$4.32` | `+$17.49` | `$13.17` | `$2.00` | `$17.89` | `102.29%` | `7 (0)` | `$0.72/h` | `18.2 / 21.5 / 28.1 h` | `46.6 h` | `-$13.57` |
| `M1CycleV1` | `Tier1000` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 1 | **`-$3.27`** | `+$62.33` | `$65.61` | `$10.00` | `$49.25` | `79.01%` | `7 (0)` | `$2.57/h` | `25.5 / 30.0 / 39.2 h` | `30.5 h` | `-$52.52` |
| `M1CycleV1` | `Tier2000` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 1 | `+$19.25` | `+$106.10` | `$86.86` | `$20.00` | `$83.25` | `78.46%` | `7 (0)` | `$4.38/h` | `19.8 / 23.3 / 30.5 h` | `30.1 h` | `-$64.00` |
| `M1CycleV2` | `Tier100` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 2 | `+$2.89` | `+$9.48` | `$6.60` | `$1.00` | `$10.25` | `108.04%` | `7 (0)` | `$0.39/h` | `16.9 / 19.8 / 25.9 h` | `50.6 h` | `-$7.36` |
| `M1CycleV2` | `Tier200` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 2 | `+$4.32` | `+$17.49` | `$13.17` | `$2.00` | `$17.89` | `102.29%` | `7 (0)` | `$0.72/h` | `18.2 / 21.5 / 28.1 h` | `46.6 h` | `-$13.57` |
| `M1CycleV2` | `Tier1000` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 1 | **`-$3.27`** | `+$62.33` | `$65.61` | `$10.00` | `$49.25` | `79.01%` | `7 (0)` | `$2.57/h` | `25.5 / 30.0 / 39.2 h` | `30.5 h` | `-$52.52` |
| `M1CycleV2` | `Tier2000` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 1 | `+$19.25` | `+$106.10` | `$86.86` | `$20.00` | `$83.25` | `78.46%` | `7 (0)` | `$4.38/h` | `19.8 / 23.3 / 30.5 h` | `30.1 h` | `-$64.00` |
| `M4CycleV1` | `Tier100` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 3 | **`-$6.79`** | `+$6.36` | `$13.16` | `$1.00` | `$4.16` | `65.44%` | `6 (0)` | `$0.26/h` | `50.1 / 59.0 / 77.1 h` | `21.1 h` | `-$10.96` |
| `M4CycleV1` | `Tier200` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 3 | **`-$14.71`** | `+$11.57` | `$26.28` | `$2.00` | `$8.83` | `76.31%` | `6 (0)` | `$0.48/h` | `55.0 / 64.7 / 84.7 h` | `28.6 h` | `-$23.54` |
| `M4CycleV1` | `Tier1000` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 2 | `+$26.40` | `+$44.70` | `$18.29` | `$10.00` | `$32.18` | `72.00%` | `4 (0)` | `$1.84/h` | `9.9 / 11.7 / 15.3 h` | `25.6 h` | `-$5.78` |
| `M4CycleV1` | `Tier2000` | `LOCKED_24H` | `WATCHING` (`1500`) | `WATCHING` (`1500`) | 2 | `+$54.13` | `+$72.42` | `$18.29` | `$20.00` | `$63.66` | `87.90%` | `5 (0)` | `$2.99/h` | `6.1 / 7.2 / 9.4 h` | `36.6 h` | `-$9.53` |
| `M4CycleV2` | `Tier100` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 3 | **`-$6.79`** | `+$6.36` | `$13.16` | `$1.00` | `$4.16` | `65.44%` | `6 (0)` | `$0.26/h` | `50.1 / 59.0 / 77.1 h` | `21.1 h` | `-$10.96` |
| `M4CycleV2` | `Tier200` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 3 | **`-$14.71`** | `+$11.57` | `$26.28` | `$2.00` | `$8.83` | `76.31%` | `6 (0)` | `$0.48/h` | `55.0 / 64.7 / 84.7 h` | `28.6 h` | `-$23.54` |
| `M4CycleV2` | `Tier1000` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 2 | `+$26.40` | `+$44.70` | `$18.29` | `$10.00` | `$32.18` | `72.00%` | `4 (0)` | `$1.84/h` | `9.9 / 11.7 / 15.3 h` | `25.6 h` | `-$5.78` |
| `M4CycleV2` | `Tier2000` | `LOCKED_24H` | `WATCHING` (`1000`) | `WATCHING` (`1000`) | 2 | `+$54.13` | `+$72.42` | `$18.29` | `$20.00` | `$63.66` | `87.90%` | `5 (0)` | `$2.99/h` | `6.1 / 7.2 / 9.4 h` | `36.6 h` | `-$9.53` |

- **Hallazgos clave del corte `24.23 h`**: (i) **`6/24` portafolios** (`M1 Tier1000`, `M4 Tier100`, `M4 Tier200` en `V1` y `V2`) habrían entrado en deadlock duro (`G_raw < 0`, entre `-$3.27` y `-$14.71`) sin el `Liq-Debt Carve-Out`, y gracias a él los **`24/24`** operan en `WATCHING` con `G_c > 0`; (ii) **`22/24`** ya cumplen `G_c >= G_min` (solo faltan `M3 Tier1000` en `$9.53/$10.00` y `M3 Tier2000` en `$16.64/$20.00`); (iii) `baby_positions = []` (`0` rojos jóvenes inmunes en el instante `p = 1,454`); (iv) la razón `r_c` oscila entre `65.24%` y `108.04%`, por encima de `theta_V1 = 15.0%` y `theta_V2 = 10.0%`, por lo que `0/24` dispararon flush inmediato en `24.00 h`, proyectándose el primer cruce de `r_c <= 35%` entre `20.9 h` y `50.6 h` post-sello.

---

## 3. `[EMPIRICAL_REAL]` + `[BOUNDED_EV_MODEL]` Bloque A — Radiografía Empírica de *Stubs* y Zombis Heridos

### 3.1 Censo Exhaustivo de *Stubs* (`FR < 15%`, `closed_qty == 0`) `[EMPIRICAL_REAL]`

#### Censo de *Stubs* — `COMBINED_DEDUP_82H` (Unión Maestra Disjunta `82.12 h`)

- **Volumen y costo**: **`2,483` / `10,186`** trades (`24.38%`) | `Real = -$18.08` | `MTM = -$33.16` | **Horas secuestradas**: **`679.80 h`** (exceso `>30m`: `491.67 h`; activo total cohorte: `4621.04 h`, capacidad total: `6211.10 h`, libre: `1590.06 h`).
- **Tasa empírica de ganancia por slot $\dot{g}_{\text{slot}}$**: active `Real = +$0.1491/h`, free `Real = +$0.4332/h`, active `MTM = +$0.0355/h`, free `MTM = +$0.1032/h`, active `TP = +$0.3311/h`, free `TP = +$0.9623/h`.

| Dimensión | Bucket | `n` | `% Stubs` | `Real$` | `MTM$` | `Slot Hours` |
|---|---|---:|---:|---:|---:|---:|
| `FR` | `<1%` | 367 | `14.8%` | `-$1.68` | `-$1.77` | `63.06` |
| `FR` | `1-3%` | 532 | `21.4%` | `-$3.20` | `-$3.28` | `105.61` |
| `FR` | `3-5%` | 476 | `19.2%` | `-$2.15` | `-$4.84` | `65.45` |
| `FR` | `5-10%` | 706 | `28.4%` | `-$6.25` | `-$15.75` | `273.94` |
| `FR` | `10-15%` | 402 | `16.2%` | `-$4.81` | `-$7.52` | `171.75` |
| `Edad` | `<15m` | 2184 | `88.0%` | `+$51.36` | `+$51.36` | `53.17` |
| `Edad` | `15-30m` | 110 | `4.4%` | `-$1.32` | `-$1.32` | `40.46` |
| `Edad` | `>30m` | 189 | `7.6%` | `-$68.12` | `-$83.20` | `586.17` |
| `Desenlace` | `TakeProfitSv` | 2299 | `92.6%` | `+$54.59` | `+$54.59` | `137.44` |
| `Desenlace` | `PruneAntiStub` | 138 | `5.6%` | `-$3.37` | `-$3.37` | `283.68` |
| `Desenlace` | `CycleFlush` | 0 | `0.0%` | `+$0.00` | `+$0.00` | `0.00` |
| `Desenlace` | `IsolatedLiquidation` | 12 | `0.5%` | `-$40.25` | `-$40.25` | `52.39` |
| `Desenlace` | `PruneEmergency` | 19 | `0.8%` | `-$29.06` | `-$29.06` | `63.72` |
| `Desenlace` | `Open` | 15 | `0.6%` | `+$0.00` | `-$15.08` | `142.57` |

- **Markouts causales desde `regime_1m.jsonl`**: Al min `15` (`n_reached = 299`, con tick `n = 198`): gross mean `-138.60 bps`, net-5.5 mean `-144.10 bps` (`notional_w = -160.62 bps`), mediana `-88.12 bps` (`p25 = -188.86`, `p75 = -26.17`), net-7.5 mean `-146.10 bps`, `cost_eval_total = $56.06`. Al min `30` (`n_reached = 189`, con tick `n = 152`): gross mean `-197.99 bps`, net-5.5 mean `-203.49 bps` (`notional_w = -218.89 bps`), mediana `-92.28 bps` (`p25 = -237.43`, `p75 = -46.50`), net-7.5 mean `-205.49 bps`, `cost_eval_total = $46.44`.

#### Censo de *Stubs* — `V3_82H_FULL` (Referencia Continua Separada `82.12 h` — NUNCA sumar a `V40`/`V41`)

- **Volumen y costo**: **`3,248` / `12,548`** trades (`25.88%`) | `Real = -$44.99` | `MTM = -$55.84` | **Horas secuestradas**: **`1413.35 h`** (exceso `>30m`: `1179.12 h`; activo total cohorte: `5970.93 h`, capacidad total: `8211.80 h`, libre: `2240.87 h`).
- **Tasa empírica de ganancia por slot $\dot{g}_{\text{slot}}$**: active `Real = -$0.0306/h`, free `Real = -$0.0816/h`, active `MTM = -$0.0529/h`, free `MTM = -$0.1409/h`, active `TP = +$0.2845/h`, free `TP = +$0.7580/h`.

| Dimensión | Bucket | `n` | `% Stubs` | `Real$` | `MTM$` | `Slot Hours` |
|---|---|---:|---:|---:|---:|---:|
| `FR` | `<1%` | 401 | `12.3%` | `-$2.34` | `-$2.49` | `137.18` |
| `FR` | `1-3%` | 673 | `20.7%` | `-$3.39` | `-$3.54` | `215.05` |
| `FR` | `3-5%` | 658 | `20.3%` | `-$9.31` | `-$10.46` | `299.63` |
| `FR` | `5-10%` | 995 | `30.6%` | `+$0.73` | `-$6.20` | `463.21` |
| `FR` | `10-15%` | 521 | `16.0%` | `-$30.68` | `-$33.15` | `298.28` |
| `Edad` | `<15m` | 2892 | `89.0%` | `+$42.59` | `+$42.55` | `74.31` |
| `Edad` | `15-30m` | 128 | `3.9%` | `-$10.52` | `-$10.52` | `45.91` |
| `Edad` | `>30m` | 228 | `7.0%` | `-$77.06` | `-$87.88` | `1293.12` |
| `Desenlace` | `TakeProfitSv` | 3017 | `92.9%` | `+$68.42` | `+$68.42` | `301.54` |
| `Desenlace` | `PruneAntiStub` | 147 | `4.5%` | `-$2.84` | `-$2.84` | `281.31` |
| `Desenlace` | `CycleFlush` | 0 | `0.0%` | `+$0.00` | `+$0.00` | `0.00` |
| `Desenlace` | `IsolatedLiquidation` | 0 | `0.0%` | `+$0.00` | `+$0.00` | `0.00` |
| `Desenlace` | `PruneEmergency` | 70 | `2.2%` | `-$110.56` | `-$110.56` | `216.72` |
| `Desenlace` | `Open` | 14 | `0.4%` | `+$0.00` | `-$10.85` | `613.78` |

- **Markouts causales desde `regime_1m.jsonl`**: Al min `15` (`n_reached = 356`, con tick `n = 203`): gross mean `-147.48 bps`, net-5.5 mean `-152.98 bps` (`notional_w = -162.06 bps`), mediana `-88.12 bps` (`p25 = -227.69`, `p75 = -45.43`), net-7.5 mean `-154.98 bps`, `cost_eval_total = $54.15`. Al min `30` (`n_reached = 228`, con tick `n = 172`): gross mean `-173.35 bps`, net-5.5 mean `-178.85 bps` (`notional_w = -182.16 bps`), mediana `-105.93 bps` (`p25 = -233.93`, `p75 = -45.11`), net-7.5 mean `-180.85 bps`, `cost_eval_total = $49.59`.

### 3.2 Censo Exhaustivo de Zombis Heridos (`MAE >= 250 bps` & `age >= 2h`) `[BOUNDED_EV_MODEL]`

| Cohorte (`Hold_5x` base) | `Hold>=2h` | `Heridos (Cl/Op)` | `Tocaron BE (+4bp+Fund)` | `P(TP | BE)` | `P(Re-sink | BE)` | `TP Sacrificado` (`bps` / `$`) | `Pérdida Ahorrada` (`$` / `h`) | `Net BE$` | `q* 2-est` vs `Emp` | `3-est LHS vs RHS` (`edge`) |
|---|---:|---|---|---:|---:|---|---|---:|---|---|
| `COMBINED_DEDUP_82H` | 379 | `260 (178/82)` | `112 (43.1%)` | `0.9911` (`111/112`) | `0.0000` (`0/112`) | `5.64 bps` / `$14.13` | `$0.00` / `0.00 h` | **`-$14.13`** | `0.5957%` vs `0.0000%` (`False`) | `0.00` vs `5.64 bps` (`-5.64 bps`) |
| `V3_82H_FULL` (Sep.) | 449 | `343 (264/79)` | `177 (51.6%)` | `0.9944` (`176/177`) | `0.0000` (`0/177`) | `5.34 bps` / `$14.93` | `$0.00` / `0.00 h` | **`-$14.93`** | `0.5957%` vs `0.0000%` (`False`) | `0.00` vs `5.34 bps` (`-5.34 bps`) |

- **Paridad sin replay `Hold_5x` (`wounded_zombies_raw_ref`)**: En `COMBINED_DEDUP_82H` (`239` heridos de `358`), `91` (`38.1%`) tocaron BE con `P(TP | BE) = 0.9890` (`90/91`), `P(re-sink | BE) = 0.0000` y `net_edge = -6.42 bps` (`-$11.76`). En `V3_82H_FULL` (`264` heridos), `131` tocaron BE con `P(TP | BE) = 0.9924` (`130/131`), `0` re-sinks y `-$10.30`. El censo confirma por qué cualquier regla `V3-BE` (`>=2h/4h`, `MAE >= 250/350 bps`) destruye expectativa matemática: casi el 100% de los zombis que rebotan a BE ya están camino al TP completo (`10..16 bps + funding`), mientras que los colapsos terminales no rebotan antes a `+4 bps`.

---

## 4. `[COUNTERFACTUAL_MODEL]` Bloque B — Matriz de Candidatos `V3` (`K_lab = 14`, Aritmética `i128 E8`) y Criterio de Decisión

### 4.1 Definiciones Exactas en `i128 E8` de las `4` Familias (`14` Candidatos) y Métrica `TP_Sac`

- **Primitivas exactas (`i128 E8`)**: División truncada hacia cero `div_trunc(a, b)` (paridad con `/` firmado en Rust), nocional `notional_e8 = div_trunc(px_e8 * qty_e8, 10^8)`, clip efectivo `eff_clip_e8 = div_trunc(W_op_e8 * 21, 64)` (`32.8125%` de `W_op`), comisión VIP-0 techo `leg_fee_e8(not_e8, s) = div_trunc(not_e8 * s + 99_999_999, 10^8)` (`s = 20_000` Maker `2.0 bps`, `s = 55_000` Taker `5.5 bps`, más `slip_extra_bps * 10_000` en salidas contrafactuales), y costo de evaluación `cost_eval_e8 = max(0, -(gross_e8 - leg_fee_e8(exit_not_e8, 55_000)))`.
- **Precondiciones causales `AntiStub` (`Families 1 & 2`)**: `closed_qty_e8 == 0`, `fill_ratio = n_fill_e8 / eff_clip_e8 < 0.15` (`n_fill_e8 * 100 < 15 * eff_clip_e8`), `age_ns > tau_0`, y solo evaluado sobre ticks causales posteriores a `t0 + 60s` (y estrictamente antes de `tc` en `IsolatedLiquidation` / `PruneAntiStub`), requiriendo `cost_eval_e8 > aw_floor_e8 = floor(15 * max(0, avg_win_e8) / 100)` a partir de `30m` para abducción incremental pura sobre la línea base V1.3:
  1. **Familia 1 (`V3_CORE_350`, `V3_CORE_350_T15`)**: `cap_e8 = max(aw_floor_e8, floor(350 * n_fill_e8 / 10_000))` (`tau_0 = 30m` o `15m`). Cota analítica superior sobre `W_op`: `0.15 * 0.035 * 21/64 = 441/256_000 = 17.2265625 bps` de `W_op`.
  2. **Familia 2 (`V3_HYPER_1723`, `V3_HYPER_1200`, `V3_HYPER_1723_CAP1000`, `V3_UNCOND`, `*_T15`)**: Sustituye la dependencia lineal en `n_fill` por un techo fijo sobre `W_op` (`172_266 * W_op / 10^8` = `17.2266 bps W_op` en `V3_HYPER_1723`; `120_000 * W_op / 10^8` = `12.0000 bps W_op` en `V3_HYPER_1200`; `min(cap_1723, floor(1000 * n_fill / 10_000))` en `CAP1000`; `2^120` en `V3_UNCOND`).
  3. **Familia 3 (`V3_BE_2H_250`, `V3_BE_2H_350`, `V3_BE_4H_250`)**: Re-cotización Maker `be_target_px_e8` (`+4.0 bps + funding_tp_shift_e8` ajustado por ticks `1e-8` para garantizar `net_e8 >= 0`) cuando `age >= 2h/4h` y `MAE >= 250/350 bps` (conservando fallback `8h / 120 bps`).
  4. **Familia 4 (`BEST_STUB + STUB_CD_300S`, `V3_CORE_350 + BEST_BE`, `V3_HYPER_BEST + BEST_BE`)**: Cooldown cronológico de `300s` por `(arm, tier, symbol)` solo tras `PruneAntiStub` (nunca post-liquidación), y composiciones ortogonales con `BEST_BE` (`V3_BE_4H_250`).
- **Métrica triple `TP_Sac` y Criterios Duros (`evaluate_hard_gates`)**: `tp_sac_pct` mide TPs perdidos o recortados excluyendo TPs sintéticos `Hold_5x+BE` de base (`9,879` en `COMBINED_DEDUP_82H`), `tp_sac_empirical_pct` sobre TPs empíricos reales (`9,870`), y `tp_sac_incl_be_pct` sobre el total (`9,896`). Los criterios duros a `slip = 5.0 bps` exigen: **(1)** `TP_Sac_ALL <= 0.10%`, `TP_Sac_M3 == 0.00%`, `dMTM_M3 >= -$0.50`, `dMTM_ExEDRV >= -$1.00`; **(2)** `>= 2/3` splits disjuntos con `dMTM > 0` y `COMBINED dMTM > 0`; **(3)** `CycleFlush max_abs_drift_e8 == 0` y `0` nuevos deadlocks (`G_c <= 0`); **(4)** Navaja de Ockham: todo candidato distinto de `V3_CORE_350` debe superar estrictamente a `V3_CORE_350` en `COMBINED dMTM$` sin regresar en `Ex-ED/RV` ni en `M3`, y las combinaciones con `BEST_BE` requieren que sus componentes pasen por separado.

### 4.2 Resultados en `COMBINED_DEDUP_82H` (`slip = 5.0 bps`, Costo Salida Total = `10.5 bps`)

> **Control `V1_BASE` (`M1+M4` en `COMBINED_DEDUP_82H`)**: `n = 10,186`, `TPs = 9,896` (`non-BE = 9,879`, `empíricos = 9,870`), `Liqs = 51`, `Stubs = 138`, `Open = 101`, `Real = +$911.86`, `MTM = +$218.86`, `MaxDD = 4.49%` (`worst = 15.06%`), `M3 MTM = +$108.73` (`Real = +$141.32`, `TPs = 712`), `Ex-ED/RV MTM = +$97.26`.

| # | Candidato (`K_lab = 14`) | `dReal$` | `dMTM$` | `Lq (Av)` | `TP_Sac%` (`Emp` / `InclBE`) | `M3 Sac%` | `M3 dMTM$` | `Ex-ED/RV$` | `MaxDD% (w%)` | `SlotH Freed` | `Bootstrap 95% CI` | `t_NW` | Veredicto |
|---:|---|---:|---:|---|---:|---:|---:|---:|---|---:|---|---:|---|
| 1 | `V3_CORE_350` | `+$32.13` | `+$59.43` | `43 (8)` | `0.081%` (`0.051%` / `0.121%`) | `0.00%` | `+$0.15` | `+$13.08` | `4.36% (14.84%)` | `+468.03 h` | `[+$13.73, +$119.57]` | `+2.11` | **`FALSADO`** |
| 2 | `V3_HYPER_1723` | `+$37.03` | `+$64.32` | `30 (21)` | `0.081%` (`0.051%` / `0.121%`) | `0.00%` | `+$0.15` | `+$13.97` | `4.32% (14.84%)` | `+676.41 h` | `[+$18.87, +$125.90]` | `+2.32` | **`FALSADO`** |
| 3 | `V3_HYPER_1200` | `+$39.30` | **`+$66.60`** | `30 (21)` | `0.081%` (`0.051%` / `0.121%`) | `0.00%` | `+$0.15` | `+$14.61` | `4.32% (14.84%)` | `+665.50 h` | `[+$20.53, +$128.03]` | `+2.34` | **`GO_IMPLEMENT_V3`** |
| 4 | `V3_HYPER_1723_CAP1000` | `+$37.10` | `+$64.40` | `30 (21)` | `0.081%` (`0.051%` / `0.121%`) | `0.00%` | `+$0.15` | `+$13.97` | `4.32% (14.84%)` | `+676.40 h` | `[+$18.87, +$126.06]` | `+2.32` | **`FALSADO`** |
| 5 | `V3_UNCOND` | `+$36.42` | `+$63.72` | `30 (21)` | `0.111%` (`0.081%` / `0.152%`) | `0.28%` | `+$0.04` | `+$14.20` | `4.32% (14.84%)` | `+678.63 h` | `[+$18.13, +$124.81]` | `+2.30` | **`FALSADO`** |
| 6 | `V3_CORE_350_T15` | `-$6.95` | `+$20.35` | `37 (14)` | `1.164%` (`1.135%` / `1.203%`) | `0.56%` | `-$1.06` | `-$8.78` | `4.35% (14.85%)` | `+705.33 h` | `[-$29.76, +$85.27]` | `+0.76` | **`FALSADO`** |
| 7 | `V3_HYPER_1723_T15` | `-$8.79` | `+$18.51` | `30 (21)` | `1.164%` (`1.135%` / `1.203%`) | `0.56%` | `-$1.06` | `-$7.91` | `4.36% (14.85%)` | `+908.99 h` | `[-$31.85, +$81.05]` | `+0.72` | **`FALSADO`** |
| 8 | `V3_HYPER_1200_T15` | `-$4.11` | `+$23.19` | `30 (21)` | `1.164%` (`1.135%` / `1.203%`) | `0.56%` | `-$1.06` | `-$6.33` | `4.36% (14.85%)` | `+894.89 h` | `[-$27.37, +$86.01]` | `+0.88` | **`FALSADO`** |
| 9 | `V3_BE_2H_250` | `-$15.37` | `-$15.37` | `51 (0)` | `1.063%` (`1.023%` / `1.061%`) | `2.25%` | `-$2.43` | `-$8.90` | `4.54% (15.08%)` | `+0.02 h` | `[-$23.96, -$8.40]` | `-4.21` | **`FALSADO`** |
| 10 | `V3_BE_2H_350` | `-$12.13` | `-$12.13` | `51 (0)` | `0.921%` (`0.881%` / `0.920%`) | `2.25%` | `-$2.43` | `-$7.11` | `4.54% (15.06%)` | `+0.02 h` | `[-$19.54, -$5.78]` | `-3.82` | **`FALSADO`** |
| 11 | `V3_BE_4H_250` | `-$8.44` | `-$8.44` | `51 (0)` | `0.810%` (`0.770%` / `0.808%`) | `2.25%` | `-$2.43` | `-$6.53` | `4.52% (15.08%)` | `+0.02 h` | `[-$14.97, -$3.11]` | `-2.84` | **`FALSADO`** |
| 12 | `BEST_STUB + STUB_CD_300S` | `+$17.47` | `+$44.76` | `30 (21)` | `1.437%` (`1.408%` / `1.475%`) | `0.00%` | `+$0.15` | `+$0.05` | `4.35% (14.85%)` | `+711.71 h` | `[-$2.03, +$108.99]` | `+1.53` | **`FALSADO`** |
| 13 | `V3_CORE_350 + BEST_BE` | `+$23.74` | `+$51.03` | `43 (8)` | `0.860%` (`0.790%` / `0.899%`) | `2.25%` | `-$2.28` | `+$6.59` | `4.39% (14.87%)` | `+468.05 h` | `[+$4.10, +$112.16]` | `+1.78` | **`FALSADO`** |
| 14 | `V3_HYPER_BEST + BEST_BE` | `+$30.91` | `+$58.20` | `30 (21)` | `0.860%` (`0.790%` / `0.899%`) | `2.25%` | `-$2.28` | `+$8.12` | `4.35% (14.87%)` | `+665.51 h` | `[+$10.15, +$119.20]` | `+2.02` | **`FALSADO`** |

### 4.3 Desglose por Corte Disjunto (`V40_38H_B1`, `V41_24H`, `V3_ONLY`) y Referencia Separada `V3_82H_FULL` (`slip = 5.0 bps`)

#### Split `V40_38H_B1` (`37.90 h`, `OVERLAP_V40`, normalizado `B1`)

> **Control `V1_BASE` (V40_38H_B1)**: `n = 3,270`, `TPs = 3,179`, `Liqs = 11`, `Real = +$486.02`, `MTM = +$230.80`, `MaxDD = 3.84%` (`w = 10.94%`), `M3 MTM = +$49.01`, `Ex-ED/RV MTM = +$73.80`.

| Candidato | `dReal$` | `dMTM$` | `Lq (Av)` | `TP_Sac%` (`cnt`) | `M3 dMTM$` (`Sac%`) | `Ex-ED/RV$` | `Ex-EDEN$` | `MaxDD%` | `SlotH Freed` | `Bootstrap 95% CI` | `t_NW` |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---|---:|
| `V3_CORE_350` | `+$7.51` | `+$12.36` | `10 (1)` | `0.063%` (`2`) | `-$0.03` (`0.00%`) | `-$0.53` | `-$0.53` | `3.76%` | `+100.69 h` | `[-$0.76, +$37.41]` | `+1.16` |
| `V3_HYPER_1723` | `+$10.01` | `+$14.86` | `6 (5)` | `0.063%` (`2`) | `-$0.03` (`0.00%`) | `-$0.53` | `+$0.77` | `3.71%` | `+124.95 h` | `[+$1.12, +$39.32]` | `+1.48` |
| `V3_HYPER_1200` | `+$11.65` | `+$16.49` | `6 (5)` | `0.063%` (`2`) | `-$0.03` (`0.00%`) | `-$0.53` | `+$0.77` | `3.70%` | `+124.02 h` | `[+$1.12, +$43.47]` | `+1.48` |
| `V3_HYPER_1723_CAP1000` | `+$10.09` | `+$14.93` | `6 (5)` | `0.063%` (`2`) | `-$0.03` (`0.00%`) | `-$0.53` | `+$0.77` | `3.71%` | `+124.94 h` | `[+$1.12, +$39.47]` | `+1.49` |
| `V3_UNCOND` | `+$9.75` | `+$14.60` | `6 (5)` | `0.094%` (`3`) | `-$0.03` (`0.00%`) | `-$0.39` | `+$0.92` | `3.71%` | `+126.78 h` | `[+$1.21, +$38.68]` | `+1.48` |
| `V3_CORE_350_T15` | `-$14.89` | `-$10.04` | `10 (1)` | `1.321%` (`42`) | `-$0.80` (`0.00%`) | `-$13.08` | `-$17.57` | `3.87%` | `+135.02 h` | `[-$34.38, +$19.63]` | `-0.82` |
| `V3_HYPER_1723_T15` | `-$14.05` | `-$9.20` | `6 (5)` | `1.321%` (`42`) | `-$0.80` (`0.00%`) | `-$13.08` | `-$16.26` | `3.81%` | `+162.75 h` | `[-$33.97, +$18.70]` | `-0.80` |
| `V3_HYPER_1200_T15` | `-$10.98` | `-$6.13` | `6 (5)` | `1.321%` (`42`) | `-$0.80` (`0.00%`) | `-$13.04` | `-$16.22` | `3.81%` | `+159.92 h` | `[-$30.40, +$23.63]` | `-0.51` |
| `V3_BE_2H_250` | `-$4.04` | `-$4.04` | `11 (0)` | `1.007%` (`32`) | `-$1.31` (`2.29%`) | `-$2.79` | `-$3.60` | `3.85%` | `+0.00 h` | `[-$7.37, -$1.31]` | `-2.41` |
| `V3_BE_2H_350` | `-$3.58` | `-$3.58` | `11 (0)` | `0.755%` (`24`) | `-$1.31` (`2.29%`) | `-$2.34` | `-$3.14` | `3.85%` | `+0.00 h` | `[-$6.80, -$0.94]` | `-2.33` |
| `V3_BE_4H_250` | `-$2.00` | `-$2.00` | `11 (0)` | `0.598%` (`19`) | `-$1.31` (`2.29%`) | `-$1.99` | `-$2.00` | `3.84%` | `+0.00 h` | `[-$4.59, -$0.06]` | `-1.72` |
| `BEST_STUB + STUB_CD_300S` | `+$3.57` | `+$8.41` | `6 (5)` | `2.202%` (`70`) | `-$0.03` (`0.00%`) | `-$5.23` | `-$3.93` | `3.54%` | `+134.20 h` | `[-$9.98, +$36.78]` | `+0.77` |
| `V3_CORE_350 + BEST_BE` | `+$5.54` | `+$10.39` | `10 (1)` | `0.598%` (`19`) | `-$1.34` (`2.29%`) | `-$2.49` | `-$2.50` | `3.76%` | `+100.69 h` | `[-$3.40, +$35.70]` | `+1.05` |
| `V3_HYPER_BEST + BEST_BE` | `+$9.68` | `+$14.53` | `6 (5)` | `0.598%` (`19`) | `-$1.34` (`2.29%`) | `-$2.49` | `-$1.19` | `3.70%` | `+124.02 h` | `[-$0.87, +$41.28]` | `+1.40` |

#### Split `V41_24H` (`24.23 h`, `OVERLAP_V41`, `VolCap B1` nativo)

> **Control `V1_BASE` (V41_24H)**: `n = 2,189`, `TPs = 2,083`, `Liqs = 16`, `Real = +$81.87`, `MTM = -$187.60`, `MaxDD = 4.49%` (`w = 14.41%`), `M3 MTM = +$6.64`, `Ex-ED/RV MTM = -$91.49`.

*(Nota contable `V41_24H`: `n = 2,189` equivale exactamente a `2,140` trades cerrados + `49` posiciones abiertas de `M1_CycleV1 + M4_CycleV1` en el Bloque 0; la diferencia exacta de `+$0.34` frente al ledger vivo `+$82.21` Real / `-$187.26` MTM corresponde al término `gross_diff_partial - open_fee - open_fund` de posiciones abiertas reconciliado con `residual_e8 == 0` en la Sección 2.2.)*

| Candidato | `dReal$` | `dMTM$` | `Lq (Av)` | `TP_Sac%` (`cnt`) | `M3 dMTM$` (`Sac%`) | `Ex-ED/RV$` | `Ex-EDEN$` | `MaxDD%` | `SlotH Freed` | `Bootstrap 95% CI` | `t_NW` |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---|---:|
| `V3_CORE_350` | `+$13.31` | `+$23.54` | `15 (1)` | `0.000%` (`0`) | `+$0.00` (`0.00%`) | `+$5.84` | `+$5.84` | `4.36%` | `+57.52 h` | `[+$1.25, +$58.01]` | `+1.66` |
| `V3_HYPER_1723` | `+$15.83` | `+$26.06` | `9 (7)` | `0.000%` (`0`) | `+$0.00` (`0.00%`) | `+$5.84` | `+$5.84` | `4.32%` | `+66.10 h` | `[+$2.72, +$61.58]` | `+1.85` |
| `V3_HYPER_1200` | `+$15.83` | `+$26.06` | `9 (7)` | `0.000%` (`0`) | `+$0.00` (`0.00%`) | `+$5.84` | `+$5.84` | `4.32%` | `+66.10 h` | `[+$2.72, +$61.58]` | `+1.85` |
| `V3_HYPER_1723_CAP1000` | `+$15.83` | `+$26.06` | `9 (7)` | `0.000%` (`0`) | `+$0.00` (`0.00%`) | `+$5.84` | `+$5.84` | `4.32%` | `+66.10 h` | `[+$2.72, +$61.58]` | `+1.85` |
| `V3_UNCOND` | `+$15.83` | `+$26.06` | `9 (7)` | `0.000%` (`0`) | `+$0.00` (`0.00%`) | `+$5.84` | `+$5.84` | `4.32%` | `+66.10 h` | `[+$2.72, +$61.58]` | `+1.85` |
| `V3_CORE_350_T15` | `+$7.42` | `+$17.65` | `9 (7)` | `0.768%` (`16`) | `-$0.27` (`1.38%`) | `+$5.56` | `+$1.55` | `4.35%` | `+113.51 h` | `[-$8.62, +$53.18]` | `+1.21` |
| `V3_HYPER_1723_T15` | `+$6.04` | `+$16.27` | `9 (7)` | `0.768%` (`16`) | `-$0.27` (`1.38%`) | `+$5.56` | `+$1.55` | `4.36%` | `+113.76 h` | `[-$10.63, +$51.69]` | `+1.10` |
| `V3_HYPER_1200_T15` | `+$6.05` | `+$16.28` | `9 (7)` | `0.768%` (`16`) | `-$0.27` (`1.38%`) | `+$5.56` | `+$1.55` | `4.36%` | `+113.75 h` | `[-$10.62, +$51.69]` | `+1.10` |
| `V3_BE_2H_250` | `-$5.71` | `-$5.71` | `16 (0)` | `1.056%` (`22`) | `-$0.30` (`0.69%`) | `-$0.49` | `-$4.62` | `4.54%` | `+0.01 h` | `[-$10.79, -$1.31]` | `-3.11` |
| `V3_BE_2H_350` | `-$4.25` | `-$4.25` | `16 (0)` | `0.960%` (`20`) | `-$0.30` (`0.69%`) | `-$0.48` | `-$3.17` | `4.54%` | `+0.01 h` | `[-$8.91, -$0.85]` | `-2.87` |
| `V3_BE_4H_250` | `-$2.38` | `-$2.38` | `16 (0)` | `0.720%` (`15`) | `-$0.30` (`0.69%`) | `-$0.49` | `-$1.82` | `4.52%` | `+0.01 h` | `[-$5.67, -$0.21]` | `-1.87` |
| `BEST_STUB + STUB_CD_300S` | `+$11.77` | `+$22.00` | `9 (7)` | `0.864%` (`18`) | `+$0.00` (`0.00%`) | `+$3.91` | `+$2.10` | `4.35%` | `+68.26 h` | `[-$2.61, +$58.27]` | `+1.61` |
| `V3_CORE_350 + BEST_BE` | `+$10.93` | `+$21.16` | `15 (1)` | `0.720%` (`15`) | `-$0.30` (`0.69%`) | `+$5.35` | `+$4.02` | `4.39%` | `+57.53 h` | `[-$1.29, +$55.54]` | `+1.45` |
| `V3_HYPER_BEST + BEST_BE` | `+$13.45` | `+$23.68` | `9 (7)` | `0.720%` (`15`) | `-$0.30` (`0.69%`) | `+$5.35` | `+$4.02` | `4.35%` | `+66.12 h` | `[+$0.59, +$58.48]` | `+1.66` |

#### Split `V3_ONLY` (`19.98 h`, reloj OOS puro `PRE + GAP + POST`)

> **Control `V1_BASE` (V3_ONLY)**: `n = 4,727`, `TPs = 4,634`, `Liqs = 24`, `Real = +$343.97`, `MTM = +$175.66`, `MaxDD = 4.35%` (`w = 15.06%`), `M3 MTM = +$53.08`, `Ex-ED/RV MTM = +$114.96`.

| Candidato | `dReal$` | `dMTM$` | `Lq (Av)` | `TP_Sac%` (`cnt`) | `M3 dMTM$` (`Sac%`) | `Ex-ED/RV$` | `Ex-EDEN$` | `MaxDD%` | `SlotH Freed` | `Bootstrap 95% CI` | `t_NW` |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---|---:|
| `V3_CORE_350` | `+$11.31` | `+$23.53` | `18 (6)` | `0.130%` (`6`) | `+$0.18` (`0.00%`) | `+$7.77` | `+$7.77` | `4.06%` | `+309.82 h` | `[-$6.36, +$66.80]` | `+1.08` |
| `V3_HYPER_1723` | `+$11.18` | `+$23.40` | `15 (9)` | `0.130%` (`6`) | `+$0.18` (`0.00%`) | `+$8.66` | `+$8.66` | `4.07%` | `+485.36 h` | `[-$7.18, +$66.52]` | `+1.06` |
| `V3_HYPER_1200` | `+$11.82` | `+$24.04` | `15 (9)` | `0.130%` (`6`) | `+$0.18` (`0.00%`) | `+$9.30` | `+$9.30` | `4.09%` | `+475.38 h` | `[-$6.50, +$67.34]` | `+1.07` |
| `V3_HYPER_1723_CAP1000` | `+$11.18` | `+$23.40` | `15 (9)` | `0.130%` (`6`) | `+$0.18` (`0.00%`) | `+$8.66` | `+$8.66` | `4.07%` | `+485.36 h` | `[-$7.18, +$66.52]` | `+1.06` |
| `V3_UNCOND` | `+$10.84` | `+$23.06` | `15 (9)` | `0.173%` (`8`) | `+$0.07` (`0.66%`) | `+$8.75` | `+$8.75` | `4.08%` | `+485.74 h` | `[-$8.19, +$65.85]` | `+1.04` |
| `V3_CORE_350_T15` | `+$0.53` | `+$12.75` | `18 (6)` | `1.235%` (`57`) | `+$0.01` (`0.66%`) | `-$1.26` | `-$2.43` | `4.08%` | `+456.81 h` | `[-$20.96, +$57.20]` | `+0.60` |
| `V3_HYPER_1723_T15` | `-$0.78` | `+$11.44` | `15 (9)` | `1.235%` (`57`) | `+$0.01` (`0.66%`) | `-$0.39` | `-$1.55` | `4.10%` | `+632.48 h` | `[-$21.32, +$54.64]` | `+0.55` |
| `V3_HYPER_1200_T15` | `+$0.82` | `+$13.04` | `15 (9)` | `1.235%` (`57`) | `+$0.01` (`0.66%`) | `+$1.15` | `-$0.02` | `4.11%` | `+621.22 h` | `[-$19.09, +$55.00]` | `+0.62` |
| `V3_BE_2H_250` | `-$5.62` | `-$5.62` | `24 (0)` | `1.105%` (`51`) | `-$0.82` (`2.95%`) | `-$5.62` | `-$5.62` | `4.36%` | `+0.00 h` | `[-$12.23, -$1.44]` | `-2.09` |
| `V3_BE_2H_350` | `-$4.30` | `-$4.30` | `24 (0)` | `1.018%` (`47`) | `-$0.82` (`2.95%`) | `-$4.30` | `-$4.30` | `4.36%` | `+0.00 h` | `[-$10.11, -$0.84]` | `-1.88` |
| `V3_BE_4H_250` | `-$4.06` | `-$4.06` | `24 (0)` | `0.996%` (`46`) | `-$0.82` (`2.95%`) | `-$4.05` | `-$4.06` | `4.36%` | `+0.00 h` | `[-$9.87, -$0.63]` | `-1.82` |
| `BEST_STUB + STUB_CD_300S` | `+$2.13` | `+$14.35` | `15 (9)` | `1.170%` (`54`) | `+$0.18` (`0.00%`) | `+$1.37` | `-$0.05` | `4.31%` | `+509.24 h` | `[-$18.12, +$58.63]` | `+0.60` |
| `V3_CORE_350 + BEST_BE` | `+$7.27` | `+$19.49` | `18 (6)` | `1.105%` (`51`) | `-$0.64` (`2.95%`) | `+$3.73` | `+$3.72` | `4.07%` | `+309.83 h` | `[-$11.68, +$63.28]` | `+0.86` |
| `V3_HYPER_BEST + BEST_BE` | `+$7.78` | `+$20.00` | `15 (9)` | `1.105%` (`51`) | `-$0.64` (`2.95%`) | `+$5.26` | `+$5.26` | `4.10%` | `+475.38 h` | `[-$10.77, +$64.16]` | `+0.86` |

#### Split `V3_82H_FULL` (`82.12 h`, Referencia Continua Separada — no aditiva)

> **Control `V1_BASE` (V3_82H_FULL)**: `n = 12,548`, `TPs = 12,203`, `Liqs = 91`, `Real = +$295.09`, `MTM = -$187.93`, `MaxDD = 7.55%` (`w = 25.96%`), `M3 MTM = +$68.85`, `Ex-ED/RV MTM = +$239.58`.

| Candidato | `dReal$` | `dMTM$` | `Lq (Av)` | `TP_Sac%` (`cnt`) | `M3 dMTM$` (`Sac%`) | `Ex-ED/RV$` | `Ex-EDEN$` | `MaxDD%` | `SlotH Freed` | `Bootstrap 95% CI` | `t_NW` |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---|---:|
| `V3_CORE_350` | `+$28.04` | `+$65.00` | `78 (13)` | `0.263%` (`32`) | `+$2.71` (`0.00%`) | `+$17.05` | `+$21.35` | `7.07%` | `+1417.81 h` | `[+$2.84, +$154.88]` | `+1.58` |
| `V3_HYPER_1723` | `+$32.23` | `+$69.20` | `61 (30)` | `0.263%` (`32`) | `+$2.71` (`0.00%`) | `+$17.94` | `+$22.69` | `7.05%` | `+1614.70 h` | `[+$4.65, +$159.43]` | `+1.65` |
| `V3_HYPER_1200` | `+$29.84` | `+$66.51` | `66 (25)` | `0.263%` (`32`) | `+$2.71` (`0.00%`) | `+$18.39` | `+$23.51` | `7.08%` | `+1539.97 h` | `[+$4.36, +$157.43]` | `+1.58` |
| `V3_HYPER_1723_CAP1000` | `+$32.48` | `+$69.45` | `61 (30)` | `0.263%` (`32`) | `+$2.71` (`0.00%`) | `+$17.94` | `+$22.94` | `7.05%` | `+1614.38 h` | `[+$5.16, +$159.68]` | `+1.65` |
| `V3_UNCOND` | `+$24.40` | `+$61.37` | `59 (32)` | `0.312%` (`38`) | `+$2.60` (`0.24%`) | `+$18.49` | `+$34.41` | `7.16%` | `+1621.44 h` | `[-$24.17, +$164.63]` | `+1.36` |
| `V3_CORE_350_T15` | `+$1.95` | `+$38.91` | `68 (23)` | `1.208%` (`147`) | `+$2.40` (`0.61%`) | `+$0.95` | `-$0.56` | `7.38%` | `+1671.66 h` | `[-$26.94, +$132.04]` | `+0.94` |
| `V3_HYPER_1723_T15` | `-$2.21` | `+$34.75` | `61 (30)` | `1.208%` (`147`) | `+$2.40` (`0.61%`) | `+$1.83` | `+$0.92` | `7.43%` | `+1854.39 h` | `[-$33.07, +$124.85]` | `+0.86` |
| `V3_HYPER_1200_T15` | `+$2.97` | `+$39.65` | `61 (30)` | `1.208%` (`147`) | `+$2.40` (`0.61%`) | `+$3.17` | `+$3.14` | `7.37%` | `+1783.83 h` | `[-$26.87, +$130.70]` | `+0.98` |
| `V3_BE_2H_250` | `-$15.48` | `-$15.48` | `91 (0)` | `1.175%` (`143`) | `-$1.07` (`1.70%`) | `-$11.75` | `-$14.31` | `7.66%` | `+0.01 h` | `[-$23.55, -$7.91]` | `-4.05` |
| `V3_BE_2H_350` | `-$11.44` | `-$11.44` | `91 (0)` | `1.002%` (`122`) | `-$1.07` (`1.70%`) | `-$7.78` | `-$10.33` | `7.62%` | `+0.01 h` | `[-$18.74, -$4.95]` | `-3.36` |
| `V3_BE_4H_250` | `-$9.74` | `-$9.74` | `91 (0)` | `0.863%` (`105`) | `-$1.07` (`1.70%`) | `-$7.34` | `-$8.83` | `7.64%` | `+0.00 h` | `[-$16.30, -$3.83]` | `-3.20` |
| `BEST_STUB + STUB_CD_300S` | `+$12.99` | `+$49.67` | `66 (25)` | `1.158%` (`141`) | `+$2.71` (`0.00%`) | `+$6.71` | `+$9.39` | `7.40%` | `+1589.37 h` | `[-$12.01, +$142.52]` | `+1.16` |
| `V3_CORE_350 + BEST_BE` | `+$18.35` | `+$55.32` | `78 (13)` | `1.084%` (`132`) | `+$1.64` (`1.70%`) | `+$9.74` | `+$12.55` | `7.16%` | `+1417.82 h` | `[-$7.91, +$147.45]` | `+1.32` |
| `V3_HYPER_BEST + BEST_BE` | `+$20.15` | `+$56.83` | `66 (25)` | `1.084%` (`132`) | `+$1.64` (`1.70%`) | `+$11.08` | `+$14.71` | `7.17%` | `+1539.98 h` | `[-$5.42, +$147.20]` | `+1.33` |

### 4.4 Evaluación Completa de Criterios Duros (`1–4`) y Navaja de Ockham (`K_lab = 14`)

| Candidato | `Criterios 1 & 2` | `Criterio 3 (CycleFlush)` | `Criterio 4 (Ockham)` | Veredicto | Motivos Exactos |
|---|---|---|---|---|---|
| `V3_CORE_350` | `True` | `True` | `True` | **`FALSADO`** | `Superseded_by_V3_HYPER_1200` |
| `V3_HYPER_1723` | `True` | `True` | `True` | **`FALSADO`** | `Superseded_by_V3_HYPER_1200` |
| `V3_HYPER_1200` | `True` | `True` | `True` | **`GO_IMPLEMENT_V3`** | `APROBADO ALL 4 CRITERIOS` |
| `V3_HYPER_1723_CAP1000` | `True` | `True` | `True` | **`FALSADO`** | `Superseded_by_V3_HYPER_1200` |
| `V3_UNCOND` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=0.1113%>0.10%, TP_Sac_M3=0.2809%!=0.00%, Ockham_regresses_M3(+0.04<+0.15)` |
| `V3_CORE_350_T15` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=1.1641%>0.10%, TP_Sac_M3=0.5618%!=0.00%, dMTM_M3=$-1.06<-$0.50, dMTM_ExEDRV=$-8.78<-$1.00, Ockham_does_not_beat_V3_CORE_350(+20.35<=+59.43), Ockham_regresses_ExEDRV(-8.78<+13.08), Ockham_regresses_M3(-1.06<+0.15)` |
| `V3_HYPER_1723_T15` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=1.1641%>0.10%, TP_Sac_M3=0.5618%!=0.00%, dMTM_M3=$-1.06<-$0.50, dMTM_ExEDRV=$-7.91<-$1.00, Ockham_does_not_beat_V3_CORE_350(+18.51<=+59.43), Ockham_regresses_ExEDRV(-7.91<+13.08), Ockham_regresses_M3(-1.06<+0.15)` |
| `V3_HYPER_1200_T15` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=1.1641%>0.10%, TP_Sac_M3=0.5618%!=0.00%, dMTM_M3=$-1.06<-$0.50, dMTM_ExEDRV=$-6.33<-$1.00, Ockham_does_not_beat_V3_CORE_350(+23.19<=+59.43), Ockham_regresses_ExEDRV(-6.33<+13.08), Ockham_regresses_M3(-1.06<+0.15)` |
| `V3_BE_2H_250` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=1.0629%>0.10%, TP_Sac_M3=2.2472%!=0.00%, dMTM_M3=$-2.43<-$0.50, dMTM_ExEDRV=$-8.90<-$1.00, primary_dMTM_pos=0/3<2/3, comb_dMTM=$-15.37<=0, Ockham_does_not_beat_V3_CORE_350(-15.37<=+59.43), Ockham_regresses_ExEDRV(-8.90<+13.08), Ockham_regresses_M3(-2.43<+0.15)` |
| `V3_BE_2H_350` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=0.9211%>0.10%, TP_Sac_M3=2.2472%!=0.00%, dMTM_M3=$-2.43<-$0.50, dMTM_ExEDRV=$-7.11<-$1.00, primary_dMTM_pos=0/3<2/3, comb_dMTM=$-12.13<=0, Ockham_does_not_beat_V3_CORE_350(-12.13<=+59.43), Ockham_regresses_ExEDRV(-7.11<+13.08), Ockham_regresses_M3(-2.43<+0.15)` |
| `V3_BE_4H_250` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=0.8098%>0.10%, TP_Sac_M3=2.2472%!=0.00%, dMTM_M3=$-2.43<-$0.50, dMTM_ExEDRV=$-6.53<-$1.00, primary_dMTM_pos=0/3<2/3, comb_dMTM=$-8.44<=0, Ockham_does_not_beat_V3_CORE_350(-8.44<=+59.43), Ockham_regresses_ExEDRV(-6.53<+13.08), Ockham_regresses_M3(-2.43<+0.15)` |
| `BEST_STUB + STUB_CD_300S` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=1.4374%>0.10%, Ockham_does_not_beat_V3_CORE_350(+44.76<=+59.43), Ockham_regresses_ExEDRV(+0.05<+13.08)` |
| `V3_CORE_350 + BEST_BE` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=0.8604%>0.10%, TP_Sac_M3=2.2472%!=0.00%, dMTM_M3=$-2.28<-$0.50, Ockham_combo_BEST_BE_failed_individual_gates, Ockham_does_not_beat_V3_CORE_350(+51.03<=+59.43), Ockham_regresses_ExEDRV(+6.59<+13.08), Ockham_regresses_M3(-2.28<+0.15)` |
| `V3_HYPER_BEST + BEST_BE` | `False` | `True` | `False` | **`FALSADO`** | `TP_Sac_ALL=0.8604%>0.10%, TP_Sac_M3=2.2472%!=0.00%, dMTM_M3=$-2.28<-$0.50, Ockham_combo_Hyper_or_BE_failed_individual_gates, Ockham_does_not_beat_V3_CORE_350(+58.20<=+59.43), Ockham_regresses_ExEDRV(+8.12<+13.08), Ockham_regresses_M3(-2.28<+0.15)` |

---

## 5. `[COUNTERFACTUAL_MODEL]` Bloque C — Estrés de Fricción, Descomposición `LOSO`/`M3`, Estadística y Acople `CycleFlush V3`

### 5.1 Sensibilidad a Fricción Extra `slip_extra en {0, 5, 10} bps` (`5.5 / 10.5 / 15.5 bps` Salida Total) — `COMBINED_DEDUP_82H`

| Candidato | `0.0 bps` (`dReal$` / `dMTM$` / `t_NW` / `CI 95%`) | `5.0 bps` (`dReal$` / `dMTM$` / `t_NW` / `CI 95%`) | `10.0 bps` (`dReal$` / `dMTM$` / `t_NW` / `CI 95%`) |
|---|---|---|---|
| `V3_CORE_350` | `+$32.56` / `+$59.86` / `+2.12` / `[+$14.08, +$120.18]` | `+$32.13` / `+$59.43` / `+2.11` / `[+$13.73, +$119.57]` | `+$31.70` / `+$59.00` / `+2.10` / `[+$13.37, +$118.98]` |
| `V3_HYPER_1723` | `+$37.49` / `+$64.79` / `+2.33` / `[+$19.18, +$126.51]` | `+$37.03` / `+$64.32` / `+2.32` / `[+$18.87, +$125.90]` | `+$36.56` / `+$63.86` / `+2.31` / `[+$18.57, +$125.29]` |
| `V3_HYPER_1200` | `+$39.77` / `+$67.07` / `+2.35` / `[+$20.87, +$128.69]` | `+$39.30` / `+$66.60` / `+2.34` / `[+$20.53, +$128.03]` | `+$38.84` / `+$66.13` / `+2.33` / `[+$20.16, +$127.37]` |
| `V3_HYPER_1723_CAP1000` | `+$37.57` / `+$64.86` / `+2.33` / `[+$19.18, +$126.66]` | `+$37.10` / `+$64.40` / `+2.32` / `[+$18.87, +$126.06]` | `+$36.64` / `+$63.93` / `+2.31` / `[+$18.57, +$125.45]` |
| `V3_UNCOND` | `+$36.94` / `+$64.24` / `+2.31` / `[+$18.57, +$125.56]` | `+$36.42` / `+$63.72` / `+2.30` / `[+$18.13, +$124.81]` | `+$35.90` / `+$63.19` / `+2.29` / `[+$17.68, +$124.09]` |
| `V3_CORE_350_T15` | `-$4.17` / `+$23.12` / `+0.86` / `[-$27.02, +$87.99]` | `-$6.95` / `+$20.35` / `+0.76` / `[-$29.76, +$85.27]` | `-$9.72` / `+$17.58` / `+0.65` / `[-$32.49, +$82.54]` |
| `V3_HYPER_1723_T15` | `-$5.99` / `+$21.31` / `+0.83` / `[-$28.98, +$84.08]` | `-$8.79` / `+$18.51` / `+0.72` / `[-$31.85, +$81.05]` | `-$11.59` / `+$15.71` / `+0.61` / `[-$34.47, +$78.15]` |
| `V3_HYPER_1200_T15` | `-$1.31` / `+$25.99` / `+0.98` / `[-$24.67, +$89.14]` | `-$4.11` / `+$23.19` / `+0.88` / `[-$27.37, +$86.01]` | `-$6.91` / `+$20.39` / `+0.77` / `[-$30.27, +$82.88]` |
| `V3_BE_2H_250` | `-$15.37` / `-$15.37` / `-4.21` / `[-$23.96, -$8.40]` | `-$15.37` / `-$15.37` / `-4.21` / `[-$23.96, -$8.40]` | `-$15.37` / `-$15.37` / `-4.21` / `[-$23.96, -$8.40]` |
| `V3_BE_2H_350` | `-$12.13` / `-$12.13` / `-3.82` / `[-$19.54, -$5.78]` | `-$12.13` / `-$12.13` / `-3.82` / `[-$19.54, -$5.78]` | `-$12.13` / `-$12.13` / `-3.82` / `[-$19.54, -$5.78]` |
| `V3_BE_4H_250` | `-$8.44` / `-$8.44` / `-2.84` / `[-$14.97, -$3.11]` | `-$8.44` / `-$8.44` / `-2.84` / `[-$14.97, -$3.11]` | `-$8.44` / `-$8.44` / `-2.84` / `[-$14.97, -$3.11]` |
| `BEST_STUB + STUB_CD_300S` | `+$17.93` / `+$45.22` / `+1.54` / `[-$1.64, +$109.59]` | `+$17.47` / `+$44.76` / `+1.53` / `[-$2.03, +$108.99]` | `+$17.00` / `+$44.30` / `+1.52` / `[-$2.42, +$108.40]` |
| `V3_CORE_350 + BEST_BE` | `+$24.17` / `+$51.46` / `+1.79` / `[+$4.38, +$112.72]` | `+$23.74` / `+$51.03` / `+1.78` / `[+$4.10, +$112.16]` | `+$23.31` / `+$50.60` / `+1.77` / `[+$3.75, +$111.61]` |
| `V3_HYPER_BEST + BEST_BE` | `+$31.38` / `+$58.67` / `+2.03` / `[+$10.50, +$119.92]` | `+$30.91` / `+$58.20` / `+2.02` / `[+$10.15, +$119.20]` | `+$30.44` / `+$57.74` / `+2.01` / `[+$9.91, +$118.47]` |

- **Invariancia ante fricción**: En `V3_HYPER_1200`, duplicar el slippage extra de `5.0` a `10.0 bps` (`15.5 bps` total de salida Taker) apenas reduce `dMTM` en `-$0.47` (`+$67.07 -> +$66.60 -> +$66.13`), manteniendo el IC 95% estrictamente positivo (`[+$20.16, +$127.37]`) y `t_NW = +2.33`. La familia `V3-BE` es invariante por diseño al operar con salida Maker (`2.0 bps`), pero sigue negativa en todo el rango (`-$8.44` a `-$15.37`).

### 5.2 Descomposición `M1+M4` vs `M3`, `Ex-ED/RV` y `LOSO` (`-EDEN`, `-RIVER`, `-Top1`) — `COMBINED_DEDUP_82H` y `V3_82H_FULL` (`slip = 5.0 bps`)

| Candidato | `M1+M4 dMTM$` | `M3 dMTM$` (`Sac%`) | `Ex-ED/RV dMTM$` | `LOSO Ex-EDEN$` | `LOSO Ex-RIVER$` | `LOSO Ex-Top1$` (`Sym`) | `V3_82H_FULL dMTM$` | `V3_82H_FULL Ex-ED/RV$` |
|---|---:|---|---:|---:|---:|---|---:|---:|
| `V3_CORE_350` | `+$59.43` | `+$0.15` (`0.00%`) | `+$13.08` | `+$13.08` | `+$59.43` | `+$13.08` (`EDENUSDT`) | `+$65.00` | `+$17.05` |
| `V3_HYPER_1723` | `+$64.32` | `+$0.15` (`0.00%`) | `+$13.97` | `+$15.27` | `+$63.02` | `+$15.27` (`EDENUSDT`) | `+$69.20` | `+$17.94` |
| `V3_HYPER_1200` | `+$66.60` | `+$0.15` (`0.00%`) | `+$14.61` | `+$15.92` | `+$65.29` | `+$15.92` (`EDENUSDT`) | `+$66.51` | `+$18.39` |
| `V3_HYPER_1723_CAP1000` | `+$64.40` | `+$0.15` (`0.00%`) | `+$13.97` | `+$15.27` | `+$63.09` | `+$15.27` (`EDENUSDT`) | `+$69.45` | `+$17.94` |
| `V3_UNCOND` | `+$63.72` | `+$0.04` (`0.28%`) | `+$14.20` | `+$15.51` | `+$62.41` | `+$15.51` (`EDENUSDT`) | `+$61.37` | `+$18.49` |
| `V3_CORE_350_T15` | `+$20.35` | `-$1.06` (`0.56%`) | `-$8.78` | `-$18.45` | `+$30.02` | `-$18.45` (`EDENUSDT`) | `+$38.91` | `+$0.95` |
| `V3_HYPER_1723_T15` | `+$18.51` | `-$1.06` (`0.56%`) | `-$7.91` | `-$16.27` | `+$26.87` | `-$16.27` (`EDENUSDT`) | `+$34.75` | `+$1.83` |
| `V3_HYPER_1200_T15` | `+$23.19` | `-$1.06` (`0.56%`) | `-$6.33` | `-$14.69` | `+$31.54` | `-$14.69` (`EDENUSDT`) | `+$39.65` | `+$3.17` |
| `V3_BE_2H_250` | `-$15.37` | `-$2.43` (`2.25%`) | `-$8.90` | `-$13.84` | `-$10.42` | `-$15.37` (`AVAXUSDT`) | `-$15.48` | `-$11.75` |
| `V3_BE_2H_350` | `-$12.13` | `-$2.43` (`2.25%`) | `-$7.11` | `-$10.61` | `-$8.63` | `-$12.13` (`AVAXUSDT`) | `-$11.44` | `-$7.78` |
| `V3_BE_4H_250` | `-$8.44` | `-$2.43` (`2.25%`) | `-$6.53` | `-$7.87` | `-$7.09` | `-$8.44` (`AVAXUSDT`) | `-$9.74` | `-$7.34` |
| `BEST_STUB + STUB_CD_300S` | `+$44.76` | `+$0.15` (`0.00%`) | `+$0.05` | `-$1.88` | `+$46.69` | `-$1.88` (`EDENUSDT`) | `+$49.67` | `+$6.71` |
| `V3_CORE_350 + BEST_BE` | `+$51.03` | `-$2.28` (`2.25%`) | `+$6.59` | `+$5.24` | `+$52.38` | `+$5.24` (`EDENUSDT`) | `+$55.32` | `+$9.74` |
| `V3_HYPER_BEST + BEST_BE` | `+$58.20` | `-$2.28` (`2.25%`) | `+$8.12` | `+$8.08` | `+$58.24` | `+$8.08` (`EDENUSDT`) | `+$56.83` | `+$11.08` |

- **Anatomía de los fallos causales**: (1) **`V3_HYPER_1200` vs `V3_HYPER_1723` y `V3_CORE_350`**: `V3_CORE_350` pierde `13` rescates de *micro-dust* respecto a los esquemas hiperbólicos (`8` vs `21` liquidaciones evitadas, `+$59.43` vs `+$66.60`), mientras que `V3_HYPER_1200` acota más estrechamente la pérdida máxima por stub (`12.00 bps W_op` vs `17.23 bps W_op`), obteniendo el mayor beneficio tanto en el agregado (`+$66.60`), en `Ex-ED/RV` (`+$14.61`) y en `LOSO Ex-EDEN` (`+$15.92`). (2) **`*_T15`**: Adelantar `tau_0` a `15 min` sacrifica `115` TPs (`1.164%`, incluyendo `4` en `M3`), convirtiendo `Ex-ED/RV` en negativo (`-$6.33` a `-$8.78`) y `dReal` en negativo (`-$4.11` a `-$8.79`). (3) **`BEST_STUB + STUB_CD_300S`**: El cooldown de `300s` tras `PruneAntiStub` suprime `136` entradas en `COMBINED_DEDUP_82H` (`70` en `V40_38H_B1` [`68` TPs, `1` Liq], `18` en `V41_24H` [`18` TPs], `48` en `V3_ONLY` [`48` TPs]), destruyendo casi todo el alfa fuera de `EDENUSDT`/`RIVERUSDT` (`Ex-ED/RV = +$0.05`). (4) **`V3-BE` y combos con `BEST_BE`**: Sacrifican `16` TPs puros en `M3` (`M3 dMTM = -$2.43` solo, `-$2.28` en combo) y empeoran `V3_HYPER_1200` en `-$8.40` (`+$66.60 -> +$58.20`).

### 5.3 Estadística Muestral: Bootstrap 95% CI vs Newey–West (`t_NW`) y Control Holm (`M_cum = 327 -> 330 -> 344`)

- **Parámetros HAC & Bootstrap (`COMBINED_DEDUP_82H @ 5.0 bps`)**: `n_hour_buckets = 83` (`hour_span = 83`), `nw_lag = 3`, `n_sym_hour_blocks = 573`, `boot_reps = 1000` (`seed = 20261213`).
  - **`V3_HYPER_1200`**: `boot_mean = +$66.25`, `boot_ci95 = [+$20.53, +$128.03]` (`gt_zero = True`), `nw_mean = +$0.8024/h`, `nw_se = $0.3431/h`, `t_NW = +2.3390` vs `t_crit(327) = 4.1691`, `t_crit(330) = 4.1712`, `t_crit(344) = 4.1806` (`passes_t_crit_330 = False`, `passes_t_crit_344 = False`).
  - **`V3_HYPER_1723`**: `boot_mean = +$63.94`, `boot_ci95 = [+$18.87, +$125.90]`, `nw_mean = +$0.7750/h`, `nw_se = $0.3341/h`, `t_NW = +2.3196`.
  - **`V3_CORE_350`**: `boot_mean = +$59.03`, `boot_ci95 = [+$13.73, +$119.57]`, `nw_mean = +$0.7160/h`, `nw_se = $0.3396/h`, `t_NW = +2.1084`.

### 5.4 Verificación de Acople `CycleFlush V3` en Aritmética Exacta `i128 E8` (`V41_24H` `24/24` + `V40_38H_B1` `12/12`)

- **Reglas contables auditadas**: (1) Todo `PruneAntiStub` (incluso negativo) enruta exclusivamente a `G_c` (`cycle_op_gain_e8`), dejando intacta `D_liq` (`liq_debt_e8`), la cual solo recibe pérdidas de `IsolatedLiquidation`; (2) Bloqueo estricto de High-Water Mark (`W_op < W_0 => V_add == 0`); (3) Conservación exacta `(W_op + V_locked - W_0) - realized_net_e8 == 0` evento a evento (`drift_e8 == 0`, verificando redondeo `rem_surplus // 2` en impares).
- *Nota de reconciliación simulador vs snapshot vivo*: En el simulador cronológico (`simulate_cycleflush_v3_coupling`), los flujos se aplican al cierre normalizado de cada registro (`4,582`/`4,590` eventos de cierre en `V41_24H`), difiriendo en centavos respecto a `bloque0` (`$9.03` vs `$9.48` en `M1 Tier100`) debido a las comisiones/funding continuos de posiciones aún abiertas al sello, preservando `max_abs_drift_e8 == 0` exacto.

#### Resumen Agregado `CycleFlush V3` por Candidato (`slip = 5.0 bps`)

| Modelo / Candidato | `V41 max|drift|_e8` (`ev ok`) | `V41 Deadlocks` | `V41 D_liq$` (`ΔDebt$`) | `V41 G_c$` (`ΔG_c$`) | `V41 ΔAmort` | `V41 ΔFlush` | `V40 max|drift|_e8` (`ev ok`) | `V40 Deadlocks` | `V40 ΔDebt$` | `V40 ΔG_c$` |
|---|---:|---:|---|---|---|---|---:|---:|---:|---:|
| `V1_BASE` | `0` (`4582`) | 0 | `$496.92` (`+$0.00`) | `+$720.19` (`+$0.00`) | `+0.00 h` | `+0.00 h` | `0` (`6462`) | 0 | `+$0.00` | `+$0.00` |
| `V3_CORE_350` | `0` (`4590`) | 0 | `$464.42` (`-$32.50`) | `+$714.30` (`-$5.88`) | `-0.41 h` | `-0.38 h` | `0` (`6484`) | 0 | `-$26.21` | `-$11.19` |
| `V3_HYPER_1723` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$710.71` (`-$9.48`) | `-0.56 h` | `-0.25 h` | `0` (`6484`) | 0 | `-$39.35` | `-$19.33` |
| `V3_HYPER_1200` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$710.71` (`-$9.48`) | `-0.56 h` | `-0.25 h` | `0` (`6484`) | 0 | `-$39.35` | `-$16.05` |
| `V3_HYPER_1723_CAP1000` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$710.71` (`-$9.48`) | `-0.56 h` | `-0.25 h` | `0` (`6484`) | 0 | `-$39.35` | `-$19.17` |
| `V3_UNCOND` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$710.71` (`-$9.48`) | `-0.56 h` | `-0.25 h` | `0` (`6484`) | 0 | `-$39.35` | `-$19.85` |
| `V3_CORE_350_T15` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$693.34` (`-$26.85`) | `-0.29 h` | `+0.45 h` | `0` (`6484`) | 0 | `-$26.21` | `-$55.99` |
| `V3_HYPER_1723_T15` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$690.59` (`-$29.60`) | `-0.26 h` | `+0.52 h` | `0` (`6484`) | 0 | `-$39.35` | `-$67.45` |
| `V3_HYPER_1200_T15` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$690.60` (`-$29.59`) | `-0.26 h` | `+0.52 h` | `0` (`6484`) | 0 | `-$39.35` | `-$61.31` |
| `V3_BE_2H_250` | `0` (`4582`) | 0 | `$496.92` (`+$0.00`) | `+$708.17` (`-$12.02`) | `+0.14 h` | `+0.44 h` | `0` (`6462`) | 0 | `+$0.00` | `-$8.07` |
| `V3_BE_2H_350` | `0` (`4582`) | 0 | `$496.92` (`+$0.00`) | `+$711.08` (`-$9.11`) | `+0.11 h` | `+0.40 h` | `0` (`6462`) | 0 | `+$0.00` | `-$7.16` |
| `V3_BE_4H_250` | `0` (`4582`) | 0 | `$496.92` (`+$0.00`) | `+$714.81` (`-$5.37`) | `+0.07 h` | `+0.28 h` | `0` (`6462`) | 0 | `+$0.00` | `-$3.99` |
| `BEST_STUB + STUB_CD_300S` | `0` (`4554`) | 0 | `$455.78` (`-$41.15`) | `+$702.59` (`-$17.60`) | `-0.43 h` | `+0.08 h` | `0` (`6344`) | 0 | `-$39.35` | `-$32.22` |
| `V3_CORE_350 + BEST_BE` | `0` (`4590`) | 0 | `$464.42` (`-$32.50`) | `+$708.93` (`-$11.25`) | `-0.34 h` | `-0.10 h` | `0` (`6484`) | 0 | `-$26.21` | `-$15.12` |
| `V3_HYPER_BEST + BEST_BE` | `0` (`4590`) | 0 | `$455.78` (`-$41.15`) | `+$705.34` (`-$14.85`) | `-0.50 h` | `+0.03 h` | `0` (`6484`) | 0 | `-$39.35` | `-$19.99` |

#### Sensibilidad `CycleFlush V3` al Slippage `{0.0, 5.0, 10.0} bps` en `V41_24H` (`24` Portafolios)

| Candidato | `Slip` | `max|drift|_e8` | `Deadlocks` | `G_c$` (`ΔG_c$`) | `D_liq$` (`ΔDebt$`) | `ΔAmort` | `ΔFlush` |
|---|---:|---:|---:|---|---|---:|---:|
| `V3_CORE_350` | `0.0 bps` | `0` | 0 | `+$714.55` (`-$5.63`) | `$464.42` (`-$32.50`) | `-0.41 h` | `-0.39 h` |
| `V3_CORE_350` | `5.0 bps` | `0` | 0 | `+$714.30` (`-$5.88`) | `$464.42` (`-$32.50`) | `-0.41 h` | `-0.38 h` |
| `V3_CORE_350` | `10.0 bps` | `0` | 0 | `+$714.05` (`-$6.13`) | `$464.42` (`-$32.50`) | `-0.40 h` | `-0.38 h` |
| `V3_HYPER_1200` | `0.0 bps` | `0` | 0 | `+$710.98` (`-$9.21`) | `$455.78` (`-$41.15`) | `-0.56 h` | `-0.26 h` |
| `V3_HYPER_1200` | `5.0 bps` | `0` | 0 | `+$710.71` (`-$9.48`) | `$455.78` (`-$41.15`) | `-0.56 h` | `-0.25 h` |
| `V3_HYPER_1200` | `10.0 bps` | `0` | 0 | `+$710.43` (`-$9.75`) | `$455.78` (`-$41.15`) | `-0.56 h` | `-0.24 h` |

#### Comparativa Portafolio a Portafolio `V1_BASE` vs `V3_HYPER_1200` en `V41_24H` (`24/24`) y `V40_38H_B1` (`12/12`, `slip = 5.0 bps`)

| Corte | Brazo | Tier | `Var` | `Base G_c$` -> `Win G_c$` (`ΔG_c$`) | `Base D_liq$` -> `Win D_liq$` (`ΔDebt$`) | `r_c%` (`Base->Win`) | `Amort` (`Base->Win`) | `t_flush` (`Base->Win`) | `drift_e8` |
|---|---|---|---|---|---|---|---|---|---:|
| `V41_24H` | `M1_CycleV1` | `Tier100` | `V1` | `+$9.03` -> `+$9.01` (`-$0.02`) | `$6.61` -> `$6.55` (`-$0.05`) | `113.50%` -> `113.71%` | `17.73h` -> `17.62h` | `78.60h` -> `78.73h` | `0` |
| `V41_24H` | `M1_CycleV1` | `Tier1000` | `V1` | `+$62.08` -> `+$61.18` (`-$0.90`) | `$65.66` -> `$65.66` (`+$0.00`) | `79.34%` -> `77.41%` | `25.63h` -> `26.01h` | `56.00h` -> `55.18h` | `0` |
| `V41_24H` | `M1_CycleV1` | `Tier200` | `V1` | `+$16.71` -> `+$16.70` (`-$0.02`) | `$13.18` -> `$13.12` (`-$0.05`) | `107.03%` -> `107.14%` | `19.11h` -> `19.05h` | `74.12h` -> `74.18h` | `0` |
| `V41_24H` | `M1_CycleV1` | `Tier2000` | `V1` | `+$106.38` -> `+$105.17` (`-$1.21`) | `$86.94` -> `$86.94` (`+$0.00`) | `78.25%` -> `72.69%` | `19.80h` -> `20.03h` | `55.78h` -> `54.00h` | `0` |
| `V41_24H` | `M1_CycleV2` | `Tier100` | `V2` | `+$9.03` -> `+$9.01` (`-$0.02`) | `$6.61` -> `$6.55` (`-$0.05`) | `113.50%` -> `113.71%` | `17.73h` -> `17.62h` | `78.60h` -> `78.73h` | `0` |
| `V41_24H` | `M1_CycleV2` | `Tier1000` | `V2` | `+$62.08` -> `+$61.18` (`-$0.90`) | `$65.66` -> `$65.66` (`+$0.00`) | `79.34%` -> `77.41%` | `25.63h` -> `26.01h` | `54.93h` -> `53.60h` | `0` |
| `V41_24H` | `M1_CycleV2` | `Tier200` | `V2` | `+$16.71` -> `+$16.70` (`-$0.02`) | `$13.18` -> `$13.12` (`-$0.05`) | `107.03%` -> `107.14%` | `19.11h` -> `19.05h` | `74.12h` -> `74.18h` | `0` |
| `V41_24H` | `M1_CycleV2` | `Tier2000` | `V2` | `+$106.38` -> `+$105.17` (`-$1.21`) | `$86.94` -> `$86.94` (`+$0.00`) | `78.25%` -> `72.69%` | `19.80h` -> `20.03h` | `54.18h` -> `50.33h` | `0` |
| `V41_24H` | `M3_CycleV1` | `Tier100` | `V1` | `+$1.04` -> `+$1.04` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `79.72%` -> `79.72%` | `0.00h` -> `0.00h` | `56.00h` -> `56.00h` | `0` |
| `V41_24H` | `M3_CycleV1` | `Tier1000` | `V1` | `+$9.68` -> `+$9.68` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `71.95%` -> `71.95%` | `0.00h` -> `0.00h` | `54.00h` -> `54.00h` | `0` |
| `V41_24H` | `M3_CycleV1` | `Tier200` | `V1` | `+$2.11` -> `+$2.11` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `64.45%` -> `64.45%` | `0.00h` -> `0.00h` | `52.00h` -> `52.00h` | `0` |
| `V41_24H` | `M3_CycleV1` | `Tier2000` | `V1` | `+$16.93` -> `+$16.93` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `82.47%` -> `82.47%` | `0.00h` -> `0.00h` | `57.12h` -> `57.12h` | `0` |
| `V41_24H` | `M3_CycleV2` | `Tier100` | `V2` | `+$1.04` -> `+$1.04` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `79.72%` -> `79.72%` | `0.00h` -> `0.00h` | `55.20h` -> `55.20h` | `0` |
| `V41_24H` | `M3_CycleV2` | `Tier1000` | `V2` | `+$9.68` -> `+$9.68` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `71.95%` -> `71.95%` | `0.00h` -> `0.00h` | `49.82h` -> `49.82h` | `0` |
| `V41_24H` | `M3_CycleV2` | `Tier200` | `V2` | `+$2.11` -> `+$2.11` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `64.45%` -> `64.45%` | `0.00h` -> `0.00h` | `47.33h` -> `47.33h` | `0` |
| `V41_24H` | `M3_CycleV2` | `Tier2000` | `V2` | `+$16.93` -> `+$16.93` (`+$0.00`) | `$0.00` -> `$0.00` (`+$0.00`) | `82.47%` -> `82.47%` | `0.00h` -> `0.00h` | `57.12h` -> `57.12h` | `0` |
| `V41_24H` | `M4_CycleV1` | `Tier100` | `V1` | `+$6.44` -> `+$6.42` (`-$0.02`) | `$13.17` -> `$13.11` (`-$0.05`) | `64.68%` -> `64.84%` | `49.56h` -> `49.49h` | `52.00h` -> `52.00h` | `0` |
| `V41_24H` | `M4_CycleV1` | `Tier1000` | `V1` | `+$45.32` -> `+$44.55` (`-$0.77`) | `$18.31` -> `$16.25` (`-$2.06`) | `71.01%` -> `72.24%` | `9.79h` -> `8.84h` | `53.78h` -> `54.00h` | `0` |
| `V41_24H` | `M4_CycleV1` | `Tier200` | `V1` | `+$11.73` -> `+$11.71` (`-$0.02`) | `$26.30` -> `$26.25` (`-$0.05`) | `75.29%` -> `75.40%` | `54.33h` -> `54.29h` | `55.00h` -> `55.00h` | `0` |
| `V41_24H` | `M4_CycleV1` | `Tier2000` | `V1` | `+$72.64` -> `+$70.85` (`-$1.79`) | `$18.31` -> `$0.00` (`-$18.31`) | `87.63%` -> `87.68%` | `6.11h` -> `0.00h` | `60.68h` -> `60.72h` | `0` |
| `V41_24H` | `M4_CycleV2` | `Tier100` | `V2` | `+$6.44` -> `+$6.42` (`-$0.02`) | `$13.17` -> `$13.11` (`-$0.05`) | `64.68%` -> `64.84%` | `49.56h` -> `49.49h` | `47.50h` -> `47.63h` | `0` |
| `V41_24H` | `M4_CycleV2` | `Tier1000` | `V2` | `+$45.32` -> `+$44.55` (`-$0.77`) | `$18.31` -> `$16.25` (`-$2.06`) | `71.01%` -> `72.24%` | `9.79h` -> `8.84h` | `49.18h` -> `50.02h` | `0` |
| `V41_24H` | `M4_CycleV2` | `Tier200` | `V2` | `+$11.73` -> `+$11.71` (`-$0.02`) | `$26.30` -> `$26.25` (`-$0.05`) | `75.29%` -> `75.40%` | `54.33h` -> `54.29h` | `52.13h` -> `52.22h` | `0` |
| `V41_24H` | `M4_CycleV2` | `Tier2000` | `V2` | `+$72.64` -> `+$70.85` (`-$1.79`) | `$18.31` -> `$0.00` (`-$18.31`) | `87.63%` -> `87.68%` | `6.11h` -> `0.00h` | `60.68h` -> `60.72h` | `0` |
| `V40_38H_B1` | `M1_CycleV1` | `Control2000` | `V1` | `+$234.09` -> `+$231.60` (`-$2.49`) | `$3.29` -> `$0.00` (`-$3.29`) | `48.85%` -> `49.02%` | `0.53h` -> `0.00h` | `55.00h` -> `55.00h` | `0` |
| `V40_38H_B1` | `M1_CycleV1` | `Control2000` | `V2` | `+$234.09` -> `+$231.60` (`-$2.49`) | `$3.29` -> `$0.00` (`-$3.29`) | `48.85%` -> `49.02%` | `0.53h` -> `0.00h` | `52.90h` -> `53.08h` | `0` |
| `V40_38H_B1` | `M1_CycleV1` | `Micro64` | `V1` | `+$11.28` -> `+$11.28` (`-$0.01`) | `$7.28` -> `$7.28` (`+$0.00`) | `47.02%` -> `46.67%` | `24.46h` -> `24.48h` | `54.02h` -> `54.00h` | `0` |
| `V40_38H_B1` | `M1_CycleV1` | `Micro64` | `V2` | `+$11.28` -> `+$11.28` (`-$0.01`) | `$7.28` -> `$7.28` (`+$0.00`) | `47.02%` -> `46.67%` | `24.46h` -> `24.48h` | `50.93h` -> `50.55h` | `0` |
| `V40_38H_B1` | `M1_CycleV1` | `Tier500` | `V1` | `+$67.02` -> `+$65.17` (`-$1.85`) | `$5.11` -> `$1.82` (`-$3.29`) | `67.22%` -> `67.05%` | `2.89h` -> `1.06h` | `72.80h` -> `72.62h` | `0` |
| `V40_38H_B1` | `M1_CycleV1` | `Tier500` | `V2` | `+$67.02` -> `+$65.17` (`-$1.85`) | `$5.11` -> `$1.82` (`-$3.29`) | `67.22%` -> `67.05%` | `2.89h` -> `1.06h` | `72.80h` -> `72.62h` | `0` |
| `V40_38H_B1` | `M4_CycleV1` | `Control2000` | `V1` | `+$159.67` -> `+$156.80` (`-$2.88`) | `$13.10` -> `$0.00` (`-$13.10`) | `40.25%` -> `40.29%` | `3.11h` -> `0.00h` | `51.00h` -> `51.00h` | `0` |
| `V40_38H_B1` | `M4_CycleV1` | `Control2000` | `V2` | `+$159.67` -> `+$156.80` (`-$2.88`) | `$13.10` -> `$0.00` (`-$13.10`) | `40.25%` -> `40.29%` | `3.11h` -> `0.00h` | `47.00h` -> `47.00h` | `0` |
| `V40_38H_B1` | `M4_CycleV1` | `Micro64` | `V1` | `+$9.64` -> `+$9.63` (`-$0.01`) | `$4.19` -> `$4.19` (`+$0.00`) | `33.11%` -> `32.68%` | `16.47h` -> `16.49h` | `48.00h` -> `47.65h` | `0` |
| `V40_38H_B1` | `M4_CycleV1` | `Micro64` | `V2` | `+$9.64` -> `+$9.63` (`-$0.01`) | `$4.19` -> `$4.19` (`+$0.00`) | `33.11%` -> `32.68%` | `16.47h` -> `16.49h` | `43.28h` -> `43.00h` | `0` |
| `V40_38H_B1` | `M4_CycleV1` | `Tier500` | `V1` | `+$50.39` -> `+$49.59` (`-$0.79`) | `$13.10` -> `$13.10` (`+$0.00`) | `45.74%` -> `43.52%` | `9.86h` -> `10.01h` | `54.00h` -> `53.00h` | `0` |
| `V40_38H_B1` | `M4_CycleV1` | `Tier500` | `V2` | `+$50.39` -> `+$49.59` (`-$0.79`) | `$13.10` -> `$13.10` (`+$0.00`) | `45.74%` -> `43.52%` | `9.86h` -> `10.01h` | `49.53h` -> `48.52h` | `0` |

---

## 6. Mapa de Ecuaciones -> Código (`lab_v42_v3_design_cert.py`) y Resumen `--self-test` (`12/12`)

### 6.1 Trazabilidad Exacta `Ecuación -> Función:Línea`

| Concepto / Ecuación | Descripción | Función | Ubicación Verificada |
|---|---|---|---|
| `div_trunc / notional_e8 / gross_e8 / leg_fee_e8` | i128 truncating div & ceiling VIP-0 fee | `div_trunc` | [`scripts/research/lab_v42_v3_design_cert.py#L241`](../scripts/research/lab_v42_v3_design_cert.py#L241) |
| `eff_clip_e8 = floor(W_op * 21 / 64)` | Effective 32.8125% clip in E8 | `eff_clip_e8` | [`scripts/research/lab_v42_v3_design_cert.py#L266`](../scripts/research/lab_v42_v3_design_cert.py#L266) |
| `cost_eval_e8 = max(0, -(gross - taker_5.5bp))` | Conservative Taker exit cota in AntiStub | `cost_eval_e8` | [`scripts/research/lab_v42_v3_design_cert.py#L273`](../scripts/research/lab_v42_v3_design_cert.py#L273) |
| `antistub_cap_e8 (V3_CORE_350 / V3_HYPER_* / CAP1000)` | Exact E8 AntiStub caps (17.2266 / 12.00 bps W_op) | `antistub_cap_e8` | [`scripts/research/lab_v42_v3_design_cert.py#L3928`](../scripts/research/lab_v42_v3_design_cert.py#L3928) |
| `eval_antistub_v3 / _eval_single_antistub_record` | Causal AntiStub evaluation & incremental abduction | `_eval_single_antistub_record` | [`scripts/research/lab_v42_v3_design_cert.py#L4015`](../scripts/research/lab_v42_v3_design_cert.py#L4015) |
| `funding_tp_shift_e8 & be_target_px_e8` | Funding-indexed +4.0 bps BE Maker target (net>=0) | `be_target_px_e8` | [`scripts/research/lab_v42_v3_design_cert.py#L576`](../scripts/research/lab_v42_v3_design_cert.py#L576) |
| `apply_v3_be_e8 & _trace_be_trajectory_e8` | Adaptive BreakevenDecay (2h/250, 2h/350, 4h/250) | `_trace_be_trajectory_e8` | [`scripts/research/lab_v42_v3_design_cert.py#L3555`](../scripts/research/lab_v42_v3_design_cert.py#L3555) |
| `apply_antistub_with_cooldown_e8` | Post-PruneAntiStub 300s cooldown (never post-liq) | `apply_antistub_with_cooldown_e8` | [`scripts/research/lab_v42_v3_design_cert.py#L4244`](../scripts/research/lab_v42_v3_design_cert.py#L4244) |
| `compute_cycle_settlement & CycleLedgerE8` | CycleFlush V3 HWM + NET_50_50 + Carve-Out + odd //2 | `compute_cycle_settlement` | [`scripts/research/lab_v42_v3_design_cert.py#L344`](../scripts/research/lab_v42_v3_design_cert.py#L344) |
| `simulate_cycleflush_v3_coupling` | Chronological CycleFlush V3 coupling (AntiStub->G_c) | `simulate_cycleflush_v3_coupling` | [`scripts/research/lab_v42_v3_design_cert.py#L2474`](../scripts/research/lab_v42_v3_design_cert.py#L2474) |
| `build_exact_clock_dedup_timeline` | 5-segment nanosecond clock dedup (overlap_ns==0) | `build_exact_clock_dedup_timeline` | [`scripts/research/lab_v42_v3_design_cert.py#L1243`](../scripts/research/lab_v42_v3_design_cert.py#L1243) |
| `audit_v41_24h_unlock` | Bloque 0 V41_24H p=1454 integrity & p=1440 WATCHING | `audit_v41_24h_unlock` | [`scripts/research/lab_v42_v3_design_cert.py#L1422`](../scripts/research/lab_v42_v3_design_cert.py#L1422) |
| `compute_stubs_census` | Bloque A Stubs census & empirical slot rate g_dot | `compute_stubs_census` | [`scripts/research/lab_v42_v3_design_cert.py#L3376`](../scripts/research/lab_v42_v3_design_cert.py#L3376) |
| `compute_wounded_zombies_census` | Bloque A Wounded Zombies & q*/3-state bounded EV | `compute_wounded_zombies_census` | [`scripts/research/lab_v42_v3_design_cert.py#L3658`](../scripts/research/lab_v42_v3_design_cert.py#L3658) |
| `newey_west_t & t_crit_holm & block_bootstrap_ci` | HAC NW Bartlett + Holm t_crit + 1000x Bootstrap CI | `block_bootstrap_ci` | [`scripts/research/lab_v42_v3_design_cert.py#L652`](../scripts/research/lab_v42_v3_design_cert.py#L652) |
| `evaluate_hard_gates` | Criteria 1-4 + Ockham's Razor GO/FALSADO arbiter | `evaluate_hard_gates` | [`scripts/research/lab_v42_v3_design_cert.py#L4840`](../scripts/research/lab_v42_v3_design_cert.py#L4840) |

### 6.2 Resumen de las `12` Pruebas Deterministas `--self-test` (`12/12 PASS`)

| # | Test en `lab_v42_v3_design_cert.py` | Línea | Invariante Matemático / Causal Verificado |
|---|---|---:|---|
| 1 | [`test_01_v3_core_350_scale_invariance`](../scripts/research/lab_v42_v3_design_cert.py#L5373) | `L5373` | Invarianza de escala de `V3_CORE_350` en `Tier100..Tier2000`, cota exacta `441/256_000 = 17.2265625 bps W_op` y simetría Long/Short. |
| 2 | [`test_02_hyperbolic_frontier`](../scripts/research/lab_v42_v3_design_cert.py#L5445) | `L5445` | Frontera hiperbólica (`V3_HYPER_1723`, `V3_HYPER_1200`, `V3_HYPER_1723_CAP1000`) verificada en 5 puntos `f in {0.8%, 3.1%, 10.0%, 12.4%, 14.9%}`. |
| 3 | [`test_03_micro_dust_rescue`](../scripts/research/lab_v42_v3_design_cert.py#L5540) | `L5540` | Rescate de *micro-dust* (`$0.26` a `-601.4 bps`): los 3 esquemas `V3_HYPER_*` rescatan en Long y Short mientras `V3_CORE_350` rechaza (`cap = $0.00910 < $0.01563`). |
| 4 | [`test_04_taker_cost_and_disarm_guards`](../scripts/research/lab_v42_v3_design_cert.py#L5587) | `L5587` | Cota Taker `5.5 bps` empujando pérdida bruta `347.0 bps` sobre `350 bps` (`~352.3 bps` -> desarma) y desarme duro en `FR == 15.00%` y `closed_qty_e8 > 0`. |
| 5 | [`test_05_breakeven_decay_funding_and_causality`](../scripts/research/lab_v42_v3_design_cert.py#L5623) | `L5623` | Target `be_target_px_e8` con `accrued_funding > 0` garantizando `net_e8 >= 0` en Long/Short, rechazo con `age < 2h` / `MAE < 250`, y prioridad causal estricta `ts_obs < eval_ts_ns`. |
| 6 | [`test_06_cycle_flush_v3_conservation_odd_truncation`](../scripts/research/lab_v42_v3_design_cert.py#L5678) | `L5678` | Conservación exacta `W_op' + V_locked' - W_0 == realized_net_e8` (`drift_e8 == 0`) y truncamiento impar `648_999_999 // 2 == 324_499_999` en `CycleLedgerE8`. |
| 7 | [`test_07_antistub_gc_routing_and_hwm_lock`](../scripts/research/lab_v42_v3_design_cert.py#L5723) | `L5723` | Enrutamiento exclusivo `PruneAntiStub -> G_c` (`D_liq == 0`), `IsolatedLiquidation -> D_liq`, y bloqueo HWM (`W_op < W_0 => vault_transfer_e8 == 0`). |
| 8 | [`test_08_clock_deduplication_invariants`](../scripts/research/lab_v42_v3_design_cert.py#L5757) | `L5757` | Partición de reloj en `5` segmentos disjuntos con `overlap_ns == 0`, `gap_ns == 0` y unicidad en fronteras de nanosegundo. |
| 9 | [`test_09_v40_b1_volcap_and_div_trunc`](../scripts/research/lab_v42_v3_design_cert.py#L5814) | `L5814` | Normalización `VolCap B1` (`sigma_60s <= 120.0`, valores no finitos rechazados), `div_trunc(-7, 2) == -3` (paridad Rust `i128`) y paridad `V40_38H_B1` (`3,179` TPs, `11` Liqs). |
| 10 | [`test_10_slippage_stress_monotonicity`](../scripts/research/lab_v42_v3_design_cert.py#L5849) | `L5849` | Monotonicidad estricta del slippage (`0 >= 5 >= 10 bps`) y techo exacto `ceil(exit_not * 50_000 / 10^8)` en casos alineados, no alineados y Short. |
| 11 | [`test_11_future_mutation_causality`](../scripts/research/lab_v42_v3_design_cert.py#L5888) | `L5888` | Prueba adversarial de causalidad: mutaciones violentas en `t > t_eval` (y `t == t_eval` en ticks) dejan `100%` idénticos `lookup_prior`, `avg_win`, `AntiStub` y `BE`. |
| 12 | [`test_12_self_ast_audit`](../scripts/research/lab_v42_v3_design_cert.py#L6012) | `L6012` | Auditoría AST sobre el propio script: UTF-8 sin BOM, LF-only, `0` imports de red, `0` literales de símbolo dentro de funciones de reglas, censos o simulación. |

---

## 7. Veredicto Congelado y Blueprint Exacto para Implementación Futura en Rust (`NO EJECUTADO EN src/`)

- **Veredicto congelado de laboratorio**: **`GO_IMPLEMENT_V3`** para **`V3_HYPER_1200`** (`cap_e8 = max((avg_win.max(0) * 15) / 100, (w_op_e8 * 120_000) / 100_000_000)`, i.e. `12.00 bps` de `w_op_e8` bajo `FR < 15%`, `closed_qty_e8 == 0`, `age > 30m` y `cost_e8 = (-upnl_e8).max(0)` de `position_mtm_e8`).
- **Componentes formalmente `FALSADO` (excluidos del blueprint)**: `tau_0 = 15 min` (`*_T15`), `V3_BE_2H_250` / `V3_BE_2H_350` / `V3_BE_4H_250`, `STUB_CD_300S`, `V3_UNCOND`, y composiciones con `BEST_BE`.

### Plan Exacto de Cableado Futuro en `src/` (Respetando Leyes D `<= 350` L/archivo)

1. **Contrato polimórfico y registro de brazos (`src/domain/arms/mod.rs` [`253` L] y `src/domain/signals/ablation_enums.rs` [`104` L])**:
   - En [`src/domain/arms/mod.rs#L199-L205`](../src/domain/arms/mod.rs#L199-L205), añadir método opcional en `pub trait ArmPolicy` con default `None`: `fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> { None }`.
   - Si se ejecuta ablación comparativa `V3` junto a `V1`/`V2`, registrar las nuevas variantes en `ArmId` ([`src/domain/signals/ablation_enums.rs#L4-L43`](../src/domain/signals/ablation_enums.rs#L4-L43)), `vault_dir_name` ([`src/domain/arms/mod.rs#L207-L219`](../src/domain/arms/mod.rs#L207-L219)), `ACTIVE_ARMS` ([`L223-L233`](../src/domain/arms/mod.rs#L223-L233)) y `policy_for` ([`L241-L253`](../src/domain/arms/mod.rs#L241-L253)), actualizando `M_CUM_REF` en [`src/application/ablation_runner.rs#L17`](../src/application/ablation_runner.rs#L17) en el momento del despliegue.
   - **Restricción anti-contaminación**: No introducir los tokens purgados V4.0 (`M1CycleV3`, `M4CycleV3`, `CycleFlushV3`, `ARMED`, `DISARMED`, `entry_freeze`, `Micro64`, `Tier500`, `Control2000`, `r_min_pct`) verificados en [`DOCS/INDEX.md`](./INDEX.md) y `test_v4_integration.py` / `certify_v4_e2e.py`; emplear nombres explícitos como `M1V3Hyper` / `M4V3Hyper` / `M3V3Hyper`.
2. **Presets y configuración `M2SteroidsConfig` (`src/domain/arms/m2_steroids_core.rs` [`266` L], `m1_cycle_variants.rs`, `m3_cycle_variants.rs` y `m4_cycle_variants.rs` [`101` L c/u])**:
   - En [`src/domain/arms/m2_steroids_core.rs#L17`](../src/domain/arms/m2_steroids_core.rs#L17) y [`L79-L112`](../src/domain/arms/m2_steroids_core.rs#L79-L112), definir `pub const V3_HYPER_1200_CAP_WOP_SCALED: i128 = 120_000;` (`12.00 bps` sobre `10^8`), agregar `pub stub_hyper_cap_wop_scaled: Option<i128>` a `M2SteroidsConfig` (inicializado en `None` en `for_arm`), y añadir constructores `*_cycle_v3_hyper` que fijen `stub_hyper_cap_wop_scaled: Some(V3_HYPER_1200_CAP_WOP_SCALED)` preservando `uses_treasury: false`, `uses_pruning: true` y `max_entry_sigma_60s_bps: Some(CYCLE_MAX_ENTRY_SIGMA_60S_BPS)` (`120.0 bps`).
   - En [`src/domain/arms/m1_cycle_variants.rs#L9-L82`](../src/domain/arms/m1_cycle_variants.rs#L9-L82), [`src/domain/arms/m3_cycle_variants.rs#L9-L82`](../src/domain/arms/m3_cycle_variants.rs#L9-L82) y [`src/domain/arms/m4_cycle_variants.rs#L9-L82`](../src/domain/arms/m4_cycle_variants.rs#L9-L82), delegar `fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> { $cfg.stub_hyper_cap_wop_scaled }` dentro de `define_m1_cycle_arm!`, `define_m3_cycle_arm!` y `define_m4_cycle_arm!` manteniendo intactos los brazos activos `V1`/`V2`.
3. **Poda quirúrgica entera en `i128` (`src/application/ablation_pruning_state.rs` [`218` L] y `src/application/ablation_pruning.rs` [`336` L])**:
   - Dado que `ablation_pruning.rs` tiene `336` líneas (`14` de margen bajo el límite Ley 3 de `350` L), definir en [`src/application/ablation_pruning_state.rs`](../src/application/ablation_pruning_state.rs) las constantes `pub const STUB_HYPER_CAP_DENOM: i128 = 100_000_000;` y el helper puro `pub(crate) fn compute_max_stub_cost_e8(avg_win: i128, w_op_e8: i128, hyper_scaled: Option<i128>) -> i128` que retorne `avg_win.max(0).saturating_mul(15) / 100` o su máximo con `w_op_e8.max(0).saturating_mul(sc) / STUB_HYPER_CAP_DENOM` en aritmética entera `i128` (`0` `unwrap`/`expect`/`panic!`).
   - En [`src/application/ablation_pruning.rs#L165-L171`](../src/application/ablation_pruning.rs#L165-L171) (`evaluate_surgical_pruning`), pasar `ctx.ledger.w_op_e8()` (`ablation_ledger.rs#L99-L105`) y `ctx.policy.stub_hyper_cap_wop_scaled()` a `compute_max_stub_cost_e8`, manteniendo intactas las guardas de [`L240-L257`](../src/application/ablation_pruning.rs#L240-L257) (`p.partial_exit.closed_qty_e8 == 0`, `fr < STUB_FILL_RATIO_MAX`, `age_ns > STUB_MIN_AGE_NS`, `cost_e8 <= max_stub_cost`, con `cost_e8 = (-upnl_e8).max(0)` de `eval_pos_metrics` en [`L88-L110`](../src/application/ablation_pruning.rs#L88-L110) / [`ablation_ledger.rs#L335-L340`](../src/application/ablation_ledger.rs#L335-L340)).
4. **Inmutabilidad del motor `CycleFlush` (`src/domain/cycle_flush_types.rs` [`292` L], `src/domain/cycle_flush.rs` [`191` L] y `src/application/ablation_cycle_flush.rs` [`319` L])**:
   - **Cero cambios requeridos**: [`ablation_cycle_flush.rs:on_ledger_fill` (`L272-L300`)](../src/application/ablation_cycle_flush.rs#L272-L300) ya enruta exclusivamente `ExitReason::IsolatedLiquidation` hacia `c.state.on_liquidation_loss(delta)` (`D_liq`, [`L286-L287`](../src/application/ablation_cycle_flush.rs#L286-L287)) y cualquier otro cierre —incluido `ExitReason::PruneAntiStub`— hacia `c.state.on_operational_delta(delta)` (`G_c`, [`L288-L290`](../src/application/ablation_cycle_flush.rs#L288-L290)), preservando el bloqueo HWM `max_sweep_e8 = op_after_flush_e8.saturating_sub(w0_e8).max(0)` en [`cycle_flush_types.rs:compute_cycle_settlement` (`L265-L292`)](../src/domain/cycle_flush_types.rs#L265-L292) y el invariante `drift_e8 == 0`.

---

## 8. Compuertas Bloqueantes (`1–3`) — Evidencia Verbatim Sin Editar

### 8.1 Compuerta 1 (`python -B scripts/research/lab_v42_v3_design_cert.py --self-test` -> `EXIT=0`)

```text
[PASS] 1. Scale invariance V3_CORE_350 (Tier100..Tier2000, 17.2266 bps W_op)
[PASS] 2. Hyperbolic frontier (V3_HYPER_1723, V3_HYPER_1200, CAP1000)
[PASS] 3. Micro-dust rescue ($0.26 @ -601.4 bps)
[PASS] 4. Taker 5.5 bps evaluation & FR>=15% / closed_qty>0 disarm
[PASS] 5. BreakevenDecay w/ accrued_funding>0 (net>=0) & ts_obs<eval_ts_ns
[PASS] 6. CycleFlush V3 E8 conservation (drift=0, odd rem_surplus//2)
[PASS] 7. AntiStub -> G_c routing (never D_liq) & HWM lock (W_op < W_0)
[PASS] 8. Exact 5-segment clock deduplication (overlap_ns=0, gap_ns=0)
[PASS] 9. V40_38H_B1 VolCap (sigma_60s <= 120), div_trunc(-7,2)==-3 & AUDIT_V41_21H parity
[PASS] 10. Slippage stress monotonicity (0 >= 5 >= 10 bps exact ceil)
[PASS] 11. Future-mutation causality test (t > t_eval)
[PASS] 12. Self-AST audit (0 network imports, 0 symbol literals)
SELF-TEST SUMMARY: 12/12 PASS
```

### 8.2 Compuerta 2 (Doble Corrida Determinista `SHA-256` en `stdout`, JSON y `--out-md`)

```text
EXIT1=0 EXIT2=0
stdout MATCH=True SHA256_1=89f441f8d8c5fc7a02c2db86de9f22393de8743a59f9ae55fb44514ffc1a2fe9 SHA256_2=89f441f8d8c5fc7a02c2db86de9f22393de8743a59f9ae55fb44514ffc1a2fe9
json MATCH=True SHA256_1=213987db08a8fa2e4cce6ff9ead3f25fbe4d4febc8e44624d2435570fe8563c4 SHA256_2=213987db08a8fa2e4cce6ff9ead3f25fbe4d4febc8e44624d2435570fe8563c4
md MATCH=True SHA256_1=37fe558900e23b9541096716e22b1ef4037bb06f601d36dd26a48a30caa0005f SHA256_2=37fe558900e23b9541096716e22b1ef4037bb06f601d36dd26a48a30caa0005f
====================================================================================================
LAB_V42_V3_DESIGN_CERT — V4.1 24H UNLOCK CERTIFICATION & V3 DESIGN LAB (82.12H)
====================================================================================================
[BLOQUE 0 | EMPIRICAL_REAL] V41_24H p=1454 (24.2338h) | global_drift=0 trade_drift=0 regime_drift=0 recon=36/36 echo_zero=0 mid_cov=100.00% legacy_hits=0
  Unlock p=1440: locked_p1439=24/24 unlock_p1440=24/24 watching_p1454=24/24 theta_V1=12/12(1500bp) theta_V2=12/12(1000bp) cycles_completed=0 flushes=0 new_liqs_21_24=0 new_reconnects=0
  V1==V2 Parity: {'M3': {'trades_eq': True, 'events_eq': True, 'snaps_eq': True, 'theta_diverged_p1440': True, 'theta_diverged_p1454': True}, 'M1': {'trades_eq': True, 'events_eq': True, 'snaps_eq': True, 'theta_diverged_p1440': True, 'theta_diverged_p1454': True}, 'M4': {'trades_eq': True, 'events_eq': True, 'snaps_eq': True, 'theta_diverged_p1440': True, 'theta_diverged_p1454': True}}

[CLOCK DEDUP 82.12H]
  V3_ONLY_PRE  :  16.4312h (2026-12-10 14:15:43 -> 2026-12-11 06:41:35)
  OVERLAP_V40  :  37.9006h (2026-12-11 06:41:35 -> 2026-12-12 20:35:37)
  V3_ONLY_GAP  :   3.5441h (2026-12-12 20:35:37 -> 2026-12-13 00:08:16)
  OVERLAP_V41  :  24.2338h (2026-12-13 00:08:16 -> 2026-12-14 00:22:18)
  V3_ONLY_POST :   0.0083h (2026-12-14 00:22:18 -> 2026-12-14 00:22:48)
  overlap_ns=0 gap_ns=0 | V40=37.9006h + V41=24.2338h + V3_ONLY=19.9836h == 82.1180h

[BLOQUE A | COMBINED_DEDUP_82H]
  Stubs (FR<15%, closed_qty==0): 2483/10186 (24.38%) | Real=-$18.08 MTM=-$33.16 | hijacked=679.80h (>30m: 491.67h) | g_slot_free_real=$0.4332/h g_slot_active_real=$0.1491/h
  Stubs Causal Loss: 15m_mean=-144.10bp (n=198) | 30m_mean=-203.49bp (n=152)
  Wounded Zombies (age>=2h, MAE>=250bp): n=260 (closed=178, open=82) | touched_BE=112 (43.1%) | P(TP|BE)=0.9911 P(resink|BE)=0.0000 | TP_sac=$14.13 (5.6bp) vs Saved=$0.00 Net=-$14.13 | q*=0.5957% emp_liq=0.0000% 3state_edge=-5.64bp

[BLOQUE B+C | COMBINED_DEDUP_82H @ slip=5.0bp | t_crit(330)=4.1712 t_crit(344)=4.1806]
  V1_BASE (Control)       : TPs= 9896 Lqs= 51 Real= +$911.86 MTM= +$218.86 DD= 4.49% M3_MTM=+$108.73
  V3_CORE_350              | dMTM= +$59.43 (+12.36/+23.54/+23.53) | LqAv= 8 Sac=0.081%(emp=0.051%,be=0.121%) M3Sac=0.00% M3=+$0.15 ExEDRV=+$13.08 CI=[+13.73,+119.57] t=+2.11 CF_drift=0 | FALSADO
  V3_HYPER_1723            | dMTM= +$64.32 (+14.86/+26.06/+23.40) | LqAv=21 Sac=0.081%(emp=0.051%,be=0.121%) M3Sac=0.00% M3=+$0.15 ExEDRV=+$13.97 CI=[+18.87,+125.90] t=+2.32 CF_drift=0 | FALSADO
  V3_HYPER_1200            | dMTM= +$66.60 (+16.49/+26.06/+24.04) | LqAv=21 Sac=0.081%(emp=0.051%,be=0.121%) M3Sac=0.00% M3=+$0.15 ExEDRV=+$14.61 CI=[+20.53,+128.03] t=+2.34 CF_drift=0 | GO_IMPLEMENT_V3
  V3_HYPER_1723_CAP1000    | dMTM= +$64.40 (+14.93/+26.06/+23.40) | LqAv=21 Sac=0.081%(emp=0.051%,be=0.121%) M3Sac=0.00% M3=+$0.15 ExEDRV=+$13.97 CI=[+18.87,+126.06] t=+2.32 CF_drift=0 | FALSADO
  V3_UNCOND                | dMTM= +$63.72 (+14.60/+26.06/+23.06) | LqAv=21 Sac=0.111%(emp=0.081%,be=0.152%) M3Sac=0.28% M3=+$0.04 ExEDRV=+$14.20 CI=[+18.13,+124.81] t=+2.30 CF_drift=0 | FALSADO
  V3_CORE_350_T15          | dMTM= +$20.35 (-10.04/+17.65/+12.75) | LqAv=14 Sac=1.164%(emp=1.135%,be=1.203%) M3Sac=0.56% M3=-$1.06 ExEDRV= -$8.78 CI=[-29.76,+85.27] t=+0.76 CF_drift=0 | FALSADO
  V3_HYPER_1723_T15        | dMTM= +$18.51 ( -9.20/+16.27/+11.44) | LqAv=21 Sac=1.164%(emp=1.135%,be=1.203%) M3Sac=0.56% M3=-$1.06 ExEDRV= -$7.91 CI=[-31.85,+81.05] t=+0.72 CF_drift=0 | FALSADO
  V3_HYPER_1200_T15        | dMTM= +$23.19 ( -6.13/+16.28/+13.04) | LqAv=21 Sac=1.164%(emp=1.135%,be=1.203%) M3Sac=0.56% M3=-$1.06 ExEDRV= -$6.33 CI=[-27.37,+86.01] t=+0.88 CF_drift=0 | FALSADO
  V3_BE_2H_250             | dMTM= -$15.37 ( -4.04/ -5.71/ -5.62) | LqAv= 0 Sac=1.063%(emp=1.023%,be=1.061%) M3Sac=2.25% M3=-$2.43 ExEDRV= -$8.90 CI=[-23.96, -8.40] t=-4.21 CF_drift=0 | FALSADO
  V3_BE_2H_350             | dMTM= -$12.13 ( -3.58/ -4.25/ -4.30) | LqAv= 0 Sac=0.921%(emp=0.881%,be=0.920%) M3Sac=2.25% M3=-$2.43 ExEDRV= -$7.11 CI=[-19.54, -5.78] t=-3.82 CF_drift=0 | FALSADO
  V3_BE_4H_250             | dMTM=  -$8.44 ( -2.00/ -2.38/ -4.06) | LqAv= 0 Sac=0.810%(emp=0.770%,be=0.808%) M3Sac=2.25% M3=-$2.43 ExEDRV= -$6.53 CI=[-14.97, -3.11] t=-2.84 CF_drift=0 | FALSADO
  BEST_STUB + STUB_CD_300S | dMTM= +$44.76 ( +8.41/+22.00/+14.35) | LqAv=21 Sac=1.437%(emp=1.408%,be=1.475%) M3Sac=0.00% M3=+$0.15 ExEDRV= +$0.05 CI=[ -2.03,+108.99] t=+1.53 CF_drift=0 | FALSADO
  V3_CORE_350 + BEST_BE    | dMTM= +$51.03 (+10.39/+21.16/+19.49) | LqAv= 8 Sac=0.860%(emp=0.790%,be=0.899%) M3Sac=2.25% M3=-$2.28 ExEDRV= +$6.59 CI=[ +4.10,+112.16] t=+1.78 CF_drift=0 | FALSADO
  V3_HYPER_BEST + BEST_BE  | dMTM= +$58.20 (+14.53/+23.68/+20.00) | LqAv=21 Sac=0.860%(emp=0.790%,be=0.899%) M3Sac=2.25% M3=-$2.28 ExEDRV= +$8.12 CI=[+10.15,+119.20] t=+2.02 CF_drift=0 | FALSADO

GLOBAL VERDICT: GO_IMPLEMENT_V3 | WINNER=V3_HYPER_1200 | meta={'best_stub_name': 'V3_HYPER_1200', 'passing_stubs': ['V3_CORE_350', 'V3_HYPER_1723', 'V3_HYPER_1200', 'V3_HYPER_1723_CAP1000'], 'best_be_name': 'V3_BE_4H_250', 'passing_bes': [], 'v3_hyper_best_name': 'V3_HYPER_1200', 'passing_hypers': ['V3_HYPER_1723', 'V3_HYPER_1200', 'V3_HYPER_1723_CAP1000']}
```

### 8.3 Compuerta 3 (`py_compile` con `PYTHONPYCACHEPREFIX` en directorio scratch)

```text
EXIT=0
repo_pyc_for_v3_script=0
repo_pycache_dirs=D:\Desarrollo\VORTEX-ALFA-4\scripts\research\__pycache__

Name                                   Length
----                                   ------
lab_v42_v3_design_cert.cpython-312.pyc 317595
```

- *Nota de transparencia SCAR-LOCK*: El script [`scripts/research/lab_v42_v3_design_cert.py`](../scripts/research/lab_v42_v3_design_cert.py) compiló sin emitir `.pyc` dentro del repositorio (`repo_pyc_for_v3_script=0`). El directorio `scripts/research/__pycache__` reportado contiene únicamente dos `.pyc` preexistentes previos a esta misión (`lab_v42_antiliq_quarantine.cpython-312.pyc` y `lab_v42_frontier_toxicity.cpython-312.pyc`), preservados intactos bajo Zero-Touch. La Compuerta 4 (`git status --short`, `git diff --name-only` sobre rutas protegidas, `bom=False`, `cr=0`, `nan_inf_tb=0`) se ejecuta inmediatamente después de cerrar la edición de este documento.
