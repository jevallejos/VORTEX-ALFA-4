# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `165.8h / 166.04h` (~1 Semana Completa, Sintesis Multi-Agente)

> **Epistemic Gate**: `STAGE1_EXPLORATORY_165H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True` | **Corte Oficial**: `2027-01-11 01:01 CLT` (`432 h`) | **Produccion**: `sniper-tokio-4` **`NO-TOUCH`** | **CANONICAL_SHA256**: `c098fca9867113cf` (`c098fca9867113cf744e541c371383af8c42712ca938ee4e22a0543a06447bbc`) | **run_id**: `v4_run_1798084901130496975` (`v4.3.1`) | **uptime_h**: `166.04h` (`pulse_seq = 9,962`) | **drift_e8**: `0` (`64/64`) | **truncated_tail**: `0` (`0` mid-corrupt)

> **Etiquetas Epistemicas (separacion estricta)**: `[EMPIRICAL_REAL_165H]` `[EXACT_REACCOUNTING_E8]` `[COUNTERFACTUAL_E8]` `[MODEL_PROXY]` `[INFERENCE]`.

## 1. Veredicto Ejecutivo Frio (`165.8h / 166.04h`, `K = 0`, ~1 Semana Completa) + Estado `NO-TOUCH`

> **Mandatory Gate**: `STAGE1_EXPLORATORY_165H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True`

- **Veredicto Frio `[EMPIRICAL_REAL_165H]` + `[INFERENCE]`**: **`0/288`** duelos `opt1_165h` (`max|t_NW6| = 1.4493`), **`0`** candidatos `m3m5_165h` (`max|t_NW6| = 2.0160`) y **`0`** pares `v15_165h` (`max|t_NW6| = 1.7441`) superan `t_crit = 4.1806`. **`sniper-tokio-4`** permanece **100% `NO-TOUCH`** hasta el corte oficial **`2027-01-11 01:01 CLT`** (`432 h`, faltan `265.96 h`; `1.96 h` a `168 h`). `promotion_forbidden_lt_432h = True` (`K = 0`, `M_cum_live = 344`).
- **Sintesis 4 Ejes**: (1) **M3 & L2A**: `39/74` Longs 137h cerrados (`32` BD / `6` L2A / `1` L2B), `M3CycleV2` verde en Small (`+1.96%`/`+1.66%`) pero con `UNIUSDT Short` censurado (`liq_risk $217.96`), Manski `UNIUSDT L2A` cruza `0`, primeros `2` `fast_dd_500bp` (`STRK Short`); (2) **M4 & RC-01**: `+15` liqs (`44->59`, `100% M4 STRK Short`, `M3=0/M5=0`, 1ra `M4Manual T2k`), `M4F3 #289..#292` `4/4 DESTROYED_VALUE_AT_165H` (`-$21.30` E2, `rc01_err=0`); (3) **Runners Congelados**: `V2_NoCycle - Ref_Pure` empata (`-$55.57` Full `t=-0.20`, `+$110.52` Ex-STRK), `OPT1+HWM_OpW` `decap=0`, `M3/M5` `liqs=0` / `TP_Sac=0%`; (4) **R4, PFZ & SRE**: alerta `L5 < $5k` en `AAVE,OP`, PFZ `n=6<10` (`DO_NOT_CUT_PFZ`), `web.service` **`PAGE_CACHE_RECLAIMABLE_SAFE`** (reclaim probado `154.75->110.59 MiB`) y `168h.service` **`HEALTHY_EMPIRICAL_RECLAIM_PROVEN`**.

| Integridad & Paridad (`[EMPIRICAL_REAL_165H]` / `[EXACT_REACCOUNTING_E8]`) | Valor Verificado | Estado |
|---|---|---|
| `portfolios_reconciled` / `real_tiers` | `64` portafolios / `4` tiers (`Tier100/Tier200/Tier1000/Tier2000`) | `exact_e8_64_pass = True` |
| `pulse_seq` / `uptime_h` (`uptime_secs`) | `9,962` pulsos / `166.04h` (`597,732 s`, split `p5327`) | `run_id = v4_run_1798084901130496975` (`v4.3.1`) |
| `global_max_abs_drift_e8` / `truncated_tail` / `corrupt_mid` | `0` E8 / `0` / `0` | `100%` exacto (`0` corrupcion) |
| Paridad Runners (`V15` / `Opt1` / `M3M5`) | `v15 Manual` `12/12` `reserve_e8 diff == 0` (`12/12=True`; race live-copy 1 trade `M5Manual|Tier2000` `win_mod5 2 vs 1`, `snap=528/jsonl=527`); `Opt1 60/60=True`, `E0>=E1>=E2=True`, `M4_excl=0` | `0/288` Opt1 & `0` M3M5 pasan `t_crit=4.1806` |

