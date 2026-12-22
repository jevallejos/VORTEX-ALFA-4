# LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT

> **UTC**: `2026-12-22T13:25:39Z` | **Source**: `live_bybit_v5_and_binance_usdm` | **K**: `0` (`M_cum_research = 421`) | **API_429**: `0` | **Verdict**: **`OBSERVE_ONLY_FALLBACK`**

## 1. Gate Funnel

|Metric|Count|Notes|
|---|---:|---|
|Bybit / Binance / Dual|`838 / 517 / 686`|Active USDT perps|
|G1 / G2 strict / G2 soft|`447` / `21` / `40`|G2 soft: Bin>=$25M & Byb>=$10M|
|G3 (Bybit-only) / G4|`16` / `9`|Notional & Step*Px <= $5.50 Byb|
|G5 (Byb+BinOracle) / Fast|`6` / `6`|Byb[0.5,4.0], Bin(0,4.0], +G7|
|G6 (L5) / G8 (168h)|`32/52` / `27/39`|M3 med=58.4018bps [26.2808, 87.6027]|
|All 8 / New strict / G6+G8 pool|`4` / `0` / `10`|M3=3, API_429=0|

## 2. AAVEUSDT & DOTUSDT Audit

|Sym|Audit Role|G1|G2|G3_Byb|G4|G5|G6|G7|G8|All8|VolByb|TickByb|StepUsdByb|MinNotByb|MedL5|L5/Clip|GK1h|Max24h%|CorrM3|Failed|
|---|---|---|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
|AAVEUSDT|PASS(m5_core_pass=True)|PASS|FAIL|PASS|PASS|PASS|PASS|PASS|PASS|FAIL|$20.4M|1.10|0.91|$5|$17,272|26.3x|60.66|11.84%|0.667|`g2_vol24h_bin_lt_50m`|
|DOTUSDT|PASS(in_m3_11_core=True)|PASS|FAIL|PASS|PASS|PASS|PASS|PASS|PASS|FAIL|$6.2M|1.91|0.05|$5|$16,724|25.5x|64.19|12.07%|0.720|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m`|

## 3. Table (a): M3_11 Baseline (11 Pairs)

|Symbol|G1..G5/G7|G6(L5)|G8|All8|Vol24h Byb|Tick(Byb/Bin)|Step*Px(Byb/Bin)|MinNot(Bin)|Med Min L5|L5/Clip|GK1h(bps)|Max24h%|Corr M3|Failed Gates|
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
|ADAUSDT|FAIL|PASS|PASS|FAIL|$33.8M|8.09/8.09|0.12/0.12|$5|$623,212|949.7x|58.40|10.91%|0.789|`g4_spread_byb_gt_4.0bps,g4_spread_bin_gt_eff_cap,g5_tick_bps_byb_outside_0.5_4.0,g5_tick_bps_bin_oracle_gt_4.0`|
|AVAXUSDT|FAIL|PASS|PASS|FAIL|$10.3M|1.78/1.78|0.56/5.63|$5|$34,625|52.8x|48.47|10.36%|0.781|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m`|
|DOGEUSDT|PASS|PASS|PASS|PASS|$53.2M|2.12/2.12|0.05/0.05|$5|$85,316|130.0x|59.43|11.52%|0.807|`-`|
|DOTUSDT|FAIL|PASS|PASS|FAIL|$6.2M|1.91/1.91|0.05/0.05|$5|$16,724|25.5x|64.19|12.07%|0.720|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m`|
|LINKUSDT|PASS|PASS|PASS|PASS|$25.4M|1.32/1.32|0.76/0.08|$20|$30,586|46.6x|56.13|13.20%|0.766|`-`|
|NEARUSDT|FAIL|PASS|PASS|FAIL|$67.2M|4.75/4.75|0.21/2.11|$5|$256,798|391.3x|79.54|10.21%|0.705|`g4_spread_byb_gt_4.0bps,g4_spread_bin_gt_eff_cap,g5_tick_bps_byb_outside_0.5_4.0,g5_tick_bps_bin_oracle_gt_4.0`|
|SOLUSDT|FAIL|PASS|PASS|FAIL|$340.7M|1.75/1.75|5.71/0.57|$5|$392,192|597.6x|56.66|9.92%|0.790|`g3_qty_step_byb_usd_gt_5.50`|
|SUIUSDT|FAIL|PASS|PASS|FAIL|$32.6M|1.81/1.81|5.53/0.06|$5|$68,969|105.1x|61.66|12.10%|0.802|`g3_qty_step_byb_usd_gt_5.50`|
|UNIUSDT|FAIL|PASS|PASS|FAIL|$16.9M|2.37/2.37|0.42/4.22|$5|$85,850|130.8x|66.82|13.22%|0.727|`g2_vol24h_byb_lt_20m`|
|XLMUSDT|FAIL|PASS|PASS|FAIL|$7.1M|9.05/0.90|0.11/0.11|$5|$362,535|552.4x|55.98|8.40%|0.724|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m,g4_spread_byb_gt_4.0bps,g5_tick_bps_byb_outside_0.5_4.0`|
|XRPUSDT|PASS|PASS|PASS|PASS|$192.5M|1.35/1.35|0.07/0.07|$5|$334,007|509.0x|50.81|8.64%|0.794|`-`|

