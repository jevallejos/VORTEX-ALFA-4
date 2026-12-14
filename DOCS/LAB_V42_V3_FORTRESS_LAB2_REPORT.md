# VORTEX-ALFA-4.2 — Fase 2B: `LAB_V42_V3_FORTRESS_LAB2` (88.72h Desduplicadas, `M1+M4`, `M3=OFF`)

> **Modo (`SCAR-LOCK` / `ZERO-PROD-TOUCH`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, `0` bytes en `src/`, `tests/`, `deploy/`, `Cargo.*`; `_scale_record_e8` corregido para preservar residuo MMR/bankruptcy fee en `IsolatedLiquidation` Compounded; `M3` congelado `UnitPrune=OFF`; `no_vault_violations=0`, `drift_zero_all=True`) | **Etiquetas Epistémicas**: `[EMPIRICAL_REAL]`, `[COUNTERFACTUAL_MODEL]`, `[BOUNDED_EV_MODEL]` | **Corte Vivo `V41_30H`**: `p=1,849` (`30.8172h`) | **Unión Disjunta `COMBINED_DEDUP_88H`**: **`88.7181h`** (`overlap_ns=0`, `gap_ns=0`) | **Separado (`V3_88H_FULL`)**: `88.7181h` (`p=5,323`) | **Multiple Testing**: `M_cum=368 -> 382` (`K_lab2=14`, `t_crit(368)=4.1959`, `t_crit(382)=4.2044`) | **Veredicto Frío**: **`RETAIN_UNTIL_GATE_72H`** (`Ganador=L2_E2_UP_REL60` — `A2.4 + UnitPrune (NoVault)`)

---

## 0. Partición Exacta del Reloj (`COMBINED_DEDUP_88H`) `[EMPIRICAL_REAL]`

| Segmento | Ventana UTC | Nanosegundos | Horas | Inclusión |
| --- | --- | ---: | ---: | --- |
| `V3_ONLY_PRE` | `2026-12-10 14:15:43 -> 2026-12-11 06:41:35` | `59,152,382,156,020` | `16.4312` | `V3_ONLY` |
| `OVERLAP_V40` | `2026-12-11 06:41:35 -> 2026-12-12 20:35:37` | `136,442,139,549,529` | `37.9006` | `V40_38H_B1` |
| `V3_ONLY_GAP` | `2026-12-12 20:35:37 -> 2026-12-13 00:08:16` | `12,758,627,404,829` | `3.5441` | `V3_ONLY` |
| `OVERLAP_V41` | `2026-12-13 00:08:16 -> 2026-12-14 06:57:18` | `110,942,033,626,195` | `30.8172` | `V41_30H` |
| `V3_ONLY_POST` | `2026-12-14 06:57:18 -> 2026-12-14 06:58:48` | `89,995,303,834` | `0.0250` | `V3_ONLY` |
| **Total `COMBINED_DEDUP_88H`** | `2026-12-10 14:15:43 -> 2026-12-14 06:58:48` | **`319,385,178,040,407`** | **`88.7181`** | **`overlap_ns=0, gap_ns=0`** |

---

## 1. `[EMPIRICAL_REAL]` Bloque A — Salud Viva `V41_30H` (`p=1,849`), `3` CycleFlush Reales en `M3` y Divergencia `M3CycleV1` vs `M3CycleV2`

| Check `V41_30H` | Valor Observado | Estado |
| --- | --- | :---: |
| Horizonte sellado (`V41_30H`) | `p = 1,849` (`30.8172h`, `run_id = v4_run_1797120496409377881`) | **PASS** |
| Drifts E8 (global / trade / regime) | `0` / `0` / `0` (`trade_eq_bad=0`) | **PASS** |
| Reconciliación `36/36` portafolios | `recon=36/36`, `wallet=36/36`, `mtm=36/36`, `upnl=36/36`, `cnt=36/36`, `fund_open=36/36` | **PASS** |
| Higiene JSONL & telemetría | `echo_zero=0`, `mid_cov=100.00%` (`232,974/232,974`), `corrupt=0`, `partial_tail=0`, `gt_seal=0`, `legacy=0` | **PASS** |
| Liquidaciones desde `29.82h` | `liqs_after_29_82h = 0` (total `V41_30H` Liqs = `32`) | **PASS** |
| `CycleFlush` reales & paridad V1/V2 | `cycle_flush_events=3`, `cycles_completed=3`, `M1/M4 V1==V2: True`, `M3 divergencia real: True` | **VERIFICADO** |

### 1.1 Los `3` Eventos Reales `cycle_flush` en `M3` (`V41_30H`) `[EMPIRICAL_REAL]`

