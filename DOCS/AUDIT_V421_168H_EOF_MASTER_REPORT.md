# VORTEX-ALFA-4.2.1 168.00h EOF Forensic Master Audit

- **Schema / Tags**: `audit_v421_168h_eof_v1` | [EMPIRICAL_REAL_168H] [COUNTERFACTUAL_E8] [BOUNDED_OHLC_1M_PROXY] [BOUNDED_L5_PROXY_FROM_V5] [DIAG_SENSITIVITY_K0]
- **Invariants**: `max_abs_drift_e8=0`, `non_finite=0`

## Epistemic Budget (SCAR-LOCK `alpha=0.01`)

| Stage | M_cum | Delta_K | t_crit | Scope |
|---|---|---|---|---|
| Live EOF (`M_cum_live`) | `329` | 0 | `4.1705` | Baseline live 168h |
| Prev Research (`M_cum_prev`) | `413` | 0 | `4.2220` | Prior V4.3 pre-EOF budget |
| +Track A Blind (`p=4321..10079`) | `415` | `+2` | `4.2231` | `CPE_L1_COLLAPSE`, `CPE_COMBO_L1_FLOW` |
| +Track B Blind (`p>5890`) | `416` | `+1` | `4.2236` | `M3_FAST_DROP_500_15M` |
| Block 2 Forensics (`K=0`) | `416` | `+0` | `4.2236` | M3/M3_11, H43-09, NW-1h, sprExp, H43-03 |
| +Block 3 Cycles (`K=5`) | `421` | `+5` | `4.2263` | 9 configs (5 `K=1` + 4 `K=0` diag) |

## Block 0: EOF Integrity & 44-Portfolio Scoreboard `[EMPIRICAL_REAL_168H]`

| Check | Observed Value |
|---|---|
| `run_id` / Parity | `v4_run_1797297307911698424` / `summary_parity=True`, `portfolios=44/44` |
| Conservation & EOS | `drift=0`, `eos_open=0`, `eos_upnl=0.00`, `eos_trades=270` (`pre_eos_open=270`) |
| Data Cleanliness | `corrupt=0`, `non_finite=0`, `mkt_gaps=0`, `reg_gaps=0`, `future_bb_drop=0` |
| Span & Disk | `pulses=10079` (`1..10079`), `dur=167.97h/167.98h`, `disk=942.36 MiB (0.9203 GiB)` |
| Feeder & Liqs | `reconnects=70` (`19/50/1`, `health=10079`), `liqs_pm60s=0/227` (`n_eff900=32`, `n_eff1800=32`) |

### Frozen Research Script SHA-256

| Path | SHA-256 |
|---|---|
| `scripts/research/lab_v43_antiliq/__init__.py` | `ef918b96f721b70ebde12f76d78a2b4dd6bd582d4bf74c8852b37ff2f8c7e28a` |
| `scripts/research/lab_v43_antiliq/common_antiliq.py` | `68935d9c669aaff5642a82baef933da25cf7237842f2f7aa8c2388c29ac83aee` |
| `scripts/research/lab_v43_antiliq/mod_1a_a24_post_release.py` | `8947d86b1b6f1597f38cfb155f1ac96da69ecad76d9e65ec95db9efaa14c60f6` |
| `scripts/research/lab_v43_antiliq/mod_1b_cpe_1hz_e8.py` | `7d3c0cdfdc094e5cfa0daefcd3aee40f4124c68b55d774d2536a7ae1231b9e82` |
| `scripts/research/lab_v43_antiliq/mod_1c_systemic_beta.py` | `ec431c1cd39f434b37aec7c8a6de675276b4985a0d4d2970e5c9206ef2fea64f` |
| `scripts/research/lab_v43_antiliq/mod_1d_preregister_eval.py` | `d97b87025f4128503ced325c0542663b50a542517cee704bdf52248b758695d4` |
| `scripts/research/lab_v43_antiliq/mod_h43_09_realism.py` | `3bb6614f6fff3135998c3be160191d8e0644d9fda0d9b6e569d5ad2c7f0cbeb5` |
| `scripts/research/lab_v43_antiliq/mod_report_md.py` | `2d7a087de0344e94ba2f7631d36cf756fba5a8b23759dea18762e4443135c568` |
| `scripts/research/lab_v43_antiliq_runner.py` | `fcc6e0a575f35b75259ef702424ca86e6e2566f27db8b9c2da79197eec08345b` |
| `scripts/research/lab_v43_iso_deep/__init__.py` | `9bcedd3249ed12690019eb34757cdf8cebebe1f8d90128821ac5141e94dd98bd` |
| `scripts/research/lab_v43_iso_deep/loader_deep.py` | `1772a7f20bcfdab831578dca812948e1c3ccccf09a6da35ed4520d4136aa2770` |
| `scripts/research/lab_v43_iso_deep/mod_accounting_stats.py` | `6377ee1a323fc3fed38544a5cd44290d4c06609d21aacbb73a79d5d99f5455e5` |
| `scripts/research/lab_v43_iso_deep/mod_m1_m2_entry.py` | `d30a9dcd0089b7e2d6daa044aed9a8a135d2aa87e5d9b1319f3514b8277e3a61` |
| `scripts/research/lab_v43_iso_deep/mod_m3_m4_intratrade.py` | `6e67fe5b5ce21bc6522065a4a30559dfcd33af38497e2a5df3d787da1df21b5c` |
| `scripts/research/lab_v43_iso_deep/mod_report_deep.py` | `169c6d690103c736c9ec4053e4d428a05855a6d58f498a0fa8f4c96f50e3a117` |
| `scripts/research/lab_v43_iso_deep_runner.py` | `621203638c995865dafe0473e8049535caeb5c06fc876b95c397a528d2ec90ca` |

### 44-Portfolio EOF Scoreboard ($)

