# LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT

> **Generated (UTC)**: `2026-12-21T01:07:52Z` | **Source**: `live_bybit_v5_and_binance_usdm` | **Budget**: `K = 0` (`M_cum_research = 413` untouched, `0` PnL backtest) | **Verdict**: **`NO_GO_EXCHANGE_BOTTLENECK`** (`n_new_pass = 0`)

## 1. Gate Funnel & Sampling Telemetry

| Metric | Count | Notes |
|---|---:|---|
| Bybit Linear Perps / Binance USDT-M Perps | `842 / 517` | Dual-venue intersection: `686` |
| Passed G1 (Dual Trading, != BTC, Non-Stable) | `447` | Regex + stablecoin set |
| Passed G1..G2 (Vol24h Bin>=$50M & Byb>=$20M) | `30` | Both venues liquid |
| Passed G1..G3 (Notional & Step*Px <= $5.50 both) | `22` | Includes Binance `MIN_NOTIONAL` |
| Passed G1..G4 (Spread <= cap both venues) | `10` | 1-tick aligned BBO cap |
| Passed G1..G5 (Tick [0.50, 4.00] bps both) | `6` | `strict<=2bp` flagged separately |
| Passed G1..G5 + G7 (|Funding|<=10bp & Int>=4h) | `6` | Fast-filter survivors |
| Passed G6 (Bybit L5 Med >= $5,000, 5 rounds) | `22 / 33` | Evaluated on G1..G5 + diagnostic block |
| Passed G8 (GK 1h in [0.45x, 1.50x] M3 & Max24h < 15%) | `25 / 32` | M3_11 med GK = `58.9931` bps, band `[26.5469, 88.4896]` |
| **Passed All 8 Gates (G1..G8)** | **`3`** | **`M3_11` = `3`, New candidates = `0`** |

- API telemetry: requests=`203`, retries=`0`, http_429=`0`, L5 wall=`44.141s`.

## 2. Positive Control (`M3_11` Baseline)

