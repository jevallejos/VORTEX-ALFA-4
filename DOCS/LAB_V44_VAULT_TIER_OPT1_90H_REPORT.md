# VORTEX-ALFA-4.4 — Lab Option 1 (`1/7·1/5·1/4`) + `HWM_MTM` + `HybVolCap` (`90.02h`)

> **STAGE1_EXPLORATORY_90H | K = 0 | M_cum_live = 344 | t_crit = 4.1806 | promotion_forbidden_lt_432h = True** | **`sniper-tokio-4 NO-TOUCH`** | **Corte `432h`**: `2027-01-11 01:01 CLT` (`-341.98h`) | `engine=v4.3.1` | `pulse=5,401` (`up=90.02h`, `wall=90.00h`) | `drift_e8=0` | `trunc=0` | `corrupt=0` | `tiers(4)=Tier100,Tier200,Tier1000,Tier2000` (`Tier100=1/7, Tier200=1/7, Tier1000=1/4, Tier2000=1/4`) | `schema=lab_v44_vault_tier_opt1_v1`

## 1. Veredicto `STAGE1_EXPLORATORY_90H | K = 0`, Paridad `d7676cf` & Ley de Conservacion (`E_MTM = OpW + VL + uPnL`)
- **Etiquetas (6)**: `[EMPIRICAL_REAL_90H]` telemetria viva; `[EXACT_REACCOUNTING_E8]` recontabilidad exacta `e8`; `[COUNTERFACTUAL_E8]` reversion `market_1m` (`CycleFlushV2`/`L2B`/`L2A`); `[COUNTERFACTUAL_VOLCAP_FILTER]` supresion 1er orden `sigma_60s_bps>120` (NO L2 FIFO); `[MODEL_PROXY]` cota `clip=21/64*OpW` sin fills sinteticos; `[INFERENCE]` `t_NW6` vs `t_crit`, `H1/H2`, `LOSO`.
- **Conservacion & Descarte `RAW` `[EXACT_REACCOUNTING_E8]`**: `1/5 -> 1/7..1/4` y `HWM_OpW -> HWM_MTM` conservan `E_MTM` identicamente (`delta_e_mtm_e8==0`, `drift_e8=0`, `all_conservation_exact_zero=True`), solo redistribuyen `OpW <-> VL`. `V15_RAW`/`OPT1_RAW` **descartadas** (falsadas en `H-23`; `raw_rules_discarded=V15_RAW,OPT1_RAW`).
- **Paridad `d7676cf` & Invariantes `[EXACT_REACCOUNTING_E8]`**: vs `vault15_simple`: `found=True`, `ports=24`, `pairs=60`, `max_abs_diff_e8=0`, `exact_zero=True` | `Manual 1:1=12/12` | `V2 zero-cycle=9/12` | `decap<W0(OpW/MTM)=0/0`, `MTM_decap<MTM=0` vs `OpW_dep<MTM=4,344`.
- **Gate `sniper-tokio-4` `[INFERENCE]`**: `any_pass=False`, `max|t_NW6|=1.3918` (`V2_NOCYCLE_vs_HYB_NOL2/M4/All/Ex-THIN`) vs `t_crit=4.1806`, `runtime_meets_432h_gate=False`.

| Eje | Tag | Veredicto Frio & Evidencia |
|---|---|---|
| Invariantes & `d7676cf` | `[EXACT_REACCOUNTING_E8]` | `all_invariants_pass=True`, `parity_d7676cf_exact_zero=True`, `all_drift_zero=True`, `MTM_decap<MTM=0` |
| `conservation_law` | `[EXACT_REACCOUNTING_E8]` | EXACT_ZERO_DRIFT=True; global_drift=0 E8; parity_baseline=True (max_diff=0 E8). |
| `opt1_vs_flat` | `[EXACT_REACCOUNTING_E8]` | RefPure OPT1_STATIC vs FLAT: Small dVL=-4.80 dOpW=+4.80 dTPS=-120.94; Large dVL=+12.81 dProxy=+0.63; V2NoCycle All dVL=+10.97 (dMTM=0 exact). |
| `hwm_mtm_vs_hwm_opw` | `[EXACT_REACCOUNTING_E8]` | RefPure MTM vs OpW: dVL=-56.78, mtm_skips=374 ($62.50), opw_below_mtm=359, mtm_decap=0; V2NoCycle: mtm_skips=267, opw_below_mtm=252. |
| `static_vs_dynamic` | `[EXACT_REACCOUNTING_E8]` | Band crossings across all bases/locks=30; RefPure HWM_OPW dVL=+1.68; V2NoCycle HWM_OPW dVL=+0.76. |
| `hyb_base_volcap_vs_v2_ref` | `[COUNTERFACTUAL_VOLCAP_FILTER]` | Empirical VolCap vetoes M3=0/M5=0/M4=370, Ref blocked=7; HYB_NOL2-REF_PURE=-3.41 (t=-0.60); V2-HYB=-26.52 (t=-0.17); V2-REF=-29.93 (t=-0.19). |
| `pre_432h_recommendation` | `[INFERENCE]` | EXPLORATORY_NO_PROMOTION_UNTIL_432H (2027-01-11 01:01 CLT, host=sniper-tokio-4, k=0, M_cum=344, t_crit=4.1806, uptime=90.02h): keep OPT1_STATIC + HWM_MTM & HYB_VOLCAP candidates in blind OOS watchlist until >=432h. |

