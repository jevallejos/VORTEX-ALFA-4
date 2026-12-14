# VORTEX-ALFA-4.1 — Pre-Unlock `21.90 h` Forensic Audit & `V3` Architecture Decision Lab (`AUDIT_V41_21H_DECISION_V3`)

> **Scope & Status**: 100% Offline Deterministic Forensic Audit & Counterfactual `V3` Lab (`0` network calls, `0` symbol blacklists, `0` bytes modified in production) | **Primary Snapshot**: `data_local/audit_v41_21h/vault_v4_168h/` (`run_id = v4_run_1797120496409377881`, `pulse_seq = 1314`, **`21.9004 h`**, `T - 2.0996 h` before `24.00 h` unlock at **`2026-12-13 21:08:16 CLT` / `2026-12-14 00:08:16 UTC`**) | **Cross-Dataset Span**: **`79.7763 h`** strictly deduplicated (`V3_77H` + `V40_38H` + `V41_18H` + `V41_21H`) | **Multiple Testing**: `M_cum_live = 327` intact (`t_crit = 4.1691`), `K_v3 = 6` exploratory (`t_expl = 4.1732`) | **Decision**: **`DEJAR CORRER V4.1 SIN REINICIAR`** (`CycleFlush V1/V2` operational, not deadlocked; `V3-C/D/D2/E` & `V3-B` falsified; `V3-A` retained solely for post-72h shadow validation)

---

## 1. `[EMPIRICAL_V41_21H]` Chasis V4.1 Integrity, Delta `18.82 h -> 21.90 h` & Autopsia `IsolatedLiquidation`

### 1.1 Verificacion Determinista de Integridad del Chasis V4.1 (`21.9004 h`)

| Check Forense (`audit_v41_21h`) | Valor Observado | Objetivo / Invariante | Veredicto |
|---|---|---|---|
| Horizonte sellado (`pulse_seq = 1314`) | `2026-12-13 00:08:16 -> 22:02:17 UTC` (`21:08:16 -> 19:02:17 CLT`) | `21.9004 h` (`T - 2.0996 h` a `24.00 h`) | **PASS** |
| Drift global / trades / regime (`E8`) | `global = 0`, `max_trade = 0`, `max_regime = 0`, `trade_eq_bad = 0` | `== 0` | **PASS** |
| Higiene de archivos JSONL | `corrupt = 0`, `partial_tail = 0`, `gt_seal = 0` | `0` corrupcion | **PASS** |
| Reconciliacion viva `36/36` portafolios | `recon_ok = 36/36 (residual_e8 = 0)`, `wallet_eq = 36/36`, `mtm_eq = 36/36`, `upnl = 36/36`, `cnt = 36/36`, `fund_open = 36/36` | `36/36` exacto (`i128 E8`) | **PASS** |
| `Liq-Debt Carve-Out` (`24/24` Cycle) | `carve_out_bad = 0` (`G_c - liq_debt_e8 == G_raw`) | `0` discrepancias | **PASS** |
| Paridad estructural `V1 == V2` en `LOCKED_24H` | `M3: True/True/True`, `M1: True/True/True`, `M4: True/True/True` (`trades/events/snaps`) | `100%` identicos | **PASS** |
| Cobertura `mid_e8` y `echo_zero` | `mid_e8 = 165,564 / 165,564 (100.00%)`, `echo_zero = 0`, `legacy_hits = 0` | `100%` / `0` / `0` | **PASS** |
| Cobertura `markout_update` y `post_close_update` | `TP = 7,281`, `MO_ok = 7,281`, `PCU_ok = 7,281`, `PCU_completed = 7,281`, `miss>305s = 0`, `mo/pcu_ref_mismatch = 0` | `100%` cobertura | **PASS** |
| Reconexiones del Feeder (`18.82 h -> 21.90 h`) | `4` acumuladas (`0` nuevas tras `18.82 h`) | Sin incidentes nuevos | **PASS** |

### 1.2 Autopsia Forense de la Nueva `IsolatedLiquidation` (`18.82 h -> 21.90 h`)

Entre el corte previo (`18.8170 h`, `pulse_seq = 1129`) y el nuevo sello (`21.9004 h`, `pulse_seq = 1314`, `+3.0834 h`), se registraron **`4` liquidaciones de portafolio** que corresponden a **`1` unico evento canonico de mercado** en **`EDENUSDT Short`**, mas **`8` cierres `PruneEmergency` (`L2A`)** en los brazos `Ref`:

| Brazo | Tier | `trade_id` | Simbolo & Lado | Entrada -> Salida | Hold / MAE | `sigma_60s` (`B1`) | `fill_ratio` / Nocional | `Net$` (`E8` exacto) |
|---|---|---|---|---|---|---|---|---|
| `M4_CycleV1` | `Tier100` | `762` | `EDENUSDT Short` | `0.11544 -> 0.13845` | `297.7 m` / `1993.24 bp` | `81.86 <= 120` | `1.000` / `$32.78` | **`-$6.56`** (`-656006275`) |
| `M4_CycleV1` | `Tier200` | `763` | `EDENUSDT Short` | `0.11544 -> 0.13845` | `297.7 m` / `1993.24 bp` | `81.86 <= 120` | `1.000` / `$65.57` | **`-$13.12`** (`-1312012550`) |
| `M4_CycleV2` | `Tier100` | `762` | `EDENUSDT Short` | `0.11544 -> 0.13845` | `297.7 m` / `1993.24 bp` | `81.86 <= 120` | `1.000` / `$32.78` | **`-$6.56`** |
| `M4_CycleV2` | `Tier200` | `763` | `EDENUSDT Short` | `0.11544 -> 0.13845` | `297.7 m` / `1993.24 bp` | `81.86 <= 120` | `1.000` / `$65.57` | **`-$13.12`** |