| Arm | Tier | Eq_MTM | Delta% | RealNet | EOS_PnL | VL | Debt(A/P/O) | Liqs | n_eff | Fl | Tr | WR% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1_Ref | Tier100 | 39.96 | -60.04% | -60.04 | -3.06 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2635 | 97.61% |
| M1_Ref | Tier200 | 63.87 | -68.06% | -136.13 | -6.51 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2538 | 97.08% |
| M1_Ref | Tier1000 | 787.77 | -21.22% | -212.23 | -27.90 | 10.07 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2635 | 95.83% |
| M1_Ref | Tier2000 | 1689.27 | -15.54% | -310.73 | -51.33 | 21.78 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2650 | 95.28% |
| M1_CycleV1 | Tier100 | 61.35 | -38.65% | -38.65 | -13.27 | 0.00 | 62.98/17.76/45.22 | 12 | 12 | 1 | 1638 | 98.11% |
| M1_CycleV1 | Tier200 | 164.25 | -17.88% | -35.75 | -9.14 | 0.00 | 101.63/60.03/41.60 | 11 | 11 | 2 | 1994 | 97.19% |
| M1_CycleV1 | Tier1000 | 665.12 | -33.49% | -334.88 | -46.50 | 0.00 | 550.48/223.80/326.68 | 13 | 13 | 2 | 1863 | 95.76% |
| M1_CycleV1 | Tier2000 | 1466.90 | -26.65% | -533.10 | -236.45 | 0.00 | 765.85/266.68/499.17 | 10 | 10 | 1 | 2034 | 94.84% |
| M1_CycleV2 | Tier100 | 61.35 | -38.65% | -38.65 | -13.27 | 0.00 | 62.98/17.76/45.22 | 12 | 12 | 1 | 1638 | 98.11% |
| M1_CycleV2 | Tier200 | 164.25 | -17.88% | -35.75 | -9.14 | 0.00 | 101.63/60.03/41.60 | 11 | 11 | 2 | 1994 | 97.19% |
| M1_CycleV2 | Tier1000 | 665.79 | -33.42% | -334.21 | -46.51 | 0.00 | 550.48/224.45/326.03 | 13 | 13 | 2 | 1863 | 95.81% |
| M1_CycleV2 | Tier2000 | 1612.04 | -19.40% | -387.96 | -181.28 | 17.67 | 799.67/333.13/466.54 | 10 | 10 | 2 | 2202 | 94.73% |
| M1_FortressV3 | Tier100 | 61.39 | -38.61% | -38.61 | -10.56 | 0.00 | 57.49/20.37/37.12 | 10 | 10 | 1 | 1483 | 97.77% |
| M1_FortressV3 | Tier200 | 138.63 | -30.69% | -61.37 | -16.21 | 0.00 | 101.44/39.08/62.36 | 10 | 10 | 1 | 1481 | 97.30% |
| M1_FortressV3 | Tier1000 | 807.01 | -19.30% | -192.99 | -66.23 | 0.00 | 417.10/182.87/234.23 | 10 | 10 | 1 | 1890 | 96.24% |
| M1_FortressV3 | Tier2000 | 1753.70 | -12.32% | -246.30 | -196.46 | 0.00 | 620.13/328.17/291.96 | 8 | 8 | 1 | 1948 | 94.30% |
| M3_Ref | Tier100 | 88.38 | -11.62% | -11.62 | -4.37 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 442 | 96.61% |
| M3_Ref | Tier200 | 177.33 | -11.33% | -22.67 | -7.65 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 437 | 96.34% |
| M3_Ref | Tier1000 | 915.54 | -8.45% | -84.46 | -33.90 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 462 | 95.67% |
| M3_Ref | Tier2000 | 1842.45 | -7.88% | -157.55 | -40.45 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 426 | 94.60% |
| M3_CycleV1 | Tier100 | 101.47 | +1.47% | +1.47 | -8.48 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 374 | 98.13% |
| M3_CycleV1 | Tier200 | 203.87 | +1.94% | +3.87 | -15.89 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 381 | 97.64% |
| M3_CycleV1 | Tier1000 | 1024.87 | +2.49% | +24.87 | -67.08 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 390 | 97.44% |
| M3_CycleV1 | Tier2000 | 2042.18 | +2.11% | +42.18 | -109.87 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 348 | 96.84% |
| M3_CycleV2 | Tier100 | 101.47 | +1.47% | +1.47 | -8.48 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 374 | 98.13% |
| M3_CycleV2 | Tier200 | 203.87 | +1.94% | +3.87 | -15.89 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 381 | 97.64% |
| M3_CycleV2 | Tier1000 | 1024.87 | +2.49% | +24.87 | -67.08 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 390 | 97.44% |
| M3_CycleV2 | Tier2000 | 2042.18 | +2.11% | +42.18 | -109.87 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 348 | 96.84% |
| M4_Ref | Tier100 | 51.12 | -48.88% | -48.88 | -4.76 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2010 | 97.36% |
| M4_Ref | Tier200 | 115.17 | -42.41% | -84.83 | -6.33 | 0.00 | 0.00/0.00/0.00 | 0 | 0 | 0 | 1964 | 97.15% |
| M4_Ref | Tier1000 | 819.04 | -18.10% | -180.96 | -25.79 | 20.28 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2146 | 96.55% |
| M4_Ref | Tier2000 | 1725.81 | -13.71% | -274.19 | -69.78 | 40.37 | 0.00/0.00/0.00 | 0 | 0 | 0 | 2132 | 95.59% |
| M4_CycleV1 | Tier100 | 78.94 | -21.06% | -21.06 | -5.51 | 0.00 | 44.37/23.85/20.52 | 8 | 8 | 1 | 1403 | 98.08% |
| M4_CycleV1 | Tier200 | 162.62 | -18.69% | -37.38 | -4.37 | 0.00 | 89.69/45.86/43.83 | 8 | 8 | 1 | 1469 | 97.62% |
| M4_CycleV1 | Tier1000 | 740.15 | -25.98% | -259.85 | -43.25 | 0.00 | 476.04/218.22/257.83 | 9 | 9 | 1 | 1624 | 96.31% |
| M4_CycleV1 | Tier2000 | 1599.69 | -20.02% | -400.31 | -90.36 | 0.00 | 749.61/360.84/388.78 | 9 | 9 | 1 | 1584 | 95.45% |
| M4_CycleV2 | Tier100 | 78.94 | -21.06% | -21.06 | -5.51 | 0.00 | 44.37/23.85/20.52 | 8 | 8 | 1 | 1403 | 98.08% |
| M4_CycleV2 | Tier200 | 162.62 | -18.69% | -37.38 | -4.37 | 0.00 | 89.69/45.86/43.83 | 8 | 8 | 1 | 1469 | 97.62% |
| M4_CycleV2 | Tier1000 | 740.15 | -25.98% | -259.85 | -43.25 | 0.00 | 476.04/218.22/257.83 | 9 | 9 | 1 | 1624 | 96.31% |
| M4_CycleV2 | Tier2000 | 1599.69 | -20.02% | -400.31 | -90.36 | 0.00 | 749.61/360.84/388.78 | 9 | 9 | 1 | 1584 | 95.45% |
| M4_FortressV3 | Tier100 | 83.32 | -16.68% | -16.68 | -19.06 | 0.00 | 31.27/0.00/31.27 | 6 | 6 | 0 | 1098 | 98.27% |
| M4_FortressV3 | Tier200 | 175.83 | -12.08% | -24.17 | -36.59 | 0.00 | 52.86/0.00/52.86 | 6 | 6 | 0 | 1147 | 97.73% |
| M4_FortressV3 | Tier1000 | 622.83 | -37.72% | -377.17 | -51.91 | 0.00 | 511.12/149.92/361.21 | 9 | 9 | 1 | 1310 | 95.57% |
| M4_FortressV3 | Tier2000 | 1568.42 | -21.58% | -431.58 | -88.58 | 0.00 | 743.40/322.94/420.46 | 8 | 8 | 1 | 1432 | 94.69% |