| Runner Congelado `165h` | Relpath | `pulse_seq` | `uptime_h` | `drift_e8` | `SHA-256` (`[EXACT_REACCOUNTING_E8]`) |
|---|---|---:|---:|---:|---|
| `Vault15 Simple` (`v15_165h`) | `data_local/audit_v431_165h/lab_v44_vault15_simple_165h_results.json` | `9,962` | `166.0367h` | `0` | `c038d896b131b424` (`c038d896b131b424483b8e0af97dd9c9c8a8d436814e37c892bf9f5e2735638d`) |
| `Option 1 Deep` (`opt1_165h`) | `data_local/audit_v431_165h/lab_v44_opt1_deep112_165h_results.json` | `9,962` | `166.0367h` | `0` | `d6577542bc757ee9` (`d6577542bc757ee9d5eb7d2bdd101c4c105570ece6be39b01bcef818b68d3244`) |
| `M3/M5 Defenses` (`m3m5_165h`) | `data_local/audit_v431_165h/lab_v44_m3m5_defenses_165h_results.json` | `9,962` | `166.0367h` | `0` | `533faff38dc07001` (`533faff38dc070012bd7fde9d24d3e29ee0639e1a726aed0864f95c01d650301`) |
| `Audit 165h Payload` | `audit_v431_165h_results.json` | `9,962` | `166.0367h` | `0` | `c098fca9867113cf` (`c098fca9867113cf744e541c371383af8c42712ca938ee4e22a0543a06447bbc`) |

## 2. Autopsia Profunda de M3 (`137.7h -> 166.0h`): Reversion Longs, `M3CycleV2` Verde en Small, Short Squeeze `UNIUSDT` (`L2A` vs Gemelos) y Primeros `fast_dd_500bp = 2`

- **Reversion `74` Longs M3 Abiertos `@137h` `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: **`39/74` cerrados** (**`32` `BreakevenDecay`**, `6` `L2A`, `1` `L2B`, **`0` `TakeProfitSv`**) y **`35` abiertos** (`SOL 16/16 BD`, `LINK 10/10 BD`; rezagados abiertos: `DOGE 10`, `SUI 10`, `XLM 8`, `DOT 7`). uPnL `@137h` `-$1,044.31` -> liberado `-$444.97`, realizado `-$159.25` (ganancia reversion **`+$285.73`**), uPnL aun abierto `-$373.60`; funding cerrado `+$3.34` / abierto `+$2.88`; `hold_h` med cerrados `113.2h` (max `122.7h`), abiertos `119.7h` (max `135.5h`).

| Portafolio Verde (`[EMPIRICAL_REAL_165H]`) | MTM `137h` | MTM `166h` (`d137->166`) | uPnL `137h -> 166h` | Tr `137->166` | Liqs | Giro Verde |
|---|---:|---:|---|---:|---:|---|
| `M3CycleV2|Tier100` | `-0.82%` | **`+1.96%`** (`+$2.78`) | `-$8.72 -> -$7.14` | `288->327` | `0` | `True` |
| `M3CycleV2|Tier200` | `-1.17%` | **`+1.66%`** (`+$5.67`) | `-$17.74 -> -$14.40` | `287->326` | `0` | `True` |
| `M5HeavyCycleV2|Tier100` | `+2.19%` | **`+3.68%`** (`+$1.49`) | `-$7.49 -> -$9.09` | `366->470` | `0` | `False` |

| Descomposicion Exacta `M3CycleV2 - M3Ref` (`all_exact=True`, `opt1_slip_match=True`) | `V2 E1` | `Ref E1` | `dE1 (V2-Ref)` | `+(-L2A/B Ref)` | `dAntiStub` | `CycleV2` | `Slot/Phase/Open` | `UNI Short uPnL (liq_risk)` |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `Tier100` | `+$1.96` (`+1.96%`) | `-$0.77` (`-0.77%`) | **`+$2.73`** | `+$9.73` | `+$0.00` | `+$0.00` | `-$7.01` | `-$3.71` (`$6.51`) |
| `Tier200` | `+$3.33` (`+1.66%`) | `-$1.93` (`-0.96%`) | **`+$5.26`** | `+$19.66` | `+$0.00` | `+$0.00` | `-$14.40` | `-$7.43` (`$13.03`) |
| `Tier1000` | `-$3.99` (`-0.40%`) | `-$7.92` (`-0.79%`) | **`+$3.93`** | `+$82.35` | `-$0.85` | `-$5.71` | `-$71.86` | `-$37.75` (`$66.20`) |
| `Tier2000` | `-$44.56` (`-2.23%`) | `-$13.30` (`-0.66%`) | **`-$31.26`** | `+$151.46` | `-$1.26` | `-$12.16` | `-$169.30` | `-$75.39` (`$132.22`) |
| **ALL** | `-$43.26` (`-1.31%`) | `-$23.92` (`-0.72%`) | **`-$19.35`** | `+$263.20` | `-$2.11` | `-$17.88` | `-$262.57` | `-$124.28` (`$217.96`) |
- **Cero Complacencia `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: **`NOT_PURE_MECHANICAL_EDGE_RIGHT_CENSORED`**. `M3CycleV2` lidera `T100/T200/T1000` pero pierde en `T2000` (`-$31.26`) y `ALL` (`-$19.35`); carga `4` `UNIUSDT Short` censurados (`MAE 1310.14bp`, `dist_liq 6.34%` entry / `7.30%` mark, `uPnL -$124.28`, **`liq_risk $217.96`**).
- **Experimento Pareado `UNIUSDT Short L2A` `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: **`22` L2A** (`19` C1 + `3` C2) vs **`37` gemelos abiertos** (`34` C1 + `3` C2 `M4F3`), `E0>=E1>=E2=True`, `manski_mono=True`. Trampa cadena **`M3Ref L2B -> re-entry -> L2A`**: `Tier200` `L2B #1088(-$0.78)->L2A #1327(-$6.27)`=`-$7.05` vs twin `-$7.40`; `Tier1000` `L2B #1089(-$6.66)->L2A #1328(-$31.40)`=`-$38.06` vs twin `-$37.63`; `Tier2000` `L2B #1090(-$13.32)->L2A #1329(-$62.76)`=`-$76.09` vs twin `-$75.16` (en `M5HeavyRef`, `L2B` `T1k/T2k` corto temprano sin re-entrar `-$6.68/-$13.35`). Otros L2A post-137h `M3/M5` (`19` patas): `M3|DOGE|Long` `4` (`-$103.93` E2), `M3|XLM|Long` `2` (`-$56.39` E2), `M5|AAVE|Short` `8` (`-$208.92` E2, slip `$3.25` `1.16x`), `M5|DOGE|Long` `4` (`-$103.77` E2), `M5|XLM|Long` `1` (`-$25.09` E2).

