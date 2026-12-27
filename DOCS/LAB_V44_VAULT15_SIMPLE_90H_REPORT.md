# VORTEX-ALFA-4.4 — Offline Lab Simple + Vault 1/5 WIN (`90.02h`)

> **Stage**: `STAGE1_EXPLORATORY_90H` | **`K=0`** | **Corte**: `2027-01-11 01:01 CLT` (`432h`, faltan `341.98h`) | **`promotion_forbidden_lt_432h=True`** | **Zero-Touch**: `sniper-tokio-4` | `M_cum_live=344` (`t_crit=4.1806`) | `engine=v4.3.1` | `pulse=5,401` (`up=90.02h`, `wall=90.00h`) | `drift_e8=0` | `trunc=0` | `corrupt=0` | `schema=lab_v44_vault15_simple_v1`

## 1. Veredicto Ejecutivo Frio (`STAGE1_EXPLORATORY_90H | K = 0`) & Ley de Conservacion (`E_MTM = OpW + VL + uPnL`)
- **Etiquetas**: `[EMPIRICAL_REAL_90H]` telemetria viva; `[EXACT_REACCOUNTING_E8]` recontabilidad exacta `e8`; `[COUNTERFACTUAL_E8]` reversion `market_1m` (`CycleV2/L2B/L2A`) o `R2-D1`; `[MODEL_PROXY]` cota `clip=21/64*OpW` sin fills L2 FIFO sinteticos; `[INFERENCE]` `t_NW6` vs `t_crit`, `H1/H2`, `LOSO`.
- **Conservacion `E_MTM = OpW + VL + uPnL` `[EXACT_REACCOUNTING_E8]`**: `drift_e8=0/0` (exacto 0). **Paridad `Manual` 1:1**: `12/12` (`all_12_exact_zero_diff=True`, `max_abs_diff_e8=0`). **`V2` `EXACT_ZERO_CYCLE_REACCOUNTING`**: **`9/12`** (`0` flushes). (`M3CycleV2|Tier100, M3CycleV2|Tier200, M5HeavyCycleV2|Tier100, M5HeavyCycleV2|Tier1000, M5HeavyCycleV2|Tier2000, M4FortressV3|Tier100, M4FortressV3|Tier200, M4FortressV3|Tier1000, M4FortressV3|Tier2000`)
- **Zero-Touch `sniper-tokio-4` `[INFERENCE]`**: `any_pass=False`, `max|t_NW6|=1.3918` (`duel:V15_HWM|M4|All|Ex-THIN`) vs `t_crit=4.1806`. Prohibido tocar `sniper-tokio-4` o promover `<432h`.

| Eje | Tag | Evidencia Fria (`ALL`, 12 portafolios/rama) |
|---|---|---|
| Inferencia | `[INFERENCE]` | `any_pass=False`; `max|t_NW6|=1.3918` (`duel:V15_HWM|M4|All|Ex-THIN`) < 4.1806; `K=0` |
| Baselines Vivos | `[EMPIRICAL_REAL_90H]` | Ref_Actual -$202.81 (-2.05%, VL $73.38); V2_Actual -$203.97 (-2.06%, VL $33.74) |
| Simple + V15_HWM | `[COUNTERFACTUAL_E8]` | V2_NC_V15H -$183.51 (VL $96.06, minOpW 95.3%); Ref_Pure_V15H -$153.58 (VL $105.80) |
| Riesgo V15_RAW | `[EXACT_REACCOUNTING_E8]` | `decap_v15_raw=True`; peor `minOpW%`: V15_RAW=93.35% vs V15_HWM=94.66% |
| Control R2-D1 5bp | `[COUNTERFACTUAL_E8]` | V2_NC_R2_5 -$183.51 (VL $27.11, taker $0.00) — barridos 0-open sin fee taker |
| Veredicto `vault_rule` | `[INFERENCE]` | HWM_MANDATORY_DECAP_BLOCKED: V15_RAW min_opw=93.35% vs V15_HWM=94.66%; HWM skipped 425 deposits ($102.04). |
| Veredicto `ref_simplification` | `[INFERENCE]` | REF_NOVAULT_V15_HWM dMTM=+14.48 (t=+0.25); REF_PURE_V15_HWM dMTM=+49.24 (Ex-STRK=+14.48, t=+0.38, dVL=+32.42, fee_saved=$3.72, pass=False). |
| Veredicto `v2_simplification` | `[INFERENCE]` | V2_NOCYCLE_V15_HWM vs V2_ACTUAL: dMTM=+20.46 (Ex-STRK=+20.46, t=+0.86, H1/H2_same=False, dVL=+62.31, taker_saved=$1.09, pass=False). |
| Veredicto `duel_v2_vs_ref_pure` | `[INFERENCE]` | V2_NOCYCLE_V15_HWM vs REF_PURE_V15_HWM: dMTM=-29.93 (Ex-STRK=+28.24, t=-0.19, LOSO_adv=STRKUSDT:+28.24, all_same=False); vs REF_NOVAULT_HWM=+4.83 (t=+0.03). |
| Veredicto `smoothing_1in5_vs_pct20` | `[INFERENCE]` | RefPure V15_HWM VL=$105.80 (CV=0.56) vs PCT20_HWM VL=$102.25 (CV=0.58); V2NoCycle V15_HWM VL=$96.06 (CV=0.57) vs PCT20_HWM VL=$90.16 (CV=0.59). |
| Veredicto `r2d1_vs_v15` | `[INFERENCE]` | RefPure V15_HWM VL=$105.80 vs R2D1_5bp=$27.11 / R2D1_25bp=$21.53; V2NoCycle V15_HWM VL=$96.06 vs R2D1_5bp=$27.11 / R2D1_25bp=$21.53. |
| Veredicto `v44_candidates_for_432h` | `[INFERENCE]` | EXPLORATORY_NO_PROMOTION_UNTIL_432H (2027-01-11 01:01 CLT, host=sniper-tokio-4, k=0, M_cum=344, t_crit=4.1806): shortlist V2_NOCYCLE_V15_HWM, REF_PURE_V15_HWM, and PCT20_HWM smoothing comparator (current=90.02h). |

