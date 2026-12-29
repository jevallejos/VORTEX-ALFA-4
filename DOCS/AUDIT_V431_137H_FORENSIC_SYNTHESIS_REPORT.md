# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `137.60h` (Sintesis Ejecutiva Multi-Agente)

> **Epistemic Gate**: `STAGE1_EXPLORATORY_137H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True` | **Corte Oficial**: `2027-01-11 01:01 CLT` (`432 h`) | **Produccion**: `sniper-tokio-4` **`NO-TOUCH`** | **CANONICAL_SHA256**: `598bff9e52d3203d` (`598bff9e52d3203d42cc71352747fcceb44c9b7d8f14f1054708a8d5710f4c2d`) | **run_id**: `v4_run_1798084901130496975` (`v4.3.1`) | **uptime_h**: `137.69h` (`pulse_seq = 8,261`) | **drift_e8**: `0` (`64/64`) | **truncated_tail**: `0` (`0` mid-corrupt)

> **Etiquetas Epistemicas (separacion estricta)**: `[EMPIRICAL_REAL_137H]` `[EXACT_REACCOUNTING_E8]` `[COUNTERFACTUAL_E8]` `[MODEL_PROXY]` `[INFERENCE]`.

## 1. Veredicto Ejecutivo Frio (`137.60h`, `K = 0`) + Estado del Candado `NO-TOUCH`

> **Mandatory Gate**: `STAGE1_EXPLORATORY_137H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True`

- **Veredicto Frio `[EMPIRICAL_REAL_137H]` + `[INFERENCE]`**: **`0/288`** celdas `opt1_137h` (`max|t_NW6| = 1.9173`) y **`0`** candidatos `m3m5_137h` (`max|t_NW6| = 1.8104`) superan `t_crit = 4.1806` (`v15_137h` `max|t_NW6| = 2.4785`, `0` pasan). Host **`sniper-tokio-4`** permanece **100% `NO-TOUCH`** hasta el corte oficial **`2027-01-11 01:01 CLT`** (`432 h`, faltan `294.31 h`; `30.31 h` al corte `168 h`). `promotion_forbidden_lt_432h = True` (`K = 0`, `M_cum_live = 344`).
- **Sintesis 4 Ejes**: (1) **SRE**: `web.service` = **`PAGE_CACHE_RECLAIMABLE_SAFE`** (`action_required_before_432h = False`), `168h.service` = **`HEALTHY_EMPIRICAL_RECLAIM_PROVEN`**; (2) **Riesgo M4 / L2A**: `+15` liqs (`29->44`, `100%` `M4 EDEN Short`, `M3=0/M5=0`), Ciclo `#289` `rc01_err_e8=0` (`DESTROYED_VALUE_AT_137H` `-$24.58` E2), `AAVE Short L2A` `-$388.75`; (3) **Runners Congelados**: empate estadistico `V2_NoCycle vs Ref_Pure` (`+$102.07` Full, `t_NW6=0.45`), `OPT1+HWM_OpW` domina `VL_surv` vs `HWM_MTM`; (4) **Cadencia R4 & PFZ**: reemplazo `ADA/XLM -> LTC/HBAR` proxy positivo, PFZ `n=6<10` (`UNDERPOWERED_N_LT_10`, `DO_NOT_CUT_PFZ`).

| Integridad & Paridad (`[EMPIRICAL_REAL_137H]` / `[EXACT_REACCOUNTING_E8]`) | Valor Verificado | Estado |
|---|---|---|
| `portfolios_reconciled` / `real_tiers` | `64` portafolios / `4` tiers (`Tier100/Tier200/Tier1000/Tier2000`) | `exact_e8_64_pass = True` |
| `pulse_seq` / `uptime_h` (`uptime_secs`) | `8,261` pulsos / `137.69h` (`495,670 s`, split `p5327`) | `run_id = v4_run_1798084901130496975` (`v4.3.1`) |
| `global_max_abs_drift_e8` / `truncated_tail` / `corrupt_mid` | `0` E8 / `0` / `0` | `100%` exacto (`0` corrupcion) |
| Paridad Runners (`V15` / `Opt1` / `M3M5`) | `Manual 12/12=True`, `Opt1 60/60=True`, `E0>=E1>=E2=True`, `M4_excl=0` | `opt1 0/288` & `m3m5 0` pasan `t_crit=4.1806` |