| Brazo | Tier | Timestamp UTC (`el_h`) | `theta/r_c%` | `G_c$` | `L_mat$` | `NetPost$` | `VaultSweep$` | `RedsClosed` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `M3_CycleV1` | `Tier200` | `2026-12-14 04:22:42` (`28.24h`) | `15.00%` / `13.93%` | `+$2.25` | `$0.31` | `+$1.93` | `$0.97` | `1` (`babies=0`) |
| `M3_CycleV2` | `Tier200` | `2026-12-14 04:22:42` (`28.24h`) | `14.00%` / `13.93%` | `+$2.25` | `$0.31` | `+$1.93` | `$0.97` | `1` (`babies=0`) |
| `M3_CycleV1` | `Tier1000` | `2026-12-14 04:22:42` (`28.24h`) | `15.00%` / `14.58%` | `+$10.19` | `$1.49` | `+$8.70` | `$4.35` | `1` (`babies=0`) |

### 1.2 Divergencia Real `M3CycleV1` vs `M3CycleV2` por Tier (`V41_30H`) `[EMPIRICAL_REAL]`

| Tier | `Cycles V1/V2` | `theta V1/V2` | `FlushTr V1/V2` | `Vault$ V1/V2` | `Real$ V1/V2` | `MTM ΔW0$ V1/V2` | `ΔMTM (V2-V1)$` |
| --- | :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| `Tier100` | `0` / `0` | `1500bp` / `1600bp` | `0` / `0` | `$0.00` / `$0.00` | `+$1.10` / `+$1.10` | `+$0.55` / `+$0.55` | **`+$0.00`** |
| `Tier200` | `1` / `1` | `LOCKED_24H (reset)` / `LOCKED_24H (reset)` | `1` / `1` | `$0.97` / `$0.97` | `+$2.14` / `+$2.14` | `+$2.08` / `+$2.08` | **`+$0.00`** |
| `Tier1000` | `1` / `0` | `LOCKED_24H (reset)` / `1600bp` | `1` / `0` | `$4.35` / `$0.00` | `+$9.59` / `+$10.82` | `+$7.75` / `+$5.81` | **`-$1.94`** |
| `Tier2000` | `0` / `0` | `1500bp` / `1600bp` | `0` / `0` | `$0.00` / `$0.00` | `+$18.60` / `+$18.60` | `+$6.64` / `+$6.64` | **`+$0.00`** |

---

## 2. `[COUNTERFACTUAL_MODEL]` Fix `_scale_record_e8`, Matriz Completa `18` Brazos (`M1+M4`, `M3=OFF`) & Eje 1 Factorial

- **Fix contable `_scale_record_e8`**: En modo `Compounded`, toda `IsolatedLiquidation` escala `net_e8` directamente mediante `div_trunc(orig_net_e8 * c_eff_now, c_orig)` preservando el residuo exacto de margen (`MMR + bankruptcy fee`) y manteniendo `gross_e8 - fee_in_e8 - fee_out_e8 - funding_e8 == real_e8` y `drift_e8 == 0` al último E8.
- **Paridad `A2.4` base vs Lab 1**: En Lab 2, la base `A2.4` fija entrada `med_4h >= 72` y liberación `med_2h <= 40` (`R1`, `R2`, `R3`, Eje 1); `L2_E2_*_REL45` (`med_2h <= 45`) corresponde al umbral de liberación usado históricamente en Lab 1.

### 2.1 Matriz de `18` Brazos en `COMBINED_DEDUP_88H` (`M1+M4`, `taker_5 = 10.5 bps`) — `Fixed-Clip` y `Compounded` + `M3=OFF` Check