## 2. Matriz Completa por Familia (`M3`, `M5`, `M4`, `ALL`) y Escala (`Small` / `Large`)
- `EMP`=`[EMPIRICAL_REAL_90H]`, `EXACT`=`[EXACT_REACCOUNTING_E8]`, `CF`=`[COUNTERFACTUAL_E8]`; `NoV`=NoVault(L2A ON), `Pure`=L2A OFF, `NC`=NoCycle, `V15R/H`=V15_RAW/HWM, `R2_5/25`=R2-D1 5/25bp; `t_NW6` `[INFERENCE]` vs baseline vivo (`*` si `|t|>=t_crit`).

### 2.1 Matriz por Familia (`All` 4 Tiers)
| Fam | Variante | Tag | E_MTM Net (%W0) | OpW | VL | uPnL | minOpW% | DD_M% | DD_Op% | TkrFl | t_NW6 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | Ref_Actual | EMP | -$202.81 (-2.05%) | $10,040.53 | $73.38 | -$416.72 | 94.9% | 3.54% | 1.04% | $3.72 | base |
| ALL | Ref_NoV_V15R | CF | -$188.34 (-1.90%) | $10,047.83 | $133.64 | -$469.81 | 93.3% | 3.54% | 1.05% | $0.00 | +0.25 |
| ALL | Ref_NoV_V15H | CF | -$188.34 (-1.90%) | $10,093.56 | $87.91 | -$469.81 | 94.7% | 3.54% | 1.05% | $0.00 | +0.25 |
| ALL | Ref_Pure_V15R | CF | -$153.58 (-1.55%) | $10,195.38 | $136.07 | -$585.03 | 95.5% | 4.41% | 2.16% | $0.00 | +0.38 |
| ALL | Ref_Pure_V15H | CF | -$153.58 (-1.55%) | $10,225.65 | $105.80 | -$585.03 | 95.5% | 4.41% | 2.16% | $0.00 | +0.38 |
| ALL | Ref_Act_R2_5 | EXACT | -$202.81 (-2.05%) | $10,086.80 | $27.11 | -$416.72 | 94.4% | 3.54% | 1.05% | $0.00 | - |
| ALL | Ref_Act_R2_25 | EXACT | -$202.81 (-2.05%) | $10,092.38 | $21.53 | -$416.72 | 94.5% | 3.54% | 1.05% | $0.00 | - |
| ALL | Ref_Pure_R2_5 | CF | -$153.58 (-1.55%) | $10,304.34 | $27.11 | -$585.03 | 95.6% | 4.41% | 2.15% | $0.00 | - |
| ALL | V2_Actual | EMP | -$203.97 (-2.06%) | $10,221.48 | $33.74 | -$559.19 | 95.8% | 4.19% | 2.14% | $1.09 | base |
| ALL | V2_NC_V15R | CF | -$183.51 (-1.85%) | $10,153.58 | $122.10 | -$559.19 | 95.3% | 4.19% | 2.15% | $0.00 | +0.86 |
| ALL | V2_NC_V15H | CF | -$183.51 (-1.85%) | $10,179.62 | $96.06 | -$559.19 | 95.3% | 4.19% | 2.15% | $0.00 | +0.86 |
| ALL | V2_Act_R2_5 | EXACT | -$203.97 (-2.06%) | $10,200.00 | $55.22 | -$559.19 | 95.3% | 4.19% | 2.15% | $0.00 | - |
| ALL | V2_NC_R2_5 | CF | -$183.51 (-1.85%) | $10,248.57 | $27.11 | -$559.19 | 95.3% | 4.19% | 2.15% | $0.00 | - |
| ALL | V2_NC_R2_25 | CF | -$183.51 (-1.85%) | $10,254.15 | $21.53 | -$559.19 | 95.3% | 4.19% | 2.15% | $0.00 | - |
| M3 | Ref_Actual | EMP | +$38.48 (+1.17%) | $3,401.09 | $33.58 | -$96.18 | 100.0% | 2.24% | 0.60% | $0.32 | base |
| M3 | Ref_NoV_V15H | CF | +$44.70 (+1.35%) | $3,417.61 | $31.43 | -$104.35 | 100.0% | 2.24% | 0.03% | $0.00 | +0.36 |
| M3 | Ref_Pure_V15R | CF | +$44.70 (+1.35%) | $3,417.61 | $31.43 | -$104.35 | 100.0% | 2.24% | 0.03% | $0.00 | +0.36 |
| M3 | Ref_Pure_V15H | CF | +$44.70 (+1.35%) | $3,417.61 | $31.43 | -$104.35 | 100.0% | 2.24% | 0.03% | $0.00 | +0.36 |
| M3 | V2_Actual | EMP | +$17.18 (+0.52%) | $3,401.17 | $30.90 | -$114.89 | 100.0% | 2.68% | 1.41% | $1.02 | base |
| M3 | V2_NC_V15R | CF | +$35.58 (+1.08%) | $3,418.15 | $32.33 | -$114.89 | 100.0% | 2.68% | 0.03% | $0.00 | +0.81 |
| M3 | V2_NC_V15H | CF | +$35.58 (+1.08%) | $3,418.15 | $32.33 | -$114.89 | 100.0% | 2.68% | 0.03% | $0.00 | +0.81 |
| M3 | V2_NC_R2_5 | CF | +$35.58 (+1.08%) | $3,443.41 | $7.06 | -$114.89 | 100.0% | 2.68% | 0.04% | $0.00 | - |
| M5 | Ref_Actual | EMP | +$27.13 (+0.82%) | $3,415.80 | $33.63 | -$122.30 | 100.0% | 2.43% | 0.63% | $1.00 | base |
| M5 | Ref_NoV_V15H | CF | +$38.70 (+1.17%) | $3,445.14 | $38.28 | -$144.72 | 100.0% | 2.50% | 0.03% | $0.00 | +0.24 |
| M5 | Ref_Pure_V15R | CF | +$38.70 (+1.17%) | $3,445.14 | $38.28 | -$144.72 | 100.0% | 2.50% | 0.03% | $0.00 | +0.24 |
| M5 | Ref_Pure_V15H | CF | +$38.70 (+1.17%) | $3,445.14 | $38.28 | -$144.72 | 100.0% | 2.50% | 0.03% | $0.00 | +0.24 |
| M5 | V2_Actual | EMP | +$11.39 (+0.35%) | $3,475.94 | $2.84 | -$167.40 | 100.0% | 2.50% | 0.14% | $0.07 | base |
| M5 | V2_NC_V15R | CF | +$13.45 (+0.41%) | $3,441.94 | $38.90 | -$167.40 | 100.0% | 2.50% | 0.03% | $0.00 | +0.66 |
| M5 | V2_NC_V15H | CF | +$13.45 (+0.41%) | $3,441.94 | $38.90 | -$167.40 | 100.0% | 2.50% | 0.03% | $0.00 | +0.66 |
| M5 | V2_NC_R2_5 | CF | +$13.45 (+0.41%) | $3,476.99 | $3.85 | -$167.40 | 100.0% | 2.50% | 0.06% | $0.00 | - |
| M4 | Ref_Actual | EMP | -$268.42 (-8.13%) | $3,223.65 | $6.18 | -$198.24 | 94.9% | 9.13% | 5.19% | $2.40 | base |
| M4 | Ref_NoV_V15H | CF | -$271.73 (-8.23%) | $3,230.81 | $18.20 | -$220.74 | 94.7% | 9.23% | 4.68% | $0.00 | -0.57 |
| M4 | Ref_Pure_V15R | CF | -$236.97 (-7.18%) | $3,332.63 | $66.35 | -$335.96 | 95.5% | 9.77% | 6.42% | $0.00 | +0.24 |
| M4 | Ref_Pure_V15H | CF | -$236.97 (-7.18%) | $3,362.90 | $36.08 | -$335.96 | 95.5% | 9.77% | 6.42% | $0.00 | +0.24 |
| M4 | V2_Actual | EMP | -$232.54 (-7.05%) | $3,344.36 | $0.00 | -$276.90 | 95.8% | 9.53% | 6.40% | $0.00 | base |
| M4 | V2_NC_V15R | EXACT | -$232.54 (-7.05%) | $3,293.48 | $50.88 | -$276.90 | 95.3% | 9.53% | 6.44% | $0.00 | +0.00 |
| M4 | V2_NC_V15H | EXACT | -$232.54 (-7.05%) | $3,319.53 | $24.83 | -$276.90 | 95.3% | 9.53% | 6.44% | $0.00 | +0.00 |
| M4 | V2_NC_R2_5 | EXACT | -$232.54 (-7.05%) | $3,328.17 | $16.19 | -$276.90 | 95.3% | 9.53% | 6.43% | $0.00 | - |

