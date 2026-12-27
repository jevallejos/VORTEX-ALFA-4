# VORTEX-ALFA-4.4 — Pruning Forensic Audit & Longitudinal Delta Report (88.79h)

> **Stage**: `STAGE1_EXPLORATORY_88H` | **`K = 0`** | **Official Cut**: `2027-01-11` (`432h`) | **`promotion_forbidden_lt_432h = True`** | `M_cum_live = 344` (`t_crit = 4.1806`) | `run_id = v4_run_1798084901130496975` | `pulse_seq = 5327` (`88.7853h`) | `drift_e8 = 0` | `truncated_tail = 8` | `CANONICAL_SHA256 = 8554a9a55ce7f37b54591ee290a5662c4787da4c44853d0c0b731d742d14e07e`

## 1. Veredicto Ejecutivo Frio & Evolucion de Runners Congelados

| Eje Forense | Veredicto Frio | Evidencia Numerica Exacta (E8) | Regla Pre-432h |
|---|---|---|---|
| **AntiStub / Hyper1200 (L0)** | `MIXED_BC01_POSITIVE_HYPER_HURTS_DIRECT` | `450` cl (`-46.54$) + `17` op (`-10.76$`, `100%` en Base); direct EOF `+0.83$`, con BC-01 cons `+21.59$`; tel V4.4 Bloque A `JUSTIFIED` | `PROHIBIDO_PROMOVER` |
| **PruneEmergency L2A (-9.45%)** | `TAIL_ONLY_STRK_EXCLUSIVE_MIXED_REENTRY_DRAG` | `23` eventos (`-602.14$` E1 / `-609.09$` E2); Ola 1 ahorro +re-entrada Ola 2 destruye casi todo; Ex-STRK `0` L2A | `PROHIBIDO_PROMOVER` |
| **PruneEmergency L2B (>=24h)** | `FAIL_ZERO_LIQS_AVOIDED_NET_AMPUTATION` / `F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS` | `22` eventos (`-66.73$`), `0` liqs evitadas, `12/22` amputaciones (`-19.14$` vs CF) | `SCAR_LOCK_F08` |
| **Blackbox 1 Hz + OI Discrim.** | `UNDERPOWERED_N_EFF_LT_5` | `n_eff = 4` olas independientes (`< 5`), `fast_drop_500_15m` = `0%` en ambas olas; prohibido inferir significancia | `WAIT_432H` |
| **Freeze Ciclos & Ref Option A+** | `CYCLE_FREEZE_REF_SWEEPS_ACTIVE` | `2` ciclos en `25.60h` (`286 -> 288`); Ref bloqueo `+42.77$` en `3` sweeps vs `0.00$` en 13 brazos ciclo | `OBSERVE_ONLY` |
| **Stepper Limpio & DirDrift** | `HYGIENE_PASS=True / MIXED_DIRDRIFT` | `[T0..EOF] = 65.81h` (`0` acks post-T0); DirDrift `61,680` vetos (A2.4 `0`), protector en STRK y freno en PENDLE/ENA | `PROHIBIDO_PROMOVER` |
| **Salud Hardware (RSS / Disco)** | `CONTINUED_DRIFT` | `eng +11.0 KiB/h`, `feed +143.6 KiB/h`; comb `90.12 MiB` -> `141.94 MiB` @ 432h (`< 832 MiB`) | `HEALTHY` |

### Evolucion de los 3 Runners Congelados (`Baseline -> Current`)

| Metrica Congelada | Baseline (`42h`) | Actual (`63h`) | Delta |
|---|---:|---:|---:|
| Uptime / Pulsos | `63.18h` / `3791` | `88.79h` / `5327` | `+25.60h` |
| Trades Cerrados / Abiertos LS-01 | `17735` / `331` | `20427` / `444` | `+2692` / `+113` |
| Master Cert / Drift E8 / TruncTail | `17/17` / `0` / `0` | `17/17` / `0` / `8` | `0 drift` |
| R1 (`dedup_n` / Veredicto) | `1027` / `FALSADO_CONFIRMA_F07` | `1233` / `FALSADO_CONFIRMA_F07` | `+206` |
| R2 `max|t_NW| ex-liq` / Master `max|t_NW6|` | `2.3827` / `2.4501` | `2.2749` / `2.3499` | `0/17 >= 4.1806` |

## 2. Auditoria Profunda AntiStub (Nivel 0 / Hyper1200)

- **Join TID-02 & Censura Derecha**: `568` eventos (`450` `maker_bbo_evict`, `118` `taker_fallback_close`), join `1:1 = 100.00%` (`exact_1to1=True`, `e8_drift=0`).
- **Poblacion Unificada (`467`)**: `450` `PruneAntiStub` cerrados (`-46.54$`, fees `5.54$`) + `17` stubs abiertos `<15%` LS-01 (`-10.76$`, hold `34.7h..72.5h`). **`17/17` abiertos atrapados en `Base_NoHyper1200` vs `0` en `Hyper1200`** (censura derecha oculta `18.79%` de la perdida total).

| Segmento | Cerrados (+/-) | Net Cerrado ($) | Mean bps | Taker FB | Abiertos `<15%` | Open MTM ($) | Unificado ($) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Base_NoHyper1200` | `154` (`10/144`) | `-5.43` | `-28.29` | `45` | `17` | `-10.76` | `-16.19` |
| `Hyper1200_12bpWop` | `296` (`13/283`) | `-41.10` | `-64.54` | `73` | `0` | `+0.00` | `-41.10` |
| `M3` | `91` (`9/82`) | `-7.96` | `-45.21` | `25` | `4` | `-2.06` | `-10.02` |
| `M5` | `150` (`10/140`) | `-17.11` | `-44.76` | `40` | `4` | `-2.06` | `-19.17` |
| `M4` | `209` (`4/205`) | `-21.46` | `-60.45` | `53` | `9` | `-6.64` | `-28.10` |
| `Tier100` | `10` (`0/10`) | `-0.07` | `-69.61` | `1` | `0` | `+0.00` | `-0.07` |
| `Tier200` | `41` (`0/41`) | `-1.34` | `-66.27` | `15` | `0` | `+0.00` | `-1.34` |
| `Tier1000` | `172` (`11/161`) | `-17.17` | `-52.99` | `42` | `10` | `-6.64` | `-23.81` |
| `Tier2000` | `227` (`12/215`) | `-27.95` | `-48.16` | `60` | `7` | `-4.12` | `-32.07` |
| `<3%` | `148` (`12/136`) | `-5.75` | `-74.89` | `45` | `0` | `+0.00` | `-5.75` |
| `3-10%` | `191` (`11/180`) | `-23.32` | `-42.68` | `51` | `15` | `-8.70` | `-32.02` |
| `10-15%` | `111` (`0/111`) | `-17.47` | `-38.06` | `22` | `2` | `-2.06` | `-19.53` |

- **Signo (+/-) & Maker vs Fallback Taker**: Positivos `23` (`5.11%`, `+0.09$`, med `+3.66 bp`) vs Negativos `427` (`94.89%`, `-46.63$`, med `-43.32 bp`). Ground-truth eventos: Maker-only `332` (`-33.80$`, `23` pos) vs Taker-fallback `118` (`26.22%`, `-12.73$`, `0` pos). Inferencia por fee (`>3.75 bp`) coincide `98.00%` (`9` desacuerdos = `7.63%` de fallbacks con llenado parcial Maker + Taker blended `2.17..3.17 bp`); espera `p50=9.981s`, `p90=60.02s`, `exit_queue_wait_ms==0` en `100.0%`.

### Contrafactual `market_1m` (+1h / +4h / +24h / EOF) & BC-01

| Horizonte | TP Hit (%) | Liqs Evitadas | Net Real AntiStub ($) | Net Contrafactual ($) | Delta (Real - CF) ($) | Slot-h Ahorradas | Signo |
|---|---:|---:|---:|---:|---:|---:|---|
| `+1h` | `145` (`32.22%`) | `0` | `-46.54` | `-61.78` | `+15.25` | `346.8` | `SAVED_MONEY` |
| `+4h` | `239` (`53.11%`) | `0` | `-46.54` | `-60.41` | `+13.87` | `1061.8` | `SAVED_MONEY` |
| `+24h` | `303` (`67.33%`) | `0` | `-46.54` | `-39.14` | `-7.39` | `3989.6` | `DESTROYED_MONEY` |
| `EOF` | `303` (`67.33%`) | `0` | `-46.54` | `-47.37` | `+0.83` | `6868.7` | `SAVED_MONEY` |

- **EOF por Regimen & BC-01**: `Base_NoHyper1200` `delta=+3.19$` (`76.6%` TP) vs `Hyper1200` `delta=-2.36$` (`62.5%` TP). Vetos BC-01 causados por stubs: `1,099,961` (`80.7%` de stubs); ahorro conservador BC-01 (`5141.0` slot-h saturadas) = `+20.76$` -> **neto combinado conservador `+21.59$`** (techo superior `+356.86$`).

### Sensibilidad Acotada (Cohorte fija `>=15m`, `N=659`) & Telemetria Bloque A

| Edad Min | Base `15% avg_win` (Evict / E1 / E2) | Hyper `12 bp W_op` (Evict / E1 / E2) | Hyper `17.23 bp W_op` (Evict / E1 / E2) |
|---:|---|---|---|
| `15m` | `529/659` / `-46.51$` / `-50.01$` | `637/659` / `-71.13$` / `-75.05$` | `637/659` / `-71.13$` / `-75.05$` |
| `20m` | `434/551` / `-48.12$` / `-51.19$` | `550/551` / `-72.76$` / `-76.24$` | `550/551` / `-72.76$` / `-76.24$` |
| `30m` | `369/480` / `-48.97$` / `-51.37$` | `480/480` / `-70.98$` / `-73.82$` | `480/480` / `-70.98$` / `-73.82$` |
| `60m` | `277/403` / `-56.00$` / `-57.78$` | `398/403` / `-88.62$` / `-90.99$` | `398/403` / `-88.62$` / `-90.99$` |

- **Telemetria V4.4 Bloque A (`stub_evict_maker_vs_taker, evict_wait_ms`)**: **`JUSTIFIED`** — Fee-threshold inference misclassifies 9/450 trades (7.6271% of 118 fallbacks) due to blended partial-maker+taker-fallback fees; fallback rate is 26.2222%, and trades.jsonl has exit_queue_wait_ms==0 on 100.0%.

## 3. Auditoria Profunda PruneEmergency (L2A `-9.45%` vs L2B `>=24h`)

- **Join TID-02**: `45/45` (`exact_1to1=True`). Estres `H43-09`: `E0=gross_e8-fee_in_e8-funding_e8 (0 exit taker fee); E1=net_e8 (VIP-0 5.5bp exit taker); ratio=exit_notional_e8/min_exit_l5_e8 (min positive of BV-01 1m exit-side L5 & exit_opp_l5_e8); extra_bps=0 if ratio<=0.20 else 5*(ratio-0.20) if ratio<=1.00 else min(500,10+15*(ratio-1.0)); E2=E1-round(exit_notional_e8*extra_bps/10000).`.

| Clase | n | E0 ($) | E1 Real ($) | E2 H43-09 ($) | Slip E2 ($) | Breaches `>20%`/`>100%` | Max `clip/L5` | CF `market_1m` ($) | Ahorro vs CF (E1 / E2) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `L2A` | `23` | `-598.56` | `-602.14` | `-609.09` | `6.95` | `7/4` | `3.337x` | `-387.15` | `-214.99` / `-221.93` |
| `L2B` | `22` | `-65.21` | `-66.73` | `-66.73` | `0.00` | `0/0` | `0.059x` | `-47.59` | `-19.14` / `-19.14` |
| `combined` | `45` | `-663.77` | `-668.87` | `-675.81` | `6.95` | `7/4` | `3.337x` | `-434.74` | `-234.13` / `-241.07` |

### Experimento Natural Pareado en Vivo (L2A ON vs Gemelos L2A OFF `trades U LS-01`)

| Ola Fisica | L2A (Pareados) | Gemelos (Liq / Open / TP / Oth) | L2A vs Gemelos E1/E2 ($) | CF `market_1m` (Liq/TP/Op) | L2A vs CF E1/E2 ($) |
|---|---:|---|---:|---|---:|
| `STRKUSDT_Long_Wave1` | `6` (`5`) | `16` (`0/14/0/2`) | `+3.29 / +3.29` | `0/1/5` | `-12.43` / `-12.43` |
| `STRKUSDT_Short_Wave1` | `4` (`4`) | `16` (`12/0/0/4`) | `+59.09 / +55.13` | `4/0/0` | `+112.99` / `+109.03` |
| `STRKUSDT_Short_Wave2` | `5` (`0`) | `0` (`0/0/0/0`) | `n/a (0 gemelos)` | `0/5/0` | `-107.73` / `-107.73` |
| `STRKUSDT_Short_Wave3` | `6` (`0`) | `0` (`0/0/0/0`) | `n/a (0 gemelos)` | `0/6/0` | `-199.05` / `-202.03` |
| `STRKUSDT_Short_Wave4` | `2` (`0`) | `0` (`0/0/0/0`) | `n/a (0 gemelos)` | `0/2/0` | `-8.78` / `-8.78` |
| **TOTAL OLAS** | `23` (`9`) | `med_dt=0.0s` | `+62.38` / `+58.42` | `15/15` | `-214.99` / `-221.93` |

### Descomposicion Full / Ex-STRK / Ex-THIN & Verificacion `SCAR-LOCK F-08`

| Corte / Universo | L2A (n / E1 $) | L2B (n / E1 $) | Liqs (n / $) | Total Tail ($) | L2 vs CF E1 ($) |
|---|---|---|---|---:|---:|
| `Full` | `23` / `-602.14` | `22` / `-66.73` | `12` / `-650.84` | `-1,319.70` | `-234.13` |
| `Ex-STRK` | `0` / `+0.00` | `22` / `-66.73` | `0` / `+0.00` | `-66.73` | `-19.14` |
| `Ex-THIN` | `0` / `+0.00` | `18` / `-61.17` | `0` / `+0.00` | `-61.17` | `-22.19` |
| `M3_11` | `0` / `+0.00` | `4` / `-14.35` | `0` / `+0.00` | `-14.35` | `-6.96` |
| `M5_HEAVY_17` | `0` / `+0.00` | `10` / `-33.05` | `0` / `+0.00` | `-33.05` | `-13.68` |
| `UNIVERSE_18` | `23` / `-602.14` | `8` / `-19.32` | `12` / `-650.84` | `-1,272.30` | `-213.48` |

- **L2B Cronico (`n=22`)**: `0` liqs evitadas, `8` habrian tocado TP, `12/22` terminaron mejor sin podar (`-19.14$` vs CF). Veredictos: `L2A=TAIL_ONLY_STRK_EXCLUSIVE_MIXED_REENTRY_DRAG`, `L2B=FAIL_ZERO_LIQS_AVOIDED_NET_AMPUTATION`, **`F08=F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS`**.
- **Discriminacion 1 Hz Blackboxes + OI**: `56` eventos -> `44` posiciones -> **`n_eff = 4` olas fisicas** -> **`UNDERPOWERED_N_EFF_LT_5`** (`statistically_significant = False`). `fast_drop_500_15m` (`<=900s`): `TP=0`, `FP=0` (`0%` disparo en ambas olas).

## 4. Delta Longitudinal (`63.18h -> 88.79h`), Congelamiento 0 Ciclos, Stepper & DirDrift

- **Meseta RSS Confirmada (`[63.18h..88.79h]`) -> `CONTINUED_DRIFT`**: `engine` `+10.98 KiB/h` (`end 11.54 MiB`), `feeder` **`+143.64 KiB/h`** (`end 78.58 MiB` vs H2 42h `+39.0 KiB/h`); combinado `90.12 MiB` -> **`102.07 MiB` @ 168h / `141.94 MiB` @ 432h** (`< 832 MiB`).
- **Disco & WS Reconnects**: `618.67 MiB` (tasa incremental `6.1722 MiB/h` vs acum `6.9636 MiB/h` -> `1170.3 MiB` @ 168h / `3008.7 MiB` @ 432h); WS `RECONNECT`: `31 -> 40` (`+9`).

### Delta Longitudinal por Familia y Brazo (16 Brazos, 4T exacto E8)

| Brazo / Familia | E_MTM Base ($) | E_MTM Cur ($) | Delta E_MTM ($) | Delta VL ($) | Delta F1/5 ($) | dTrades | dOpen | dCyc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **FAM `M3` (5)** | `16,544.94` | `16,485.76` | **`-59.17`** | `+22.52` | `+5.26` | `+568` | `+37` | `+0` |
| **FAM `M5` (5)** | `16,547.31` | `16,434.33` | **`-112.97`** | `+20.25` | `+6.23` | `+742` | `+61` | `+0` |
| **FAM `M4` (6)** | `18,746.32` | `18,576.45` | **`-169.87`** | `+10.19` | `+10.32` | `+1382` | `+15` | `+2` |
| `M3Ref` | `3,349.07` | `3,343.18` | `-5.89` | `+22.52` | `+0.00` | `+126` | `+9` | `+0` |
| `M3CycleV2` | `3,337.36` | `3,326.16` | `-11.20` | `+0.00` | `+0.00` | `+121` | `+8` | `+0` |
| `M3TargetV3` | `3,279.07` | `3,260.49` | `-18.58` | `+0.00` | `+0.00` | `+101` | `+6` | `+0` |
| `M3Target01` | `3,266.60` | `3,255.64` | `-10.96` | `+0.00` | `+0.00` | `+112` | `+8` | `+0` |
| `M3Manual` | `3,312.85` | `3,300.30` | `-12.55` | `+0.00` | `+5.26` | `+108` | `+6` | `+0` |
| `M5HeavyRef` | `3,348.72` | `3,327.70` | `-21.01` | `+20.25` | `+0.00` | `+152` | `+13` | `+0` |
| `M5HeavyCycleV2` | `3,324.37` | `3,308.91` | `-15.46` | `+0.00` | `+0.00` | `+146` | `+11` | `+0` |
| `M5HeavyTargetV3` | `3,266.69` | `3,239.38` | `-27.30` | `+0.00` | `+0.00` | `+145` | `+12` | `+0` |
| `M5HeavyTarget01` | `3,279.09` | `3,254.21` | `-24.88` | `+0.00` | `+0.00` | `+147` | `+13` | `+0` |
| `M5Manual` | `3,328.44` | `3,304.13` | `-24.31` | `+0.00` | `+6.23` | `+152` | `+12` | `+0` |
| `M4Ref` | `3,131.26` | `3,042.18` | `-89.08` | `+0.00` | `+0.00` | `+370` | `+4` | `+0` |
| `M4FortressV3` | `3,060.54` | `3,060.32` | `-0.22` | `+0.00` | `+0.00` | `+162` | `+3` | `+0` |
| `M4TargetV3` | `3,056.99` | `3,056.68` | `-0.30` | `+0.00` | `+0.00` | `+159` | `+3` | `+0` |
| `M4TargetV4` | `3,057.18` | `3,056.92` | `-0.25` | `+0.00` | `+0.00` | `+162` | `+3` | `+0` |
| `M4Target01` | `3,191.72` | `3,091.61` | `-100.11` | `+0.00` | `+0.00` | `+290` | `+1` | `+0` |
| `M4Manual` | `3,248.63` | `3,268.73` | `+20.10` | `+10.19` | `+10.32` | `+239` | `+1` | `+2` |
| **GLOBAL 16** | `51,838.56` | `51,496.55` | **`-342.01`** | `+52.96` | `+21.81` | `+2692` | `+113` | `+2` |

### Autopsia Congelamiento 0 Ciclos & Contraste Ref Option A+

- **Congelamiento (`2` ciclos en `25.60h`)**: Mayor acercamiento Target/Manual = `M4Manual Tier2000` (`best_gap = -11.80 bp`, `EOF -402.08 bp`); mayor acercamiento CycleV2 = `M5HeavyCycleV2 Tier100` (`min(r-theta) = +3.22 pp`, `r=38.22%` vs `theta=35.0%`).
- **Anclas Abiertas (`360` pos en 13 brazos, `-2,389.43$` drag rojo)**: `STRKUSDT` `-513.86$` (`21.5%`), `NEARUSDT` `-267.44$` (`11.2%`), `SOLUSDT` `-250.78$` (`10.5%`), `DOGEUSDT` `-241.13$` (`10.1%`), `DOTUSDT` `-228.13$` (`9.6%`), `ALGOUSDT` `-175.67$` (`7.3%`).
- **Contraste Ref Option A+ `vault_sweep`**: En la misma ventana congelada, Ref ejecuto **`3` sweeps nuevos (`+42.77$` bloqueados**; acumulado `12` sweeps = `73.38$`) frente a **`10.19$`** en los 13 brazos de ciclo.

### Bloque Stepper Limpio (`[T0..EOF] = 65.81h`, `hygiene_pass=True`, `acks_post_t0=0`)

| Familia | Manual 4T E1/E2 ($) | Ref 4T E2 ($) | CycleV2 4T E2 ($) | Manual-Ref E2 ($) | Manual-V2 E2 ($) | dVL / dF1/5 ($) |
|---|---:|---:|---:|---:|---:|---:|
| `M3` | `-14.71` / `-14.91` | `+34.47` | `+6.44` | `-49.38` | `-21.35` | `+6.37` / `+17.13` |
| `M5` | `-12.97` / `-13.56` | `+45.31` | `-14.37` | `-58.87` | `+0.81` | `+10.58` / `+23.26` |
| `M4` | `-66.23` / `-70.12` | `-120.95` | `-44.73` | `+50.83` | `-25.39` | `+10.19` / `+26.58` |

- **`M5Manual T2000 (50bp)` (`63.18h -> 88.79h`)**: `dT0` `+18.64$ -> +5.87$` (`E2 +4.86$`, `dF1/5 +14.29$`); sigue perdiendo vs `M5HeavyRef T2000` (`-17.35$` E2) y amplia ventaja sobre `M5HeavyCycleV2 T2000` (`+29.14$` E2).

### Activacion `EXP_05 DirDrift` & `StormShield A2.4`

- **Totales 64 snapshots**: `dir_drift = 61,680` (`{'M4Manual': 48820, 'M4TargetV3': 6430, 'M4TargetV4': 6430}`), `storm_shield A2.4 = 0`. Eventos 1m-dedup: `217` (`38` ventanas 15m).

| Simbolo (15m-dedup) | n | TP12 Bloqueados (%) | Adv `>=100bp` Pre-TP / Raw 4h | Ret 1h / 4h (bp) | EV Evitado 1h / 4h (bp) |
|---|---:|---:|---|---:|---:|
| `ENAUSDT` | `2` | `100.0%` | `0.0%` / `50.0%` | `+40.0` / `+51.0` | `-8.00` / `-8.00` |
| `PENDLEUSDT` | `10` | `100.0%` | `0.0%` / `10.0%` | `+82.7` / `+392.5` | `-8.00` / `-8.00` |
| `STRKUSDT` | `26` | `96.2%` | `7.7%` / `100.0%` | `-120.0` / `-408.4` | `+19.57` / `+1.24` |

- **Ventanas Pareadas M4 en Vivo**: DirDrift=ON (`M4TargetV3/V4/Manual`) `0` shorts en ventanas activas; `M4FortressV3` (OFF) `18` shorts (`0` liq, `0` L2A, `+2.83$`); `M4Ref` (OFF) `31` shorts (`2` L2A, `-63.45$`).

## 5. Mapa de Formulas Rust (`file:line`) & Comandos Verbatim (`168h / 432h` — `2027-01-11`)

| Componente | Formula Canonica | Referencia Rust |
|---|---|---|
| `AntiStub Level 0 & Hyper1200` | fr < 15% (1500 bps), age > 30m (1800s), closed_qty == 0, cost_e8 <= max(floor(15*max(0,avg_win_e8)/100), floor(wop_scaled*max(0,w_op_e8)/1e8)) with Hyper1200 wop_scaled=120_000 (12bp W_op); maker_bbo_evict then 60s timeout -> taker_fallback_close | `src/application/ablation_pruning.rs:76-135; src/application/ablation_pruning_state.rs:14-16,225-241; src/domain/arms/m2_steroids_core.rs:18-19` |
| `Emergency L2A & Chronic L2B` | L2A unconditional dist_liq <= 10% (ignores SF/net/cooldown, arms 30m symbol cooldown); L2B age >= 24h, MAE >= 600bp, cost_e8 <= sinking_fund_e8, realized_net - cost > 0, 15m global cooldown; Ref=L2A+L2B, Target01=L2A only (treasury=false), 10 Cycle/Target/Manual arms=OFF | `src/application/ablation_pruning.rs:44-63,167-194; src/application/ablation_pruning_state.rs:20-25; src/domain/arms/mod.rs:229-231; src/domain/arms/target01_ref_variants.rs:104-115` |
| `EXP_05 DirDrift 360m Hysteresis` | Closed 1m mid ring (361 samples, 360m warmup); exact integer cross-mult diff*10_000 >= 600*prev triggers directional veto (block_short on +600bp, block_long on -600bp), released only when drift falls inside 300bp hysteresis band | `src/application/ablation_dir_drift.rs:3-135,239-260` |
| `CycleFlushV2 / TargetMtmAll / Option A+ VaultSweep` | CycleFlushV2: LOCKED_24H, theta=min(35%,10%+1%*floor(h-24)), KEEP_30M babies_spared, NET_50_50 + Liq-Debt Carve-Out; TargetMtmAll: atomic BBO-5.5bp taker close when E_realizable >= W_base + floor(W_base*target_bps/10_000) | `src/application/ablation_cycle_flush.rs:108-296; src/application/ablation_target_cycle.rs:130-282` |

### Comandos Verbatim Reproducibles sin Cambios (`168h` / Corte Oficial `432h` 2027-01-11)

```powershell
# 1. Frozen R1, R2 & Master on 168h or 432h snapshot (replace <TAG> with 168h or 432h, <STAGE> with STAGE1_EXPLORATORY_168H or STAGE2_BLIND_OOS_432H)
python -B scripts/research/lab_v44_win_ceilings_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --out-json data_local/audit_v431_<TAG>/lab_v44_r1_<TAG>_results.json --stage-label <STAGE>
python -B scripts/research/lab_v44_cycles_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --out-json data_local/audit_v431_<TAG>/lab_v44_r2_<TAG>_results.json --stage-label <STAGE>
python -B scripts/research/lab_v44_master42h_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --r1-json data_local/audit_v431_<TAG>/lab_v44_r1_<TAG>_results.json --r2-json data_local/audit_v431_<TAG>/lab_v44_r2_<TAG>_results.json --out-json data_local/audit_v431_<TAG>/lab_v44_master_<TAG>_results.json --out-md DOCS/LAB_V44_MASTER_<TAG>_FORENSIC_AUDIT_REPORT.md --stage-label <STAGE>
# 2. Reusable Pruning & Longitudinal Delta Lab (zero code edits)
python -B scripts/research/lab_v44_pruning_audit_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --baseline-master-json data_local/audit_v431_63h/lab_v44_master_63h_results.json --current-master-json data_local/audit_v431_<TAG>/lab_v44_master_<TAG>_results.json --out-json data_local/audit_v431_<TAG>/lab_v44_pruning_audit_<TAG>_results.json --out-md DOCS/LAB_V44_PRUNING_AND_<TAG>_DELTA_REPORT.md --stage-label <STAGE>
```
