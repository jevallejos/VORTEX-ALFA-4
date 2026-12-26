# VORTEX-ALFA-4.4 — Pruning Forensic Audit & Longitudinal Delta Report (63.18h)

> **Stage**: `STAGE1_EXPLORATORY_63H` | **`K = 0`** | **Official Cut**: `2027-01-11` (`432h`) | **`promotion_forbidden_lt_432h = True`** | `M_cum_live = 344` (`t_crit = 4.1806`) | `run_id = v4_run_1798084901130496975` | `pulse_seq = 3791` (`63.1844h`) | `drift_e8 = 0` | `truncated_tail = 0` | `CANONICAL_SHA256 = cbe3b5f0a56e95c0af2e5bf6aa9cf2c9922b248a1ebca07dfded256f871cd83a`

## 1. Veredicto Ejecutivo Frio & Evolucion de Runners Congelados

| Eje Forense | Veredicto Frio | Evidencia Numerica Exacta (E8) | Regla Pre-432h |
|---|---|---|---|
| **AntiStub / Hyper1200 (L0)** | `MIXED_BC01_POSITIVE_HYPER_HURTS_DIRECT` | `374` cl (`-42.03$) + `18` op (`-8.74$`, `100%` en Base); direct EOF `-14.70$`, con BC-01 cons `+8.34$`; tel V4.4 Bloque A `JUSTIFIED` | `PROHIBIDO_PROMOVER` |
| **PruneEmergency L2A (-9.45%)** | `TAIL_ONLY_STRK_EXCLUSIVE_MIXED_REENTRY_DRAG` | `15` eventos (`-395.50$` E1 / `-399.46$` E2); Ola 1 ahorro +re-entrada Ola 2 destruye casi todo; Ex-STRK `0` L2A | `PROHIBIDO_PROMOVER` |
| **PruneEmergency L2B (>=24h)** | `FAIL_ZERO_LIQS_AVOIDED_NET_AMPUTATION` / `F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS` | `18` eventos (`-59.86$`), `0` liqs evitadas, `14/18` amputaciones (`-6.62$` vs CF) | `SCAR_LOCK_F08` |
| **Blackbox 1 Hz + OI Discrim.** | `UNDERPOWERED_N_EFF_LT_5` | `n_eff = 2` olas independientes (`< 5`), `fast_drop_500_15m` = `0%` en ambas olas; prohibido inferir significancia | `WAIT_432H` |
| **Freeze Ciclos & Ref Option A+** | `CYCLE_FREEZE_REF_SWEEPS_ACTIVE` | `0` ciclos en `20.70h` (`286 -> 286`); Ref bloqueo `+21.41$` en `3` sweeps vs `0.00$` en 13 brazos ciclo | `OBSERVE_ONLY` |
| **Stepper Limpio & DirDrift** | `HYGIENE_PASS=True / MIXED_DIRDRIFT` | `[T0..EOF] = 40.21h` (`0` acks post-T0); DirDrift `53,985` vetos (A2.4 `0`), protector en STRK y freno en PENDLE/ENA | `PROHIBIDO_PROMOVER` |
| **Salud Hardware (RSS / Disco)** | `CONFIRMED_PLATEAU` | `eng +6.8 KiB/h`, `feed -41.8 KiB/h`; comb `86.78 MiB` -> `89.22 MiB` @ 432h (`< 832 MiB`) | `HEALTHY` |

### Evolucion de los 3 Runners Congelados (`Baseline -> Current`)

| Metrica Congelada | Baseline (`42h`) | Actual (`63h`) | Delta |
|---|---:|---:|---:|
| Uptime / Pulsos | `42.48h` / `2549` | `63.18h` / `3791` | `+20.70h` |
| Trades Cerrados / Abiertos LS-01 | `14916` / `543` | `17735` / `331` | `+2819` / `-212` |
| Master Cert / Drift E8 / TruncTail | `17/17` / `0` / `0` | `17/17` / `0` / `0` | `0 drift` |
| R1 (`dedup_n` / Veredicto) | `838` / `FALSADO_CONFIRMA_F07` | `1027` / `FALSADO_CONFIRMA_F07` | `+189` |
| R2 `max|t_NW| ex-liq` / Master `max|t_NW6|` | `1.8867` / `1.9402` | `2.3827` / `2.4501` | `0/17 >= 4.1806` |

## 2. Auditoria Profunda AntiStub (Nivel 0 / Hyper1200)

- **Join TID-02 & Censura Derecha**: `436` eventos (`374` `maker_bbo_evict`, `62` `taker_fallback_close`), join `1:1 = 100.00%` (`exact_1to1=True`, `e8_drift=0`).
- **Poblacion Unificada (`392`)**: `374` `PruneAntiStub` cerrados (`-42.03$`, fees `4.55$`) + `18` stubs abiertos `<15%` LS-01 (`-8.74$`, hold `9.1h..46.9h`). **`18/18` abiertos atrapados en `Base_NoHyper1200` vs `0` en `Hyper1200`** (censura derecha oculta `17.22%` de la perdida total).

| Segmento | Cerrados (+/-) | Net Cerrado ($) | Mean bps | Taker FB | Abiertos `<15%` | Open MTM ($) | Unificado ($) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Base_NoHyper1200` | `126` (`10/116`) | `-4.43` | `-29.97` | `33` | `18` | `-8.74` | `-13.18` |
| `Hyper1200_12bpWop` | `248` (`13/235`) | `-37.60` | `-68.02` | `29` | `0` | `+0.00` | `-37.60` |
| `M3` | `68` (`9/59`) | `-5.96` | `-44.51` | `6` | `4` | `-1.61` | `-7.58` |
| `M5` | `120` (`10/110`) | `-15.62` | `-49.02` | `21` | `5` | `-1.93` | `-17.55` |
| `M4` | `186` (`4/182`) | `-20.45` | `-63.10` | `35` | `9` | `-5.20` | `-25.65` |
| `Tier100` | `10` (`0/10`) | `-0.07` | `-69.61` | `1` | `0` | `+0.00` | `-0.07` |
| `Tier200` | `30` (`0/30`) | `-1.08` | `-77.22` | `6` | `1` | `-0.32` | `-1.39` |
| `Tier1000` | `147` (`11/136`) | `-15.79` | `-55.78` | `23` | `10` | `-5.15` | `-20.94` |
| `Tier2000` | `187` (`12/175`) | `-25.10` | `-50.44` | `32` | `7` | `-3.28` | `-28.37` |
| `<3%` | `121` (`12/109`) | `-4.58` | `-80.83` | `19` | `0` | `+0.00` | `-4.58` |
| `3-10%` | `160` (`11/149`) | `-20.63` | `-44.27` | `30` | `16` | `-7.03` | `-27.66` |
| `10-15%` | `93` (`0/93`) | `-16.82` | `-40.65` | `13` | `2` | `-1.71` | `-18.53` |

- **Signo (+/-) & Maker vs Fallback Taker**: Positivos `23` (`6.15%`, `+0.09$`, med `+3.66 bp`) vs Negativos `351` (`93.85%`, `-42.12$`, med `-51.86 bp`). Ground-truth eventos: Maker-only `312` (`-32.84$`, `23` pos) vs Taker-fallback `62` (`16.58%`, `-9.19$`, `0` pos). Inferencia por fee (`>3.75 bp`) coincide `97.59%` (`9` desacuerdos = `14.52%` de fallbacks con llenado parcial Maker + Taker blended `2.17..3.17 bp`); espera `p50=9.551s`, `p90=60.007s`, `exit_queue_wait_ms==0` en `100.0%`.

### Contrafactual `market_1m` (+1h / +4h / +24h / EOF) & BC-01

| Horizonte | TP Hit (%) | Liqs Evitadas | Net Real AntiStub ($) | Net Contrafactual ($) | Delta (Real - CF) ($) | Slot-h Ahorradas | Signo |
|---|---:|---:|---:|---:|---:|---:|---|
| `+1h` | `128` (`34.22%`) | `0` | `-42.03` | `-54.48` | `+12.45` | `282.2` | `SAVED_MONEY` |
| `+4h` | `212` (`56.68%`) | `0` | `-42.03` | `-53.65` | `+11.62` | `865.5` | `SAVED_MONEY` |
| `+24h` | `276` (`73.80%`) | `0` | `-42.03` | `-21.23` | `-20.80` | `2809.2` | `DESTROYED_MONEY` |
| `EOF` | `276` (`73.80%`) | `0` | `-42.03` | `-27.33` | `-14.70` | `3511.2` | `DESTROYED_MONEY` |

- **EOF por Regimen & BC-01**: `Base_NoHyper1200` `delta=-0.30$` (`82.5%` TP) vs `Hyper1200` `delta=-14.39$` (`69.4%` TP). Vetos BC-01 causados por stubs: `1,036,607` (`79.4%` de stubs); ahorro conservador BC-01 (`2481.2` slot-h saturadas) = `+23.03$` -> **neto combinado conservador `+8.34$`** (techo superior `+207.01$`).

### Sensibilidad Acotada (Cohorte fija `>=15m`, `N=557`) & Telemetria Bloque A

| Edad Min | Base `15% avg_win` (Evict / E1 / E2) | Hyper `12 bp W_op` (Evict / E1 / E2) | Hyper `17.23 bp W_op` (Evict / E1 / E2) |
|---:|---|---|---|
| `15m` | `437/557` / `-36.19$` / `-39.27$` | `535/557` / `-61.52$` / `-64.93$` | `535/557` / `-61.52$` / `-64.93$` |
| `20m` | `358/460` / `-37.24$` / `-40.00$` | `459/460` / `-62.96$` / `-66.04$` | `459/460` / `-62.96$` / `-66.04$` |
| `30m` | `308/404` / `-37.45$` / `-39.55$` | `404/404` / `-62.70$` / `-65.16$` | `404/404` / `-62.70$` / `-65.16$` |
| `60m` | `227/333` / `-44.37$` / `-45.97$` | `333/333` / `-80.78$` / `-82.91$` | `333/333` / `-80.78$` / `-82.91$` |

- **Telemetria V4.4 Bloque A (`stub_evict_maker_vs_taker, evict_wait_ms`)**: **`JUSTIFIED`** — Fee-threshold inference misclassifies 9/374 trades (14.5161% of 62 fallbacks) due to blended partial-maker+taker-fallback fees; fallback rate is 16.5775%, and trades.jsonl has exit_queue_wait_ms==0 on 100.0%.

## 3. Auditoria Profunda PruneEmergency (L2A `-9.45%` vs L2B `>=24h`)

- **Join TID-02**: `33/33` (`exact_1to1=True`). Estres `H43-09`: `E0=gross_e8-fee_in_e8-funding_e8 (0 exit taker fee); E1=net_e8 (VIP-0 5.5bp exit taker); ratio=exit_notional_e8/min_exit_l5_e8 (min positive of BV-01 1m exit-side L5 & exit_opp_l5_e8); extra_bps=0 if ratio<=0.20 else 5*(ratio-0.20) if ratio<=1.00 else min(500,10+15*(ratio-1.0)); E2=E1-round(exit_notional_e8*extra_bps/10000).`.

| Clase | n | E0 ($) | E1 Real ($) | E2 H43-09 ($) | Slip E2 ($) | Breaches `>20%`/`>100%` | Max `clip/L5` | CF `market_1m` ($) | Ahorro vs CF (E1 / E2) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `L2A` | `15` | `-393.22` | `-395.50` | `-399.46` | `3.96` | `3/2` | `3.337x` | `-420.96` | `+25.46` / `+21.50` |
| `L2B` | `18` | `-58.40` | `-59.86` | `-59.86` | `0.00` | `0/0` | `0.059x` | `-53.24` | `-6.62` / `-6.62` |
| `combined` | `33` | `-451.62` | `-455.36` | `-459.32` | `3.96` | `3/2` | `3.337x` | `-474.20` | `+18.84` / `+14.88` |

### Experimento Natural Pareado en Vivo (L2A ON vs Gemelos L2A OFF `trades U LS-01`)

| Ola Fisica | L2A (Pareados) | Gemelos (Liq / Open / TP / Oth) | L2A vs Gemelos E1/E2 ($) | CF `market_1m` (Liq/TP/Op) | L2A vs CF E1/E2 ($) |
|---|---:|---|---:|---|---:|
| `STRKUSDT_Long_Wave1` | `6` (`5`) | `16` (`0/15/0/1`) | `+5.61 / +5.61` | `0/0/6` | `+20.20` / `+20.20` |
| `STRKUSDT_Short_Wave1` | `4` (`4`) | `16` (`12/0/0/4`) | `+59.09 / +55.13` | `4/0/0` | `+112.99` / `+109.03` |
| `STRKUSDT_Short_Wave2` | `5` (`0`) | `0` (`0/0/0/0`) | `n/a (0 gemelos)` | `0/5/0` | `-107.73` / `-107.73` |
| **TOTAL OLAS** | `15` (`9`) | `med_dt=0.0s` | `+64.70` / `+60.74` | `15/15` | `+25.46` / `+21.50` |

### Descomposicion Full / Ex-STRK / Ex-THIN & Verificacion `SCAR-LOCK F-08`

| Corte / Universo | L2A (n / E1 $) | L2B (n / E1 $) | Liqs (n / $) | Total Tail ($) | L2 vs CF E1 ($) |
|---|---|---|---|---:|---:|
| `Full` | `15` / `-395.50` | `18` / `-59.86` | `12` / `-650.84` | `-1,106.19` | `+18.84` |
| `Ex-STRK` | `0` / `+0.00` | `18` / `-59.86` | `0` / `+0.00` | `-59.86` | `-6.62` |
| `Ex-THIN` | `0` / `+0.00` | `14` / `-54.30` | `0` / `+0.00` | `-54.30` | `-7.53` |
| `M3_11` | `0` / `+0.00` | `4` / `-14.35` | `0` / `+0.00` | `-14.35` | `-7.61` |
| `M5_HEAVY_17` | `0` / `+0.00` | `8` / `-32.28` | `0` / `+0.00` | `-32.28` | `+0.51` |
| `UNIVERSE_18` | `15` / `-395.50` | `6` / `-13.23` | `12` / `-650.84` | `-1,059.56` | `+25.94` |

- **L2B Cronico (`n=18`)**: `0` liqs evitadas, `4` habrian tocado TP, `14/18` terminaron mejor sin podar (`-6.62$` vs CF). Veredictos: `L2A=TAIL_ONLY_STRK_EXCLUSIVE_MIXED_REENTRY_DRAG`, `L2B=FAIL_ZERO_LIQS_AVOIDED_NET_AMPUTATION`, **`F08=F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS`**.
- **Discriminacion 1 Hz Blackboxes + OI**: `45` eventos -> `33` posiciones -> **`n_eff = 2` olas fisicas** -> **`UNDERPOWERED_N_EFF_LT_5`** (`statistically_significant = False`). `fast_drop_500_15m` (`<=900s`): `TP=0`, `FP=0` (`0%` disparo en ambas olas).

## 4. Delta Longitudinal (`42.48h -> 63.18h`), Congelamiento 0 Ciclos, Stepper & DirDrift

- **Meseta RSS Confirmada (`[42.48h..63.18h]`) -> `CONFIRMED_PLATEAU`**: `engine` `+6.77 KiB/h` (`end 11.22 MiB`), `feeder` **`-41.78 KiB/h`** (`end 75.56 MiB` vs H2 42h `+324.5 KiB/h`); combinado `86.78 MiB` -> **`87.48 MiB` @ 168h / `89.22 MiB` @ 432h** (`< 832 MiB`).
- **Disco & WS Reconnects**: `460.66 MiB` (tasa incremental `6.3904 MiB/h` vs acum `7.2852 MiB/h` -> `1224.3 MiB` @ 168h / `3147.6 MiB` @ 432h); WS `RECONNECT`: `27 -> 31` (`+4`).

### Delta Longitudinal por Familia y Brazo (16 Brazos, 4T exacto E8)

| Brazo / Familia | E_MTM Base ($) | E_MTM Cur ($) | Delta E_MTM ($) | Delta VL ($) | Delta F1/5 ($) | dTrades | dOpen | dCyc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **FAM `M3` (5)** | `16,583.86` | `16,544.94` | **`-38.92`** | `+11.06` | `+5.90` | `+619` | `-58` | `+0` |
| **FAM `M5` (5)** | `16,578.28` | `16,547.31` | **`-30.98`** | `+10.36` | `+6.87` | `+787` | `-93` | `+0` |
| **FAM `M4` (6)** | `18,869.70` | `18,746.32` | **`-123.38`** | `+0.00` | `+8.33` | `+1413` | `-61` | `+0` |
| `M3Ref` | `3,344.23` | `3,349.07` | `+4.84` | `+11.06` | `+0.00` | `+138` | `-15` | `+0` |
| `M3CycleV2` | `3,337.01` | `3,337.36` | `+0.35` | `+0.00` | `+0.00` | `+129` | `-13` | `+0` |
| `M3TargetV3` | `3,301.81` | `3,279.07` | `-22.74` | `+0.00` | `+0.00` | `+105` | `-9` | `+0` |
| `M3Target01` | `3,286.72` | `3,266.60` | `-20.12` | `+0.00` | `+0.00` | `+129` | `-10` | `+0` |
| `M3Manual` | `3,314.10` | `3,312.85` | `-1.26` | `+0.00` | `+5.90` | `+118` | `-11` | `+0` |
| `M5HeavyRef` | `3,342.88` | `3,348.72` | `+5.83` | `+10.36` | `+0.00` | `+170` | `-18` | `+0` |
| `M5HeavyCycleV2` | `3,321.97` | `3,324.37` | `+2.41` | `+0.00` | `+0.00` | `+153` | `-18` | `+0` |
| `M5HeavyTargetV3` | `3,299.59` | `3,266.69` | `-32.90` | `+0.00` | `+0.00` | `+152` | `-20` | `+0` |
| `M5HeavyTarget01` | `3,284.17` | `3,279.09` | `-5.08` | `+0.00` | `+0.00` | `+161` | `-17` | `+0` |
| `M5Manual` | `3,329.67` | `3,328.44` | `-1.23` | `+0.00` | `+6.87` | `+151` | `-20` | `+0` |
| `M4Ref` | `3,122.90` | `3,131.26` | `+8.37` | `+0.00` | `+0.00` | `+382` | `-9` | `+0` |
| `M4FortressV3` | `3,097.99` | `3,060.54` | `-37.44` | `+0.00` | `+0.00` | `+191` | `-11` | `+0` |
| `M4TargetV3` | `3,094.44` | `3,056.99` | `-37.45` | `+0.00` | `+0.00` | `+191` | `-11` | `+0` |
| `M4TargetV4` | `3,094.61` | `3,057.18` | `-37.43` | `+0.00` | `+0.00` | `+191` | `-11` | `+0` |
| `M4Target01` | `3,173.90` | `3,191.72` | `+17.82` | `+0.00` | `+0.00` | `+267` | `-8` | `+0` |
| `M4Manual` | `3,285.87` | `3,248.63` | `-37.25` | `+0.00` | `+8.33` | `+191` | `-11` | `+0` |
| **GLOBAL 16** | `52,031.84` | `51,838.56` | **`-193.28`** | `+21.41` | `+21.10` | `+2819` | `-212` | `+0` |

### Autopsia Congelamiento 0 Ciclos & Contraste Ref Option A+

- **Congelamiento (`0` ciclos en `20.70h`)**: Mayor acercamiento Target/Manual = `M5HeavyTarget01 Tier2000` (`best_gap = -29.55 bp`, `EOF -65.39 bp`); mayor acercamiento CycleV2 = `M5HeavyCycleV2 Tier100` (`min(r-theta) = +8.95 pp`, `r=43.95%` vs `theta=35.0%`).
- **Anclas Abiertas (`273` pos en 13 brazos, `-1,930.19$` drag rojo)**: `STRKUSDT` `-493.80$` (`25.6%`), `SOLUSDT` `-371.95$` (`19.3%`), `PENDLEUSDT` `-232.23$` (`12.0%`), `DOTUSDT` `-208.20$` (`10.8%`), `DOGEUSDT` `-171.70$` (`8.9%`), `ALGOUSDT` `-127.68$` (`6.6%`).
- **Contraste Ref Option A+ `vault_sweep`**: En la misma ventana congelada, Ref ejecuto **`3` sweeps nuevos (`+21.41$` bloqueados**; acumulado `9` sweeps = `30.60$`) frente a **`0.00$`** en los 13 brazos de ciclo.

### Bloque Stepper Limpio (`[T0..EOF] = 40.21h`, `hygiene_pass=True`, `acks_post_t0=0`)

| Familia | Manual 4T E1/E2 ($) | Ref 4T E2 ($) | CycleV2 4T E2 ($) | Manual-Ref E2 ($) | Manual-V2 E2 ($) | dVL / dF1/5 ($) |
|---|---:|---:|---:|---:|---:|---:|
| `M3` | `-2.16` / `-2.36` | `+40.36` | `+17.64` | `-42.72` | `-20.00` | `+6.37` / `+11.88` |
| `M5` | `+11.35` / `+10.75` | `+66.32` | `+1.09` | `-55.57` | `+9.66` | `+10.58` / `+17.03` |
| `M4` | `-84.29` / `-84.29` | `-31.87` | `-44.51` | `-52.42` | `-39.78` | `+0.00` / `+16.26` |

- **`M5Manual T2000 (50bp)` (`42.48h -> 63.18h`)**: `dT0` `+14.61$ -> +18.64$` (`E2 +17.63$`, `dF1/5 +10.71$`); sigue perdiendo vs `M5HeavyRef T2000` (`-17.15$` E2) y amplia ventaja sobre `M5HeavyCycleV2 T2000` (`+32.28$` E2).

### Activacion `EXP_05 DirDrift` & `StormShield A2.4`

- **Totales 64 snapshots**: `dir_drift = 53,985` (`{'M4Manual': 41125, 'M4TargetV3': 6430, 'M4TargetV4': 6430}`), `storm_shield A2.4 = 0`. Eventos 1m-dedup: `217` (`38` ventanas 15m).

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