### 2.2 Escala (`Small` `T100+T200` vs `Large` `T1000+T2000`)
| Fam | Variante | Small E_MTM (%W0) / VL / minOpW% / DD_M% | Large E_MTM (%W0) / VL / minOpW% / DD_M% | Sm-Lg pp | t6 S/L |
|---|---|---|---|---:|---|
| ALL | Ref_Actual | +$1.31 (+0.15%) / $12.32 / 98.5% / 3.10% | -$204.13 (-2.27%) / $61.06 / 94.9% / 3.72% | +2.41 | base/base |
| ALL | Ref_NoV_V15H | -$1.13 (-0.13%) / $16.78 / 98.2% / 3.13% | -$187.20 (-2.08%) / $71.13 / 94.7% / 3.72% | +1.95 | -0.37/+0.30 |
| ALL | Ref_Pure_V15R | -$2.61 (-0.29%) / $17.97 / 96.9% / 3.34% | -$150.97 (-1.68%) / $118.10 / 95.5% / 4.56% | +1.39 | -0.27/+0.44 |
| ALL | Ref_Pure_V15H | -$2.61 (-0.29%) / $16.08 / 96.9% / 3.34% | -$150.97 (-1.68%) / $89.72 / 95.5% / 4.56% | +1.39 | -0.27/+0.44 |
| ALL | V2_Actual | -$20.58 (-2.29%) / $2.84 / 96.4% / 4.19% | -$183.39 (-2.04%) / $30.90 / 95.8% / 4.19% | -0.25 | base/base |
| ALL | V2_NC_V15R | -$18.52 (-2.06%) / $12.37 / 95.8% / 4.19% | -$164.99 (-1.83%) / $109.73 / 95.3% / 4.19% | -0.22 | +0.66/+0.81 |
| ALL | V2_NC_V15H | -$18.52 (-2.06%) / $10.02 / 95.8% / 4.19% | -$164.99 (-1.83%) / $86.04 / 95.3% / 4.19% | -0.22 | +0.66/+0.81 |
| ALL | V2_NC_R2_5 | -$18.52 (-2.06%) / $2.95 / 95.8% / 4.19% | -$164.99 (-1.83%) / $24.16 / 95.3% / 4.19% | -0.22 | -/- |
| M3 | Ref_Actual | +$2.43 (+0.81%) / $3.13 / 100.0% / 2.39% | +$36.05 (+1.20%) / $30.45 / 100.0% / 2.30% | -0.39 | base/base |
| M3 | Ref_Pure_V15H | +$1.83 (+0.61%) / $3.61 / 100.0% / 2.39% | +$42.87 (+1.43%) / $27.83 / 100.0% / 2.30% | -0.82 | -0.39/+0.40 |
| M3 | V2_Actual | +$2.28 (+0.76%) / $0.00 / 100.0% / 2.39% | +$14.90 (+0.50%) / $30.90 / 100.0% / 2.79% | +0.26 | base/base |
| M3 | V2_NC_V15H | +$2.28 (+0.76%) / $3.40 / 100.0% / 2.39% | +$33.30 (+1.11%) / $28.93 / 100.0% / 2.79% | -0.35 | +0.00/+0.81 |
| M5 | Ref_Actual | +$3.14 (+1.05%) / $3.02 / 100.0% / 3.04% | +$23.99 (+0.80%) / $30.61 / 100.0% / 2.39% | +0.25 | base/base |
| M5 | Ref_Pure_V15H | +$4.61 (+1.54%) / $3.43 / 100.0% / 3.12% | +$34.09 (+1.14%) / $34.85 / 100.0% / 2.50% | +0.40 | +0.38/+0.23 |
| M5 | V2_Actual | +$1.56 (+0.52%) / $2.84 / 100.0% / 3.06% | +$9.83 (+0.33%) / $0.00 / 100.0% / 2.45% | +0.19 | base/base |
| M5 | V2_NC_V15H | +$3.62 (+1.21%) / $3.54 / 100.0% / 3.06% | +$9.83 (+0.33%) / $35.36 / 100.0% / 2.45% | +0.88 | +0.66/+0.00 |
| M4 | Ref_Actual | -$4.26 (-1.42%) / $6.18 / 98.5% / 6.02% | -$264.16 (-8.81%) / $0.00 / 94.9% / 10.06% | +7.39 | base/base |
| M4 | Ref_Pure_V15H | -$9.04 (-3.01%) / $9.04 / 96.9% / 8.06% | -$227.93 (-7.60%) / $27.04 / 95.5% / 10.18% | +4.58 | -0.35/+0.30 |
| M4 | V2_Actual | -$24.41 (-8.14%) / $0.00 / 96.4% / 9.68% | -$208.12 (-6.94%) / $0.00 / 95.8% / 9.71% | -1.20 | base/base |
| M4 | V2_NC_V15H | -$24.41 (-8.14%) / $3.08 / 95.8% / 9.68% | -$208.12 (-6.94%) / $21.75 / 95.3% / 9.71% | -1.20 | +0.00/+0.00 |

