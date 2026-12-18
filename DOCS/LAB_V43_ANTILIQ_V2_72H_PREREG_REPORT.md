# VORTEX-ALFA V4.3 Lab Anti-Liq V2 — 72.0h Dev Pre-Registration Report

- **Epistemic Tags**: [EMPIRICAL_REAL_72H], [COUNTERFACTUAL_E8], [BOUNDED_OHLC_1M_PROXY]
- **CANONICAL_SHA256**: `3b02a0610baaeffeff57b520a02fe6597cb11a2c1e1c5b70f811923f2e304e71`

## 1. Snapshot Forensic Parity & Baseline `[EMPIRICAL_REAL_72H]`

| Forensic Check | Observed Value |
|---|---|
| `run_id` / `run_mode` | `v4_run_1797297307911698424` / `DEV_72H_PREREG` |
| Pulse Span & Split | `p=1..4334` (n=4334, ge_4320=`True`), `oos_split_pulse=4320`, `blind_oos_pulses=14` |
| Portfolios & Gaps | `portfolios = 44/44`, `pulse_gaps=0`, `corrupt_jsonl_lines=0`, `has_v41=True` |
| 15m Snap Parity & E8 Drift | `open_snap_15m_snaps_total=3168` (`diff=0`), `max_abs_drift_e8=0` (port=0, tr=0) |
| SCAR-LOCK & Parity Gate | `scar_lock_clean=True`, `parity_ok=True`, `k_prereg_v2=2` |
| F3 DEV / FULL Baseline | DEV: `trades=5244`, `liqs=27`, `n_eff=9`, `tp=5069`, `open=70`, `mid_pulse=2160` | FULL: `trades=5250`, `open=71` |
| Lab 1A Live A2.4 Parity | `total_storm_shield_vetoes=2210` (`p=123..2241`, `p1361..1763=500`, `min_med2=42.7664`, `post_2243=0`), phase-lag `p2243..2408` F3 trades=`185` (liqs=`0`) |

## 2. K=0 Delta `65.1h -> 72.0h` & Flight Blackbox Census `[EMPIRICAL_REAL_72H]`

Timestamps UTC: `p3909=2026-12-17T18:24:10Z`, `p4320=2026-12-18T01:15:11Z`, `eof(p4334)=2026-12-18T01:29:11Z`.

| Cohort | <=3909 | Δ(3910..4320) | <=4320 | >4320 | Full EOF |
|---|---|---|---|---|---|
| All-11 | 96 | +13 | 109 | 0 | 109 |
| dedup_ex_v2 | 59 | +9 | 68 | 0 | 68 |
| F3 | 22 | +5 | 27 | 0 | 27 |
| M1FortressV3 | 14 | +5 | 19 | 0 | 19 |
| M4FortressV3 | 8 | +0 | 8 | 0 | 8 |

| Window | Cohort | EDEN_PRE_RELEASE | EDEN_POST_RELEASE | NON_EDEN_CALM_SWAN | Total |
|---|---|---|---|---|---|
| <=4320 | All-11 | 32 | 14 | 63 | 109 |
| <=4320 | dedup_ex_v2 | 16 | 10 | 42 | 68 |
| <=4320 | F3 | 0 | 5 | 22 | 27 |
| Full EOF | All-11 | 32 | 14 | 63 | 109 |
| Full EOF | dedup_ex_v2 | 16 | 10 | 42 | 68 |
| Full EOF | F3 | 0 | 5 | 22 | 27 |

| Cohort | n_eff Global (<=3909 / Δ / <=4320 / Full) | n_eff Ex-EDEN (<=3909 / Δ / <=4320 / Full) |
|---|---|---|
| All-11 | 12 / +3 / 15 / 15 | 6 / +3 / 9 / 9 |
| dedup_ex_v2 | 11 / +3 / 14 / 14 | 5 / +3 / 8 / 8 |
| F3 | 6 / +3 / 9 / 9 | 5 / +3 / 8 / 8 |

