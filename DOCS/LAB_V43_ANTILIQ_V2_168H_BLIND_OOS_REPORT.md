# VORTEX-ALFA V4.3 Lab Anti-Liq V2 — 168h Blind OOS Evaluation

- **Epistemic Tags**: [EMPIRICAL_REAL_72H], [COUNTERFACTUAL_E8], [BOUNDED_OHLC_1M_PROXY]
- **CANONICAL_SHA256**: `ba0396da2763e985266b7a2dc42f8f92f1657c5a6e1c1058cb2f553e16f08ddc`

## 1. Snapshot Forensic Parity & Baseline `[EMPIRICAL_REAL_72H]`

| Forensic Check | Observed Value |
|---|---|
| `run_id` / `run_mode` | `v4_run_1797297307911698424` / `TRAIN_DEV_AND_STRICT_BLIND_OOS` |
| Pulse Span & Split | `p=1..10079` (n=10079, ge_4320=`True`), `oos_split_pulse=4320`, `blind_oos_pulses=5759` |
| Portfolios & Gaps | `portfolios = 44/44`, `pulse_gaps=0`, `corrupt_jsonl_lines=0`, `has_v41=True` |
| 15m Snap Parity & E8 Drift | `open_snap_15m_snaps_total=7381` (`diff=0`), `max_abs_drift_e8=0` (port=0, tr=0) |
| SCAR-LOCK & Parity Gate | `scar_lock_clean=True`, `parity_ok=True`, `k_prereg_v2=3` |
| F3 DEV / FULL Baseline | DEV: `trades=5314`, `liqs=35`, `n_eff=13`, `tp=5112`, `open=6`, `mid_pulse=2160` | FULL: `trades=11789`, `open=52` |
| Lab 1A Live A2.4 Parity | `total_storm_shield_vetoes=2639` (`p=123..5571`, `p1361..1763=500`, `min_med2=42.7664`, `post_2243=429`), phase-lag `p2243..2408` F3 trades=`185` (liqs=`0`) |

## 2. K=0 Delta `65.1h -> 72.0h` & Flight Blackbox Census `[EMPIRICAL_REAL_72H]`

Timestamps UTC: `p3909=2026-12-17T18:24:10Z`, `p4320=2026-12-18T01:15:11Z`, `eof(p10079)=2026-12-22T01:14:16Z`.

| Cohort | <=3909 | Δ(3910..4320) | <=4320 | >4320 | Full EOF |
|---|---|---|---|---|---|
| All-11 | 96 | +13 | 109 | 118 | 227 |
| dedup_ex_v2 | 59 | +9 | 68 | 79 | 147 |
| F3 | 22 | +5 | 27 | 40 | 67 |
| M1FortressV3 | 14 | +5 | 19 | 19 | 38 |
| M4FortressV3 | 8 | +0 | 8 | 21 | 29 |

| Window | Cohort | EDEN_PRE_RELEASE | EDEN_POST_RELEASE | NON_EDEN_CALM_SWAN | Total |
|---|---|---|---|---|---|
| <=4320 | All-11 | 32 | 14 | 63 | 109 |
| <=4320 | dedup_ex_v2 | 16 | 10 | 42 | 68 |
| <=4320 | F3 | 0 | 5 | 22 | 27 |
| Full EOF | All-11 | 32 | 62 | 133 | 227 |
| Full EOF | dedup_ex_v2 | 16 | 42 | 89 | 147 |
| Full EOF | F3 | 0 | 21 | 46 | 67 |

| Cohort | n_eff Global (<=3909 / Δ / <=4320 / Full) | n_eff Ex-EDEN (<=3909 / Δ / <=4320 / Full) |
|---|---|---|
| All-11 | 12 / +3 / 15 / 36 | 6 / +3 / 9 / 24 |
| dedup_ex_v2 | 11 / +3 / 14 / 35 | 5 / +3 / 8 / 23 |
| F3 | 6 / +3 / 9 / 25 | 5 / +3 / 8 / 18 |