### Cohort Totals ($)

| Cohort | n | W0 | Eq_MTM | Delta% | RealNet | EOS_PnL | VL | Debt(A/P/O) | Liq(n_eff) | Fl | Tr | WR% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| All-11 | 44 | 36300 | 30295.45 | -16.54% | -6004.55 | -2012.60 | 110.18 | 8249.95/3544.54/4705.41 | 227(32) | 27 | 62638 | 96.53% |
| M1_All | 16 | 13200 | 10202.63 | -22.71% | -2997.37 | -933.82 | 49.52 | 4191.86/1774.14/2417.72 | 130(26) | 17 | 32486 | 96.37% |
| M3_All | 12 | 9900 | 9768.50 | -1.33% | -131.50 | -489.00 | 0.00 | 0.00/0.00/0.00 | 0(0) | 0 | 4753 | 96.89% |
| M4_All | 16 | 13200 | 10324.33 | -21.79% | -2875.67 | -589.78 | 60.65 | 4058.09/1770.40/2287.70 | 97(16) | 10 | 25399 | 96.68% |
| Ref | 12 | 9900 | 8315.70 | -16.00% | -1584.30 | -281.82 | 92.51 | 0.00/0.00/0.00 | 0(0) | 0 | 20477 | 96.47% |
| CycleV1 | 12 | 9900 | 8311.41 | -16.05% | -1588.59 | -650.17 | 0.00 | 2840.66/1217.04/1623.62 | 80(30) | 10 | 15102 | 96.68% |
| CycleV2 | 12 | 9900 | 8457.22 | -14.57% | -1442.78 | -595.01 | 17.67 | 2874.48/1284.14/1590.34 | 80(31) | 11 | 15270 | 96.65% |
| F3 | 8 | 6600 | 5211.13 | -21.04% | -1388.87 | -485.60 | 0.00 | 2534.81/1043.36/1491.46 | 67(22) | 6 | 11789 | 96.32% |
| Small8 | 16 | 2400 | 2004.16 | -16.49% | -395.84 | -195.74 | 0.00 | 840.39/354.46/485.93 | 110(22) | 12 | 19727 | 97.73% |
| Large8 | 16 | 24000 | 19975.59 | -16.77% | -4024.41 | -1535.04 | 17.67 | 7409.56/3190.08/4219.48 | 117(26) | 15 | 22434 | 95.54% |

### Scale Inversion (`Small8` vs `Large8` & Ref vs Cycle/F3, $)

| Arm | Small Eq (Δ%/vsRef) | Large Eq (Δ%/vsRef) | All Eq (Δ%/vsRef$) | Liqs/Fl/VL$ |
|---|---|---|---|---|
| M1_Ref | 103.83 (-65.39%/0.00%) | 2477.04 (-17.43%/0.00%) | 2580.87 (-21.79%/0.00) | 0/0/31.85 |
| M1_CycleV1 | 225.59 (-24.80%/+40.59%) | 2132.02 (-28.93%/-11.50%) | 2357.62 (-28.56%/-223.25) | 46/6/0.00 |
| M1_CycleV2 | 225.59 (-24.80%/+40.59%) | 2277.83 (-24.07%/-6.64%) | 2503.43 (-24.14%/-77.44) | 46/7/17.67 |
| M1_FortressV3 | 200.02 (-33.33%/+32.06%) | 2560.71 (-14.64%/+2.79%) | 2760.72 (-16.34%/+179.86) | 38/4/0.00 |
| M4_Ref | 166.30 (-44.57%/0.00%) | 2544.85 (-15.17%/0.00%) | 2711.14 (-17.84%/0.00) | 0/0/60.65 |
| M4_CycleV1 | 241.55 (-19.48%/+25.09%) | 2339.84 (-22.01%/-6.83%) | 2581.39 (-21.78%/-129.75) | 34/4/0.00 |
| M4_CycleV2 | 241.55 (-19.48%/+25.09%) | 2339.84 (-22.01%/-6.83%) | 2581.39 (-21.78%/-129.75) | 34/4/0.00 |
| M4_FortressV3 | 259.15 (-13.62%/+30.95%) | 2191.25 (-26.96%/-11.79%) | 2450.40 (-25.75%/-260.74) | 29/2/0.00 |
| M3_Ref | 265.71 (-11.43%/0.00%) | 2757.98 (-8.07%/0.00%) | 3023.70 (-8.37%/0.00) | 0/0/0.00 |
| M3_CycleV1 | 305.35 (+1.78%/+13.21%) | 3067.05 (+2.24%/+10.30%) | 3372.40 (+2.19%/+348.70) | 0/0/0.00 |
| M3_CycleV2 | 305.35 (+1.78%/+13.21%) | 3067.05 (+2.24%/+10.30%) | 3372.40 (+2.19%/+348.70) | 0/0/0.00 |

### Splits (`EDEN vs Ex-EDEN` & `Long vs Short`, `drift=0`, $)

| Cohort | EDEN (Tr/L/EOS Net) | Ex-EDEN (Tr/L/EOS Net) | TotalNet | Drift |
|---|---|---|---|---|
| All-11 | 18789/94/31 (-1940.81) | 43849/133/239 (-4063.73) | -6004.55 | 0 |
| F3 | 2812/21/8 (-316.39) | 8977/46/44 (-1072.48) | -1388.87 | 0 |
| Cycle_Fortress | 11738/94/24 (-1358.24) | 30423/133/177 (-3062.01) | -4420.25 | 0 |
| M3_CycleV1 | 0/0/0 (0.00) | 1493/0/24 (+72.40) | +72.40 | 0 |

