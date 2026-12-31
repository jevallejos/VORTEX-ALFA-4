# VORTEX-ALFA-4.4 — Ejercicio Exploratorio de Arquitectura `177.89 h` (Poda, `Core_Cap4`, Universo, Matriz & SRE)

> **Epistemic Gate**: `STAGE1_EXPLORATORY_177H_EXERCISE | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True` | **Corte Oficial**: `2027-01-11 01:01 CLT` (`432 h`) | **Produccion**: `sniper-tokio-4` **`NO-TOUCH`** | **CANONICAL_SHA256**: `711ced80284b3fd4` (`711ced80284b3fd4bd5c8d3ad4fdb84f0281c2412676f9da79dac9278f28c68f`) | **run_id**: `v4_run_1798084901130496975` (`v4.3.1`) | **uptime_h**: `177.89h` (`pulse_seq=10,673`) | **drift_e8**: `0` (`64/64`) | **truncated_tail**: `0` (`0` mid-corrupt)

> **Etiquetas Epistemicas (separacion estricta)**: `[EMPIRICAL_REAL_177H]` `[EXACT_REACCOUNTING_E8]` `[COUNTERFACTUAL_E8]` `[MODEL_PROXY]` `[INFERENCE]`.

## 1. Veredicto del Ejercicio (`~177.89 h`, `K = 0`, Solo Ejercicio Exploratorio) + Delta `166h -> 177h` (`UNIUSDT Short`, Liqs, `DROP_M4_FULL`)

> **Mandatory Gate**: `STAGE1_EXPLORATORY_177H_EXERCISE | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True`

- **Veredicto Frio `[EMPIRICAL_REAL_177H]` + `[INFERENCE]`**: **`0/288`** duelos `opt1_177h` (`max|t_NW6|=1.4820`), **`0`** candidatos `m3m5_177h` (`max|t_NW6|=2.0268`) y **`0`** pares `v15_177h` (`max|t_NW6|=1.9146`) superan `t_crit=4.1806`. **`sniper-tokio-4`** permanece **100% `NO-TOUCH`** hasta el corte oficial **`2027-01-11 01:01 CLT`** (`432h`, faltan `254.11h`); `promotion_forbidden_lt_432h=True` (`K=0`, `M_cum_live=344`).
- **Sintesis 5 Ejes**: (1) **Delta `166h->177h`**: `+10` liqs (`59->69`, `100% M4 STRK Short`, `M3=0/M5=0`), `+0` ciclos (`292`), `UNIUSDT Short` **`37/37 STILL_OPEN_RIGHT_CENSORED`** (`liq_risk $2,128.32`); (2) **Cuadrante & Clones**: `Q2_CD12H` (`+$216.30` vs Q1, `TP_Sac=1.27%`, evita `3/3` cadenas `M3Ref UNI`) lidera; `Ref_Pure` vs `V2_NoCycle` es redundante en `M3/M5` (`volcap120_direct=$0.00`); (3) **`Core_Cap4` (`4L/4S`)**: **FALLA `TP_Sac <= 4.0%`** en todo corte (`12.33%` M3M5, `-$135.28`); (4) **Universos**: `M3_Opt11` mejora `N_eff_eig` y E2 (`+$120.18` estatico / `+$114.29` causal), `M5_L5Clean` limpia `AAVE/OP < $5k`; (5) **Scorecard & SRE**: `MATRIX_2X4_8` #1 `68.98` / `MATRIX_2X3_6` #2 `65.63` / `MATRIX_3X3_9` #3 `19.78`; `168h` **`HEALTHY_EMPIRICAL_RECLAIM_PROVEN`**, `web` **`ANON_LEAK_WATCH_BELOW_MAX`** (`action_required=False`).