- **EOF Open Positions (`DLiq < 12%`, Long & Short)**: `total_open=55`, `f3_open=21`, `min_dliq_pct=3.4280%`, `sum_upnl_usd=-$1295.0673`, `by_symbol_side={ 1000PEPEUSDT_Long:7, AAVEUSDT_Short:2, ALGOUSDT_Long:14, EDENUSDT_Long:12, ENAUSDT_Long:1, IOTXUSDT_Long:7, LINKUSDT_Short:8, NMRUSDT_Long:2, RIVERUSDT_Long:2 }`.
- **`flight_blackbox_60s` Census**: `near_liq_10pct_total=372`, `isolated_liq_total=107`, `near_le_3909=177`, `near_gt_3909=195`, `cf_near_liq_total=262`, `f3_native_total=69`, `f3_tier_expanded_total=181`, `unmatched_cf_near_liq=0`, `future_samples_dropped_total=0`, `malformed_eof_lines_skipped=0`.

## 3. SCAR-LOCK F-01..F-13 Purge & Surgical V2 Catalog `[COUNTERFACTUAL_E8]`

- **SCAR-LOCK F-01..F-13 Purge**: Purged all 31 forbidden tokens (incl. `A24_DUAL_REL`, `A24_AFTERSHOCK_6H_55`, `A24_STREAK_120M`, `CPE_OFI_FLOW`, `CPE_BALLISTIC_SPEED`, `SYS_BTC_4H_150`, `SYS_BREADTH_4H_70`, `SYS_COMBO_BREADTH_STRESS`, `SYS_PORT_STRESS_3X300`, plus `VC80..Q3`, `BLIND_STOP_*`) and zero symbol-name blacklists/constants in any rule (`scar_lock_clean=True`).

### 3.1 Comparative Matrix (`TRAIN_DEV p=1..4320`, F3 Global & Ex-EDEN)

| Candidate | Fam | Liqs(n_eff) | ExE Liqs(n_eff) | TP_Sac% | ΔRealized | ΔMTM NEU | ΔMTM PES | ExE NEU | Ex-RIVER | LOSO Min (Worst) | H1 / H2 (Verdict) | V4.1 Global (ExE) | Prereg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `A24_STREAK_60M` | 1A | 5 (1) | 0 (0) | 7.24% (370) | +$174.49 | +$174.49 | +$174.49 | $0.00 | +$174.49 | $0.00 (Ex-EDEN) | $0.00 / +$174.49 (BOTH_NON_NEG) | -$14.24 ($0.00) | EXCL (TP_SAC_GT_4PCT) |
| `SYM_DIR_DRIFT_6H_600` | 1A | 7 (3) | 7 (3) | 5.28% (270) | +$197.31 | +$197.31 | +$197.31 | +$205.57 | -$40.75 | -$40.75 (Ex-RIVER) | -$29.24 / +$226.55 (H1_NEG_H2_POS) | +$354.67 (-$1.59) | EXCL (TP_SAC_GT_4PCT) |
| `CPE_L1_COLLAPSE` | 1B | 11 (3) | 7 (3) | 0.16% (8) | +$159.52 | +$159.52 | +$159.52 | +$83.96 | +$85.27 | +$83.96 (Ex-EDEN) | -$26.83 / +$186.35 (H1_NEG_H2_POS) | NO_V41 | PREREG #1 |
| `CPE_COMBO_L1_FLOW` | 1B | 10 (2) | 6 (2) | 0.14% (7) | +$151.99 | +$151.99 | +$151.99 | +$76.43 | +$77.74 | +$76.43 (Ex-EDEN) | -$23.67 / +$175.65 (H1_NEG_H2_POS) | NO_V41 | PREREG #2 |
| `CPE_DEAD_BOUNCE_945` | 1B | 2 (2) | 2 (2) | 0.08% (4) | +$55.87 | +$55.87 | +$55.87 | +$75.45 | +$55.87 | -$12.05 (Ex-UNI) | -$3.16 / +$59.03 (H1_NEG_H2_POS) | NO_V41 | PREREG #3 |
| `SYS_SIDE_HEAT_6PCT` | 1C | 4 (2) | 4 (2) | 8.18% (418) | +$204.05 | +$206.92 | +$204.09 | +$221.17 | +$6.42 | +$6.42 (Ex-RIVER) | -$0.05 / +$206.97 (H1_NEG_H2_POS) | +$217.86 (-$18.80) | EXCL (TP_SAC_GT_4PCT) |

### 3.1b Strict Blind OOS Matrix (`p=4321..10079`)

