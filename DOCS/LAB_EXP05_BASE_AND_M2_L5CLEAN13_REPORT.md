# VORTEX-ALFA-4.3 / V5-S02: EXP_05_DIR_DRIFT + M2 L5_CLEAN_13 Audit

Tags: [EMPIRICAL_REAL_V4_134H] [EMPIRICAL_REAL_V5_62H] [EMPIRICAL_REAL_V41_42H] [COUNTERFACTUAL_E8_STATIC] [V5_STATIC_VS_LIVE_CALIB] [MANSKI_CENSORED_BOUNDS] [PLACEBO_500X]

## 0. Budget, Vaults & Clock Dedup
- Schema: `lab_exp05_m2l5_v1` | Track A/B zero-peeking: `True` | Max abs drift: `0` E8
- Budget: `m_cum` `407 -> 413` (`+k=6`, V5=`6`), `t_crit(413)=4.2220`, `t_crit(415)=4.2231`, `t_crit(416)=4.2236`
- Clock Dedup: Pre-V5 (`<= 4320`), Overlap-V5 (`> 4320`), H1/H2 split at `4025`
| Vault | Pulses | Hours | Max Drift E8 | Gaps |
|---|---|---:|---:|---:|
| V421_134H | 1..8050 | 134.17 | 0 | 0 (snap_gap: M1_FortressV3=+$0.77, M1_Ref=+$0.38, M3_CycleV1=-$3.27, M3_Ref=-$0.87, M4_FortressV3=-$0.10, M4_Ref=+$0.63) |
| V5_62H | 1..3747 | 62.45 | 0 | 0 (snap_gap: EXP_00_CTRL=-$0.79, EXP_05_DIR_DRIFT=-$1.27) |
| V41_42H | 1..2515 | 41.92 | 0 | 0 (snap_gap: 0) |

## 1. Block 1: V5 Calibration & Decomposition [EMPIRICAL_REAL_V5_62H] [V5_STATIC_VS_LIVE_CALIB] [COUNTERFACTUAL_E8_STATIC]
- Parity: `0/2154` blocked (`0.000%`); Decomp Drift=`0` E8
- Identity: `Delta_Total_Live (+$66.62) = Delta_Static_Veto (+$86.58) + Delta_Dynamic_Slots (-$19.96)`
| Segment | CTRL | LIVE | Offline CF | dLive | dStatic | dSlots |
|---|---:|---:|---:|---:|---:|---:|
| Total MTM | -$126.33 | -$59.71 | -$39.75 | +$66.62 | +$86.58 | -$19.96 |
| small | -$36.74 | +$10.52 | +$6.47 | +$47.26 | +$43.21 | +$4.05 |
| large | -$89.59 | -$70.23 | -$46.22 | +$19.36 | +$43.37 | -$24.01 |
| eden | -$34.32 | -$7.62 | -$7.24 | +$26.70 | +$27.08 | -$0.38 |
| ex_eden | -$92.02 | -$52.09 | -$32.51 | +$39.93 | +$59.51 | -$19.58 |
| strk | -$110.49 | -$21.51 | -$48.19 | +$88.99 | +$62.31 | +$26.68 |
| ex_strk | -$15.84 | -$38.20 | +$8.44 | -$22.36 | +$24.28 | -$46.64 |
- Risk/Wins: Liqs CTRL=14 LIVE=8 CF=8 | Neff CTRL=5 LIVE=3 CF=3 | TP_Sac Live=0.62% Static=10.23%
- Top V5 FSM blocked%: EDENUSDT=53.3%(0/483), STRKUSDT=24.3%(0/392), ENAUSDT=12.5%(0/157), UNIUSDT=11.3%(0/99), 1000PEPEUSDT=8.9%(0/109), PENDLEUSDT=4.8%(0/65)