| Integridad & Paridad (`[EMPIRICAL_REAL_177H]` / `[EXACT_REACCOUNTING_E8]`) | Valor Verificado | Estado |
|---|---|---|
| `portfolios_reconciled` / `real_tiers` | `64/64` / `4` tiers (`Tier100/Tier200/Tier1000/Tier2000`) | `exact_e8_64_pass=True` |
| `pulse_seq` / `uptime_h` (`uptime_secs`) | `10,673` / `177.89h` (`640,393 s`, split `p5327`) | `run_id=v4_run_1798084901130496975` (`v4.3.1`) |
| `drift_e8` / `truncated_tail` / `corrupt_mid` | `0` E8 / `0` / `0` | `41,701` tr / `1,411,626` ev (`0` corrupcion) |
| Paridad Runners (`V15` / `Opt1` / `M3M5`) | `v15 12/12=True` (`diff=0`); `opt1 60/60=True`, `E0>=E1>=E2=True`; `m3m5 m4_excl=0` | `all_ok=True` (`0` pasan `t_crit=4.1806`) |

| Runner Congelado `177h` | Relpath | `pulse_seq` | `uptime_h` | `drift_e8` | `SHA-256` (`[EXACT_REACCOUNTING_E8]`) |
|---|---|---:|---:|---:|---|
| `Vault15 Simple` (`v15_177h`) | `data_local/audit_v431_177h/lab_v44_vault15_simple_177h_results.json` | `10,673` | `177.8869h` | `0` | `30f974265665f109` (`30f974265665f10968a5aac327363f6c3dc7270be1817c45e95ee8c60a80827b`) |
| `Option 1 Deep` (`opt1_177h`) | `data_local/audit_v431_177h/lab_v44_opt1_deep112_177h_results.json` | `10,673` | `177.8869h` | `0` | `cfd4379050b7d01e` (`cfd4379050b7d01ea636295248fef0264a92b9af8248c964683189e320ecd233`) |
| `M3/M5 Defenses` (`m3m5_177h`) | `data_local/audit_v431_177h/lab_v44_m3m5_defenses_177h_results.json` | `10,673` | `177.8869h` | `0` | `24b7d989c27285d2` (`24b7d989c27285d242425efb1ed4ffff7d6aff62af57402eae0b8f8428460433`) |
| `Arch 177h Payload` | `lab_v44_177h_arch_results.json` | `10,673` | `177.8869h` | `0` | `711ced80284b3fd4` (`711ced80284b3fd4bd5c8d3ad4fdb84f0281c2412676f9da79dac9278f28c68f`) |

- **Delta Exacto `166.04h -> 177.89h` (`+11.85h`) `[EMPIRICAL_REAL_177H]` + `[EXACT_REACCOUNTING_E8]`**: **`+10` liqs** (`59 -> 69`, `100% M4 STRKUSDT Short`, `-$491.87` nuevas; acum **`-$3,024.60`**: `STRK 51` `-$2,416.06`, `EDEN 18` `-$608.54`, **`M3=0/M5=0/M4=69`**, `exact_1to1=True`). **`0` ciclos nuevos** (`292`). **`fast_dd_500bp = 2`** (`+0` post-165h): `M4FortressV3|Tier1000 tid=3190` (`STRK Short`, `mae 500.58bp`) -> **`IsolatedLiquidation`** (`-$32.65`); `M4Ref|Tier100 tid=4096` (`STRK Short`, `mae 500.58bp`) -> **`PruneEmergency`** (`-$3.29`). **`near10 = 395`** (`+1`: `M4FortressV3|Tier100 STRK Short tid=3471` (`946.26bp`); `M3=47/M5=94/M4=254`, `65.6%` Short).
- **`DROP_M4_FULL` Interino (`[EXACT_REACCOUNTING_E8]` / LOCKED pre-`432h`)**: `C1=100.00%` (`M3=0, M5=0`, pass=`True`), `C2=97.50%` (`$375.66/$385.28`, `opt1 6-arm 241` exact=`True`, pass=`True`), `C3` drag confirmado (`M4 -$4,415.58` [`-$735.93`/arm] vs `M3 -$46.64` & `M5 -$162.76`, pass=`True`); **`official_cut_432h_met=False` -> `drop_m4_action_allowed_now=False`**.
- **Resolucion `UNIUSDT Short` Sin Complacencia (`[EMPIRICAL_REAL_177H]` / `[EXACT_REACCOUNTING_E8]`)**: **`37/37 STILL_OPEN_RIGHT_CENSORED`** (`0` cerrados, `0` liqs). **`M3CycleV2` (`4/4` abiertos, `hold 62.9h`)**: `MAE 1310.14bp`, `DLiq 6.34%` entry / `7.36%` mark, `uPnL -$123.55` (`mtm -$123.12`), **`liq_risk $217.92`**. Por familia: `M3` (`12` uPnL `-$369.44`, risk `$651.63`), `M5` (`12` `-$368.43`, risk `$649.84`), `M4` (`13` `-$450.70`, risk `$826.86`), **Global `37`**: uPnL **`-$1,188.57`**, **`liq_risk $2,128.32`**. Mientras este squeeze siga a `6.34%` de liquidacion, cualquier ventaja aparente de `M3CycleV2` sigue censurada a derecha.

