# VORTEX-ALFA-4 Isolated Liquidation Autopsy (89h Audit)

## 1. Integrity & Zero-Peeking `[EMPIRICAL_REAL_89H]`
- Run `v4_run_1797297307911698424` | Window `12-15 01:15..12-18 18:36` UTC (89.35h, pulses `1..5361`)
- Portfolios `44/44` | `max_abs_drift_e8=0` | `pulse_gaps=0` | `corrupt=0` | `future_dropped=0` | `all_checks_pass=True`
- Zero-peeking: `k_budget_spent=0` | `thresholds_proposed=[]` | `m_cum_research_untouched=391` | `prereg_zero_peeking_pass=True`

## 2. Census, E8 Cost, Fill Ratio, Pareto & Open Risk `[EMPIRICAL_REAL_89H]`
| Cohort | Trades | Liq | Liq% | Net$ | LiqLoss$ | Fees$ | Fund$ | n_eff |
|---|---|---|---|---|---|---|---|---|
| All-11 | 38569 | 144 | 0.37% | -5004.97 | 5004.97 | 21.05 | 2.00 | 14 |
| dedup_ex_v2 | 29217 | 91 | 0.31% | -3196.27 | 3196.27 | 13.57 | 1.38 | 14 |
| F3 | 6225 | 38 | 0.61% | -1312.53 | 1312.53 | 5.74 | 0.57 | 10 |
| M1FortressV3 | 3600 | 26 | 0.72% | -774.54 | 774.54 | 3.36 | -0.08 | 10 |
| M4FortressV3 | 2625 | 12 | 0.46% | -537.99 | 537.99 | 2.38 | 0.65 | 3 |
| CycleV1 | 9329 | 53 | 0.57% | -1883.74 | 1883.74 | 7.84 | 0.81 | 14 |
| CycleV2 | 9352 | 53 | 0.57% | -1808.70 | 1808.70 | 7.48 | 0.62 | 14 |
| M3 | 3225 | 0 | 0.00% | 0.00 | 0.00 | 0.00 | 0.00 | 0 |
| Ref | 13663 | 0 | 0.00% | 0.00 | 0.00 | 0.00 | 0.00 | 0 |

### By Tier
| Tier | Trades | Liq | LiqLoss$ | Net$ |
|---|---|---|---|---|
| Tier100 | 9242 | 36 | 215.22 | -215.22 |
| Tier1000 | 9794 | 36 | 1677.03 | -1677.03 |
| Tier200 | 9148 | 38 | 398.32 | -398.32 |
| Tier2000 | 10385 | 34 | 2714.40 | -2714.40 |

### By Symbol
| Symbol | Trades | Liq | LiqLoss$ | Net$ |
|---|---|---|---|---|
| EDENUSDT | 14036 | 76 | 2630.18 | -2630.18 |
| ENAUSDT | 3007 | 24 | 856.14 | -856.14 |
| FILUSDT | 602 | 10 | 637.40 | -637.40 |
| NMRUSDT | 964 | 3 | 61.03 | -61.03 |
| RIVERUSDT | 3409 | 25 | 797.40 | -797.40 |
| STRKUSDT | 3930 | 6 | 22.82 | -22.82 |

### By Side
| Side | Trades | Liq | LiqLoss$ | Net$ |
|---|---|---|---|---|
| Long | 18564 | 28 | 666.64 | -666.64 |
| Short | 20005 | 116 | 4338.32 | -4338.32 |
- **FillRatio**: All-11(n=144: >=90%=94/65.3%, <50%=36/25.0%, p10/50/90=0.29/1.00/1.00); F3(n=38: >=90%=25/65.8%, <50%=9/23.7%, p10/50/90=0.29/1.00/1.00)
- **Pareto**: All-11(n=14/14, $5004.97: Top3/5/10=47.2/70.7/97.1%, EDEN=52.6%); F3(n=10/14, $1312.53: Top3/5/10=61.0/93.5/100.0%, EDEN=40.2%)
- **OpenExtremeRisk**: total=87(L=0/S=87,uPnL=$-2226.71), F3=23(uPnL=$-486.56), Top=[LINKUSDT/Short(n=8/f3=0,dLiq=4.97%,$-254.72), AAVEUSDT/Short(n=8/f3=2,dLiq=5.71%,$-221.65), ALGOUSDT/Short(n=20/f3=7,dLiq=5.80%,$-276.63), 1000PEPEUSDT/Short(n=6/f3=2,dLiq=7.26%,$-361.50), NMRUSDT/Short(n=3/f3=1,dLiq=7.81%,$-86.83)] | **ModA-Cons**: `all11_cohort_net_e8=-500496926046, all11_events_net_e8=-500496926046, all_equal=True, f3_cohort_net_e8=-131252980737, f3_events_net_e8=-131252980737`

