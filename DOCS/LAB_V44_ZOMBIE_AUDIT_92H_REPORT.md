# VORTEX-ALFA-4.4 — Auditoria Forense de Zombies (`92.32h`) & Cierre Critico 1-a-1

> **STAGE1_EXPLORATORY_92H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True** | **`sniper-tokio-4 NO-TOUCH`** | **Corte `432h`**: `2027-01-11 01:01 CLT` (`-339.68h`) | `engine=v4.3.1` | `pulse=5,539` (`up=92.32h`) | `drift_e8=0` | `trunc=0` | `corrupt=0` | `arms=16`/`ports=64` | `tiers=Tier100,Tier200,Tier1000,Tier2000` | `schema=lab_v44_zombie_audit_92h_v1`

## 1. Veredicto Ejecutivo Frio (`STAGE1_EXPLORATORY_92H | K = 0`) & Chequeo SRE `92h`
- **Separacion Epistemica (6 etiquetas)**: `[EMPIRICAL_REAL_92H]` telemetria viva cerrada/abierta; `[EXACT_REACCOUNTING_E8]` contabilidad exacta `e8` y LS-01; `[KAPLAN_MEIER_SURVIVAL]` Kaplan-Meier & Aalen-Johansen CIF con censura a la derecha; `[COUNTERFACTUAL_E8]` simulacion `market_1m` 1-a-1 (`E0/E1/E2 L5`); `[MODEL_PROXY]` cotas `BC-01` slot-EV y proxies; `[INFERENCE]` veredictos, `placebo 500x`, `H1/H2`, `LOSO`.

| Eje Forense | Tag | Evidencia & Veredicto Frio |
|---|---|---|
| Integridad & LS-01 | `[EXACT_REACCOUNTING_E8]` | `drift_e8=0`, `trunc=0`, `corrupt=0`; LS-01 `321/321`; `open_snap_15m` uniq=`9,399` (unmatched=`0`); ev: fund=`5,263`, prune=`1,577`, bb=`80`, veto=`269,233` |
| Censo Unificado 92h | `[EMPIRICAL_REAL_92H]` | `raw_64`: `22,053` cl + `321` op = `22,374` (`1.4%` op), UniMTM=`-$1,583.80` (bias=`+$3,126.01`). `dedup_clean`: `1,168` (`16` op), UniMTM=`-$187.01` (`dedup_all=1,527`) |
| Supervivencia `>=1h`/`>=8h` | `[KAPLAN_MEIER_SURVIVAL]` | `raw_64`: `>=1h` LB=`76.2%`/KM92=`100.0%`/AJ92=`84.9%`; `>=8h` LB=`56.2%`/KM92=`100.0%`/AJ92=`78.1%`. `dedup_clean`: `>=1h` LB=`80.7%`/AJ92=`91.2%`; `>=8h` LB=`61.0%`/AJ92=`87.2%` |
| Cierre Critico 1-a-1 | `[COUNTERFACTUAL_E8]` | **`0/4 PASS -> REJECT_ALL_CRITICAL_1TO1_AT_92H`** (`pass=0/4`, `rej=4`, `vl_touched=$0.00`, `E0>=E1>=E2=True`) |
| Poder `M4`/`STRK` | `[INFERENCE]` | `bb=80`, `n_eff_tot=7`, `n_eff_liq=1` (Ex-STRK=`0`), `STRK share=100.0%`, `underpowered(<5)=True` — UNDERPOWERED_LIQ_WAVES_N_EFF_LT_5_NO_PARAM_PROMOTION |

- **Chequeo SRE `92h` (`memory.stat` & Disco) `[EMPIRICAL_REAL_92H]`**: UTC `2026-12-28 00:21:15 UTC` | pulses=`5,539` | `mem.current=743.8 MiB` (headroom `88.2 MiB`) / `high=832 MiB` / `max=1024 MiB` | `anon=72.2 MiB` (`9.7%`, headroom `759.8 MiB`) vs `inactive_file=651.0 MiB` (`87.5%`) | `swap=0 B` (`swap_zero=True`) | disco `vault=652M`, `used=6.1G`, `avail=13G` (`34.0%`) | **`LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED`**