- **EOF Open Positions (`DLiq < 12%`, Long & Short)**: `total_open=75`, `f3_open=23`, `min_dliq_pct=5.5829%`, `sum_upnl_usd=-$1816.6968`, `by_symbol_side={ 1000PEPEUSDT_Short:6, AAVEUSDT_Short:8, ALGOUSDT_Short:17, DOTUSDT_Short:9, ENAUSDT_Short:1, IOTXUSDT_Short:7, LINKUSDT_Short:8, NMRUSDT_Short:3, STRKUSDT_Long:13, UNIUSDT_Short:3 }`.
- **`flight_blackbox_60s` Census**: `near_liq_10pct_total=187`, `isolated_liq_total=51`, `near_le_3909=177`, `near_gt_3909=10`, `cf_near_liq_total=140`, `f3_native_total=35`, `f3_tier_expanded_total=79`, `unmatched_cf_near_liq=0`, `future_samples_dropped_total=0`, `malformed_eof_lines_skipped=0`.

## 3. SCAR-LOCK F-01..F-13 Purge & Surgical V2 Catalog `[COUNTERFACTUAL_E8]`

- **SCAR-LOCK F-01..F-13 Purge**: Purged all 31 forbidden tokens (incl. `A24_DUAL_REL`, `A24_AFTERSHOCK_6H_55`, `A24_STREAK_120M`, `CPE_OFI_FLOW`, `CPE_BALLISTIC_SPEED`, `SYS_BTC_4H_150`, `SYS_BREADTH_4H_70`, `SYS_COMBO_BREADTH_STRESS`, `SYS_PORT_STRESS_3X300`, plus `VC80..Q3`, `BLIND_STOP_*`) and zero symbol-name blacklists/constants in any rule (`scar_lock_clean=True`).

### 3.1 Comparative Matrix (`TRAIN_DEV p=1..4320`, F3 Global & Ex-EDEN)

| Candidate | Fam | Liqs(n_eff) | ExE Liqs(n_eff) | TP_Sac% | ΔRealized | ΔMTM NEU | ΔMTM PES | ExE NEU | Ex-RIVER | LOSO Min (Worst) | H1 / H2 (Verdict) | V4.1 Global (ExE) | Prereg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `A24_STREAK_60M` | 1A | 5 (1) | 0 (0) | 7.30% (370) | +$174.49 | +$174.49 | +$174.49 | $0.00 | +$174.49 | $0.00 (Ex-EDEN) | $0.00 / +$174.49 (BOTH_NON_NEG) | -$14.24 ($0.00) | EXCL (TP_SAC_GT_4PCT) |
| `SYM_DIR_DRIFT_6H_600` | 1A | 7 (3) | 7 (3) | 5.33% (270) | +$197.31 | +$197.31 | +$197.31 | +$205.57 | -$40.75 | -$40.75 (Ex-RIVER) | -$29.24 / +$226.55 (H1_NEG_H2_POS) | +$354.67 (-$1.59) | EXCL (TP_SAC_GT_4PCT) |
| `CPE_L1_COLLAPSE` | 1B | 11 (3) | 7 (3) | 0.12% (6) | +$144.49 | +$175.55 | +$144.45 | +$99.99 | +$93.07 | +$93.07 (Ex-RIVER) | -$26.83 / +$202.38 (H1_NEG_H2_POS) | NO_V41 | PREREG #1 |
| `CPE_COMBO_L1_FLOW` | 1B | 10 (2) | 6 (2) | 0.10% (5) | +$136.96 | +$168.02 | +$136.91 | +$92.46 | +$85.54 | +$85.54 (Ex-RIVER) | -$23.67 / +$191.68 (H1_NEG_H2_POS) | NO_V41 | PREREG #2 |
| `CPE_DEAD_BOUNCE_945` | 1B | 1 (1) | 1 (1) | 0.08% (4) | -$84.53 | -$20.14 | -$84.18 | -$0.56 | -$20.14 | -$30.83 (Ex-NMR) | -$3.16 / -$16.98 (BOTH_NEG) | NO_V41 | EXCL (MTM_DELTA_LE_0) |
| `SYS_SIDE_HEAT_6PCT` | 1C | 4 (2) | 4 (2) | 7.26% (368) | +$167.40 | +$224.88 | +$167.01 | +$236.95 | +$24.39 | +$24.39 (Ex-RIVER) | +$0.63 / +$224.25 (BOTH_NON_NEG) | +$217.86 (-$18.80) | EXCL (TP_SAC_GT_4PCT) |