| Manski `UNIUSDT Short` (`Twin - L2A`, `[MODEL_PROXY]`) | C1 Estricto (`n`) `[Pess, Base, Opt]` | All-22 Cadena (`n`) `[Pess, Base, Opt]` | Cruza `0` |
|---|---|---|---:|
| `M3` | `n=5` `[-$118.15, -$21.27, +$107.41]` | `n=8` `[-$208.39, -$20.25, +$229.63]` | `True` |
| `M5` | `n=6` `[-$123.50, -$21.69, +$113.53]` | `n=6` `[-$123.50, -$21.69, +$113.53]` | `True` |
| `M4` | `n=8` `[-$228.18, -$40.50, +$208.76]` | `n=8` `[-$228.18, -$40.50, +$208.76]` | `True` |
| **ALL** | `n=19` `[-$469.83, -$83.46, +$429.70]` | `n=22` `[-$560.08, -$82.44, +$551.92]` | `True` |
- **Primeros `fast_dd_500bp = 2` & Giro `near10` (`178 -> 394`) `[EMPIRICAL_REAL_165H]`**: Ambos `fast_dd_500bp` en **`STRKUSDT Short`** (`2026-12-30T13:57:06Z`, `mae 500.58bp`, `dist_liq 14.44%`, `hawkes_rho 0.7189` [max `0.9552`], `sigma60 149.6bp`, `L5 bid/ask $358/$127`): `M4FortressV3 Tier1000 tid=3190` -> **`OPEN`** (`-$17.27`, `final_mae 1266.7bp`); `M4Ref Tier100 tid=4096` -> **`L2A`** (`-$3.29`, `final_mae 995.3bp`). **`+216` `near10`** post-137h (`M3=40`, `M5=55`, `M4=121`): cuota **Short** salta **`53.4% -> 75.5%` (`+22.1 pp` giro Long->Short)**; top: `UNI S` `56`, `AAVE S` `42`, `STRK S` `34`, `DOGE L` `28`, `ENA S` `18`, `XLM L` `17`.

## 3. Ola `+15` Liqs (`44 -> 59`, `100% M4`), `DROP_M4_FULL`, y Autopsia `RC-01` de Ciclos `#289..#292` (`M4FortressV3`)