## 2. Censo Unificado (`92h`), Curvas Kaplan-Meier / Aalen-Johansen y `%` que Sube a Verde
### 2.1 Censo Unificado (`raw_64` vs `dedup_clean`) `[EMPIRICAL_REAL_92H]` + `[EXACT_REACCOUNTING_E8]`
| V | Coh | Cl | Op | Tot | Op% | Grn | Frc | Liq | Cl$ | OpMTM$ | UniMTM$ | Bias$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R | all | 22,053 | 321 | 22,374 | 1.4% | 20,872 | 1,169 | 12 | +$1,542.21 | -$3,126.01 | -$1,583.80 | +$3,126.01 |
| R | >=1h | 2,286 | 276 | 2,562 | 10.8% | 1,952 | 322 | 12 | -$1,714.54 | -$3,083.86 | -$4,798.39 | +$3,083.86 |
| R | >=4h | 1,162 | 275 | 1,437 | 19.1% | 963 | 187 | 12 | -$1,603.97 | -$3,071.27 | -$4,675.24 | +$3,071.27 |
| R | >=8h | 674 | 252 | 926 | 27.2% | 520 | 142 | 12 | -$1,646.73 | -$2,953.37 | -$4,600.09 | +$2,953.37 |
| R | >=12h | 373 | 243 | 616 | 39.5% | 255 | 118 | 0 | -$731.79 | -$2,916.77 | -$3,648.56 | +$2,916.77 |
| R | >=24h | 141 | 223 | 364 | 61.3% | 80 | 61 | 0 | -$347.99 | -$2,674.74 | -$3,022.73 | +$2,674.74 |
| R | >=48h | 24 | 139 | 163 | 85.3% | 13 | 11 | 0 | -$180.50 | -$1,916.95 | -$2,097.46 | +$1,916.95 |
| D | all | 1,152 | 16 | 1,168 | 1.4% | 1,113 | 38 | 1 | +$28.88 | -$215.89 | -$187.01 | +$215.89 |
| D | >=1h | 106 | 13 | 119 | 10.9% | 96 | 9 | 1 | -$149.79 | -$207.37 | -$357.16 | +$207.37 |
| D | >=4h | 49 | 13 | 62 | 21.0% | 43 | 5 | 1 | -$123.73 | -$207.37 | -$331.11 | +$207.37 |
| D | >=8h | 30 | 11 | 41 | 26.8% | 25 | 4 | 1 | -$129.15 | -$191.62 | -$320.77 | +$191.62 |
| D | >=12h | 19 | 10 | 29 | 34.5% | 16 | 3 | 0 | -$33.25 | -$187.90 | -$221.15 | +$187.90 |
| D | >=24h | 6 | 9 | 15 | 60.0% | 4 | 2 | 0 | -$3.10 | -$185.82 | -$188.93 | +$185.82 |
| D | >=48h | 1 | 5 | 6 | 83.3% | 1 | 0 | 0 | +$0.72 | -$136.66 | -$135.94 | +$136.66 |

