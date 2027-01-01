# VORTEX-ALFA-4.4 — Auditoria Forense de Cierre 2026 `188.35 h` (6 Runners, OOW, `Core_Cap4`, Universos, `PFZ` & SRE)

> **Epistemic Gate**: `STAGE1_EXPLORATORY_188H_YE2026 | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True` | **Corte Oficial**: `2027-01-11 01:01 CLT` (`432 h`) | **Produccion**: `sniper-tokio-4` **`NO-TOUCH`** | **CANONICAL_SHA256**: `d89aa71212a6ed48` (`d89aa71212a6ed48088818efdbca0ba8a273a48a58e751c9fd096b1746e1f861`) | **run_id**: `v4_run_1798084901130496975` (`v4.3.1`) | **uptime_h**: `188.35h` (`pulse_seq=11,301`) | **drift_e8**: `0` (`64/64`) | **trunc/mid**: `0/0`

> **Etiquetas Epistemicas (separacion estricta)**: `[EMPIRICAL_REAL_188H]` `[EXACT_REACCOUNTING_E8]` `[COUNTERFACTUAL_E8]` `[MODEL_PROXY]` `[INFERENCE]`.

## 1. Veredicto Ejecutivo de Cierre 2026 (`~188.35 h`, `K = 0`) + Marcador 64/64 + `UNIUSDT Short` & `DROP_M4_FULL`

> **Mandatory Gate**: `STAGE1_EXPLORATORY_188H_YE2026 | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True`

- **Veredicto Frio `[EMPIRICAL_REAL_188H]` + `[EXACT_REACCOUNTING_E8]` + `[INFERENCE]`**: **`0`** candidatos a traves de los **6 runners congelados** (`R1`, `R2`, `Master`, `Vault15`, `Opt1 288 celdas`, `M3M5`) superan `t_crit = 4.1806` (`all_6_frozen_parity_ok=True`). **`sniper-tokio-4`** permanece **100% `NO-TOUCH`** hasta el corte ciego **`2027-01-11 01:01 CLT`** (`432h`, faltan `243.65h`); `promotion_forbidden_lt_432h=True`, `K=0`, `M_cum_live=344`.
- **Integridad 64/64**: `portfolios=64/64` (`Tier100/Tier200/Tier1000/Tier2000`), `drift_e8=0`, `conservation_err=0` E8, `trunc_tail=0`, `corrupt_mid=0`, `trades=44,074`, `open=503`, `events=1,541,426` (`p=11,301`, split `p5327`).

| Runner `188h` (`[EXACT_REACCOUNTING_E8]`) | Archivo | `pulse` | `up_h` | `drift` | Paridad & Gate (`t_crit=4.1806`) | `SHA-256` |
|---|---|---:|---:|---:|---|---|
| `R1 WinCeil` | `lab_v44_r1_188h_results.json` | 11,301 | `188.35h` | `0` | `n=3,184` `FALSADO_CONFIRMA_F07` (`0` pass) | `66e557364acfe6ac4166c9e431a4d06dc2cdbacbfe33325f3720bb3241585b23` |
| `R2 Cycles` | `lab_v44_r2_188h_results.json` | 11,301 | `188.35h` | `0` | `cyc=292`, `max|t|=2.70/3.26` (`0` pass) | `91cb98ec46d5e1c36c3e41a110db6c8b690bf71b3175cc9bc4941840b6b05706` |
| `Master 360` | `lab_v44_master_188h_results.json` | 11,301 | `188.35h` | `0` | `cert=17/17`, `max|t6|=2.67` (`0` pass) | `0dc257111edc7363ddd255588da51de691986a6ee31c5b754b9c5eee66bd7cc9` |
| `Vault15` | `lab_v44_vault15_simple_188h_results.json` | 11,301 | `188.35h` | `0` | `par12=True`, `max|t6|=2.12` (`0` pass) | `24456dcf83a1750fd3fce038a267481e4b2abbcc28a36c8cd9a13e7cc627a622` |
| `Opt1 Deep` | `lab_v44_opt1_deep112_188h_results.json` | 11,301 | `188.35h` | `0` | `p60=True`, `max|t6|=1.81` (`0/288`) | `3e8f150af4cec235785766fc593a2de99be31d7761be1c0d61925fa16e654f69` |
| `M3M5 Def` | `lab_v44_m3m5_defenses_188h_results.json` | 11,301 | `188.35h` | `0` | `m4x=0`, `max|t6|=2.02` (`0` pass) | `93678667b10229392a78f058ec54720f8957a2edb3d76cfc1b78332a29c27d89` |
| `YE2026 Payload` | `audit_v431_188h_ye2026_results.json` | 11,301 | `188.35h` | `0` | `64/64 exact_e8=True` (`0` pass) | `d89aa71212a6ed48088818efdbca0ba8a273a48a58e751c9fd096b1746e1f861` |