| Candidate | Fam | Liqs(n_eff) | ExE Liqs(n_eff) | TP_Sac% | ΔRealized | ΔMTM NEU | ΔMTM PES | ExE NEU | Ex-RIVER | LOSO Min (Worst) | H1 / H2 (Verdict) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `A24_STREAK_60M` | 1A | 0 (0) | 0 (0) | 0.29% (18) | -$5.86 | -$5.86 | -$5.86 | $0.00 | -$5.86 | -$5.86 (Ex-ENA) | -$5.86 / $0.00 (H1_NEG_H2_POS) |
| `SYM_DIR_DRIFT_6H_600` | 1A | 8 (2) | 0 (0) | 12.00% (749) | +$163.56 | +$163.56 | +$163.56 | -$44.51 | +$197.56 | -$44.51 (Ex-EDEN) | +$201.21 / -$37.66 (H1_POS_H2_NEG) |
| `CPE_L1_COLLAPSE` | 1B | 7 (3) | 1 (1) | 0.05% (3) | -$169.72 | -$62.66 | -$169.68 | -$38.03 | -$62.66 | -$94.23 (Ex-STRK) | -$28.77 / -$33.89 (BOTH_NEG) |
| `CPE_COMBO_L1_FLOW` | 1B | 6 (2) | 0 (0) | 0.05% (3) | -$115.72 | -$88.14 | -$115.67 | -$63.51 | -$88.14 | -$88.14 (Ex-RIVER) | -$25.46 / -$62.68 (BOTH_NEG) |
| `CPE_DEAD_BOUNCE_945` | 1B | 1 (1) | 1 (1) | 0.06% (4) | -$80.51 | -$65.86 | -$80.53 | -$65.86 | -$26.73 | -$115.94 (Ex-STRK) | -$0.29 / -$65.56 (BOTH_NEG) |
| `SYS_SIDE_HEAT_6PCT` | 1C | 16 (3) | 8 (2) | 26.86% (1676) | +$498.51 | +$641.48 | +$497.90 | +$386.61 | +$650.69 | +$336.67 (Ex-ENA) | +$427.88 / +$213.61 (BOTH_NON_NEG) |

### 3.2 Lab 1B Censoring Bounds, Friction (`taker_0/5/10`), & `BLIND_PE_945` / `NO_PE` Baseline

| Scope | Rule | Trig (n_eff) | Liq/TP/Open | P(Liq|trig)% | [lo, hi] vs 47.86% | ΔOpt / ΔNeu / ΔPes / ΔReal | Taker 0/5/10 NEU |
|---|---|---|---|---|---|---|---|
| f3_native | `NO_PE` | 0 (0) | 0/0/0 | 0.00% | [0.00, 0.00]% (BE-) | $0.00 / $0.00 / $0.00 / $0.00 | $0.00 / $0.00 / $0.00 |
| f3_native | `BLIND_PE_945` | 69 (52) | 31/18/0 | 44.93% | [44.93, 44.93]% (BE-) | +$103.89 / +$103.89 / +$103.89 / +$103.89 | +$109.18 / +$103.89 / +$98.60 |
| f3_native | `CPE_L1_COLLAPSE` | 20 (17) | 8/5/0 | 40.00% | [40.00, 40.00]% (BE-) | +$12.00 / +$12.00 / +$12.00 / +$12.00 | +$13.47 / +$12.00 / +$10.53 |
| f3_native | `CPE_COMBO_L1_FLOW` | 15 (13) | 6/4/0 | 40.00% | [40.00, 40.00]% (BE-) | -$25.76 / -$25.76 / -$25.76 / -$25.76 | -$24.81 / -$25.76 / -$26.71 |
| f3_native | `CPE_DEAD_BOUNCE_945` | 8 (7) | 3/3/0 | 37.50% | [37.50, 37.50]% (BE-) | +$117.01 / +$117.01 / +$117.01 / +$117.01 | +$117.77 / +$117.01 / +$116.24 |
| f3_tier_expanded | `NO_PE` | 0 (0) | 0/0/0 | 0.00% | [0.00, 0.00]% (BE-) | $0.00 / $0.00 / $0.00 / $0.00 | $0.00 / $0.00 / $0.00 |
| f3_tier_expanded | `BLIND_PE_945` | 181 (52) | 67/44/27 | 43.51% | [37.02, 51.93]% (BE-) | +$982.56 / +$553.00 / +$139.94 / +$139.68 | +$569.33 / +$553.00 / +$536.66 |
| f3_tier_expanded | `CPE_L1_COLLAPSE` | 49 (17) | 18/11/10 | 46.15% | [36.73, 57.14]% (BE-) | +$377.35 / +$96.85 / -$10.17 / -$10.20 | +$101.01 / +$96.85 / +$92.70 |
| f3_tier_expanded | `CPE_COMBO_L1_FLOW` | 37 (13) | 16/10/4 | 48.48% | [43.24, 54.05]% (BE+) | +$96.56 / +$63.85 / +$36.32 / +$36.27 | +$66.66 / +$63.85 / +$61.04 |
| f3_tier_expanded | `CPE_DEAD_BOUNCE_945` | 18 (9) | 3/8/3 | 20.00% | [16.67, 33.33]% (BE-) | +$166.56 / -$9.98 / -$24.65 / -$24.64 | -$7.97 / -$9.98 / -$11.99 |
| dedup_ex_v2_native | `NO_PE` | 0 (0) | 0/0/0 | 0.00% | [0.00, 0.00]% (BE-) | $0.00 / $0.00 / $0.00 / $0.00 | $0.00 / $0.00 / $0.00 |
| dedup_ex_v2_native | `BLIND_PE_945` | 167 (75) | 70/50/0 | 41.92% | [41.92, 41.92]% (BE-) | -$51.34 / -$51.34 / -$51.34 / -$51.34 | -$38.94 / -$51.34 / -$63.73 |
| dedup_ex_v2_native | `CPE_L1_COLLAPSE` | 55 (29) | 24/15/0 | 43.64% | [43.64, 43.64]% (BE-) | -$21.44 / -$21.44 / -$21.44 / -$21.44 | -$17.21 / -$21.44 / -$25.68 |
| dedup_ex_v2_native | `CPE_COMBO_L1_FLOW` | 45 (24) | 19/13/0 | 42.22% | [42.22, 42.22]% (BE-) | -$101.25 / -$101.25 / -$101.25 / -$101.25 | -$97.81 / -$101.25 / -$104.70 |
| dedup_ex_v2_native | `CPE_DEAD_BOUNCE_945` | 27 (15) | 10/11/0 | 37.04% | [37.04, 37.04]% (BE-) | +$81.21 / +$81.21 / +$81.21 / +$81.21 | +$83.80 / +$81.21 / +$78.63 |