## 4. Table (b): AAVEUSDT & Negative Control (PENDLEUSDT + EXTRA_6)

|Symbol|G1..G5/G7|G6(L5)|G8|All8|Vol24h Byb|Tick(Byb/Bin)|Step*Px(Byb/Bin)|MinNot(Bin)|Med Min L5|L5/Clip|GK1h(bps)|Max24h%|Corr M3|Failed Gates|
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
|AAVEUSDT|FAIL|PASS|PASS|FAIL|$20.4M|1.10/1.10|0.91/9.13|$5|$17,272|26.3x|60.66|11.84%|0.667|`g2_vol24h_bin_lt_50m`|
|PENDLEUSDT|FAIL|FAIL|PASS|FAIL|$1.6M|1.08/1.08|0.93/0.93|$5|$552|0.8x|81.98|14.00%|0.707|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m,g4_spread_byb_gt_4.0bps,g4_spread_bin_gt_eff_cap,g6_med_min_l5_lt_5000`|
|EDENUSDT|FAIL|FAIL|FAIL|FAIL|$14.0M|1.71/1.71|0.06/0.06|$5|$1,962|3.0x|249.75|49.15%|0.039|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m,g6_med_min_l5_lt_5000,g8_gk_sigma_gt_1.50x_m3_med,g8_max_24h_ret_ge_15pct`|
|ENAUSDT|PASS|PASS|FAIL|FAIL|$51.6M|0.86/0.86|0.12/0.12|$5|$10,156|15.5x|98.38|22.72%|0.538|`g8_gk_sigma_gt_1.50x_m3_med,g8_max_24h_ret_ge_15pct`|
|STRKUSDT|PASS|PASS|FAIL|FAIL|$50.3M|2.19/2.19|0.00/0.00|$5|$16,958|25.8x|170.97|22.66%|0.149|`g8_gk_sigma_gt_1.50x_m3_med,g8_max_24h_ret_ge_15pct`|
|1000PEPEUSDT|PASS|PASS|PASS|PASS|$34.8M|2.59/0.26|0.39/0.00|$5|$125,585|191.4x|83.30|12.46%|0.563|`-`|
|ALGOUSDT|FAIL|FAIL|FAIL|FAIL|$15.1M|0.98/0.98|0.01/0.01|$5|$1,749|2.7x|110.62|14.22%|0.316|`g2_vol24h_bin_lt_50m,g2_vol24h_byb_lt_20m,g6_med_min_l5_lt_5000,g8_gk_sigma_gt_1.50x_m3_med`|

## 5. Table (c): Non-M4 Bybit G6 + G8 Candidates