## 3. Chronological `n_eff` Liquidation Events `[EMPIRICAL_REAL_89H]`
| # | LiqUTC | Sym | Side | HoldH | P | T | F3$ | All11$ | Sig60 | EntryClass | Archetype | Surf | Ref |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 12-15 05:29 | EDENUSDT | Short | 1.96 | 2 | 2 | 0.00 | 265.83 | 85.6 | EDEN_PRE_RELEASE | Hot-Entry Directional Drift | INTRA_TRADE_ONLY | PE(8)+O(75):-$26 |
| 2 | 12-15 08:44 | EDENUSDT | Long | 0.65 | 10 | 10 | 0.00 | 331.78 | 107.2 | EDEN_PRE_RELEASE | Flash Squeeze / Crash Relámpago | INTRA_TRADE_ONLY | PE(9)+O(104):-$12 |
| 3 | 12-16 03:05 | EDENUSDT | Long | 7.71 | 12 | 12 | 0.00 | 312.04 | 51.2 | EDEN_PRE_RELEASE | Calm Swan Direccional / Escalera Silenciosa | INTRA_TRADE_ONLY | PE(9)+O(163):-$62 |
| 4 | 12-16 10:21 | EDENUSDT | Short | 4.38 | 8 | 8 | 0.00 | 256.98 | 84.6 | EDEN_PRE_RELEASE | Hot-Entry Directional Drift | INTRA_TRADE_ONLY | PE(24)+O(270):-$303 |
| 5 | 12-16 17:34 | STRKUSDT | Long | 28.63 | 6 | 6 | 7.61 | 22.82 | 52.0 | POST_VOLCAP_REBOUND | Agonía Lenta / Zombi Quebrado | PRE_ENTRY_T0 | PE(19)+O(213):-$180 |
| 6 | 12-16 19:39 | EDENUSDT | Short | 1.52 | 14 | 14 | 224.13 | 560.40 | 41.4 | EDEN_POST_RELEASE | Post-Release / Aftershock | PRE_ENTRY_T0 | PE(5)+O(31):-$36 |
| 7 | 12-17 13:14 | RIVERUSDT | Short | 14.36 | 10 | 10 | 38.94 | 151.43 | 25.9 | PURE_CALM_SWAN | Agonía Lenta / Zombi Quebrado | INTRA_TRADE_ONLY | PE(4)+O(71):-$24 |
| 8 | 12-17 14:52 | ENAUSDT | Short | 21.10 | 24 | 24 | 285.38 | 856.14 | 18.8 | PURE_CALM_SWAN | Agonía Lenta / Zombi Quebrado | INTRA_TRADE_ONLY | PE(14)+O(46):-$81 |
| 9 | 12-17 16:49 | FILUSDT | Short | 22.13 | 10 | 10 | 216.45 | 637.40 | 15.8 | PURE_CALM_SWAN | Agonía Lenta / Zombi Quebrado | INTRA_TRADE_ONLY | PE(5)+O(2):-$116 |
| 10 | 12-17 19:33 | RIVERUSDT | Short | 3.19 | 10 | 10 | 209.18 | 616.57 | 32.5 | AFTERSHOCK_SAME_SYM | Post-Release / Aftershock | PRE_ENTRY_T0 | PE(4)+O(47):-$10 |
| 11 | 12-17 20:59 | NMRUSDT | Short | 17.08 | 3 | 3 | 20.34 | 61.03 | 17.3 | PURE_CALM_SWAN | Agonía Lenta / Zombi Quebrado | INTRA_TRADE_ONLY | PE(4)+O(58):-$34 |
| 12 | 12-18 11:09 | EDENUSDT | Short | 6.08 | 6 | 6 | 11.81 | 33.78 | 28.3 | EDEN_POST_RELEASE | Post-Release / Aftershock | PRE_ENTRY_T0 | PE(7)+O(111):+$3 |
| 13 | 12-18 15:57 | EDENUSDT | Short | 1.85 | 24 | 24 | 291.60 | 869.37 | 47.2 | EDEN_POST_RELEASE | Post-Release / Aftershock | PRE_ENTRY_T0 | PE(15)+O(123):-$132 |
| 14 | 12-18 16:27 | RIVERUSDT | Short | 1.90 | 5 | 5 | 7.10 | 29.41 | 31.8 | MIXED_HOT_CALM | Calm Swan Direccional / Escalera Silenciosa | INTRA_TRADE_ONLY | PE(6)+O(43):-$7 |