## 2. Block 2: EXP_05 Base (M1 / M3 / M4) & M3 Open Audit [EMPIRICAL_REAL_V4_134H] [EMPIRICAL_REAL_V41_42H] [MANSKI_CENSORED_BOUNDS] [PLACEBO_500X]
| Candidate | Base -> CF MTM | Pre-V5 dMTM | Overlap dMTM | Total dMTM | dRNet | H1 / H2 | Ex-EDEN / Ex-STRK | Small / Large | LOSO_min | %blk | Manski [Pes, Opt] | dLiqs(dNeff)/TP_Sac | p / z | Ref dMTM | V4.1 dMTM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| EXP05_ON_M1_F3 | -$630.65->-$386.18 | +$198.91 | +$45.56 | +$244.47 | +$192.10 | +$207.19/+$37.28 | +$221.22/+$221.06 | +$40.90/+$203.57 | RIVERUSDT:+$46.37 | 16.5% | [+$191.59,+$351.68] | -11(-3)/15.48% | 0.0918/1.38 | +$209.26 | +$323.49 |
| EXP05_ON_M3_V1 | -$171.91->-$167.40 | -$1.04 | +$5.54 | +$4.50 | -$1.72 | -$1.04/+$5.54 | +$4.50/+$4.50 | +$6.09/-$1.59 | UNIUSDT:-$1.04 | 1.2% | [-$1.80,+$17.26] | +0(+0)/1.06% | 0.6766/-0.20 | +$100.24 | +$0.00 |
| EXP05_ON_M4_F3 | -$821.28->-$660.65 | -$23.94 | +$184.57 | +$160.63 | +$156.60 | -$23.94/+$184.57 | -$28.08/+$179.04 | +$18.01/+$142.62 | EDENUSDT:-$28.08 | 7.6% | [+$156.50,+$175.73] | -4(-1)/7.94% | 0.0978/1.40 | +$260.84 | +$20.84 |
- M3 Open Audit: vetoed=2/26, STD12 active_blk=18.6h (1.15%)
| M3 Open Symbol | Tier | Side | Entry_p | uPnL | Veto | 6h_bps |
|---|---|---|---:|---:|---|---:|
| LINKUSDT | Tier2000 | SHORT | 2491 | -$74.01 | False | -194 |
| SOLUSDT | Tier2000 | SHORT | 2834 | -$63.47 | False | 185 |
| DOTUSDT | Tier2000 | SHORT | 2938 | -$53.96 | False | 202 |
| LINKUSDT | Tier1000 | SHORT | 2491 | -$53.92 | False | -194 |
| NEARUSDT | Tier2000 | SHORT | 2423 | -$39.10 | False | -460 |
| NEARUSDT | Tier1000 | SHORT | 2423 | -$31.15 | False | -460 |
| DOTUSDT | Tier1000 | SHORT | 2938 | -$29.20 | False | 202 |
| SOLUSDT | Tier1000 | SHORT | 2834 | -$27.95 | False | 185 |
| LINKUSDT | Tier200 | SHORT | 2491 | -$10.72 | False | -194 |
| PENDLEUSDT | Tier2000 | SHORT | 5162 | -$10.34 | False | 160 |

## 3. Block 3.1: M2 Clean Universe vs M3 / M4 (V4.2.1 & V4.1) [PLACEBO_500X]
| Cohort | TPH | Pre-V5 H43 | Ovl H43 | Total Raw | Total H43-09 (%/3.3k) | RNet H43-09 | Small/Large H43 | H1/H2 H43 | Liqs | V4.1 H43-09 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M4_FortressV3 | 28.48 | -$363.59 | -$456.23 | -$821.28 | -$819.82(-24.8%) | -$399.56 | -$51.49/-$768.33 | -$310.92/-$508.90 | 25 | -$63.04 |
| M3_CycleV1 | 9.94 | -$229.11 | +$50.49 | -$171.91 | -$178.61(-5.4%) | +$248.89 | -$10.23/-$168.39 | -$238.87/+$60.25 | 0 | n/a |
| M2_L5_CLEAN_13_BASE | 11.66 | -$158.36 | -$1.56 | -$154.25 | -$159.92(-4.8%) | +$146.02 | +$9.45/-$169.37 | -$98.46/-$61.47 | 2 | -$122.16 |
| M2_L5_CLEAN_13_PLUS_EXP05 | 11.22 | -$174.76 | -$4.61 | -$174.57 | -$179.37(-5.4%) | +$126.57 | +$8.56/-$187.92 | -$114.85/-$64.52 | 2 | -$122.16 |
| M2_DYN_CLEAN_14_PLUS_EXP05 | 12.44 | -$169.64 | +$5.78 | -$154.67 | -$163.86(-5.0%) | +$163.65 | -$4.02/-$159.84 | -$110.37/-$53.49 | 2 | -$118.92 |
- Conservation M4 (`drift=0`): `M4 (-$821.28) = L5_13 (-$154.25) + THIN_5 (-$667.04)`
- M4 Attribution: 1000PEPEUSDT=-$231.29(T=145,L=2), STRKUSDT=+$32.75(T=582,L=0), UNIUSDT=+$37.79(T=142,L=0), AAVEUSDT=+$21.38(T=177,L=0), ALGOUSDT=-$55.90(T=301,L=4), EDENUSDT=-$334.84(T=1202,L=11), ENAUSDT=-$318.80(T=403,L=8), PENDLEUSDT=+$21.12(T=174,L=0)
- Placebo 500x: M2_L5_CLEAN_13_BASE: p_h43=0.0419(z=1.86), p_raw=0.0359; M2_L5_CLEAN_13_PLUS_EXP05: p_h43=0.0659(z=1.60), p_raw=0.0599, inc_p=0.9840; M2_DYN_CLEAN_14_PLUS_EXP05: p_h43=0.0419(z=2.00), p_raw=0.0379, inc_p=0.8902