## 2. Duelo Opcion 1 (`1/7` Small · `1/4` Large, Estatica y Dinamica) vs `1/5` Plano vs Baselines Vivos
- **Claves**: `Ref_Act`/`V2_Act` `[EMPIRICAL_REAL_90H]`; `RefP`=`REF_PURE`, `V2NC`=`V2_NOCYCLE` `[COUNTERFACTUAL_E8]`; `Flat`=`FLAT_V15_HWM_OPW`, `O1S`=`OPT1_STATIC_HWM_OPW`, `O1D`=`OPT1_DYNAMIC_HWM_OPW` (`<$500:1/7`, `$500-$1k:1/5`, `>=$1k:1/4`), `O1SM`=`OPT1_STATIC_HWM_MTM`; `E+Prx` `[MODEL_PROXY]`; `TPs_b`=`tps_to_rebuild_1_liq_buffer`.

### 2.1 Matriz `M3`, `M5`, `M4`, `Small`, `Large`, `ALL`
| Grp | Var | E_MTM | E+Prx | OpW | VL | VL_surv | minOpW% | minEff% | Skip(n/$) | TPs_b |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | Ref_Act | -$202.81 | -$202.81 | $10,040.53 | $73.38 | $0.00 | 94.9% | 89.4% | 0/$0.00 | 4373.4 |
| ALL | RefP_Flat | -$153.58 | -$163.32 | $10,225.65 | $105.80 | $36.08 | 95.5% | 88.9% | 120/$30.27 | 4856.0 |
| ALL | RefP_O1S | -$153.58 | -$162.94 | $10,217.64 | $113.81 | $36.78 | 95.4% | 88.7% | 130/$39.83 | 5080.1 |
| ALL | RefP_O1D | -$153.58 | -$162.77 | $10,215.96 | $115.48 | $38.46 | 95.4% | 88.7% | 119/$35.96 | 5054.0 |
| ALL | RefP_O1SM | -$153.58 | -$165.68 | $10,274.42 | $57.03 | $7.07 | 95.8% | 89.2% | 489/$96.61 | 5080.1 |
| ALL | V2_Act | -$203.97 | -$203.97 | $10,221.48 | $33.74 | $0.00 | 95.8% | 90.8% | 0/$0.00 | 3746.7 |
| ALL | V2NC_Flat | -$183.51 | -$181.24 | $10,179.62 | $96.06 | $24.83 | 95.3% | 89.9% | 151/$26.05 | 4423.7 |
| ALL | V2NC_O1S | -$183.51 | -$180.91 | $10,168.65 | $107.03 | $26.36 | 95.1% | 90.2% | 156/$37.34 | 4649.9 |
| ALL | V2NC_O1D | -$183.51 | -$180.84 | $10,167.89 | $107.79 | $27.12 | 95.1% | 90.2% | 145/$36.45 | 4624.8 |
| ALL | V2NC_O1SM | -$183.51 | -$183.10 | $10,222.96 | $52.72 | $6.60 | 95.6% | 90.7% | 408/$91.64 | 4649.9 |
| Small | Ref_Act | +$1.31 | +$1.31 | $929.79 | $12.32 | $0.00 | 98.5% | 95.5% | 0/$0.00 | 1682.4 |
| Small | RefP_Flat | -$2.61 | -$4.41 | $953.51 | $16.08 | $9.04 | 96.9% | 92.1% | 39/$1.89 | 1814.1 |
| Small | RefP_O1S | -$2.61 | -$4.66 | $958.31 | $11.28 | $6.15 | 97.3% | 92.3% | 25/$1.13 | 1693.2 |
| Small | RefP_O1D | -$2.61 | -$4.66 | $958.31 | $11.28 | $6.15 | 97.3% | 92.3% | 25/$1.13 | 1693.2 |
| Small | RefP_O1SM | -$2.61 | -$5.07 | $965.68 | $3.90 | $0.92 | 97.8% | 92.9% | 212/$8.50 | 1693.2 |
| Small | V2_Act | -$20.58 | -$20.58 | $937.41 | $2.84 | $0.00 | 96.4% | 90.8% | 0/$0.00 | 1592.1 |
| Small | V2NC_Flat | -$18.52 | -$18.27 | $932.29 | $10.02 | $3.08 | 95.8% | 89.9% | 66/$2.35 | 1899.0 |
| Small | V2NC_O1S | -$18.52 | -$18.41 | $935.34 | $6.98 | $1.96 | 96.0% | 90.3% | 46/$1.73 | 1772.4 |
| Small | V2NC_O1D | -$18.52 | -$18.41 | $935.34 | $6.98 | $1.96 | 96.0% | 90.3% | 46/$1.73 | 1772.4 |
| Small | V2NC_O1SM | -$18.52 | -$18.57 | $938.99 | $3.32 | $0.44 | 96.3% | 90.7% | 141/$5.39 | 1772.4 |
| Large | Ref_Act | -$204.13 | -$204.13 | $9,110.74 | $61.06 | $0.00 | 94.9% | 89.4% | 0/$0.00 | 1994.3 |
| Large | RefP_Flat | -$150.97 | -$158.91 | $9,272.15 | $89.72 | $27.04 | 95.5% | 88.9% | 81/$28.38 | 2229.1 |
| Large | RefP_O1S | -$150.97 | -$158.28 | $9,259.33 | $102.53 | $30.63 | 95.4% | 88.7% | 105/$38.71 | 2377.7 |
| Large | RefP_O1D | -$150.97 | -$158.10 | $9,257.66 | $104.21 | $32.31 | 95.4% | 88.7% | 94/$34.84 | 2363.3 |
| Large | RefP_O1SM | -$150.97 | -$160.61 | $9,308.74 | $53.13 | $6.15 | 95.8% | 89.2% | 277/$88.11 | 2377.7 |
| Large | V2_Act | -$183.39 | -$183.39 | $9,284.06 | $30.90 | $0.00 | 95.8% | 91.0% | 0/$0.00 | 1944.7 |
| Large | V2NC_Flat | -$164.99 | -$162.97 | $9,247.33 | $86.04 | $21.75 | 95.3% | 90.4% | 85/$23.69 | 2294.0 |
| Large | V2NC_O1S | -$164.99 | -$162.50 | $9,233.32 | $100.05 | $24.40 | 95.1% | 90.2% | 110/$35.61 | 2446.9 |
| Large | V2NC_O1D | -$164.99 | -$162.43 | $9,232.56 | $100.81 | $25.16 | 95.1% | 90.2% | 99/$34.73 | 2432.0 |
| Large | V2NC_O1SM | -$164.99 | -$164.53 | $9,283.96 | $49.40 | $6.15 | 95.6% | 90.7% | 267/$86.25 | 2446.9 |
| M3 | Ref_Act | +$38.48 | +$38.48 | $3,401.09 | $33.58 | $0.00 | 100.0% | 98.0% | 0/$0.00 | 1534.8 |
| M3 | RefP_Flat | +$44.70 | +$43.69 | $3,417.61 | $31.43 | $0.00 | 100.0% | 97.6% | 0/$0.00 | 1491.9 |
| M3 | RefP_O1S | +$44.70 | +$43.72 | $3,415.49 | $33.56 | $0.00 | 100.0% | 97.4% | 0/$0.00 | 1565.8 |
| M3 | RefP_O1D | +$44.70 | +$43.72 | $3,415.49 | $33.56 | $0.00 | 100.0% | 97.4% | 0/$0.00 | 1565.8 |
| M3 | RefP_O1SM | +$44.70 | +$43.71 | $3,422.25 | $26.80 | $0.00 | 100.0% | 97.7% | 41/$6.75 | 1565.8 |
| M3 | V2_Act | +$17.18 | +$17.18 | $3,401.17 | $30.90 | $0.00 | 100.0% | 97.5% | 0/$0.00 | 1444.7 |
| M3 | V2NC_Flat | +$35.58 | +$35.18 | $3,418.15 | $32.33 | $0.00 | 100.0% | 97.0% | 0/$0.00 | 1440.3 |
| M3 | V2NC_O1S | +$35.58 | +$35.28 | $3,412.12 | $38.35 | $0.00 | 100.0% | 97.0% | 0/$0.00 | 1513.1 |
| M3 | V2NC_O1D | +$35.58 | +$35.28 | $3,412.12 | $38.35 | $0.00 | 100.0% | 97.0% | 0/$0.00 | 1513.1 |
| M3 | V2NC_O1SM | +$35.58 | +$35.27 | $3,418.71 | $31.77 | $0.00 | 100.0% | 97.1% | 34/$6.58 | 1513.1 |
| M5 | Ref_Act | +$27.13 | +$27.13 | $3,415.80 | $33.63 | $0.00 | 100.0% | 96.6% | 0/$0.00 | 1463.1 |
| M5 | RefP_Flat | +$38.70 | +$37.50 | $3,445.14 | $38.28 | $0.00 | 100.0% | 96.3% | 0/$0.00 | 1493.8 |
| M5 | RefP_O1S | +$38.70 | +$37.74 | $3,439.95 | $43.47 | $0.00 | 100.0% | 96.4% | 0/$0.00 | 1569.4 |
| M5 | RefP_O1D | +$38.70 | +$37.74 | $3,439.95 | $43.47 | $0.00 | 100.0% | 96.4% | 0/$0.00 | 1569.4 |
| M5 | RefP_O1SM | +$38.70 | +$37.64 | $3,460.27 | $23.15 | $0.00 | 100.0% | 96.6% | 117/$20.32 | 1569.4 |
| M5 | V2_Act | +$11.39 | +$11.39 | $3,475.94 | $2.84 | $0.00 | 100.0% | 96.6% | 0/$0.00 | 1203.5 |
| M5 | V2NC_Flat | +$13.45 | +$14.11 | $3,441.94 | $38.90 | $0.00 | 100.0% | 96.3% | 0/$0.00 | 1483.3 |
| M5 | V2NC_O1S | +$13.45 | +$14.23 | $3,438.52 | $42.32 | $0.00 | 100.0% | 96.4% | 0/$0.00 | 1559.3 |
| M5 | V2NC_O1D | +$13.45 | +$14.23 | $3,438.52 | $42.32 | $0.00 | 100.0% | 96.4% | 0/$0.00 | 1559.3 |
| M5 | V2NC_O1SM | +$13.45 | +$13.68 | $3,466.48 | $14.36 | $0.00 | 100.0% | 96.6% | 119/$27.96 | 1559.3 |
| M4 | Ref_Act | -$268.42 | -$268.42 | $3,223.65 | $6.18 | $0.00 | 94.9% | 89.4% | 0/$0.00 | 1426.5 |
| M4 | RefP_Flat | -$236.97 | -$244.51 | $3,362.90 | $36.08 | $36.08 | 95.5% | 88.9% | 120/$30.27 | 1751.1 |
| M4 | RefP_O1S | -$236.97 | -$244.40 | $3,362.20 | $36.78 | $36.78 | 95.4% | 88.7% | 130/$39.83 | 1824.6 |
| M4 | RefP_O1D | -$236.97 | -$244.23 | $3,360.52 | $38.46 | $38.46 | 95.4% | 88.7% | 119/$35.96 | 1805.6 |
| M4 | RefP_O1SM | -$236.97 | -$247.04 | $3,391.91 | $7.07 | $7.07 | 95.8% | 89.2% | 331/$69.54 | 1824.6 |
| M4 | V2_Act | -$232.54 | -$232.54 | $3,344.36 | $0.00 | $0.00 | 95.8% | 90.8% | 0/$0.00 | 1190.6 |
| M4 | V2NC_Flat | -$232.54 | -$230.52 | $3,319.53 | $24.83 | $24.83 | 95.3% | 89.9% | 151/$26.05 | 1488.2 |
| M4 | V2NC_O1S | -$232.54 | -$230.42 | $3,318.01 | $26.36 | $26.36 | 95.1% | 90.2% | 156/$37.34 | 1564.7 |
| M4 | V2NC_O1D | -$232.54 | -$230.35 | $3,317.24 | $27.12 | $27.12 | 95.1% | 90.2% | 145/$36.45 | 1545.7 |
| M4 | V2NC_O1SM | -$232.54 | -$232.05 | $3,337.77 | $6.60 | $6.60 | 95.6% | 90.7% | 255/$57.10 | 1564.7 |