## 4. Entry Classification & Simpson-Matched `T_0` Features `[DIAGNOSTIC_K0_CAUSAL]`
| EntryClass | n_eff | n_eff% | F3Tr | F3Loss$ | All11Tr | All11Loss$ |
|---|---|---|---|---|---|---|
| AFTERSHOCK_SAME_SYM | 1 | 7.1% | 4 | 209.18 | 10 | 616.57 |
| EDEN_POST_RELEASE | 3 | 21.4% | 15 | 527.53 | 44 | 1463.55 |
| EDEN_PRE_RELEASE | 4 | 28.6% | 0 | 0.00 | 32 | 1166.63 |
| HOT_ENTRY | 1 | 7.1% | 0 | 0.00 | 2 | 8.11 |
| POST_VOLCAP_REBOUND | 1 | 7.1% | 2 | 7.61 | 6 | 22.82 |
| PURE_CALM_SWAN | 4 | 28.6% | 17 | 568.21 | 50 | 1727.29 |

### Matched F3 (n_liq=38, n_tp=6006)
| Feature | AUC | H1 | H2 | Stab | LiqMed | TPMed | TPp75 | TPp90 |
|---|---|---|---|---|---|---|---|---|
| adverse_l1_usd | 0.406 | 0.263 | 0.494 | NOISE | 0.38 | 0.36 | 5.08 | 7.56 |
| adverse_ofi_1m | 0.588 | 0.629 | 0.598 | STABLE_POS | 0.22 | -0.00 | 0.26 | 0.56 |
| adverse_ret_15m | 0.533 | 0.535 | 0.471 | NOISE | -3.11 | -24.13 | 48.16 | 157.24 |
| adverse_ret_1h | 0.451 | 0.244 | 0.588 | SIGN_FLIP | -66.48 | -72.72 | 61.99 | 198.29 |
| adverse_ret_4h | 0.471 | 0.183 | 0.612 | SIGN_FLIP | -65.06 | -74.34 | 113.33 | 447.87 |
| adverse_ret_6h | 0.497 | 0.256 | 0.606 | SIGN_FLIP | -33.94 | -122.17 | 156.47 | 522.98 |
| btc_adverse_ret_1h | 0.377 | 0.435 | 0.399 | STABLE_NEG | -41.33 | -12.37 | 29.10 | 79.43 |
| btc_adverse_ret_4h | 0.336 | 0.246 | 0.373 | STABLE_NEG | -136.42 | -72.63 | 72.78 | 207.23 |
| entry_sig60 | 0.427 | 0.498 | 0.378 | NOISE | 35.19 | 35.12 | 46.60 | 78.12 |
| er_2h | 0.558 | 0.759 | 0.359 | SIGN_FLIP | 0.11 | 0.10 | 0.16 | 0.22 |
| er_30m | 0.562 | 0.582 | 0.481 | NOISE | 0.22 | 0.19 | 0.31 | 0.43 |
| funding_rate_e8 | 0.699 | 0.767 | 0.514 | NOISE | 431.00 | -17598.00 | 5000.00 | 10000.00 |
| hawkes_rho | 0.487 | 0.514 | 0.563 | NOISE | 0.88 | 0.88 | 0.93 | 0.96 |
| hawkes_z_w240 | 0.490 | 0.508 | 0.590 | NOISE | 0.30 | 0.26 | 0.78 | 1.17 |
| log_l1_ratio_sym_vs_med4h | 0.422 | 0.357 | 0.488 | NOISE | -0.10 | 0.00 | 0.45 | 1.59 |
| max_abs_basis_1m_bps | 0.479 | 0.373 | 0.671 | SIGN_FLIP | 23.20 | 25.59 | 43.88 | 65.16 |
| med_2h | 0.562 | 0.542 | 0.476 | NOISE | 36.90 | 33.06 | 40.99 | 65.70 |
| med_4h | 0.583 | 0.575 | 0.606 | STABLE_POS | 37.49 | 32.39 | 40.41 | 52.56 |
| open_slots_same_side_at_entry | 0.612 | 0.608 | 0.598 | STABLE_POS | 4.00 | 3.00 | 4.00 | 4.00 |
| ratio_sig60_med4h | 0.382 | 0.481 | 0.300 | NOISE | 0.97 | 1.10 | 1.59 | 2.31 |
| spread_max_1m_bps | 0.292 | 0.423 | 0.321 | STABLE_NEG | 6.25 | 7.98 | 9.75 | 13.12 |
| universe_breadth_adverse_1h | 0.446 | 0.456 | 0.465 | STABLE_NEG | 33.33 | 37.50 | 62.50 | 83.33 |

