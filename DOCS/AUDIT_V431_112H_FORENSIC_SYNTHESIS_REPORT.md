# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `112.44h` (Sintesis Ejecutiva Multi-Agente)

> **Epistemic Gate**: `STAGE1_EXPLORATORY_112H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True` | **Corte Oficial**: `2027-01-11 01:01 CLT` (`432 h`) | **Produccion**: `sniper-tokio-4` **`NO-TOUCH`** | **CANONICAL_SHA256**: `b6d2ff788a632a65` (`b6d2ff788a632a654bb3f799bf506b74cbc4b7093aef899343b5138e731830e4`) | **run_id**: `v4_run_1798084901130496975` (`v4.3.1`) | **uptime_h**: `112.44h` (`pulse_seq = 6,746`) | **drift_e8**: `0 (64/64)` | **truncated_tail**: `0 (0 mid-corrupt)`

> **Etiquetas Epistemicas (6, separacion estricta)**: `[EMPIRICAL_REAL_112H]` `[EXACT_REACCOUNTING_E8]` `[KAPLAN_MEIER_SURVIVAL]` `[COUNTERFACTUAL_E8]` `[MODEL_PROXY]` `[INFERENCE]`.

## 1. Veredicto Ejecutivo `112.44h` (`NO-TOUCH`, `K = 0`) + Evolucion Longitudinal `42.48h -> 63.18h -> 88.79h -> 112.44h`

- **Dictamen Frio `[EMPIRICAL_REAL_112H]` + `[INFERENCE]`**: **`0/17`** pares Master alcanzan `t_crit = 4.1806` (`max|t_NW6| = 2.0734` en `M3T1-M3Ref`, `max|t_auto| = 2.0585`), **`0/324`** celdas Vault15 (`max=2.0738`) y **`0/324`** Opt1 (`max=2.0949`). Produccion **`sniper-tokio-4`** permanece estrictamente **`NO-TOUCH`** hasta el corte oficial **`2027-01-11 01:01 CLT`** (`432 h`, faltan `319.56 h`; `55.56 h` al corte `168 h`). `K = 0` (`M_cum_live = 344`, `promotion_forbidden_lt_432h = True`).
- **Sintesis `88.79h -> 112.44h` (`+23.65h`, `+1,419` pulsos, `+6,117` trades)**: (1) Ola `+17` liqs (`12->29`, primeras `3` Ex-STRK `EDEN`, `M3=0/M5=0`, `n_eff_liq=3<5`); (2) SRE `MemoryHigh=832 MiB` cruzado empiricamente (`events.high=35`, `pgsteal=100%`, `swap=0`, PSI `747 us`) -> **`reclaim_without_throttling_proven=True`**, `web` `WATCH` pre-`432h` y `M4F3 T200 Spared=2` preview esperado (`0` bug); (3) Lider V4.4 revertido (`V2NC-RefP = +$105.24` Full, `Ref_Pure` lidera `M3 +$7.90`, `VL_surv $57.00` vs `$7.07`); (4) `CRIT_3` degradado (`p=0.074->0.371`) y `CRIT_2` bloqueado (`Ex-STRK -$31.66`, `n_eff_liq=3<5`).