### 2.1b Diferencial `OPT1_STATIC_HWM_OPW - FLAT_V15_HWM_OPW` (`Small` `1/7` · `Large` `1/4` · `ALL`)
| Base | Esc | dE_MTM | dPrx | dVL | dVL_surv | dOpW | dMinOpW | dAvgOpW_R | dTPs_b | Cons |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RefP | Small | +$0.00 | -$0.25 | -$4.80 | -$2.89 | +$4.80 | +0.32pp | +$2.83 | -120.94 | OK |
| RefP | Large | +$0.00 | +$0.63 | +$12.81 | +$3.59 | -$12.81 | -0.07pp | -$4.37 | +148.60 | OK |
| RefP | All | +$0.00 | +$0.38 | +$8.01 | +$0.70 | -$8.01 | -0.07pp | -$1.54 | +224.06 | OK |
| V2NC | Small | +$0.00 | -$0.14 | -$3.04 | -$1.12 | +$3.04 | +0.28pp | +$1.97 | -126.60 | OK |
| V2NC | Large | +$0.00 | +$0.47 | +$14.01 | +$2.65 | -$14.01 | -0.14pp | -$9.35 | +152.93 | OK |
| V2NC | All | +$0.00 | +$0.33 | +$10.97 | +$1.52 | -$10.97 | -0.14pp | -$7.37 | +226.18 | OK |