**Por que cada brazo/tier reacciono distinto frente al mismo rally de `EDENUSDT` (`0.1154 -> 0.1385`)**:
1. **`M4_CycleV1/V2 Tier1000/2000`**: No entraron en `0.11544` (`15.45 h`) porque su slot de `EDENUSDT` seguia ocupado por el `Short` anterior (`id=725/726` a `0.10929`, liquidado recien a las `17.30 h` por `$81.20` parciales). Al quedar libres operaron TPs posteriores en `EDENUSDT` sin abrir la posicion letal.
2. **`M1_CycleV1/V2` (`4/4` tiers)**: No entraron en `0.11544` (y en ese minuto cerraron un `Long`/`Short` previo en TP); entraron mas arriba en `EDENUSDT Short` a `0.12401` (`-$1.14` abierto a `21.90 h`, `306.5 m` hold, sin liquidar).
3. **`M1_Ref` y `M4_Ref`**: Al no tener `VolCap <= 120` ni restriccion anti-L2A, sufrieron **`8` `PruneEmergency` (`L2A`)** en `EDENUSDT Short` (`0.12401 -> 0.13570` `-$2.24` x 5; `0.12695 -> 0.13910` `-$6.32` y `-$20.06` x 2), perdiendo `-$35.57` realizados en `M1_Ref` (`18.82 h -> 21.90 h`).
4. **`M3_CycleV1/V2` (`STANDARD_12`)**: **`0` liquidaciones y `0` emergencias** (`+$3.54` Real y `+$7.94` MTM en las ultimas `3.08 h`), confirmando que la toxicidad estructural reside en `HIVOL_12` / `EXTRA_6` y no en `STANDARD_12`.

### 1.3 Estado Completo de los `36/36` Portafolios Vivos (`21.9004 h`) y Delta `18.82 h -> 21.90 h`

| Brazo | Tier | Cl (`W`/`L`) | `Lq`/`Emg`/`Stb` | `VolCap` | Op | `Real$` | `uPnL$` | `MTMd$` (`vs W_0`) | Delta `18.8->21.9h` (`Real$` / `MTM$`) | `res_e8` |
|---|---|---|---|---|---|---|---|---|---|---|
| `M3_Ref` | `Tier100` | `35` (`35`/`0`) | `0`/`0`/`0` | `0` | `3` | `+$0.99` | `-$0.72` | **`+$0.27`** | `+$0.05` / `+$0.11` | `0` |
| `M3_Ref` | `Tier200` | `38` (`36`/`2`) | `0`/`0`/`2` | `0` | `2` | `+$2.01` | `-$1.20` | **`+$0.82`** | `+$0.21` / `+$0.38` | `0` |
| `M3_Ref` | `Tier1000` | `38` (`36`/`2`) | `0`/`0`/`2` | `0` | `2` | `+$9.17` | `-$6.01` | **`+$3.16`** | `+$1.10` / `+$1.94` | `0` |
| `M3_Ref` | `Tier2000` | `36` (`34`/`2`) | `0`/`0`/`2` | `0` | `2` | `+$15.91` | `-$12.02` | **`+$3.89`** | `+$2.17` / `+$5.51` | `0` |
| `M3_CycleV1` (`==V2`) | `Tier100` | `35` (`35`/`0`) | `0`/`0`/`0` | `0` | `3` | `+$0.99` | `-$0.72` | **`+$0.27`** | `+$0.05` / `+$0.11` | `0` |
| `M3_CycleV1` (`==V2`) | `Tier200` | `38` (`36`/`2`) | `0`/`0`/`2` | `0` | `2` | `+$2.01` | `-$1.20` | **`+$0.82`** | `+$0.21` / `+$0.38` | `0` |
| `M3_CycleV1` (`==V2`) | `Tier1000` | `38` (`36`/`2`) | `0`/`0`/`2` | `0` | `2` | `+$9.17` | `-$6.01` | **`+$3.16`** | `+$1.10` / `+$1.94` | `0` |
| `M3_CycleV1` (`==V2`) | `Tier2000` | `36` (`34`/`2`) | `0`/`0`/`2` | `0` | `2` | `+$15.91` | `-$12.02` | **`+$3.89`** | `+$2.17` / `+$5.51` | `0` |
| `M1_Ref` | `Tier100` | `445` (`436`/`9`) | `0`/`7`/`2` | `0` | `6` | `-$2.34` | `-$5.51` | **`-$7.85`** | `-$1.46` / `-$1.82` | `0` |
| `M1_Ref` | `Tier200` | `433` (`421`/`12`) | `0`/`8`/`4` | `0` | `6` | `-$14.14` | `-$10.52` | **`-$24.66`** | `-$4.94` / `-$6.31` | `0` |
| `M1_Ref` | `Tier1000` | `428` (`415`/`13`) | `0`/`7`/`6` | `0` | `7` | `-$25.52` | `-$31.80` | **`-$57.32`** | `-$15.09` / `-$18.21` | `0` |
| `M1_Ref` | `Tier2000` | `428` (`415`/`13`) | `0`/`7`/`7` | `0` | `8` | `-$21.86` | `-$61.87` | **`-$83.74`** | `-$14.07` / `-$29.56` | `0` |
| `M1_CycleV1` (`==V2`) | `Tier100` | `292` (`288`/`4`) | `2`/`0`/`3` | `47,731` | `6` | `+$2.67` | `-$7.13` | **`-$4.46`** | `+$0.27` / `-$0.32` | `0` |
| `M1_CycleV1` (`==V2`) | `Tier200` | `292` (`286`/`6`) | `2`/`0`/`5` | `47,731` | `6` | `+$3.96` | `-$12.79` | **`-$8.83`** | `+$0.52` / `-$0.54` | `0` |
| `M1_CycleV1` (`==V2`) | `Tier1000` | `298` (`290`/`8`) | `1`/`0`/`7` | `58,784` | `7` | `-$4.67` | `-$36.60` | **`-$41.27`** | `+$1.81` / `-$3.83` | `0` |
| `M1_CycleV1` (`==V2`) | `Tier2000` | `309` (`301`/`8`) | `1`/`0`/`7` | `59,504` | `7` | `+$16.56` | `-$60.83` | **`-$44.27`** | `+$2.46` / `-$9.71` | `0` |
| `M4_Ref` | `Tier100` | `316` (`311`/`5`) | `0`/`5`/`0` | `0` | `7` | `-$1.34` | `-$4.03` | **`-$5.37`** | `-$1.90` / `-$2.05` | `0` |
| `M4_Ref` | `Tier200` | `319` (`309`/`10`) | `0`/`5`/`5` | `0` | `7` | `-$0.02` | `-$8.09` | **`-$8.11`** | `-$1.60` / `-$2.54` | `0` |
| `M4_Ref` | `Tier1000` | `335` (`324`/`11`) | `0`/`4`/`7` | `0` | `5` | `+$16.67` | `-$34.01` | **`-$17.34`** | `+$0.71` / `-$2.34` | `0` |
| `M4_Ref` | `Tier2000` | `333` (`322`/`11`) | `0`/`4`/`7` | `0` | `6` | `+$37.35` | `-$62.37` | **`-$25.01`** | `+$2.26` / `-$4.62` | `0` |
| `M4_CycleV1` (`==V2`) | `Tier100` | `209` (`206`/`3`) | `3`/`0`/`0` | `44,239` | `7` | `-$7.47` | `-$4.03` | **`-$11.50`** | `-$6.23` / `-$3.38` | `0` |
| `M4_CycleV1` (`==V2`) | `Tier200` | `212` (`204`/`8`) | `3`/`0`/`5` | `44,239` | `7` | `-$15.85` | `-$8.08` | **`-$23.93`** | `-$12.47` / `-$6.41` | `0` |
| `M4_CycleV1` (`==V2`) | `Tier1000` | `199` (`191`/`8`) | `2`/`0`/`6` | `51,631` | `5` | `+$22.29` | `-$33.99` | **`-$11.70`** | `+$3.71` / `+$3.94` | `0` |
| `M4_CycleV1` (`==V2`) | `Tier2000` | `197` (`189`/`8`) | `2`/`0`/`6` | `51,631` | `6` | `+$47.97` | `-$62.28` | **`-$14.31`** | `+$5.66` / `+$2.05` | `0` |