| Metrica (`[EMPIRICAL_REAL_112H]`) | `42.48h` | `63.18h` | `88.79h` | **`112.44h` (Actual)** |
|---|---:|---:|---:|---:|
| `uptime_h` / `pulses` | `42.48h` / `2,549` | `63.18h` / `3,791` | `88.79h` / `5,327` | **`112.44h` / `6,746`** |
| `trades` / `open` | `14,916` / `543` | `17,735` / `331` | `20,427` / `444` | **`26,544` / `329`** |
| `cycles` / `liqs` | `286` / `12` | `286` / `12` | `288` / `12` | **`288` / `29`** (`+17`) |
| `cert` / `drift_e8` | `17/17` / `0` | `17/17` / `0` | `17/17` / `0` | **`17/17` / `0`** (`trunc=0`, `0` mid) |
| `R1` Win Ceilings | `SCAR` (`838`, `-3.78bp`, `t=-7.05`) | `SCAR` (`1027`, `-3.59bp`, `t=-7.25`) | `SCAR` (`1233`, `-3.18bp`, `t=-6.60`) | **`SCAR` (`1602`, `-3.16bp`, `t=-7.49`)** |
| `R2` Cycles / Stepper | `UNDR` (`V3 61.9%`, `T0 19.5h`) | `UNDR` (`V3 83.3%`, `T0 40.2h`) | `UNDR` (`V3 92.9%`, `T0 65.8h`) | **`UNDR` (`V3 92.9%`, `T0 89.5h`)** |
| `R3` Universos | `WAIT` (`-221.33$`, exS `+31.39$`) | `WAIT` (`-217.80$`, exS `+1.57$`) | `WAIT` (`-300.99$`, exS `+8.36$`) | **`WAIT` (`-388.19$`, exS `-28.13$`)** |
| `R4` `PA-01` | `SCAR` (`11496`, `-5.88bp`, `0/12`) | `SCAR` (`13703`, `-5.93bp`, `0/12`) | `SCAR` (`16340`, `-5.94bp`, `0/12`) | **`SCAR` (`22281`, `-6.09bp`, `0/12`)** |
| `R5` Zombis `>=8h` | `SCAR` (`439`, `0` resc, `F1/5 $98.36`) | `SCAR` (`502`, `13` resc, `F1/5 $119.46`) | `SCAR` (`541`, `14` resc, `F1/5 $141.27`) | **`SCAR` (`724`, `10` resc, `F1/5 $173.65`)** |
| `AntiStub (L0)` | `n/a` | `374` (`-$42.03`) | `450` (`-$46.54`) | **`610` (`-$61.92`)** (`+160`) |
| `PruneEmergency` `L2A / L2B` | `15 (-$395.50)` / `12 (-$33.77)` | `15 (-$395.50)` / `18 (-$59.86)` | `23 (-$602.14)` / `22 (-$66.73)` | **`44 (-$1,096.34)` / `43 (-$293.35)`** |
| `max|t_NW6|` (`t_auto`) / pass | `1.9402` (`1.8867`) / `0/17` | `2.4501` (`2.3827`) / `0/17` | `2.3499` (`2.2749`) / `0/17` | **`2.0734` (`2.0585`) / `0/17`** |

## 2. Autopsia Ola `+17` Liquidaciones (`12 -> 29`), `L2A/L2B` en `M3`/`M5`/`M4` (`DOTUSDT` y `STRKUSDT Long`) y `n_eff_liq`

- **Ola `+17` Liquidaciones (`100% Long`, `exact_1to1=True`) `[EMPIRICAL_REAL_112H]`**: Acumulado `12 -> 29` (`-$650.84 -> -$1,336.77`, nuevas `-$685.94`): **`14` `STRKUSDT Long`** (`-$669.97`, hold `92.14h`, `M4F3/V3/V4` 4T + `M4Manual T100/200`) + **primeras `3` Ex-STRK `EDENUSDT Long`** (`-$15.96`, hold `62.93h`, `M4FortressV3, M4TargetV3, M4TargetV4` `Tier200`). Aislamiento por familia: **`M3=0` / `M5=0` / `M4=29`** (`STRK 89.66%`).
- **`near10` (`44 -> 90`) & `n_eff_liq` `[EMPIRICAL_REAL_112H]` + `[INFERENCE]`**: `+46` eventos `near_liq_10pct` (blackboxes `56->119`, `all_liq_had_near10=True`; nuevos: `PENDLEUSDT:14`, `DOTUSDT:11`, `ALGOUSDT:10`, `EDENUSDT:4`, `APTUSDT:3`, `STRKUSDT:3`, `ENAUSDT:1`). **`n_eff_liq: 1 -> 3 < 5`** (`ex_strk=1`) -> **`UNDERPOWERED_N_EFF_LT_5`**; olas blackbox totales `4 -> 12` (permutacion 500x `p=0.2036`, `sig=False`).

| Segmento `L2A / L2B` (`H43-09`) | n | `E0 / E1 / E2` ($) | Slip | `>20/>100` (MaxL5) | CF `[COUNTERFACTUAL_E8]` | Ahorro vs CF `E0 / E1 / E2` ($) |
|---|---:|---|---:|---|---|---:|
| `L2A` acum `88h` | `23` | `-$598.56` / `-$602.14` / `-$609.09` | `$6.95` | `7/4` (`3.34x`) | `-$387.15` (`4L,14T,5O`) | `-$211.41` / `-$214.99` / `-$221.93` |
| `L2A` prev reval `@112h` | `23` | `-$598.56` / `-$602.14` / `-$609.09` | `$6.95` | `7/4` (`3.34x`) | `-$496.90` (`9L,14T,0O`) | `-$101.66` / `-$105.24` / `-$112.19` |
| `L2A` nuevas `88->112h` | `21` | `-$491.60` / `-$494.20` / `-$521.38` | `$27.19` | `14/8` (`9.45x`) | `-$460.69` (`0L,0T,21O`) | `-$30.90` / `-$33.50` / `-$60.69` |
| **`L2A` acum `112h`** | `44` | `-$1,090.16` / `-$1,096.34` / `-$1,130.47` | `$34.13` | `21/12` (`9.45x`) | `-$957.59` (`9L,14T,21O`) | `-$132.56` / `-$138.74` / `-$172.87` |
| `L2B` acum `88h` | `22` | `-$65.21` / `-$66.73` / `-$66.73` | `$0.00` | `0/0` (`0.06x`) | `-$47.59` (`0L,8T,14O`) | `-$17.62` / `-$19.14` / `-$19.14` |
| `L2B` nuevas `88->112h` | `21` | `-$224.25` / `-$226.62` / `-$226.63` | `$0.01` | `1/0` (`0.57x`) | `-$289.73` (`0L,0T,21O`) | `+$65.48` / `+$63.11` / `+$63.10` |
| **`L2B` acum `112h`** | `43` | `-$289.46` / `-$293.35` / `-$293.35` | `$0.01` | `1/0` (`0.57x`) | `-$360.88` (`0L,10T,33O`) | `+$71.42` / `+$67.54` / `+$67.53` |