| Brazo | `FC ΔMTM$` | `EV(bp)` | `MaxDD%` | `Calmar` | `Liqs` | `UP` | `LockH` | `CP E_MTM$` | `CP ΔMTM$` | `M3 Δ$` | `Boot 95% CI (2k)` | `t_NW` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `R0_BENCH_V1_HYPER` | `+$0.00` | `+1.01` | `6.80%` | `0.74` | 27 | 0 | `0.0` | `+$293.70` | **`+$0.00`** | `+$0.00` | `[+$0.00, +$0.00]` | `+0.00` |
| `R1_V4_A24_CF_NOVLT` | `+$46.33` | `+1.46` | `4.65%` | `1.16` | 13 | 0 | `0.0` | `+$324.20` | **`+$30.50`** | `+$0.00` | `[-$243.43, +$470.03]` | `+0.24` |
| `R2_U_CAP5_M10_REF` | `+$67.01` | `+1.55` | `4.54%` | `1.20` | 16 | 57 | `768.6` | `+$347.65` | **`+$53.95`** | `+$0.00` | `[-$264.11, +$527.51]` | `+0.32` |
| `R3_U_CAP6_T12H_REF` | `+$1.02` | `+1.26` | `4.43%` | `1.05` | 16 | 33 | `842.0` | `+$279.94` | **`-$13.76`** | `+$0.00` | `[-$342.22, +$467.66]` | `+0.00` |
| `L2_E1_C5_T8_M10_PON` | `-$23.23` | `+1.16` | `4.54%` | `0.94` | 16 | 48 | `819.3` | `+$253.01` | **`-$40.69`** | `+$0.00` | `[-$365.94, +$443.52]` | `-0.11` |
| `L2_E1_C6_T8_M10_POFF` | `+$56.73` | `+1.51` | `4.47%` | `1.19` | 16 | 59 | `819.3` | `+$338.95` | **`+$45.24`** | `+$0.00` | `[-$268.70, +$507.17]` | `+0.28` |
| `L2_E1_C6_T8_M10_PON` | `-$25.70` | `+1.14` | `4.47%` | `0.94` | 16 | 50 | `861.5` | `+$252.48` | **`-$41.23`** | `+$0.00` | `[-$367.59, +$443.36]` | `-0.12` |
| `L2_E1_C5_T12_M10_POFF` | `-$29.36` | `+1.13` | `4.43%` | `0.92` | 16 | 45 | `762.8` | `+$248.42` | **`-$45.29`** | `+$0.00` | `[-$378.48, +$432.23]` | `-0.14` |
| `L2_E1_C5_T12_M10_PON` | `-$19.14` | `+1.17` | `4.43%` | `0.95` | 16 | 38 | `809.3` | `+$259.23` | **`-$34.47`** | `+$0.00` | `[-$369.53, +$440.77]` | `-0.09` |
| `L2_E1_C6_T12_M10_POFF` | `-$12.39` | `+1.20` | `4.43%` | `1.00` | 16 | 44 | `780.3` | `+$265.77` | **`-$27.94`** | `+$0.00` | `[-$357.45, +$449.13]` | `-0.06` |
| `L2_E1_C6_T12_M10_PON` | `-$2.17` | `+1.25` | `4.43%` | `1.03` | 16 | 37 | `824.9` | `+$276.75` | **`-$16.96`** | `+$0.00` | `[-$345.48, +$464.55]` | `-0.01` |
| `L2_E1_C5_T12_M125_POFF` | `-$34.86` | `+1.10` | `4.43%` | `0.90` | 16 | 43 | `766.8` | `+$244.27` | **`-$49.43`** | `+$0.00` | `[-$382.23, +$430.21]` | `-0.16` |
| `L2_E2_CF_REL45` | `+$63.88` | `+1.52` | `4.57%` | `1.24` | 13 | 0 | `0.0` | `+$339.55` | **`+$45.84`** | `+$0.00` | `[-$221.74, +$489.81]` | `+0.33` |
| `L2_E2_CF_REL55` | `+$88.14` | `+1.60` | `4.49%` | `1.35` | 13 | 0 | `0.0` | `+$373.64` | **`+$79.94`** | `+$0.00` | `[-$196.15, +$518.32]` | `+0.46` |
| `L2_E2_CF_REL60` | `+$89.73` | `+1.60` | `4.49%` | `1.35` | 13 | 0 | `0.0` | `+$374.30` | **`+$80.60`** | `+$0.00` | `[-$193.67, +$518.94]` | `+0.47` |
| `L2_E2_UP_REL45` | `+$83.02` | `+1.60` | `4.54%` | `1.26` | 16 | 58 | `765.8` | `+$359.82` | **`+$66.11`** | `+$0.00` | `[-$242.56, +$544.64]` | `+0.40` |
| `L2_E2_UP_REL55` | `+$103.20` | `+1.66` | `4.54%` | `1.33` | 16 | 58 | `767.9` | `+$386.91` | **`+$93.21`** | `+$0.00` | `[-$221.51, +$564.98]` | `+0.50` |
| `L2_E2_UP_REL60` | `+$104.21` | `+1.66` | `4.53%` | `1.33` | 16 | 58 | `767.9` | `+$387.95` | **`+$94.25`** | `+$0.00` | `[-$220.31, +$565.12]` | `+0.50` |

### 2.2 Eje 1 — Descomposición Factorial Pura (`m`, `pause_liq`, `T_start` + Rescates `BreakevenDecay 8h-12h`)