| Symbol | G1..G5/G7 | G6(L5) | G8 | All8 | Vol24h Byb | Tick(Byb/Bin) | Step*Px(Byb/Bin) | MinNot(Bin) | Med Min L5 | L5/Clip | GK1h(bps) | Max24h% | Corr M3 | Failed Gates |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ADAUSDT | FAIL | PASS | PASS | FAIL | $30.9M | 7.66/7.66 | 0.13/0.13 | $5 | $595,954 | 908.1x | 58.47 | 10.91% | 0.782 | `g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0` |
| AVAXUSDT | FAIL | PASS | PASS | FAIL | $12.5M | 1.70/1.70 | 0.59/5.89 | $5 | $41,103 | 62.6x | 49.41 | 10.36% | 0.783 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g3_qty_step_bin_usd_gt_5.50` |
| DOGEUSDT | PASS | PASS | PASS | PASS | $71.6M | 2.08/2.08 | 0.05/0.05 | $5 | $89,522 | 136.4x | 58.99 | 11.52% | 0.795 | `-` |
| DOTUSDT | FAIL | PASS | PASS | FAIL | $4.8M | 1.74/1.74 | 0.06/0.06 | $5 | $6,795 | 10.4x | 70.55 | 12.07% | 0.688 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m` |
| LINKUSDT | FAIL | PASS | PASS | FAIL | $23.5M | 1.29/1.29 | 0.78/0.08 | $20 | $30,741 | 46.8x | 59.17 | 13.20% | 0.761 | `g3_min_notional_bin_gt_5.50` |
| NEARUSDT | FAIL | PASS | PASS | FAIL | $73.7M | 4.40/4.40 | 0.23/2.27 | $5 | $228,939 | 348.9x | 85.09 | 10.35% | 0.701 | `g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0` |
| SOLUSDT | FAIL | PASS | PASS | FAIL | $357.2M | 1.70/1.70 | 5.87/0.59 | $5 | $384,600 | 586.1x | 57.30 | 9.92% | 0.783 | `g3_qty_step_byb_usd_gt_5.50` |
| SUIUSDT | FAIL | PASS | PASS | FAIL | $31.5M | 1.73/1.73 | 5.77/0.06 | $5 | $45,269 | 69.0x | 61.66 | 12.10% | 0.799 | `g3_qty_step_byb_usd_gt_5.50` |
| UNIUSDT | PASS | PASS | PASS | PASS | $23.5M | 2.29/2.29 | 0.44/4.38 | $5 | $49,395 | 75.3x | 68.86 | 13.22% | 0.732 | `-` |
| XLMUSDT | FAIL | PASS | PASS | FAIL | $12.5M | 8.75/0.87 | 0.11/0.11 | $5 | $437,663 | 666.9x | 55.70 | 8.40% | 0.706 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g4_spread_byb_gt_4.0bps, g5_tick_bps_byb_outside_0.5_4.0` |
| XRPUSDT | PASS | PASS | PASS | PASS | $189.4M | 1.30/1.30 | 0.08/0.08 | $5 | $287,754 | 438.5x | 51.13 | 8.64% | 0.780 | `-` |

## 3. Negative Control (`PENDLEUSDT` + `EXTRA_6` Current M4 Additions)

| Symbol | G1..G5/G7 | G6(L5) | G8 | All8 | Vol24h Byb | Tick(Byb/Bin) | Step*Px(Byb/Bin) | MinNot(Bin) | Med Min L5 | L5/Clip | GK1h(bps) | Max24h% | Corr M3 | Failed Gates |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| PENDLEUSDT | FAIL | FAIL | PASS | FAIL | $959,475 | 1.12/1.12 | 0.90/0.90 | $5 | $636 | 1.0x | 80.81 | 14.00% | 0.706 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g6_med_min_l5_lt_5000` |
| EDENUSDT | FAIL | FAIL | FAIL | FAIL | $19.6M | 1.57/1.57 | 0.06/0.06 | $5 | $1,545 | 2.4x | 334.58 | 69.94% | -0.042 | `g2_vol24h_byb_lt_20m, g4_spread_bin_gt_eff_cap, g6_med_min_l5_lt_5000, g8_gk_sigma_gt_1.50x_m3_med, g8_max_24h_ret_ge_15pct` |
| ENAUSDT | PASS | PASS | FAIL | FAIL | $86.8M | 0.81/0.81 | 0.12/0.12 | $5 | $6,829 | 10.4x | 110.24 | 22.72% | 0.541 | `g8_gk_sigma_gt_1.50x_m3_med, g8_max_24h_ret_ge_15pct` |
| STRKUSDT | PASS | PASS | FAIL | FAIL | $105.6M | 1.88/1.87 | 0.01/0.01 | $5 | $10,092 | 15.4x | 180.33 | 22.66% | 0.149 | `g8_gk_sigma_gt_1.50x_m3_med, g8_max_24h_ret_ge_15pct` |
| 1000PEPEUSDT | FAIL | PASS | PASS | FAIL | $44.2M | 2.50/0.25 | 0.40/0.00 | $5 | $101,047 | 154.0x | 86.35 | 12.46% | 0.551 | `g5_tick_bps_bin_outside_0.5_4.0` |
| AAVEUSDT | FAIL | PASS | PASS | FAIL | $21.6M | 1.07/1.07 | 0.93/9.33 | $5 | $11,631 | 17.7x | 67.33 | 11.84% | 0.664 | `g3_qty_step_bin_usd_gt_5.50` |
| ALGOUSDT | FAIL | FAIL | FAIL | FAIL | $15.6M | 0.92/0.92 | 0.01/0.01 | $5 | $633 | 1.0x | 110.96 | 11.92% | 0.312 | `g2_vol24h_byb_lt_20m, g6_med_min_l5_lt_5000, g8_gk_sigma_gt_1.50x_m3_med` |

## 4. Autopsy of 15 Famous Heavy Coins