### 3.2 Lab 1B Censoring Bounds, Friction (`taker_0/5/10`), & `BLIND_PE_945` / `NO_PE` Baseline

| Scope | Rule | Trig (n_eff) | Liq/TP/Open | P(Liq|trig)% | [lo, hi] vs 47.86% | ΔOpt / ΔNeu / ΔPes / ΔReal | Taker 0/5/10 NEU |
|---|---|---|---|---|---|---|---|
| f3_native | `NO_PE` | 0 (0) | 0/0/0 | 0.00% | [0.00, 0.00]% (BE-) | $0.00 / $0.00 / $0.00 / $0.00 | $0.00 / $0.00 / $0.00 |
| f3_native | `BLIND_PE_945` | 35 (25) | 12/7/15 | 60.00% | [34.29, 77.14]% (BE+) | +$297.18 / +$49.20 / -$181.06 / -$181.48 | +$51.88 / +$49.20 / +$46.51 |
| f3_native | `CPE_L1_COLLAPSE` | 10 (9) | 5/3/2 | 62.50% | [50.00, 70.00]% (BE+) | +$72.08 / +$42.82 / +$17.27 / +$17.25 | +$43.32 / +$42.82 / +$42.32 |
| f3_native | `CPE_COMBO_L1_FLOW` | 8 (7) | 4/2/2 | 66.67% | [50.00, 75.00]% (BE+) | +$64.55 / +$35.29 / +$9.73 / +$9.72 | +$35.71 / +$35.29 / +$34.86 |
| f3_native | `CPE_DEAD_BOUNCE_945` | 5 (4) | 1/2/1 | 25.00% | [20.00, 40.00]% (BE-) | +$66.86 / -$5.94 / -$61.33 / -$61.50 | -$5.46 / -$5.94 / -$6.42 |
| f3_tier_expanded | `NO_PE` | 0 (0) | 0/0/0 | 0.00% | [0.00, 0.00]% (BE-) | $0.00 / $0.00 / $0.00 / $0.00 | $0.00 / $0.00 / $0.00 |
| f3_tier_expanded | `BLIND_PE_945` | 79 (25) | 27/16/34 | 60.00% | [34.18, 77.22]% (BE+) | +$1050.12 / +$251.27 / -$282.58 / -$279.61 | +$258.59 / +$251.27 / +$243.94 |
| f3_tier_expanded | `CPE_L1_COLLAPSE` | 20 (9) | 11/6/3 | 64.71% | [55.00, 70.00]% (BE+) | +$212.14 / +$175.55 / +$144.45 / +$144.49 | +$177.13 / +$175.55 / +$173.97 |
| f3_tier_expanded | `CPE_COMBO_L1_FLOW` | 18 (7) | 10/5/3 | 66.67% | [55.56, 72.22]% (BE+) | +$204.60 / +$168.02 / +$136.91 / +$136.96 | +$169.53 / +$168.02 / +$166.51 |
| f3_tier_expanded | `CPE_DEAD_BOUNCE_945` | 9 (5) | 1/4/2 | 14.29% | [11.11, 33.33]% (BE-) | +$172.24 / -$20.14 / -$84.18 / -$84.53 | -$19.24 / -$20.14 / -$21.04 |
| dedup_ex_v2_native | `NO_PE` | 0 (0) | 0/0/0 | 0.00% | [0.00, 0.00]% (BE-) | $0.00 / $0.00 / $0.00 / $0.00 | $0.00 / $0.00 / $0.00 |
| dedup_ex_v2_native | `BLIND_PE_945` | 87 (36) | 31/19/31 | 55.36% | [35.63, 71.26]% (BE+) | +$612.60 / +$75.95 / -$405.31 / -$404.37 | +$82.83 / +$75.95 / +$69.07 |
| dedup_ex_v2_native | `CPE_L1_COLLAPSE` | 26 (13) | 14/8/4 | 63.64% | [53.85, 69.23]% (BE+) | +$158.49 / +$100.42 / +$49.66 / +$49.62 | +$102.21 / +$100.42 / +$98.63 |
| dedup_ex_v2_native | `CPE_COMBO_L1_FLOW` | 22 (11) | 12/6/4 | 66.67% | [54.55, 72.73]% (BE+) | +$143.42 / +$85.36 / +$34.59 / +$34.55 | +$87.00 / +$85.36 / +$83.72 |
| dedup_ex_v2_native | `CPE_DEAD_BOUNCE_945` | 18 (9) | 7/6/3 | 46.67% | [38.89, 55.56]% (BE-) | +$165.71 / +$11.34 / -$101.63 / -$101.99 | +$13.18 / +$11.34 / +$9.50 |