## 3. Autopsia Patas Revertidas (`CycleFlushV2`, `L2B`, `L2A`) & Duelo `V2_NoCycle_V15` vs `Ref_Pure_V15`

### 3.1 Autopsia Contrafactual `market_1m` `[COUNTERFACTUAL_E8]`
| Mecanismo | n | TP/BE/Liq/Op | Orig Net | CF Net | Delta vs Real | Fee Tkr | Incr Fund | Top Simb (Delta) |
|---|---:|---|---:|---:|---:|---:|---:|---|
| CycleFlushV2 | 7 | 1/6/0/0 | -$19.84 | +$0.62 | **+$20.46** | $1.09 | -$0.02 | DOTUSDT (+$9.29) |
| Ref L2B (>=24h) | 22 | 0/8/0/14 | -$66.73 | -$52.25 | **+$14.48** | $1.52 | -$0.66 | INJUSDT (+$15.90) |
| Ref L2A (-9.45%) | 12 | 2/4/4/2 | -$367.14 | -$332.38 | **+$34.76** | $2.20 | +$0.07 | STRKUSDT (+$34.76) |
| **TOTAL** | 41 | 3/18/4/16 | -$453.71 | -$384.02 | **+$69.69** | $4.81 | -$0.61 | - |
- **Por Brazo**: CycleFlushV2 [M3CycleV2:5 (+$18.40), M5HeavyCycleV2:2 (+$2.06)]; Ref L2B (>=24h) [M3Ref:4 (+$6.22), M4Ref:8 (-$3.31), M5HeavyRef:10 (+$11.57)]; Ref L2A (-9.45%) [M4Ref:12 (+$34.76)].