### Matched dedup_ex_v2 (n_liq=91, n_tp=28296)
| Feature | AUC | H1 | H2 | Stab | LiqMed | TPMed | TPp75 | TPp90 |
|---|---|---|---|---|---|---|---|---|
| adverse_l1_usd | 0.461 | 0.403 | 0.469 | STABLE_NEG | 0.38 | 0.15 | 5.08 | 7.56 |
| adverse_ofi_1m | 0.565 | 0.572 | 0.626 | STABLE_POS | -0.02 | -0.01 | 0.26 | 0.56 |
| adverse_ret_15m | 0.530 | 0.495 | 0.449 | NOISE | -3.11 | -31.22 | 48.16 | 157.24 |
| adverse_ret_1h | 0.530 | 0.451 | 0.562 | SIGN_FLIP | -95.57 | -82.95 | 61.99 | 198.29 |
| adverse_ret_4h | 0.599 | 0.454 | 0.604 | SIGN_FLIP | 319.96 | -91.88 | 113.33 | 447.87 |
| adverse_ret_6h | 0.560 | 0.425 | 0.600 | SIGN_FLIP | -33.94 | -138.21 | 156.47 | 522.98 |
| btc_adverse_ret_1h | 0.356 | 0.363 | 0.408 | STABLE_NEG | -46.14 | -13.28 | 29.10 | 79.43 |
| btc_adverse_ret_4h | 0.454 | 0.424 | 0.402 | STABLE_NEG | -97.30 | -80.79 | 72.78 | 207.23 |
| entry_sig60 | 0.368 | 0.380 | 0.379 | STABLE_NEG | 41.25 | 47.73 | 46.60 | 78.12 |
| er_2h | 0.600 | 0.758 | 0.378 | SIGN_FLIP | 0.11 | 0.09 | 0.16 | 0.22 |
| er_30m | 0.545 | 0.531 | 0.469 | SIGN_FLIP | 0.16 | 0.18 | 0.31 | 0.43 |
| funding_rate_e8 | 0.611 | 0.577 | 0.506 | NOISE | -23410.00 | -40393.00 | 5000.00 | 10000.00 |
| hawkes_rho | 0.432 | 0.415 | 0.559 | SIGN_FLIP | 0.87 | 0.85 | 0.93 | 0.96 |
| hawkes_z_w240 | 0.400 | 0.368 | 0.591 | SIGN_FLIP | -0.21 | 0.07 | 0.78 | 1.17 |
| log_l1_ratio_sym_vs_med4h | 0.431 | 0.371 | 0.471 | NOISE | -0.02 | -0.00 | 0.45 | 1.59 |
| max_abs_basis_1m_bps | 0.466 | 0.457 | 0.660 | SIGN_FLIP | 39.94 | 51.25 | 43.88 | 65.16 |
| med_2h | 0.497 | 0.457 | 0.464 | STABLE_NEG | 39.07 | 42.52 | 40.99 | 65.70 |
| med_4h | 0.466 | 0.407 | 0.587 | SIGN_FLIP | 40.68 | 41.87 | 40.41 | 52.56 |
| open_slots_same_side_at_entry | 0.535 | 0.501 | 0.566 | NOISE | 3.00 | 3.00 | 4.00 | 4.00 |
| ratio_sig60_med4h | 0.415 | 0.512 | 0.317 | NOISE | 0.97 | 1.03 | 1.59 | 2.31 |
| spread_max_1m_bps | 0.303 | 0.355 | 0.325 | STABLE_NEG | 6.60 | 8.88 | 9.75 | 13.12 |
| universe_breadth_adverse_1h | 0.420 | 0.387 | 0.485 | NOISE | 33.33 | 37.50 | 62.50 | 83.33 |