### 3.3 `CPE_DEAD_BOUNCE_945` Anti-Lookahead & K=0 Bounce Sensitivity (`80/120/160/200 bps`)

- **Causal Anti-Lookahead Verified**: 1 Hz samples strictly clipped `sec_epoch <= cutoff_sec` (`future_samples_dropped_total=0`) and pre-blackbox 1m prices fetched via `strict_prev_idx` prior to computing post-`-500 bps` bounce.

| Threshold | Scope | Trig | Liq/TP/Open | P(Liq|trig)% | [lo, hi]% | ΔOpt | ΔNeu | ΔPes | ΔReal |
|---|---|---|---|---|---|---|---|---|---|
| 80 bps | f3_native | 0 | 0/0/0 | 0.00% | [0.00, 0.00]% | $0.00 | $0.00 | $0.00 | $0.00 |
| 80 bps | f3_tier_expanded | 1 | 0/0/1 | 0.00% | [0.00, 100.00]% | +$118.92 | -$0.66 | -$9.31 | -$9.48 |
| 80 bps | dedup_ex_v2_native | 6 | 3/2/1 | 60.00% | [50.00, 66.67]% | +$14.05 | +$5.27 | +$3.09 | +$3.06 |
| 120 bps | f3_native | 5 | 1/2/1 | 25.00% | [20.00, 40.00]% | +$66.86 | -$5.94 | -$61.33 | -$61.50 |
| 120 bps | f3_tier_expanded | 9 | 1/4/2 | 14.29% | [11.11, 33.33]% | +$172.24 | -$20.14 | -$84.18 | -$84.53 |
| 120 bps | dedup_ex_v2_native | 18 | 7/6/3 | 46.67% | [38.89, 55.56]% | +$165.71 | +$11.34 | -$101.63 | -$101.99 |
| 160 bps | f3_native | 8 | 2/2/3 | 40.00% | [25.00, 62.50]% | +$75.34 | -$4.90 | -$65.64 | -$65.83 |
| 160 bps | f3_tier_expanded | 17 | 3/4/8 | 33.33% | [17.65, 64.71]% | +$269.51 | -$43.34 | -$169.82 | -$170.46 |
| 160 bps | dedup_ex_v2_native | 26 | 11/6/7 | 57.89% | [42.31, 69.23]% | +$215.51 | +$46.25 | -$77.41 | -$77.82 |
| 200 bps | f3_native | 8 | 2/2/3 | 40.00% | [25.00, 62.50]% | +$75.34 | -$4.90 | -$65.64 | -$65.83 |
| 200 bps | f3_tier_expanded | 17 | 3/4/8 | 33.33% | [17.65, 64.71]% | +$269.51 | -$43.34 | -$169.82 | -$170.46 |
| 200 bps | dedup_ex_v2_native | 28 | 11/7/8 | 55.00% | [39.29, 67.86]% | +$189.05 | -$17.95 | -$167.90 | -$168.39 |