- **Desglose `L2A/L2B` & Balance CF (`exact_1to1=True`, `E0>=E1>=E2=True`)**: `M3Ref`: L2A `0` (`+0`) / L2B `10` (`+6`) | `M3Target01`: L2A `1` (`+1`) / L2B `0` (`+0`) | `M5HeavyRef`: L2A `0` (`+0`) / L2B `20` (`+10`) | `M4Ref`: L2A `21` (`+9`) / L2B `13` (`+5`) | `M4Target01`: L2A `22` (`+11`) / L2B `0` (`+0`). **`L2A` NO volteo a positivo global** (`E0 -$132.56 / E1 -$138.74 / E2 -$172.87`): redujo deficit desde `-$214.99` por `STRK Long` (`+$167.15`), pero `STRK Short` (`-$202.56`) y `Ex-STRK` (`-$103.33`) lo mantienen negativo; **`M4Ref`** ya suma **`+$42.44`** E1 vs **`M4Target01` `-$187.42`**. **`L2B` volteo a `+$67.54` E1** (`0` liqs evitadas), explicado **`100.9%`** por el gemelo `XLMUSDT T2000` (`+$68.16`); `F-08` pasa a **`F08_CHALLENGED_REVIEW_EX_STRK_METRICS`** solo por `Ex-STRK liqs = 3 > 0` mientras **`Ex-STRK L2A+L2B = -$35.79` E1**.
- **Primer `L2A` en `M3`/Ex-THIN (`DOTUSDT Long`) & Liderazgo `M3Ref` `[EMPIRICAL_REAL_112H]`**: Unico `L2A` `DOTUSDT Long` en **`M3Target01 Tier1000`** (`tid=534`, `dist_liq=9.99%`, E1=E2 `-$31.14`, CF `-$37.38`, **`+$6.24`** vs CF); **`0` `L2A` en `M3Ref` y `0` en `M5`** (`11` `DOT near10`). En `M3`, `M3Ref` realizo **`-$47.92`** (`$132.65 -> $84.73`, por `L2B`), pero su uPnL abierto mejoro `+$41.41` (`-$89.48 -> -$48.07`), manteniendo **`#1` en M3 MTM (`+$36.66`)** con brecha **`+$56.00`** sobre `M3CycleV2` (desde `+$17.01`).

| Universo (`23/23` `[EMPIRICAL_REAL_112H]`) | Syms | Trades / Open | Realized ($) | Open uPnL ($) | **Total MTM ($)** | Liq / L2A / L2B / n10 |
|---|---:|---:|---:|---:|---:|---:|
| `ALL_23` Full | `23` | `26,544` / `329` | `+$1,229.37` | `-$3,744.88` | **`-$2,515.51`** | `29` / `44` / `43` / `90` |
| `ALL_23` Ex-STRK | `22` | `24,409` / `308` | `+$2,871.30` | `-$3,302.96` | **`-$431.66`** | `3` / `15` / `43` / `46` |
| `ALL_23` Ex-THIN | `18` | `18,091` / `261` | `+$2,428.54` | `-$2,909.59` | **`-$481.04`** | `0` / `1` / `38` / `14` |
| `M3_11` (M3 fam) | `11` | `5,131` / `65` | `+$616.42` | `-$823.92` | **`-$207.50`** | `0` / `1` / `10` / `7` |
| `M5_17` (M5 fam) | `17` | `6,872` / `123` | `+$861.56` | `-$1,379.25` | **`-$517.69`** | `0` / `0` / `20` / `7` |
| `UNIVERSE_18` (M4 Full) | `18` | `14,541` / `141` | `-$248.61` | `-$1,541.72` | **`-$1,790.32`** | `29` / `43` / `13` / `76` |
| `UNIVERSE_18` (M4 Ex-STRK) | `17` | `12,406` / `120` | `+$1,393.32` | `-$1,099.79` | **`+$293.53`** | `3` / `14` / `13` / `32` |
| `UNIVERSE_18` (M4 Ex-THIN) | `13` | `6,088` / `73` | `+$950.57` | `-$706.42` | **`+$244.15`** | `0` / `0` / `8` / `0` |