## 2. Cuadrante de Poda `Ref` (`L2A x L2B`), Redundancia `Ref_Pure` vs `V2_NoCycle` y Trayectoria `112h -> 137h -> 166h -> 177h`

- **Identidades Exactas Cuadrante**: `quadrant_additivity_err_e8 = 0`, `v15_l2a_match_err_e8 = 0`, `decap_below_w0 = 0` en todas las celdas con Vault; `Q4_Core_Pure` (`PostLiqCD 12h + CB2_Liq`): `liqs_m3m5 = 0`, `TP_Sac = 0.00%` (`all_zero_sacrifice = True`).

| Variante Cuadrante `M3/M5` (Tag Epistemico) | `M3 E2` | `M5 E2` | `M3M5 E1` | `L5 Slip` | `M3M5 E2` | `dE2 vs Q1` | `VL` (`decap`) | `TP_Sac%` |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| `Q1_Ref_Control` `[EXACT_REACCOUNTING_E8]` | `-$18.17` | `-$121.91` | `-$138.46` | `$1.62` | **`-$140.08`** | `+$0.00` | `$67.20` (`0`) | `0.00%` |
| `Q2_L2A_OFF_L2B_ON` `[COUNTERFACTUAL_E8]` | `-$17.58` | `+$2.43` | `-$15.16` | `$0.00` | **`-$15.16`** | `+$124.92` | `-` | `0.00%` |
| `Q3_L2A_ON_L2B_OFF` `[COUNTERFACTUAL_E8]` | `-$90.04` | `-$182.62` | `-$271.03` | `$1.62` | **`-$272.65`** | `-$132.57` | `$188.42` (`0`) | `0.00%` |
| `Q4_Core_Pure` `[COUNTERFACTUAL_E8]` | `-$89.45` | `-$58.28` | `-$147.73` | `$0.00` | **`-$147.73`** | `-$7.65` | `$190.52` (`0`) | `0.00%` |
| `Q2_CD12H` `[MODEL_PROXY]` | `+$78.50` | `-$2.29` | `+$76.22` | `$0.00` | **`+$76.22`** | **`+$216.30`** | `-` | **`1.27%`** |
| `Q2_CD24H` `[MODEL_PROXY]` | `+$76.05` | `-$8.70` | `+$67.35` | `$0.00` | **`+$67.35`** | **`+$207.43`** | `-` | **`2.16%`** |

- **Anti-Cadena `L2B -> Re-Entry` `[MODEL_PROXY]`**: **`Q2_CD12H`** lidera (`#1`, **`+$216.30`** vs Q1 / `+$91.37` vs Q2; `on_q1_actual +$92.53`): bloquea `56` re-entradas (`54` cl + `2` op en `43` disparos L2B), **`TP_Sac = 1.27% <= 4.0%`** (`49/3,844`), y evita **`3/3` cadenas `M3Ref UNI Short`**: `Tier200 tid=1327` (`5.36h`, `-$6.20`), `Tier1000 tid=1328` (`6.14h`, `-$31.04`), `Tier2000 tid=1329` (`6.14h`, `-$62.04`). `Q2_CD24H` (`+$207.43`, `TP_Sac=2.16%`) evita las mismas `3` cadenas pero sacrifica `34` TPs adicionales (`-$8.86` vs `12h`).
- **Prueba Cuantitativa de Redundancia `Ref_Pure` vs `V2_NoCycle` `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]` + `[INFERENCE]`**: `VolCap 120` vetos: `M3CycleV2 = 0`, `M5HeavyCycleV2 = 3,440` (`1` pico `OPUSDT`, `0` entradas Ref bloqueadas), `M4FortressV3 = 20,222` (`17W/0L` bloqueados en `M4Ref`, `-$7.86`). Resultado exacto (`identity_exact=True`, `err=0` E8): **`volcap120_direct = $0.00` en M3 y M5**; `dAntiStub` minimo (`M3 -$2.06`, `M5 -$4.85`, `M4 -$9.71`, `ALL -$16.62`); el resto es puro ruido de `Slot/Phase` (`M3 +$104.38`, `M5 -$6.75`, `M4 -$88.19`). **Conclusion Explicita (`collapse_to_redundant_in_m3m5=True`)**: colocar **AMBOS** `Ref_Pure` y `V2_NoCycle` en M3/M5 crea un **brazo clon duplicado** sin diferencia estructural.