| Cohort | Long (Tr/L/EOS Net) | Short (Tr/L/EOS Net) | TotalNet | Drift |
|---|---|---|---|---|
| All-11 | 31979/55/193 (+508.53) | 30659/172/77 (-6513.07) | -6004.55 | 0 |
| F3 | 6149/9/40 (+297.95) | 5640/58/12 (-1686.83) | -1388.87 | 0 |
| M3_CycleV1 | 902/0/11 (+156.07) | 591/0/13 (-83.67) | +72.40 | 0 |
| M4_CycleV2 | 3278/10/20 (+153.66) | 2802/24/5 (-872.27) | -718.61 | 0 |
| M4_FortressV3 | 2667/4/20 (+117.65) | 2320/25/10 (-967.24) | -849.60 | 0 |

### Spotlight & V1 vs V2 Duel ($)

| Spotlight | Tr | Net($) | Liqs | EOS | Exit Reasons |
|---|---|---|---|---|---|
| m3_linkusdt_short | 79 | -286.92 | 0 | 12 | EndOfStreamMtm:12(-252.57), PruneEmergency:6(-43.04), TakeProfitSv:61(+8.69) |
| m3_solusdt_short | 175 | -114.70 | 0 | 4 | EndOfStreamMtm:4(-106.25), PruneAntiStub:6(-2.06), PruneEmergency:2(-28.93), TakeProfitSv:163(+22.55) |
| iotx_eden_algo_longs_all11 | 11571 | -784.38 | 38 | 58 | CycleFlushV1:12(-42.62), CycleFlushV2:10(-30.89), EndOfStreamMtm:58(-862.84), IsolatedLiquidation:38(-897.29), PruneAntiStub:201(-50.39), PruneEmergency:75(-944.99), TakeProfitSv:11177(+2044.63) |
| iotx_eden_algo_longs_f3 | 2077 | -72.22 | 4 | 18 | CycleFlushV1:4(-28.88), EndOfStreamMtm:18(-318.31), IsolatedLiquidation:4(-81.15), PruneAntiStub:48(-17.74), TakeProfitSv:2003(+373.87) |

| Fam | Tier | EqV1($) | EqV2($) | V2-V1($) | Fl1/2 | VL1/VL2($) | L1/2 |
|---|---|---|---|---|---|---|---|
| M1 | Tier100 | 61.35 | 61.35 | 0.00 | 1/1 | 0.00/0.00 | 12/12 |
| M1 | Tier200 | 164.25 | 164.25 | 0.00 | 2/2 | 0.00/0.00 | 11/11 |
| M1 | Tier1000 | 665.12 | 665.79 | +0.67 | 2/2 | 0.00/0.00 | 13/13 |
| M1 | Tier2000 | 1466.90 | 1612.04 | +145.14 | 1/2 | 0.00/17.67 | 10/10 |
| M1 | Total | 2357.62 | 2503.43 | +145.81 | 6/7 | 0.00/17.67 | 46/46 |
| M3 | Tier100 | 101.47 | 101.47 | 0.00 | 0/0 | 0.00/0.00 | 0/0 |
| M3 | Tier200 | 203.87 | 203.87 | 0.00 | 0/0 | 0.00/0.00 | 0/0 |
| M3 | Tier1000 | 1024.87 | 1024.87 | 0.00 | 0/0 | 0.00/0.00 | 0/0 |
| M3 | Tier2000 | 2042.18 | 2042.18 | 0.00 | 0/0 | 0.00/0.00 | 0/0 |
| M3 | Total | 3372.40 | 3372.40 | 0.00 | 0/0 | 0.00/0.00 | 0/0 |
| M4 | Tier100 | 78.94 | 78.94 | 0.00 | 1/1 | 0.00/0.00 | 8/8 |
| M4 | Tier200 | 162.62 | 162.62 | 0.00 | 1/1 | 0.00/0.00 | 8/8 |
| M4 | Tier1000 | 740.15 | 740.15 | 0.00 | 1/1 | 0.00/0.00 | 9/9 |
| M4 | Tier2000 | 1599.69 | 1599.69 | 0.00 | 1/1 | 0.00/0.00 | 9/9 |
| M4 | Total | 2581.39 | 2581.39 | 0.00 | 4/4 | 0.00/0.00 | 34/34 |
| AGG | All12 | 8311.41 | 8457.22 | +145.81 | 10/11 | 0.00/17.67 | 80/80 |

## Block 1: Track A Blind (`K=2`), Track B (`K=1`) & Watch (`K=0`)

### Track A Blind OOS (`p=4321..10079`, `K=2`)

- **Overall Track A**: `FALSADO_SCAR_LOCK` (`k_track_a_frozen=2`, runner `k_prereg_v2=3`: Runner k_prereg_v2=3 reflects DEV trades resolved post-72h pushing CPE_DEAD_BOUNCE_945>0; frozen 72h budget is K_track_a=2.)

| Rule | Trig(L/TP/O/Op) | P(Liq|res) vs 47.86% | F3 Real/MTM/Pes($) | Taker0/5/10($) | Ex-EDEN($) | LOSO_min($) | TP_Sac% | Verdict |
|---|---|---|---|---|---|---|---|---|
| `CPE_L1_COLLAPSE` | 29 (7/3/9/10) | 36.84% (>47.86%=False) | -169.72 / -62.66 / -169.68 | -60.13/-62.66/-65.20 | -38.03 | -94.23 (Ex-STRK) | 0.0481% | FALSADO_SCAR_LOCK |
| `CPE_COMBO_L1_FLOW` | 19 (6/3/6/4) | 40.00% (>47.86%=False) | -115.72 / -88.14 / -115.67 | -86.88/-88.14/-89.39 | -63.51 | -88.14 (Ex-RIVER) | 0.0481% | FALSADO_SCAR_LOCK |

### Track B `M3_FAST_DROP_500_15M` (`K_blind=1`, `[BOUNDED_OHLC_1M_PROXY]`)