### 2.2 Auditoria `OPT1_STATIC` vs `OPT1_DYNAMIC` (Cruces `$500` / `$1,000`) `[EXACT_REACCOUNTING_E8]`
- **Cruces**: `30` registros (top `8`).
| Portafolio | Base/Lock | Divs | Tr_Tr | Pl_Tr | dVL (D-S) |
|---|---|---|---:|---:|---:|
| M4Ref/Tier1000 | HYB_BASE_VOLCAP_NOL2/HWM_OPW | 4,5 | 4 | 6 | -$0.34 |
| M4Ref/Tier1000 | REF_PURE/HWM_OPW | 4,5 | 4 | 6 | +$1.68 |
| M4FortressV3/Tier1000 | V2_NOCYCLE/HWM_OPW | 4,5 | 2 | 6 | +$0.76 |
| M4Ref/Tier1000 | HYB_BASE_VOLCAP_NOL2/HWM_MTM | 4,5 | 2 | 6 | +$0.00 |
| M4Ref/Tier1000 | REF_PURE/HWM_MTM | 4,5 | 2 | 6 | +$0.00 |
| M4FortressV3/Tier1000 | V2_NOCYCLE/HWM_MTM | 4,5 | 2 | 4 | +$0.00 |
| M4Ref/Tier1000 | HYB_BASE_VOLCAP_L2A/HWM_MTM | 4,5 | 1 | 3 | +$0.00 |
| M4Ref/Tier1000 | HYB_BASE_VOLCAP_L2A/HWM_OPW | 4,5 | 1 | 3 | +$0.00 |