## 5. Intratrade Drawdown Ladder, Recovery `[POST_MORTEM_NON_CAUSAL]` & 1Hz Audit
- **F3 Legs & Warning**: LIQ=[0->200:11.7m(17.2bp/m,n=38), 200->500:22.6m(13.3bp/m,n=38), 500->945:76.8m(5.8bp/m,n=38), 945->1500:55.6m(10.0bp/m,n=38), 1500->1945:21.3m(20.9bp/m,n=38)] | TP=[0->200:15.6m(12.8bp/m,n=338), 200->500:69.6m(4.3bp/m,n=109), 500->945:144.2m(4.1bp/m,n=22)] | t945->Liq p50=103.59m | 0->500<=600s(liq=9,tp=4,tot=14)
- **F3 Recovery `[POST_MORTEM_NON_CAUSAL]`**: `LIQ={n=38, p10=64.572, p50=178.728, p90=443.313}, SURVIVED_TP={n=109, p10=507.042, p50=538.842, p90=587.419}`
- **Cycle_Fortress Legs & Warning**: LIQ=[0->200:6.5m(30.8bp/m,n=144), 200->500:14.4m(20.9bp/m,n=144), 500->945:52.0m(8.6bp/m,n=144), 945->1500:55.6m(10.0bp/m,n=144), 1500->1945:26.0m(17.1bp/m,n=144)] | TP=[0->200:11.9m(16.8bp/m,n=1528), 200->500:69.2m(4.3bp/m,n=459), 500->945:60.1m(7.4bp/m,n=85)] | t945->Liq p50=109.68m | 0->500<=600s(liq=48,tp=59,tot=112)
- **Cycle_Fortress Recovery `[POST_MORTEM_NON_CAUSAL]`**: `LIQ={n=144, p10=51.011, p50=176.693, p90=428.748}, SURVIVED_TP={n=459, p10=510.500, p50=541.066, p90=594.167}`
| Cohort | Level | Cross | Liq | TP | P(Liq) | t2LiqP50m | P(Liq|<=15m) | P(Liq|>8h) |
|---|---|---|---|---|---|---|---|---|
| F3 | -500bp | 211 | 38 | 109 | 0.180..0.417 | 349.95 | 0.647 | 0.000 |
| F3 | -945bp | 94 | 38 | 22 | 0.404..0.734 | 103.59 | 0.000 | 0.278 |
| Cycle_Fortress | -500bp | 847 | 144 | 459 | 0.170..0.366 | 255.63 | 0.372 | 0.000 |
| Cycle_Fortress | -945bp | 348 | 144 | 85 | 0.414..0.681 | 109.68 | 0.923 | 0.256 |
- **1Hz Blackbox**: near_liq=215, iso_liq_flight=63, open_near_liq=43, outcomes=`LED_TO_LIQ=63, OTHER_CLOSED=68, STILL_OPEN=43, SURVIVED_TP=41`
- **1Hz Top AUROC**: global=[`same_side_l1_collapse_ratio_30s=0.317, adverse_delta_mark_10s=0.664, adverse_l1_end_ratio_10s=0.350, monotonic_adverse_ticks_frac_10s=0.638, adverse_delta_mid_10s=0.638`] | ex_eden=[`peak_sigma_60s=0.222, peak_sigma_30s=0.245, peak_spread_bps_10s=0.245, peak_sigma_10s=0.250, same_side_l1_collapse_ratio_30s=0.253`]
- **1Hz IsoLiq p50**: `adverse_l1_min_usd=4.026, adverse_l1_collapse_ratio=0.017, l1_imbalance_end=-0.000, adverse_ofi_60s=0.300, basis_widening=31.700, peak_sigma_60s=82.047, peak_spread_bps=6.229, peak_hawkes=0.928` | **Gap Audit (FR-DEDUP-300S, non-BV)**: `All11={suppressed_by_300s_intertier_dedup=81, suppressed_within_t945_300s=81, suppressed_within_trade_life=81, with_same_trade_near_liq=63}, F3={suppressed_by_300s_intertier_dedup=22, suppressed_within_t945_300s=22, suppressed_within_trade_life=22, with_same_trade_near_liq=16}`
- **BreakevenDecay**: `aux_events_total=837, liq_events_touched=6, liq_trades_touched=57`