- **Patas Clave** (top `6/41` por `|Delta|`):
| Mec | Brazo:Tier | Trade | Simb (Side) | Outcome | Orig | CF | Delta |
|---|---|---|---|---|---:|---:|---:|
| cycle_v2 | M3CycleV2:Tier2000 | 513 | XLMUSDT (Long) | HIT_BE | -$5.92 | +$0.00 | +$5.92 |
| cycle_v2 | M3CycleV2:Tier1000 | 391 | DOTUSDT (Short) | HIT_BE | -$4.85 | +$0.07 | +$4.92 |
| cycle_v2 | M3CycleV2:Tier2000 | 392 | DOTUSDT (Short) | HIT_BE | -$4.30 | +$0.06 | +$4.37 |
| ref_l2b | M5HeavyRef:Tier2000 | 36 | INJUSDT (Short) | HIT_BE | -$8.97 | +$0.67 | +$9.64 |
| ref_l2b | M5HeavyRef:Tier1000 | 306 | APTUSDT (Long) | OPEN_AT_EOF | -$5.39 | -$10.99 | -$5.60 |
| ref_l2a | M4Ref:Tier2000 | 185 | STRKUSDT (Short) | HIT_LIQ | -$62.90 | -$131.31 | -$68.41 |

### 3.2 Duelo Directo `V2_NoCycle_V15` vs `Ref_Pure_V15` (`Full`, `Ex-STRK`, `Ex-THIN`) `[COUNTERFACTUAL_E8]` + `[INFERENCE]`
| Duelo | Fam/Esc | Corte | dE_MTM | dVL | t_NW6 (vs 4.18) | H1/H2 [Sign] | LOSO Peor (d$) |
|---|---|---|---:|---:|---:|---|---|
| V15_HWM | ALL/All | Full | -$29.93 | -$9.74 | -0.19 (no) | +$10.89/-$40.82 [DIFF] | STRKUSDT (+$28.24) |
| V15_HWM | ALL/All | Ex-STRK | +$28.24 | -$9.74 | +0.38 (no) | +$11.36/+$16.88 [EQ] | DOGEUSDT (-$2.98) |
| V15_HWM | ALL/All | Ex-THIN | +$11.98 | -$9.74 | +0.18 (no) | -$0.73/+$12.71 [DIFF] | DOGEUSDT (-$19.24) |
| V15_HWM | ALL/Small | Full | -$15.92 | -$6.06 | -1.13 (no) | -$13.25/-$2.66 [EQ] | STRKUSDT (+$6.28) |
| V15_HWM | ALL/Large | Full | -$14.02 | -$3.68 | -0.09 (no) | +$24.14/-$38.16 [DIFF] | DOTUSDT (+$44.93) |
| V15_HWM | M3/All | Full | -$9.12 | +$0.89 | -0.33 (no) | -$1.27/-$7.85 [EQ] | SUIUSDT (+$1.74) |
| V15_HWM | M3/All | Ex-STRK | -$9.12 | +$0.89 | -0.33 (no) | -$1.27/-$7.85 [EQ] | SUIUSDT (+$1.74) |
| V15_HWM | M5/All | Full | -$25.25 | +$0.61 | -0.41 (no) | +$7.74/-$32.99 [DIFF] | DOTUSDT (+$32.24) |
| V15_HWM | M5/All | Ex-STRK | -$25.25 | +$0.61 | -0.41 (no) | +$7.74/-$32.99 [DIFF] | DOTUSDT (+$32.24) |
| V15_HWM | M4/All | Full | +$4.44 | -$11.25 | +0.03 (no) | +$4.42/+$0.02 [EQ] | 1000PEPEUSDT (-$19.24) |
| V15_HWM | M4/All | Ex-STRK | +$62.61 | -$11.25 | +1.11 (no) | +$4.89/+$57.72 [EQ] | 1000PEPEUSDT (+$38.93) |
| V15_HWM | M4/All | Ex-THIN | +$46.35 | -$11.25 | +1.39 (no) | -$7.20/+$53.55 [DIFF] | 1000PEPEUSDT (+$22.67) |
| V15_RAW | ALL/All | Full | -$29.93 | -$13.96 | -0.19 (no) | +$10.89/-$40.82 [DIFF] | STRKUSDT (+$28.24) |
| V15_RAW | ALL/All | Ex-STRK | +$28.24 | -$13.96 | +0.38 (no) | +$11.36/+$16.88 [EQ] | DOGEUSDT (-$2.98) |
| V15_RAW | ALL/All | Ex-THIN | +$11.98 | -$13.96 | +0.18 (no) | -$0.73/+$12.71 [DIFF] | DOGEUSDT (-$19.24) |
| V15_RAW | M4/All | Full | +$4.44 | -$15.47 | +0.03 (no) | +$4.42/+$0.02 [EQ] | 1000PEPEUSDT (-$19.24) |
| V2NC_vs_NoV_H | ALL/All | Full | +$4.83 | +$8.14 | +0.03 (no) | -$17.30/+$22.13 [DIFF] | DOGEUSDT (-$26.39) |
| V2NC_vs_NoV_H | ALL/All | Ex-STRK | +$28.24 | +$8.14 | +0.38 (no) | +$11.36/+$16.88 [EQ] | DOGEUSDT (-$2.98) |
| V2NC_vs_NoV_H | ALL/All | Ex-THIN | +$11.98 | +$8.14 | +0.18 (no) | -$0.73/+$12.71 [DIFF] | DOGEUSDT (-$19.24) |
| V2NC_vs_NoV_H | M4/All | Full | +$39.20 | +$6.64 | +0.22 (no) | -$23.77/+$62.97 [DIFF] | 1000PEPEUSDT (+$15.51) |

