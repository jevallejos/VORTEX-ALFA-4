# LAB-FUT-01: Surgical MTM Ceiling Cut Report

## 0. Zero-Peeking, Multiple-Testing & Epistemic Audit
- **Budget & Holm-Bonferroni**: `K_fut01=8`, `M_cum_research=399->407` (`t_crit_holm(407, 0.01)=4.2187`, proj `409=4.2198`, `410=4.2204`); `M_cum_v5=6` untouched.
- **Clock Separation**: V4.2.1 split at `PRE_V5_MAX_PULSE=4320` (`Pre-V5 p<=4320` vs `Overlap-V5 p>4320`).
- **Invariants**: `max_abs_drift_e8=0`, `track_ab_zero_peeking_pass=True`, `non_finite_float_count=0`.
- **L5 Note**: V5 uses empirical per-minute L5 bid/ask depth [EMPIRICAL_REAL_V5_62H]; V4.2.1 & V4.1 use V5 empirical L5 medians [BOUNDED_L5_PROXY_FROM_V5].
- **Epistemic Tags**: `[EMPIRICAL_REAL_V5_62H]` `[EMPIRICAL_REAL_V4_134H]` `[COUNTERFACTUAL_E8_DIRECT]` `[BOUNDED_L5_PROXY_FROM_V5]` `[BOUNDED_SLOT_DIAG]` `[MANSKI_CENSORED_BOUNDS]` `[PLACEBO_500X]`.

## 1. Block A: Corpus Health, Peaks, % Time Red & First-Crossing Anatomy

### 1.1 Vault Health & Conservation
| Vault | Files | Corrupt | PartialEOF | Gaps | MaxDrift_E8 | Pulses | Hours |
|---|---:|---:|---:|---:|---:|---|---:|
| V5_62H | 28/28 | 0 | 0 | 0 | 0 | 1..3747 | 62.4 |
| V421_134H | 44/44 | 0 | 0 | 0 | 0 | 1..8050 | 134.2 |
| V41_EOF_42H | 27 | 0 | 0 | 0 | 0 | 1..2515 | 41.9 |

### 1.2 Peaks & % Time Red Across Corpora
| Corpus / Slice [Tag] | Hrs | Ports | Agg/MaxPeak% | Agg/MinEnd% | Agg/MaxTimeRed% |
|---|---:|---:|---|---|---|
| V5_62H_EXP05 [EMPIRICAL_REAL_V5_62H] | 62.5 | 4 | 1.59%/6.05% | -1.77%/-3.25% | 78.5%/78.3% |
| V5_62H_CTRL [EMPIRICAL_REAL_V5_62H] | 62.5 | 4 | 1.04%/1.20% | -3.80%/-12.27% | 93.0%/99.7% |
| V421_F3_PreV5 (p<=4320) [EMPIRICAL_REAL_V4_134H] | 72.0 | 8 | 3.86%/7.10% | -13.06%/-24.72% | 42.5%/78.5% |
| V421_F3_OverlapV5 (p>4320) [EMPIRICAL_REAL_V4_134H] | 62.2 | 8 | -10.35%/-5.66% | -21.89%/-36.66% | 100.0%/100.0% |
| V421_F3_Total [EMPIRICAL_REAL_V4_134H] | 134.2 | 8 | 3.86%/7.10% | -21.89%/-36.66% | 69.2%/88.5% |
| V421_M3_CycleV1 [EMPIRICAL_REAL_V4_134H] | 134.2 | 4 | 0.17%/0.41% | -5.03%/-5.75% | 99.0%/99.5% |
| V41_EOF_42H [BOUNDED_L5_PROXY_FROM_V5] | 41.9 | 8 | 1.44%/3.82% | -7.16%/-21.69% | 83.1%/88.3% |