> **Rust V4.3 1B Parity Note**: 1B simulation operates on inter-tier deduplicated flight_blackbox_60s events, whereas Rust V4.3 will read each position's per-position 60s ring buffer directly (no tier-blind dedup); f3_tier_expanded projects cross-tier parity.

### 3.4 Lab 1C `open_snap_15m` Parity & Admissible Combos

- **`open_snap_15m` Parity**: `snaps_checked=576`, `exact_count_matches=576`, `cell_exact_counts=4608/4608`, `trigger_agreements=4510/4608` (`97.8733%`), `mean_abs_upnl_diff_usd=+$1.0182`, `mean_abs_count_diff=0.000000`, `max_abs_drift_e8=0`.
- **`SYS_SIDE_HEAT_6PCT` Details**: `blocked_hours_short=21.63h`, `blocked_hours_long=17.25h`, `open_lt12_avoided_f3=1` (L=0, S=1, uPnL=`-$22.83`), `open_lt12_avoided_v1=2` (`-$29.43`).

| Combo | Status | Reason | Components | Orthogonality / Skip Info |
|---|---|---|---|---|
| `COMBO_1A_PLUS_1B` | SKIPPED | COMPONENT_FAILED_TP_SAC_4PCT_OR_MTM_LE_0 | - | elig_veto=[], elig_1b=['CPE_L1_COLLAPSE', 'CPE_COMBO_L1_FLOW'] |
| `COMBO_1B_PLUS_1C` | SKIPPED | COMPONENT_FAILED_TP_SAC_4PCT_OR_MTM_LE_0 | - | elig_veto=[], elig_1b=['CPE_L1_COLLAPSE', 'CPE_COMBO_L1_FLOW'] |

## 4. Strategic Realism Gate `H43-09 @ 72h` `[EMPIRICAL_REAL_72H]` + `[BOUNDED_OHLC_1M_PROXY]`

### 4.1 Hold Duration `< 1.0 s` Decomposition (`< 2 s` / `< 5 s` Reference)