| Familia (`[EMPIRICAL_REAL_188H]`) | `W0` | `E_MTM` (`%W0`) | `d177h` | `Net` | `uPnL` | `VL` | `MR` | `Liq` | `Cyc` | Verde |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3` | $16,500 | `-$450.06` (`-2.73%`) | `-$217.35` | `+$742.27` | `-$1,192.33` | `$103.21` | `$56.28` | 0 | 66 | `1/20` |
| `M5` | $16,500 | `-$969.84` (`-5.88%`) | `-$161.14` | `+$844.33` | `-$1,814.18` | `$70.45` | `$83.23` | 0 | 38 | `2/20` |
| `M4` | $19,800 | `-$4,053.48` (`-20.47%`) | `-$17.60` | `-$1,816.84` | `-$2,236.65` | `$66.44` | `$128.81` | 69 | 188 | `0/24` |
| **`GLOBAL`** | $52,800 | **`-$5,473.39`** (`-10.37%`) | `-$396.09` | `-$230.23` | `-$5,243.15` | `$240.09` | `$268.33` | 69 | 292 | `3/64` |

| # | Brazo (`16x4=64`, `[EMPIRICAL_REAL_188H]`) | `E_MTM` | `d177h` | `Net` | `uPnL` | `VL` | `MR` | `Liq` | `Cyc` | `V/4` |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `M3Ref` | `-$10.87` | `+$7.37` | `+$77.86` | `-$88.73` | `$33.58` | `$0.00` | 0 | 0 | `1/4` |
| 2 | `M3CycleV2` | `-$44.17` | `-$37.89` | `+$261.41` | `-$305.58` | `$30.90` | `$0.00` | 0 | 2 | `0/4` |
| 3 | `M5HeavyCycleV2` | `-$49.23` | `+$22.69` | `+$345.63` | `-$394.86` | `$2.84` | `$0.00` | 0 | 1 | `2/4` |
| 4 | `M3Manual` | `-$74.63` | `-$37.62` | `+$238.08` | `-$312.71` | `$11.67` | `$56.28` | 0 | 26 | `0/4` |
| 5 | `M5Manual` | `-$108.10` | `-$8.69` | `+$331.80` | `-$439.90` | `$12.31` | `$83.23` | 0 | 13 | `0/4` |
| 6 | `M3TargetV3` | `-$145.92` | `-$65.08` | `+$222.76` | `-$368.68` | `$16.57` | `$0.00` | 0 | 4 | `0/4` |
| 7 | `M5HeavyRef` | `-$160.51` | `-$38.92` | `+$48.21` | `-$208.71` | `$33.63` | `$0.00` | 0 | 0 | `0/4` |
| 8 | `M3Target01` | `-$174.47` | `-$84.13` | `-$57.83` | `-$116.64` | `$10.48` | `$0.00` | 0 | 34 | `0/4` |
| 9 | `M5HeavyTargetV3` | `-$206.70` | `-$41.88` | `+$296.99` | `-$503.68` | `$16.56` | `$0.00` | 0 | 4 | `0/4` |
| 10 | `M4Manual` | `-$268.21` | `-$8.69` | `+$197.92` | `-$466.13` | `$22.98` | `$128.81` | 11 | 112 | `0/4` |
| 11 | `M5HeavyTarget01` | `-$445.31` | `-$94.35` | `-$178.28` | `-$267.03` | `$5.10` | `$0.00` | 0 | 20 | `0/4` |
| 12 | `M4TargetV4` | `-$738.43` | `+$43.11` | `-$290.40` | `-$448.03` | `$5.00` | `$0.00` | 19 | 1 | `0/4` |
| 13 | `M4TargetV3` | `-$738.76` | `+$43.07` | `-$290.50` | `-$448.26` | `$6.55` | `$0.00` | 19 | 3 | `0/4` |
| 14 | `M4Target01` | `-$740.48` | `-$56.71` | `-$498.19` | `-$242.28` | `$25.72` | `$0.00` | 0 | 68 | `0/4` |
| 15 | `M4Ref` | `-$776.28` | `-$48.40` | `-$540.90` | `-$235.38` | `$6.18` | `$0.00` | 0 | 0 | `0/4` |
| 16 | `M4FortressV3` | `-$791.32` | `+$10.02` | `-$394.76` | `-$396.56` | `$0.00` | `$0.00` | 20 | 4 | `0/4` |

- **Verdes `64/64` (`3/64`)**: `M3Ref|Tier2000` (`+$4.84`, `+0.24%`), `M5HeavyCycleV2|Tier100` (`+$2.32`, `+2.32%`), `M5HeavyCycleV2|Tier1000` (`+$0.61`, `+0.06%`).
- **Delta `177.89h -> 188.35h` (`+10.47h`) `[EMPIRICAL_REAL_188H]`**: **`69` liqs (`+0` nuevas; `M3=0/M5=0/M4=69`, acum `-$3,024.60`: `STRK 51` `-$2,416.06`, `EDEN 18` `-$608.54`, `exact_1to1=True`)**; **`292` ciclos (`+0` nuevos)**; **`fast_dd_500bp = 2` (`+0` nuevos)**: `M4FortressV3|Tier1000 #3190` (`STRK Short` -> `IsolatedLiquidation` `-$32.65`); `M4Ref|Tier100 #4096` (`STRK Short` -> `PruneEmergency` `-$3.29`); **`near10 = 399` (`+4` nuevos `100%` M4 Longs**: `M4TargetV3|Tier100 STRK Long #3423`, `M4TargetV4|Tier100 STRK Long #3423`, `M4Manual|Tier1000 STRK Long #3853`, `M4FortressV3|Tier200 ALGO Long #3654`).
- **`DROP_M4_FULL` Interino (`[EXACT_REACCOUNTING_E8]` / LOCKED pre-`432h`)**: `C1=100.00%` (`M3=0,M5=0`, pass=`True`), `C2=97.50%` (`$375.66/$385.28`, 6-arm `exact=True`, pass=`True`), `C3` drag (`M4 -$4,433.18` [`-$738.86`/arm] vs `M3 -$90.11` & `M5 -$194.99`, pass=`True`); **`official_cut_432h_met=False` -> `drop_m4_action_allowed_now=False`**.
- **Resolucion `UNIUSDT Short` Sin Complacencia (`[EMPIRICAL_REAL_188H]` / `[EXACT_REACCOUNTING_E8]`)**: **`37/37 STILL_OPEN_RIGHT_CENSORED`** (`0` cerrados, `0` liq). Alivio parcial (`uPnL -$792.94`, `DLiq mark 11.07%` / entry gap `6.34%`, **`liq_risk $2,129.89`**; `M3 -$248.11`, `M5 -$247.43`, `M4 -$297.40`). **`M3CycleV2` (`4/4`, `73.4h`, `uPnL -$82.97`, `risk $218.08`)** pierde el liderazgo frente a **`M3Ref #1`**: balance **`M3CycleV2 - M3Ref`** gira **`+$11.95 -> -$33.31`** (swing **`-$45.25`**; `M3Ref -$10.87` supera a `M3CycleV2 -$44.17`, `right_censoring_persists=True`).