- **Reconciliacion Exacta `59/59` `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: `exact_1to1=True`, `drift_e8=0`, **`M3=0` / `M5=0` / `M4=59`** (`STRK=41` `-$1,924.19`, `EDEN=18` `-$608.54`, total `-$2,532.73`). Las **`+15` nuevas** son **`100.0%` `STRKUSDT Short`** (`-$603.38`) en `5` micro-rafagas (B1 `12-30T05:09Z` `2` (`-$12.16`); B2 `12-30T10:50Z` `4` (`-$10.09`); B3 `12-30T12:48Z` `4` (`-$100.72`); B4 `12-30T13:56Z` `4` (`-$348.01`); B5 `12-31T00:25Z` `1` (`-$132.40`)). **1ra liq `M4Manual Tier2000`**: `tid=3317` (`2026-12-31T00:25:57Z`, `STRK Short`, `mae 1960.7bp`, `hold 14.23h`, **`net -$132.40`**, **`Debt $132.40`** exacto `match=True`, `reserve $59.42`).

| Regla Condicional `DROP_M4_FULL` (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | Umbral | Valor `166.04h` | Estado |
|---|---|---:|---|
| `C1` Share liqs `THIN5+PEPE` (`M3=0, M5=0`) | `>= 80%` | **`100.00%`** (`59/59`) | `PASS_INTERIM=True` |
| `C2` Share slip E2 L5 `THIN5+PEPE` (`1,037` takers; `opt1 6-arm` `236` exact `True`) | `>= 80%` | **`97.50%`** (`$375.59/$385.21`) | `PASS_INTERIM=True` |
| `C3` Drag E2 MTM `M4` vs `M3/M5` (`16` brazos & `opt1`) | `< $0` | `M4 -$4,148.93` (`-$691.49`/arm) vs `M3 -$72.16`, `M5 -$175.49`; `opt1` `V2 -$773.10/Ref -$799.68` | `DRAG_CONFIRMED=True` |
| **Gate Oficial `432h`** | `>= 432h` | `166.04h` (`met=False`) | **`LOCKED pre-432h (allowed=False)`** |

- **Autopsia `RC-01` Ciclos `#289..#292` (`M4FortressV3`, `all_rc01_err_e8 = 0`) `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]`**: **`4/4` `DESTROYED_VALUE_AT_165H`** (`-$20.92 E1 / -$21.30 E2`), **`0` `HIT_LIQ` / `20` `HIT_TP` / `7` `OPEN`** en `27` rojos cerrados (`4` babies salvados, `vault=$0.00`, `debt_paid=$302.72`).

| Cyc (`M4F3`) | Reds/Bab | `op_gain` | `red_cost` | `debt_paid` (`after`) | Slip E2 (`nom`) | CF HOLD `@165h` | `dE2` | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `#289` (`Tier2000`) | `8/1` | `$263.86` | `$91.33` | `$172.52` (`$198.63`) | `$0.26` (`$12.56`) | `-$91.47` | **`-$0.12`** | `DESTROYED_VALUE_AT_165H` |
| `#290` (`Tier1000`) | `7/0` | `$147.50` | `$51.66` | `$95.83` (`$80.46`) | `$0.09` (`$0.09`) | `-$36.03` | **`-$15.72`** | `DESTROYED_VALUE_AT_165H` |
| `#291` (`Tier200`) | `6/2` | `$32.23` | `$11.28` | `$20.95` (`$23.78`) | `$0.02` (`$0.02`) | `-$7.10` | **`-$4.20`** | `DESTROYED_VALUE_AT_165H` |
| `#292` (`Tier100`) | `6/1` | `$20.64` | `$7.22` | `$13.41` (`$12.83`) | `$0.00` (`$0.00`) | `-$5.98` | **`-$1.25`** | `DESTROYED_VALUE_AT_165H` |
| **TOTAL (`4`)** | **`27/4`** | `-` | **`$161.50`** | **`$302.72`** | **`$0.37`** (`$12.68`) | **`-$140.58`** | **`-$21.30`** | **`DESTROYED_VALUE_AT_165H`** |

## 4. Evolucion Longitudinal `112.44h -> 137.69h -> 166.04h` de los 3 Runners Congelados (`V2_NoCycle` vs `Ref_Pure`, `OPT1 + HWM_OpW` vs `HWM_MTM`, `M3/M5 Defenses`)