### 1.3 First-Crossing Anatomy by MTM Band
| Slice | Band | Cross | PortMinSum | 1stPulse (Port) | Open/Grn/Bab<30/R30-60/R>=60 | MatureRed$ | Max/WAvg(N/L5) |
|---|---:|---:|---:|---|---|---:|---|
| V5_62H_EXP05 | 100 | 4/4 | 4064m | p473(EXP_05_DIR_DRIFT|Tier1000) | 5/1/1/0/3 | 584.86 | 0.05/0.04 |
| V5_62H_EXP05 | 150 | 4/4 | 3331m | p814(EXP_05_DIR_DRIFT|Tier2000) | 5/2/1/0/2 | 860.13 | 0.16/0.13 |
| V5_62H_EXP05 | 200 | 2/4 | 2724m | p1984(EXP_05_DIR_DRIFT|Tier100) | 8/0/2/0/6 | 169.34 | 0.01/0.00 |
| V5_62H_EXP05 | 300 | 2/4 | 1400m | p2016(EXP_05_DIR_DRIFT|Tier100) | 7/0/2/0/5 | 136.53 | 0.01/0.00 |
| V5_62H_CTRL | 100 | 2/4 | 56m | p473(EXP_00_CTRL|Tier1000) | 5/1/1/0/3 | 584.86 | 0.05/0.04 |
| V5_62H_CTRL | 150 | 0/4 | 0m | - | - | 0.00 | - |
| V5_62H_CTRL | 200 | 0/4 | 0m | - | - | 0.00 | - |
| V5_62H_CTRL | 300 | 0/4 | 0m | - | - | 0.00 | - |
| V4_F3_PRE_V5 | 100 | 8/8 | 11582m | p41(M1_FortressV3|Tier100) | 5/0/4/1/0 | 32.81 | 0.00/0.00 |
| V4_F3_PRE_V5 | 150 | 8/8 | 9028m | p67(M1_FortressV3|Tier100) | 5/0/4/1/0 | 32.81 | 0.00/0.00 |
| V4_F3_PRE_V5 | 200 | 8/8 | 7087m | p77(M1_FortressV3|Tier100) | 6/1/4/0/1 | 32.81 | 0.00/0.00 |
| V4_F3_PRE_V5 | 300 | 6/8 | 4641m | p185(M1_FortressV3|Tier100) | 6/0/2/2/2 | 103.90 | 0.04/0.00 |
| V4_F3_OVLP | 100 | 0/8 | 0m | - | - | 0.00 | - |
| V4_F3_OVLP | 150 | 0/8 | 0m | - | - | 0.00 | - |
| V4_F3_OVLP | 200 | 0/8 | 0m | - | - | 0.00 | - |
| V4_F3_OVLP | 300 | 0/8 | 0m | - | - | 0.00 | - |
| V4_F3_TOT | 100 | 8/8 | 11582m | p41(M1_FortressV3|Tier100) | 5/0/4/1/0 | 32.81 | 0.00/0.00 |
| V4_F3_TOT | 150 | 8/8 | 9028m | p67(M1_FortressV3|Tier100) | 5/0/4/1/0 | 32.81 | 0.00/0.00 |
| V4_F3_TOT | 200 | 8/8 | 7087m | p77(M1_FortressV3|Tier100) | 6/1/4/0/1 | 32.81 | 0.00/0.00 |
| V4_F3_TOT | 300 | 6/8 | 4641m | p185(M1_FortressV3|Tier100) | 6/0/2/2/2 | 103.90 | 0.04/0.00 |
| V4_M3_CycleV1 | 100 | 0/4 | 0m | - | - | 0.00 | - |
| V4_M3_CycleV1 | 150 | 0/4 | 0m | - | - | 0.00 | - |
| V4_M3_CycleV1 | 200 | 0/4 | 0m | - | - | 0.00 | - |
| V4_M3_CycleV1 | 300 | 0/4 | 0m | - | - | 0.00 | - |
| V41_EOF_42H | 100 | 8/8 | 1743m | p200(M4_CycleV1|Tier100) | 2/1/0/0/1 | 5.11 | 0.00/0.00 |
| V41_EOF_42H | 150 | 8/8 | 836m | p284(M1_CycleV1|Tier2000) | 4/4/0/0/0 | 0.00 | 0.00/0.00 |
| V41_EOF_42H | 200 | 8/8 | 511m | p293(M1_CycleV1|Tier100) | 4/4/0/0/0 | 0.00 | 0.00/0.00 |
| V41_EOF_42H | 300 | 3/8 | 126m | p326(M1_CycleV1|Tier100) | 4/4/0/0/0 | 0.00 | 0.00/0.00 |