| Duelo `V2_NoCycle - Ref_Pure` (`112h->137h->166h->177h`) | `dE2` `112->137->166->177h` | `t_NW6 / 12 / And` (`177h`) | `CI95%` (`177h`) | `P>0` | `LOSO` peor |
|---|---|---|---|---:|---|
| `Full` | `+$105.2->+$102.1->-$55.6->-$15.0` | `-0.06 / -0.06 / -0.05` | `[-$530.3, +$513.7]` | `48.2%` | `STRK` `+$130.6` |
| `Ex-STRK` | `+$119.1->+$169.6->+$110.5->+$130.6` | `+0.59 / +0.70 / +0.53` | `[-$314.3, +$593.4]` | `72.1%` | `XLM` `+$51.1` |
| `Ex-THIN` | `+$76.5->+$86.1->+$47.7->+$67.5` | `+0.33 / +0.38 / +0.31` | `[-$317.8, +$492.9]` | `61.6%` | `XLM` `-$12.0` |
| `M3` | `-$7.9->+$6.9->+$88.5->+$102.3` | `+0.94 / +1.02 / +0.90` | `[-$96.9, +$353.6]` | `82.5%` | `UNI` `+$6.8` |
| `M5` | `+$24.8->+$20.7->-$37.9->-$11.6` | `-0.07 / -0.09 / -0.07` | `[-$350.5, +$344.5]` | `46.0%` | `DOT` `+$50.6` |
| `M4` | `+$88.3->+$74.4->-$106.2->-$105.8` | `-0.53 / -0.54 / -0.53` | `[-$514.3, +$269.6]` | `29.1%` | `STRK` `+$39.9` |

- **Trayectoria `OPT1+HWM_OpW` vs `HWM_MTM` (`decap=0` en 4 cortes)**: `REF_PURE` `OpW $161.6->$198.3->$242.5->$254.0` (`VL_surv $63.5`) vs `MTM $63.1->$66.0->$70.4->$70.7` (`VL_surv $7.7`); `V2_NOCYCLE` `OpW $144.7->$161.9->$181.9->$190.6` (`VL_surv $41.8`) vs `MTM $57.8->$60.1->$61.8->$63.5` (`VL_surv $6.6`).
- **Trayectoria `M3/M5 Defenses` (`115h->137h->166h->177h`, `0 M4`)**: `liqs=0` y `TP_Sac=0.00%` siempre; `near10` `27->46->141->141`; `L2A_OFF M3M5` `+$3.7->+$209.4->+$280.1->+$314.3`; `L2B_OFF M3M5` `-$55.5->-$148.7->-$155.3->-$126.9`; `BD_COMBO_123` `+$9.0->+$9.6->-$3.5->-$0.2`; `CTRL_SCAR` `-$51.7->-$52.2->-$78.0->-$84.4` (`dedup -$2.5->+$5.4->+$3.0->+$3.6`); `0` cruzan `t_crit=4.1806`.

## 3. Simulacion Causal `Core_Cap4` (`5L/5S -> 4L/4S`): `TP_Sac%`, Reduccion de Cola y Viabilidad como Cupo 3

- **Control de Identidad & Concurrencia Real `[EMPIRICAL_REAL_177H]` + `[COUNTERFACTUAL_E8]`**: `baseline_cap5_identity = True` (`0` bloqueados, `drift=0` E8 en `16` portafolios limpios, `m4_excl=0`). Concurrencia real `5L/5S [10]`: **`56.48%`** del tiempo `>= 4` en el mismo lado, **`29.06%`** saturado en `== 5`, y `17.21%` con `>= 8` abiertos (`max 5L/S, 10 tot`).