### 3.3 `CPE_DEAD_BOUNCE_945` Anti-Lookahead & K=0 Bounce Sensitivity (`80/120/160/200 bps`)

- **Causal Anti-Lookahead Verified**: 1 Hz samples strictly clipped `sec_epoch <= cutoff_sec` (`future_samples_dropped_total=0`) and pre-blackbox 1m prices fetched via `strict_prev_idx` prior to computing post-`-500 bps` bounce.

| Threshold | Scope | Trig | Liq/TP/Open | P(Liq|trig)% | [lo, hi]% | ΔOpt | ΔNeu | ΔPes | ΔReal |
|---|---|---|---|---|---|---|---|---|---|
| 80 bps | f3_native | 2 | 1/0/0 | 50.00% | [50.00, 50.00]% | +$49.79 | +$49.79 | +$49.79 | +$49.79 |
| 80 bps | f3_tier_expanded | 5 | 1/0/3 | 50.00% | [20.00, 80.00]% | +$223.55 | +$47.01 | +$32.34 | +$32.36 |
| 80 bps | dedup_ex_v2_native | 10 | 5/3/0 | 50.00% | [50.00, 50.00]% | +$58.47 | +$58.47 | +$58.47 | +$58.47 |
| 120 bps | f3_native | 8 | 3/3/0 | 37.50% | [37.50, 37.50]% | +$117.01 | +$117.01 | +$117.01 | +$117.01 |
| 120 bps | f3_tier_expanded | 18 | 3/8/3 | 20.00% | [16.67, 33.33]% | +$166.56 | -$9.98 | -$24.65 | -$24.64 |
| 120 bps | dedup_ex_v2_native | 27 | 10/11/0 | 37.04% | [37.04, 37.04]% | +$81.21 | +$81.21 | +$81.21 | +$81.21 |
| 160 bps | f3_native | 13 | 6/3/0 | 46.15% | [46.15, 46.15]% | +$123.24 | +$123.24 | +$123.24 | +$123.24 |
| 160 bps | f3_tier_expanded | 35 | 9/8/7 | 32.14% | [25.71, 45.71]% | +$183.12 | -$21.44 | -$46.47 | -$46.52 |
| 160 bps | dedup_ex_v2_native | 38 | 17/11/0 | 44.74% | [44.74, 44.74]% | +$127.76 | +$127.76 | +$127.76 | +$127.76 |
| 200 bps | f3_native | 17 | 7/3/0 | 41.18% | [41.18, 41.18]% | +$158.52 | +$158.52 | +$158.52 | +$158.52 |
| 200 bps | f3_tier_expanded | 54 | 10/8/17 | 27.03% | [18.52, 50.00]% | +$464.52 | +$152.86 | -$115.33 | -$115.45 |
| 200 bps | dedup_ex_v2_native | 49 | 19/13/0 | 38.78% | [38.78, 38.78]% | +$107.40 | +$107.40 | +$107.40 | +$107.40 |