|Rank|Sym|Disp|VolByb|Tick(B/N)|Step*Px(B/N)|MinNotBin|MedL5|L5/Clip|GK1h|Max24h%|CorrM3|Ortho|Grazed/Fail|
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
|1|LTCUSDT|OBSERVE_ONLY|$18.6M|2.39/2.39|4.18/0.04|$20|$35,629|54.3x|72.70|7.62%|0.483|5.4176|G2_SOFT_ONLY|
|2|OPUSDT|OBSERVE_ONLY|$7.1M|1.69/1.69|0.01/0.01|$5|$8,239|12.6x|70.45|9.45%|0.612|3.5012|G2|
|3|INJUSDT|OBSERVE_ONLY|$11.6M|2.06/2.06|0.48/0.48|$5|$13,622|20.8x|74.38|7.41%|0.675|3.0967|G2_SOFT_ONLY|
|4|HBARUSDT|OBSERVE_ONLY|$5.6M|2.25/2.25|0.04/0.04|$5|$29,900|45.6x|55.97|8.68%|0.726|2.8227|G2|
|5|APTUSDT|OBSERVE_ONLY|$4.8M|2.98/2.98|0.00/0.03|$5|$28,439|43.3x|67.28|13.26%|0.727|2.7998|G2|
|6|ATOMUSDT|OBSERVE_POOL_OVERFLOW|$2.6M|11.27/11.27|0.09/0.01|$5|$108,011|164.6x|59.23|8.40%|0.636|4.2211|G2,G4,G5|
|7|ICPUSDT|OBSERVE_POOL_OVERFLOW|$3.4M|7.06/7.06|0.14/1.42|$5|$41,987|64.0x|72.38|12.33%|0.684|3.3617|G2,G4,G5|
|8|POLUSDT|OBSERVE_POOL_OVERFLOW|$3.2M|1.85/1.85|0.05/0.05|$5|$7,406|11.3x|54.27|6.78%|0.706|2.6195|G2,G4|
|9|ETCUSDT|OBSERVE_POOL_OVERFLOW|$2.9M|2.07/2.07|0.48/0.05|$20|$7,765|11.8x|55.07|9.32%|0.769|2.0647|G2|
|10|ETHUSDT|FAIL_G3_BYBIT|$1.79B|0.07/0.07|14.65/1.46|$20|$7,869|12.0x|59.37|13.45%|0.783|1.9466|G3_BYB,G5|

- `FAMOUS_HEAVY_15` excluded by G6/G8 (5): BNBUSDT(g6_med_min_l5_lt_5000); BCHUSDT(g6_med_min_l5_lt_5000); TRXUSDT(g8_gk_sigma_lt_0.45x_m3_med); ARBUSDT(g6_med_min_l5_lt_5000); VETUSDT(g6_med_min_l5_lt_5000,g8_max_24h_ret_ge_15pct)
- `G2_SOFT_ONLY` near-misses (2): LTCUSDT(VolByb=$18.6M,L5=$35,629,Ortho=5.418); INJUSDT(VolByb=$11.6M,L5=$13,622,Ortho=3.097)

## 6. Table (d): Closed Final Lists (M5_HEAVY_FINAL & OBSERVE_ONLY)