| Base/Lock | Cruces | Tr_Tr | Pl_Tr | dVL (D-S) | dOpW | dPrx |
|---|---:|---:|---:|---:|---:|---:|
| REF_NOVAULT__HWM_OPW | 3 | 1 | 7 | +$0.00 | +$0.00 | +$0.00 |
| REF_NOVAULT__HWM_MTM | 3 | 1 | 7 | +$0.00 | +$0.00 | +$0.00 |
| REF_PURE__HWM_OPW | 3 | 4 | 10 | +$1.68 | -$1.68 | +$0.17 |
| REF_PURE__HWM_MTM | 3 | 2 | 10 | +$0.00 | +$0.00 | +$0.00 |
| HYB_BASE_VOLCAP_NOL2__HWM_OPW | 3 | 4 | 10 | -$0.34 | +$0.34 | -$0.04 |
| HYB_BASE_VOLCAP_NOL2__HWM_MTM | 3 | 2 | 10 | +$0.00 | +$0.00 | +$0.00 |
| HYB_BASE_VOLCAP_L2A__HWM_OPW | 3 | 1 | 7 | +$0.00 | +$0.00 | +$0.00 |
| HYB_BASE_VOLCAP_L2A__HWM_MTM | 3 | 1 | 7 | +$0.00 | +$0.00 | +$0.00 |
| V2_NOCYCLE__HWM_OPW | 3 | 2 | 10 | +$0.76 | -$0.76 | +$0.07 |
| V2_NOCYCLE__HWM_MTM | 3 | 2 | 8 | +$0.00 | +$0.00 | +$0.00 |

## 3. Duelo de Candados `HWM_MTM` vs `HWM_OpW`, Invariantes Corregidos & `[MODEL_PROXY]`
- **Identidad**: `dE_MTM == $0.00` (`conservation_exact_zero == True`) en las 24 celdas (`OPT1_STATIC_HWM_MTM - OPT1_STATIC_HWM_OPW`). `Dep<MTM(O->M)` compara depositos con `E_MTM < W_0` (`HWM_MTM` invariante `== 0`).

| Base | Grp | dVL | dVL_surv | dOpW | dAvgOpW_R | dMinEff | dPrx | SkipMTM(n/$) | Dep<MTM(O->M) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RefP | ALL | -$56.78 | -$29.71 | +$56.78 | +$38.74 | +0.49pp | -$2.74 | 374/$62.50 | 359->0 |
| RefP | Small | -$7.38 | -$5.23 | +$7.38 | +$4.74 | +0.51pp | -$0.40 | 191/$7.61 | 187->0 |
| RefP | Large | -$49.40 | -$24.48 | +$49.40 | +$34.00 | +0.49pp | -$2.34 | 183/$54.90 | 172->0 |
| RefP | M3 | -$6.75 | +$0.00 | +$6.75 | +$6.10 | +0.26pp | +$0.00 | 41/$6.75 | 41->0 |
| RefP | M5 | -$20.32 | +$0.00 | +$20.32 | +$16.75 | +0.24pp | -$0.10 | 117/$20.32 | 117->0 |
| RefP | M4 | -$29.71 | -$29.71 | +$29.71 | +$16.56 | +0.49pp | -$2.64 | 216/$35.43 | 201->0 |
| RefNoV | ALL | -$33.25 | +$0.00 | +$33.25 | +$27.65 | +0.14pp | -$0.61 | 218/$33.25 | 218->0 |
| RefNoV | Small | -$4.24 | +$0.00 | +$4.24 | +$3.38 | +0.63pp | -$0.13 | 106/$4.24 | 106->0 |
| RefNoV | Large | -$29.00 | +$0.00 | +$29.00 | +$24.27 | +0.14pp | -$0.49 | 112/$29.00 | 112->0 |
| RefNoV | M3 | -$6.75 | +$0.00 | +$6.75 | +$6.10 | +0.26pp | +$0.00 | 41/$6.75 | 41->0 |
| RefNoV | M5 | -$20.32 | +$0.00 | +$20.32 | +$16.75 | +0.24pp | -$0.10 | 117/$20.32 | 117->0 |
| RefNoV | M4 | -$6.18 | +$0.00 | +$6.18 | +$5.46 | +0.14pp | -$0.51 | 60/$6.18 | 60->0 |
| V2NC | ALL | -$54.30 | -$19.76 | +$54.30 | +$39.77 | +0.50pp | -$2.20 | 267/$57.93 | 252->0 |
| V2NC | Small | -$3.66 | -$1.52 | +$3.66 | +$2.72 | +0.47pp | -$0.16 | 98/$3.83 | 95->0 |
| V2NC | Large | -$50.64 | -$18.25 | +$50.64 | +$37.04 | +0.51pp | -$2.04 | 169/$54.09 | 157->0 |
| V2NC | M3 | -$6.58 | +$0.00 | +$6.58 | +$5.96 | +0.14pp | -$0.02 | 34/$6.58 | 34->0 |
| V2NC | M5 | -$27.96 | +$0.00 | +$27.96 | +$20.08 | +0.24pp | -$0.55 | 119/$27.96 | 119->0 |
| V2NC | M4 | -$19.76 | -$19.76 | +$19.76 | +$14.45 | +0.50pp | -$1.63 | 114/$23.39 | 99->0 |
| HybNoL2 | ALL | -$55.13 | -$28.06 | +$55.13 | +$38.52 | +0.49pp | -$2.62 | 372/$61.50 | 358->0 |
| HybNoL2 | Small | -$7.38 | -$5.23 | +$7.38 | +$4.74 | +0.51pp | -$0.40 | 191/$7.61 | 187->0 |
| HybNoL2 | Large | -$47.75 | -$22.83 | +$47.75 | +$33.78 | +0.49pp | -$2.22 | 181/$53.89 | 171->0 |
| HybNoL2 | M3 | -$6.75 | +$0.00 | +$6.75 | +$6.10 | +0.26pp | +$0.00 | 41/$6.75 | 41->0 |
| HybNoL2 | M5 | -$20.32 | +$0.00 | +$20.32 | +$16.75 | +0.24pp | -$0.10 | 117/$20.32 | 117->0 |
| HybNoL2 | M4 | -$28.06 | -$28.06 | +$28.06 | +$16.35 | +0.49pp | -$2.52 | 214/$34.43 | 200->0 |