> **Rust V4.3 1B Parity Note**: 1B simulation operates on inter-tier deduplicated flight_blackbox_60s events, whereas Rust V4.3 will read each position's per-position 60s ring buffer directly (no tier-blind dedup); f3_tier_expanded projects cross-tier parity.

### 3.4 Lab 1C `open_snap_15m` Parity & Admissible Combos

- **`open_snap_15m` Parity**: `snaps_checked=1342`, `exact_count_matches=563`, `cell_exact_counts=8195/10736`, `trigger_agreements=10084/10736` (`93.9270%`), `mean_abs_upnl_diff_usd=+$6.1037`, `mean_abs_count_diff=0.640741`, `max_abs_drift_e8=0`.
- **`SYS_SIDE_HEAT_6PCT` Details**: `blocked_hours_short=83.87h`, `blocked_hours_long=57.94h`, `open_lt12_avoided_f3=10` (L=10, S=0, uPnL=`-$102.33`), `open_lt12_avoided_v1=4` (`-$52.13`).

| Combo | Status | Reason | Components | Orthogonality / Skip Info |
|---|---|---|---|---|
| `COMBO_1A_PLUS_1B` | SKIPPED | COMPONENT_FAILED_TP_SAC_4PCT_OR_MTM_LE_0 | - | elig_veto=[], elig_1b=['CPE_L1_COLLAPSE', 'CPE_COMBO_L1_FLOW', 'CPE_DEAD_BOUNCE_945'] |
| `COMBO_1B_PLUS_1C` | SKIPPED | COMPONENT_FAILED_TP_SAC_4PCT_OR_MTM_LE_0 | - | elig_veto=[], elig_1b=['CPE_L1_COLLAPSE', 'CPE_COMBO_L1_FLOW', 'CPE_DEAD_BOUNCE_945'] |

## 4. Strategic Realism Gate `H43-09 @ 72h` `[EMPIRICAL_REAL_72H]` + `[BOUNDED_OHLC_1M_PROXY]`

### 4.1 Hold Duration `< 1.0 s` Decomposition (`< 2 s` / `< 5 s` Reference)