### 3.3 Diferenciales Pareados Clave (`ALL / All`, orden `|t_NW6|`) `[INFERENCE]`
| Comparacion | dE_MTM Full | Ex-STRK | dVL | Tkr Saved | t_NW6 | H1/H2 | LOSO Peor (d$) |
|---|---:|---:|---:|---:|---:|---|---|
| V2_NOCYCLE_V15_HWM_vs_V2_ACTUAL | +$20.46 | +$20.46 | +$62.31 | +$1.09 | +0.86 | DIFF | DOTUSDT (+$11.17) |
| V2_NOCYCLE_V15_RAW_vs_V2_ACTUAL | +$20.46 | +$20.46 | +$88.36 | +$1.09 | +0.86 | DIFF | DOTUSDT (+$11.17) |
| REF_PURE_V15_HWM_vs_REF_ACTUAL | +$49.24 | +$14.48 | +$32.42 | +$3.72 | +0.38 | DIFF | STRKUSDT (+$14.48) |
| REF_PURE_V15_RAW_vs_REF_ACTUAL | +$49.24 | +$14.48 | +$62.69 | +$3.72 | +0.38 | DIFF | STRKUSDT (+$14.48) |
| REF_NOVAULT_V15_HWM_vs_REF_ACTUAL | +$14.48 | +$14.48 | +$14.54 | +$3.72 | +0.25 | DIFF | INJUSDT (-$1.42) |
| REF_NOVAULT_V15_RAW_vs_REF_ACTUAL | +$14.48 | +$14.48 | +$60.27 | +$3.72 | +0.25 | DIFF | INJUSDT (-$1.42) |