| Segmento `Core_Cap4` (`4L/4S [8]`, `[COUNTERFACTUAL_E8]` / `[MODEL_PROXY]`) | Entradas | Bloq (`%`) | `TP_Sac%` (`<=4%`) | `dE2 MTM` | `t_NW6` | `near10` ev. | Red. Peak Same-Side uPnL |
|---|---:|---:|---:|---:|---:|---:|---:|
| M3 (8p) | 3,115 | 183 (`5.9%`) | **5.99% FAIL** | **`-$19.93`** | `-1.69` | `0/13` | `+$79.49` (`15.99%`) |
| M5 (8p) | 4,257 | 718 (`16.9%`) | **17.02% FAIL** | **`-$115.36`** | `-3.35` | `4/33` | `+$11.57` (`1.98%`) |
| **M3M5 (16p)** | 7,372 | 901 (`12.2%`) | **12.33% FAIL** | **`-$135.28`** | `-3.04` | `4/46` | `+$91.06` (`8.43%`) |
| M3Ref | 1,688 | 87 (`5.2%`) | **5.28% FAIL** | **`-$14.52`** | `-2.83` | `0/4` | `+$13.92` (`7.66%`) |
| M3CycleV2 | 1,427 | 96 (`6.7%`) | **6.83% FAIL** | **`-$5.41`** | `-0.59` | `0/9` | `+$65.57` (`20.81%`) |
| M5HeavyRef | 2,331 | 366 (`15.7%`) | **15.81% FAIL** | **`-$58.99`** | `-2.77` | `2/12` | `+$5.75` (`2.47%`) |
| M5HeavyCycleV2 | 1,926 | 352 (`18.3%`) | **18.47% FAIL** | **`-$56.37`** | `-3.24` | `2/21` | `+$5.82` (`1.66%`) |
| Small (T100/200) | 3,584 | 425 (`11.9%`) | **11.98% FAIL** | **`-$5.24`** | `-0.50` | `3/23` | `+$12.02` (`10.73%`) |
| Large (T1000/2000) | 3,788 | 476 (`12.6%`) | **12.68% FAIL** | **`-$130.04`** | `-3.28` | `1/23` | `+$79.04` (`8.17%`) |

- **Veredicto Frio de Viabilidad para Cupo 3 `[MODEL_PROXY]` + `[INFERENCE]`**: **`Core_Cap4` FALLA `TP_Sac <= 4.0%` EN CADA CORTE** (`M3M5 12.33%`, `M3 5.99%`, `M5 17.02%`, `dE2 -$135.28` `t_NW6=-3.04`). Evita apenas `4/46` `near10` (`0/13` M3, `4/33` M5) y reduce el pico empirico `same-side uPnL` solo **`8.43%`** (`15.99%` M3, **`1.98%`** M5) frente a la cota teorica unilateral (`-32.81% -> -26.25% W_op`, `-6.56 pp` / `20.0%`). Un tope ciego estatico `4L/4S` destruye demasiado flujo `G_c`, especialmente en `M5`. En contraste directo, **`Q2_CD12H`** logra `TP_Sac = 1.27% <= 4.0%` con `+$216.30` vs Q1 y emerge como candidato empiricamente superior para Cupo 3.
- **Caveat `[MODEL_PROXY]`**: Core_Cap4 replays realized entry/exit timestamps causally (dynamically reflecting blocked slots) and does NOT replace raw L2 FIFO replay (4-8 ene) or the 432h blind cut.

## 4. Rigor del Cambio de Monedas (`M3_11` vs `M3_Opt11` y `M5_17` vs `M5_L5Clean`): Compuertas Ex-Ante, `N_eff`, y Proxy Estatico vs. Slot-Constrained