### 2.2 Duracion y Recuperacion a Verde por Universo y Lado (`>=1h` / `>=8h`) `[KAPLAN_MEIER_SURVIVAL]`
- **Duracion zombis (m/25/50/75/90/mx cerrados | m/50/90/mx abiertos | KM permanencia)**: `R>=1h`: cl `7.7/2.2/4.2/9.8/18.0/87.6h` | op `45.9/50.1/66.4/81.1h` | KM-red `p50=4.6h`, `p75=11.9h`, `RMST92=14.9h`; `R>=8h`: cl `18.2/9.9/13.0/19.1/36.4/87.6h` | op `49.7/50.1/66.4/81.1h` | KM-red `p50=18.1h`, `p75=74.3h`, `RMST92=34.6h`; `D>=1h`: cl `7.3/1.8/3.6/9.7/16.6/87.6h` | op `43.1/46.7/75.8/79.0h` | KM-red `p50=4.3h`, `p75=12.8h`, `RMST92=14.5h`.
- *Nota tecnica KM*: al caer `n_risk` en la cola derecha (`72-92h`), KM puede tender a `100%` con pocos cierres tardios y trata salidas forzadas/liqs como censura; por ello **Aalen-Johansen CIF (`92h`)** y **Lower-Bound (`green/total`)** son las cotas operativas obligatorias.
| V | Slice | Coh | Tot(Op) | Raw% | LB% | KM 12/24/48/72/92h | AJ92% | TTG 50/90h |
|---|---|---|---:|---:|---:|---|---:|---|
| R | M3_11 | >=1h | 625(71) | 84.1% | 74.6% | 76/82/85/85/85 | 76.2% | 4.0/11.4 |
| R | M3_11 | >=8h | 181(54) | 81.9% | 57.5% | 34/51/61/61/61 | 57.5% | 10.7/31.6 |
| R | M5_17 | >=1h | 804(95) | 83.2% | 73.4% | 66/74/81/81/100 | 84.4% | 4.6/14.8 |
| R | M5_17 | >=8h | 351(90) | 70.9% | 52.7% | 29/46/60/60/100 | 76.8% | 11.4/24.7 |
| R | U18_Full | >=1h | 1133(110) | 87.6% | 79.1% | 72/82/85/85/89 | 81.3% | 3.8/14.8 |
| R | U18_Full | >=8h | 394(108) | 80.8% | 58.6% | 28/54/62/62/71 | 64.8% | 13.3/32.1 |
| R | U18_ExS | >=1h | 1001(93) | 91.2% | 82.7% | 74/85/87/87/92 | 86.2% | 4.0/14.8 |
| R | U18_ExS | >=8h | 342(91) | 90.0% | 66.1% | 31/58/66/66/79 | 75.7% | 12.8/32.1 |
| R | ALL_Full | all | 22374(321) | 94.6% | 93.3% | 96/97/98/98/100 | 94.5% | 0.0/0.9 |
| R | ALL_Full | >=1h | 2562(276) | 85.4% | 76.2% | 71/80/84/84/100 | 84.9% | 4.0/14.8 |
| R | ALL_Full | >=8h | 926(252) | 77.2% | 56.2% | 29/51/61/61/100 | 78.1% | 11.9/32.1 |
| R | ALL_ExS | >=1h | 2430(259) | 86.8% | 77.5% | 72/81/85/85/100 | 85.4% | 4.1/14.8 |
| R | ALL_ExS | >=8h | 874(235) | 80.6% | 58.9% | 31/52/62/62/100 | 78.5% | 11.8/32.1 |
| R | Long | >=1h | 1043(276) | 80.3% | 59.1% | 56/67/67/67/67 | 61.0% | 3.3/17.3 |
| R | Long | >=8h | 504(252) | 82.1% | 41.1% | 24/43/43/44/44 | 42.9% | 11.4/18.2 |
| R | Short | >=1h | 1519(0) | 88.0% | 88.0% | 81/88/97/97/100 | 88.0% | 4.4/13.9 |
| R | Short | >=8h | 422(0) | 74.2% | 74.2% | 36/61/91/91/100 | 74.2% | 12.7/36.4 |
| D | M3_11 | >=1h | 45(4) | 97.6% | 88.9% | 74/88/91/91/91 | 90.6% | 3.7/15.1 |
| D | M3_11 | >=8h | 15(3) | 91.7% | 73.3% | 27/67/75/75/75 | 73.3% | 14.0/22.5 |
| D | M5_17 | >=1h | 68(8) | 95.0% | 83.8% | 67/82/88/88/100 | 95.4% | 4.1/19.9 |
| D | M5_17 | >=8h | 26(6) | 95.0% | 73.1% | 23/59/73/73/100 | 95.9% | 14.0/26.2 |
| D | U18_Full | >=1h | 100(10) | 91.1% | 82.0% | 74/87/88/88/88 | 83.9% | 3.4/13.3 |
| D | U18_Full | >=8h | 31(8) | 78.3% | 58.1% | 24/61/66/66/66 | 59.8% | 13.1/19.9 |
| D | U18_ExS | >=1h | 77(9) | 97.1% | 85.7% | 74/87/89/89/89 | 88.3% | 4.1/13.9 |
| D | U18_ExS | >=8h | 26(7) | 89.5% | 65.4% | 27/63/69/69/69 | 67.5% | 13.0/20.3 |
| D | ALL_Full | all | 1168(16) | 96.6% | 95.3% | 96/98/98/98/100 | 96.6% | 0.0/0.8 |
| D | ALL_Full | >=1h | 119(13) | 90.6% | 80.7% | 70/83/87/87/100 | 91.2% | 3.5/14.4 |
| D | ALL_Full | >=8h | 41(11) | 83.3% | 61.0% | 23/56/66/66/100 | 87.2% | 13.3/24.6 |
| D | ALL_ExS | >=1h | 96(12) | 95.2% | 83.3% | 70/83/87/87/100 | 95.5% | 4.2/18.0 |
| D | ALL_ExS | >=8h | 36(10) | 92.3% | 66.7% | 25/57/68/68/100 | 93.9% | 13.4/24.7 |
| D | Long | >=1h | 59(13) | 91.3% | 71.2% | 63/77/77/77/77 | 74.0% | 3.3/13.6 |
| D | Long | >=8h | 24(11) | 84.6% | 45.8% | 21/49/49/49/49 | 48.2% | 13.0/18.1 |
| D | Short | >=1h | 60(0) | 90.0% | 90.0% | 77/90/97/97/100 | 90.0% | 3.6/20.2 |
| D | Short | >=8h | 17(0) | 82.3% | 82.3% | 26/66/92/92/100 | 82.3% | 14.0/29.9 |