|Sym|List|Role/Grazed|MedL5|L5/Clip|GK1h|Max24h%|Corr M3|Tick(B/N)|Step*Px(B/N)|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|ADAUSDT|M5_HEAVY_FINAL|CORE_M3_11(G4,G5)|$623,212|949.7x|58.40|10.91%|0.789|8.09/8.09|0.12/0.12|
|AVAXUSDT|M5_HEAVY_FINAL|CORE_M3_11(G2_SOFT_ONLY)|$34,625|52.8x|48.47|10.36%|0.781|1.78/1.78|0.56/5.63|
|DOGEUSDT|M5_HEAVY_FINAL|CORE_M3_11|$85,316|130.0x|59.43|11.52%|0.807|2.12/2.12|0.05/0.05|
|DOTUSDT|M5_HEAVY_FINAL|CORE_M3_11(G2)|$16,724|25.5x|64.19|12.07%|0.720|1.91/1.91|0.05/0.05|
|LINKUSDT|M5_HEAVY_FINAL|CORE_M3_11|$30,586|46.6x|56.13|13.20%|0.766|1.32/1.32|0.76/0.08|
|NEARUSDT|M5_HEAVY_FINAL|CORE_M3_11(G4,G5)|$256,798|391.3x|79.54|10.21%|0.705|4.75/4.75|0.21/2.11|
|SOLUSDT|M5_HEAVY_FINAL|CORE_M3_11(G3_BYB)|$392,192|597.6x|56.66|9.92%|0.790|1.75/1.75|5.71/0.57|
|SUIUSDT|M5_HEAVY_FINAL|CORE_M3_11(G3_BYB)|$68,969|105.1x|61.66|12.10%|0.802|1.81/1.81|5.53/0.06|
|UNIUSDT|M5_HEAVY_FINAL|CORE_M3_11(G2_SOFT_ONLY)|$85,850|130.8x|66.82|13.22%|0.727|2.37/2.37|0.42/4.22|
|XLMUSDT|M5_HEAVY_FINAL|CORE_M3_11(G2,G4,G5)|$362,535|552.4x|55.98|8.40%|0.724|9.05/0.90|0.11/0.11|
|XRPUSDT|M5_HEAVY_FINAL|CORE_M3_11|$334,007|509.0x|50.81|8.64%|0.794|1.35/1.35|0.07/0.07|
|AAVEUSDT|M5_HEAVY_FINAL|CORE_AAVE(G2_SOFT_ONLY)|$17,272|26.3x|60.66|11.84%|0.667|1.10/1.10|0.91/9.13|
|LTCUSDT|OBSERVE_ONLY|G2_SOFT_ONLY|$35,629|54.3x|72.70|7.62%|0.483|2.39/2.39|4.18/0.04|
|OPUSDT|OBSERVE_ONLY|G2|$8,239|12.6x|70.45|9.45%|0.612|1.69/1.69|0.01/0.01|
|INJUSDT|OBSERVE_ONLY|G2_SOFT_ONLY|$13,622|20.8x|74.38|7.41%|0.675|2.06/2.06|0.48/0.48|
|HBARUSDT|OBSERVE_ONLY|G2|$29,900|45.6x|55.97|8.68%|0.726|2.25/2.25|0.04/0.04|
|APTUSDT|OBSERVE_ONLY|G2|$28,439|43.3x|67.28|13.26%|0.727|2.98/2.98|0.00/0.03|

- `M5_HEAVY_FINAL` (12): `ADAUSDT,AVAXUSDT,DOGEUSDT,DOTUSDT,LINKUSDT,NEARUSDT,SOLUSDT,SUIUSDT,UNIUSDT,XLMUSDT,XRPUSDT,AAVEUSDT`
- `OBSERVE_ONLY` (5): `LTCUSDT,OPUSDT,INJUSDT,HBARUSDT,APTUSDT`
- `RUST_FEEDER_UNION_24` (24): `1000PEPEUSDT,AAVEUSDT,ADAUSDT,ALGOUSDT,APTUSDT,AVAXUSDT,BTCUSDT,DOGEUSDT,DOTUSDT,EDENUSDT,ENAUSDT,HBARUSDT,INJUSDT,LINKUSDT,LTCUSDT,NEARUSDT,OPUSDT,PENDLEUSDT,SOLUSDT,STRKUSDT,SUIUSDT,UNIUSDT,XLMUSDT,XRPUSDT`

## 7. Portfolio Geometry

|Portfolio|N|Common 1h Bars|Mean Pairwise Rho|N_eff Pairwise|N_eff Eigen (Jacobi)|WS Union (+BTC)|Fits <=24|
|---|---:|---:|---:|---:|---:|---:|:---:|
|M3_11|11|167|0.7642|1.2728|2.6827|12|PASS|
|M4_CURRENT_18|18|167|0.5200|1.8293|5.3975|19|PASS|
|M5_HEAVY_FINAL|12|167|0.7480|1.3003|2.8884|13|PASS|