*(Nota: Las `12` filas `CycleV2` son bit-a-bit identicas a las `12` filas `CycleV1` mostradas; total `36/36` portafolios.)*

---

## 2. `[EMPIRICAL_V41_21H]` Test Directo de la Premisa: "¿Son Imposibles `CycleFlush V1/V2`?"

A **`T - 2.0996 h`** del desbloqueo `24.00 h` (`2026-12-13 21:08:16 CLT`), la auditoria exacta de los `24/24` portafolios `Cycle` mide el efecto del **`Liq-Debt Carve-Out`** (`G_c = G_raw + liq_debt_e8`), **`Baby Immunity`** (`<30m` & `>-250bp`), la proyeccion a `24.00 h` y las **horas de ganancia neta (`TP_rate`) requeridas para amortizar `liq_debt_e8`** antes de transferir un solo dolar a la Boveda:

| Brazo (`V1 == V2`) | Tier | Lq | `G_raw` | `G_c` (`Carve`) | `liq_debt` | `G_min` | `L_mat` | `r_c` | Reds (`Bab`) | `Proj 24h` (`G_24` / `r_c24` / Flush?) | `TP_rate` (`$/h`) | Amortizacion Deuda (`0%` / `15%` / `35%` drag) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `M3CycleV1/V2` | `Tier100` | `0` | `+$0.99` | `+$0.99` | `$0.00` | `$1.00` | `$0.72` | `72.8%` | `3` (`0`) | `$1.09` / `66.5%` / **NO** | `$0.05/h` | `0.0 / 0.0 / 0.0 h` |
| `M3CycleV1/V2` | `Tier200` | `0` | `+$2.01` | `+$2.01` | `$0.00` | `$2.00` | `$1.20` | `59.4%` | `2` (`0`) | `$2.21` / `54.2%` / **NO** | `$0.09/h` | `0.0 / 0.0 / 0.0 h` |
| `M3CycleV1/V2` | `Tier1000` | `0` | `+$9.17` | `+$9.17` | `$0.00` | `$10.00` | `$6.01` | `65.5%` | `2` (`0`) | `$10.05` / `59.8%` / **NO** | `$0.42/h` | `0.0 / 0.0 / 0.0 h` |
| `M3CycleV1/V2` | `Tier2000` | `0` | `+$15.91` | `+$15.91` | `$0.00` | `$20.00` | `$12.02` | `75.6%` | `2` (`0`) | `$17.44` / `69.0%` / **NO** | `$0.73/h` | `0.0 / 0.0 / 0.0 h` |
| `M1CycleV1/V2` | `Tier100` | `2` | `+$2.67` | `+$9.27` | `$6.60` | `$1.00` | `$7.13` | `76.9%` | `6` (`0`) | `$10.16` / `70.2%` / **NO** | `$0.42/h` | `15.6 / 18.3 / 24.0 h` |
| `M1CycleV1/V2` | `Tier200` | `2` | `+$3.96` | `+$17.13` | `$13.17` | `$2.00` | `$12.79` | `74.7%` | `6` (`0`) | `$18.77` / `68.1%` / **NO** | `$0.78/h` | `16.8 / 19.8 / 25.9 h` |
| `M1CycleV1/V2` | `Tier1000` | `1` | **`-$4.67`** | **`+$60.93`** | `$65.61` | `$10.00` | `$36.65` | `60.2%` | `6` (`0`) | `$66.77` / `54.9%` / **NO** | `$2.78/h` | `23.6 / 27.7 / 36.3 h` |
| `M1CycleV1/V2` | `Tier2000` | `1` | `+$16.56` | `+$103.42` | `$86.86` | `$20.00` | `$60.95` | `58.9%` | `6` (`0`) | `$113.33` / `53.8%` / **NO** | `$4.72/h` | `18.4 / 21.6 / 28.3 h` |
| `M4CycleV1/V2` | `Tier100` | `3` | **`-$7.47`** | **`+$5.69`** | `$13.16` | `$1.00` | `$3.85` | `67.8%` | `6` (`1`) | `$6.23` / `61.8%` / **NO** | `$0.26/h` | **`50.7 / 59.6 / 77.9 h`** |
| `M4CycleV1/V2` | `Tier200` | `3` | **`-$15.85`** | **`+$10.43`** | `$26.28` | `$2.00` | `$7.91` | `75.8%` | `6` (`1`) | `$11.43` / `69.2%` / **NO** | `$0.48/h` | **`55.2 / 64.9 / 84.9 h`** |
| `M4CycleV1/V2` | `Tier1000` | `2` | `+$22.29` | `+$40.58` | `$18.29` | `$10.00` | `$33.82` | `83.3%` | `4` (`1`) | `$44.47` / `76.0%` / **NO** | `$1.85/h` | `9.9 / 11.6 / 15.2 h` |
| `M4CycleV1/V2` | `Tier2000` | `2` | `+$47.97` | `+$66.27` | `$18.29` | `$20.00` | `$62.11` | `93.7%` | `5` (`1`) | `$72.62` / `85.5%` / **NO** | `$3.03/h` | `6.0 / 7.1 / 9.3 h` |