## 2. Trayectoria Longitudinal Completa 2026 (`42h -> 188h`, 6 Runners Congelados: `R1`, `R2`, `Master`, `V15`, `Opt1`, `M3M5`)

| Linea `SCAR-LOCK` (`42h->63h->88h->112h->188h`, `[EMPIRICAL_REAL_188H]` / `[INFERENCE]`) | Evolucion (`42h->188h`) | Metrica `188h` | Pass (`42..188h`) | Estado |
|---|---|---|---|---|
| `R1 (BG-01)` | `dedup 838->1027->1233->1602->3184` | `run10_20 -2.91bp` (`t=-9.47`), `tp8 -2.49bp` (`t=-10.59`) | `0->0->0->0->0` | **`SCAR_LOCK_FALSIFIED`** |
| `R4 (PA-01)` | `n 11496->13703->16340->22281->39385` | `wf_mo15 -2.23bp`, `E1 -6.23bp` | `0->0->0->0->0` | **`SCAR_LOCK_FALSIFIED`** |
| `R5 (BZ-02/F1/5)` | `cl>=8h 439->502->541->724->1382` | `open>=8h=396`, `bz02_resc=7` | `0->0->0->0->0` | **`SCAR_LOCK_FALSIFIED`** |

- **Sellado `SCAR-LOCK`**: `all_scar_locks_sealed = True` (`0` candidatos aprobados en `5/5` cortes de 2026).