## 4. Block 3.2: V5 62.45h Face-to-Face Real H43-09 [EMPIRICAL_REAL_V5_62H]
| Cohort | Trades(TPH) | WR% | Liqs | MTM Raw | F>L5% | <1s% | Q>Hold% | Ex-<1s | L5-100% | H43-09 Real | Small/Large H43 | Ex-EDEN / Ex-STRK |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M4_CTRL | 2139(34.3) | 97.4 | 14 | -$126.33 | 12.7 | 1.9 | 0.5 | -$133.02 | -$188.32 | -$193.47 | -$38.26/-$155.22 | -$132.18/-$82.98 |
| M2_L5_CLEAN_13_CTRL | 744(11.9) | 98.4 | 4 | -$80.53 | 0.4 | 1.1 | 0.3 | -$82.41 | -$81.16 | -$83.04 | -$21.20/-$61.84 | -$83.04/+$27.45 |
| STANDARD_12_CTRL | 537(8.6) | 98.0 | 0 | +$53.54 | 1.3 | 0.7 | 0.0 | +$53.03 | +$51.92 | +$51.42 | -$2.46/+$53.88 | +$51.42/+$51.42 |
| M4_EXP05 | 2122(34.0) | 97.5 | 8 | -$59.71 | 12.3 | 2.0 | 0.3 | -$66.76 | -$112.33 | -$116.87 | +$8.84/-$125.72 | -$79.19/-$94.91 |
| M2_L5_CLEAN_13_EXP05_LIVE | 949(15.2) | 98.8 | 2 | -$12.77 | 0.1 | 1.6 | 0.1 | -$14.78 | -$12.84 | -$14.86 | +$7.71/-$22.56 | -$14.86/+$7.11 |
| M2_DYN_CLEAN_14_EXP05_LIVE | 1003(16.1) | 98.4 | 2 | -$6.98 | 0.3 | 1.9 | 0.1 | -$9.17 | -$8.06 | -$10.24 | +$8.13/-$18.37 | -$10.24/+$11.72 |
| STANDARD_12_EXP05_LIVE | 520(8.3) | 97.9 | 0 | +$37.47 | 1.0 | 1.0 | 0.0 | +$37.22 | +$36.48 | +$36.23 | +$3.80/+$32.43 | +$36.23/+$36.23 |
| THIN_5_EXP05_LIVE | 1173(18.8) | 96.5 | 6 | -$46.94 | 22.1 | 2.3 | 0.5 | -$51.98 | -$99.48 | -$102.02 | +$1.14/-$103.15 | -$64.33/-$102.02 |