## 4. Analisis de Riesgo `Vault 1/5 WIN` (`V15_RAW` vs `V15_HWM` vs `PCT20` vs `Option A+` vs `R2-D1`) & `[MODEL_PROXY]`

### 4.1 Mecanismos de Boveda (`ALL` y `M4` estres) `[EMPIRICAL_REAL_90H]` / `[COUNTERFACTUAL_E8]`
| Fam | Mecanismo | VL (%W0) | VL/dia | VL_surv_liq | minOpW% | WinDep (Avg) | Skip<W0 (n/$) | DD_Op% |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ALL | Ref_Actual | $73.38 (0.74%) | $19.56 | $0.00 | 94.9% | 12 ($6.11) | 0/$0.00 | 1.04% |
| ALL | Ref_Pure_V15R | $136.07 (1.37%) | $36.28 | $66.35 | 95.5% | 776 ($0.18) | 0/$0.00 | 2.16% |
| ALL | Ref_Pure_V15H | $105.80 (1.07%) | $28.21 | $36.08 | 95.5% | 656 ($0.16) | 120/$30.27 | 2.16% |
| ALL | Ref_Pure_P20H | $102.25 (1.03%) | $27.26 | $35.13 | 95.5% | 3316 ($0.03) | 596/$28.59 | 2.16% |
| ALL | Ref_Act_R2_5 | $27.11 (0.27%) | $7.23 | $0.00 | 94.4% | 51 ($0.53) | 0/$0.00 | 1.05% |
| ALL | V2_NC_V15R | $122.10 (1.23%) | $32.55 | $50.88 | 95.3% | 654 ($0.19) | 0/$0.00 | 2.15% |
| ALL | V2_NC_V15H | $96.06 (0.97%) | $25.61 | $24.83 | 95.3% | 503 ($0.19) | 151/$26.05 | 2.15% |
| ALL | V2_NC_P20H | $90.16 (0.91%) | $24.04 | $22.62 | 95.3% | 2538 ($0.04) | 753/$30.68 | 2.15% |
| ALL | V2_NC_R2_5 | $27.11 (0.27%) | $7.23 | $16.19 | 95.3% | 51 ($0.53) | 0/$0.00 | 2.15% |
| M4 | Ref_Actual | $6.18 (0.19%) | $1.65 | $0.00 | 94.9% | 4 ($1.54) | 0/$0.00 | 5.19% |
| M4 | Ref_Pure_V15R | $66.35 (2.01%) | $17.69 | $66.35 | 95.5% | 410 ($0.16) | 0/$0.00 | 6.42% |
| M4 | Ref_Pure_V15H | $36.08 (1.09%) | $9.62 | $36.08 | 95.5% | 290 ($0.12) | 120/$30.27 | 6.42% |
| M4 | V2_NC_V15R | $50.88 (1.54%) | $13.57 | $50.88 | 95.3% | 292 ($0.17) | 0/$0.00 | 6.44% |
| M4 | V2_NC_V15H | $24.83 (0.75%) | $6.62 | $24.83 | 95.3% | 141 ($0.18) | 151/$26.05 | 6.44% |
- **V15_HWM vs 20% (`PCT20_HWM`) vs `Option A+` vs `R2-D1`**: `V15_HWM` agrupa 1/5 WIN (5x menos depositos que `PCT20_HWM` a tasa 20%, con piso `OpW>=W_0`); `Option A+` (`Ref_Actual`) barre excedente libre; `R2-D1` barre `0-open` con $0 fee taker. CV: Ref_Pure_V15H=0.558, Ref_Pure_P20H=0.580, V2_NC_V15H=0.569, V2_NC_P20H=0.586. M3: V15H VL=$32.33 vs P20H=$30.60; M5: V15H VL=$38.90 vs P20H=$36.94.

### 4.2 Descapitalizacion Pasiva (`OpW < W_0`): `V15_RAW` vs `V15_HWM` `[EXACT_REACCOUNTING_E8]` / `[COUNTERFACTUAL_E8]`
- **Hallazgo**: `decap_v15_raw=True` (`36` casos `<100% W_0` bajo `V15_RAW`); peor `minOpW%`: `V15_RAW=93.35%` vs `V15_HWM=94.66%`. Audit: `decapitalization_detected_v15_raw=True, v15_raw_worst_min_opw_pct=93.35, v15_raw_worst_portfolio=M4Ref|Tier1000|REF_NOVAULT_V15_RAW, v15_hwm_worst_min_opw_pct=94.66`.
| Portafolio | Rama | RAW minOpW% | RAW OpW | HWM minOpW% | HWM OpW | HWM Skip (n/$) | VL_surv_liq |
|---|---|---:|---:|---:|---:|---:|---:|
| M4Ref|Tier1000 | Ref_NoV | **93.35%** | $943.48 | 94.66% | $959.08 | 63/$15.59 | $0.00 |
| M4Ref|Tier2000 | Ref_NoV | **94.49%** | $1,918.14 | 95.59% | $1,947.06 | 68/$28.92 | $0.00 |
| M4FortressV3|Tier2000 | V2_NC | **95.26%** | $1,991.56 | 95.26% | $2,007.92 | 46/$16.36 | $13.37 |
| M4Ref|Tier2000 | Ref_Pure | **95.48%** | $2,007.82 | 95.48% | $2,025.55 | 43/$17.73 | $18.52 |
| M4FortressV3|Tier1000 | V2_NC | **95.52%** | $1,000.15 | 95.52% | $1,007.48 | 39/$7.33 | $8.38 |