| Duelo `V2_NoCycle - Ref_Pure` (`188h` E2 L5, `[COUNTERFACTUAL_E8]` / `[INFERENCE]`) | `dE2` | `t_NW6 / 12 / And` | `CI95%` | `P>0` | `LOSO` peor |
|---|---:|---|---|---:|---|
| `Full` | `+$3.34` | `+0.01 / +0.01 / +0.01` | `[-$536.5, +$557.0]` | `51.3%` | `XLM` `-$108.2` |
| `Ex-STRK` | `+$176.29` | `+0.76 / +0.90 / +0.67` | `[-$269.7, +$689.2]` | `76.1%` | `XLM` `+$64.8` |
| `Ex-THIN` | `+$78.26` | `+0.37 / +0.44 / +0.35` | `[-$327.7, +$535.8]` | `63.5%` | `XLM` `-$33.2` |
| `M3` | `+$44.06` | `+0.38 / +0.38 / +0.34` | `[-$181.7, +$315.0]` | `64.3%` | `UNI` `-$12.4` |
| `M5` | `+$86.86` | `+0.45 / +0.52 / +0.44` | `[-$286.4, +$476.3]` | `65.0%` | `APT` `-$6.9` |
| `M4` | `-$127.58` | `-0.60 / -0.62 / -0.55` | `[-$569.4, +$292.1]` | `29.6%` | `STRK` `+$45.4` |