| Efecto Marginal | Celdas Fijas | Comparación | `ΔFC dMTM$` | `ΔCP dMTM$` | `ΔLiqs` | `ΔUP` | Rescates `BreakevenDecay` |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `m: 1.5x -> 1.0x` | CAP=6%, T=12h, pause_liq=ON | `R3_U_CAP6_T12H_REF` -> `L2_E1_C6_T12_M10_PON` | **`-$3.19`** | `-$3.19` | `+0` | `+4` | - |
| `m: 1.25x -> 1.0x` | CAP=5%, T=12h, pause_liq=OFF | `L2_E1_C5_T12_M125_POFF` -> `L2_E1_C5_T12_M10_POFF` | **`+$5.50`** | `+$4.15` | `+0` | `+2` | - |
| `pause_liq: ON -> OFF` | CAP=5%, T=8h, m=1.0x | `L2_E1_C5_T8_M10_PON` -> `R2_U_CAP5_M10_REF` | **`+$90.25`** | `+$94.64` | `+0` | `+9` | - |
| `pause_liq: ON -> OFF` | CAP=6%, T=8h, m=1.0x | `L2_E1_C6_T8_M10_PON` -> `L2_E1_C6_T8_M10_POFF` | **`+$82.43`** | `+$86.47` | `+0` | `+9` | - |
| `pause_liq: ON -> OFF` | CAP=5%, T=12h, m=1.0x | `L2_E1_C5_T12_M10_PON` -> `L2_E1_C5_T12_M10_POFF` | **`-$10.22`** | `-$10.81` | `+0` | `+7` | - |
| `pause_liq: ON -> OFF` | CAP=6%, T=12h, m=1.0x | `L2_E1_C6_T12_M10_PON` -> `L2_E1_C6_T12_M10_POFF` | **`-$10.22`** | `-$10.98` | `+0` | `+7` | - |
| `T_start: 8h -> 12h` | CAP=5%, m=1.0x, pause_liq=OFF | `R2_U_CAP5_M10_REF` -> `L2_E1_C5_T12_M10_POFF` | **`-$96.38`** | `-$99.24` | `+0` | `-12` | BE(8-12h)=4 (+$3.53), BE(>=8h)=10, TP(8-12h)=4 |
| `T_start: 8h -> 12h` | CAP=5%, m=1.0x, pause_liq=ON | `L2_E1_C5_T8_M10_PON` -> `L2_E1_C5_T12_M10_PON` | **`+$4.09`** | `+$6.22` | `+0` | `-10` | BE(8-12h)=4 (+$3.53), BE(>=8h)=8, TP(8-12h)=4 |
| `T_start: 8h -> 12h` | CAP=6%, m=1.0x, pause_liq=OFF | `L2_E1_C6_T8_M10_POFF` -> `L2_E1_C6_T12_M10_POFF` | **`-$69.12`** | `-$73.18` | `+0` | `-15` | BE(8-12h)=4 (+$3.65), BE(>=8h)=14, TP(8-12h)=4 |
| `T_start: 8h -> 12h` | CAP=6%, m=1.0x, pause_liq=ON | `L2_E1_C6_T8_M10_PON` -> `L2_E1_C6_T12_M10_PON` | **`+$23.53`** | `+$24.27` | `+0` | `-13` | BE(8-12h)=4 (+$3.65), BE(>=8h)=12, TP(8-12h)=4 |

- **Nota física `T_start: 8h -> 12h`**: Preserva `4` rescates gratuitos de `BreakevenDecay` entre `8h` y `12h` y mejora `V41_30H`, mientras que `V3_ONLY` domina el delta agregado porque `T_start=8h` con `pause_liq=OFF` poda un zombi profundo en la ventana `8h..12h` antes de que exceda el cap de `5%/6%`.

---

## 3. Eje 2 — Sensibilidad de Salida del Escudo `A2.4` (`med_2h <= {40, 45, 55, 60}`) `[COUNTERFACTUAL_MODEL]`

> Ancla UnitPrune seleccionada deterministamente entre `R2 + 8` de Eje 1: **`R2_U_CAP5_M10_REF`**.