| Symbol | G1..G5/G7 | G6(L5) | G8 | All8 | Vol24h Byb | Tick(Byb/Bin) | Step*Px(Byb/Bin) | MinNot(Bin) | Med Min L5 | L5/Clip | GK1h(bps) | Max24h% | Corr M3 | Failed Gates |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ETHUSDT | FAIL | FAIL | PASS | FAIL | $1.53B | 0.07/0.07 | 15.16/1.52 | $20 | $1,395 | 2.1x | 59.84 | 13.45% | 0.769 | `g3_min_notional_bin_gt_5.50, g3_qty_step_byb_usd_gt_5.50, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0, g6_med_min_l5_lt_5000` |
| BNBUSDT | FAIL | FAIL | PASS | FAIL | $19.2M | 0.22/0.22 | 4.47/4.47 | $5 | $1,742 | 2.7x | 45.75 | 6.73% | 0.762 | `g2_vol24h_byb_lt_20m, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0, g6_med_min_l5_lt_5000` |
| LTCUSDT | FAIL | PASS | PASS | FAIL | $22.2M | 2.33/2.33 | 4.29/0.04 | $20 | $40,995 | 62.5x | 75.95 | 8.73% | 0.453 | `g3_min_notional_bin_gt_5.50` |
| BCHUSDT | FAIL | FAIL | PASS | FAIL | $5.9M | 0.55/0.55 | 1.81/0.18 | $20 | $1,008 | 1.5x | 57.49 | 7.53% | 0.694 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g3_min_notional_bin_gt_5.50, g6_med_min_l5_lt_5000` |
| TRXUSDT | FAIL | PASS | FAIL | FAIL | $6.8M | 3.58/0.36 | 0.28/0.28 | $5 | $142,969 | 217.9x | 19.19 | 2.21% | 0.298 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g5_tick_bps_bin_outside_0.5_4.0, g8_gk_sigma_lt_0.45x_m3_med` |
| ETCUSDT | FAIL | PASS | PASS | FAIL | $3.6M | 2.01/2.01 | 0.50/0.05 | $20 | $5,584 | 8.5x | 57.47 | 9.32% | 0.744 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g3_min_notional_bin_gt_5.50, g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap` |
| HBARUSDT | FAIL | PASS | PASS | FAIL | $8.0M | 2.14/2.14 | 0.05/0.05 | $5 | $43,979 | 67.0x | 58.01 | 8.68% | 0.711 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m` |
| ATOMUSDT | FAIL | PASS | PASS | FAIL | $3.4M | 10.78/10.78 | 0.09/0.01 | $5 | $79,445 | 121.1x | 58.85 | 8.40% | 0.618 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0` |
| TONUSDT | FAIL | - | - | FAIL | N/A | N/A/N/A | N/A/N/A | $5 | N/A | N/Ax | N/A | N/A% | N/A | `g1_bybit_not_trading_linear_usdt_perp, g1_binance_not_trading_usdt_perp, g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g3_min_notional_byb_gt_5.50, g3_qty_step_byb_usd_gt_5.50, g3_qty_step_bin_usd_gt_5.50, g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0, g7_abs_funding_gt_10bps, g7_funding_interval_lt_4h` |
| APTUSDT | FAIL | PASS | PASS | FAIL | $6.0M | 2.82/2.82 | 0.00/0.04 | $5 | $20,077 | 30.6x | 70.39 | 13.26% | 0.723 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m` |
| ARBUSDT | FAIL | FAIL | FAIL | FAIL | $16.2M | 0.92/0.92 | 0.01/0.01 | $5 | $3,820 | 5.8x | 91.27 | 9.17% | 0.625 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g6_med_min_l5_lt_5000, g8_gk_sigma_gt_1.50x_m3_med` |
| OPUSDT | FAIL | FAIL | PASS | FAIL | $8.7M | 1.68/1.67 | 0.01/0.01 | $5 | $4,551 | 6.9x | 77.52 | 9.45% | 0.644 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g6_med_min_l5_lt_5000` |
| ICPUSDT | FAIL | PASS | PASS | FAIL | $3.8M | 6.81/6.81 | 0.15/1.47 | $5 | $43,577 | 66.4x | 73.91 | 12.33% | 0.678 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g5_tick_bps_byb_outside_0.5_4.0, g5_tick_bps_bin_outside_0.5_4.0` |
| POLUSDT | FAIL | FAIL | PASS | FAIL | $2.1M | 1.72/1.72 | 0.06/0.06 | $5 | $4,094 | 6.2x | 53.31 | 7.93% | 0.698 | `g2_vol24h_bin_lt_50m, g2_vol24h_byb_lt_20m, g6_med_min_l5_lt_5000` |
| VETUSDT | FAIL | FAIL | FAIL | FAIL | $13.9M | 2.19/2.18 | 0.00/0.00 | $5 | $1,268 | 1.9x | 76.44 | 16.73% | 0.405 | `g2_vol24h_byb_lt_20m, g4_spread_byb_gt_4.0bps, g4_spread_bin_gt_eff_cap, g6_med_min_l5_lt_5000, g8_max_24h_ret_ge_15pct` |

## 5. New Candidates Passing 100% of G1..G8

### 5.1 Ranking A (`HEAVY_DEEP` — `med_min_l5_usd` desc)

*No non-M3_11 candidates passed all 8 physical gates strictly.*

### 5.2 Ranking B (`HEAVY_ORTHO` — `log(med_min_l5_usd) * (1 - corr_M3_11)` desc)

*No non-M3_11 candidates passed all 8 physical gates strictly.*

## 6. Portfolio Geometry (`N_eff_eigen` via Pure-Stdlib Jacobi & WS `<= 24` Cap)

| Portfolio | N | Common 1h Bars | Mean Pairwise Rho | N_eff Pairwise | N_eff Eigen (Jacobi) | WS Union (+BTC) | Fits <=24 |
|---|---:|---:|---:|---:|---:|---:|:---:|
| M3_11 | 11 | 167 | 0.7555 | 1.2859 | 2.7436 | 12 | PASS |
| M4_CURRENT_18 | 18 | 167 | 0.5097 | 1.8626 | 5.4683 | 19 | PASS |
| M4_HEAVY_DEEP_TOP0 | 11 | 167 | 0.7555 | 1.2859 | 2.7436 | 12 | PASS |
| M4_HEAVY_ORTHO_TOP0 | 11 | 167 | 0.7555 | 1.2859 | 2.7436 | 12 | PASS |

## 7. Diagnostic Near-Misses (Passed G1,G2,G4..G8; Failed Only G3)

| Symbol | G1..G5/G7 | G6(L5) | G8 | All8 | Vol24h Byb | Tick(Byb/Bin) | Step*Px(Byb/Bin) | MinNot(Bin) | Med Min L5 | L5/Clip | GK1h(bps) | Max24h% | Corr M3 | Failed Gates |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| SOLUSDT | FAIL | PASS | PASS | FAIL | $357.2M | 1.70/1.70 | 5.87/0.59 | $5 | $384,600 | 586.1x | 57.30 | 9.92% | 0.783 | `g3_qty_step_byb_usd_gt_5.50` |
| SUIUSDT | FAIL | PASS | PASS | FAIL | $31.5M | 1.73/1.73 | 5.77/0.06 | $5 | $45,269 | 69.0x | 61.66 | 12.10% | 0.799 | `g3_qty_step_byb_usd_gt_5.50` |
| LTCUSDT | FAIL | PASS | PASS | FAIL | $22.2M | 2.33/2.33 | 4.29/0.04 | $20 | $40,995 | 62.5x | 75.95 | 8.73% | 0.453 | `g3_min_notional_bin_gt_5.50` |
| LINKUSDT | FAIL | PASS | PASS | FAIL | $23.5M | 1.29/1.29 | 0.78/0.08 | $20 | $30,741 | 46.8x | 59.17 | 13.20% | 0.761 | `g3_min_notional_bin_gt_5.50` |
| AAVEUSDT | FAIL | PASS | PASS | FAIL | $21.6M | 1.07/1.07 | 0.93/9.33 | $5 | $11,631 | 17.7x | 67.33 | 11.84% | 0.664 | `g3_qty_step_bin_usd_gt_5.50` |

## Verdict: `NO_GO_EXCHANGE_BOTTLENECK`