- **Redundancia Exacta `VolCap 120` en M3/M5 (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`)**: vetos `VolCap 120`: `M3CycleV2=0`, `M5HeavyCycleV2=3,440`, `M4FortressV3=20,777`. Identidad exacta (`identity_exact=True`, `err=0` E8): **`volcap120_direct = $0.00`** en `M3` y `M5` (`M4 -$8.42`); `dAntiStub` (`M3 -$2.06`, `M5 -$4.85`, `M4 -$9.71`, `ALL -$16.62`); resto `slot_phase_residual` (`M3 +$46.12`, `M5 +$91.70`, `M4 -$109.44`). **`collapse_to_redundant_in_m3m5=True`**: co-ubicar `Ref_Pure` y `V2_NoCycle` en M3/M5 crea un brazo clon.

| `OPT1 (1/7·1/4)` vs `MTM` vs `1/5 Flat` (`112->137->166->177->188h`, `[COUNTERFACTUAL_E8]`) | `VL` (`112h->188h`) | `VL_surv 188h` | `min_EffEq%` | `decap<W0` |
|---|---|---:|---:|---:|
| `Ref_Pure OPT1+HWM_OpW` | `$161.6->$198.3->$242.5->$254.0->$268.0` | `$64.43` | `70.09%` | `0` |
| `Ref_Pure OPT1+HWM_MTM` | `$63.1->$66.0->$70.4->$70.7->$70.9` | `$7.66` | `71.52%` | `0` |
| `Ref_Pure 1/5 Flat OpW` | `$148.8->$181.2->$217.7->$224.8->$236.0` | `$65.21` | `70.26%` | `0` |
| `V2_NoCycle OPT1+HWM_OpW` | `$144.7->$161.9->$181.9->$190.6->$199.8` | `$41.82` | `68.58%` | `0` |
| `V2_NoCycle OPT1+HWM_MTM` | `$57.8->$60.1->$61.8->$63.5->$65.4` | `$6.60` | `69.65%` | `0` |
| `V2_NoCycle 1/5 Flat OpW` | `$130.9->$142.9->$161.5->$167.9->$174.9` | `$42.12` | `68.62%` | `0` |

- **`M3/M5 Defenses` 5-pt (`115h->137h->166h->177h->188h`, `0 M4`, `[COUNTERFACTUAL_E8]`)**: `liqs = 0` siempre; `near10` `27->46->141->141->141`; `BD1` `-$0.6->-$0.6->-$8.1->-$8.5->-$8.5`; `BD2` `-$3.8->-$3.2->-$12.3->-$10.0->-$9.7`; `BD3` `+$0.0->+$0.0->-$4.1->-$4.1->-$4.1`; `BD_COMBO_123` `+$9.0->+$9.6->-$3.5->-$0.2->+$0.2`; `CTRL_SCAR` `-$51.7->-$52.2->-$78.0->-$84.4->-$84.6` (`dedup -$2.5->+$5.4->+$3.0->+$3.6->+$11.4`); `L2A_OFF M3M5` `+$3.7->+$209.4->+$280.1->+$314.3->+$364.0`; `L2B_OFF M3M5` `-$55.5->-$148.7->-$155.3->-$126.9->-$221.0`; `PostLiqCD_12h / CB2_Liq` **`TP_Sac = 0.00%`** en los 5 cortes (`0` pasan `t_crit`).

## 3. Prueba Out-of-Window (`177h -> 188h`): Cuadrante `Q1..Q4`, `Q2_CD12H` (Pre vs. Post `177h`) y Re-Confirmacion `Core_Cap4`

- **Identidades Exactas Cuadrante & Split (`[EXACT_REACCOUNTING_E8]`)**: `quadrant_additivity_err_e8=0`, `v15_l2a_match_err_e8=0`, `split_additivity_err_e8=0`, `decap_below_w0=0`.

| Variante `M3/M5` (Tag) | `M3 E2` | `M5 E2` | `M3M5 E1` | `L5 Slip` | `M3M5 E2` | `dE2 vs Q1` | `VL` | `TP_Sac%` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Q1_Ref_Control` `[EXACT_REACCOUNTING_E8]` | `-$10.87` | `-$162.13` | `-$171.37` | `$1.62` | **`-$172.99`** | `+$0.00` | `$67.20` | `0.00%` |
| `Q2_L2A_OFF_L2B_ON` `[COUNTERFACTUAL_E8]` | `+$29.73` | `-$6.42` | `+$23.31` | `$0.00` | **`+$23.31`** | `+$196.30` | `-` | `0.00%` |
| `Q3_L2A_ON_L2B_OFF` `[COUNTERFACTUAL_E8]` | `-$110.43` | `-$289.74` | `-$398.54` | `$1.62` | **`-$400.17`** | `-$227.17` | `$201.03` | `0.00%` |
| `Q4_Core_Pure` `[COUNTERFACTUAL_E8]` | `-$69.83` | `-$134.03` | `-$203.86` | `$0.00` | **`-$203.86`** | `-$30.87` | `$203.58` | `0.00%` |
| `Q2_CD12H` `[MODEL_PROXY]` | `+$87.03` | `-$7.13` | `+$79.90` | `$0.00` | **`+$79.90`** | **`+$252.90`** | `-` | **`1.19%`** |
| `Q2_CD24H` `[MODEL_PROXY]` | `+$84.58` | `-$10.64` | `+$73.94` | `$0.00` | **`+$73.94`** | **`+$246.94`** | `-` | **`2.01%`** |

| Prueba OOW `177h -> 188h` (`M3M5`, `[MODEL_PROXY]` / `[INFERENCE]`) | `Pre-177h` (`L2B` / `Bloq` / `Cad` / `TP` / `dQ2`) | `OOW 177->188h` (`L2B` / `Bloq` / `Cad` / `TP` / `dQ2`) | Veredicto OOW |
|---|---|---|---|
| `Q2_CD12H` (`err=0`) | `43` / `56` / `3` / `49` / **`+$56.59`** | `0` / `0` / `0` / `0` / **`+$0.00`** | **`CONCENTRATED_100PCT_IN_PRIOR_3_UNI_CHAINS_ZERO_NEW_OOW_CHAINS`** |
| `Q2_CD24H` (`err=0`) | `43` / `92` / `3` / `83` / **`+$50.63`** | `0` / `0` / `0` / `0` / **`+$0.00`** | **`CONCENTRATED_100PCT_IN_PRIOR_3_UNI_CHAINS_ZERO_NEW_OOW_CHAINS`** |

- **Lectura Sin Complacencia OOW `177h -> 188h` `[INFERENCE]`**: El 100% del ahorro de `Q2_CD12H` (`+$56.59` vs Q2, `3` cadenas `M3Ref UNI`) ocurrio **antes de `177h`** (`0` nuevos disparos L2B, `0` bloqueos, `0` cadenas nuevas y **`$0.00`** de ahorro OOW en `177h->188h`). Requiere nuevas cadenas fuera de muestra antes de `432h`.
- **Re-Confirmacion `Core_Cap4` (`4L/4S`) a `188h` `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: `cap5_identity = True` (`0` blk, `0` E8); concurrencia `5L/5S`: **`58.62%`** `>=4`, **`31.98%`** `==5`, `18.01%` `tot>=8`.

| Segmento `Core_Cap4` (`4L/4S [8]`, `[MODEL_PROXY]`) | Entradas | Bloq (`%`) | `TP_Sac%` (`<=4%`) | `dE2 MTM` | `t_NW6` | `near10` | Red. Peak Same-Side uPnL |
|---|---:|---:|---:|---:|---:|---:|---:|
| M3 (8p) | 3,252 | 190 (`5.8%`) | **5.82% FAIL** | `+$9.65` | `+0.25` | `0/13` | `+$82.61` (`16.38%`) |
| M5 (8p) | 4,603 | 777 (`16.9%`) | **17.00% FAIL** | `-$72.02` | `-0.86` | `4/33` | `+$21.19` (`3.55%`) |
| **M3M5 (16p)** | 7,855 | 967 (`12.3%`) | **12.36% FAIL** | `-$62.38` | `-0.51` | `4/46` | `+$103.81` (`9.42%`) |
| M3Ref | 1,772 | 91 (`5.1%`) | **5.16% FAIL** | `-$12.30` | `-2.13` | `0/4` | `+$17.05` (`9.01%`) |
| M3CycleV2 | 1,480 | 99 (`6.7%`) | **6.60% FAIL** | `+$21.95` | `+0.61` | `0/9` | `+$65.57` (`20.81%`) |
| M5HeavyRef | 2,538 | 377 (`14.9%`) | **14.90% FAIL** | `-$34.35` | `-0.79` | `2/12` | `+$15.37` (`6.23%`) |
| M5HeavyCycleV2 | 2,065 | 400 (`19.4%`) | **19.57% FAIL** | `-$37.68` | `-0.89` | `2/21` | `+$5.82` (`1.66%`) |
| Small | 3,829 | 457 (`11.9%`) | **11.93% FAIL** | `+$4.52` | `+0.27` | `3/23` | `+$17.08` (`13.57%`) |
| Large | 4,026 | 510 (`12.7%`) | **12.79% FAIL** | `-$66.89` | `-0.62` | `1/23` | `+$86.73` (`8.89%`) |

- **Veredicto `Core_Cap4` (`[INFERENCE]` + `[MODEL_PROXY]`)**: **FALLA `TP_Sac <= 4.0%`** en cada corte (`M3M5 12.36%`, `M3 5.82%`, `M5 17.00%`, `dE2 -$62.38` `t_NW6=-0.51`, `near10 4/46`), logrando solo **`9.42%`** de reduccion de pico same-side uPnL frente al **`20.0%`** teorico (`-32.81% -> -26.25%`). **Caveat `[MODEL_PROXY]`**: Core_Cap4 replays realized entry/exit timestamps causally (dynamically reflecting blocked slots) and does NOT replace raw L2 FIFO replay or the 432h blind cut.

## 4. Universos (`M3_11 / M3_Opt11 / M5_17 / M5_L5Clean`), Alertas `L5 < $5,000` (`AAVE/OP`) y Estado `PFZ`

| Universo (`[EMPIRICAL_REAL_188H]` / `[MODEL_PROXY]`) | `N` | `WS` | Alert `<$5,000` | `mean rho` | `N_eff pair` | `N_eff eig` | `tr/h` | `E2 MTM` | `PA-02` c/f |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `M3_11` | 11 | 12 | 0 | `0.7711` | `1.26` | **`2.51`** | `17.27` | `-$55.54` | `95.86x` |
| `M3_Opt11` | 11 | 12 | 0 | `0.7369` | `1.31` | **`2.79`** | `20.59/20.34*` | `+$97.18/+$99.52*` | `-` |
| `M5_17` | 17 | 18 | **2** (`AAVE,OP`) | `0.7439` | `1.32` | **`3.13`** | `24.44` | `-$211.84` | `73.06x` |
| `M5_L5Clean` | 15 | 16 | 0 | `0.7543` | `1.30` | **`2.90`** | `19.43` | `+$8.51` | `-` |

| Simbolos Clave Swap & Alerta `L5` (`[EMPIRICAL_REAL_188H]`) | Rol | `Med L5` (`p10 L5`) | `L5/Clip(T2k)` | `Tr` (`tr/h`) | `E2 MTM` | `uPnL` |
|---|---|---:|---:|---:|---:|---:|
| `ADA` | Drop M3 | $431.1k ($354.9k) | `656.94x` | 44 (`0.23`) | `-$13.50` | `-$24.30` |
| `XLM` | Drop M3 | $297.8k ($231.5k) | `453.77x` | 63 (`0.33`) | `-$36.43` | `-$29.34` |
| `LTC` | Add M3 (src M5) | $40.0k ($22.1k) | `60.92x` | 356 (`1.89`) | `+$61.51` | `+$0.00` |
| `HBAR` | Add M3 (src M5) | $20.6k ($11.4k) | `31.40x` | 377 (`2.00`) | `+$41.28` | `-$25.64` |
| `AAVE` | Alerta L5 M5! | **$4.0k!** ($1.5k) | `6.15x` | 514 (`2.73`) | `-$202.34` | `-$64.81` |
| `OP` | Alerta L5 M5! | **$3.9k!** ($1.4k) | `5.97x` | 429 (`2.28`) | `-$18.02` | `-$68.27` |

- **Alertas `L5 < $5,000` & Proxies (`*` en tabla, `[EMPIRICAL_REAL_188H]` + `[MODEL_PROXY]`)**: **`0` alertas nuevas** mas alla de `AAVE/OP` (`M3_11=0`, `M5_17=2`). **`M3_Opt11` (`5L/5S [10]`)**: estatico **`+$152.72`** (`+626` tr, `+19.25%`) vs causal **`+$155.06`** (`+580` tr, `46/3,878` bloq: `1` LTC/HBAR + `45` core; brecha `-$2.34`). **`M5_L5Clean`** (`16` WS, `0` alertas): **`+$220.36`** vs `M5_17` (`-943` tr). **Caveat `[MODEL_PROXY]`**: LTCUSDT/HBARUSDT entries are sourced from M5 (17-pair slot pressure); merged 5L/5S [10] playback and M5_L5Clean static exclusion are timestamp-level proxies and do NOT replace raw L2 FIFO replay or the 432h blind cut.
- **Censo `PFZ` `188h` (`15-35%`, `>=48h`, `MAE>=400bp`, `0 M4`) `[EMPIRICAL_REAL_188H]` + `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: **`n = 6 < 10`** (`4` cl / `2` op; `M3=0`, `M5=6`, `n_eff=3`). Abiertos: **`APTUSDT tid=649`** (`Tier100`, **`157.7h`**, `18.63%`, **`5.37x`**) y **`APTUSDT tid=331`** (`Tier2000`, **`177.2h`**, `24.20%`). Recuperacion **`LB=50.0% / AJ=50.0% / KM=60.0% / liq=0.0%`**; amplificacion `4.54x`, **Manski `[Pess, Base, Opt]` = `[-$76.30, -$4.38, +$25.14]`** (`mono=True`). Gate: **`UNDERPOWERED_N_LT_10 -> DO_NOT_CUT_PFZ_AMPLIFICATION_RISK`**.

## 5. Auditoria SRE Dual-Cgroup de Fin de Ano (`112h -> 188h`): Pendiente `web.service anon`, `168h.service` Reclaim y Proyeccion `336h / 432h`

| Trayectoria SRE (`[EMPIRICAL_REAL_188H]`) | Pulses | `168h` `cur / anon / inact` (`ev.h`) | `web` `cur / anon / inact` (`ev.h`) | `vault` | `PID WEB` |
|---|---:|---|---|---:|---:|
| `112.44h` | 6,746 | `831.20/74.44/733.49` (`35`) | `104.50/94.72/9.22` (`n/a`) | `802M` | `242662` |
| `115.25h` | 6,915 | `830.36/74.18/733.09` (`47`) | `104.85/95.24/9.22` (`n/a`) | `821M` | `242662` |
| `137.60h` | 8,261 | `819.34/75.79/720.03` (`244`) | `154.75/95.54/58.82` (`235`) | `995M` | `277809` |
| `166.04h` | 9,961 | `827.02/75.98/727.12` (`556`) | `110.59/98.86/11.32` (`235`) | `1229M` | `277809` |
| `177.89h` | 10,672 | `829.54/76.09/729.43` (`668`) | `101.64/101.20/0.04` (`235`) | `1331M` | `277809` |
| `188.35h` | 11,301 | `830.31/77.93/728.05` (`804`) | `104.96/104.50/0.04` (`235`) | `1434M` | `277809` |

| Aceleracion `web.service anon` (`[EMPIRICAL_REAL_188H]` / `[MODEL_PROXY]`) | `dt` | `dAnon` | Pendiente | `Proj 336h` (`<160M`) | `Proj 432h` (`<160M / <256M`) | Estado |
|---|---:|---:|---:|---:|---:|---|
| `137h -> 165h` | `28.33h` | `+3400 KiB` | **`+120.0 KiB/h`** | `121.80M` (`True`) | **`133.05M`** (<160M / <256M) | `PAGE_CACHE_RECLAIMABLE_SAFE` |
| `165h -> 177h` | `11.85h` | `+2388 KiB` | **`+201.5 KiB/h`** | `133.56M` (`True`) | **`152.45M`** (<160M / <256M) | `ANON_LEAK_WATCH_BELOW_MAX` |
| **`177h -> 188h` (corta)** | `10.47h` | `+3384 KiB` | **`+323.1 KiB/h`** | `151.08M` (`True`) | **`181.37M`** (**>160M!** / <256M) | `ANON_LEAK_WATCH_BELOW_MAX` |
| `137h -> 188h` (full PID) | `50.66h` | `+9172 KiB` | **`+181.1 KiB/h`** | `130.61M` (`True`) | **`147.58M`** (<160M / <256M) | `ANON_LEAK_WATCH_BELOW_MAX` |

- **Paridad Exacta & PIDs `[EMPIRICAL_REAL_188H]`**: **`RssAnon == anon = 104.50 MiB`** (`109,576,192 B`, **`diff = 0 B`**), PIDs `ENG=204524`/`TG=204545` intactos (`0h->188h`), `WEB=277809` continuo (`2-04:23:34`).
- **Diagnostico Sin Complacencia `web.service` `[EMPIRICAL_REAL_188H]` + `[MODEL_PROXY]`**: Aceleracion monotonica **`True`** (`1.60x` en `177->188h`). Ventana corta proyecta **`151.08 MiB < 160M @336h`** y **`181.37 MiB > 160M High (< 256M Max) @432h`**; ventana full PID (`137->188h`) proyecta `130.61M @336h` / `147.58M @432h`. Estado: **`ANON_LEAK_WATCH_BELOW_MAX`**, **`action_required_before_432h = False`** (`ev.high=235` sin cambio, `pgsteal=100%` `45,235`, `swap=0`, `oom=0`, `PSI=0`) -> **control read-only obligatorio `@336h` (7 ene)**.
- **`168h.service` & Disco `[EMPIRICAL_REAL_188H]` + `[MODEL_PROXY]`**: **`HEALTHY_EMPIRICAL_RECLAIM_PROVEN`** (`830.31/832M`, `anon 77.93M` [`proj336 84.2-103.8M`, `proj432 88.2-120.5M << 832M`], `inact 728.05M`, `ev.high=804`, `pgsteal/pgscan=171,991/171,992` **`99.9994%`**, `swap=0`, `oom=0`, `PSI=0` `28.38ms`). **Disco**: `vault = 1.4G` (`1433.6M`) -> **`2.50-2.81 GiB @336h`** / **`3.21-3.73 GiB @432h`** (**`9.67-10.19 GiB`** libres en `/` de `19G`).

## 6. Acta de Transicion `2026 -> 2027` (Cinta Local `4-8 ene`, Control SRE `7 ene`, Corte Ciego `11 ene 01:01 CLT`) & CLI Verbatim

1. **Candado `NO-TOUCH` (`sniper-tokio-4`, faltan `243.65h` a `432h`)**: Cero despliegues, reinicios ni cambios de parametros hasta **`2027-01-11 01:01 CLT`** (`K=0`, `M_cum_live=344`, `promotion_forbidden_lt_432h=True`).
2. **Cinta Local Cruda `4-8 ene` (`[MODEL_PROXY]` -> Validacion Real)**: Capturar cinta L2 cruda en semana laboral normal (sin sesgo festivo) para replay FIFO exacto de `M3_Opt11`, `M5_L5Clean` (`Med L5 >= $5,000` en `AAVE/OP`), contencion `5L/5S [10]` y validacion OOW de `Q2_CD12H`.
3. **Control SRE Read-Only `7 ene` (`~336 h`, faltan `147.65h`)**: Verificar pendiente `web.service anon` (proyeccion `130.61-151.08 MiB` vs `160M High` / `256M Max`), `ev.high`, `swap = 0`, `oom = 0`, `PSI = 0` y disco `2.50-2.81 GiB`.
4. **Corte Ciego Oficial `2027-01-11 01:01 CLT` (`432 h`) + Bloque A SRE Post-`432h`**: Ejecutar `DROP_M4_FULL` (`C1/C2/C3 >= 80%` / drag), gating de universos y cupos 3/4 (`|t_NW6| >= 4.1806`, `TP_Sac <= 4.0%`, `0` clones `Ref_Pure/V2_NoCycle`, post-censura `UNIUSDT Short`, `DO_NOT_CUT_PFZ` salvo `n>=10` + Manski), y activar Bloque A SRE (`POSIX_FADV_DONTNEED`, cold-start bootstrap y fix leak `web` anon) estrictamente post-`432h`.

```bash
python -B scripts/research/lab_v44_win_ceilings_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_r1_188h_results.json --stage-label STAGE1_EXPLORATORY_188H_YE2026
python -B scripts/research/lab_v44_cycles_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_r2_188h_results.json --stage-label STAGE1_EXPLORATORY_188H_YE2026
python -B scripts/research/lab_v44_master42h_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_master_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_master_188h_tmp.md --r1-json data_local/audit_v431_188h/lab_v44_r1_188h_results.json --r2-json data_local/audit_v431_188h/lab_v44_r2_188h_results.json --stage-label STAGE1_EXPLORATORY_188H_YE2026
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_vault15_simple_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_v15_188h_tmp.md --stage-label STAGE1_EXPLORATORY_188H_YE2026
python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --baseline-v15-json data_local/audit_v431_188h/lab_v44_vault15_simple_188h_results.json --out-json data_local/audit_v431_188h/lab_v44_opt1_deep112_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_opt1_188h_tmp.md --stage-label STAGE1_EXPLORATORY_188H_YE2026 --regime-split-pulse 5327
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_m3m5_defenses_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_m3m5_188h_tmp.md --stage-label STAGE1_EXPLORATORY_188H_YE2026 --regime-split-pulse 5327 --sre-stat data_local/audit_v431_188h/sre_188h_memory_stat.txt
python -B scripts/research/audit_v431_188h_ye2026_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --sre-file data_local/audit_v431_188h/sre_188h_memory_stat.txt --out-json data_local/audit_v431_188h/audit_v431_188h_ye2026_results.json --out-md DOCS/AUDIT_V431_188H_YE2026_FORENSIC_SYNTHESIS_REPORT.md
```