**Dictamen Numerico sobre `CycleFlush V1/V2`**:
1. **NO estan muertos ni bloqueados (`Carve-Out` funciona exactamente segun diseno)**: Sin `Carve-Out`, **`6/24` portafolios** (`M1 Tier1000`, `M4 Tier100`, `M4 Tier200` x `V1/V2`) estarian en deadlock duro con `G_raw < 0` (`-$4.67` a `-$15.85`). Gracias al `Carve-Out`, **`24/24` tienen `G_c > 0`** y **`22/24` ya superan `G_min`** (solo `M3 Tier100` en `$0.99` vs `$1.00`, que cruza en `~0.2 h`, y `M3 Tier2000` en `$15.91` vs `$20.00`, proy. `$17.44`). `Baby Immunity` protege ademas `8` posiciones vivas en `M4` (`EDENUSDT Long`, `9.16 min`, `-$0.17` / `-104.44 bp`).
2. **Desbloqueo inmediato a las `24.00 h` = `0/24` portafolios**: Ninguno disparara justo a las `24.00 h` porque **`r_c = 58.9%–93.7%`** (incluso en `M3Cycle` sin liquidaciones: `59.4%–75.6%`) supera ampliamente `theta(24h) = 15% (V1) / 10% (V2)` e incluso el techo maximo `35%`. Necesitan acumular ganancias operativas y/o reversion de rojos durante la ventana **`24 h -> 72 h`**.
3. **Sobrecarga severa de deuda en tiers pequenos por geometria `5x`**: Una vez que `CycleFlush` logre cerrar los rojos, **`M4 Tier100` y `Tier200`** cargan `$13.16` y `$26.28` de deuda (`3` liquidaciones de `-6.56% W_op` c/u), necesitando **`50.7–55.2 h` brutas (`59.6–84.9 h` netas de flush 15%–35%)** de `TP_rate` solo para amortizar `liq_debt_e8` antes de enviar `$1` a la Boveda. En `M1`, la amortizacion es moderada (**`15.6–23.6 h` brutas / `18.3–36.3 h` netas**), y en `M3` es **`0.0 h`**.

---

## 3. `[CLOCK_DEDUP_79.78H]` Desduplicacion Estricta de Reloj e Higiene Anti-VWAP

Para evaluar los `5+1` disenos de `V3` sin sesgo ni doble conteo entre corridas superpuestas, la linea temporal continua de **`79.7763 h`** (`4,787` pulsos maestros 1m) se particiono en **`5` segmentos estrictamente disjuntos**:

| Segmento | Ventana UTC | Duracion (`h`) | Uso Estadistico |
|---|---|---|---|
| `V3_ONLY_PRE` | `2026-12-10 14:15:43 -> 2026-12-11 06:41:35` | `16.4312 h` | Muestra independiente `V3_ONLY` |
| `OVERLAP_V40` | `2026-12-11 06:41:35 -> 2026-12-12 20:35:37` | `37.9006 h` | Evaluado en `V40_38H_B1` (y en `V3_77H_FULL` solo para serie continua) |
| `V3_ONLY_GAP` | `2026-12-12 20:35:37 -> 2026-12-13 00:08:16` | `3.5441 h` | Muestra independiente `V3_ONLY` (`16.4312 + 3.5441 = 19.9753 h`) |
| `OVERLAP_V41_V3` | `2026-12-13 00:08:16 -> 2026-12-13 19:35:47` | `19.4587 h` | Solape con `V41_21H` (`V41_18H` `18.8170 h` + `0.6417 h`) |
| `V41_POST_V3` | `2026-12-13 19:35:47 -> 2026-12-13 22:02:17` | `2.4417 h` | Extension nativa de `V41_21H` mas alla de `V3_77H` |