| Win | Mode | Fric | F3 (Cuts/Liq/dMTM$/PLiq%) | dedup_ex_v2 | all_cf |
|---|---|---|---|---|---|
| Blind(p>5890) | Taker_Pure | Base | 5/0/-49.47/0.00% | 9/0/-85.16/0.00% | 14/0/-128.37/0.00% |
| Blind(p>5890) | Taker_Pure | Stress_25 | 5/0/-51.71/0.00% | 9/0/-89.05/0.00% | 14/0/-134.20/0.00% |
| Blind(p>5890) | Taker_Pure | Stress_50 | 5/0/-53.95/0.00% | 9/0/-92.93/0.00% | 14/0/-140.02/0.00% |
| Blind(p>5890) | MakerFirst15s_Taker[PROXY] | Base | 5/0/-56.32/0.00% | 9/0/-98.22/0.00% | 14/0/-147.69/0.00% |
| Blind(p>5890) | MakerFirst15s_Taker[PROXY] | Stress_25 | 5/0/-57.72/0.00% | 9/0/-101.04/0.00% | 14/0/-151.95/0.00% |
| Blind(p>5890) | MakerFirst15s_Taker[PROXY] | Stress_50 | 5/0/-59.13/0.00% | 9/0/-103.86/0.00% | 14/0/-156.20/0.00% |
| Blind(p>5890) | Maker_100pct | Base | 5/0/-49.16/0.00% | 9/0/-84.62/0.00% | 14/0/-127.56/0.00% |
| Full(168h) | Taker_Pure | Base | 31/17/+203.17/45.16% | 87/44/+611.95/40.23% | 144/70/+933.82/38.19% |
| Full(168h) | Taker_Pure | Stress_25 | 31/17/+193.89/45.16% | 87/44/+583.80/40.23% | 144/70/+888.18/38.19% |
| Full(168h) | Taker_Pure | Stress_50 | 31/17/+184.62/45.16% | 87/44/+555.65/40.23% | 144/70/+842.54/38.19% |
| Full(168h) | MakerFirst15s_Taker[PROXY] | Base | 31/17/+184.26/45.16% | 87/44/+572.90/40.23% | 144/70/+878.72/38.19% |
| Full(168h) | MakerFirst15s_Taker[PROXY] | Stress_25 | 31/17/+177.59/45.16% | 87/44/+558.97/40.23% | 144/70/+859.24/38.19% |
| Full(168h) | MakerFirst15s_Taker[PROXY] | Stress_50 | 31/17/+170.92/45.16% | 87/44/+545.04/40.23% | 144/70/+839.76/38.19% |
| Full(168h) | Maker_100pct | Base | 31/17/+204.47/45.16% | 87/44/+615.89/40.23% | 144/70/+940.21/38.19% |

| Win | P(Liq|trig) vs BE | Ex-EDEN($) | LOSO_min($) | TP_Sac(G/ExE) | H1/H2($) | Placebo 500x | Verdict |
|---|---|---|---|---|---|---|---|
| Blind(p>5890) | 0.00% (BE 26.43/28.22%) | -44.21 (Mk15s -51.10) | -49.47 (1000PEPEUSDT) | 0.497%/0.453% | -44.21/-5.26 | p=0.4870 z=1.03 (243/500) | FALSADO_SCAR_LOCK |
| Full(168h) | 45.16% (BE 26.43/28.22%) | +67.10 (Mk15s +67.42) | +67.10 (EDENUSDT) | 2.519%/0.533% | +222.75/-19.58 | p=0.0319 z=1.81 (15/500) | FALSADO_SCAR_LOCK |

| Win | CarveOut Mode | Elig | G_c($) | Debt0($) | Paid($) | Debt1($) | dVL($) | Ret($) | Drift |
|---|---|---|---|---|---|---|---|---|---|
| Blind(p>5890) | Baseline | 8 | 589.37 | 1491.46 | 574.16 | 917.29 | 7.60 | 7.60 | 0 |
| Blind(p>5890) | Route_LiqDebt | 8 | 587.28 | 1538.84 | 577.34 | 961.50 | 4.97 | 4.97 | 0 |
| Full(168h) | Baseline | 8 | 589.37 | 1491.46 | 574.16 | 917.29 | 7.60 | 7.60 | 0 |
| Full(168h) | Route_LiqDebt | 8 | 536.47 | 1673.52 | 533.26 | 1140.27 | 1.61 | 1.61 | 0 |

### `WATCH_CONDITIONAL` (`K=0`)

| Win | SilentGrinder945 Cohort | Cuts | Liqs | dMTM Base/S25/S50($) | TP_Sac% |
|---|---|---|---|---|---|
| Blind(p>5890) | f3_native | 3 | 0 | +2.92 / +2.72 / +2.52 | 0.000% |
| Blind(p>5890) | f3_tier_expanded | 9 | 0 | +42.56 / +39.27 / +35.98 | 0.000% |
| Blind(p>5890) | dedup_ex_v2_native | 6 | 0 | -0.03 / -1.58 / -3.12 | 0.000% |
| Blind(p>5890) | all_cf_native | 8 | 0 | +1.87 / +0.19 / -1.49 | 0.000% |
| Full(168h) | f3_native | 13 | 6 | +149.25 / +144.87 / +140.49 | 0.009% |
| Full(168h) | f3_tier_expanded | 27 | 10 | +254.44 / +244.60 / +234.76 | 0.018% |
| Full(168h) | dedup_ex_v2_native | 28 | 12 | +225.26 / +214.24 / +203.23 | 0.031% |
| Full(168h) | all_cf_native | 41 | 18 | +358.16 / +341.94 / +325.72 | 0.037% |

| Win | M1_CD_4H Cohort | Vetoes | Liqs | dMTM($) | Ex-EDEN($) | TP_Sac% |
|---|---|---|---|---|---|---|
| Blind(p>5890) | F3 | 110 | 0 | -24.85 | -14.77 | 2.357% |
| Blind(p>5890) | dedup_ex_v2 | 170 | 0 | -24.31 | N/A | 1.785% |
| Blind(p>5890) | all_cf | 245 | 0 | -30.90 | N/A | 1.686% |
| Full(168h) | F3 | 498 | 5 | +21.89 | +33.71 | 4.308% |
| Full(168h) | dedup_ex_v2 | 1157 | 9 | +21.02 | N/A | 4.358% |
| Full(168h) | all_cf | 1790 | 14 | +160.51 | N/A | 4.285% |

## Block 2: M3/M3_11 Autopsy, H43-09 L5, NW-1h, VolCap, sprExp & H43-03

### M3 12-Symbol Attribution & M3_11 Ex-PENDLE (`LOSO_min=$+7.38 ex-DOGEUSDT`)