### 1.4 V5_62H_EXP05 Portfolio Breakdown [EMPIRICAL_REAL_V5_62H]
| Portfolio | PeakMTM% | EndMTM% | TimeRed% | Min@100 | 1st@100 | Min@150 | Min@200 | Min@300 |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| EXP_05_DIR_DRIFT|Tier100 | 6.05% | 3.43% | 47.8% | 1877m | p1825 | 1774m | 1571m | 1218m |
| EXP_05_DIR_DRIFT|Tier200 | 3.99% | 3.54% | 54.7% | 1406m | p1898 | 1349m | 1153m | 182m |
| EXP_05_DIR_DRIFT|Tier2000 | 1.91% | -1.82% | 75.7% | 436m | p585 | 199m | 0m | 0m |
| EXP_05_DIR_DRIFT|Tier1000 | 1.60% | -3.25% | 78.3% | 345m | p473 | 9m | 0m | 0m |

## 2. Primary V5_62H_EXP05: Direct Counterfactual & Sensitivity
Legend: `A=POL_A_FULL`, `B1=POL_B1_RED_60M`, `B2=POL_B2_RED_30M`. Tags: `[COUNTERFACTUAL_E8_DIRECT]` `[BOUNDED_L5_PROXY_FROM_V5]`.

### 2.1 Master Comparative Table (Direct_E8_NoSlotBonus)
| Policy@Band | Cuts/Pos | Base$ | Stress25$ | Hard50$ | dRNet$ | dLiq | dMaxDD% | AmpTP(#/%) | AmpBE# | Coma# | Sweep$ |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| CTRL_HOLD@100 | 0/0 | +0.00 | +0.00 | +0.00 | +0.00 | 0 | +0.00% | 0/0.00% | 0 | 0 | 0.00 |
| A@100 | 10/38 | -0.03 | -5.53 | -18.25 | -17.34 | -4 | -0.22% | 24/1.16% | 0 | 0 | 5.10 |
| A@150 | 7/27 | -9.39 | -14.88 | -24.50 | -34.19 | -2 | -0.26% | 15/0.73% | 0 | 0 | 10.61 |
| A@200 | 4/18 | +1.31 | +0.18 | -1.97 | -14.74 | -2 | -0.25% | 7/0.34% | 0 | 0 | 0.46 |
| A@300 | 3/15 | +3.43 | +2.62 | +0.90 | -12.62 | -2 | -0.31% | 4/0.19% | 0 | 0 | 0.35 |
| B1@100 | 10/23 | +7.60 | +5.52 | +0.06 | -9.71 | -4 | -0.24% | 10/0.48% | 0 | 0 | 1.00 |
| B1@150 | 7/20 | -7.83 | -10.93 | -16.38 | -23.88 | -2 | -0.22% | 9/0.44% | 0 | 0 | 1.12 |
| B1@200 | 3/14 | -0.13 | -0.93 | -2.86 | -15.67 | -1 | -0.25% | 5/0.24% | 0 | 2 | 0.38 |
| B1@300 | 2/11 | +1.38 | +0.66 | -0.98 | -14.17 | -1 | -0.27% | 2/0.10% | 0 | 2 | 0.33 |
| B2@100 | 10/26 | +3.39 | +0.25 | -6.67 | -13.92 | -4 | -0.23% | 13/0.63% | 0 | 0 | 2.00 |
| B2@150 | 7/20 | -7.83 | -10.93 | -16.38 | -23.88 | -2 | -0.22% | 9/0.44% | 0 | 0 | 1.12 |
| B2@200 | 3/14 | -0.13 | -0.93 | -2.86 | -15.67 | -1 | -0.25% | 5/0.24% | 0 | 2 | 0.38 |
| B2@300 | 2/11 | +1.38 | +0.66 | -0.98 | -14.17 | -1 | -0.27% | 2/0.10% | 0 | 2 | 0.33 |
_CTRL_HOLD baseline_: `end_mtm=$3241.56`, `end_rnet=$242.21`, `liqs=8`, `maxDD=5.86%`, `TPs=2068`.

### 2.2 Ablations, Splits, Bounded Slot, Manski & Placebo 500x
Tags: `[BOUNDED_SLOT_DIAG]` `[MANSKI_CENSORED_BOUNDS]` `[PLACEBO_500X]`.
| Cand | CD_4H$ | H43-09$ | ExEDEN$ | ExSTRK$ | LOSOmin(Sym) | Sm/Lg$ | C13/T5$ | Slot$ | Manski[P,N,O]$ | Plcb p/z |
|---|---:|---:|---:|---:|---|---|---|---:|---|---|
| B1@100 | +7.74 | +7.08 | -4.73 | +19.39 | -9.99(EDEN) | +0.15/+7.46 | -8.03/+15.63 | +116.65 | [-10.10,+7.60,+67.41] | 0.5469/-0.23 |
| B1@150 | -9.90 | -11.36 | -7.90 | +2.08 | -11.55(EDEN) | +1.15/-8.98 | -4.25/-3.58 | +102.53 | [-24.25,-7.83,+50.96] | 0.7425/-0.56 |
| B1@200 | -1.23 | -1.21 | +2.34 | +16.55 | -3.96(1000PEPE) | -0.13/+0.00 | -0.65/+0.52 | +93.01 | [-16.04,-0.13,+57.64] | 0.2834/+0.59 |
| B1@300 | +1.38 | +2.62 | +1.93 | +0.00 | -1.07(1000PEPE) | +1.38/+0.00 | -0.16/+1.54 | +83.90 | [-14.53,+1.38,+59.15] | 0.1377/+1.05 |
| B2@100 | +2.04 | +3.11 | -9.19 | +13.09 | -14.20(EDEN) | -1.08/+4.47 | -9.25/+12.64 | +120.58 | [-14.31,+3.39,+63.21] | 0.6048/-0.22 |
| B2@150 | -9.90 | -13.71 | -8.14 | +8.35 | -11.55(EDEN) | +1.15/-8.98 | -4.25/-3.58 | +102.53 | [-24.25,-7.83,+50.96] | 0.7026/-0.54 |
| B2@200 | -1.23 | -1.21 | -1.45 | +16.55 | -3.96(1000PEPE) | -0.13/+0.00 | -0.65/+0.52 | +93.01 | [-16.04,-0.13,+57.64] | 0.2395/+0.73 |
| B2@300 | +1.38 | +2.62 | +1.93 | +0.00 | -1.07(1000PEPE) | +1.38/+0.00 | -0.16/+1.54 | +83.90 | [-14.53,+1.38,+59.15] | 0.1118/+1.14 |

## 3. Cross-Corpus Control Summary (L5_Base Cuts / dMTM$)
| Cand | V5_62H_CTRL | V421_F3_PreV5 | V421_F3_OverlapV5 | V421_F3_Total | V41_EOF_42H |
|---|---|---|---|---|---|
| B1@100 | 2/+8.40 | 22/-25.08 | 0/+0.00 | 22/-31.14 | 15/-42.18 |
| B1@150 | 0/+0.00 | 14/-128.95 | 0/+0.00 | 14/-157.08 | 7/-29.72 |
| B1@200 | 0/+0.00 | 10/-14.80 | 0/+0.00 | 10/+16.63 | 4/-29.67 |
| B1@300 | 0/+0.00 | 7/-8.43 | 0/+0.00 | 7/-36.77 | 2/-35.02 |
| B2@100 | 2/+5.41 | 24/-31.10 | 0/+0.00 | 24/-45.52 | 15/-45.24 |
| B2@150 | 0/+0.00 | 14/-127.94 | 0/+0.00 | 14/-156.06 | 7/-30.11 |
| B2@200 | 0/+0.00 | 10/-43.06 | 0/+0.00 | 10/-11.62 | 4/-38.39 |
| B2@300 | 0/+0.00 | 7/-10.13 | 0/+0.00 | 7/-38.47 | 2/-35.02 |

## 4. Preregistered Gates G1..G7 & Final Verdict
| Cand | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Verdict | param_sha256[:16] |
|---|---|---|---|---|---|---|---|---|---|
| B1@100 | FAIL | PASS | FAIL | PASS | PASS | FAIL | FAIL | FALSADO_SCAR_LOCK | `b3ce27bba17779fd` |
| B1@150 | FAIL | PASS | FAIL | PASS | FAIL | FAIL | FAIL | FALSADO_SCAR_LOCK | `fd592efe3cd5caa2` |
| B1@200 | FAIL | FAIL | PASS | PASS | FAIL | FAIL | FAIL | FALSADO_SCAR_LOCK | `4c4fc0b0fd5b4571` |
| B1@300 | FAIL | FAIL | FAIL | PASS | PASS | FAIL | FAIL | FALSADO_SCAR_LOCK | `9dc24340170330c0` |
| B2@100 | FAIL | PASS | FAIL | PASS | PASS | FAIL | FAIL | FALSADO_SCAR_LOCK | `675e3c0ccafc2012` |
| B2@150 | FAIL | PASS | FAIL | PASS | FAIL | FAIL | FAIL | FALSADO_SCAR_LOCK | `1274b782a50b5007` |
| B2@200 | FAIL | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | FALSADO_SCAR_LOCK | `6e25c38382f65c1d` |
| B2@300 | FAIL | FAIL | FAIL | PASS | PASS | FAIL | FAIL | FALSADO_SCAR_LOCK | `8fac2f651cc7bef1` |

- **OVERALL VERDICT**: **FALSADO_SCAR_LOCK**
- **Frozen `param_sha256`**: NONE (best=`B1@100`, sha256=`b3ce27bba17779fd7778620cfaea226cb56f8d6c74a3eb88cef497b24847a4d1`)
- **OOS Blind Test Dates**: `21-dic 22:15 CLT` & `22-dic 21:59 CLT`.

## 5. Formula -> Source Location Audit
| Formula | Symbol | Location |
|---|---|---|
| Portfolio replay + MTM band trigger + direct E8 counterfactual | `mod_surgical_engine.simulate_portfolio` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:188` |
| Convex L5 liquidity sweep friction & regime addon | `mod_surgical_engine.calc_convex_l5_friction_e8` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:78` |
| Exact E8 mark-to-market unrealized PnL | `mod_surgical_engine.pos_mark_upnl_e8` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:99` |
| Causal market mark/L5/spread lookup | `mod_surgical_engine.lookup_market` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:105` |
| Integer bps peak-to-trough drawdown along equity curve | `mod_surgical_engine._compute_max_dd_bps` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:115` |
| Cut counterfactual, Manski bounds, slot-veto & amputation tags | `mod_surgical_engine._build_cut_detail` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:128` |
| Open position mark/L5/uPnL/notional snapshot | `mod_surgical_engine._select_snap` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:165` |
| L5_Base mature-red placebo pool builder | `mod_surgical_engine._build_placebo` | `scripts/research/lab_fut01_mtm_cut/mod_surgical_engine.py:177` |
| Holm-Bonferroni two-sided z critical (erfc bisection) | `mod_stats_falsifier.t_crit_holm` | `scripts/research/lab_fut01_mtm_cut/mod_stats_falsifier.py:23` |
| Canonical parameter freeze SHA-256 | `mod_stats_falsifier.compute_param_sha256` | `scripts/research/lab_fut01_mtm_cut/mod_stats_falsifier.py:38` |
| Recursive NaN/Inf audit | `mod_stats_falsifier.count_non_finite` | `scripts/research/lab_fut01_mtm_cut/mod_stats_falsifier.py:44` |
| 500x matched-cut pulse-sampling placebo test | `mod_stats_falsifier.run_placebo_500x` | `scripts/research/lab_fut01_mtm_cut/mod_stats_falsifier.py:177` |
| Corpus counterfactual evaluation (L5 regimes, ablations, LOSO) | `mod_stats_falsifier.evaluate_corpus` | `scripts/research/lab_fut01_mtm_cut/mod_stats_falsifier.py:213` |
| Preregistered gate verifier G1..G7 & verdict classifier | `mod_stats_falsifier.evaluate_all_verdicts` | `scripts/research/lab_fut01_mtm_cut/mod_stats_falsifier.py:277` |