| Slice | Seg | Trades | Base Real | Base MTM | <1s Excl (#/%) | <1s Rem MTM | <2s Excl / Rem MTM | <5s Excl / Rem MTM |
|---|---|---|---|---|---|---|---|---|
| F3 | Global | 5250 | -$138.95 | -$850.13 | 159 (3.03%) | -$875.07 | 325 (6.19%) / -$896.87 | 683 (13.01%) / -$955.00 |
| F3 | Ex-EDEN | 3867 | -$112.70 | -$822.06 | 83 (2.15%) | -$838.52 | 146 (3.78%) / -$850.98 | 357 (9.23%) / -$892.35 |
| M1FortressV3 | Global | 2943 | -$201.14 | -$529.53 | 79 (2.68%) | -$539.28 | 166 (5.64%) / -$550.97 | 356 (12.10%) / -$581.18 |
| M1FortressV3 | Ex-EDEN | 2253 | -$257.26 | -$583.83 | 38 (1.69%) | -$590.33 | 70 (3.11%) / -$596.87 | 184 (8.17%) / -$618.33 |
| M4FortressV3 | Global | 2307 | +$62.19 | -$320.60 | 80 (3.47%) | -$335.78 | 159 (6.89%) / -$345.91 | 327 (14.17%) / -$373.81 |
| M4FortressV3 | Ex-EDEN | 1614 | +$144.55 | -$238.24 | 45 (2.79%) | -$248.19 | 76 (4.71%) / -$254.12 | 173 (10.72%) / -$274.02 |
| V1 | Global | 7123 | -$445.43 | -$1212.30 | 346 (4.86%) | -$1259.39 | 684 (9.60%) / -$1304.55 | 1252 (17.58%) / -$1389.18 |
| V1 | Ex-EDEN | 4132 | -$60.46 | -$824.25 | 86 (2.08%) | -$838.93 | 159 (3.85%) / -$853.26 | 363 (8.79%) / -$896.41 |
| V2 | Global | 7255 | -$358.65 | -$1151.60 | 349 (4.81%) | -$1201.05 | 684 (9.43%) / -$1245.09 | 1256 (17.31%) / -$1330.36 |
| V2 | Ex-EDEN | 4245 | -$92.26 | -$880.63 | 86 (2.03%) | -$895.90 | 158 (3.72%) / -$910.17 | 359 (8.46%) / -$952.15 |
| Ref | Global | 10699 | -$504.97 | -$961.70 | 805 (7.52%) | -$1103.43 | 1383 (12.93%) / -$1201.70 | 2317 (21.66%) / -$1368.65 |
| Ref | Ex-EDEN | 5912 | -$123.63 | -$576.77 | 86 (1.45%) | -$593.64 | 186 (3.15%) / -$610.02 | 463 (7.83%) / -$655.41 |
| M3 | Global | 2722 | +$339.28 | -$474.53 | 62 (2.28%) | -$484.25 | 117 (4.30%) / -$494.38 | 216 (7.94%) / -$519.15 |
| M3 | Ex-EDEN | 2722 | +$339.28 | -$474.53 | 62 (2.28%) | -$484.25 | 117 (4.30%) / -$494.38 | 216 (7.94%) / -$519.15 |
| ALL_11 | Global | 33049 | -$1108.73 | -$4650.27 | 1721 (5.21%) | -$4923.19 | 3193 (9.66%) / -$5142.60 | 5724 (17.32%) / -$5562.34 |
| ALL_11 | Ex-EDEN | 20878 | -$49.78 | -$3578.25 | 403 (1.93%) | -$3651.24 | 766 (3.67%) / -$3718.81 | 1758 (8.42%) / -$3915.48 |
| F3:Tier100 | Global | 1214 | -$5.25 | -$33.65 | 41 (3.38%) | -$35.25 | 84 (6.92%) / -$36.63 | 178 (14.66%) / -$39.57 |
| F3:Tier100 | Ex-EDEN | 851 | -$11.75 | -$39.56 | 16 (1.88%) | -$40.18 | 29 (3.41%) / -$40.60 | 81 (9.52%) / -$42.20 |
| F3:Tier200 | Global | 1251 | +$4.74 | -$48.10 | 37 (2.96%) | -$50.65 | 79 (6.31%) / -$53.30 | 168 (13.43%) / -$58.57 |
| F3:Tier200 | Ex-EDEN | 894 | -$5.77 | -$57.42 | 15 (1.68%) | -$58.51 | 28 (3.13%) / -$59.30 | 79 (8.84%) / -$62.28 |
| F3:Tier1000 | Global | 1302 | -$102.43 | -$348.98 | 42 (3.23%) | -$358.02 | 78 (5.99%) / -$363.51 | 162 (12.44%) / -$381.79 |
| F3:Tier1000 | Ex-EDEN | 981 | -$74.72 | -$321.24 | 26 (2.65%) | -$327.24 | 43 (4.38%) / -$331.29 | 92 (9.38%) / -$343.15 |
| F3:Tier2000 | Global | 1483 | -$36.01 | -$419.41 | 39 (2.63%) | -$431.15 | 84 (5.66%) / -$443.44 | 175 (11.80%) / -$475.06 |
| F3:Tier2000 | Ex-EDEN | 1141 | -$20.45 | -$403.85 | 26 (2.28%) | -$412.60 | 46 (4.03%) / -$419.79 | 105 (9.20%) / -$444.72 |

### 4.2 Real L1 Liquidity Audit (`min_bid_l1_e8` / `min_ask_l1_e8` `[BOUNDED_OHLC_1M_PROXY]`)

| Slice | Seg | Valid/Tot | % Clip>L1 (#) | p50 | p90 (max) | Base MTM | Pro-Rata L1 MTM | Excess 5bps MTM | Ex-1s+5bps MTM |
|---|---|---|---|---|---|---|---|---|---|
| Uni:M1 | Global | 16832/16832 | 98.61% (16598) | 143.4900 | 2265.6500 (221581.77) | -$2676.03 | -$1184.18 | -$3784.58 | -$3861.67 |
| Uni:M1 | Ex-EDEN | 10620/10620 | 97.92% (10399) | 79.9747 | 1978.4147 (221581.77) | -$2089.91 | -$1178.30 | -$2857.29 | -$2872.22 |
| Uni:M4 | Global | 13495/13495 | 97.55% (13164) | 126.3256 | 2208.2630 (143370.02) | -$1499.70 | -$1502.05 | -$2478.81 | -$2564.81 |
| Uni:M4 | Ex-EDEN | 7536/7536 | 96.22% (7251) | 61.6858 | 1590.8970 (143370.02) | -$1013.81 | -$1496.33 | -$1662.20 | -$1684.98 |
| Uni:M3 | Global | 2722/2722 | 91.70% (2496) | 12.8101 | 127.7448 (15056.55) | -$474.53 | -$815.00 | -$719.89 | -$724.27 |
| Uni:M3 | Ex-EDEN | 2722/2722 | 91.70% (2496) | 12.8101 | 127.7448 (15056.55) | -$474.53 | -$815.00 | -$719.89 | -$724.27 |
| Uni:F3 | Global | 5250/5250 | 97.73% (5131) | 86.9534 | 1665.3407 (220069.70) | -$850.13 | -$696.74 | -$1220.75 | -$1235.46 |
| Uni:F3 | Ex-EDEN | 3867/3867 | 97.26% (3761) | 68.7170 | 1623.5135 (220069.70) | -$822.06 | -$694.55 | -$1122.38 | -$1131.95 |
| F3:Tier100 | Global | 1214/1214 | 96.71% (1174) | 39.6781 | 467.6576 (11126.32) | -$33.65 | -$25.98 | -$48.85 | -$49.86 |
| F3:Tier100 | Ex-EDEN | 851/851 | 95.53% (813) | 21.0050 | 417.7833 (11126.32) | -$39.56 | -$25.52 | -$50.06 | -$50.46 |
| F3:Tier200 | Global | 1251/1251 | 97.68% (1222) | 65.8868 | 754.2791 (22252.63) | -$48.10 | -$50.21 | -$78.38 | -$79.96 |
| F3:Tier200 | Ex-EDEN | 894/894 | 96.98% (867) | 37.8653 | 750.3838 (22252.63) | -$57.42 | -$49.14 | -$79.22 | -$79.91 |
| F3:Tier1000 | Global | 1302/1302 | 98.16% (1278) | 101.4466 | 2529.5566 (111266.16) | -$348.98 | -$242.38 | -$465.65 | -$471.00 |
| F3:Tier1000 | Ex-EDEN | 981/981 | 97.96% (961) | 79.9747 | 2729.8122 (111266.16) | -$321.24 | -$242.11 | -$415.83 | -$419.35 |
| F3:Tier2000 | Global | 1483/1483 | 98.25% (1457) | 133.6569 | 4245.9782 (220069.70) | -$419.41 | -$378.17 | -$627.87 | -$634.65 |
| F3:Tier2000 | Ex-EDEN | 1141/1141 | 98.16% (1120) | 125.8971 | 3615.2500 (220069.70) | -$403.85 | -$377.78 | -$577.27 | -$582.23 |

- **`H43-09` Provisional Verdict**: **`CRITICAL_RED_FLAG`** (`final_decision_deferred_to_168h=True`)
- **Rationale**: Provisional red flag: F3 <1s rem MTM (Global=$-875.07, Ex-EDEN=$-838.52), <1s=3.03%. Final decision deferred to 168h EOF.
- **Criteria**: `f3_global_lt_1s_rem_mtm=-$875.07`, `f3_ex_eden_lt_1s_rem_mtm=-$838.52`, `f3_global_lt_1s_excl=3.03%`, `f3_ex_1s_5bps_mtm=-$1235.46`, `f3_pct_clip_gt_l1=97.73%`.

## 5. Definitive Blind Pre-Registration Act (`oos_split_pulse = 4320`)

- **Holm-Bonferroni Accounting**: `M_cum_live=329`, `M_cum_research_prev=388`, `M_cum_research_new_v2=3`, `M_cum_research_dev=391`, `K_prereg_v2=2`, `M_cum_research_blind=393`, `M_cum_research_effective=391` (`blind_oos_window=4321..4334`).

| M_cum_research | Phase | t_crit (alpha=0.01) | t_crit (alpha=0.05) |
|---|---|---|---|
| 388 | Prev V4.3 (65h) | 4.2079 | 3.8286 |
| 391 | V2 Dev (72h, +3 new) | 4.2097 | 3.8305 |
| 393 | V2 Blind EOF (+K=2) | 4.2108 | 3.8318 |

### 5.1 Frozen Pre-Registered Candidates

| Rank | Candidate | Fam | param_sha256 | frozen_params | Dev ΔMTM (Pes) | ΔReal | Liqs (n_eff) | TP_Sac% | ExE / Ex-RIVER | LOSO Min | V4.1 Global | H1/H2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `CPE_L1_COLLAPSE` | 1B | `2a4dc75a548bca64774649ec327ea59ee1503dfc506ec9f7d00147b556ac1135` | `{"adverse_l1_collapse_ratio_max":0.05,"family":"1B","rule_id":"CPE_L1_COLLAPSE"}` | +$175.55 (+$144.45) | +$144.49 | 11 (3) | 0.12% | +$99.99 / +$93.07 | +$93.07 | N/A | H1_NEG_H2_POS |
| 2 | `CPE_COMBO_L1_FLOW` | 1B | `08949ff2890d64f4eb7461d9e9a0cb060b3124b3b0aa5bf7279ddb69ee1251f0` | `{"adverse_delta_mid_60s_bps_min":100.0,"adverse_l1_collapse_ratio_max":0.05,"adverse_ofi_60s_min":0.25,"family":"1B","rule_id":"CPE_COMBO_L1_FLOW"}` | +$168.02 (+$136.91) | +$136.96 | 10 (2) | 0.10% | +$92.46 / +$85.54 | +$85.54 | N/A | H1_NEG_H2_POS |

### 5.2 Excluded Candidates

| Candidate | Fam | TP_Sac% | Dev ΔMTM NEU | Exclusion Reasons |
|---|---|---|---|---|
| `A24_STREAK_60M` | 1A | 7.30% | +$174.49 | TP_SAC_GT_4PCT |
| `SYM_DIR_DRIFT_6H_600` | 1A | 5.33% | +$197.31 | TP_SAC_GT_4PCT |
| `CPE_DEAD_BOUNCE_945` | 1B | 0.08% | -$20.14 | MTM_DELTA_LE_0 |
| `SYS_SIDE_HEAT_6PCT` | 1C | 7.26% | +$224.88 | TP_SAC_GT_4PCT |

### 5.3 Verbatim Monday 168h Blind OOS Gate CLI

```powershell
python -B scripts/research/lab_v43_antiliq_runner.py --snapshot-dir data_local/audit_v421_168h_eof/vault_v4_168h --v41-dir data_local/audit_v41_eof_final --oos-split-pulse 4320 --json-out data_local/audit_v421_168h_eof/lab_v43_antiliq_v2_168h_blind_oos.json --md-out DOCS/LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md
```