| Familia | Brazo (`med_2h <=`) | `A2.4 Blk` | `TP Sac (Resc.)` | `V40_38H_B1` (`Δ vs 40`) | `V41_30H` (`Liqs`) | `V3_ONLY` | `COMBINED FC` (`Δ`) | `COMBINED CP` | `Ex-ED/RV$` | `V3_88H_FULL` (Sep.) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CycleFlush (NoVault) | `R1_V4_A24_CF_NOVLT` (`<=40`) | 1,972 | 1,925 (`+0` vs 40) | `-$94.72` (`+$0.00`) | `+$171.59` (`Lq=0`) | `-$30.55` | **`+$46.33`** (`+$0.00`) | `+$30.50` | `+$10.36` | `+$367.44` |
| CycleFlush (NoVault) | `L2_E2_CF_REL45` (`<=45`) | 1,859 | 1,812 (`+113` vs 40) | `-$87.48` (`+$7.24`) | `+$171.59` (`Lq=0`) | `-$20.24` | **`+$63.88`** (`+$17.55`) | `+$45.84` | `+$10.36` | `+$386.32` |
| CycleFlush (NoVault) | `L2_E2_CF_REL55` (`<=55`) | 1,722 | 1,676 (`+249` vs 40) | `-$74.53` (`+$20.19`) | `+$171.59` (`Lq=0`) | `-$8.92` | **`+$88.14`** (`+$41.82`) | `+$79.94` | `+$8.62` | `+$418.32` |
| CycleFlush (NoVault) | `L2_E2_CF_REL60` (`<=60`) | 1,697 | 1,651 (`+274` vs 40) | `-$74.47` (`+$20.25`) | `+$172.73` (`Lq=0`) | `-$8.54` | **`+$89.73`** (`+$43.40`) | `+$80.60` | `+$8.62` | `+$417.45` |
| UnitPrune (R2_U_CAP5_M10_REF) | `R2_U_CAP5_M10_REF` (`<=40`) | 1,972 | 1,953 (`+0` vs 40) | `-$118.51` (`+$0.00`) | `+$143.68` (`Lq=0`) | `+$41.85` | **`+$67.01`** (`+$0.00`) | `+$53.95` | `+$31.84` | `+$393.11` |
| UnitPrune (R2_U_CAP5_M10_REF) | `L2_E2_UP_REL45` (`<=45`) | 1,859 | 1,839 (`+114` vs 40) | `-$112.82` (`+$5.69`) | `+$143.68` (`Lq=0`) | `+$52.16` | **`+$83.02`** (`+$16.00`) | `+$66.11` | `+$30.29` | `+$412.13` |
| UnitPrune (R2_U_CAP5_M10_REF) | `L2_E2_UP_REL55` (`<=55`) | 1,722 | 1,703 (`+250` vs 40) | `-$105.70` (`+$12.82`) | `+$143.68` (`Lq=0`) | `+$65.21` | **`+$103.20`** (`+$36.18`) | `+$93.21` | `+$24.47` | `+$430.54` |
| UnitPrune (R2_U_CAP5_M10_REF) | `L2_E2_UP_REL60` (`<=60`) | 1,697 | 1,678 (`+275` vs 40) | `-$105.63` (`+$12.88`) | `+$144.24` (`Lq=0`) | `+$65.60` | **`+$104.21`** (`+$37.20`) | `+$94.25` | `+$23.90` | `+$441.02` |

---

## 4. Eje 3 — Autopsia Trade-a-Trade de Liquidaciones Extra & Duelo Final 3-Way (`L2_E2_UP_REL60`)

### 4.1 Autopsia Forense de Liquidaciones Extra en `L2_E2_UP_REL60` y `R2_U_CAP5_M10_REF` Evitadas por `R1_V4_A24_CF_NOVLT` `[COUNTERFACTUAL_MODEL]`

| Segmento | Brazo | Tier | `trade_id` | Símbolo / Lado | `entry -> liq` (UTC) | `hold_h` | `liq_loss$` | Motivo Evitación `R1` | Motivo `L2_E2_UP_REL60` | Motivo `R2` |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | --- | --- | --- |
| `V3_ONLY_PRE` | `M1_HiVol` | `Tier500` | `2583` | `ZETAUSDT Long` | `2026-12-11 01:04:08 -> 2026-12-13 01:38:21` | `48.57h` | `-$10.42` | CycleFlushV1@2026-12-12 19:31:46 (r_c=31.41%,theta=32.00%,net=-8.68) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:1979m(max=$5.62) | uPnL>CAP(5%):455m | cost@Tstart=12.53%(min=11.20%) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:1979m(max=$5.62) | uPnL>CAP(5%):455m | cost@Tstart=12.53%(min=11.20%) |
| `V3_ONLY_PRE` | `M1_HiVol` | `Micro64` | `3123` | `ZETAUSDT Long` | `2026-12-11 03:03:01 -> 2026-12-14 00:21:27` | `69.31h` | `-$4.40` | CycleFlushV1@2026-12-13 09:03:47 (r_c=34.31%,theta=35.00%,net=-2.67) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:2001m(max=$0.76) | uPnL>CAP(5%):1677m | cost@Tstart=7.38%(min=6.64%) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:2001m(max=$0.76) | uPnL>CAP(5%):1677m | cost@Tstart=7.38%(min=6.64%) |
| `V3_ONLY_PRE` | `M1_HiVol` | `Tier200` | `3124` | `ZETAUSDT Long` | `2026-12-11 03:03:01 -> 2026-12-14 00:21:27` | `69.31h` | `-$13.63` | CycleFlushV1@2026-12-13 12:40:47 (r_c=33.99%,theta=35.00%,net=-6.01) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:3678m(max=$1.75) | cost@Tstart=7.38%(min=6.64%) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:3678m(max=$1.75) | cost@Tstart=7.38%(min=6.64%) |

