# VORTEX-ALFA-4.3 Track B Deep Report (`v4_run_1797297307911698424`)

- Window: `98.17h` (`p=1..5890`) | `K_budget=8` | `oos_split_pulse=5890`
- Multiple Testing: `M_cum_research=391->399` (`t_crit(391)=4.2097`, `t_crit(399)=4.2142`, Monday proj `401 -> 4.2154`)
- Integrity: `portfolios=44/44`, `drift=0`, `gaps=0`, `corrupt=0`, `future_dropped=0`, `non_finite=0`
- Tags: `[EMPIRICAL_REAL_98H]` `[COUNTERFACTUAL_E8_DIRECT]` `[BOUNDED_1M_PROXY_V41]` `[MANSKI_CENSORED_BOUNDS]` `[PLACEBO_500X]`

## 1. Block 0: 96.13h -> 98.17h Delta (`K=0`) `[EMPIRICAL_REAL_98H]`
- Pulses: `96h=1..5768` -> `98h=1..5890` | `M3_zero_liqs_98h=True`

| Cohort | 96h EqMTM($) | 98h EqMTM($) | dEqMTM($) | dRealized($) | duPnL($) | dTrades | dLiq(dNeff) | dFlush |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `All-11` | 30968.23 | 30682.67 | -285.55 | -130.92 | -154.63 | +1098 | +2(+1) | +0 |
| `F3` | 5594.34 | 5594.72 | +0.38 | +64.92 | -64.54 | +297 | +0(+0) | +0 |
| `M3` | 9292.21 | 9198.92 | -93.29 | +26.72 | -120.01 | +176 | +0(+0) | +0 |
| `CycleV1` | 8206.90 | 8124.95 | -81.95 | +39.26 | -121.20 | +270 | +1(+1) | +0 |
| `CycleV2` | 8315.98 | 8237.04 | -78.93 | +44.21 | -123.15 | +273 | +1(+1) | +0 |
| `Ref` | 8851.01 | 8725.95 | -125.05 | -279.31 | +154.26 | +258 | +0(+0) | +0 |
| `Small` | 2545.94 | 2502.16 | -43.78 | -14.36 | -29.42 | +532 | +0(+0) | +0 |
| `Large` | 28422.29 | 28180.52 | -241.77 | -116.56 | -125.21 | +566 | +2(+1) | +0 |

- New Liquidations (`p>5768`): **2**; New CycleFlushes: **0**
  - Liq: `M1_CycleV1/Tier1000` `RIVERUSDT Short` `p=5856` `net=$-11.40` `neff=NEFF_020`
  - Liq: `M1_CycleV2/Tier1000` `RIVERUSDT Short` `p=5856` `net=$-11.40` `neff=NEFF_020`

| Critical Group | 96h Open | 98h Open | Fates (open/liq/tp/prune/flush/oth) | Min dLiq 96h->98h | 96h uPnL($) | 98h uPnL($) | 98h Real($) |
|---|---:|---:|---|---|---:|---:|---:|
| `AAVEUSDT Short` | 12 | 12 | `12/0/0/0/0/0` | `2.02%->3.58%` | -290.87 | -262.90 | +0.00 |
| `UNIUSDT Short` | 16 | 16 | `16/0/0/0/0/0` | `2.03%->0.85%` | -323.27 | -362.21 | +0.00 |
| `M3 LINKUSDT Short` | 12 | 12 | `12/0/0/0/0/0` | `2.23%->1.39%` | -369.28 | -391.44 | +0.00 |

## 2. Master 8-Candidate Evaluation (`F3` Primary + Cross-Cohort)
Tags: `[COUNTERFACTUAL_E8_DIRECT]` `[MANSKI_CENSORED_BOUNDS]` `[BOUNDED_1M_PROXY_V41]` `[PLACEBO_500X]`