| Runner Congelado `137h` | Relpath | `pulse_seq` | `uptime_h` | `drift_e8` | `SHA-256` (`[EXACT_REACCOUNTING_E8]`) |
|---|---|---:|---:|---:|---|
| `Vault15 Simple` (`v15_137h`) | `data_local/audit_v431_137h/lab_v44_vault15_simple_137h_results.json` | `8,261` | `137.6861h` | `0` | `847ac01488221c27` (`847ac01488221c27fd6c94f954440ff36533673a9bcce7280995f9cd7353d481`) |
| `Option 1 Deep` (`opt1_137h`) | `data_local/audit_v431_137h/lab_v44_opt1_deep112_137h_results.json` | `8,261` | `137.6861h` | `0` | `c509cf95d5095eab` (`c509cf95d5095eaba4982fd30bbd8c0a2aed03e2d7a10c9e47d0ea12c1387730`) |
| `M3/M5 Defenses` (`m3m5_137h`) | `data_local/audit_v431_137h/lab_v44_m3m5_defenses_137h_results.json` | `8,261` | `137.6861h` | `0` | `649f7d41949de3a4` (`649f7d41949de3a41ce4fdd86209dda3db91dd4a1a1bcd469e7d168770b54271`) |
| `Audit 137h Payload` | `audit_v431_137h_results.json` | `8,261` | `137.6861h` | `0` | `598bff9e52d3203d` (`598bff9e52d3203d42cc71352747fcceb44c9b7d8f14f1054708a8d5710f4c2d`) |

## 2. Diagnostico SRE Critico: `web.service` (`108.0 -> 156.6 MiB`) vs `168h.service` (`819.34/832 MiB`), Causa Raiz `file:line` y Proyeccion `168h / 432h`

| Checkpoint | Tag | Pulses | `168h` `cur / anon / inact_file` (MiB) & `ev.high` | `web` `cur / anon / inact_file` (MiB) & `ev.high` | `vault_du` | `PID WEB` |
|---|---|---:|---|---|---:|---:|
| `112.44h` | `[EMPIRICAL_REAL_137H]` | `6,746` | `831.20 / 74.44 / 733.49` (`h=35`) | `104.50 / 94.72 / 9.22` (`h=n/a`) | `802 MiB` | `242662` |
| `115.25h` | `[EMPIRICAL_REAL_137H]` | `6,915` | `830.36 / 74.18 / 733.09` (`h=47`) | `104.85 / 95.24 / 9.22` (`h=n/a`) | `821 MiB` | `242662` |
| `129.53h` | `[MODEL_PROXY]` | `-` | `sin dump cgroup crudo` | `108.0 -> 156.6` (`+48.6` rep.) | `-` | `-` |
| `137.60h` | `[EMPIRICAL_REAL_137H]` | `8,261` | `819.34 / 75.79 / 720.03` (`h=244`) | `154.75 / 95.54 / 58.82` (`h=235`) | `995 MiB` | `277809` |

- **Veredicto Definitivo `web.service` `[EMPIRICAL_REAL_137H]`**: **`PAGE_CACHE_RECLAIMABLE_SAFE`** (`action_required_before_432h = False`). `ENG=204524` y `TG=204545` intactos (`unchanged=True/True`), mientras **`web.service` reinicio** (`PID 242662 -> 277809`, `elapsed = 01:44:04` [`1.73h`], est. `2026-12-29 19:59:32 UTC` a `135.95h`).
- **Paridad Exacta `0 B` & Descomposicion `[EMPIRICAL_REAL_137H]`**: `RssAnon = 97,836 KiB = 100,184,064 B == cgroup web anon` (**`diff = 0 B`**, `95.54 MiB`; delta `115->137h` `+0.30 MiB`, `13.73 KiB/h`). Del salto `+49.89 MiB` (`104.85 -> 154.75 MiB`), **`+49.61 MiB` (`99.42%`)** es `inactive_file` reclamable (`9.22 -> 58.82 MiB`, `anon 94.72->95.24->95.54 MiB`). Reclaim limpio `100%`: `pgsteal/pgscan = 30,157/30,157` (`100.00%`), `events.high = 235`, `max = 0`, `oom = 0`, `swap = 0 B`, PSI `avg = 0.00` (`total = 14,904 us`).
- **Salud `168h.service` & Host `[EMPIRICAL_REAL_137H]`**: **`HEALTHY_EMPIRICAL_RECLAIM_PROVEN`** (`819.34/832 MiB`, `anon 75.79`, `inactive_file 720.03 MiB`, `events.high = 244`, `pgsteal/pgscan = 70,233/70,233 = 100.0%`, `swap = 0`, `oom = 0`, PSI `7,656 us = 7.66 ms`, `avg = 0.00`). Host: `free avail = 1,402/1,905 MiB`, `Swap = 0/2,047 MiB`, `/` `12.0 GiB` libres (`35%` uso).

| Causa Raiz `scripts/web_observatory/` (`27` refs verificadas, `32` `.py`, `0` globales no acotados) | `file:line` Verificados | Mecanismo |
|---|---|---|
| Ring buffers acotados (`deque`/`OrderedDict`) | `vault_records.py:22-26`, `vault_arm_cache.py:28`, `vault_arm_cache.py:30`, `vault_arm_cache.py:305`, `vault_store.py:45` | Topes fijos (`2000/1000/2000/1500/240`) en 16 brazos; `anon` acotado (`95.54 MiB`) |
| Cold-start replay & disk streaming sin `fadvise` | `vault_io.py:96`, `vault_io.py:104`, `vault_store.py:164`, `vault_store.py:282`, `vault_trades_query.py:223`, `klines_cache.py:39` | Replay `offset=0` de `995 MiB` JSONL al reiniciar + `/api/trades` cargan `inactive_file` sin `POSIX_FADV_DONTNEED` |
| Controles O(1) & cero fugas globales | `vault_io.py:11`, `vault_arm_cache.py:18`, `vault_arm_cache.py:19`, `klines_cache.py:123`, `http_server.py:86`, `bg01_metrics.py:52`, `goal_metrics.py:43` | `0` mutaciones globales no acotadas (`zero_unbounded_globals_pass=True`) |