#### Liquidaciones Extra en `V3_88H_FULL` (Separado) `[COUNTERFACTUAL_MODEL]`

| Segmento | Brazo | Tier | `trade_id` | Símbolo / Lado | `hold_h` | `liq_loss$` | Motivo `R1` | Motivo `L2_E2_UP_REL60` | Motivo `R2` |
| --- | --- | --- | ---: | --- | ---: | ---: | --- | --- | --- |
| `V3_ONLY_PRE` | `M1_HiVol` | `Micro64` | `2083` | `ZETAUSDT Long` | `48.63h` | `-$1.29` | CycleFlushV1@2026-12-12 23:43:46 (r_c=34.90%,theta=35.00%,net=-1.07) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:1134m(max=$0.77) | uPnL>CAP(5%):1304m | cost@Tstart=13.91%(min=12.45%) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:1134m(max=$0.77) | uPnL>CAP(5%):1304m | cost@Tstart=13.91%(min=12.45%) |
| `V3_ONLY_PRE` | `M1_HiVol` | `Micro64` | `3123` | `ZETAUSDT Long` | `69.31h` | `-$4.40` | CycleFlushV1@2026-12-12 23:43:46 (r_c=34.90%,theta=35.00%,net=-2.41) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:2424m(max=$0.77) | uPnL>CAP(5%):1254m | cost@Tstart=7.38%(min=6.64%) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:2424m(max=$0.77) | uPnL>CAP(5%):1254m | cost@Tstart=7.38%(min=6.64%) |
| `V3_ONLY_PRE` | `M1_HiVol` | `Tier200` | `3124` | `ZETAUSDT Long` | `69.31h` | `-$13.63` | CycleFlushV1@2026-12-13 11:34:47 (r_c=34.75%,theta=35.00%,net=-9.53) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:2976m(max=$2.42) | uPnL>CAP(5%):702m | cost@Tstart=7.38%(min=6.64%) | `IsolatedLiquidation`: age<8h:480m | pay_debt>0:2995m(max=$2.42) | uPnL>CAP(5%):683m | cost@Tstart=7.38%(min=6.64%) |

### 4.2 Duelo Final 3-Way (`M1+M4`, `taker_5 = 10.5 bps` + Sensibilidad 4 Fricciones) `[COUNTERFACTUAL_MODEL]` / `[BOUNDED_EV_MODEL]`

| Finalista | `FC ΔMTM$ (EV)` | `CP E_MTM$ / ΔMTM$` | `DD% / Cal` | `Liqs (V40/V41/V3o)` | `UP/CF` | `Ex-ED/RV$` | `LOSO (ED/RV/Top1)` | `Splits (V40/V41/V3o)` | `V3_88H_FULL` (Sep.) | `CI95(2k) / t_NW` | `SlotH_Freed` `[BOUNDED_EV]` |
| --- | ---: | ---: | ---: | :---: | :---: | ---: | --- | --- | --- | --- | ---: |
| `R0_BENCH_V1_HYPER` | `+$0.00` (`+1.01bp`) | `+$293.70` / **`+$0.00`** | `6.80%` / `0.74` | 27 (`6/9/12`) | 0 / 10 | `+$0.00` | `+$0.00` / `+$0.00` / `+$0.00` (`1000PEPEUSDT`) | `+$0.00` / `+$0.00` / `+$0.00` | `+$0.00` (CP `+$0.00`) | `[+$0.00, +$0.00]` / `t=+0.00` | `+0.0h` |
| `L2_E2_CF_REL60` | `+$89.73` (`+1.60bp`) | `+$374.30` / **`+$80.60`** | `4.49%` / `1.35` | 13 (`3/0/10`) | 0 / 10 | `+$8.62` | `-$10.25` / `+$108.60` / `-$10.25` (`EDENUSDT`) | `-$74.47` / `+$172.73` / `-$8.54` | `+$417.45` (CP `+$432.56`) | `[-$193.67, +$518.94]` / `t=+0.47` | `+237.4h` |
| `L2_E2_UP_REL60` | `+$104.21` (`+1.66bp`) | `+$387.95` / **`+$94.25`** | `4.53%` / `1.33` | 16 (`3/0/13`) | 58 / 0 | `+$23.90` | `+$4.23` / `+$123.88` / `+$4.23` (`EDENUSDT`) | `-$105.63` / `+$144.24` / `+$65.60` | `+$441.02` (CP `+$445.80`) | `[-$220.31, +$565.12]` / `t=+0.50` | `+607.2h` |