| Cand | Act | Liq(Neff) | TPSac% | Base MTM($) | Manski [Pes,Opt]($) | Base Real($) | S25 MTM($) | S50 MTM($) | Ex-EDEN($) | LOSO Min($) (Sym) | H1/H2 | Placebo p(z) | V4.1 42h($) | Verdict |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---|---|---|
| `M1_CD_4H` | 237 | 5(2) | 3.41% | +59.13 | `[+59.13,+59.13]` | +59.13 | +59.13 | +59.13 | +60.87 | `-6.35(RIVERUSDT)` | `-21.68/+80.81(H1_NEG_H2_POS)` | `0.7026(-0.69)` | `+400.65` | `WATCH_CONDITIONAL` |
| `M1_CD_6H` | 310 | 5(2) | 4.47% | +49.85 | `[+49.85,+49.85]` | +49.85 | +49.85 | +49.85 | +55.99 | `-12.96(RIVERUSDT)` | `-25.72/+75.56(H1_NEG_H2_POS)` | `0.8443(-1.04)` | `+371.86` | `FALSADO_SCAR_LOCK` |
| `M2_CAP_SIDE_4` | 1061 | 11(6) | 15.04% | +197.01 | `[+162.43,+301.30]` | +163.00 | +197.01 | +197.01 | +197.36 | `+17.06(1000PEPEUSDT)` | `+234.21/-37.20(H1_POS_H2_NEG)` | `0.2116(+0.77)` | `+796.29` | `FALSADO_SCAR_LOCK` |
| `M2_CAP_SIDE_3` | 2418 | 16(8) | 34.47% | +278.36 | `[+112.77,+710.09]` | +115.20 | +278.36 | +278.36 | +314.08 | `+75.00(FILUSDT)` | `+350.58/-72.22(H1_POS_H2_NEG)` | `0.2754(+0.62)` | `+1398.23` | `FALSADO_SCAR_LOCK` |
| `M3_FAST_DROP_500_15M` | 267 | 14(4) | 3.55% | +201.48 | `[+183.56,+235.48]` | +183.77 | +193.02 | +184.56 | +60.14 | `+60.14(EDENUSDT)` | `+103.99/+97.48(BOTH_POS)` | `0.0439(+1.68)` | `+955.24` | `PASS_PREREG_TRACK_B_5890` |
| `M3_SILENT_GRINDER_945` | 13 | 7(3) | 0.03% | +143.69 | `[+127.25,+151.47]` | +127.35 | +139.27 | +134.85 | +143.69 | `+9.88(ENAUSDT)` | `+3.96/+139.72(BOTH_POS)` | `0.0898(+1.22)` | `N/A_42H` | `WATCH_CONDITIONAL` |
| `M4_VET_ZOMBIE_48H_945` | 15 | 2(1) | 0.09% | +44.88 | `[-145.38,+122.01]` | -144.29 | +36.31 | +27.74 | +44.88 | `-46.68(1000PEPEUSDT)` | `+0.00/+44.88(BOTH_POS)` | `1.0000(+0.00)` | `N/A_42H` | `FALSADO_SCAR_LOCK` |
| `M5_COMBO_CD4H_FAST500` | 345 | 14(4) | 4.71% | +206.47 | `[+188.55,+240.47]` | +188.76 | +199.13 | +191.80 | +65.13 | `+65.13(EDENUSDT)` | `+103.98/+102.49(BOTH_POS)` | `0.5529(-0.33)` | `+1013.23` | `FALSADO_SCAR_LOCK` |