- **Extremos `23/23` Simbolos & Watchlist Abiertas Criticas (`329` op, `2 <=5%`, `17 <=10%` `-$535.92`, `178 <=15%`)**: Peores 5: `STRKUSDT` `-$2,083.85` (`L=26/A=29/B=0`), `SOLUSDT` `-$594.17` (`L=0/A=0/B=9`), `PENDLEUSDT` `-$353.19` (`L=0/A=5/B=0`), `DOGEUSDT` `-$347.67` (`L=0/A=0/B=4`), `APTUSDT` `-$328.34` (`L=0/A=0/B=4`). Mejores 5: `UNIUSDT` `+$446.01` (`L=0/A=0`), `EDENUSDT` `+$318.49` (`L=3/A=3`), `NEARUSDT` `+$301.82` (`L=0/A=0`), `LINKUSDT` `+$246.11` (`L=0/A=0`), `XRPUSDT` `+$233.20` (`L=0/A=0`). **Watchlist viva `<=10%`**: `M4Manual T1000 STRK` (**`1.50%`**, `-$59.34`), `M4Manual T2000 STRK` (**`3.22%`**, `-$107.62`), `M4Manual T2000 EDEN` (**`6.65%`**, `-$58.76`), **`11` `DOTUSDT`** (`8.08%`) y **`3` `APTUSDT`**.

## 3. Certificacion SRE `MemoryHigh = 832 MiB` (`memory.events` / PSI / `web`) + Autopsia `M4F3 Tier200 Spared = 2`

- **Certificacion Empirica `vortex-alfa4-168h.service` (`2026-12-28 20:28:29 UTC`) `[EMPIRICAL_REAL_112H]`**: **`HEALTHY_EMPIRICAL_RECLAIM_PROVEN`** -> **`reclaim_without_throttling_proven = True`**. `memory.current = 831.20 / 832 MiB` (`871,571,456 B`, headroom `0.80 MiB`, `MemoryMax = 1024 MiB`), `free -m` = `1,416 / 1,905 MiB` libres.

| Metrica Cgroup `vortex-alfa4-168h.service` | Valor Exacto (`[EMPIRICAL_REAL_112H]`) | Participacion / Eficiencia | Diagnostico SRE |
|---|---:|---:|---|
| `anon` (RAM real proceso) | `74.44 MiB` (`78,057,472 B`) | **`8.96%`** de `current` | Solo `8.95%` de `MemoryHigh` |
| `inactive_file` / `file` (page cache) | `733.49` / `733.64 MiB` | **`88.25%`** reclamable | `active_file = 0 B`, `slab = 22.26 MiB` |
| `memory.events` (`high / max / oom / sock`) | **`35` / `0` / `0` / `0`** | `swap = 0 B` | Cruce real de `832 MiB` con `0` OOM y `0` swap |
| `pgscan` / `pgsteal` (reclaim limpio) | `17,298` / `17,298` | **`100.00%`** | `100%` de paginas escaneadas reclamadas limpiamente |
| PSI `some` & `full` (`avg10/60/300`, `total`) | `0.00 / 0.00 / 0.00` | **`747 us` (`0.747 ms`)** | `~21.3 us/evento` (`1.85e-09` del wall) — cero throttling |

- **Auditoria `vortex-alfa4-web.service` (`[EMPIRICAL_REAL_112H]` + `[MODEL_PROXY]`)**: Cgroup aislado (`104.50 MiB` cgroup / `109.58 MB` dec / **`108.94 MiB`** ps RSS, conciliando `106.9/160 MiB`), **`anon = 94.72 MiB (90.64%)`**, `swap = 0 B`, `High = 160 MiB`, `Max = 256 MiB`. Con pendiente `88->112h` de **`+238.4 KiB/h`** (mismo PID `242662`, `+23.66h`): seguro en `168h` (`117.4 MiB < 160 MiB`), pero **`WATCH_MAY_TOUCH_160MIB_HIGH_BEFORE_432H_NO_OOM_RISK`** (proyecta cruzar `160 MiB` en **`T~350.8h`**, `178.9 MiB @ 432h`, lejos de `256 MiB` Max en `T~763h`, sin afectar al cgroup `168h`).
- **OLS `eng`/`feed`, Cobertura & Proyecciones `168h / 432h` (`[EMPIRICAL_REAL_112H]` + `[MODEL_PROXY]`)**: `ps_vs_series exact_match = True` (`eng 12,160` / `feed 82,476 KiB`, `diff=0`), `regime_1m 6,746/6,746` (`64/64`, `0` huecos, `48` WS reconnects), OLS `88->112h`: `eng +15.0` / `feed +109.7 KiB/h`.