| Symbol | M3_CycleV1 (Tr/L/EOS Net$) | M3_CycleV2 | M3_Ref |
|---|---|---|---|
| LINKUSDT | 24/0/4 (-109.45) | 24/0/4 (-109.45) | 88/0/4 (-56.49) |
| SOLUSDT | 64/0/2 (-48.78) | 64/0/2 (-48.78) | 90/0/0 (-13.64) |
| XLMUSDT | 38/0/0 (+9.64) | 38/0/0 (+9.64) | 40/0/0 (+12.93) |
| NEARUSDT | 72/0/4 (+11.74) | 72/0/4 (+11.74) | 144/0/0 (-137.80) |
| XRPUSDT | 114/0/0 (+13.10) | 114/0/0 (+13.10) | 132/0/0 (+19.44) |
| ADAUSDT | 52/0/0 (+18.96) | 52/0/0 (+18.96) | 52/0/0 (+18.34) |
| PENDLEUSDT | 268/0/3 (+20.38) | 268/0/3 (+20.38) | 297/0/2 (+12.49) |
| DOTUSDT | 182/0/3 (+20.81) | 182/0/3 (+20.81) | 190/0/4 (-106.50) |
| SUIUSDT | 147/0/2 (+24.77) | 147/0/2 (+24.77) | 139/0/4 (-20.87) |
| AVAXUSDT | 189/0/4 (+26.18) | 189/0/4 (+26.18) | 195/0/4 (+28.88) |
| UNIUSDT | 163/0/2 (+40.41) | 163/0/2 (+40.41) | 209/0/0 (-78.38) |
| DOGEUSDT | 180/0/0 (+44.63) | 180/0/0 (+44.63) | 191/0/0 (+45.29) |

| M3_11 Tier | Tr | Liqs | EOS | Net($) | Delta% |
|---|---|---|---|---|---|
| Tier100 | 299 | 0 | 6 | -0.27 | -0.27% |
| Tier200 | 306 | 0 | 6 | +0.54 | +0.27% |
| Tier1000 | 317 | 0 | 5 | +13.84 | +1.38% |
| Tier2000 | 303 | 0 | 4 | +37.90 | +1.90% |
| TOTAL | 1225 | 0 | 21 | +52.02 | +1.58% |

- **M3_11 11-Coin LOSO ($)**: `ADAUSDT:+33.06, AVAXUSDT:+25.84, DOGEUSDT:+7.38, DOTUSDT:+31.21, LINKUSDT:+161.47, NEARUSDT:+40.28, SOLUSDT:+100.80, SUIUSDT:+27.24, UNIUSDT:+11.61, XLMUSDT:+42.37, XRPUSDT:+38.92`

### H43-09 L5 Realism `[BOUNDED_L5_PROXY_FROM_V5]` ($)

| Slice | BaseTr | BaseNet($) | <1s Excl | Ex-1s Tr(Net$) | Cap100%(Clip) | Cap20%(Clip) |
|---|---|---|---|---|---|---|
| M3 | 1493 | +72.40 | 25 (+4.46) | 1468 (+67.94) | +67.38 (7) | +57.97 (58) |
| M3_11 | 1225 | +52.02 | 21 (+4.25) | 1204 (+47.77) | +47.77 (0) | +47.77 (0) |
| M4_F3 | 4987 | -849.60 | 139 (+27.19) | 4848 (-876.79) | -782.95 (110) | -474.86 (793) |
| M4_V1 | 6080 | -718.61 | 242 (+36.33) | 5838 (-754.94) | -670.99 (110) | -390.21 (934) |
| M1_F3 | 6802 | -539.28 | 173 (+27.13) | 6629 (-566.40) | -586.77 (167) | -632.53 (924) |

- **M1_F3 5xL1 Fallback**: `ex1s_5xL1_100%=-147.99`, `20%=-166.41`

### Newey-West HAC 1h (`lag=3/6/12`) & 4h Block Bootstrap (`t_crit_329=4.1705`)

| Series | H | Net($) | Ret% | Sharpe | t_OLS | t_NW (3/6/12) | 4h Boot CI95 |
|---|---|---|---|---|---|---|---|
| M3_CycleV1 | 168 | +72.40 | +2.19% | 2.03 | 0.2818 | 0.2936/0.2909/0.2748 | [-12.94%,17.64%] P>0=0.613 |
| M3_11 | 168 | +52.02 | +1.58% | 1.59 | 0.2203 | 0.2354/0.2344/0.2224 | [-11.64%,16.03%] P>0=0.612 |
| M3_Ref | 168 | -276.30 | -8.37% | -9.87 | -1.3666 | -1.5608/-1.5516/-1.7285 | [-18.80%,2.45%] P>0=0.070 |
| M3_V1_minus_M3_Ref | 168 | +348.70 | +10.57% | 16.76 | 2.3214 | 1.9984/2.0117/1.8379 | [0.02%,20.87%] P>0=0.975 |

### `M3 Tier2000 VolCap=0` Anomaly

- **Jumps**: `M3_CycleV1|Tier100@p7966:0->235(z=6); M3_CycleV1|Tier200@p7966:0->235(z=6); M3_CycleV1|Tier1000@p7966:0->235(z=6); M3_CycleV1|Tier100@p7967:235->299(z=6); M3_CycleV1|Tier200@p7967:235->299(z=6); M3_CycleV1|Tier1000@p7967:235->299(z=6); M3_CycleV2|Tier100@p7966:0->235(z=6); M3_CycleV2|Tier200@p7966:0->235(z=6); M3_CycleV2|Tier1000@p7966:0->235(z=6); M3_CycleV2|Tier100@p7967:235->299(z=6); M3_CycleV2|Tier200@p7967:235->299(z=6); M3_CycleV2|Tier1000@p7967:235->299(z=6)` | **Events(vc/slot)**: `M3_CycleV1|Tier100:2/15, M3_CycleV1|Tier1000:0/18, M3_CycleV1|Tier200:0/15, M3_CycleV1|Tier2000:0/15, M3_CycleV2|Tier100:2/15, M3_CycleV2|Tier1000:0/18, M3_CycleV2|Tier200:0/15, M3_CycleV2|Tier2000:0/15` | **Peak sigma_60s**: `pulse_7966=170.21(NEARUSDT), pulse_7967=43.57(NEARUSDT)` | **Open@7966**: `Tier100:6, Tier200:6, Tier1000:6, Tier2000:7`
- **Proof**: At pulses 7965-7967 PENDLEUSDT sigma_60s spiked to 136.8 bps (all 12 symbols >90 bps). Tier100/200/1000 held 6 open positions (5 Shorts, 1 Long) with NO PENDLEUSDT position, so PENDLEUSDT signals passed slot/symbol checks and hit shield vol_cap (0->235->299). Tier2000 held 7 open positions (5 Shorts, 2 Longs) INCLUDING PENDLEUSDT Short (pulse 5162), so open-symbol/slot saturation gated signals before vol_cap, leaving vol_cap_vetoes=0.

### Pedido #8 `sprExp` Polarity & 1Hz Audit