### 4.3 Cota de Re-Sizing Compuesto (`clip = 21/64 * OpW`) `[MODEL_PROXY]`
- **Restriccion `[MODEL_PROXY]`**: Escalado lineal de `clip` con `OpW`; **ZERO fills L2 FIFO sinteticos** y sin alterar cola real de libro.
| Fam | Variante | E_MTM Exacto | Proxy dE_MTM | E_MTM + Proxy | minOpW% |
|---|---|---:|---:|---:|---:|
| ALL | Ref_NoV_V15H | -$188.34 | -$3.31 | -$191.65 | 94.7% |
| ALL | Ref_Pure_V15R | -$153.58 | -$7.91 | -$161.49 | 95.5% |
| ALL | Ref_Pure_V15H | -$153.58 | -$9.74 | -$163.32 | 95.5% |
| ALL | V2_NC_V15R | -$183.51 | +$3.62 | -$179.89 | 95.3% |
| ALL | V2_NC_V15H | -$183.51 | +$2.28 | -$181.24 | 95.3% |
| M3 | Ref_Pure_V15H | +$44.70 | -$1.01 | +$43.69 | 100.0% |
| M3 | V2_NC_V15H | +$35.58 | -$0.40 | +$35.18 | 100.0% |
| M5 | Ref_Pure_V15H | +$38.70 | -$1.20 | +$37.50 | 100.0% |
| M5 | V2_NC_V15H | +$13.45 | +$0.66 | +$14.11 | 100.0% |
| M4 | Ref_Pure_V15H | -$236.97 | -$7.54 | -$244.51 | 95.5% |
| M4 | V2_NC_V15H | -$232.54 | +$2.02 | -$230.52 | 95.3% |

## 5. Recomendacion Fria de Arquitectura `VORTEX-ALFA-4.4` (Corte `432h` `2027-01-11 01:01 CLT`) & CLI Verbatim

- **Freeze `sniper-tokio-4` `[INFERENCE]`**: Zero-touch en produccion hasta `2027-01-11 01:01 CLT` (`432h`); prohibido promover variantes en `STAGE1_EXPLORATORY_90H` (`K=0`).
- **Arquitectura Condicional `432h` `[INFERENCE]`**: (1) **Descartar `V15_RAW`** (descapitalizacion pasiva `OpW < W_0` en `M4`). (2) **Evaluar `Simple + V15_HWM` (piso `OpW >= W_0`)** junto a `PCT20_HWM` y `R2-D1` (0-open, $0 fee taker); apagar `CycleFlushV2`/`L2B` evita comisiones taker destructivas, mientras `L2A (-9.45%)` queda condicionado a cola extrema (`STRKUSDT`) en OOS ciego.
- **Gate Ciego `432h`**: Promover solo si `|t_NW(lag=6)| >= 4.1806` en `Full`, `Ex-STRK` y `Ex-THIN`, mismo signo `H1/H2`, `LOSO` consistente, `minOpW >= 100% W_0` y `drift_e8 == 0`.

### Comando CLI Verbatim Reutilizable (`90h` / `168h` / `432h`)
- **Artefactos**: `vault=data_local/audit_v431_90h/vault_v4_168h` | `json=data_local/audit_v431_90h/lab_v44_vault15_simple_90h_results.json` | `md=DOCS/LAB_V44_VAULT15_SIMPLE_90H_REPORT.md`.

```powershell
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_90h/vault_v4_168h --out-json data_local/audit_v431_90h/lab_v44_vault15_simple_90h_results.json --out-md DOCS/LAB_V44_VAULT15_SIMPLE_90H_REPORT.md --stage-label STAGE1_EXPLORATORY_90H
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_vault15_simple_168h_results.json --out-md DOCS/LAB_V44_VAULT15_SIMPLE_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H
python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --out-json data_local/audit_v431_432h/lab_v44_vault15_simple_432h_results.json --out-md DOCS/LAB_V44_VAULT15_SIMPLE_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H
```