| Recurso (`[MODEL_PROXY]` Corte `2027-01-11 01:01 CLT`) | Actual `112.44h` | Proy `168h` (`Delta / Full`) | Proy `432h` (`Delta / Full`) | Margen vs Limite |
|---|---:|---:|---:|---|
| `cgroup anon` (`168h.service`) | `74.44 MiB` | `81.2 / 87.6 MiB` | **`113.3 / 150.0 MiB`** | `<< 832 MiB` (`safe=True`) |
| `engine + feeder` RSS | `92.42 MiB` | `99.2 / 105.6 MiB` | `131.3 / 168.0 MiB` | Headroom `> 660 MiB` |
| `web` cgroup (`High 160 / Max 256`) | `104.50 MiB` | `117.4 MiB` | **`178.9 MiB`** | **WATCH** `160 MiB` `@T~351h` (`<< 256 Max`) |
| Host `5-proc` RSS / Disco Baul | `241.9 MiB` / `800.8 MiB` | `248.7 MiB` / `1.17-1.20 GiB` | `317.5 MiB` / **`3.00-3.18 GiB`** | **`10.60-10.78 GiB (>10.5 GiB)` libres** |

- **Autopsia Forense `M4FortressV3 Tier200 Spared = 2` con `Cyc = 0` (`[EMPIRICAL_REAL_112H]` + `[EXACT_REACCOUNTING_E8]`)**: Veredicto **`EXPECTED_BEHAVIOR_LIVE_WATCHING_PREVIEW_WITH_UI_LABEL_AMBIGUITY`** (`is_bloque_a_bug=False`, `is_accounting_or_engine_bug=False`). `events.jsonl` y `regime_1m.jsonl` (`6,746` pulsos): **`0` eventos `cycle_flush`** en `M4F3` (`cycles_completed_ever_gt0=False`, `463` trades cerrados). Traza `file:line`: `ablation_cycle_flush.rs:125,138,291-300` llama `scan_reds_into` en vivo durante `LOCKED_24H` (`804` pulsos `>0`) y `WATCHING` (`1651` pulsos `>0`, max `6` en pulso `652`), contando rojos `<30m & >-250bp` (`cycle_flush_types.rs:203`) que *serian* protegidos si ocurriera un flush ahora; la UI imprime `Spared=` junto a `Cyc=0` (`vault_builders.py:150,284`, `ui_app_js.py:131`). Evidencia exacta `e8`: pulsos **`6736..6740`** tuvieron `babies_spared=2` por **`tid=2069 STRKUSDT Long`** (cerro TP `20:22:28Z`, `+$0.06`) + **`tid=2070 EDENUSDT Long`** (abierta en `6746`, `10.6m`, `-$0.31`, `-48.0bp`); en `6746`, `babies_spared=1`, `red_close_cost=$12.01` (`mature_red_cost_exact_match=True`, `protected_babies_exact_match=True`).

## 4. Stress-Test Lider Provisional `V4.4` + Supervivencia Zombis & `CRIT_1..CRIT_4` + Mecanismos

| Scope (`[EXACT_REACCOUNTING_E8]` / `[COUNTERFACTUAL_E8]`) | `Ref_Act` (VL) | `RefP` `E_MTM` `90h->112h` | `RefP` VL `O1/Fl/MTM` | `RefP` `VL_s` `O1/MTM` | `V2_Act` (VL) | `V2NC` `E_MTM` `90h->112h` | `V2NC` VL `O1/Fl/MTM` | `V2NC` `VL_s` `O1/MTM` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `ALL` | `-$360.72` (`$73.4`) | `-$153.58->-$474.75` | `$161.6/$148.8/$63.1` | `$57.00/$7.07` | `-$389.96` (`$33.7`) | `-$183.51->-$369.51` | `$144.7/$130.9/$57.8` | `$41.65/$6.60` |
| `M3` | `+$36.66` (`$33.6`) | `+$44.70->+$6.96` | `$41.2/$40.7/$29.1` | `$0.00/$0.00` | `-$19.34` (`$30.9`) | `+$35.58->-$0.94` | `$46.8/$38.2/$35.0` | `$0.00/$0.00` |
| `M5` | `-$45.85` (`$33.6`) | `+$38.70->-$82.38` | `$63.4/$52.7/$26.9` | `$0.00/$0.00` | `-$59.60` (`$2.8`) | `+$13.45->-$57.55` | `$56.3/$50.8/$16.1` | `$0.00/$0.00` |
| `M4` | `-$351.53` (`$6.2`) | `-$236.97->-$399.34` | `$57.0/$55.4/$7.1` | `$57.00/$7.07` | `-$311.02` (`$0.0`) | `-$232.54->-$311.02` | `$41.7/$42.0/$6.6` | `$41.65/$6.60` |
| `Small` | `-$22.19` (`$12.3`) | `-$2.61->-$41.31` | `$14.2/$19.9/$4.2` | `$7.84/$0.92` | `-$38.89` (`$2.8`) | `-$18.52->-$36.84` | `$8.9/$12.7/$3.6` | `$2.86/$0.44` |
| `Large` | `-$338.53` (`$61.1`) | `-$150.97->-$433.44` | `$147.3/$129.0/$58.9` | `$49.16/$6.15` | `-$351.07` (`$30.9`) | `-$164.99->-$332.67` | `$135.8/$118.2/$54.2` | `$38.79/$6.15` |