| Slice | Seg | Trades | Base Real | Base MTM | <1s Excl (#/%) | <1s Rem MTM | <2s Excl / Rem MTM | <5s Excl / Rem MTM |
|---|---|---|---|---|---|---|---|---|
| F3 | Global | 11789 | -$1388.87 | -$1875.86 | 312 (2.65%) | -$1930.18 | 646 (5.48%) / -$1977.25 | 1397 (11.85%) / -$2102.10 |
| F3 | Ex-EDEN | 8977 | -$1072.48 | -$1481.58 | 205 (2.28%) | -$1525.20 | 374 (4.17%) / -$1554.68 | 815 (9.08%) / -$1642.35 |
| M1FortressV3 | Global | 6802 | -$539.28 | -$829.57 | 173 (2.54%) | -$856.69 | 348 (5.12%) / -$881.50 | 744 (10.94%) / -$945.23 |
| M1FortressV3 | Ex-EDEN | 5321 | -$566.45 | -$799.01 | 114 (2.14%) | -$821.80 | 201 (3.78%) / -$836.11 | 440 (8.27%) / -$880.75 |
| M4FortressV3 | Global | 4987 | -$849.60 | -$1046.29 | 139 (2.79%) | -$1073.49 | 298 (5.98%) / -$1095.75 | 653 (13.09%) / -$1156.87 |
| M4FortressV3 | Ex-EDEN | 3656 | -$506.03 | -$682.57 | 91 (2.49%) | -$703.39 | 173 (4.73%) / -$718.57 | 375 (10.26%) / -$761.60 |
| V1 | Global | 13609 | -$1660.99 | -$2111.70 | 513 (3.77%) | -$2181.60 | 1033 (7.59%) / -$2250.76 | 1988 (14.61%) / -$2402.35 |
| V1 | Ex-EDEN | 9155 | -$1086.24 | -$1472.48 | 219 (2.39%) | -$1507.43 | 404 (4.41%) / -$1537.64 | 847 (9.25%) / -$1627.59 |
| V2 | Global | 13777 | -$1515.18 | -$1909.78 | 528 (3.83%) | -$1987.89 | 1041 (7.56%) / -$2056.65 | 2001 (14.52%) / -$2210.95 |
| V2 | Ex-EDEN | 9305 | -$1048.09 | -$1378.22 | 227 (2.44%) | -$1418.47 | 411 (4.42%) / -$1450.02 | 850 (9.13%) / -$1540.00 |
| Ref | Global | 18710 | -$1307.99 | -$1505.24 | 1047 (5.60%) | -$1696.37 | 1858 (9.93%) / -$1831.22 | 3286 (17.56%) / -$2091.29 |
| Ref | Ex-EDEN | 11659 | -$725.42 | -$909.64 | 243 (2.08%) | -$961.77 | 467 (4.01%) / -$997.96 | 1001 (8.59%) / -$1098.92 |
| M3 | Global | 4753 | -$131.50 | -$631.22 | 73 (1.54%) | -$643.91 | 210 (4.42%) / -$668.02 | 465 (9.78%) / -$727.22 |
| M3 | Ex-EDEN | 4753 | -$131.50 | -$631.22 | 73 (1.54%) | -$643.91 | 210 (4.42%) / -$668.02 | 465 (9.78%) / -$727.22 |
| ALL_11 | Global | 62638 | -$6004.55 | -$8033.79 | 2473 (3.95%) | -$8439.95 | 4788 (7.64%) / -$8783.90 | 9137 (14.59%) / -$9533.91 |
| ALL_11 | Ex-EDEN | 43849 | -$4063.73 | -$5873.13 | 967 (2.21%) | -$6056.78 | 1866 (4.26%) / -$6208.33 | 3978 (9.07%) / -$6636.08 |
| F3:Tier100 | Global | 2581 | -$55.29 | -$85.12 | 74 (2.87%) | -$87.81 | 155 (6.01%) / -$90.44 | 349 (13.52%) / -$96.57 |
| F3:Tier100 | Ex-EDEN | 1888 | -$44.37 | -$66.74 | 39 (2.07%) | -$68.10 | 77 (4.08%) / -$69.32 | 178 (9.43%) / -$72.48 |
| F3:Tier200 | Global | 2628 | -$85.54 | -$138.64 | 70 (2.66%) | -$143.31 | 149 (5.67%) / -$148.27 | 334 (12.71%) / -$159.65 |
| F3:Tier200 | Ex-EDEN | 1955 | -$67.66 | -$110.07 | 41 (2.10%) | -$112.83 | 78 (3.99%) / -$115.07 | 179 (9.16%) / -$121.24 |
| F3:Tier1000 | Global | 3200 | -$570.15 | -$688.76 | 88 (2.75%) | -$708.24 | 174 (5.44%) / -$722.72 | 367 (11.47%) / -$766.95 |
| F3:Tier1000 | Ex-EDEN | 2504 | -$377.89 | -$466.63 | 64 (2.56%) | -$481.91 | 111 (4.43%) / -$491.27 | 231 (9.23%) / -$520.23 |
| F3:Tier2000 | Global | 3380 | -$677.89 | -$963.34 | 80 (2.37%) | -$990.82 | 168 (4.97%) / -$1015.82 | 347 (10.27%) / -$1078.93 |
| F3:Tier2000 | Ex-EDEN | 2630 | -$582.56 | -$838.14 | 61 (2.32%) | -$862.36 | 108 (4.11%) / -$879.03 | 227 (8.63%) / -$928.41 |

### 4.2 Real L1 Liquidity Audit (`min_bid_l1_e8` / `min_ask_l1_e8` `[BOUNDED_OHLC_1M_PROXY]`)

| Slice | Seg | Valid/Tot | % Clip>L1 (#) | p50 | p90 (max) | Base MTM | Pro-Rata L1 MTM | Excess 5bps MTM | Ex-1s+5bps MTM |
|---|---|---|---|---|---|---|---|---|---|
| Uni:M1 | Global | 32486/32486 | 98.56% (32018) | 130.6110 | 2414.7330 (221581.77) | -$3935.55 | -$977.07 | -$6113.94 | -$6239.12 |
| Uni:M1 | Ex-EDEN | 22861/22861 | 98.11% (22430) | 102.4595 | 2414.3917 (221581.77) | -$3080.81 | -$780.21 | -$4677.75 | -$4730.85 |
| Uni:M4 | Global | 25399/25399 | 97.23% (24695) | 122.2584 | 2572.5181 (143370.02) | -$3467.03 | -$635.53 | -$5407.11 | -$5522.39 |
| Uni:M4 | Ex-EDEN | 16235/16235 | 96.04% (15592) | 84.0585 | 2739.9338 (143370.02) | -$2161.10 | -$588.36 | -$3555.79 | -$3603.48 |
| Uni:M3 | Global | 4753/4753 | 89.77% (4267) | 12.2000 | 127.4168 (15056.55) | -$631.22 | -$596.49 | -$1023.22 | -$1028.56 |
| Uni:M3 | Ex-EDEN | 4753/4753 | 89.77% (4267) | 12.2000 | 127.4168 (15056.55) | -$631.22 | -$596.49 | -$1023.22 | -$1028.56 |
| Uni:F3 | Global | 11789/11789 | 97.75% (11524) | 101.5287 | 2244.6909 (220069.70) | -$1875.86 | -$503.02 | -$2747.71 | -$2779.75 |
| Uni:F3 | Ex-EDEN | 8977/8977 | 97.30% (8735) | 86.6107 | 2388.4051 (220069.70) | -$1481.58 | -$417.94 | -$2178.90 | -$2204.45 |
| F3:Tier100 | Global | 2581/2581 | 96.51% (2491) | 39.8901 | 390.1650 (11126.32) | -$85.12 | -$34.83 | -$115.86 | -$117.53 |
| F3:Tier100 | Ex-EDEN | 1888/1888 | 95.50% (1803) | 28.7101 | 351.9870 (11126.32) | -$66.74 | -$25.38 | -$88.65 | -$89.50 |
| F3:Tier200 | Global | 2628/2628 | 97.49% (2562) | 65.1642 | 773.2950 (22252.63) | -$138.64 | -$57.38 | -$200.37 | -$203.22 |
| F3:Tier200 | Ex-EDEN | 1955/1955 | 96.88% (1894) | 50.8268 | 717.5271 (22252.63) | -$110.07 | -$44.92 | -$155.54 | -$157.22 |
| F3:Tier1000 | Global | 3200/3200 | 98.16% (3141) | 143.4117 | 3005.6095 (111266.16) | -$688.76 | -$122.85 | -$971.82 | -$983.34 |
| F3:Tier1000 | Ex-EDEN | 2504/2504 | 97.88% (2451) | 131.0410 | 2991.4707 (111266.16) | -$466.63 | -$91.02 | -$694.47 | -$703.47 |
| F3:Tier2000 | Global | 3380/3380 | 98.52% (3330) | 174.1444 | 4568.3880 (220069.70) | -$963.34 | -$287.96 | -$1459.66 | -$1475.65 |
| F3:Tier2000 | Ex-EDEN | 2630/2630 | 98.36% (2587) | 166.5452 | 4745.2826 (220069.70) | -$838.14 | -$256.63 | -$1240.24 | -$1254.26 |

### 4.3 F3 Segments (`TRAIN_DEV` vs `BLIND_OOS`)

| Segment | Scope | Trades | Base MTM | <1s Excl (#/%) | <1s Rem MTM | Ex-1s+5bps MTM |
|---|---|---|---|---|---|---|
| TRAIN_DEV | Global | 5314 | -$790.17 | 159 (2.99%) | -$815.11 | -$1182.05 |
| TRAIN_DEV | Ex-EDEN | 3934 | -$763.64 | 83 (2.11%) | -$780.10 | -$1080.19 |
| BLIND_OOS | Global | 6475 | -$1085.69 | 153 (2.36%) | -$1115.08 | -$1597.69 |
| BLIND_OOS | Ex-EDEN | 5043 | -$717.94 | 122 (2.42%) | -$745.10 | -$1124.25 |

- **`H43-09` Provisional Verdict**: **`CRITICAL_RED_FLAG`** (`final_decision_deferred_to_168h=True`)
- **Rationale**: Provisional red flag: F3 <1s rem MTM (Global=$-1930.18, Ex-EDEN=$-1525.20), <1s=2.65%. Final decision deferred to 168h EOF.
- **Criteria**: `f3_global_lt_1s_rem_mtm=-$1930.18`, `f3_ex_eden_lt_1s_rem_mtm=-$1525.20`, `f3_global_lt_1s_excl=2.65%`, `f3_ex_1s_5bps_mtm=-$2779.75`, `f3_pct_clip_gt_l1=97.75%`.

## 5. Definitive Blind Pre-Registration Act (`oos_split_pulse = 4320`)

- **Holm-Bonferroni Accounting**: `M_cum_live=329`, `M_cum_research_prev=388`, `M_cum_research_new_v2=3`, `M_cum_research_dev=391`, `K_prereg_v2=3`, `M_cum_research_blind=394`, `M_cum_research_effective=394` (`blind_oos_window=4321..10079`).

| M_cum_research | Phase | t_crit (alpha=0.01) | t_crit (alpha=0.05) |
|---|---|---|---|
| 388 | Prev V4.3 (65h) | 4.2079 | 3.8286 |
| 391 | V2 Dev (72h, +3 new) | 4.2097 | 3.8305 |
| 394 | V2 Blind EOF (+K=3) | 4.2114 | 3.8324 |

### 5.1 Frozen Pre-Registered Candidates

| Rank | Candidate | Fam | param_sha256 | frozen_params | Dev ΔMTM (Pes) | ΔReal | Liqs (n_eff) | TP_Sac% | ExE / Ex-RIVER | LOSO Min | V4.1 Global | H1/H2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `CPE_L1_COLLAPSE` | 1B | `2a4dc75a548bca64774649ec327ea59ee1503dfc506ec9f7d00147b556ac1135` | `{"adverse_l1_collapse_ratio_max":0.05,"family":"1B","rule_id":"CPE_L1_COLLAPSE"}` | +$159.52 (+$159.52) | +$159.52 | 11 (3) | 0.16% | +$83.96 / +$85.27 | +$83.96 | N/A | H1_NEG_H2_POS |
| 2 | `CPE_COMBO_L1_FLOW` | 1B | `08949ff2890d64f4eb7461d9e9a0cb060b3124b3b0aa5bf7279ddb69ee1251f0` | `{"adverse_delta_mid_60s_bps_min":100.0,"adverse_l1_collapse_ratio_max":0.05,"adverse_ofi_60s_min":0.25,"family":"1B","rule_id":"CPE_COMBO_L1_FLOW"}` | +$151.99 (+$151.99) | +$151.99 | 10 (2) | 0.14% | +$76.43 / +$77.74 | +$76.43 | N/A | H1_NEG_H2_POS |
| 3 | `CPE_DEAD_BOUNCE_945` | 1B | `3d205791339b57af3026baaf30e580e6eb804c26e03f9fa6027cb4765b78b443` | `{"adverse_l1_collapse_ratio_max":0.15,"adverse_ofi_15s_min":0.2,"adverse_ofi_30s_min":0.2,"bounce_cross_bps":-500.0,"family":"1B","max_bounce_before_945_bps_max":120.0,"rule_id":"CPE_DEAD_BOUNCE_945"}` | +$55.87 (+$55.87) | +$55.87 | 2 (2) | 0.08% | +$75.45 / +$55.87 | -$12.05 | N/A | H1_NEG_H2_POS |

### 5.2 Excluded Candidates

| Candidate | Fam | TP_Sac% | Dev ΔMTM NEU | Exclusion Reasons |
|---|---|---|---|---|
| `A24_STREAK_60M` | 1A | 7.24% | +$174.49 | TP_SAC_GT_4PCT |
| `SYM_DIR_DRIFT_6H_600` | 1A | 5.28% | +$197.31 | TP_SAC_GT_4PCT |
| `SYS_SIDE_HEAT_6PCT` | 1C | 8.18% | +$206.92 | TP_SAC_GT_4PCT |

### 5.3 Verbatim Monday 168h Blind OOS Gate CLI

```powershell
python -B scripts/research/lab_v43_antiliq_runner.py --snapshot-dir data_local/audit_v421_168h_eof/vault_v4_168h --v41-dir data_local/audit_v41_eof_final --oos-split-pulse 4320 --json-out data_local/audit_v421_168h_eof/lab_v43_antiliq_v2_168h_blind_oos.json --md-out DOCS/LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md
```