- **Matched**: `479/479` (`unmatched=0`, `future_dropped=0`); **V4**: `2*floor(mid*spr/20000)/1e8` last10/first10 vs **V5**: `spread_bps` last10/first10. Global `near_liq_10pct` P50 (Liq vs TP): V4 `1.0854` vs `1.1090`, V5 `1.0813` vs `1.1058`.

| Trigger | Scope | n(Liq/TP) | r(V4,V5) | AUROC V4 | AUROC V5 | imbMean | imbP90 | basisAdv |
|---|---|---|---|---|---|---|---|---|
| near_liq_10pct | global | 372(110/84) | 0.9994 | 0.4321 | 0.4252 | 0.6121 | 0.5886 | 0.4943 |
| near_liq_10pct | ex_eden | 230(69/45) | 0.9997 | 0.3005 | 0.2957 | 0.6815 | 0.6544 | 0.5948 |
| near_liq_10pct | h1_le_5040 | 196(66/51) | 0.9994 | 0.4290 | 0.4174 | 0.6459 | 0.6049 | 0.5850 |
| near_liq_10pct | h2_gt_5040 | 176(44/33) | 0.9995 | 0.4704 | 0.4704 | 0.5090 | 0.5944 | 0.3760 |
| all_triggers | global | 479(217/84) | 0.9994 | 0.4210 | 0.4107 | 0.5803 | 0.6009 | 0.4373 |
| all_triggers | ex_eden | 294(133/45) | 0.9996 | 0.3393 | 0.3268 | 0.6231 | 0.6431 | 0.5429 |
| all_triggers | h1_le_5040 | 250(120/51) | 0.9994 | 0.3636 | 0.3542 | 0.6085 | 0.6273 | 0.4722 |
| all_triggers | h2_gt_5040 | 229(97/33) | 0.9995 | 0.5311 | 0.5217 | 0.5086 | 0.5867 | 0.3768 |

### H43-03 (`-945 bps`, BE `47.86%`) Resolution

| Cohort | Scope | Cross | L/TP/Fl/EOS(<10%DLiq) | P(Liq)% | Manski Bounds | Verdict |
|---|---|---|---|---|---|---|
| F3 | global | 154 | 67/44/18/22(<10:14) | 43.51% | [43.51%,57.79%] | CENSORED_STRADDLES_BE |
| F3 | ex_eden | 110 | 46/32/15/16(<10:8) | 41.82% | [41.82%,56.36%] | CENSORED_STRADDLES_BE |
| Cycle_Fortress | global | 547 | 227/166/71/76(<10:43) | 41.50% | [41.50%,55.39%] | CENSORED_STRADDLES_BE |
| Cycle_Fortress | ex_eden | 352 | 133/91/60/64(<10:31) | 37.78% | [37.78%,55.97%] | CENSORED_STRADDLES_BE |

## Block 3: Cycle & Escape Duel (`K_cycles=5`, `m_cum=421`, `drift=0`)

### Calibration (`BASE_V2_35` vs Live EOF `20` Portfolios, $)

| Arm | Tier | ObsEq($) | SimEq($) | Diff($) | Liq(O/S) | Fl(O/S) |
|---|---|---|---|---|---|---|
| M3_CycleV1 | Tier100 | 101.47 | 101.47 | 0.00 | 0/0 | 0/0 |
| M3_CycleV1 | Tier200 | 203.87 | 203.87 | 0.00 | 0/0 | 0/0 |
| M3_CycleV1 | Tier1000 | 1024.87 | 1024.87 | 0.00 | 0/0 | 0/0 |
| M3_CycleV1 | Tier2000 | 2042.18 | 2042.18 | 0.00 | 0/0 | 0/0 |
| M4_CycleV2 | Tier100 | 78.94 | 78.94 | 0.00 | 8/8 | 1/1 |
| M4_CycleV2 | Tier200 | 162.62 | 162.62 | 0.00 | 8/8 | 1/1 |
| M4_CycleV2 | Tier1000 | 740.15 | 740.15 | 0.00 | 9/9 | 1/1 |
| M4_CycleV2 | Tier2000 | 1599.69 | 1599.69 | 0.00 | 9/9 | 1/1 |
| M4_FortressV3 | Tier100 | 83.32 | 83.32 | 0.00 | 6/6 | 0/0 |
| M4_FortressV3 | Tier200 | 175.83 | 175.83 | 0.00 | 6/6 | 0/0 |
| M4_FortressV3 | Tier1000 | 622.83 | 622.83 | 0.00 | 9/9 | 1/1 |
| M4_FortressV3 | Tier2000 | 1568.42 | 1568.42 | 0.00 | 8/8 | 1/1 |
| M1_CycleV2 | Tier100 | 61.35 | 61.35 | 0.00 | 12/12 | 1/1 |
| M1_CycleV2 | Tier200 | 164.25 | 164.25 | 0.00 | 11/11 | 2/2 |
| M1_CycleV2 | Tier1000 | 665.79 | 665.79 | 0.00 | 13/13 | 2/2 |
| M1_CycleV2 | Tier2000 | 1612.04 | 1612.04 | 0.00 | 10/10 | 2/2 |
| M1_FortressV3 | Tier100 | 61.39 | 61.39 | 0.00 | 10/10 | 1/1 |
| M1_FortressV3 | Tier200 | 138.63 | 138.63 | 0.00 | 10/10 | 1/1 |
| M1_FortressV3 | Tier1000 | 807.01 | 807.01 | 0.00 | 10/10 | 1/1 |
| M1_FortressV3 | Tier2000 | 1753.70 | 1753.70 | 0.00 | 8/8 | 1/1 |
| TOTAL | All20 | - | - | 0.00 | 0 | 0 |

### 9-Config Cycle & Escape Duel + M3 Negative Diag ($)