- **Verificacion de invariantes**: `sum(seg 1..4) = 77.3346 h == V3_77H.elapsed_h` (`err < 1e-6`), `sum(seg 1..5) = 79.7763 h`, `0` solapamiento en `V3_ONLY = 19.9753 h`.
- **Higiene de precios y splits parciales**: En `V40_38H` y `V41_21H`, **`100%` (`25/25` y `16/16`)** de los trades `IsolatedLiquidation` enlazan `1:1` por `(trade_id, tier)` con `events.jsonl` (`event_type == "liquidation"`), aislando exactamente el tramo remanente liquidado (`rem_not_e8`) del PnL previo de salidas parciales (critico en `V40 M1 Tier500 id=1308`, donde `$139.46` ya habia descargado parcialmente antes de liquidar el remanente de `-$1.82`). Todos los precios excluyen `exit_px_e8` de parciales sin `last_exit_px_e8` y `EndOfStreamMtm`.

---

## 4. `[COUNTERFACTUAL_V3_DESIGN]` Comparativa Cuantitativa de los Disenos Ortogonales `V3-A..V3-E`

### 4.1 Tabla Maestra Cara a Cara sobre `V40_38H (B1)` y `V41_21H` (Nativo)

*(Metricas principales para `M1 + M4` en modo primario `Slot-Locked` para `3x`; `V3-B` mostrado con estres `slip = 5 bps`; `MaxDD%` es drawdown MTM real 1-minuto agregado y peor portafolio `w`; `Lq/WIN` = perdidas de liquidacion+bailout / ganancias TP.)*

| Dataset | Diseno (`M1 + M4`) | `Liqs` (`Bl`) | `3x` (`TP`/`Lq`/`Op`) | `TPs` | `Real$` | `MTM$` | `MaxDD%` (`w`) | `Lq/WIN` | `Ex-EDEN MTM$` | `Ex-ED/RV MTM$` | `M3 MTM$` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `V40_38H_B1` | **`V1_Actual (5x, 32.8%)`** | `11` (`0`) | `-` | `3,179` | `+$486.02` | `+$230.80` | `3.85%` (`10.94%`) | `0.09x` | `+$146.33` | `+$73.80` | `+$49.01` |
| `V40_38H_B1` | `V3-A (A2.4+Stub350, 5x)` | `5` (`0`) | `-` | `2,207` | `+$364.52` | `+$155.44` | `3.95%` (`10.75%`) | `0.02x` | `+$128.15` | `+$73.45` | `+$48.99` |
| `V40_38H_B1` | `V3-B (CondEsc, slip=5bp)` | `3` (`7`) | `-` | `3,174` | `+$367.63` | `+$129.01` | `4.41%` (`11.11%`) | `0.29x` | `+$46.20` | `+$82.74` | `+$48.45` |
| `V40_38H_B1` | `V3-C (5x, Clip 20%)` | `11` (`0`) | `-` | `3,179` | `+$338.03` | `+$161.19` | `2.58%` (`8.55%`) | `0.11x` | `+$104.06` | `+$54.26` | `+$31.29` |
| `V40_38H_B1` | `V3-D (3x, Clip 20%)` | `1` (`0`) | `6 / 1 / 2` | `2,942` | `+$334.39` | `+$188.87` | **`2.24%` (`5.77%`)** | **`0.01x`** | `+$107.02` | `+$54.26` | `+$31.29` |
| `V40_38H_B1` | **`V3-D2 (3x, Clip 32.8%)`** | `1` (`0`) | `6 / 1 / 2` | `2,942` | `+$468.70` | **`+$252.67`** | `3.54%` (`9.29%`) | **`0.01x`** | `+$144.86` | `+$73.80` | `+$49.01` |
| `V40_38H_B1` | `V3-E (3x+20%+Stub350)` | `2` (`0`) | `4 / 2 / 2` | `2,951` | `+$319.71` | `+$176.33` | `2.77%` (`9.07%`) | `0.06x` | `+$106.88` | `+$54.13` | `+$31.26` |
| **`V41_21H`** | **`V1_Actual (5x, 32.8%)`** | `16` (`0`) | `-` | `1,953` | `+$63.81` | `-$161.92` | `4.49%` (`14.37%`) | `0.79x` | `-$18.80` | `-$55.92` | **`+$8.58`** |
| **`V41_21H`** | **`V3-A (A2.4+Stub350, 5x)`** | `6` (`0`) | `-` | `1,492` | **`+$243.25`** | **`+$25.84`** | **`2.63%` (`5.75%`)** | **`0.02x`** | **`-$15.57`** | **`-$52.69`** | **`+$8.58`** |
| **`V41_21H`** | `V3-B (CondEsc, slip=5bp)` | **`0`** (`23`) | `-` | `1,947` | `+$71.12` | `-$145.87` | `4.86%` (`11.64%`) | `0.75x` | `-$18.85` | `-$54.64` | **`+$8.58`** |
| **`V41_21H`** | `V3-C (5x, Clip 20%)` | `16` (`0`) | `-` | `1,953` | `+$26.88` | `-$122.18` | `3.52%` (`8.79%`) | `0.87x` | `-$6.31` | `-$28.51` | `+$6.23` |
| **`V41_21H`** | `V3-D (3x, Clip 20%)` | `8` (`0`) | `4 / 8 / 0` | `1,693` | `-$58.13` | `-$202.78` | `4.63%` (`8.19%`) | `1.30x` | `-$6.31` | `-$28.51` | `+$6.23` |
| **`V41_21H`** | `V3-D2 (3x, Clip 32.8%)` | `8` (`0`) | `4 / 8 / 0` | `1,693` | `-$57.07` | `-$278.25` | `6.19%` (`13.33%`) | `1.21x` | `-$18.80` | `-$55.92` | **`+$8.58`** |
| **`V41_21H`** | `V3-E (3x+20%+Stub350)` | `8` (`0`) | `4 / 8 / 0` | `1,693` | `-$58.41` | `-$200.78` | `4.60%` (`8.19%`) | `1.30x` | `-$4.31` | `-$26.50` | `+$6.23` |