### 2.3 Ranking Completo 23/23 Simbolos (`raw_64` y `[dedup_clean]`) `[KAPLAN_MEIER_SURVIVAL]`
| Sym | Tot(Op)[d] | z1/z8[d] | Raw/LB%[d] | KM92/AJ92%[d] | TTG50/90 | Fund$ | UniMTM$[d] | Lq |
|---|---|---|---|---|---|---:|---|---:|
| SOLUSDT | 556(63)[17] | 168/110[4/2] | 95/84[100/94] | 87/84[94/94] | 0.0/4.1 | $2.04 | -$537.13[-$7.73] | 0 |
| LINKUSDT | 1436(0)[43] | 195/87[5/1] | 96/96[98/98] | 100/96[100/98] | 0.0/4.3 | $0.00 | +$193.82[+$8.45] | 0 |
| XLMUSDT | 340(21)[10] | 81/70[2/2] | 92/86[100/100] | 92/86[100/100] | 0.4/9.8 | $3.81 | -$163.70[+$4.26] | 0 |
| DOGEUSDT | 1282(33)[45] | 161/67[8/3] | 90/88[95/93] | 95/88[95/93] | 0.0/0.8 | $2.33 | -$194.25[-$6.02] | 0 |
| NEARUSDT | 1100(0)[26] | 173/64[3/0] | 98/98[100/100] | 100/98[100/100] | 0.2/4.6 | $5.23 | +$242.87[+$6.84] | 0 |
| OPUSDT | 383(14)[41] | 64/54[4/4] | 91/88[95/93] | 94/88[97/93] | 0.1/3.7 | $0.84 | -$41.86[-$8.17] | 0 |
| STRKUSDT | 1884(23)[256] | 132/52[23/5] | 94/93[97/96] | 97/94[98/97] | 0.0/0.3 | $2.17 | -$1,613.55[-$166.41] | 12 |
| DOTUSDT | 1543(18)[53] | 184/51[7/3] | 93/92[94/92] | 98/93[97/92] | 0.0/0.5 | $1.12 | -$171.52[-$48.06] | 0 |
| XRPUSDT | 1360(0)[38] | 122/45[2/1] | 98/98[97/97] | 100/98[100/97] | 0.0/0.5 | $3.06 | +$195.57[+$5.72] | 0 |
| AVAXUSDT | 1241(0)[28] | 207/42[5/2] | 98/98[100/100] | 100/98[100/100] | 0.1/1.8 | $1.64 | +$149.62[+$4.11] | 0 |
| ENAUSDT | 1217(2)[77] | 85/41[4/2] | 93/93[99/99] | 100/93[100/99] | 0.0/0.6 | $0.25 | +$137.70[+$11.65] | 0 |
| EDENUSDT | 1733(7)[117] | 138/39[8/2] | 95/95[97/97] | 100/95[100/97] | 0.1/0.7 | $6.55 | +$232.42[+$21.54] | 0 |
| APTUSDT | 261(20)[16] | 89/39[5/2] | 88/81[93/88] | 86/81[92/88] | 0.1/3.5 | $1.13 | -$154.66[-$0.79] | 0 |
| INJUSDT | 280(13)[32] | 49/33[5/2] | 86/82[90/88] | 100/87[100/91] | 0.2/0.7 | $0.36 | -$56.44[+$4.27] | 0 |
| PENDLEUSDT | 452(14)[33] | 62/29[3/0] | 95/92[94/94] | 96/92[100/94] | 0.0/1.2 | $2.66 | -$278.91[+$2.20] | 0 |
| ALGOUSDT | 1160(19)[97] | 109/27[9/4] | 91/89[98/95] | 96/89[96/95] | 0.0/0.4 | $2.36 | -$204.52[-$19.64] | 0 |
| 1000PEPEUSDT | 467(24)[35] | 70/24[4/2] | 94/89[94/89] | 94/90[95/91] | 0.0/1.3 | $1.20 | -$101.47[-$17.90] | 0 |
| LTCUSDT | 401(0)[20] | 31/20[1/1] | 95/95[100/100] | 100/95[100/100] | 0.0/0.3 | $0.00 | +$23.03[+$3.08] | 0 |
| HBARUSDT | 436(0)[33] | 40/14[4/1] | 99/99[97/97] | 100/99[100/97] | 0.1/0.5 | $0.23 | +$73.86[+$5.37] | 0 |
| AAVEUSDT | 1729(30)[65] | 85/10[4/1] | 94/93[92/91] | 100/94[100/92] | 0.0/0.4 | $0.10 | +$232.51[+$7.57] | 0 |
| UNIUSDT | 2083(5)[52] | 198/8[5/1] | 97/97[98/98] | 100/97[100/98] | 0.0/0.9 | $3.96 | +$390.84[+$11.23] | 0 |
| SUIUSDT | 843(15)[29] | 95/0[3/0] | 96/94[96/93] | 98/94[96/93] | 0.1/0.7 | $0.71 | +$19.68[-$10.55] | 0 |
| ADAUSDT | 187(0)[5] | 24/0[1/0] | 84/84[80/80] | 100/84[100/80] | 0.2/3.4 | $0.51 | +$42.29[+$1.96] | 0 |