| Config | K | dMTM Base/S25 | dRNet | dLiq | dFl | AmpTP(bps) | Ex-EDEN | Ex-THIN5 | LOSO_min | Sm/Lg | Plac p/z | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BASE_V2_35 | 0 | 0.00/0.00 | 0.00 | 0 | 0 | 0(0.0) | 0.00 | 0.00 | 0.00(1000PEPEUSDT) | 0.00/0.00 | 1.0000/0.00 | BASELINE_K0 |
| VALVE_40_48H | 1 | -65.95/-103.37 | +144.18 | -3 | 0 | 0(0.0) | -90.87 | -70.48 | -122.56(UNIUSDT) | -7.51/-58.44 | 0.6687/-0.32 | FALSADO_SCAR_LOCK |
| DESTRABADOR_1A1_48H_STRICT | 1 | 0.00/0.00 | 0.00 | 0 | 0 | 0(0.0) | 0.00 | 0.00 | 0.00(1000PEPEUSDT) | 0.00/0.00 | 1.0000/0.00 | FALSADO_SCAR_LOCK |
| DESTRABADOR_1A1_48H_CARVEOUT [DIAG_SENSITIVITY_K0] | 0 | -127.89/-173.68 | +191.96 | -5 | -5 | 0(0.0) | -121.57 | -57.55 | -205.68(ALGOUSDT) | -3.64/-124.26 | 0.9581/-1.80 | FALSADO_SCAR_LOCK |
| CE_P1_BE | 1 | -288.96/-341.79 | +214.77 | 3 | -3 | 316(3540.4) | -226.22 | -61.67 | -352.14(NEARUSDT) | -11.43/-277.52 | 1.0000/-9.89 | FALSADO_SCAR_LOCK |
| CE_P1_BE_2H_350 [DIAG_SENSITIVITY_K0] | 0 | -238.55/-289.74 | +265.18 | 3 | -4 | 210(2469.8) | -186.92 | -20.55 | -301.73(NEARUSDT) | -9.75/-228.80 | 1.0000/-10.26 | FALSADO_SCAR_LOCK |
| CE_P1_BE_4H_250 [DIAG_SENSITIVITY_K0] | 0 | -231.69/-284.91 | +272.04 | 3 | -4 | 173(1803.5) | -188.39 | -23.60 | -294.87(NEARUSDT) | -8.63/-223.06 | 1.0000/-8.94 | FALSADO_SCAR_LOCK |
| CE_P1_P2_MAKER100 | 1 | -429.20/-479.08 | -30.31 | 7 | -3 | 316(3536.0) | -318.47 | -122.08 | -497.40(NEARUSDT) | -33.63/-395.58 | 1.0000/-12.48 | FALSADO_SCAR_LOCK |
| CE_P1_P2_P3_WHALE | 1 | -431.46/-486.12 | +39.62 | -3 | 31 | 321(3587.3) | -187.04 | -89.64 | -533.75(1000PEPEUSDT) | -33.68/-397.78 | 1.0000/-7.67 | FALSADO_SCAR_LOCK |
| DESTRABADOR_1A1_48H_STRICT_M3_DIAG [DIAG_SENSITIVITY_K0] | 0 | -35.85/-36.98 | -40.52 | 0 | 0 | 0(0.0) | -35.85 | -35.85 | -35.85(1000PEPEUSDT) | 0.00/-35.85 | 1.0000/-2.42 | FALSADO_SCAR_LOCK |

- **P2 Maker-100 (`CE_P1_P2_MAKER100`)**: `armed=293` (orig `liq=27.99%`, `be_tp=31.40%`, `fl_eos=40.61%`), `filled=111` (orig `liq=0.00%`, `be_tp=81.08%`, `fl_eos=18.92%`).
- **P3 Whale (`CE_P1_P2_P3_WHALE`)**: `partial_flushes=46`, `reds_closed=60`, `warm_spared=344`, spared `{'CF_BE': 23, 'CF_P2_M100': 60, 'CF_P3_Whale': 4, 'EndOfStreamMtm': 30, 'IsolatedLiquidation': 49, 'PruneAntiStub': 3, 'SimEOS': 36, 'SimLiq': 11, 'SimTP': 2, 'TakeProfitSv': 126}`.
- **Destrabador**: Strict `cuts=0`/`cd4h=0` (M3 neg diag `dMTM=$-35.85`), CarveOut `cuts=21`/`cd4h=1`.

### Block 3 Per-Arm `Delta_E_MTM Base` ($)

| Config | M3_CycleV1 | M3_11 | M4_CycleV2 | M4_FortressV3 | M1_CycleV2 | M1_FortressV3 |
|---|---|---|---|---|---|---|
| BASE_V2_35 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| VALVE_40_48H | 0.00 | 0.00 | -1.57 | -68.27 | -10.13 | +14.02 |
| DESTRABADOR_1A1_48H_STRICT | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| DESTRABADOR_1A1_48H_CARVEOUT | 0.00 | 0.00 | -67.61 | -59.66 | +7.93 | -8.55 |
| CE_P1_BE | -4.02 | -4.02 | -75.72 | -93.56 | -43.36 | -72.29 |
| CE_P1_BE_2H_350 | 0.00 | 0.00 | -72.25 | -91.34 | -43.98 | -30.98 |
| CE_P1_BE_4H_250 | -3.99 | -3.99 | -70.44 | -87.00 | -41.74 | -28.52 |
| CE_P1_P2_MAKER100 | +28.05 | +30.01 | -106.91 | -114.32 | -100.17 | -135.85 |
| CE_P1_P2_P3_WHALE | +28.05 | +30.01 | -141.59 | +24.23 | -244.39 | -97.76 |
| DESTRABADOR_1A1_48H_STRICT_M3_DIAG | -35.85 | -35.85 | - | - | - | - |

## Dictamen Final Integrado Fase 4.3-C

| Dimension | Binary Verdict | Quantitative Grounding |
|---|---|---|
| H43-09 (L5 + Stat) | `PIVOT_V6_LAMBDA` | M3_11 `PASS_L5_20PCT_0_CLIPPED` (`$+47.77`, `clip=0`), `t_NW6=0.2344`, thin fail=`True` (`M4_F3=$-782.95`, `M1_5xL1=$-147.99`) |
| Cycle V1 vs V2 + Blk 3 | `CycleV2` / `BASE_V2_35` | V2-V1 M1/M3/M4: `+145.81` / `0.00` / `0.00`; passing=`[]`; rejected=`5` |
| Defense 1B | `NONE` | TrackA=`FALSADO_SCAR_LOCK`, TrackB=`FALSADO_SCAR_LOCK`, Watch K=0=`['M3_SILENT_GRINDER_945', 'M1_CD_4H']` |
| V4.3 Matrix | `PIVOT_V6_LAMBDA` | Keep `M3_11 + M5_HEAVY<=17 + M4_Control (CycleV2 BASE_V2_35, Defense=NONE)`; retire `['M1_*', 'PENDLEUSDT', 'CycleV1 (consolidate->CycleV2)']` |

- **Rationale**: M3_11 passes H43-09 L5 realism (+$47.77, 0 clipped, 0 liqs) while M1/M4 fail (-$148 to -$783); yet M3_11 t_NW=0.2344 << 4.1705 and 8/8 K>0 defenses/escapes failed SCAR-LOCK, mandating PIVOT_V6_LAMBDA for alpha while keeping M3_11+M5_HEAVY<=17+M4_Control as the only L5-valid V4.3 diagnostic baseline.