- **Trade-off Frio `M4` (Anti-Complacencia) `[EXACT_REACCOUNTING_E8]`**: `HWM_MTM` NO es almuerzo gratis. `M4/RefP`: elimina `201->0` depositos `<MTM`, gana `dAvgOpW_R=+$16.56` (`dOpW=+$29.71`, `dMinEff=+0.49pp`), **a costa** de `dVL_surv_liq=-$29.71` (`$36.78->$7.07`). `M4/V2NC`: `99->0` depositos `<MTM`, `dAvgOpW_R=+$14.45`, `dMinEff=+0.50pp`, `dVL_surv_liq=-$19.76` (`$26.36->$6.60`).
- **Restriccion `[MODEL_PROXY]`**: `dPrx` modela solo escalado lineal `clip = 21/64 * OpW` (**ZERO fills L2 FIFO sinteticos**, sin mutar cola real).

## 4. Duelo `HYB_BASE_VOLCAP` (`>120 bps`) vs `Ref_Pure` vs `V2_NoCycle` & Descomposicion `Hyper1200` vs `VolCap`
- **Auditoria VolCap `120 bps` `[EMPIRICAL_REAL_90H]`**: Vetos `vol_cap` V2: `M3=0`, `M5=0`, `M4=370` (`shield_veto_signal=2`, `A2.4=0`, `V2 trades>120=0`); `M3/M5 Hyb==Ref`: `True/True`. `market_1m>120`: `10` barras (STRKUSDT:9(max 210.1), PENDLEUSDT:1(max 135.7)). Filtro `Ref`: `7` bloqueados (`7W/0L`, STRK=`7`, THIN=`7`, L2A/L2B=`0/0`, OpenEOF=`0`, extraBar=`0`; `STRKUSDT Short:7`); `orig=+$3.41` -> `dMTM(NoL2/L2A)=-$3.41/-$3.41`.
- **Sesgo `[COUNTERFACTUAL_VOLCAP_FILTER]`**: Supresion estatica 1er orden (**NO fills L2 FIFO vivos**); omite re-entradas en slots liberados, prioridad de cola y picos con slots saturados sin fill en `Ref`; `OpenEOF` solo via `market_1m`. Diagnostico puro: exige A/B paper vivo.