## 3. `Time-to-Green` por Cohorte de Edad y `MAE` + Compendio 360° (`BZ-01`, `BZ-02`, `TID-02`, `BC-01`, `BV-07-OI`, `SCAR-LOCK`)
### 3.1 Supervivencia Condicional por Edad Alcanzada (`raw_64` vs `dedup_clean`) `[KAPLAN_MEIER_SURVIVAL]`
| V | Edad | n(Cl/Op) | Raw/LB% | KM +12/+24/+48 | AJ+48/92 | TTG m/25/50/75/90/mx | Rem50/90 |
|---|---|---|---:|---|---|---|---|
| R | >=1h | 2562(2286/276) | 85.4/76.2 | 72/81/84 | 76.7/84.9 | 6.9/2.3/4.0/9.0/14.8/87.6 | 3.0/13.8 |
| R | >=4h | 1437(1162/275) | 82.9/67.0 | 59/68/73 | 67.8/82.5 | 11.6/5.5/9.0/12.7/18.8/87.6 | 5.0/14.8 |
| R | >=8h | 926(674/252) | 77.2/56.2 | 49/54/61 | 56.2/78.1 | 16.6/9.9/11.9/18.1/32.1/87.6 | 3.9/24.1 |
| R | >=12h | 616(373/243) | 68.4/41.4 | 30/37/45 | 40.7/73.3 | 23.4/14.8/18.1/28.2/36.4/87.6 | 6.1/24.4 |
| R | >=24h | 364(141/223) | 56.7/22.0 | 10/20/21 | 19.1/72.1 | 39.3/31.6/36.4/36.4/74.3/87.6 | 12.4/50.3 |
| R | >=48h | 163(24/139) | 54.2/8.0 | 1/1/100 | 79.2/79.2 | 75.2/74.3/74.3/74.3/85.8/87.6 | 26.3/37.8 |
| D | >=1h | 119(106/13) | 90.6/80.7 | 72/86/87 | 81.7/91.2 | 7.0/1.8/3.5/9.1/14.4/87.6 | 2.5/13.4 |
| D | >=4h | 62(49/13) | 87.8/69.3 | 59/74/76 | 71.4/89.6 | 13.1/6.5/10.1/13.9/23.1/87.6 | 6.1/19.1 |
| D | >=8h | 41(30/11) | 83.3/61.0 | 50/63/66 | 60.8/87.2 | 18.4/11.4/13.3/18.8/24.6/87.6 | 5.3/16.6 |
| D | >=12h | 29(19/10) | 84.2/55.2 | 43/56/56 | 53.0/89.2 | 22.7/13.6/18.1/23.5/28.4/87.6 | 6.1/16.4 |
| D | >=24h | 15(6/9) | 66.7/26.7 | 23/23/23 | 20.0/86.7 | 42.2/24.7/28.4/46.0/71.0/87.6 | 4.4/47.0 |
| D | >=48h | 6(1/5) | 100.0/16.7 | 0/0/100 | 100.0/100.0 | 87.6/87.6/87.6/87.6/87.6/87.6 | 39.6/39.6 |

### 3.2 Recuperacion y `Time-to-Green` por Buckets de `MAE` (`raw_64` vs `dedup_clean`) `[KAPLAN_MEIER_SURVIVAL]`
| V | MAE | n(Cl/Op) | Raw/LB% | KM 24/48/92h | AJ92% | TTG 50/90h | UniMTM$ | Lq |
|---|---|---|---|---|---:|---|---:|---:|
| R | <100bp | 19575(19566/9) | 96.5/96.5 | 100/100/100 | 96.5% | 0.0/0.4 | +$3,317.41 | 0 |
| R | 100-200bp | 1467(1431/36) | 83.2/81.1 | 100/100/100 | 83.4% | 2.3/7.4 | +$141.47 | 0 |
| R | 200-400bp | 808(779/29) | 83.1/80.1 | 89/100/100 | 83.2% | 7.8/18.1 | -$304.06 | 0 |
| R | 400-600bp | 318(157/161) | 80.2/39.6 | 37/43/43 | 40.7% | 11.9/24.5 | -$1,526.80 | 0 |
| R | 600-900bp | 112(72/40) | 31.9/20.5 | 0/15/100 | 48.9% | 74.3/77.7 | -$708.24 | 0 |
| R | >=900bp | 94(48/46) | 2.1/1.1 | 0/0/2 | 1.2% | 55.6/55.6 | -$2,503.59 | 12 |
| D | <100bp | 1021(1019/2) | 98.3/98.1 | 100/100/100 | 98.3% | 0.0/0.4 | +$175.75 | 0 |
| D | 100-200bp | 80(79/1) | 84.8/83.8 | 100/100/100 | 85.0% | 1.1/7.1 | +$6.45 | 0 |
| D | 200-400bp | 35(33/2) | 90.9/85.7 | 96/100/100 | 91.4% | 4.2/15.1 | -$11.19 | 0 |
| D | 400-600bp | 18(13/5) | 92.3/66.7 | 62/70/70 | 68.8% | 11.0/22.0 | -$43.74 | 0 |
| D | 600-900bp | 5(3/2) | 66.7/40.0 | 0/33/100 | 75.0% | 59.9/82.1 | -$24.00 | 0 |
| D | >=900bp | 9(5/4) | 0.0/0.0 | 0/0/0 | 0.0% | -/- | -$290.29 | 1 |