- **Plan Bloque A V4.4 (solo post-`432h` / `2027-01-11 01:01 CLT`, `zero_touch_today = True`)**: 1. Call os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED) after completed scans in vault_io._JsonlTail.poll, vault_trades_query._stream_trades_from_disk, and klines_cache._iter_jsonl_tail. 2. Add cold-start tail-seek cap or summary_all.json bootstrap for large events.jsonl/regime_1m.jsonl so restarts avoid replaying ~1 GiB from offset 0. 3. Keep MemoryHigh=160M / MemoryMax=256M (or raise MemoryHigh to 192M post-432h) and add a unit test verifying POSIX_FADV_DONTNEED.
- **Nota Quirk Parser `115h` Congelado (`mod_m3_m5_ledger.py:18,77-86`)**: Al leer `sre_137h_memory_stat.txt` (que agrego bloques `--- WEB memory.events/pressure/stat ---`), el parser congelado de `115h` no aislo `168H` vs `WEB` y sobrescribio `168h.service` con `events/psi/stat` de `web` (`high=235`, `anon=95.54 MiB`, `pgscan=30,157`) dejando `web.anon=0`. `mod_sre_web_rootcause.py` aisla ambos cgroups (`diff=0 B`).

| Proyeccion `168h / 432h` (`[MODEL_PROXY]`, `rem 168h = 30.31h`, `rem 432h = 294.31h`) | Actual | `Inc 115->137h` (`168h / 432h`) | `Inc 112->137h` (`168h / 432h`) | `Global 0->137h` (`168h / 432h`) | Limite / Margen |
|---|---:|---|---|---|---|
| `web anon` | `95.54 MiB` | `13.7K/h` (`95.95 / 99.49`) | `33.4K/h` (`96.53 / 105.15`) | `710.6K/h` (`116.58 / 299.77`) | `<< 160M High / 256M Max` (`inc` seguro) |
| `168h anon` | `75.79 MiB` | `73.1K/h` (`77.95 / 96.80`) | `54.5K/h` (`77.40 / 91.45`) | `563.6K/h` (`92.47 / 237.78`) | `<< 832M High / 1024M Max` (`100%` seguro) |
| `vault_disk` | `995 MiB` | `7.76M/h` (`1230M / 3.20G`) | `7.64M/h` (`1227M / 3.17G`) | `7.23M/h` (`1214M / 3.05G`) | `9.77-9.92 GiB` libres `@432h` |
- **Nota `web_current` `[MODEL_PROXY]`**: Linear web_current projection is an uncapped proxy; kernel MemoryHigh=160 MiB cleanly reclaims inactive_file (100% pgsteal/pgscan).

## 3. Ola `+15` Liquidaciones (`29 -> 44`, `100% M4`), Regla Condicional `DROP_M4_FULL`, Autopsia Ciclo `#289` (`M4F3 T2k`) y Experimento Natural `AAVEUSDT Short` (`L2A`)

- **Reconciliacion Exacta `44/44` `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]`**: `exact_1to1 = True`, `drift_e8 = 0`, **`M3 = 0` / `M5 = 0` / `M4 = 44`** (`STRK = 26` `-$1,320.81`, `EDEN = 18` `-$608.54`, total `-$1,929.35`). Las **`+15` nuevas** son **`100.0%` `EDENUSDT Short`** (`-$592.58`) en `2` rafagas separadas por **`4.115 s`** (B1 `08:09:01.385Z` `7` `Large` (`-$512.64`); B2 `08:09:05.500Z` `8` `Small` (`-$79.94`)); por brazo: `M4FortressV3` `4` (`-$175.32`), `M4Manual` `3` (`-$65.86`), `M4TargetV3` `4` (`-$175.76`), `M4TargetV4` `4` (`-$175.65`).