### 4.1 Duelos Pareados (`ALL`, `M3`, `M5`, `M4` × `Full` / `Ex-STRK` / `Ex-THIN`) `[COUNTERFACTUAL_VOLCAP_FILTER]` + `[INFERENCE]`
| Duelo | Fam | dE Full | Ex-STRK | Ex-THIN | dVL | t6 F/S/T | H1/H2 [F,S,T] | LOSO (Full) |
|---|---|---:|---:|---:|---:|---|---|---|
| HybNoL2-RefP | ALL | -$3.41 | +$0.00 | +$0.00 | -$1.65 | -0.60/+0.00/+0.00 | +$0.0/-$3.4[D,E,E] | STRKUSDT(+$0.00)! |
| HybNoL2-RefP | M3 | +$0.00 | +$0.00 | +$0.00 | +$0.00 | +0.00/+0.00/+0.00 | +$0.0/+$0.0[E,E,E] | ADAUSDT(+$0.00)= |
| HybNoL2-RefP | M5 | +$0.00 | +$0.00 | +$0.00 | +$0.00 | +0.00/+0.00/+0.00 | +$0.0/+$0.0[E,E,E] | AAVEUSDT(+$0.00)= |
| HybNoL2-RefP | M4 | -$3.41 | +$0.00 | +$0.00 | -$1.65 | -0.60/+0.00/+0.00 | +$0.0/-$3.4[D,E,E] | STRKUSDT(+$0.00)! |
| HybL2A-RefNoV | ALL | -$3.41 | +$0.00 | +$0.00 | +$0.00 | -0.60/+0.00/+0.00 | +$0.0/-$3.4[D,E,E] | STRKUSDT(+$0.00)! |
| HybL2A-RefNoV | M3 | +$0.00 | +$0.00 | +$0.00 | +$0.00 | +0.00/+0.00/+0.00 | +$0.0/+$0.0[E,E,E] | ADAUSDT(+$0.00)= |
| HybL2A-RefNoV | M5 | +$0.00 | +$0.00 | +$0.00 | +$0.00 | +0.00/+0.00/+0.00 | +$0.0/+$0.0[E,E,E] | AAVEUSDT(+$0.00)= |
| HybL2A-RefNoV | M4 | -$3.41 | +$0.00 | +$0.00 | +$0.00 | -0.60/+0.00/+0.00 | +$0.0/-$3.4[D,E,E] | STRKUSDT(+$0.00)! |
| V2NC-HybNoL2 | ALL | -$26.52 | +$28.24 | +$11.98 | -$5.13 | -0.17/+0.38/+0.18 | +$10.9/-$37.4[D,E,D] | STRKUSDT(+$28.24)! |
| V2NC-HybNoL2 | M3 | -$9.12 | -$9.12 | -$9.12 | +$4.80 | -0.33/-0.33/-0.33 | -$1.3/-$7.9[E,E,E] | SUIUSDT(+$1.74)! |
| V2NC-HybNoL2 | M5 | -$25.25 | -$25.25 | -$25.25 | -$1.15 | -0.41/-0.41/-0.41 | +$7.7/-$33.0[D,D,D] | DOTUSDT(+$32.24)! |
| V2NC-HybNoL2 | M4 | +$7.85 | +$62.61 | +$46.35 | -$8.77 | +0.06/+1.11/+1.39 | +$4.4/+$3.4[E,E,D] | 1000PEPEUSDT(-$15.83)! |
| V2NC-RefP | ALL | -$29.93 | +$28.24 | +$11.98 | -$6.78 | -0.19/+0.38/+0.18 | +$10.9/-$40.8[D,E,D] | STRKUSDT(+$28.24)! |
| V2NC-RefP | M3 | -$9.12 | -$9.12 | -$9.12 | +$4.80 | -0.33/-0.33/-0.33 | -$1.3/-$7.9[E,E,E] | SUIUSDT(+$1.74)! |
| V2NC-RefP | M5 | -$25.25 | -$25.25 | -$25.25 | -$1.15 | -0.41/-0.41/-0.41 | +$7.7/-$33.0[D,D,D] | DOTUSDT(+$32.24)! |
| V2NC-RefP | M4 | +$4.44 | +$62.61 | +$46.35 | -$10.43 | +0.03/+1.11/+1.39 | +$4.4/+$0.0[E,E,D] | 1000PEPEUSDT(-$19.24)! |
| HybNoL2-RefAct | ALL | +$45.82 | +$14.48 | +$18.15 | +$38.78 | +0.35/+0.25/+0.31 | -$76.8/+$122.6[D,D,D] | STRKUSDT(+$14.48)= |
| HybNoL2-RefAct | M3 | +$6.22 | +$6.22 | +$6.22 | -$0.02 | +0.36/+0.36/+0.36 | -$9.6/+$15.9[D,D,D] | DOTUSDT(+$0.00)! |
| HybNoL2-RefAct | M5 | +$11.57 | +$11.57 | +$11.57 | +$9.84 | +0.24/+0.24/+0.24 | -$37.4/+$49.0[D,D,D] | INJUSDT(-$4.33)! |
| HybNoL2-RefAct | M4 | +$28.03 | -$3.31 | +$0.36 | +$28.95 | +0.21/-0.56/+0.11 | -$29.8/+$57.8[D,E,D] | STRKUSDT(-$3.31)! |
| HybL2A-RefAct | ALL | +$11.06 | +$14.48 | +$18.15 | +$20.35 | +0.19/+0.25/+0.31 | -$48.6/+$59.7[D,D,D] | INJUSDT(-$4.83)! |
| HybL2A-RefAct | M3 | +$6.22 | +$6.22 | +$6.22 | -$0.02 | +0.36/+0.36/+0.36 | -$9.6/+$15.9[D,D,D] | DOTUSDT(+$0.00)! |
| HybL2A-RefAct | M5 | +$11.57 | +$11.57 | +$11.57 | +$9.84 | +0.24/+0.24/+0.24 | -$37.4/+$49.0[D,D,D] | INJUSDT(-$4.33)! |
| HybL2A-RefAct | M4 | -$6.73 | -$3.31 | +$0.36 | +$10.52 | -0.73/-0.56/+0.11 | -$1.6/-$5.1[E,E,D] | STRKUSDT(-$3.31)= |
| V2NC-V2Act | ALL | +$20.46 | +$20.46 | +$20.46 | +$73.28 | +0.86/+0.86/+0.86 | +$0.0/+$20.5[D,D,D] | DOTUSDT(+$11.17)= |
| V2NC-V2Act | M3 | +$18.40 | +$18.40 | +$18.40 | +$7.45 | +0.81/+0.81/+0.81 | +$1.9/+$16.5[E,E,E] | DOTUSDT(+$9.12)= |
| V2NC-V2Act | M5 | +$2.06 | +$2.06 | +$2.06 | +$39.47 | +0.66/+0.66/+0.66 | -$1.9/+$4.0[D,D,D] | INJUSDT(+$0.66)= |
| V2NC-V2Act | M4 | +$0.00 | +$0.00 | +$0.00 | +$26.36 | +0.00/+0.00/+0.00 | +$0.0/+$0.0[E,E,E] | 1000PEPEUSDT(+$0.00)= |