| Universo (`[EMPIRICAL_REAL_177H]` / `[MODEL_PROXY]`) | `N` | Alert `<$5,000` | `min Med L5` | `min p10 L5` | `L5/Clip(T2k)` | `mean rho` | `N_eff pair` | `N_eff eig` | `tr/h` | `E2 MTM` | `uPnL` |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_11` | 11 | 0 | $6.2k | $3.6k | `9.48x` | `0.7637` | `1.27` | **`2.57`** | `17.51` | `-$25.02` | `-$342.59` |
| `M3_Opt11` | 11 | 0 | $6.2k | $3.6k | `9.48x` | `0.7224` | `1.34` | **`2.90`** | `20.71 / 20.47*` | `+$95.16 / +$89.28*` | `-$330.50` |
| `M5_17` | 17 | **2** (`AAVE,OP`) | $4.0k | $1.4k | `6.10x` | `0.7283` | `1.34` | **`3.29`** | `23.93` | `-$195.62` | `-$523.00` |
| `M5_L5Clean` | 15 | 0 | $6.2k | $2.8k | `9.48x` | `0.7398` | `1.32` | **`3.03`** | `19.20` | `+$20.99` | `-$410.78` |

| Simbolos Clave Swap & Alerta `L5` (`[EMPIRICAL_REAL_177H]`) | Rol | `Med L5` (`p10 L5`) | `L5/Clip(T2k)` | `Trades` (`tr/h`) | `E2 MTM` | `uPnL` |
|---|---|---:|---:|---:|---:|---:|
| `ADA` | Drop M3 | $430.2k ($354.9k) | `655.62x` | 40 (`0.22`) | `+$11.09` | `+$0.00` |
| `XLM` | Drop M3 | $296.5k ($230.5k) | `451.74x` | 63 (`0.35`) | `-$29.60` | `-$22.45` |
| `LTC` | Add M3 (src M5) | $40.0k ($22.2k) | `60.90x` | 326 (`1.83`) | `+$50.57` | `-$3.78` |
| `HBAR` | Add M3 (src M5) | $20.4k ($11.2k) | `31.02x` | 346 (`1.95`) | `+$51.11` | `-$6.58` |
| `AAVE` | Alerta L5 M5! | **$4.1k!** ($1.5k) | `6.24x` | 462 (`2.60`) | `-$236.71` | `-$92.32` |
| `OP` | Alerta L5 M5! | **$4.0k!** ($1.4k) | `6.10x` | 379 (`2.13`) | `+$20.10` | `-$19.90` |

- **Proxy Estatico vs. Slot-Constrained (`5L/5S [10]`) para `M3_Opt11` (`*` en tabla) `[MODEL_PROXY]`**: Proxy Estatico **`+$120.18`** (`+569` tr, `+18.27%`, retirando `103` `ADA/XLM` `-$18.50` e inyectando `672` `LTC/HBAR` `+$101.68`). Al imponer la restriccion causal de slots `5L/5S [10]`: **`+$114.29`** (`+526` tr), bloqueando **`43/3,684`** entradas (`1` `LTC/HBAR` + `42` core M3; brecha Estatico - Causal = **`+$5.89`**). Ademas `M3_Opt11` baja `mean rho` (`0.7637 -> 0.7224`) y sube `N_eff_eig` (`2.57 -> 2.90`) con `0` alertas L5.
- **`M5_L5Clean` (`15` pares, `16` WS con BTC) `[MODEL_PROXY]`**: elimina `AAVE/OP` (`0` alertas `L5 < $5k`), mejora E2 **`+$216.61`** vs `M5_17` (`-$195.62 -> +$20.99`, `-841` tr) manteniendo `N_eff_eig = 3.03`.
- **Divulgacion de Sesgo `[MODEL_PROXY]`**: LTCUSDT/HBARUSDT entries were sourced from M5 (competing against 17 pairs, higher slot pressure than an 11-pair pool); merged playback and M5_L5Clean static exclusion are timestamp-level proxies and do NOT replace raw L2 FIFO replay (4-8 ene) or the 432h blind cut.

## 5. Scorecard de Matrices (`2x4 = 8` vs `3x3 = 9` vs `2x3 = 6` vs `V4.3.1 = 16`) + Verificacion SRE `177 h`

| Rank & Matriz (`[MODEL_PROXY]` / `[INFERENCE]`) | Arms | `4T/5T` Ports | `WS/24` (`Cln`) | Redund. (Pen) | `168h/web` RAM (`4T`; `5T`) | `432h` Disk (`4T/5T`) | `M_cum` (`t_crit`) | Preg. | **`Score`** |
|---|---:|---:|---:|---|---:|---:|---|---:|---:|
| `#1` **`MATRIX_2X4_8`** | 8 | `32/40` | `18` (`16`) | `0` (`0`) | `59.0/83.5`; `63.2/87.9M` | `1.75/2.06G` | `360` (`+16`, `4.1910`) | `3/4` | **`68.98`** |
| `#2` **`MATRIX_2X3_6`** | 6 | `24/30` | `18` (`16`) | `0` (`0`) | `54.7/79.1`; `57.9/82.4M` | `1.44/1.68G` | `353` (`+9`, `4.1865`) | `2/4` | **`65.63`** |
| `#3` **`MATRIX_3X3_9`** | 9 | `36/45` | `18` (`16`) | **`3` (`-45`)** | `61.1/85.7`; `65.9/90.7M` | `1.91/2.25G` | `362` (`+18`, `4.1922`) | `3/4` | **`19.78`** |
| `#4` **`V431_CURRENT_16`** | 16 | `64/80` | `24` (`24`) | **`2` (`-30`)** | `76.1/101.2`; `84.7/110.0M` | `3.16/3.77G` | `344` (`+0`, `4.1806`) | `0/4` | **`7.73`** |