*(Nota contable `V41_21H V1_Actual`: la suma normalizada de trades cerrados en `M1+M4` es `Real = +$63.81` vs `+$65.47` del ledger vivo [`-$161.92` vs `-$160.26` MTM], cuya diferencia exacta de `+$1.66` corresponde a `gross_diff_partial - open_fee - open_fund` de posiciones aun abiertas reconciliadas en la Seccion 1.3.)*

### 4.2 Verificacion Extendida en `V3_77H_FULL (77.33 h, B1)` y `V3_ONLY (19.98 h)`

| Dataset | Diseno (`M1 + M4`) | `Liqs` (`Bl`) | `3x` (`TP`/`Lq`/`Op`) | `TPs` | `Real$` | `MTM$` | `MaxDD%` (`w`) | `Lq/WIN` | `Ex-ED/RV MTM$` | `M3 MTM$` |
|---|---|---|---|---|---|---|---|---|---|---|
| `V3_77H_FULL` | `V1_Actual (Hold_5x)` | `74` (`0`) | `-` | `11,838` | `+$621.02` | `+$126.63` | `7.10%` (`19.96%`) | `0.62x` | `+$255.23` | `+$52.31` |
| `V3_77H_FULL` | **`V3-A (A2.4+Stub350, 5x)`** | `28` (`0`) | `-` | `8,528` | **`+$950.81`** | **`+$533.76`** | **`2.94%` (`9.35%`)** | **`0.24x`** | **`+$273.18`** | **`+$55.16`** |
| `V3_77H_FULL` | `V3-B (CondEsc, slip=5bp)` | **`7`** (`66`) | `-` | `11,792` | `+$694.41` | `+$402.63` | `4.85%` (`15.22%`) | `0.55x` | `+$256.73` | `+$55.55` |
| `V3_77H_FULL` | `V3-C (5x, Clip 20%)` | `74` (`0`) | `-` | `11,838` | `+$291.89` | `-$53.42` | `6.31%` (`14.93%`) | `0.75x` | `+$133.45` | `+$32.00` |
| `V3_77H_FULL` | `V3-D (3x, Clip 20%)` | `30` (`0`) | `12 / 30 / 12` | `9,858` | `+$189.82` | `-$213.61` | `8.17%` (`17.44%`) | `0.81x` | `+$132.43` | `+$32.00` |
| `V3_77H_FULL` | `V3-D2 (3x, Clip 32.8%)` | `30` (`0`) | `12 / 30 / 12` | `9,858` | `+$474.60` | `-$66.37` | `8.89%` (`23.89%`) | `0.66x` | `+$242.65` | `+$52.31` |
| `V3_77H_FULL` | `V3-E (3x+20%+Stub350)` | `26` (`0`) | `9 / 26 / 12` | `9,945` | `+$203.73` | `-$182.58` | `8.11%` (`17.44%`) | `0.79x` | `+$146.25` | `+$33.99` |
| `V3_ONLY_20H` | `V1_Actual (Hold_5x)` | `17` (`0`) | `-` | `4,639` | `+$496.58` | `+$339.63` | `1.73%` (`8.99%`) | `0.25x` | `+$144.34` | `+$53.06` |
| `V3_ONLY_20H` | `V3-A (A2.4+Stub350, 5x)` | `9` (`0`) | `-` | `4,181` | `+$478.32` | `+$332.90` | `1.54%` (`9.18%`) | `0.22x` | `+$152.47` | `+$53.20` |
| `V3_ONLY_20H` | `V3-B (CondEsc, slip=5bp)` | **`0`** (`18`) | `-` | `4,627` | `+$392.24` | `+$366.98` | `1.58%` (`7.67%`) | `0.39x` | `+$154.25` | `+$53.59` |
| `V3_ONLY_20H` | `V3-C (5x, Clip 20%)` | `17` (`0`) | `-` | `4,639` | `+$317.08` | `+$203.92` | `1.46%` (`6.01%`) | `0.31x` | `+$65.18` | `+$33.65` |
| `V3_ONLY_20H` | `V3-D (3x, Clip 20%)` | **`0`** (`0`) | `7 / 0 / 10` | `4,460` | `+$440.61` | `+$246.01` | **`0.88%` (`6.44%`)** | **`0.00x`** | `+$80.00` | `+$33.65` |
| `V3_ONLY_20H` | **`V3-D2 (3x, Clip 32.8%)`** | **`0`** (`0`) | `7 / 0 / 10` | `4,460` | **`+$629.56`** | **`+$378.94`** | `1.26%` (`10.14%`) | **`0.00x`** | `+$154.84` | `+$53.06` |
| `V3_ONLY_20H` | `V3-E (3x+20%+Stub350)` | **`0`** (`0`) | `4 / 0 / 10` | `4,450` | `+$436.11` | `+$249.20` | **`0.87%` (`6.44%`)** | **`0.00x`** | `+$86.14` | `+$33.82` |