| Duelo `V2_NoCycle - Ref_Pure` E2 L5 (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | `dE2` `112h -> 137h -> 166h` | `t_NW6 / 12 / And` (`166h`) | `CI95%` (`166h`) | `P>0` | `LOSO` peor | Pass |
|---|---|---|---|---:|---|---|
| `Full` | `+$105.22 -> +$102.07 -> -$55.57` | `-0.20 / -0.22 / -0.19` | `[-$593.70, +$490.35]` | `44.0%` | `STRK` `+$110.52` | `False` |
| `Ex-STRK` | `+$119.12 -> +$169.56 -> +$110.52` | `+0.47 / +0.58 / +0.46` | `[-$360.72, +$588.56]` | `70.6%` | `XLM` `+$35.32` | `False` |
| `Ex-THIN` | `+$76.51 -> +$86.10 -> +$47.68` | `+0.23 / +0.28 / +0.23` | `[-$375.43, +$468.10]` | `60.0%` | `XLM` `-$27.52` | `False` |
| `M3` | `+$88.47` (`166h`) | `+0.88 / +0.96 / +0.87` | `[-$91.41, +$312.74]` | `80.1%` | `UNI` `-$8.27` | `False` |
| `M5` | `-$37.89` (`166h`) | `-0.23 / -0.28 / -0.23` | `[-$371.33, +$295.10]` | `40.7%` | `DOT` `+$38.07` | `False` |
| `M4` | `-$106.15` (`166h`) | `-0.55 / -0.55 / -0.53` | `[-$539.90, +$263.25]` | `31.7%` | `STRK` `+$59.94` | `False` |

| Regla Vault `112h->137h->166h` (`decap<W0 = 0`) | `OPT1+HWM_OpW` `VL` (`VL_s / mEff%`) | `OPT1+HWM_MTM` `VL` (`VL_s / mEff%`) | `1/5 Flat+OpW` `VL` (`VL_s / mEff%`) | `t_NW6` `O1-Fl / MTM-OpW VL / mEff` |
|---|---|---|---|---|
| `V2_NOCYCLE` | `$144.7->$161.9->$181.9` (`$41.8`/`70.92%`) | `$57.8->$60.1->$61.8` (`$6.6`/`71.99%`) | `$130.9->$142.9->$161.5` (`$42.1`/`70.96%`) | `+3.44 / -3.87 / +12.95` |
| `REF_PURE` | `$161.6->$198.3->$242.5` (`$62.9`/`73.41%`) | `$63.1->$66.0->$70.4` (`$7.7`/`74.84%`) | `$148.8->$181.2->$217.7` (`$63.8`/`73.58%`) | `+3.44 / -5.48 / +8.96` |

- **`M3/M5 Defenses` (`115.25h -> 137.69h -> 166.04h`, `0 M4`) `[COUNTERFACTUAL_E8]` + `[INFERENCE]`**: **`liqs = 0`** (`n_eff_liq = 0`), **`TP_Sac = 0.00%`**, `near10`: **`27 -> 46 -> 141`** (`M3=47`, `M5=94`), `any_passes_t_crit = False` (`max|t_NW6| = 2.0160`), **`CTRL_SCAR`**: `M3M5_ALL` `-$78.02` (`t6=-2.75`) vs `dedup_physical` **`+$3.03`** (`t6=+0.39`, `SANITY_CHECK_FAILED`).

| Candidato `M3/M5` (`115h -> 137h -> 166h`) | `115h -> 137h -> 166h` (`d$`) | `t_NW6 / 12 / And` (`166h`) | Lectura Fria |
|---|---|---|---|
| `BD1_FUNDING_COMP` (`M3M5`) | `-$0.58 -> -$0.58 -> -$8.10` | `-1.23 / -1.24 / -1.22` | Negativo sin sig. |
| `BD2_TWO_STEP_ASYM` (`M3M5`) | `-$3.82 -> -$3.21 -> -$12.34` | `-1.44 / -1.37 / -1.40` | Negativo sin sig. |
| `BD3_NEARMISS_TIEBREAK` (`M3M5`) | `+$0.00 -> +$0.00 -> -$4.12` | `-1.21 / -1.22 / -1.19` | Primeros disparos negativos |
| `BD_COMBO_123` (`M3M5`) | `+$8.99 -> +$9.60 -> -$3.49` | `-0.26 / -0.24 / -0.26` | Vuelco a negativo, t<<4.18 |
| `CTRL_SCAR_MINUS2BP` (`M3M5`) | `-$51.72 -> -$52.22 -> -$78.02` | `-2.75 / -2.73 / -2.43` | SCAR negativo en M3M5_ALL; dedup +$3.03 |
| `L2A_OFF_vs_ON_E2` (`M3_ALL`) | `-$6.13 -> -$5.91 -> +$17.38` | `+0.52 / +0.68 / +0.31` | L2A pasa a positivo al apagar en M3 |
| `L2A_OFF_vs_ON_E2` (`M5_ALL`) | `+$9.84 -> +$215.29 -> +$262.69` | `+1.25 / +1.16 / +1.18` | Dominado por AAVE+DOGE+UNI M5 |
| `L2A_OFF_vs_ON_E2` (`M3M5_ALL`) | `+$3.71 -> +$209.39 -> +$280.07` | `+1.29 / +1.22 / +1.15` | Apagar L2A ahorra pero t<<4.18 |
| `L2B_OFF_vs_ON_E2` (`M3M5_ALL`) | `-$55.45 -> -$148.66 -> -$155.27` | `-0.75 / -0.75 / -0.75` | Apagar L2B empeora, t<<4.18 |

## 5. Tabla 1-Semana `R4` & `PA-02` (`M3_11` vs `M5_HEAVY_17`, Alerta `L5` `AAVE/OP`, Reemplazos `M3`), Zombis Parciales (`PFZ`) y Verificacion SRE `165h`

- **Cadencia `R4` & Alerta `L5 < $5,000` (`!`) `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: Brazos limpios (`Ref+CycleV2`, `8` ports c/u, `0 M4`, `QA*=TIER100_ONLY_IN_EVENTS_JSONL`). `M3_11` `0` alertas `L5`; `M5_HEAVY_17` **`2` alertas `< $5,000`**: `AAVE` (`$4.1k`), `OP` (`$4.1k`).

### 5A. `M3_11` Clean (`M3Ref + M3CycleV2`) (`2,936` tr, `17.68`/h, `2.21`/h/p, E2 `-$66.03`)

| Sym | Tr | tr/h | %Univ | WR% | E2 MTM | uPnL | Med L5 | qwait | BC-01 | QA* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `NEAR` | 585 | 3.52 | 19.9% | 99.7% | +$151.90 | +$0.00 | $214.1k | 137.5s | 5,164 | 17,479 |
| `UNI` | 391 | 2.35 | 13.3% | 98.0% | -$179.68 | -$124.28 | $26.1k | 45.7s | 1,464 | 6,737 |
| `XRP` | 354 | 2.13 | 12.1% | 98.9% | +$59.14 | +$0.00 | $139.3k | 85.2s | 1,037 | 1,440 |
| `DOT` | 348 | 2.10 | 11.9% | 93.1% | -$46.47 | -$88.72 | $6.2k | 8.9s | 1,186 | 1,506 |
| `LINK` | 333 | 2.01 | 11.3% | 97.9% | +$42.99 | -$13.35 | $26.9k | 47.8s | 831 | 1,565 |
| `AVAX` | 297 | 1.79 | 10.1% | 97.6% | +$41.57 | +$0.00 | $36.4k | 70.0s | 1,072 | 1,677 |
| `DOGE` | 234 | 1.41 | 8.0% | 95.7% | -$66.58 | -$53.01 | $108.5k | 16.8s | 862 | 2,030 |
| `SUI` | 164 | 0.99 | 5.6% | 94.5% | -$21.36 | -$38.97 | $50.0k | 49.3s | 789 | 2,112 |
| `SOL` | 128 | 0.77 | 4.4% | 96.1% | -$29.92 | -$13.55 | $362.6k | 44.5s | 641 | 878 |
| `XLM` | 62 | 0.37 | 2.1% | 95.2% | -$28.71 | -$21.53 | $299.6k | 331.8s | 2,130 | 10,433 |
| `ADA` | 40 | 0.24 | 1.4% | 100.0% | +$11.09 | +$0.00 | $431.5k | 287.1s | 3,611 | 7,822 |
| **TOT** | **2,936** | **17.68** | **100%** | `-` | **-$66.03** | **-$353.41** | `-` | `-` | **18,787** | **53,679** |

### 5B. `M5_HEAVY_17` Clean (`M5HeavyRef + M5HeavyCycleV2`) (`3,971` tr, `23.92`/h, `2.99`/h/p, E2 `-$193.63`)

| Sym | Tr | tr/h | %Univ | WR% | E2 MTM | uPnL | Med L5 | qwait | BC-01 | QA* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `NEAR` | 463 | 2.79 | 11.7% | 100.0% | +$125.75 | +$0.00 | $214.1k | 128.1s | 15,631 | 13,046 |
| `AAVE` | 450 | 2.71 | 11.3% | 93.3% | -$248.49 | -$102.13 | **$4.1k!** | 8.5s | 3,079 | 2,032 |
| `UNI` | 333 | 2.01 | 8.4% | 97.0% | -$84.62 | -$123.27 | $26.1k | 47.8s | 6,010 | 5,270 |
| `OP` | 330 | 1.99 | 8.3% | 94.5% | +$34.21 | -$0.53 | **$4.1k!** | 40.8s | 1,839 | 1,074 |
| `HBAR` | 322 | 1.94 | 8.1% | 98.4% | +$54.67 | -$2.04 | $20.7k | 37.4s | 6,072 | 4,005 |
| `LTC` | 310 | 1.87 | 7.8% | 99.4% | +$53.03 | +$0.00 | $39.9k | 151.2s | 4,447 | 2,749 |
| `DOT` | 258 | 1.55 | 6.5% | 95.7% | -$19.56 | -$57.46 | $6.2k | 18.8s | 3,111 | 1,626 |
| `XRP` | 236 | 1.42 | 5.9% | 100.0% | +$38.58 | +$0.00 | $139.3k | 135.9s | 2,441 | 1,013 |
| `LINK` | 232 | 1.40 | 5.8% | 98.3% | +$22.47 | -$13.36 | $26.9k | 33.1s | 2,760 | 1,083 |
| `INJ` | 223 | 1.34 | 5.6% | 94.6% | -$50.89 | -$73.66 | $6.6k | 35.5s | 2,626 | 2,304 |
| `AVAX` | 199 | 1.20 | 5.0% | 97.5% | +$26.80 | +$0.00 | $36.4k | 77.9s | 3,027 | 1,241 |
| `DOGE` | 185 | 1.11 | 4.7% | 94.1% | -$39.15 | -$21.04 | $108.5k | 16.1s | 2,650 | 1,398 |
| `SUI` | 149 | 0.90 | 3.8% | 98.7% | -$1.41 | -$29.68 | $50.0k | 57.4s | 4,651 | 2,736 |
| `APT` | 102 | 0.61 | 2.6% | 91.2% | -$55.98 | -$24.79 | $19.4k | 98.8s | 1,107 | 1,120 |
| `SOL` | 91 | 0.55 | 2.3% | 95.6% | -$31.70 | -$6.18 | $362.6k | 44.5s | 1,988 | 564 |
| `ADA` | 45 | 0.27 | 1.1% | 100.0% | +$12.62 | +$0.00 | $431.5k | 267.1s | 11,508 | 5,904 |
| `XLM` | 43 | 0.26 | 1.1% | 97.7% | -$29.97 | -$29.89 | $299.6k | 230.6s | 7,223 | 5,118 |
| **TOT** | **3,971** | **23.92** | **100%** | `-` | **-$193.63** | **-$484.03** | `-` | `-` | **80,170** | **52,283** |

| 5C. `PA-02` Portafolio (`[EMPIRICAL_REAL_165H]`) | `stale_cancels` | `post_only_rej` | `queue_aborts` | `trades_closed` | `cancel_to_fill` |
|---|---:|---:|---:|---:|---:|
| M3Ref | 36,019 | 1,806 | 111,733 | 1,596 | **93.71x** |
| M3CycleV2 | 29,231 | 1,564 | 90,185 | 1,340 | **90.28x** |
| **M3_clean_total** | 65,250 | 3,370 | 201,918 | 2,936 | **92.15x** |
| M5HeavyRef | 42,722 | 2,792 | 118,647 | 2,193 | **74.86x** |
| M5HeavyCycleV2 | 31,731 | 2,147 | 92,513 | 1,779 | **71.05x** |
| **M5_clean_total** | 74,453 | 4,939 | 211,160 | 3,972 | **73.15x** |

| 5D. Proxy Estatico Reemplazo `M3` (`[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`) | `dTrades` (`dtr/h`, `d%`) | `dE2 MTM` | Post `tr/h` | Post `E2 MTM` |
|---|---:|---:|---:|---:|
| 2-for-2: `ADA/XLM -> LTC/HBAR` | `+530` (`+3.19`, `+18.05%`) | **`+$125.32`** | `20.87` | `+$59.29` |
| 3-for-2: `ADA/XLM/DOT -> LTC/HBAR` | `+182` (`+1.10`, `+6.20%`) | **`+$171.79`** | `18.78` | `+$105.76` |
| 2-for-2: `ADA/DOT -> LTC/HBAR` | `+244` (`+1.47`, `+8.31%`) | **`+$143.08`** | `19.15` | `+$77.05` |
| 2-for-2: `XLM/DOT -> LTC/HBAR` | `+222` (`+1.34`, `+7.56%`) | **`+$182.88`** | `19.02` | `+$116.85` |
- **Caveat Corregido `10 slots / 5 por lado` `[MODEL_PROXY]`**: Additive static proxy; does NOT model dynamic 10 slots / 5 por lado contention, queue priority shifts, or capital reallocation interactions. *(corrige typo `4-slot/2-side` del reporte `137h`)*.
- **5E. Zombis Parciales Cronicos (`PFZ`, `15-35%`, `>=48h`, `MAE>=400bp`, `0 M4`) `[EMPIRICAL_REAL_165H]` + `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: **`n = 6 < 10`** (`1` cl / `5` op; `M3=0`, `M5=6`, `n_eff=3`, sens `15-45%`=`6`). Caso marcado: **`M5HeavyCycleV2 Tier100 tid=649 APT`** (`18.63%`, **`STILL OPEN` `135.4h`**, `MAE 1265.6bp`, `5.37x`). Recuperacion **`LB=0.0% / AJ=0.0% / liq=0.0%`**; amplificacion media **`4.54x`** (`4.13x-5.37x`, asimetria `23.15%`: `-$17.33` vs `-$74.88`); **Manski `[Pess, Base, Opt]` = `[-$75.14, -$3.21, +$22.41]`** (`mono=True`). Gate: **`UNDERPOWERED_N_LT_10 -> DO_NOT_CUT_PFZ`** (`DO_NOT_CUT_PFZ_AMPLIFICATION_RISK`).

| 5F. Trayectoria SRE Dual-Cgroup (`[EMPIRICAL_REAL_165H]`) | Pulses | `168h` `cur / anon / inact` (`h`) | `web` `cur / anon / inact` (`h`) | `vault` | `PID WEB` |
|---|---:|---|---|---:|---:|
| `112.44h` | 6,746 | `831.20/74.44/733.5` (`35`) | `104.50/94.72/9.22` (`n/a`) | `802M` | `242662` |
| `115.25h` | 6,915 | `830.36/74.18/733.1` (`47`) | `104.85/95.24/9.22` (`n/a`) | `821M` | `242662` |
| `129.53h` (`[MODEL_PROXY]`) | `-` | `sin dump cgroup` | `108.0->156.6` pico | `-` | `-` |
| `137.60h` | 8,261 | `819.34/75.79/720.0` (`244`) | `154.75/95.54/58.82` (`235`) | `995M` | `277809` |
| `166.04h` | 9,961 | `827.02/75.98/727.1` (`556`) | `110.59/98.86/11.32` (`235`) | `1229M` | `277809` |

- **Verificacion SRE Dual-Cgroup `165h` `[EMPIRICAL_REAL_165H]` + `[MODEL_PROXY]`**: **`web.service` = `PAGE_CACHE_RECLAIMABLE_SAFE`** (`action_required=False`, `PID 277809` intacto `137->165h`): reclaim empirico confirmado **`156.6` pico / `154.75` `@137h` -> `110.59 MiB`** cgroup (`VmRSS 111.60 MiB = 114.28 MB`), **`inactive_file 58.82 -> 11.32 MiB`** (`-47.51 MiB`), **`RssAnon == anon = 98.86 MiB` (`diff = 0 B`)**, `pgsteal/pgscan = 42,345/42,345` (**`100%`**), `events.high = 235` (sin cambios vs 137h), `PSI = 0` (`15.14 ms`), `swap = 0`, `oom = 0`. **`168h.service` = `HEALTHY_EMPIRICAL_RECLAIM_PROVEN`**: **`827.02/832 MiB`**, `anon 75.98 MiB`, `inactive_file 727.12 MiB`, `pgsteal/pgscan = 128,094/128,095` (`99.9992%`), `events.high = 556`, `swap = 0`, `oom = 0`, `PSI = 0` (`20.94 ms`), `ENG=204524/TG=204545` intactos.
- **Proyecciones `432h` (`rem = 265.96h`, `[MODEL_PROXY]`)**: `web anon` inc `115/112/137->165h` **`117.83-130.03 MiB << 160M High`**; `168h anon` inc **`77.77-85.37 MiB << 832M High`**; `vault_disk` `1.2G` (`1228.8 MiB`) -> **`3.12-3.34 GiB`** (`9.86-10.08 GiB` libres en `/`).

## 6. Hoja de Ruta al Corte Oficial `432 h` (`2027-01-11 01:01 CLT`, Bloque Normal `4-10 ene`) & CLI Verbatim

1. **Candado `NO-TOUCH` (`sniper-tokio-4`, `-1.96h` a `168h`, `-265.96h` a `432h`)**: Cero despliegues, cero reinicios de `168h.service`/`web.service`/`tg`, cero cambios de parametros (`K = 0`, `M_cum_live = 344`, `promotion_forbidden_lt_432h = True`).
2. **Bloque Normal Post-Feriado `4-10 ene` (Semana 2-3)**: La ventana laboral normal `4-10 ene` (sin sesgo de libro delgado festivo `24 dic - 3 ene`) es obligatoria para medir potencia real (`t_crit = 4.1806`), profundidad `L5` (`AAVE/OP < $5k`) y resolucion post-censura de `UNIUSDT Short`. Mantener monitoreo read-only (`336h` / 7 ene: `swap=0`, `oom=0`, `PSI=0`) y encolar **V4.4 Bloque A** (`POSIX_FADV_DONTNEED` + bootstrap cold-start en `web_observatory`) estrictamente post-`432h`.
3. **Criterios Ciegos Pre-Registrados `432h` (`2027-01-11 01:01 CLT`)**: (a) `DROP_M4_FULL`: `uptime >= 432h` + `C1 >= 80%` liqs `THIN5+PEPE` + `C2 >= 80%` slip E2 + `C3 < $0` drag `M4`; (b) `OPT1 + HWM_OpW` y `V2_NoCycle vs Ref_Pure`: `|t_NW6| >= 4.1806` concordante con `t_NW12`/`t_Andrews`, signo `H1/H2 + Ex-STRK + LOSO`, y `drift_e8 = 0`; (c) `M3/M5` (`L2A/L2B`, `ADA/XLM -> LTC/HBAR`, `PFZ`): `n_eff_liq >= 5`, replay dinamico de **`10 slots / 5 por lado`** para reemplazos `M3`, y `DO_NOT_CUT_PFZ` salvo `n_pfz >= 10`, `manski_pess > 0` y `p_placebo < 0.05`.

```bash
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --out-json data_local/audit_v431_165h/lab_v44_vault15_simple_165h_results.json --out-md data_local/audit_v431_165h/lab_v44_vault15_simple_165h_report_tmp.md --stage-label STAGE1_EXPLORATORY_165H
python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --baseline-v15-json data_local/audit_v431_165h/lab_v44_vault15_simple_165h_results.json --out-json data_local/audit_v431_165h/lab_v44_opt1_deep112_165h_results.json --out-md data_local/audit_v431_165h/lab_v44_opt1_deep112_165h_report_tmp.md --stage-label STAGE1_EXPLORATORY_165H --regime-split-pulse 5327
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --out-json data_local/audit_v431_165h/lab_v44_m3m5_defenses_165h_results.json --out-md data_local/audit_v431_165h/lab_v44_m3m5_defenses_165h_report_tmp.md --stage-label STAGE1_EXPLORATORY_165H --regime-split-pulse 5327 --sre-stat data_local/audit_v431_165h/sre_165h_memory_stat.txt
python -B scripts/research/audit_v431_165h_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --out-json data_local/audit_v431_165h/audit_v431_165h_results.json --out-md DOCS/AUDIT_V431_165H_FORENSIC_SYNTHESIS_REPORT.md
```