- **Reversion `V2_NoCycle` vs `Ref_Pure` & `VL_surv` `[COUNTERFACTUAL_E8]` + `[EXACT_REACCOUNTING_E8]`**: `V2_NoCycle - Ref_Pure` revirtio de `-$29.93` (`90h`) a **`+$105.24` Full** (`t_NW6=+0.58`), **`+$119.14` Ex-STRK** (`t=+1.11`) y **`+$76.51` Ex-THIN** (`M4 +$88.32`, `M5 +$24.83`); **`Ref_Pure` aun lidera `M3` (`+$7.90`)**. Descomposicion exacta (`diff=0 E8`): **`VolCap -$5.81 + AntiStub -$9.92 + Slot/Path +$120.97 = +$105.24`**. `Ref_Pure - Ref_Actual` volteo `+$49.24 -> -$114.03` (`L2A -$44.48 + L2B -$69.56`, `diff=0`). Tras `29` liqs, **`VL_surv_after_liq`**: `Ref_Pure` **`$57.00`** (`Flat $55.44`) vs `HWM_MTM` **`$7.07`** (`562` skips/`$104.16`); `V2NC` **`$41.65`** vs **`$6.60`**. **Paridad `112h` `vault15` vs `opt1`**: verificacion independiente = **`0 E8` en `60/60` pares** (`exact=True`); el diff reportado (`11,708,308,737 E8`) proviene `100%` del `--baseline` default obsoleto de `90h` (`stale_90h_baseline_confirmed=True`).
- **Supervivencia Zombis `[KAPLAN_MEIER_SURVIVAL]`**: `raw_64` (`26,873` = `26,544` cl + `329` op, UniMTM `-$2,530.98`, bias `+$3,760.35`): `>=1h` (`n=2,990`) LB `75.7%` / KM92 `86.6%` / AJ92 `78.4%` (`TTG50 3.4h`), `>=8h` (`n=1,015`) LB `51.4%` / KM92 `65.5%` / AJ92 `57.7%` (`TTG50 11.9h`). `dedup_clean` (`1,519`, `19` op, UniMTM `-$236.48`): `>=1h` (`n=152`) LB `77.6%` / AJ92 `82.3%`, `>=8h` (`n=47`) LB `55.3%` / KM92 `73.5%` / AJ92 `65.8%` (`TTG50 13.1h`).

| Regla `CRIT` (`92h -> 112h` `[COUNTERFACTUAL_E8]` / `[INFERENCE]`) | `n` (`92->112`) | Liqs | FC% | `dE2` `92h -> 112h` ($) | `Ex-STRK dE2` | `Net+Slot` | `p_placebo` `92->112` | Veredicto `112h` |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `CRIT_1` | `57->142` | `9` | `4.9%` | `+$25.64 -> +$25.12` | `-$49.03` | `+$297.50` | `0.972 -> 1.000` | `REJECT_FAILS_E2_GATE` |
| `CRIT_2` | `44->93` | `17` | `7.5%` | `+$227.40 -> +$396.90` | `-$31.66` | `+$569.59` | `0.002 -> 0.002` | `PASS_STAGE1_EXPLORATORY_ONLY` |
| `CRIT_3` | `24->27` | `0` | `33.3%` | `+$38.65 -> +$39.54` | `+$39.54` | `+$160.40` | `0.074 -> 0.371` | `REJECT_FAILS_E2_GATE` |
| `CRIT_4` | `0->0` | `0` | `0.0%` | `+$0.00 -> +$0.00` | `+$0.00` | `+$0.00` | `1.000 -> 1.000` | `REJECT_FAILS_E2_GATE` |