## 5. Block 3.3: Slot Governance & SCAR-LOCK Gate 6
- **SCAR-LOCK Gate 6**: L5_CLEAN_13 is the empirical realization of physical Gate 6 ex-ante med_min_l5_byb >= $5,000 (not a hardcoded Rust symbol whitelist).
| Sweep Cohort | Max Open (L/S) | % >=5 | % >=8 | % >=10 | % >=5L / >=5S |
|---|---:|---:|---:|---:|---:|
| V421_M4_UNIVERSE_18 | 10 (5/5) | 99.2 | 77.2 | 20.3 | 43.9/59.6 |
| V421_M4_L5_CLEAN_13 | 8 (5/5) | 73.0 | 0.6 | 0.0 | 25.9/0.1 |
| V421_M4_DYN_CLEAN_14 | 9 (5/5) | 86.7 | 5.9 | 0.0 | 26.4/0.4 |
| V421_M3_STANDARD_12 | 10 (5/5) | 81.9 | 12.1 | 0.6 | 19.7/26.9 |
| V5_EXP05_UNIVERSE_18 | 10 (5/5) | 93.3 | 49.8 | 5.4 | 15.8/50.4 |
| V5_EXP05_L5_CLEAN_13 | 7 (4/5) | 27.7 | 0.0 | 0.0 | 0.0/0.2 |
- Slot Vetoes: V421_M4: tot=71832(L5_13=53230,THIN5=18602); V421_M3: tot=19703(L5_13=16281,THIN5=3422); V5_CTRL: tot=21614(L5_13=15884,THIN5=5730); V5_EXP05: tot=19856(L5_13=15131,THIN5=4725)

| Symbol | Med L5 USD | >=$5k | Cohort | M4 Trades | M4 Liqs | M4 Raw MTM | M4 H43-09 |
|---|---:|---|---|---:|---:|---:|---:|
| 1000PEPEUSDT | $68,596 | True | L5_13 | 145 | 2 | -$231.29 | -$231.29 |
| AAVEUSDT | $5,242 | True | THIN_5(D14) | 177 | 0 | +$21.38 | +$16.99 |
| ADAUSDT | $486,536 | True | L5_13 | 32 | 0 | +$13.15 | +$13.15 |
| ALGOUSDT | $95 | False | THIN_5 | 301 | 4 | -$55.90 | -$34.09 |
| AVAXUSDT | $28,157 | True | L5_13 | 90 | 0 | +$19.21 | +$19.21 |
| BTCUSDT | $272 | False | OTHER | 0 | 0 | +$0.00 | +$0.00 |
| DOGEUSDT | $111,961 | True | L5_13 | 90 | 0 | +$20.62 | +$19.78 |
| DOTUSDT | $5,808 | True | L5_13 | 140 | 0 | +$27.40 | +$27.40 |
| EDENUSDT | $791 | False | THIN_5 | 1202 | 11 | -$334.84 | -$340.99 |
| ENAUSDT | $1,393 | False | THIN_5 | 403 | 8 | -$318.80 | -$319.98 |
| LINKUSDT | $22,409 | True | L5_13 | 52 | 0 | -$58.13 | -$58.47 |
| NEARUSDT | $238,440 | True | L5_13 | 54 | 0 | -$63.90 | -$64.36 |
| PENDLEUSDT | $354 | False | THIN_5 | 174 | 0 | +$21.12 | +$18.17 |
| SOLUSDT | $294,017 | True | L5_13 | 60 | 0 | +$7.95 | +$7.02 |
| STRKUSDT | $5,950 | True | L5_13 | 582 | 0 | +$32.75 | +$29.83 |
| SUIUSDT | $38,443 | True | L5_13 | 101 | 0 | +$23.68 | +$23.48 |
| UNIUSDT | $29,071 | True | L5_13 | 142 | 0 | +$37.79 | +$37.79 |
| XLMUSDT | $289,086 | True | L5_13 | 20 | 0 | +$7.20 | +$7.20 |
| XRPUSDT | $158,401 | True | L5_13 | 56 | 0 | +$9.34 | +$9.34 |