#### Sensibilidad 4 Fricciones en Finalistas (`maker_0 2.0bp / taker_0 5.5bp / taker_5 10.5bp / taker_10 15.5bp`)

| Finalista | Vista | `maker_0 (2.0bp)` | `taker_0 (5.5bp)` | `taker_5 (10.5bp)` | `taker_10 (15.5bp)` |
| --- | --- | ---: | ---: | ---: | ---: |
| `R0_BENCH_V1_HYPER` | `fixed_clip` | `+$0.00` (`+$287.18`) | `+$0.00` (`+$286.12`) | `+$0.00` (`+$284.61`) | `+$0.00` (`+$283.09`) |
| `R0_BENCH_V1_HYPER` | `compounded` | `+$0.00` (`+$296.43`) | `+$0.00` (`+$295.31`) | `+$0.00` (`+$293.70`) | `+$0.00` (`+$292.10`) |
| `L2_E2_CF_REL60` | `fixed_clip` | `+$89.70` (`+$376.88`) | `+$89.71` (`+$375.83`) | `+$89.73` (`+$374.33`) | `+$89.74` (`+$372.83`) |
| `L2_E2_CF_REL60` | `compounded` | `+$80.59` (`+$377.03`) | `+$80.59` (`+$375.90`) | `+$80.60` (`+$374.30`) | `+$80.60` (`+$372.70`) |
| `L2_E2_UP_REL60` | `fixed_clip` | `+$108.69` (`+$395.86`) | `+$106.76` (`+$392.87`) | `+$104.21` (`+$388.82`) | `+$107.04` (`+$390.13`) |
| `L2_E2_UP_REL60` | `compounded` | `+$99.03` (`+$395.47`) | `+$97.20` (`+$392.51`) | `+$94.25` (`+$387.95`) | `+$91.41` (`+$383.50`) |

- **Monotonicidad de fricción (`friction_monotonicity_all = False`)**: `11/36` pares mostraron saltos discretos en umbrales de `prune_debt`/`CycleFlush`: `L2_E1_C5_T8_M10_PON|fixed_clip, L2_E1_C6_T8_M10_POFF|compounded, L2_E1_C6_T8_M10_POFF|fixed_clip, L2_E1_C6_T8_M10_PON|compounded, L2_E1_C6_T8_M10_PON|fixed_clip, L2_E2_UP_REL45|fixed_clip, L2_E2_UP_REL55|fixed_clip, L2_E2_UP_REL60|fixed_clip, R2_U_CAP5_M10_REF|fixed_clip, R3_U_CAP6_T12H_REF|compounded, R3_U_CAP6_T12H_REF|fixed_clip`.
- **`[BOUNDED_EV_MODEL]` Capacidad liberada y monotonicidad**: `SlotH_Freed` (`+237.4h` `L2_E2_CF_REL60` / `+607.2h` `L2_E2_UP_REL60`) se reporta estrictamente como cota de capacidad liberada sin inyectar trades sintéticos ni ficticios; los saltos discretos en `fixed_clip` ocurren cuando mayor fricción de salida desplaza por `1` pulso el cruce de `prune_debt` en el Payback Lock (`compounded` en el ganador `L2_E2_UP_REL60` mantiene monotonicidad estricta=True across las 4 fricciones).
- **Invariantes**: `drift_zero_all=True`, `no_vault_violations=0`, `m3_frozen_violations=0`, `double_prune_violations=0`, `realized_sum_mismatches=0`.

### 4.3 Veredicto Estadístico Frío Determinista (`M_cum = 382`, `t_crit(382) = 4.2044` / `t_crit(368) = 4.1959`)

- **`L2_E2_CF_REL60`**: `S1(Holm+CI>0)=False`, `S2(3/3 splits>0)=False`, `S3(V3_88H_FULL CP>=0)=True`, `S4(LOSO>0)=False`, `S5(Safety+M3=OFF)=True`.
- **`L2_E2_UP_REL60`**: `S1(Holm+CI>0)=False`, `S2(3/3 splits>0)=False`, `S3(V3_88H_FULL CP>=0)=True`, `S4(LOSO>0)=True`, `S5(Safety+M3=OFF)=True`.

- **Arquitectura ganadora para nuevo V3 (`M1FortressV3` / `M4FortressV3`, `M3=OFF`)**: **`L2_E2_UP_REL60`** (`A2.4 + UnitPrune (NoVault)`), Veredicto = **`RETAIN_UNTIL_GATE_72H`**.

---

## 5. Certificación `--self-test` (`14/14 PASS`) & Trazabilidad