- **Focos Anti-Complacencia `CRIT_3` & `CRIT_2` `[INFERENCE]`**: **`CRIT_3` degradado** (`n=24->27`, `dE2 +$38.65->+$39.54`, **`p_placebo 0.074 -> 0.371`**, media placebo volteo `-$16.87 -> +$23.98`). **`CRIT_2`** paso a `PASS_STAGE1_EXPLORATORY_ONLY` (`dE2 +$396.90`, `p=0.002`, `H1/H2=True`), pero queda **BLOQUEADO** por: (a) **`Ex-STRK dE2 puro = -$31.66 < 0`** (peor LOSO `STRKUSDT`, solo positivo con proxy SlotEV `+$40.02`), (b) **`n_eff_liq = 3 < 5`** (`ex_strk=1`, `STRK 89.66%`), y (c) `promotion_forbidden_lt_432h = True`.
- **Mecanismos `112.44h` `[EMPIRICAL_REAL_112H]`**: `M4V4 == M4V3`: **`+$0.0000` (`0 E8`)** en Large (Small `+$0.2526`); `TargetV3` pierde **`-$280.95`** vs Ref (`39/42 = 92.9%` rebote TP, `$77.28` perdidos); `Target01`: `M3T1-M3Ref -$99.69` (`t=-2.07`), `M4T1-M4Ref +$32.53` (Ex-STRK `-$117.77`). **`VolCap 120`**: `M3=0`, `M5=0`, **`M4=9,045`** (`+4,704` vs 88h; **`M4 Large 0->392`** por tier en `M4F3/V3/V4`, `M4Ref 13` trades `>120bp`). **`EXP_05 DirDrift`**: **`92,852`** (`+31,172`, `M4M 59,388`, `M4V3/V4 16,732` c/u; `367` dedup 1m, `99.18%` TP12 missed, EV `-3.75/-8.00bp`). **`StormShield A2.4 = 0`** en **`64/64`** portafolios (`all_64_zero=True`).

## 5. Bitacora Actualizada (`H-01..H-36`) & Readiness Corte `168h` (Jueves 31 Dic) / Corte Oficial `432h` (Lunes `2027-01-11`)