### Cohort Comparison: `dedup_ex_v2` (5 arms) & `All_Cycle_Fortress` (8 arms)
| Cand | dedup Base MTM($) | dedup Real($) | dedup Liq | dedup TPSac% | dedup S25($) | AllCF Base MTM($) | AllCF Real($) | AllCF Liq | AllCF TPSac% | AllCF S25($) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_CD_4H` | +76.58 | +76.58 | 9 | 4.03% | +76.58 | +234.43 | +234.43 | 14 | 4.07% | +234.43 |
| `M1_CD_6H` | +36.16 | +36.16 | 9 | 5.87% | +36.16 | +163.98 | +163.98 | 14 | 6.10% | +163.98 |
| `M2_CAP_SIDE_4` | +535.72 | +463.81 | 21 | 14.11% | +535.72 | +874.23 | +716.87 | 32 | 13.82% | +874.23 |
| `M2_CAP_SIDE_3` | +871.01 | +378.24 | 33 | 32.80% | +871.01 | +1537.93 | +646.44 | 52 | 32.50% | +1537.93 |
| `M3_FAST_DROP_500_15M` | +613.42 | +591.97 | 38 | 5.20% | +588.18 | +945.98 | +920.78 | 61 | 5.66% | +905.65 |
| `M3_SILENT_GRINDER_945` | +346.17 | +207.89 | 14 | 0.07% | +333.87 | +490.17 | +229.94 | 21 | 0.08% | +470.59 |
| `M4_VET_ZOMBIE_48H_945` | +135.34 | -454.84 | 4 | 0.06% | +113.36 | +235.09 | -756.10 | 6 | 0.05% | +200.92 |
| `M5_COMBO_CD4H_FAST500` | +602.11 | +580.65 | 38 | 6.69% | +579.11 | +1056.04 | +1030.84 | 62 | 7.15% | +1019.06 |

## 3. Mechanistic & Stress Diagnostics
### 3.1 Break-Even Derivation (`BE_500`, `BE_945`)
- F3 Calib: `mean_liq_loss=1931.6bps` (`n=40`), `mean_tp_gain=11.6bps` (`n=6711`)
| Scenario | L500 Base | L500 S25 | L500 S50 | L945 Base | L945 S25 | L945 S50 |
|---|---:|---:|---:|---:|---:|---:|
| `theo_5x_1944_5` | 26.43% | 27.71% | 28.99% | 49.18% | 50.46% | 51.74% |
| `theo_5x_2000_13` | 25.76% | 27.00% | 28.24% | 47.86% | 49.11% | 50.35% |
| `empirical_f3` | 26.61% | 27.90% | 29.19% | 49.51% | 50.80% | 52.09% |
| `prompt_ref` | 26.43% | 27.71% | 28.99% | 47.86% | 49.14% | 50.42% |

| Cut Rule | Key | n_cuts | Saved Liqs | Emp P(Liq\|trig) | BE_Base | Edge vs BE |
|---|---|---:|---:|---:|---:|---:|
| `M3_FAST_DROP_500_15M` | `BE_500` | 27 | 11 | 40.74% | 26.61% | `+14.13pp` |
| `M3_SILENT_GRINDER_945` | `BE_945` | 13 | 7 | 53.85% | 49.51% | `+4.33pp` |
| `M4_VET_ZOMBIE_48H_945` | `BE_945` | 15 | 2 | 13.33% | 49.51% | `-36.18pp` |

### 3.2 WITH vs WITHOUT 4h Cooldown & False Alarm Asymmetry (`Small` vs `Large`)
| Cand | F3 WithCD MTM($) | F3 NoCD MTM($) | All NoCD MTM($) | Small/Large MTM($) | Small FA($) / Saved($) | Large FA($) / Saved($) | Large Gap Before->After($) | FAA Ratio (Small/Large) |
|---|---:|---:|---:|---|---|---|---|---|
| `M1_CD_4H` | +59.13 | N/A | N/A | `+27.71/+31.42` | `4.16/31.86` | `37.44/65.68` | `-242.41->-210.99` | `N/A` |
| `M1_CD_6H` | +49.85 | N/A | N/A | `+26.31/+23.54` | `5.55/31.86` | `46.25/65.68` | `-242.41->-218.88` | `N/A` |
| `M2_CAP_SIDE_4` | +197.01 | N/A | N/A | `+54.24/+142.77` | `20.53/51.21` | `173.40/289.56` | `-242.41->-99.64` | `N/A` |
| `M2_CAP_SIDE_3` | +278.36 | N/A | N/A | `+61.71/+216.65` | `56.19/78.54` | `355.62/420.75` | `-242.41->-25.76` | `N/A` |
| `M3_FAST_DROP_500_15M` | +201.48 | +160.21 | +504.61 | `+39.48/+162.00` | `11.18/49.05` | `88.07/244.11` | `-242.41->-80.41` | `0.02/0.02` |
| `M3_SILENT_GRINDER_945` | +143.69 | +143.69 | +491.31 | `-0.85/+144.53` | `9.37/3.96` | `0.00/144.53` | `-242.41->-97.88` | `2.36/0.00` |
| `M4_VET_ZOMBIE_48H_945` | +44.88 | +44.88 | +235.09 | `-9.20/+54.08` | `9.48/0.00` | `78.68/91.56` | `-242.41->-188.33` | `0.00/0.43` |
| `M5_COMBO_CD4H_FAST500` | +206.47 | +160.21 | +504.61 | `+43.96/+162.51` | `6.70/49.05` | `87.56/244.11` | `-242.41->-79.90` | `0.01/0.01` |

### 3.3 Microstructure & CycleFlush Routing (`Route_Gc` vs `Route_LiqDebt`)
- `M3_SILENT_GRINDER_945`: `dedup_300s_gap=300s`, `raw_bb=36`, `clusters_300s=0`, `uid_dups=0` | `f3_native(n=7, MTM=$+78.23)` vs `f3_tier_expanded(n=13, MTM=$+143.69)`
- `M4_VET_ZOMBIE_48H_945`: `be_decay>=48h F3=13 (All=33)`, `amputated F3=6 (All=14)`, `proxy_1m_F3=15`

| Cand | Base Elig/Gc/Lred/DebtAfter/VLock+ | Route_Gc Elig/Gc/Lred/DebtAfter/VLock+ | Route_LiqDebt Elig/Gc/Lred/DebtAfter/VLock+ | CF Drift |
|---|---|---|---|---:|
| `M1_CD_4H` | `0/1217.49/682.35/1507.80/0.00` | `0/1175.89/665.52/1507.80/0.00` | `0/1175.89/665.52/1507.80/0.00` | 0 |
| `M1_CD_6H` | `0/1217.49/682.35/1507.80/0.00` | `0/1165.69/665.52/1507.80/0.00` | `0/1165.69/665.52/1507.80/0.00` | 0 |
| `M2_CAP_SIDE_4` | `0/1217.49/682.35/1507.80/0.00` | `2/1023.57/526.20/1220.14/0.00` | `2/1023.57/526.20/1220.14/0.00` | 0 |
| `M2_CAP_SIDE_3` | `0/1217.49/682.35/1507.80/0.00` | `4/805.78/372.15/1236.10/0.00` | `4/805.78/372.15/1236.10/0.00` | 0 |
| `M3_FAST_DROP_500_15M` | `0/1217.49/682.35/1507.80/0.00` | `0/1008.41/666.74/1507.80/0.00` | `0/1173.44/666.74/1672.83/0.00` | 0 |
| `M3_SILENT_GRINDER_945` | `0/1217.49/682.35/1507.80/0.00` | `2/1061.52/666.02/1468.89/0.00` | `2/1217.49/666.02/1600.08/0.00` | 0 |
| `M4_VET_ZOMBIE_48H_945` | `0/1217.49/682.35/1507.80/0.00` | `0/876.68/493.18/1507.80/0.00` | `2/1214.69/493.18/1594.81/0.00` | 0 |
| `M5_COMBO_CD4H_FAST500` | `0/1217.49/682.35/1507.80/0.00` | `0/1013.40/666.74/1507.80/0.00` | `0/1156.77/666.74/1651.17/0.00` | 0 |

## 4. Gates `G1..G7`, Pre-Registration Act & `SCAR-LOCK`
| Cand | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Drift | Verdict | Notes |
|---|---|---|---|---|---|---|---|---:|---|---|
| `M1_CD_4H` | PASS | PASS | PASS | FAIL | FAIL | FAIL | PASS | 0 | `WATCH_CONDITIONAL` | `H1_NEG_WARN:G4,G5,G6` |
| `M1_CD_6H` | PASS | PASS | FAIL | FAIL | FAIL | FAIL | PASS | 0 | `FALSADO_SCAR_LOCK` | `G3,G4,G5,G6` |
| `M2_CAP_SIDE_4` | PASS | PASS | FAIL | PASS | FAIL | FAIL | PASS | 0 | `FALSADO_SCAR_LOCK` | `G3,G5,G6` |
| `M2_CAP_SIDE_3` | PASS | PASS | FAIL | PASS | FAIL | FAIL | PASS | 0 | `FALSADO_SCAR_LOCK` | `G3,G5,G6` |
| `M3_FAST_DROP_500_15M` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | 0 | `PASS_PREREG_TRACK_B_5890` | `ALL_PASS` |
| `M3_SILENT_GRINDER_945` | PASS | PASS | PASS | PASS | PASS | FAIL | N/A_42H | 0 | `WATCH_CONDITIONAL` | `G6` |
| `M4_VET_ZOMBIE_48H_945` | FAIL | FAIL | PASS | FAIL | PASS | FAIL | N/A_42H | 0 | `FALSADO_SCAR_LOCK` | `G1,G2,G4,G6` |
| `M5_COMBO_CD4H_FAST500` | PASS | PASS | FAIL | PASS | PASS | FAIL | PASS | 0 | `FALSADO_SCAR_LOCK` | `G3,G6` |

### Pre-Registration Act (`PASS_PREREG_TRACK_B_5890`, `oos_split_pulse=5890`)
- `M3_FAST_DROP_500_15M`: `param_sha256=566bae3249ed4df8dd5af0a3d9235b448fa574a93cd3521c3d7ab7ce3c5bd727`

### Conditional Watch (`WATCH_CONDITIONAL` — Not Pre-Registered)
- `M1_CD_4H` (fails `G4,G5,G6`): `param_sha256=b42dc744cd9c18cc45d4cf6bae4cf8222261814bc734bdd20c5f80a3c47ccfd7`
- `M3_SILENT_GRINDER_945` (fails `G6`): `param_sha256=4601df83bfed7ce91ce61bcc28367dc7c4b6bdf3d70dbbf43b99f759580de93f`

### `SCAR-LOCK` Registry
| Cand | Failed Gates | Empirical Reason |
|---|---|---|
| `M1_CD_6H` | `G3,G4,G5,G6` | `MTM=$+49.85, ExEDEN=$+55.99, LOSO=$-12.96, p=0.8443` |
| `M2_CAP_SIDE_4` | `G3,G5,G6` | `MTM=$+197.01, ExEDEN=$+197.36, LOSO=$+17.06, p=0.2116` |
| `M2_CAP_SIDE_3` | `G3,G5,G6` | `MTM=$+278.36, ExEDEN=$+314.08, LOSO=$+75.00, p=0.2754` |
| `M4_VET_ZOMBIE_48H_945` | `G1,G2,G4,G6` | `MTM=$+44.88, ExEDEN=$+44.88, LOSO=$-46.68, p=1.0000` |
| `M5_COMBO_CD4H_FAST500` | `G3,G6` | `MTM=$+206.47, ExEDEN=$+65.13, LOSO=$+65.13, p=0.5529` |

## 5. Code Provenance (`formula -> file:line`)
| Formula | Function | File:Line |
|---|---|---|
| V4.2.1 Vault Snapshot Loader | `load_v421_snapshot` | `loader_deep.py:304` |
| Block 0 (96->98h) Delta | `compute_block0_delta` | `loader_deep.py:332` |
| M1/M2 Entry Cooldown & Cap | `evaluate_m1_m2` | `mod_m1_m2_entry.py:145` |
| Break-Even Liq Prob (BE) | `break_even_prob_bps` | `mod_m3_m4_intratrade.py:16` |
| Intra-Trade Cut E8 Simulator | `simulate_cut_e8` | `mod_m3_m4_intratrade.py:61` |
| M3/M4/M5 Intra-Trade Evaluator | `evaluate_m3_m4` | `mod_m3_m4_intratrade.py:291` |
| Holm Critical z Bisection | `t_crit_holm` | `mod_accounting_stats.py:25` |
| CycleFlush Route_Gc/LiqDebt E8 | `simulate_cycle_flush_e8` | `mod_accounting_stats.py:86` |
| Placebo 500x Stratified Perm | `run_placebo_500x` | `mod_accounting_stats.py:151` |
| Candidate LOSO & G1-G7 Gates | `aggregate_candidate` | `mod_accounting_stats.py:268` |