### 3.3 Compendio 360° de Sensores & Reconciliacion `SCAR-LOCK`
- **`BZ-01` Trayectorias `[EMPIRICAL_REAL_92H]`**: `>=1h`: Grn(tMAE=5623s, >200=10.0bp, >MAE=13.0bp) vs NoGrn(>MAE=-63.0bp); `>=8h`: Grn(tMAE=17103s, >200=6.0bp, >MAE=6.0bp) vs NoGrn(>MAE=-134.5bp); `>=24h`: Grn(tMAE=54322s, >200=5.0bp, >MAE=5.0bp) vs NoGrn(>MAE=-39.0bp).
- **`BZ-02` Breakeven Decay (`>=8h`) `[EMPIRICAL_REAL_92H]`**: cl=`674`, op=`252` | `best_bbo>8h` cl p50/p90/mx=`2.0/8.0/19.0bp` vs op=`-/-/-bp` | near-miss=`2,022` (`458` pos, `49.5%`, mx=`37`) | BE act=`883` (`480` grn, `252` op atrapadas = `28.5%`).
- **`TID-02` Funding Bleed `[EXACT_REACCOUNTING_E8]`**: net=`-$1.15`, gross bleed=`$42.26` (`>=8h`: `$25.16`=`59.5%`; `>=24h`: `$12.47`=`29.5%`). Bandas: <1h:$11.13(26%), 1-4h:$4.21(10%), 4-8h:$1.76(4%), 8-12h:$7.23(17%), 12-24h:$5.47(13%), 24-48h:$2.81(7%), >=48h:$9.65(23%). Top-6: EDENUSDT:$6.55(8h:$1.87), NEARUSDT:$5.23(8h:$3.47), UNIUSDT:$3.96(8h:$0.14), XLMUSDT:$3.81(8h:$3.77), XRPUSDT:$3.06(8h:$1.33), PENDLEUSDT:$2.66(8h:$2.63).
- **`BC-01` Slot Vetoes `[EMPIRICAL_REAL_92H]` + `[MODEL_PROXY]`**: stream=`269,233` (`slot=62,246`, `side=206,987`), atrib. cerradas=`47,174,438` (<1h:18.3%(8,653,793), >=1h:81.7%(38,520,645), >=8h:59.0%(27,820,978), >=24h:16.2%(7,662,866)). Cota `[MODEL_PROXY]` (`>=8h` est=`150,903`): 1%=`$268.43`, 5%=`$1,342.16`, EV/veto=`$0.0018`.
- **`flight_blackbox_60s` + `BV-07-OI` `[EMPIRICAL_REAL_92H]`**: `bb=80`, `pos_uniq=68`, `liqs=12`, `n_eff_waves=7`, `underpowered(<5)=True`.
| Wave | Sym | Side | Pos | Lq | L2A | Surv | MedSig60s | Med dOI60m |
|---|---|---|---:|---:|---:|---:|---:|---:|
| W01_STRKUSDT_Short | STRKUSDT | Short | 12 | 12 | 0 | 0 | 92.1 | +0.76% |
| W02_STRKUSDT_Long | STRKUSDT | Long | 21 | 0 | 5 | 16 | 200.2 | -0.59% |
| W03_STRKUSDT_Short | STRKUSDT | Short | 8 | 0 | 8 | 0 | 50.9 | +0.25% |
| W04_EDENUSDT_Long | EDENUSDT | Long | 3 | 0 | 0 | 3 | 41.7 | +0.80% |
| W05_ALGOUSDT_Long | ALGOUSDT | Long | 10 | 0 | 1 | 9 | 13.8 | -0.73% |
| W06_STRKUSDT_Long | STRKUSDT | Long | 3 | 0 | 1 | 2 | 83.0 | -1.37% |
| W07_DOTUSDT_Long | DOTUSDT | Long | 11 | 0 | 0 | 11 | 13.6 | -0.04% |