## 6. Physical Archetypes, `K=0` Attackability & Pillar 2 Blind Spots `[DIAGNOSTIC_K0_CAUSAL]` [DOC17_PILAR2_CANONICAL]
| Archetype | n_eff | % | F3Ev | F3Tr | F3$ | F3% | All11$ | All11% | BeDec |
|---|---|---|---|---|---|---|---|---|---|
| Post-Release / Aftershock | 4 | 28.57 | 4 | 19 | 736.71 | 56.13 | 2080.12 | 41.56 | 0 |
| Oleada Sistémica Correlacionada | 0 | 0.0 | 0 | 0 | 0.00 | 0.0 | 0.00 | 0.0 | 0 |
| Flash Squeeze / Crash Relámpago | 1 | 7.14 | 0 | 0 | 0.00 | 0.0 | 331.78 | 6.63 | 0 |
| Agonía Lenta / Zombi Quebrado | 5 | 35.71 | 5 | 18 | 568.72 | 43.33 | 1728.82 | 34.54 | 5 |
| Calm Swan Direccional / Escalera Silenciosa | 2 | 14.29 | 1 | 1 | 7.10 | 0.54 | 341.45 | 6.82 | 1 |
| Hot-Entry Directional Drift | 2 | 14.29 | 0 | 0 | 0.00 | 0.0 | 522.81 | 10.45 | 0 |

| Surface | n_eff | % | F3Ev | F3$ | F3% | All11$ | All11% |
|---|---|---|---|---|---|---|---|
| PRE_ENTRY_T0 | 5 | 35.71 | 5 | 744.32 | 56.71 | 2102.94 | 42.02 |
| INTRA_TRADE_ONLY | 9 | 64.29 | 5 | 568.21 | 43.29 | 2902.03 | 57.98 |
| IRREDUCIBLE_NOISE | 0 | 0.0 | 0 | 0.00 | 0.0 | 0.00 | 0.0 |

| Code | Description | EvHit | TrHit | F3$ | F3% | All11$ | All11% |
|---|---|---|---|---|---|---|---|
| BV-01 | min_bid_l5_e8 & min_ask_l5_e8 in market_1m.jsonl (L1 collapse proxy) | 14 | 67 | 1312.53 | 100.0 | 5004.97 | 100.0 |
| BV-03 | EntryMicroSnap inline in trades.jsonl (T0 micro proxy: PostRel/Aftershock/Zombie/BeDec) | 10 | 119 | 1305.43 | 99.46 | 4120.98 | 82.34 |
| BV-04 | Trigger fast_dd_500bp in flight_blackbox_60s (sec_to_mae_500<=600s, dedup 300s) | 6 | 48 | 515.72 | 39.29 | 2596.40 | 51.88 |
| BV-05 | queue_wait_ms, partial_fills, l1_ratio_at_fill in trades.jsonl (fill_ratio<0.90 proxy) | 10 | 50 | 871.95 | 66.43 | 3209.57 | 64.13 |
| BV-06 | engine_rss_kib & feeder_rss_kib (/proc/self/statm) q15m in feeder_status (infra) | 0 | 0 | 0.00 | 0.0 | 0.00 | 0.0 |
| FR-DEDUP-300S | FlightRecorder 300s inter-tier dedup gap [non-BV; V4.3 per-tier/pos ring] | 12 | 81 | 1292.18 | 98.45 | 4678.10 | 93.47 |
- Doc 17 / `NEFF_14` reconciliation: parked post-V4.3 IDs `BV-02, BV-07, BC-01..BC-06`; `NEFF_14` (`MIXED_HOT_CALM`) = `2/5` non-F3 Hot (`$8.11`) + `3/5` incl. F3 (`$7.10`) Calm.
- Stable `H1&H2` `T_0` qualifiers: `[]` | E8 conservation: `all11_loss_e8_total=500496926046, arch_all11_loss_e8=500496926046, arch_f3_loss_e8=131252980737, exact_e8_conservation_pass=True, f3_loss_e8_total=131252980737, n_eff_total=14, surf_all11_loss_e8=500496926046, surf_f3_loss_e8=131252980737`