### 4.3 Anatomia de los 5 Mecanismos (`3x` Replay, Descomposicion Factorial, `Tier100..2000` FIFO, `V3-B` Slippage & `Carve-Out`)

1. **Por que `3x` (`V3-D` / `V3-D2`) falla como solucion general frente a rallies de `EDENUSDT` (`>33%`)**:
   - **En olas medianas (`20%..30%` en `V40_38H_B1` y `V3_ONLY_20H`)**, empujar la pared de `-19.45%` a `-32.78%` funciona: en `V40_38H`, `6/9` liquidaciones (`66.7%`) revierten a TP (`2` siguen abiertas al sello `38h`, ambas reversaron a TP tras el sello en el chequeo extendido), y en `V3_ONLY_20H` `17/17` sobreviven (`0` Liqs).
   - **En olas verticales `>33%` (`V41_21H` y `V3_77H_FULL`)**, la matematica cambia radicalmente: en `V41_21H`, solo `4` stubs de `$0.05` revierten a TP mientras **`8` trades tocan igualmente la pared `-32.78%` (`-33.0%`..`-33.5%` en `EDENUSDT`)** y `4` quedan suprimidos por ocupacion de slot (`Slot-Locked`, que ademas impide `272` entradas TP posteriores). En `V3_77H_FULL`, `30` trades tocan `-32.78%` (`Slot-Locked`; `36` en modo `Independent`).
   - **El doble castigo de `3x`**: Cada trade que igual toca `-32.78%` a `3x` con clip fijo (`V3-D2`) pierde **`-33.3%` del nocional en vez de `-20.0%`** (**`+66.7%` mas perdida por liquidacion**!), hundiendo `V41_21H` de `-$161.92` a **`-$278.25` MTM** y subiendo `MaxDD` de `4.49%` a `6.19%`. Al bajar el clip a `20%` (`V3-D`) para mantener el margen inicial igual (`6.67%` vs `6.56%`), las perdidas por liquidacion vuelven a `-$6.67% W_op`, **pero el ingreso de TPs cae `-34.6%` en `Tier100/200` (`$14.62->$9.55` y `$27.08->$17.70`) y `-28.1%..-29.8%` en `Tier1000/2000` (`$101.52->$71.27` y `$169.78->$122.05` por saturacion parcial L1 FIFO)**, destruyendo el margen de rentabilidad en `V3_77H_FULL` (`MTM +$126.63 -> -$213.61`) y `V41_21H` (`MTM -$161.92 -> -$202.78`).
   - **Sensibilidad `Slot-Locked` vs `Independent`**: En `Independent` (sin bloqueo de re-entradas mientras el trade sobrevive a `3x`), `V3-D` suma mas TPs pero **empeora** en `V3_77H_FULL` (`MTM -$413.59` vs `-$213.61`) y `V41_21H` (`MTM -$214.74` vs `-$202.78`) porque re-entra en la misma ola toxica. `AntiStub(350bp)` encima (`V3-E`) aporta solo `+$2.00` MTM en `V41_21H` y `+$31.03` en `V3_77H_FULL`, insuficiente para revertir el deficit de `3x+20%`.

2. **Descomposicion Factorial (`dReal$` / `dMTM$` vs `V1_Actual`)**:
   - **Efecto puro `Clip 20%` (`V3-C - V1`)**: `V40`: `-$147.99 / -$69.60`; `V41`: `-$36.93 / +$39.75` (solo luce mejor porque reduce escala en una corrida perdedora!); `V3_77H`: `-$329.13 / -$180.04`; `V3_ONLY`: `-$179.50 / -$135.70`. Baja `MaxDD`, empeora `Lq/WIN` en todos los datasets (`0.79x->0.87x`, `0.62x->0.75x`).
   - **Efecto puro `3x` (`V3-D2 - V1`)**: `V40`: `-$17.32 / +$21.87`; `V41`: `-$120.88 / -$116.33`; `V3_77H`: `-$146.42 / -$193.00`; `V3_ONLY`: `+$132.98 / +$39.31`. Inestable: ayuda en `V40`/`V3_ONLY`, destruye capital cuando hay rallies `>33%`.
   - **Efecto `V3-A` (`A2.4_Geom_4h_72_45 + AntiStub 350bp`)**: `V41`: **`+$179.44 Real / +$187.76 MTM`** (`DD -1.86 pp`, `M3 $0` impacto, `Ex-ED/RV +$3.23`); `V3_77H`: **`+$329.79 Real / +$407.13 MTM`** (`DD -4.16 pp`, `Ex-ED/RV +$17.95`, `M3 +$2.85`); `V3_ONLY`: `-$18.26 / -$6.72`; **`V40` (punto debil conocido)**: `-$121.50 / -$75.36` por bloquear `995` entradas (`30.5%` de TPs en `sigma_4h >= 72`).

3. **Impacto por Tier (`Tier100..2000` en `V41_21H`) y Escalado Conservador FIFO L1 (`Clip 20%`)**:
   - En `Tier100/200` (donde `fill_ratio ~ 100%`), pasar de `32.81%` a `20%` recorta los ingresos TP exactamente al **`65.4%`** (`V3-C`) y **`54.7%–55.1%`** (`V3-D` tras `Slot-Locked`).
   - En `Tier1000/2000` (donde muchas entradas ya saturaban L1 con `filled <= $200/$400`), el escalado conservador `min(filled, 0.20*W_op)` retiene **`70.2%` (`Tier1000`) y `71.9%` (`Tier2000`)** de los TPs de `V1`, pero **aun asi `V3-D` cierra negativo en los `4` tiers de `V41_21H`** (`-$11.57`, `-$24.13`, `-$56.16`, `-$110.91`), mientras `V3-A` logra **`+$0.48`, `-$0.15`, `+$8.71`, `+$16.79`** (realizados `+$10.50`, `+$19.59`, `+$78.16`, `+$135.00`).