| SCAR-LOCK | Evidencia `92h` | Estado |
|---|---|---|
| `F-08` L2B Chronic | ev=`22` (Ex-STRK=`22`), cost=`$67.19`, net=`-$66.73` | `CONFIRMED_SCAR_LOCK_F08_BLIND_L2B_HURTS` |
| `F-12/F-15` BZ-02 BE | act=`883`, trapped=`252` (`28.5%`), near-miss=`49.5%`, opBBO p50/mx=`-/-bp` | `CONFIRMED_SCAR_LOCK_F12_F15` |
| `F-18/R5_ABC` Fondo 1.5 | `>=8h` cl=`674`/op=`252`, opMTM=`-$2,953.37`, KM92=`100.0%`, AJ92=`78.1%`, frc=`142` | `CONFIRMED_PRIOR_SCAR_LOCK_F18_CENSORING_ACTIVE` |
| `H-19` L2A Blind | ev=`34` (STRK=`28`, ExS=`6`), cost=`$834.82`, net=`-$836.73`, waves=`7` | `CONFIRMED_H19_BLIND_L2A_UNDERPOWERED_LIQ_LT_5` |

## 4. Evaluacion Fria de Cierres 1-a-1 SOLO Casos Criticos (`CRIT_1..CRIT_4` vs `HOLD`/`L2A`/`L2B`/`Placebo 500x`)
- **`CRIT_1`** (`vars=2`): age>=48h & mae>=600bp & (best_after_mae<-200bp / upnl<=-400bp).
- **`CRIT_2`** (`vars=2`): dist_liq<=12% & (sigma_60s>=80bp / adverse_dOI_60m>=1%).
- **`CRIT_3`** (`vars=2`): 1500<=fill_bps<=4000 & age>=8h & active_BC01_saturation.
- **`CRIT_4`** (`vars=2`): age>=24h & cum_fund>=16bp*notional & upnl<-200bp.
- **Baseline `HOLD_TO_NATURAL_EXIT`**: eval=`12,446` (`grn=11,663`, `liq=8`, `op=197`), `net=-$514.46` (`delta_e2=$0.00`).

### 4.1 Tabla Maestra `budget_opw` (`vl_touched=$0.00`) + Sensibilidades + Benchmarks `[COUNTERFACTUAL_E8]` + `[INFERENCE]`
| Regla | n | Lq | FC% | dE0 | dE1 | dE2(L5) | SlEV | Net+S | Inq | ExS dE2 | ExT dE2 | H1/H2 | LOSO(min) | p_pl | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---|---:|---|
| CRIT_1 | 57 | 0 | 12.3% | +$47.29 | +$42.63 | +$25.64 | +$90.52 | +$116.16 | OK | +$50.29 | +$32.74 | +$0.0/+$25.6(N) | ALGOUSDT(-$29.2)+ | 0.972 | REJECT_FAILS_E2_GATE |
| CRIT_1_36h | 73 | 0 | 20.6% | - | +$51.23 | +$33.69 | - | +$194.22 | OK | - | - | - | - | - | SENS_INEQ_OK |
| CRIT_2 | 44 | 8 | 15.9% | +$250.93 | +$245.63 | +$227.40 | +$85.69 | +$313.10 | OK | -$6.10 | -$0.20 | +$295.7/-$68.3(N) | STRKUSDT(-$6.1)- | 0.002 | REJECT_FAILS_E2_GATE |
| CRIT_2_10% | 39 | 8 | 17.9% | - | +$123.22 | +$115.43 | - | +$184.21 | OK | - | - | - | - | - | SENS_INEQ_OK |
| CRIT_3 | 24 | 0 | 33.3% | +$39.87 | +$38.67 | +$38.65 | +$91.50 | +$130.15 | OK | +$38.65 | +$4.57 | +$29.3/+$9.4(Y) | ALGOUSDT(+$2.7)+ | 0.074 | REJECT_FAILS_E2_GATE |
| CRIT_4 | 0 | 0 | 0.0% | +$0.00 | +$0.00 | +$0.00 | +$0.00 | +$0.00 | NO | +$0.00 | +$0.00 | +$0.0/+$0.0(N) | - | 1.000 | REJECT_FAILS_E2_GATE |
| HOLD_NAT | 0 | 0 | - | - | - | +$0.00 | - | - | - | - | - | - | - | - | BASELINE_HOLD |
| BLIND_L2A | 17 | 4 | 35.3% | +$3.67 | +$1.10 | -$5.11 | - | - | - | -$0.88 | - | - | - | - | BENCH_L2A |
| BLIND_L2B | 22 | 0 | 45.5% | -$8.69 | -$10.21 | -$10.21 | - | - | - | -$10.21 | - | - | - | - | BENCH_L2B |