- **Penalizacion `3x3`, Rechazo Anti-Clon y Trade-Off Honesto `[INFERENCE]`**: **`MATRIX_3X3_9`** cae a `#3` (`19.78`) por **`-45` pts** (`3` flags: duplica `Ref_Control` en `M3_11`/`M3_Opt11`, solapamiento **`9/11`** [`81.8%`] monedas, pierde Cupo 4 y suma el mayor `dM_cum=+18`). Regla anti-clon **`CLONE_REF_PURE_VS_V2_NOCYCLE` (`-15` pts)**: prohibido co-ubicar `Ref_Pure` y `V2_NoCycle` en M3/M5. **Trade-off**: **`MATRIX_2X4_8` (`#1 68.98`)** es primaria solo si Cupo 4 porta un candidato genuinamente distinto validado `@432h` (p. ej. `Q2_CD12H` o Entrada V4.4, dado que `Core_Cap4` fallo `TP_Sac` en 177h); **`MATRIX_2X3_6` (`#2 65.63`)** es la alternativa lean optima (`dM_cum=+9`, disco `1.44G` `-54.2%`); todas bloqueadas pre-`432h` (`all_blocked_until_432h=True`).

| Trayectoria SRE Dual-Cgroup (`[EMPIRICAL_REAL_177H]`) | Pulses | `168h` `cur / anon / inact` (`h`) | `web` `cur / anon / inact` (`h`) | `vault` | `PID WEB` |
|---|---:|---|---|---:|---:|
| `112.44h` | 6,746 | `831.20/74.44/733.5` (`35`) | `104.50/94.72/9.22` (`n/a`) | `802M` | `242662` |
| `115.25h` | 6,915 | `830.36/74.18/733.1` (`47`) | `104.85/95.24/9.22` (`n/a`) | `821M` | `242662` |
| `137.60h` | 8,261 | `819.34/75.79/720.0` (`244`) | `154.75/95.54/58.82` (`235`) | `995M` | `277809` |
| `166.04h` | 9,961 | `827.02/75.98/727.1` (`556`) | `110.59/98.86/11.32` (`235`) | `1229M` | `277809` |
| `177.89h` | 10,672 | `829.54/76.09/729.4` (`668`) | `101.64/101.20/0.04` (`235`) | `1331M` | `277809` |

- **Verificacion SRE `177.89h` `[EMPIRICAL_REAL_177H]` + `[MODEL_PROXY]`**: **`RssAnon == anon = 101.20 MiB`** (`106,110,976 B`, **`diff = 0 B`**), PIDs `ENG=204524`/`TG=204545` intactos (`0h->177h`), `WEB=277809` continuo (`1-17:55:07`). **`168h.service` = `HEALTHY_EMPIRICAL_RECLAIM_PROVEN`** (`829.54/832M`, `anon 76.09M` [`proj432 78.05-83.85M << 832M`], `inact 729.43M`, `pgsteal/pgscan=148,786/148,787` `99.9993%`, `swap=0`, `oom=0`, `PSI=0` `23.52ms`). **`web.service` lectura dual honesta**: ventana corta `165->177h` (`11.85h`) = **`ANON_LEAK_WATCH_BELOW_MAX`** (`+201.5 KiB/h`, `proj432=151.20 MiB < 160M High << 256M Max`, **`action_required=False`**); ventana continua completa `137->177h` (`40.18h`) = **`PAGE_CACHE_RECLAIMABLE_SAFE`** (`+144.0 KiB/h`, `proj432=136.94 MiB`), `ev.high=235` sin cambio, `pgsteal=100%` (`45,235`), `swap=0`, `oom=0`, `PSI=0`. **Disco**: `vault = 1.3G` (`1331.2M`) -> **`3.16-3.44 GiB @432h`** (**`9.86-10.14 GiB`** libres en `/` de `19G`).