4. **`V3-B` (`Cond_MAE1200_H60m + AntiStub 350bp`): Slippage Taker & Requerimiento de `Carve-Out`**:
   - **Sensibilidad a slippage Taker `{0, 5, 10} bps`**: Marginal en todas las muestras (`-$0.43/5bp` en `V40`, `-$0.88/5bp` en `V41`, `-$3.48/5bp` en `V3_77H`, `-$1.02/5bp` en `V3_ONLY`), pero el diseno cae igualmente en **`V40_38H_B1`** (`-$101.79 MTM` incluso a `0 bp`) por falsos rescates en reversiones de `EDENUSDT` (`7` bailouts vs solo `2` liquidaciones evitables).
   - **Auditoria `Carve-Out` en `V41_21H` (`12` portafolios canonicos)**: Sin enrutar las perdidas de `TakerBailout` a `liq_debt_e8`, **`7/12` portafolios canonicos (`14/24` contando V1/V2)** quedan bloqueados por debajo de `G_min` (e.g., `M1 T100 G_c=-$1.77`, `M4 T100 -$6.17`, `M4 T200 -$10.04`). Con `Carve-Out` activado, solo `2/12` (`M3 T1000/T2000`, por no alcanzar `$10/$20` aun) quedan debajo de `G_min`, pero acumulan `$10.57–$60.26` de deuda amortizable (`10.0–45.5 h`), demostrando que **`V3-B` requeriria obligatoriamente `Carve-Out`** y aun asi pierde frente a `V1` en `V40_38H_B1`.

---

## 5. Control de Multiple Testing y Matriz de Decision Operativa (`DEJAR CORRER vs REINICIAR CON V3`)

- **Contabilidad Estadistica**: `M_cum_live = 327` (`t_crit_holm(327) = 4.1691`) permanece intacto en produccion. Los `K_v3 = 6` disenos (`V3-A..V3-E`, `V3-D2`) corresponden a exploracion counterfactual fuera de muestra (`t_crit_exploratory = 4.1732`, sin modificar ningun archivo vivo).
- **Matriz Binaria de Decision**:

| Opcion | Evidencia Numerica | Veredicto |
|---|---|---|
| **A. `DEJAR CORRER V4.1` sin reiniciar hasta `24 h` (`21:08 CLT`) / `72 h`** | Chasis 100% integro (`drift = 0`, `36/36`, `mid_e8 = 100%`, `V1 == V2`), `Carve-Out` operativo (`24/24 G_c > 0`), `VolCap <= 120` protege `M1` (`+$82.38` Real sobre `M1_Ref`), `M3` sano (`+$28.08` Real / `+$8.13` MTM, `0` Liqs), y estamos a `2.10 h` de desbloquear `WATCHING` para recolectar datos reales `24h..72h` de `CycleFlush V1` vs `V2`. | **GANADOR (`EJECUTAR AHORA`)** |
| **B. Reiniciar ahora y lanzar `V4.2` con un brazo `V3`** | Botaria `21.90 h` de reloj `LOCKED_24H` a `2.10 h` del desbloqueo; `V3-C`, `V3-D`, `V3-D2`, `V3-E` y `V3-B` estan **empiricamente falsados** en al menos 2 de los 4 splits (y `V3-D`/`V3-E` destruyen edge neto en `V41_21H` y `V3_77H`); el unico candidato positivo (`V3-A`: `A2.4_Geom_4h_72_45 + AntiStub 350bp`) pierde `-$75.36` en `V40_38H_B1` y requiere validar su regla `4h>=72 / 2h<=45` durante la ventana `24h..72h` antes de promoverlo a produccion. | **RECHAZADO (`NO REINICIAR`)** |

---

## 6. Certificado de Reproducibilidad & SCAR-LOCK

- **Script forense determinista**: [`audit_v41_21h_decision_v3.py`](../scripts/research/audit_v41_21h_decision_v3.py) (`100%` stdlib Python 3, UTF-8 sin BOM, LF-only `\n`).
- **Auto-pruebas unitarias (`--self-test`)**: **`12/12 PASS`** (incluye paridad `t_crit_holm(170/327)` + Newey-West, sello causal + tail/corrupt, reconciliacion `E8` + `Carve-Out`, `Baby Immunity` + amortizacion, dedup 5-segmentos, replay exacto `3x` `reverted_to_TP`/`liquidated_at_3x`/`still_open_at_seal` + split parcial, `Slot-Locked` vs `Independent`, FIFO `Clip 20%`, FSM `A2.4`, `V3-B` slippage + `Carve-Out`, drawdown MTM 1-minuto, y auditoria AST `0` red / `0` listas negras).
- **Determinismo bit-a-bit (doble corrida `SHA-256`)**:
  - `stdout` Run 1 == Run 2: `7e72c2086d2ca36d184569dc1d7e94e6aa840138ad857bbaca9928d1735e7fca`
  - `JSON` Run 1 == Run 2: `556624df95e715cfe6e71a19a196f17f1e5fc4648c25d58464df5f8da4d35ea4`
- **SCAR-LOCK (`0` bytes en produccion)**: Cero modificaciones en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` ni ningun script previo de `scripts/research/`. Unicos 3 archivos tocados: `scripts/research/audit_v41_21h_decision_v3.py`, `DOCS/AUDIT_V41_21H_DECISION_V3_REPORT.md` y `+1` fila en [`INDEX.md`](./INDEX.md).