### 4.2 Desigualdad Economica (`LossAv + SlotEV > TkrL5 + ForgRec`), `budget_reserve_1to1` & 4 Tiers Reales
| Regla | LossAv | SlotEV | TkrL5 | ForgRec | Inq | ResEx/Sk | ResSp$ | Res dE1/dE2 | ResNet+S | ResInq | VL_t |
|---|---:|---:|---:|---:|---|---|---:|---|---:|---|---:|
| CRIT_1 | $158.94 | $90.52 | $21.65 | $111.65 | OK | 22/35 | $79.19 | +$33.99/+$33.88 | +$77.11 | OK | $0.00 |
| CRIT_2 | $461.76 | $85.69 | $23.53 | $210.83 | OK | 6/38 | $25.87 | -$8.56/-$8.77 | -$5.07 | NO | $0.00 |
| CRIT_3 | $51.67 | $91.50 | $1.22 | $11.80 | OK | 24/0 | $41.21 | +$38.67/+$38.65 | +$130.15 | OK | $0.00 |
| CRIT_4 | $0.00 | $0.00 | $0.00 | $0.00 | NO | 0/0 | $0.00 | +$0.00/+$0.00 | +$0.00 | NO | $0.00 |

| Regla | Tier100 (n/dE2) | Tier200 (n/dE2) | Tier1000 (n/dE2) | Tier2000 (n/dE2) | Placebo 500x (pool/mean/pE1/pE2/beat) |
|---|---|---|---|---|---|
| CRIT_1 | 16/+$4.15 | 15/+$10.60 | 14/+$20.54 | 12/-$9.65 | pool=107, mu=+$106.43, p1/2=0.952/0.972, NO |
| CRIT_2 | 10/+$10.68 | 11/+$22.94 | 13/+$66.11 | 10/+$127.67 | pool=8947, mu=-$35.13, p1/2=0.002/0.002, OK |
| CRIT_3 | 8/+$0.25 | 2/+$0.40 | 3/+$2.34 | 11/+$35.65 | pool=522, mu=-$16.87, p1/2=0.074/0.074, NO |
| CRIT_4 | 0/+$0.00 | 0/+$0.00 | 0/+$0.00 | 0/+$0.00 | pool=221, mu=+$0.00, p1/2=1.000/1.000, NO |

- **Veredicto Frio Anti-Complacencia `[INFERENCE]`**: **`0/4 PASS -> REJECT_ALL_CRITICAL_1TO1_AT_92H`** (`rules_passed=0/4`, `rules_rejected=4`, `vl_touched_total=$0.00`, `all_e0_ge_e1_ge_e2=True`). Olas de liquidacion `92h`: `n_eff_liq=1` (Ex-STRK=`0`, STRK=`100.0%`, `underpowered(<5)=True`) — UNDERPOWERED_LIQ_WAVES_N_EFF_LT_5_NO_PARAM_PROMOTION. **Prohibido inventar una 5ta regla post-hoc** (`K = 0`, anti-data-snooping lock).

## 5. Conclusion Practica para `VORTEX-ALFA-4.4` (`Ref_Pure + Opcion 1`) & CLI Verbatim (`92h` / `168h` / `432h`)
- **Operacion Zombies en `Ref_Pure + Opcion 1` `[INFERENCE]`**: En `92h`, los zombies `>=8h` exhiben `AJ CIF 92h=78.1%` (`LB=56.2%`, `dedup_clean AJ92=87.2%`, `TTG p50=11.9h`). **Mantener `HOLD` natural sin podas 1-a-1 ni `L2A`/`L2B`** (`rules_passed=0`, `overall_verdict=0/4 PASS -> REJECT_ALL_CRITICAL_1TO1_AT_92H`); `VL` permanece estrictamente inviolado (`vl_touched=$0.00`).
- **Freeze & Salud SRE `[EMPIRICAL_REAL_92H]` + `[INFERENCE]`**: **`sniper-tokio-4 NO-TOUCH`** y **`promotion_forbidden_lt_432h = True`** hasta `2027-01-11 01:01 CLT` (`432h`). Memoria del host limpia (`sre_verdict=LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED`, `anon=72.2 MiB`, `swap_zero=True`): continuar recoleccion pasiva hasta `168h` y corte oficial `432h`.

### CLI Verbatim (`92h`, `168h`, `432h`) — `vault=data_local/audit_v431_92h/vault_v4_168h` | `json=data_local/audit_v431_92h/lab_v44_zombie_audit_92h_results.json` | `md=DOCS/LAB_V44_ZOMBIE_AUDIT_92H_REPORT.md`

```powershell
python -B scripts/research/lab_v44_zombie_audit_92h_runner.py --vault-dir data_local/audit_v431_92h/vault_v4_168h --out-json data_local/audit_v431_92h/lab_v44_zombie_audit_92h_results.json --out-md DOCS/LAB_V44_ZOMBIE_AUDIT_92H_REPORT.md --stage-label STAGE1_EXPLORATORY_92H
python -B scripts/research/lab_v44_zombie_audit_92h_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_zombie_audit_168h_results.json --out-md DOCS/LAB_V44_ZOMBIE_AUDIT_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H
python -B scripts/research/lab_v44_zombie_audit_92h_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --out-json data_local/audit_v431_432h/lab_v44_zombie_audit_432h_results.json --out-md DOCS/LAB_V44_ZOMBIE_AUDIT_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H
```