| ID | Ventana | Eje Forense | Hallazgo Frio Consolidado (`[EMPIRICAL_REAL_112H]` / `[EXACT_REACCOUNTING_E8]` / `[COUNTERFACTUAL_E8]` / `[INFERENCE]`) |
|---|---|---|---|
| `H-01..H-05` | `17h..112h` | Base `R1`/`R2`, `V3`, `V4==V3`, `M5M` | `R1` `SCAR_LOCK`; `CycleV2` post-24h; `TargetV3` `-$280.95` (`92.9%` rebote); `M4V4==M4V3` `0 E8` Large; `M5M T2k` fortuito. |
| `H-06..H-10` | `42h..112h` | `STRK`, `L0`, `L2B`, `PA-01`, `R5` | `STRK` `89.7%` liqs; `AntiStub` `610` cl (`-$61.92`); `L2B` `43` (`0` liqs evitadas); `R4 PA-01` y `R5` siguen `SCAR_LOCK`. |
| `H-11..H-15` | `42h..112h` | `BZ-02`, `F1/5`, `TID-02`, `DirDrift`, `OptA+` | `BZ-02` & `F1/5` `0/3` `SCAR_LOCK`; `EXP_05 DirDrift` `92,852` vetos; `StormShield A2.4 = 0` (`64/64`); `Option A+` cero-Taker. |
| `H-16..H-18` | `42h..112h` | Stepper `T0`, Cert `17/17`, SRE `432h` | Stepper limpio `T0` (`0` cmds post-`T0`); Cert `17/17 PASS`, `drift_e8=0` (`64/64`), `trunc=0`; disco `432h` `10.60-10.78 GiB` libres. |
| `H-19..H-22` | `88.79h` | Ola 3 `L2A`, `EDEN` `n10`, `M4M` mirage, SRE 88h | Ola 3 `STRK Short` volteo `L2A` a negativo; `EDEN` abrio `near10` ex-STRK; `M4Manual T2k` `MIRAGE_CONFOUNDED`; SRE 88h page cache limpio dominante. |
| `H-23..H-30` | `90h..92h` | `RAW` descarte, `V15`/`Opt1`, Zombis `92h` | `V15_RAW`/`OPT1_RAW` falsadas (`H-23`); `Opt1 (1/7·1/5·1/4)` conserva `dE_MTM=0`; `HWM_MTM` suprime decap `<W0`; censo KM/AJ zombis y `CRIT_1..4` `0/4` a `92h`. |
| **H-31** | **`112.44h`** | **Ola `+17` liqs (`EDEN` Ex-STRK) & `n_eff`** | **`+17` liqs (`12->29`, `-$685.94`): `14` `STRK Long` + primeras `3` Ex-STRK `EDEN Long` (`-$15.96`), `M3=0/M5=0`, `near10 44->90`, `n_eff_liq=3<5` (`UNDERPOWERED_N_EFF_LT_5`).** |
| **H-32** | **`112.44h`** | **`L2A/L2B`, `DOT M3` & `M3Ref` MTM `#1`** | **`L2A` (`44`) NO voltea global (`-$138.74` E1 / `-$172.87` E2; `M4Ref +$42.44` vs `M4T1 -$187.42`; 1er `M3` `DOT` en `M3T1 +$6.24`); `L2B` (`43`) `+$67.54` (`XLM T2k`, `0` liqs evitadas, `Ex-STRK L2A+B -$35.79`); `M3Ref` `#1` MTM (`+$56.00` vs `M3V2`).** |
| **H-33** | **`112.44h`** | **Cert SRE `832 MiB` & `web` `WATCH`** | **`831.20/832 MiB` (`anon 74.44` / `inact_file 733.49`), `events.high=35`, `pgsteal=100%`, `swap=0`, PSI `747 us` -> `reclaim_without_throttling_proven=True`; `web` (`104.5-108.9 MiB`, `+238.4 KiB/h`) `WATCH` (`T~351h` a `160 MiB`, `0` OOM).** |
| **H-34** | **`112.44h`** | **Autopsia `M4F3 T200 Spared=2` (`Cyc=0`)** | **`EXPECTED_BEHAVIOR_LIVE_WATCHING_PREVIEW_WITH_UI_LABEL_AMBIGUITY` (`0` flushes, `ablation_cycle_flush.rs:125,138,291-300`, `cycle_flush_types.rs:203`, `vault_builders.py:150,284`, pulsos `6736..6740` `tid=2069+2070`, `e8` exacto).** |
| **H-35** | **`112.44h`** | **Stress Lider `V4.4`, Paridad `60/60`, `VolCap`** | **Reversion `V2NC-RefP = +$105.24` Full (`+$119.14` ExS = `VolCap -$5.81 + AntiStub -$9.92 + Slot/Path +$120.97`); `VL_surv RefP $57.00` vs `$7.07`; paridad `112h` `0 E8` (`60/60`); `VolCap M4` `9,045` (`Large 0->392`/tier).** |
| **H-36** | **`112.44h`** | **Zombis `CRIT_2/3` & Firewall `NO-TOUCH`** | **`CRIT_3` degradado (`p 0.074->0.371`); `CRIT_2` (`dE2 +$396.90`, `p=0.002`) bloqueado por `Ex-STRK -$31.66` y `n_eff_liq=3<5`; `0/17` Master + `0/324` V15 + `0/324` Opt1 -> `sniper-tokio-4 NO-TOUCH` (`K=0`).** |

- **Hashes Canonicos `7` Runners Congelados `112.44h` (SHA-256 `[EXACT_REACCOUNTING_E8]`)**: `R1` `a6d52806db601171` | `R2` `89c001c3a51222fd` | `Master` `4695f776152df1d0` | `Pruning` `17a433218b68429d` | `Vault15` `6f98a9f66d18c13a` | `Opt1` `0b5d51fa248cc573` | `Zombie` `2541325ebcde50a0`.
- **Readiness Corte Intermedio `168h` (jueves 31 dic, `-55.56h`)**: (1) Re-correr los `7` runners congelados verbatim pasando `--baseline` de `vault15_168h` a `opt1`; (2) vigilar `vortex-alfa4-web.service` RSS/cgroup (`104.5 -> 117.4 MiB` vs `160 MiB`) y `events.high`/PSI del cgroup `168h`; (3) monitorear abiertas `<=10%` (`M4Manual T1k/T2k STRK`, `EDEN`, `DOT`) y evolucion de `n_eff_liq` (`3/5`); (4) **cero cambios en `sniper-tokio-4`** (`K = 0`).
- **Readiness Corte Oficial Ciego `432h` (lunes `2027-01-11 01:01 CLT`, `-319.56h`)**: Unico gate valido de promocion (`promotion_forbidden_lt_432h = True`): exigir `t_NW6 >= 4.1806`, signo consistente `H1/H2` + `LOSO` + `Ex-STRK`, `n_eff_liq >= 5`, `drift_e8 = 0` (`64/64`), y margen disco `>10.5 GiB` (`10.60-10.78 GiB` proyectados).