| Regla Condicional `DROP_M4_FULL` (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | Umbral | Valor `137.69h` | Estado |
|---|---|---:|---|
| `C1` Share liqs `THIN5+PEPE` (`M3=0, M5=0`) | `>= 80%` | **`100.00%`** (`44/44`) | `PASS_INTERIM=True` |
| `C2` Share slip E2 L5 `THIN5+PEPE` (`911` takers; `opt1 6-arm` `167` exacto `True`) | `>= 80%` | **`99.32%`** (`$319.06/$321.26`) | `PASS_INTERIM=True` |
| `C3` Drag E2 MTM `M4` vs `M3/M5` (`16` brazos & `opt1`) | `< $0` | `M4 -$2,400.82` (`-$400.14`/arm) vs `M3 -$67.95`, `M5 -$121.55`; `opt1` `V2 -$333.79/Ref -$612.23` | `DRAG_CONFIRMED=True` |
| **Gate Oficial `432h`** | `>= 432h` | `137.69h` (`met=False`) | **`LOCKED (action_allowed=False)`** |

- **Autopsia Ciclo `#289` (`M4FortressV3 Tier2000`, `cyc=1`, `2026-12-29T18:05:51.280532Z`) `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]`**: Conservacion perfecta **`rc01_err_e8 = 0`** (`cost/net/debt/wallet/leg_gross/leg_fee = 0 E8`). `op_gain = $263.86`, `actual_red_cost = $91.33` (`8` rojos, `1` baby `tid=[2634]`), `net_post = $172.52`, **Deuda `$371.16 -> $198.64`** (`paid = $172.52`, `vault = $0.00`, `op_wallet = $1,801.36`). Parciales `ENA tid=2579` (`5361->71`) & `XLM tid=959` (`5510->1982`) explican `diff = +$1.3108` entre `trade.gross` acumulado y `flush_gross`; slip E2 L5 exacto **`$0.26`** (`max_r=0.509x`) vs **`$12.56`** nominal. **CF HOLD `@137h`**: Flush `-$91.33 E1 / -$91.59 E2` vs HOLD `-$66.96 E1 / -$67.01 E2` -> **`DESTROYED_VALUE_AT_137H` (`-$24.38 E1 / -$24.58 E2`)**.

| `tid` | Sym | Side | Parcial | `wallet_delta` | Slip E2 (`L5 r`) | CF `@137h` | `dE1 (Flush-HOLD)` |
|---:|---|---|---|---:|---:|---|---:|
| `1819` | `AAVE` | `Short` | No | `-$12.95` | `$0.15` (`0.320x`) | `OPEN_EOF_MTM` | `-$9.66` |
| `2431` | `EDEN` | `Short` | No | `-$4.73` | `$0.07` (`0.509x`) | `OPEN_EOF_MTM` | `-$2.06` |
| `2579` | `ENA` | `Long` | Si (`5361->71`) | `-$0.33` | `$0.00` (`0.101x`) | `OPEN_EOF_MTM` | `+$0.09` |
| `2262` | `PENDLE` | `Long` | No | `-$5.89` | `$0.04` (`0.415x`) | `OPEN_EOF_MTM` | `-$0.55` |
| `1155` | `SOL` | `Long` | No | `-$29.82` | `$0.00` (`0.002x`) | `OPEN_EOF_MTM` | `-$2.25` |
| `2543` | `STRK` | `Short` | No | `-$8.49` | `$0.00` (`0.057x`) | `HIT_TP` | `-$8.80` |
| `2123` | `UNI` | `Short` | No | `-$8.59` | `$0.00` (`0.025x`) | `OPEN_EOF_MTM` | `-$0.66` |
| `959` | `XLM` | `Long` | Si (`5510->1982`) | `-$20.53` | `$0.00` (`0.001x`) | `OPEN_EOF_MTM` | `-$0.50` |

- **Experimento Natural Pareado `AAVEUSDT Short` (`L2A`, `MAE = 946.18bp` L2A / `950.04bp` pico gemelos) `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]`**: **`15` patas L2A** (`M5=8`, `M4=7`, `E0>=E1>=E2=True`, E1 `-$411.56`) vs **`27` gemelos no-L2A** (`0` liquidados). Dano neto L2A vs gemelo Manual: **`-$388.75`** total (**`M5 -$195.99`**, **`M4 -$192.76`**; por tier: `Tier100` `-$8.83`, `Tier200` `-$23.64`, `Tier1000` `-$118.60`, `Tier2000` `-$237.67`).

## 4. Evolucion Longitudinal `112.44h -> 137.60h` de los 3 Runners Congelados (`V2_NoCycle` vs `Ref_Pure`, `OPT1 + HWM_OpW` vs `HWM_MTM`, `M3/M5 Defenses`)

| Duelo `V2_NoCycle - Ref_Pure` E2 L5 (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | `dE2` `112h -> 137h` (`shift`) | `t_NW6 / t_NW12 / t_And` (`137h`) | `CI95%` (`137h`) | `P>0` | `VL_surv` `V2 / Ref` | Pass |
|---|---|---|---|---:|---|---|
| `Full` | `+$105.22 -> +$102.07` (`-$3.15`) | `+0.45 / +0.49 / +0.42` | `[-$344.17, +$558.14]` | `67.5%` | `$41.82 / $59.92` | `False` |
| `Ex-STRK` | `+$119.12 -> +$169.56` (`+$50.44`) | `+1.03 / +1.14 / +0.93` | `[-$137.07, +$506.78]` | `85.1%` | `$102.97 / $95.72` | `False` |
| `Ex-THIN` | `+$76.51 -> +$86.10` (`+$9.60`) | `+0.53 / +0.58 / +0.54` | `[-$217.99, +$425.73]` | `69.2%` | `$0.00 / $0.00` | `False` |

| Regla Vault `112h -> 137h` (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | `OPT1+HWM_OpW` `VL (VL_s / minEff%)` | `OPT1+HWM_MTM` `VL (VL_s / minEff%)` | `1/5 Flat+OpW` `VL (VL_s / minEff%)` | `t_NW6` `O1-Fl / MTM-OpW VL / mEff` |
|---|---|---|---|---|
| `V2_NOCYCLE` | `$144.72->$161.93` (`$41.82` / `78.97%`) | `$57.76->$60.06` (`$6.60` / `79.68%`) | `$130.95->$142.86` (`$42.12` / `78.51%`) | `+3.46 / -3.36 / +12.39` |
| `REF_PURE` | `$161.57->$198.27` (`$59.92` / `76.28%`) | `$63.14->$65.98` (`$7.07` / `77.71%`) | `$148.82->$181.21` (`$59.16` / `76.45%`) | `+2.73 / -4.52 / +7.58` |

- **`M3/M5 Defenses` (`115.25h -> 137.60h`, `0 M4`) `[COUNTERFACTUAL_E8]` + `[INFERENCE]`**: **`liqs = 0`** (`n_eff_liq = 0`), **`TP_Sac = 0.00%`**, `near10`: `27 -> 46` (`+19`, `M3=7`, `M5=39`), `any_passes_t_crit = False` (`max|t_NW6| = 1.8104`), `scar_lock_verified = False` (`CTRL_SCAR` `-$52.22`).

| Candidato `M3/M5` (`115h -> 137h`) | `115.25h` `d$` (`t_NW6`) | `137.60h` `d$` (`t_NW6 / t_NW12 / t_And`) | Lectura Fria |
|---|---|---|---|
| `BD1_FUNDING_COMP` (`M3M5_ALL`) | `-$0.58` (`-1.03`) | `-$0.58` (`-1.03 / -1.05 / -1.00`) | Neutral / leve negativo |
| `BD2_TWO_STEP_ASYM` (`M3M5_ALL`) | `-$3.82` (`-0.67`) | `-$3.21` (`-0.56 / -0.58 / -0.53`) | Negativo sin significancia |
| `BD3_NEARMISS_TIEBREAK` (`M3M5_ALL`) | `+$0.00` (`+0.00`) | `+$0.00` (`+0.00 / +0.00 / +0.00`) | 0 disparos |
| `BD_COMBO_123` (`M3M5_ALL`) | `+$8.99` (`+0.95`) | `+$9.60` (`+1.01 / +1.02 / +0.92`) | Estable (+$0.61), t<<4.18 |
| `CTRL_SCAR_MINUS2BP` (`M3M5_ALL`) | `-$51.72` (`-1.96`) | `-$52.22` (`-1.87 / -1.76 / -1.91`) | Control negativo confirmado |
| `L2A_OFF_vs_ON_E2` (`M5_ALL`) | `+$9.84` (`+1.02`) | `+$215.29` (`+1.13 / +1.11 / +1.10`) | Vuelco AAVE Short (`+$205.46`): apagar L2A ahorra |
| `L2A_OFF_vs_ON_E2` (`M3M5_ALL`) | `+$3.71` (`+0.32`) | `+$209.39` (`+1.10 / +1.07 / +1.07`) | Dominado por AAVE M5 (`M3` `-$5.91`) |
| `L2B_OFF_vs_ON_E2` (`M3M5_ALL`) | `-$55.45` (`-0.76`) | `-$148.66` (`-1.40 / -1.32 / -1.51`) | Apagar L2B empeora (`-$93.21`, t<<4.18) |

## 5. Cadencia `R4` por Moneda en `M3_11` y `M5_HEAVY_17` (Tiros/h, `E2`, `BC-01`, `PA-02`, Reemplazos `ADA/XLM/DOT -> LTC/HBAR`) + Auditoria Zombis Parciales Cronicos (`PFZ`)

- **Alcance `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]`**: Brazos limpios (`Ref + CycleV2`, `8` portafolios c/u, `0 M4`, `QA*` = `TIER100_ONLY_IN_EVENTS_JSONL`). `M5_HEAVY_17` dispara `+29.9%` mas cadencia (`23.47` vs `18.06` tr/h) pero absorbe uPnL en `APT/DOT/SOL/AAVE`; en `M3_11`, `ADA` (`0.17`/h, `qwait 1,150.5s`) y `XLM` (`0.38`/h, `-$46.70`) son los rezagados extremos mientras `DOT` es `#3` en cadencia (`2.28`/h, `+$22.65`).

### 5A. `M3_11` Clean (`M3Ref + M3CycleV2`) (`2,487` tr, `18.06` tr/h, `2.26`/h/port, E2 `-$17.72`)

| Sym | Tr | tr/h | %Univ | WR% | E2 MTM | uPnL | Med L5 | qwait | BC-01 | QA* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `NEAR` | `420` | `3.05` | `16.9%` | `99.5%` | `+$99.22` | `-$5.85` | `$223.4k` | `148.2s` | `3,030` | `12,905` |
| `UNI` | `368` | `2.67` | `14.8%` | `99.7%` | `+$40.58` | `-$26.57` | `$26.9k` | `56.8s` | `1,395` | `6,464` |
| `DOT` | `314` | `2.28` | `12.6%` | `93.0%` | `+$22.65` | `-$12.63` | `$6.1k` | `11.3s` | `907` | `1,072` |
| `XRP` | `305` | `2.22` | `12.3%` | `98.7%` | `+$50.04` | `+$0.00` | `$135.5k` | `85.2s` | `778` | `1,154` |
| `LINK` | `282` | `2.05` | `11.3%` | `98.2%` | `-$9.45` | `-$55.57` | `$27.0k` | `47.8s` | `730` | `1,451` |
| `AVAX` | `267` | `1.94` | `10.7%` | `97.4%` | `+$36.47` | `+$0.00` | `$35.8k` | `44.0s` | `765` | `1,231` |
| `DOGE` | `194` | `1.41` | `7.8%` | `94.8%` | `-$107.25` | `-$87.67` | `$106.5k` | `16.1s` | `592` | `1,469` |
| `SUI` | `152` | `1.10` | `6.1%` | `95.4%` | `-$41.55` | `-$57.41` | `$49.1k` | `49.3s` | `624` | `1,831` |
| `SOL` | `108` | `0.78` | `4.3%` | `95.4%` | `-$66.11` | `-$46.41` | `$353.9k` | `44.5s` | `498` | `697` |
| `XLM` | `53` | `0.38` | `2.1%` | `94.3%` | `-$46.70` | `-$37.65` | `$308.3k` | `379.9s` | `1,320` | `7,776` |
| `ADA` | `24` | `0.17` | `1.0%` | `100.0%` | `+$4.39` | `+$0.00` | `$433.8k` | `1,150.5s` | `2,113` | `6,255` |
| **TOT** | **`2,487`** | **`18.06`** | **`100%`** | `-` | **`-$17.72`** | **`-$329.76`** | `-` | `-` | **`12,752`** | **`42,305`** |

### 5B. `M5_HEAVY_17` Clean (`M5HeavyRef + M5HeavyCycleV2`) (`3,231` tr, `23.47` tr/h, `2.93`/h/port, E2 `-$130.29`)

| Sym | Tr | tr/h | %Univ | WR% | E2 MTM | uPnL | Med L5 | qwait | BC-01 | QA* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `AAVE` | `411` | `2.99` | `12.7%` | `93.7%` | `-$52.33` | `-$5.32` | `$4.2k` | `8.1s` | `2,709` | `1,745` |
| `NEAR` | `315` | `2.29` | `9.7%` | `100.0%` | `+$79.63` | `-$5.78` | `$223.4k` | `169.2s` | `11,194` | `8,655` |
| `UNI` | `297` | `2.16` | `9.2%` | `98.0%` | `+$32.72` | `-$26.49` | `$26.9k` | `45.4s` | `5,128` | `4,947` |
| `HBAR` | `265` | `1.92` | `8.2%` | `98.1%` | `+$45.26` | `+$0.00` | `$20.3k` | `37.4s` | `4,000` | `2,927` |
| `LTC` | `247` | `1.79` | `7.6%` | `99.2%` | `+$42.61` | `+$0.00` | `$40.1k` | `138.2s` | `3,161` | `2,097` |
| `DOT` | `233` | `1.69` | `7.2%` | `95.7%` | `-$43.16` | `-$75.18` | `$6.1k` | `25.5s` | `2,515` | `1,133` |
| `LINK` | `195` | `1.42` | `6.0%` | `97.9%` | `-$22.02` | `-$52.21` | `$27.0k` | `12.1s` | `2,283` | `994` |
| `OP` | `194` | `1.41` | `6.0%` | `94.8%` | `-$2.07` | `-$25.03` | `$4.4k` | `77.6s` | `1,014` | `434` |
| `XRP` | `191` | `1.39` | `5.9%` | `100.0%` | `+$30.84` | `+$0.00` | `$135.5k` | `148.5s` | `1,830` | `830` |
| `AVAX` | `188` | `1.37` | `5.8%` | `97.3%` | `+$25.24` | `+$0.00` | `$35.8k` | `70.0s` | `2,005` | `755` |
| `INJ` | `172` | `1.25` | `5.3%` | `93.0%` | `+$9.20` | `-$4.95` | `$6.5k` | `30.9s` | `2,221` | `1,936` |
| `DOGE` | `159` | `1.15` | `4.9%` | `93.1%` | `-$66.26` | `-$41.74` | `$106.5k` | `16.1s` | `1,892` | `986` |
| `SUI` | `130` | `0.94` | `4.0%` | `98.5%` | `-$9.34` | `-$34.69` | `$49.1k` | `57.4s` | `3,560` | `2,058` |
| `SOL` | `77` | `0.56` | `2.4%` | `94.8%` | `-$73.38` | `-$46.41` | `$353.9k` | `44.5s` | `1,639` | `460` |
| `APT` | `76` | `0.55` | `2.4%` | `93.4%` | `-$93.59` | `-$90.72` | `$20.2k` | `106.8s` | `764` | `1,120` |
| `XLM` | `41` | `0.30` | `1.3%` | `97.6%` | `-$42.94` | `-$42.09` | `$308.3k` | `230.6s` | `5,441` | `4,208` |
| `ADA` | `40` | `0.29` | `1.2%` | `100.0%` | `+$9.29` | `+$0.00` | `$433.8k` | `267.2s` | `8,509` | `4,692` |
| **TOT** | **`3,231`** | **`23.47`** | **`100%`** | `-` | **`-$130.29`** | **`-$450.62`** | `-` | `-` | **`59,865`** | **`39,977`** |

| 5C. `PA-02` Nivel Portafolio (`PORTFOLIO_LEVEL_ONLY_IN_LATEST_STATE`, `[EMPIRICAL_REAL_137H]`) | `stale_cancels` | `post_only_rej` | `queue_aborts` | `trades_closed` | `cancel_to_fill` |
|---|---:|---:|---:|---:|---:|
| M3Ref | `28,319` | `1,553` | `87,145` | `1,303` | **`89.81x`** |
| M3CycleV2 | `24,719` | `1,431` | `75,759` | `1,184` | **`86.07x`** |
| **M3_clean_total** | `53,038` | `2,984` | `162,904` | `2,487` | **`88.03x`** |
| M5HeavyRef | `31,992` | `2,190` | `88,817` | `1,737` | **`70.81x`** |
| M5HeavyCycleV2 | `26,156` | `1,919` | `75,415` | `1,494` | **`69.27x`** |
| **M5_clean_total** | `58,148` | `4,109` | `164,232` | `3,231` | **`70.10x`** |

| 5D. Reemplazo Ex-Ante `M3` (`[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`) | `dTrades` (`dtr/h`, `d%`) | `dE2 MTM` | Post `tr/h` | Post `E2 MTM` |
|---|---:|---:|---:|---:|
| 3-for-2: `ADA/XLM/DOT -> LTC/HBAR` | `+121` (`+0.88`, `+4.87%`) | **`+$107.54`** | `18.94` | `+$89.82` |
| 2-for-2: `ADA/XLM -> LTC/HBAR` | `+435` (`+3.16`, `+17.49%`) | **`+$130.18`** | `21.22` | `+$112.47` |
| 2-for-2: `ADA/DOT -> LTC/HBAR` | `+174` (`+1.26`, `+7.00%`) | **`+$60.84`** | `19.33` | `+$43.12` |
| 2-for-2: `XLM/DOT -> LTC/HBAR` | `+145` (`+1.05`, `+5.83%`) | **`+$111.93`** | `19.12` | `+$94.22` |
- **Caveat Slot-Interaction `[MODEL_PROXY]`**: Additive static proxy; does NOT model dynamic 4-slot / 2-side-cap contention, queue priority shifts, or capital reallocation interactions.

### 5E. Auditoria Zombis Parciales Cronicos (`PFZ`: `15-35% fill`, `>=48h`, `MAE>=400bp`, `0 M4`)

- **Censo & Asimetria `[EMPIRICAL_REAL_137H]` + `[COUNTERFACTUAL_E8]`**: **`n = 6`** (`1` cl / `5` op; `M3=0`, `M5=6`, `M4=0`; `n_eff = 3`; sensibilidad `15-45%` = `6`). Caso marcado: **`M5HeavyCycleV2 Tier100 tid=649 APTUSDT`** (`18.63%`, `107.04h`, `MAE 1135.5bp`, **`5.37x`**). Asimetria de costo: **`22.94%`** (`-$31.58` real vs `-$137.64` full-clip); recuperacion empirica **`LB=0.0%` / `AJ=0.0%` / `liq=0.0%`**.
- **Manski Bounds, Amplificacion `3x-6x` & Veredicto `[MODEL_PROXY]` + `[INFERENCE]`**: **`[-$55.71, +$11.03, +$55.34]`** (`monotonic=True`). Cortar un stub `~22%` libera el slot para re-entrar a **`4.13x-5.37x`** (`media 4.54x`, riesgo de amplificacion `3x-6x` en el mismo regimen adverso). Gate potencia (`n=6 < 10`, placebo no ejecutado): **`UNDERPOWERED_N_LT_10_DO_NOT_CUT_PFZ_AMPLIFICATION_RISK` (`DO_NOT_CUT_PFZ`)**.

| Status | Arm | Tier | `tid` | Sym | Fill% (`Amp`) | Age | MAE | Act / Full | BC-01 | Manski `[Pess / Base / Opt]` |
|---|---|---|---:|---|---:|---:|---:|---|---:|---|
| `CLOSED` | `M5HeavyRef` | `Tier1000` | `763` | `INJ` | `22.54%` (`4.44x`) | `49.3h` | `600bp` | `-$4.53/-$20.10` | `51,829` | `[-$2.53, +$0.75, +$1.00]` |
| `OPEN` | `M5HeavyCycleV2` | `Tier100` | `649` | `APT` | `18.63%` (`5.37x`) | `107.0h` | `1136bp` | `-$0.61/-$3.25` | `63` | `[-$1.89, +$0.31, +$1.35]` |
| `OPEN` | `M5HeavyCycleV2` | `Tier2000` | `331` | `APT` | `24.20%` (`4.13x`) | `126.5h` | `1221bp` | `-$9.66/-$39.91` | `105` | `[-$20.11, +$4.54, +$25.63]` |
| `OPEN` | `M5HeavyTarget01` | `Tier1000` | `845` | `INJ` | `22.58%` (`4.43x`) | `93.2h` | `863bp` | `-$5.59/-$24.77` | `315` | `[-$10.38, +$1.81, +$8.69]` |
| `OPEN` | `M5HeavyTargetV3` | `Tier1000` | `884` | `INJ` | `22.50%` (`4.44x`) | `93.2h` | `863bp` | `-$5.59/-$24.86` | `450` | `[-$10.43, +$1.81, +$9.21]` |
| `OPEN` | `M5Manual` | `Tier1000` | `883` | `INJ` | `22.61%` (`4.42x`) | `93.2h` | `863bp` | `-$5.59/-$24.74` | `300` | `[-$10.37, +$1.81, +$9.45]` |

## 6. Plan Operativo Pre-`168h` (31 dic) / `432h` (`2027-01-11 01:01 CLT`) & CLI Verbatim

1. **Candado `NO-TOUCH` (`sniper-tokio-4`, `-30.31h` a `168h`, `-294.31h` a `432h`)**: Cero despliegues, cero reinicios de `168h.service`/`web.service`/`tg`, cero cambios de parametros (`K = 0`, `M_cum_live = 344`, `promotion_forbidden_lt_432h = True`).
2. **Check Intermedio `168h` (31 dic, read-only)**: Capturar `sre_168h_memory_stat.txt` y verificar `web anon ~96.0 MiB`, `168h anon ~78.0 MiB`, `swap = 0`, `oom = 0`, PSI `avg = 0.00`, y re-correr los 3 runners congelados + `audit_v431_137h_runner.py`. Encolar **V4.4 Bloque A** (`POSIX_FADV_DONTNEED` + bootstrap cold-start + test unitario en `web_observatory`) **unicamente post-`432h`**.
3. **Criterios Ciegos `432h` (`2027-01-11 01:01 CLT`)**: (a) `DROP_M4_FULL`: `uptime >= 432h` + `C1 >= 80%` liqs `THIN5+PEPE` + `C2 >= 80%` slip E2 + `C3 < $0` drag `M4`; (b) `OPT1 + HWM_OpW` y `V2_NoCycle vs Ref_Pure`: exigir `|t_NW6| >= 4.1806` concordante con `t_NW12`/`t_Andrews`, signo `H1/H2 + Ex-STRK + LOSO` y `drift_e8 = 0`; (c) `M3/M5` (`L2A/L2B`, `ADA/XLM -> LTC/HBAR`, `PFZ`): exigir `n_eff_liq >= 5`, replay dinamico de 4 slots para reemplazos `M3`, y mantener `DO_NOT_CUT_PFZ` salvo `n_pfz >= 10`, `manski_pess > 0` y `p_placebo < 0.05`.

```bash
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --out-json data_local/audit_v431_137h/lab_v44_vault15_simple_137h_results.json --out-md data_local/audit_v431_137h/lab_v44_vault15_simple_137h_report_tmp.md --stage-label STAGE1_EXPLORATORY_137H
python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --baseline-v15-json data_local/audit_v431_137h/lab_v44_vault15_simple_137h_results.json --out-json data_local/audit_v431_137h/lab_v44_opt1_deep112_137h_results.json --out-md data_local/audit_v431_137h/lab_v44_opt1_deep112_137h_report_tmp.md --stage-label STAGE1_EXPLORATORY_137H --regime-split-pulse 5327
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --out-json data_local/audit_v431_137h/lab_v44_m3m5_defenses_137h_results.json --out-md data_local/audit_v431_137h/lab_v44_m3m5_defenses_137h_report_tmp.md --stage-label STAGE1_EXPLORATORY_137H --regime-split-pulse 5327 --sre-stat data_local/audit_v431_137h/sre_137h_memory_stat.txt
python -B scripts/research/audit_v431_137h_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --out-json data_local/audit_v431_137h/audit_v431_137h_results.json --out-md DOCS/AUDIT_V431_137H_FORENSIC_SYNTHESIS_REPORT.md
```