## 6. Block 4: Gates G1..G7 Matrix & Architecture Verdict
| Candidate | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Holm | Verdict | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| EXP05_ON_M1_F3 | PASS | PASS | PASS | FAIL | PASS | FAIL | PASS | FAIL | **FALSADO_SCAR_LOCK** | V5_PARTIAL_OVERLAP_7OF12 |
| EXP05_ON_M3_V1 | FAIL | PASS | FAIL | PASS | FAIL | FAIL | PASS | FAIL | **FALSADO_SCAR_LOCK** | EXACT_STANDARD_12;REGIME_FLIP |
| EXP05_ON_M4_F3 | PASS | FAIL | FAIL | PASS | PASS | FAIL | PASS | FAIL | **FALSADO_SCAR_LOCK** | EXACT_UNIVERSE_18;REGIME_FLIP |
| M2_L5_CLEAN_13_BASE | PASS | PASS | PASS | PASS | PASS | PASS | FAIL | FAIL | **CONDITIONAL_LIVE_TEST_ONLY** | M2_CTRL_VS_M4_CTRL |
| M2_L5_CLEAN_13_PLUS_EXP05 | PASS | PASS | PASS | PASS | PASS | FAIL | FAIL | FAIL | **CONDITIONAL_LIVE_TEST_ONLY** | M2_EXP05_VS_M2_AND_M4_CTRL |
| M2_DYN_CLEAN_14_PLUS_EXP05 | PASS | PASS | PASS | PASS | PASS | PASS | FAIL | FAIL | **CONDITIONAL_LIVE_TEST_ONLY** | DYN14_EXP05_VS_DYN14_AND_M4_CTRL |

| Candidate | V4.2.1 dMTM | dRNet | Pre-V5 / Ovl | V5 H43 dMTM | p / z | V4.1 dMTM |
|---|---:|---:|---:|---:|---:|---:|
| EXP05_ON_M1_F3 | +$244.47 | +$192.10 | +$198.91/+$45.56 | +$100.23 | 0.0918/1.38 | +$323.49 |
| EXP05_ON_M3_V1 | +$4.50 | -$1.72 | -$1.04/+$5.54 | -$15.19 | 0.6766/-0.20 | +$0.00 |
| EXP05_ON_M4_F3 | +$160.63 | +$156.60 | -$23.94/+$184.57 | +$76.60 | 0.0978/1.40 | +$20.84 |
| M2_L5_CLEAN_13_BASE | +$659.90 | +$545.57 | +$205.23/+$454.67 | +$110.43 | 0.0419/1.86 | -$59.12 |
| M2_L5_CLEAN_13_PLUS_EXP05 | +$640.45 | +$526.13 | +$188.83/+$451.62 | +$68.19 | 0.0659/1.60 | -$59.12 |
| M2_DYN_CLEAN_14_PLUS_EXP05 | +$655.96 | +$563.20 | +$193.95/+$462.01 | +$63.44 | 0.0419/2.00 | -$55.87 |
- **EXP05 M1/M3/M4**: M1=FALSADO_SCAR_LOCK, M3=FALSADO_SCAR_LOCK, M4=FALSADO_SCAR_LOCK; V5 Delta_Live=+$66.62 vs Static=+$86.58.
- **M2 vs M3**: V4.2.1 H43-09: M2_BASE=-$159.92, M2+EXP05=-$179.37, M3=-$178.61; V5 H43-09: M2_CTRL=-$83.04, M2_EXP05=-$14.86, STD12_EXP05=+$36.23.
- **Slot Config**: V4.2.1 max_open M4_18=10 (20.3%>=10), M2_13=8 (0.0%>=10), M3_12=10 (0.6%>=10); V5 EXP05 slot_vetoes L5_CLEAN_13=15131 vs THIN_5=4725.

## 7. Provenance (`formula -> file:line`)
| Formula / Function | Location |
|---|---|
| _extract_l5_e8 / _load_market / load_vault | `loader_exp05_m2.py:106-260` |
| build_symbol_fsm / is_entry_blocked | `mod_exp05_fsm.py:33-74` |
| eval_static_exp05 / run_block1_v5_calibration | `mod_exp05_fsm.py:128-273` |
| run_block2_m1_m3_m4 | `mod_exp05_fsm.py:305-330` |
| _clamp_l5_e8 / compute_h43_09_metrics | `mod_m2_universe_eval.py:44-134` |
| _placebo_m2 / _sweep_arm_slots / run_block3_m2_eval | `mod_m2_universe_eval.py:165-320` |
| t_crit_holm / check_finite_tree | `mod_stats_report.py:19-34` |
| evaluate_gates_g1_g7 (G1..G7 & Verdict) | `mod_stats_report.py:46-160` |
| render_markdown_report (25.6 KB guard) | `mod_stats_report.py:317-330` |