## 6. Checklist de Decision para los Dias `11-13 de Enero` (`432 h` + Cinta Cruda `4-8 ene`) & CLI Verbatim

1. **Candado `NO-TOUCH` hasta `2027-01-11 01:01 CLT` (`432h`, faltan `254.11h`)**: Cero despliegues, reinicios ni cambios de parametros en `sniper-tokio-4` (`K=0`, `M_cum_live=344`). Solo control read-only `@336h` (7 ene) sobre pendiente `web` anon, `swap=0`, `oom=0`, `PSI=0`.
2. **`DROP_M4_FULL` (`11 ene`)**: Confirmar `uptime >= 432h`, `C1 >= 80%` liqs `THIN5+PEPE`, `C2 >= 80%` slip E2 y `C3 < $0` drag `M4`; retirar los `6` brazos `M4` (`24 -> 18` o `16` WS).
3. **Universos `M3_Opt11` y `M5_L5Clean` (`11-12 ene`, Cinta Cruda `4-8 ene`)**: Ejecutar replay FIFO L2 crudo sobre la semana laboral normal `4-8 ene` (sin sesgo festivo) validando `Med L5 >= $5,000` (`AAVE/OP`), no-degradacion de `N_eff_eigen` y contencion causal `5L/5S [10]`.
4. **Cupos 3 y 4 (`Q2_CD12H` vs `Core_Cap4` vs Entrada V4.4, `12-13 ene`)**: Exigir `TP_Sac <= 4.0%`, `|t_NW6| >= 4.1806` concordante con `t_NW12/Andrews`, consistencia `H1/H2 + Ex-STRK + LOSO`, resolucion post-censura de `UNIUSDT Short`, y `0` clones `Ref_Pure/V2_NoCycle`. Activar **`2x4` (8 arms)** solo si Cupo 4 pasa; de lo contrario **`2x3` lean (6 arms)**.
5. **SRE Bloque A (`post-432h`)**: Encolar `POSIX_FADV_DONTNEED`, bootstrap cold-start y auditoria de pendiente `web` anon estrictamente tras cerrar `432h`.

```bash
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --out-json data_local/audit_v431_177h/lab_v44_vault15_simple_177h_results.json --out-md data_local/audit_v431_177h/lab_v44_vault15_simple_177h_report_tmp.md --stage-label STAGE1_EXPLORATORY_177H_EXERCISE
python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --baseline-v15-json data_local/audit_v431_177h/lab_v44_vault15_simple_177h_results.json --out-json data_local/audit_v431_177h/lab_v44_opt1_deep112_177h_results.json --out-md data_local/audit_v431_177h/lab_v44_opt1_deep112_177h_report_tmp.md --stage-label STAGE1_EXPLORATORY_177H_EXERCISE --regime-split-pulse 5327
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --out-json data_local/audit_v431_177h/lab_v44_m3m5_defenses_177h_results.json --out-md data_local/audit_v431_177h/lab_v44_m3m5_defenses_177h_report_tmp.md --stage-label STAGE1_EXPLORATORY_177H_EXERCISE --regime-split-pulse 5327 --sre-stat data_local/audit_v431_177h/sre_177h_memory_stat.txt
python -B scripts/research/lab_v44_177h_arch_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --sre-file data_local/audit_v431_177h/sre_177h_memory_stat.txt --out-json data_local/audit_v431_177h/lab_v44_177h_arch_results.json --out-md DOCS/LAB_V44_177H_ARCH_EXERCISE_REPORT.md
```