### 4.2 Descomposicion Exacta `V2_NoCycle - Ref_Pure = VolCap120 + Residual(Hyper1200 + A2.4 + Slot/Phase)`
- **Identidad**: `accounting_identity_exact=True` | **AntiStub (`ALL/Full`) `[EMPIRICAL_REAL_90H]`**: Ref `71` (-$2.78) vs V2 `81` (-$11.14) -> `d=-$8.36`.
| Fam | Corte | Total (t6) | VolCap120 (t6) | Resid (t6) | AntiStub H1200 | A2.4/VC | Slot/Path | Id |
|---|---|---:|---:|---:|---:|---:|---:|---|
| ALL | Full | -$29.93 (-0.19) | -$3.41 (-0.60) | -$26.52 (-0.17) | -$8.36 | 0/370 | -$18.16 | OK |
| ALL | Ex-STRK | +$28.24 (+0.38) | +$0.00 (+0.00) | +$28.24 (+0.38) | -$8.48 | 0/370 | +$36.72 | OK |
| ALL | Ex-THIN | +$11.98 (+0.18) | +$0.00 (+0.00) | +$11.98 (+0.18) | -$6.81 | 0/370 | +$18.79 | OK |
| M3 | Full | -$9.12 (-0.33) | +$0.00 (+0.00) | -$9.12 (-0.33) | -$1.50 | 0/0 | -$7.62 | OK |
| M3 | Ex-STRK | -$9.12 (-0.33) | +$0.00 (+0.00) | -$9.12 (-0.33) | -$1.50 | 0/0 | -$7.62 | OK |
| M3 | Ex-THIN | -$9.12 (-0.33) | +$0.00 (+0.00) | -$9.12 (-0.33) | -$1.50 | 0/0 | -$7.62 | OK |
| M5 | Full | -$25.25 (-0.41) | +$0.00 (+0.00) | -$25.25 (-0.41) | -$3.33 | 0/0 | -$21.92 | OK |
| M5 | Ex-STRK | -$25.25 (-0.41) | +$0.00 (+0.00) | -$25.25 (-0.41) | -$3.33 | 0/0 | -$21.92 | OK |
| M5 | Ex-THIN | -$25.25 (-0.41) | +$0.00 (+0.00) | -$25.25 (-0.41) | -$3.33 | 0/0 | -$21.92 | OK |
| M4 | Full | +$4.44 (+0.03) | -$3.41 (-0.60) | +$7.85 (+0.06) | -$3.52 | 0/370 | +$11.37 | OK |
| M4 | Ex-STRK | +$62.61 (+1.11) | +$0.00 (+0.00) | +$62.61 (+1.11) | -$3.65 | 0/370 | +$66.26 | OK |
| M4 | Ex-THIN | +$46.35 (+1.39) | +$0.00 (+0.00) | +$46.35 (+1.39) | -$1.97 | 0/370 | +$48.33 | OK |

## 5. Recomendacion Fria Pre-`432h` (`2027-01-11 01:01 CLT`) & CLI Verbatim (`90h`, `168h`, `432h`)

- **Freeze `sniper-tokio-4` `[INFERENCE]`**: Zero-Touch hasta `2027-01-11 01:01 CLT` (`432h`); prohibido promover en `STAGE1_EXPLORATORY_90H` (`K=0`, `any_pass=False`, `max|t_NW6|=1.3918 < 4.1806`).
- **Balance Frio**: (1) `OPT1` (`1/7` Small · `1/4` Large) conserva `E_MTM` (`drift=0`), retiene mas `OpW` en Small (`85.7%` vs `80%`) y bloquea mas `VL` en Large (`25%` vs `20%`); `OPT1_DYNAMIC` solo diverge en cruces `$500`/`$1,000`. (2) `HWM_MTM` suprime 100% depositos con `E_MTM<W_0` y sube `OpW` en uPnL rojo, a costa de menor `VL_surv_liq` en `M4`. (3) `HYB_BASE_VOLCAP` (`120 bps`) es neutro en `M3`/`M5`, penalizado 1er orden en `M4` y no equivale a A/B L2 FIFO; el residual `V2-RefP` viene de `Hyper1200` + trayectoria slot/fase (`A2.4=0`). (4) `V15_RAW`/`OPT1_RAW` descartadas (`H-23`).
- **Gate Ciego `432h` (`STAGE2_BLIND_OOS_432H`)**: `uptime_h>=432h` (`2027-01-11 01:01 CLT`), `|t_NW6|>=4.1806` en `Full`/`Ex-STRK`/`Ex-THIN`, `h1_h2_same_sign==True`, `loso_all_same_sign==True`, `drift_e8==0`, `all_invariants_pass==True` (`decap<W0==0` y `decap<MTM==0` bajo `HWM_MTM`); cualquier cambio de `VolCap 120` requiere A/B paper vivo.

### CLI Verbatim (`90h`, `168h`, `432h`) — `vault=data_local/audit_v431_90h/vault_v4_168h` | `json=data_local/audit_v431_90h/lab_v44_vault_tier_opt1_90h_results.json` | `md=DOCS/LAB_V44_VAULT_TIER_OPT1_90H_REPORT.md`

```powershell
python -B scripts/research/lab_v44_vault_tier_opt1_runner.py --vault-dir data_local/audit_v431_90h/vault_v4_168h --out-json data_local/audit_v431_90h/lab_v44_vault_tier_opt1_90h_results.json --out-md DOCS/LAB_V44_VAULT_TIER_OPT1_90H_REPORT.md --stage-label STAGE1_EXPLORATORY_90H
python -B scripts/research/lab_v44_vault_tier_opt1_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_vault_tier_opt1_168h_results.json --out-md DOCS/LAB_V44_VAULT_TIER_OPT1_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H
python -B scripts/research/lab_v44_vault_tier_opt1_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --out-json data_local/audit_v431_432h/lab_v44_vault_tier_opt1_432h_results.json --out-md DOCS/LAB_V44_VAULT_TIER_OPT1_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H
```