| # | Self-Test | Estado |
| ---: | --- | :---: |
| 1 | `1. Dimensional exactness (5%=1.6406%, 6%=1.9688%) & Tier200 short vector` | **PASS** |
| 2 | `2. Payback Lock hard block & ramp wait_start_ts_ns reset at t_payoff` | **PASS** |
| 3 | `3. Payback multiplier retention (1.0x/1.25x/1.5x) & pause_liq isolation` | **PASS** |
| 4 | `4. MANDATORY FIX: _scale_record_e8 Compounded IsolatedLiquidation residual & drift==0` | **PASS** |
| 5 | `5. No-Vault conservation (vault==0, drift==0) & liq_debt -> prune_debt priority` | **PASS** |
| 6 | `6. V3_HYPER_1200 strict decoupling (PruneAntiStub never alters prune_debt)` | **PASS** |
| 7 | `7. Baby Immunity (<30m & >-250bp), T_start 8h vs 12h BreakevenDecay rescue @ 10h` | **PASS** |
| 8 | `8. CONV8H p=2 exact Fractions & A2.4 release monotonicity (40->45->55->60)` | **PASS** |
| 9 | `9. M3 SCAR-LOCK invariant (UnitPrune=OFF across all candidates)` | **PASS** |
| 10 | `10. Multiple-testing budget (M_cum=368->382, K_lab2=14, t_crit exact)` | **PASS** |
| 11 | `11. Real-data parity (V41_30H p=1849, V3_88H p=5323, V40 3179/11, 88.72h dedup)` | **PASS** |
| 12 | `12. Strict friction monotonicity (maker_0 < taker_0 < taker_5 < taker_10)` | **PASS** |
| 13 | `13. Future-mutation causality (A2.4 40/45/55/60, V3_HYPER_1200)` | **PASS** |
| 14 | `14. Self-AST & hygiene audit (UTF-8 no-BOM, LF-only, 0 net, 0 symbol literals)` | **PASS** |

| Concepto | Descripción | Ubicación |
| --- | --- | --- |
| `div_trunc` | i128 truncating division toward zero | `scripts/research/lab_v42_v3_fortress_lab2.py:233` |
| `notional_e8` | Exact E8 notional div_trunc(px * qty, E8) | `scripts/research/lab_v42_v3_fortress_lab2.py:241` |
| `cost_eval_e8` | Conservative 5.5bp Taker unrealized exit cost | `scripts/research/lab_v42_v3_fortress_lab2.py:282` |
| `compute_shield_flags` | Causal A2.4 shield (sig4h >= 72, release <= {40,45,55,60}) | `scripts/research/lab_v42_v3_fortress_lab2.py:1848` |
| `_scale_record_e8` | Compounded scaling preserving IsolatedLiquidation MMR/bankruptcy residual | `scripts/research/lab_v42_v3_fortress_lab2.py:3150` |
| `UnitPruneLedgerE8.apply_non_unitprune_close` | No-Vault gain cascade & pause_liq debt tracking | `scripts/research/lab_v42_v3_fortress_lab2.py:3048` |
| `UnitPruneLedgerE8.apply_unit_prune` | UnitPrune Payback Lock & prune_debt update | `scripts/research/lab_v42_v3_fortress_lab2.py:3078` |
| `simulate_arm_on_cut` | Chronological 1m grid simulator (CycleFlush V1 / UnitPrune) | `scripts/research/lab_v42_v3_fortress_lab2.py:3544` |
| `evaluate_lab2_matrix` | 18-arm x 4-cut x 4-friction x 2-view evaluator (M3=OFF) | `scripts/research/lab_v42_v3_fortress_lab2.py:4852` |
| `audit_v41_30h_integrity` | V41_30H 36/36 reconciliation, 3 M3 CycleFlushes & V1 vs V2 audit | `scripts/research/lab_v42_v3_fortress_lab2.py:2103` |
| `analyze_eje1_factorials` | Eje 1 pure factorial decomposition (m, pause_liq, T_start + BE) | `scripts/research/lab_v42_v3_fortress_lab2.py:5258` |
| `analyze_eje2_shield_release` | Eje 2 A2.4 release threshold sensitivity (40/45/55/60) | `scripts/research/lab_v42_v3_fortress_lab2.py:5360` |
| `run_eje3_liq_autopsy` | Eje 3 trade-by-trade extra liquidation forensic autopsy | `scripts/research/lab_v42_v3_fortress_lab2.py:5480` |
| `build_eje3_duel_and_verdict` | Eje 3 3-way duel & deterministic promotion gates S1..S5 | `scripts/research/lab_v42_v3_fortress_lab2.py:5618` |
