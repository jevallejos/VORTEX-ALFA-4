# VORTEX-ALFA-4.4 (Linea R1) — Informe Forense Win Ceilings (`TakeProfitSv`)

> **Stage**: `STAGE1_DEV_DIAGNOSTIC_17H` | **Schema**: `lab_v44_r1_win_ceilings_v1` | **Snapshot**: `data_local/audit_v43j_win_ceilings_17h/vault_v4_168h` | **SHA-256**: `c64f012a2fa89175` | **Gate**: `PROHIBIDO PROMOVER < 168h` (`uptime_h=17.05h`)

## 1. Veredicto Ejecutivo Frio (`Stage-1 ~17h`, Prohibido Promover `< 168h`)
- **Veredicto Global**: `FALSADO_CONFIRMA_F07` | **Incondicional**: `FALSADO_CONFIRMA_F07` | **Condicional (6 Reglas)**: `NO_CONDITIONAL_EDGE_CONFIRMS_F07` | **Prereg Pass**: `[]`.
- **Racional**: N_dedup=238 over 17.05h; unconditional=FALSADO_CONFIRMA_F07, conditional=NO_CONDITIONAL_EDGE_CONFIRMS_F07, prereg_pass=0/6; MDE(run_10_20)=3.04bps now vs 0.97bps at 168h.
- **Contraste SCAR-LOCK F-07**: F07_CONFIRMED_UNCONDITIONAL: run_10_20 E1=-3.261bps (t=-3.89, CI95=[-4.895,-1.608]); tp_p8 E1=-3.785bps (t=-5.52, CI95=[-5.168,-2.479]).

| Metrica Forense | Valor | Metrica Anti-Inflacion / BG-01 | Valor |
|---|---|---|---|
| `run_id` / `pulse_seq` | `v4_run_1798011772237875744` / `1023` | `N` raw TP (todos tiers, 16 arms) | `5783` |
| `uptime_h` / `events` | `17.05h` / `119162001` | `N` raw BG-01 (16 arms `Tier100`) | `1476` |
| `drift_e8` (global / trades!=0) | `0` / `0` | `N` 3-fam canon (suma / dedup) | `275` / `211` |
| `join_rate_pct` (`BG-01`) | `100.00%` (`1476/1476`, fb=`0`, orph=`0`) | `N` `DEDUP_PHYSICAL` (exact / 1s) | `238` / `236` |
| `truncated_tail` / `corrupt_mid` | `0` / `0` (`eof_trunc=0`) | `inflation_ratio` (16-arm / dedup) | `6.202x` |
| `BV-01 L5 coverage` | `100.00%` (`24552/24552`, `24` syms) | `med stop10_spread` / `open_pos` | `2.24 bps` / `391` |

### 1.1 Consistencia Cruzada `ALL_16_ARMS_AUDIT`
| Arm | Fam | Tot | TP_All | TP_T100 | BG01 | Join% | NetBps | TpBps | Clmp16% | R1020 +b/-a/TO% | dR1020pp | dTpBps |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| `M3_CycleV2` | `M3_11` | 164 | 161 | 40 | 40 | 100.0% | +9.37 | 11.90 | 5.0% | `10.0/30.0/60.0` | +0.00 | +0.000 |
| `M5_Heavy_CycleV2` | `M5_HEAVY_17` | 359 | 344 | 87 | 87 | 100.0% | +8.91 | 11.70 | 10.3% | `17.2/35.6/47.1` | +0.00 | +0.000 |
| `M4_FortressV3` | `UNIVERSE_18` | 589 | 569 | 148 | 148 | 100.0% | +8.69 | 11.86 | 11.5% | `22.3/50.0/27.7` | +0.00 | +0.000 |
| `M3_Manual` | `M3_11` | 164 | 151 | 39 | 39 | 100.0% | +9.27 | 11.80 | 5.1% | `10.3/30.8/59.0` | +0.26 | -0.101 |
| `M3_Ref` | `M3_11` | 164 | 161 | 40 | 40 | 100.0% | +9.37 | 11.90 | 5.0% | `10.0/30.0/60.0` | +0.00 | +0.000 |
| `M3_Target01` | `M3_11` | 173 | 144 | 36 | 36 | 100.0% | +9.32 | 11.98 | 2.8% | `5.6/30.6/63.9` | -4.44 | +0.075 |
| `M3_TargetV3` | `M3_11` | 164 | 161 | 40 | 40 | 100.0% | +9.37 | 11.90 | 5.0% | `10.0/30.0/60.0` | +0.00 | +0.000 |
| `M5_Heavy_Ref` | `M5_HEAVY_17` | 362 | 349 | 88 | 88 | 100.0% | +8.92 | 11.68 | 10.2% | `17.1/35.2/47.7` | -0.19 | -0.019 |
| `M5_Heavy_Target01` | `M5_HEAVY_17` | 331 | 292 | 76 | 76 | 100.0% | +8.95 | 11.65 | 6.6% | `17.1/35.5/47.4` | -0.13 | -0.043 |
| `M5_Heavy_TargetV3` | `M5_HEAVY_17` | 359 | 344 | 87 | 87 | 100.0% | +8.91 | 11.70 | 10.3% | `17.2/35.6/47.1` | +0.00 | +0.000 |
| `M5_Manual` | `M5_HEAVY_17` | 312 | 287 | 73 | 73 | 100.0% | +9.00 | 11.71 | 8.2% | `16.4/34.2/49.3` | -0.80 | +0.011 |
| `M4_Manual` | `UNIVERSE_18` | 601 | 565 | 146 | 146 | 100.0% | +8.75 | 11.92 | 11.6% | `22.6/50.0/27.4` | +0.30 | +0.053 |
| `M4_Ref` | `UNIVERSE_18` | 572 | 546 | 128 | 128 | 100.0% | +8.25 | 11.46 | 5.5% | `21.9/44.5/33.6` | -0.42 | -0.408 |
| `M4_Target01` | `UNIVERSE_18` | 632 | 571 | 152 | 152 | 100.0% | +8.74 | 11.93 | 11.8% | `22.4/50.0/27.6` | +0.07 | +0.061 |
| `M4_TargetV3` | `UNIVERSE_18` | 589 | 569 | 148 | 148 | 100.0% | +8.69 | 11.86 | 11.5% | `22.3/50.0/27.7` | +0.00 | +0.000 |
| `M4_TargetV4` | `UNIVERSE_18` | 589 | 569 | 148 | 148 | 100.0% | +8.69 | 11.86 | 11.5% | `22.3/50.0/27.7` | +0.00 | +0.000 |

## 2. Auditoria Exacta de Codigo Rust (`formula -> file:line`)

- **`TakeProfitSv`, Tick/Post-Only, VIP-0 Fees & Clip Sizing**:
$$\text{tp\_bps}=\operatorname{clamp}(0.60\,\sigma_{60\text{s}},\ 10,\ 16),\quad r=\operatorname{round}\!\left(P_{\text{ent}}(1+s\cdot\tfrac{\text{tp\_bps}}{10^4})\right)\xrightarrow{\pm\text{fund},\ \text{quantize},\ \text{post-only}} P_{\text{tp}}$$
$$\text{Maker}=2.0\,\text{bps},\ \text{Taker}=5.5\,\text{bps}\ (\Delta_{\text{taker}}=+3.5\,\text{bps}),\ \text{clip}=\tfrac{21}{64}W_{\text{op}}=0.328125\,W_{\text{op}},\ \text{lev}=5\times$$
- **`BG-01..BG-06` BBO Ejecutable & Sensores Causales** (`exec_px = bid` Long / `ask` Short, $s\in\{+1,-1\}$):
$$d_{\text{tp}}=s\frac{\text{exec\_px}-P_{\text{exit}}}{P_{\text{exit}}}10^4,\quad d_{\text{ent}}=s\frac{\text{exec\_px}-P_{\text{ent}}}{P_{\text{ent}}}10^4,\quad \text{TFI}_{10\text{s}}=\operatorname{clamp}_{[-1,1]}\!\left(\frac{V_b-V_s}{V_b+V_s}\right)$$
$$\sigma_{15\text{m}}=10^4\sqrt{\sum_{k=1}^{15}\!\left(\ln\tfrac{P_k}{P_{k-1}}\right)^{\!2}},\quad \text{ER}_{5\text{m}}=\frac{|P_t-P_{t-5}|}{\sum_{j=1}^5|P_{t-5+j}-P_{t-6+j}|},\quad \text{stop10\_spread}=\frac{2\cdot 10^4(A-B)}{A+B}\Big|_{d_{\text{tp}}\le -10}$$
- **Friccion `E0/E1/E2` y `BG-06`**: `exit_opp_l5_e8` (`ask` Long / `bid` Short), `stop10_hit_same_l5_e8` (`bid` Long / `ask` Short), `exit_queue_wait_ms` (solo Maker TP FIFO). `E0`: slip `0` + `+3.5` Taker en stop/TO; `E1`: `+0.5*spread` Taker slip ($p^*_{E1}=((1-p_{\text{TO}})L_{\text{eff}}-p_{\text{TO}}V_{\text{TO}})/(W+L_{\text{eff}})$); `E2`: `+1.0*spread + 1.5` bps stress slip.

| Componente | Formula Exacta | Referencia Rust (`file:line`) |
|---|---|---|
| **TakeProfitSv Band** | `tp_bps = clamp(0.60 * sigma_60s_bps, 10.0, 16.0), locked via existing_tp_bps` | `src/domain/arms/m2_steroids_core.rs:14-15,64-71,259-267; src/application/ablation_policy.rs:41` |
| **TP Tick Quantization & Post-Only** | `r = round(entry*(1 + s*tp/1e4)); +/-funding_shift; quantize_price(p, Long); clamp_post_only` | `src/application/ablation_hooks.rs:28-51; src/domain/signals/ablation_types.rs:41-48` |
| **BreakevenDecay L1 Override** | `age > 8h && mae_bps > 120 => requote TP to BREAKEVEN_TP_BPS = 4.0, tp_clamped_16 = 0` | `src/application/ablation_pruning_state.rs:17-19; src/application/ablation_pruning.rs:139-165; src/application/ablation_policy_ops.rs:273-283` |
| **VIP-0 Fees & Clip Sizing** | `Maker=2.0bps, Taker=5.5bps (delta=+3.5bps); clip=(21/64)*W_op=0.328125*W_op, leverage=5x` | `src/domain/fees.rs:23-30,72-94; src/domain/signals/ablation_types.rs:15-17; src/domain/signals/ablation_enums.rs:208-210` |
| **BG-01 [1T] Post-TP 60s Tracker** | `Tier100 TakeProfitSv only; mo_5s/15s/60s, post_mfe/mae on mid vs markout_ref_px_e8` | `src/application/ablation_bg01_tracker.rs:51-95,128-163; src/application/ablation_vault.rs:172-189` |
| **BG-02 ExitMicroSnap (48 B)** | `Causal T_exit snapshot: exit_sigma_60s_bps, exit_spread_byb_bps, exit_ofi_10s, exit_u_bin_bps + BG-05` | `src/application/ablation_v43_sensors.rs:37-56,119-137; src/application/ablation_policy.rs:187` |
| **BG-03 TpCeilingDiag (12 B)** | `tp_clamped_16 = (0.60*sigma_60s >= 16 && tp >= 16-1e-6); exit_overshoot_bps = actual_gross_bps - tp_target_bps` | `src/application/ablation_v43_sensors.rs:59-67,154-182; src/application/ablation_telemetry.rs:235` |
| **BG-04 Executable BBO Matrix A/B** | `exec_px=bid(Long)/ask(Short); d_tp, d_ent; A: tp_p4/p8/p12 vs entry; B: run_5_15/8_15/10_15/10_20` | `src/application/ablation_bg01_eval.rs:12-14,146-217,220-279` |
| **BG-05 Causal Exit Flow/Vol/L5** | `exit_tfi_10s (raw buy-sell), exit_sigma_15m_bps (15x1m logret), exit_er_5m (Kaufman 5m), exit_opp_l5_e8 (side-aligned)` | `src/domain/signals/ablation_signals_bg05.rs:102-279; src/domain/signals/ablation_signals.rs:174,260-276` |
| **BG-06 Exit Queue & Stop10 Friction** | `exit_queue_wait_ms (Maker TP FIFO wait); stop10_hit_spread_bps & stop10_hit_same_l5_e8 at first d_tp <= -10bps` | `src/application/ablation_fifo_types.rs:106-124; src/application/ablation_v43_sensors.rs:141-151; src/application/ablation_bg01_eval.rs:206-216` |

## 3. Distribucion Real de `TakeProfitSv` & Analisis Incondicional Matriz A/B (`E0/E1/E2`)

### 3.1 Distribucion `TakeProfitSv` / `BG-03` por Familia y Tier
| Grupo | n | TP p10 | TP p50 | TP p90 | TP Mean | Clamp16% | Overshoot | Hold p50(s) | Sub1s% | ExitQ p50(ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_11` | 778 | 10.00 | 11.15 | 15.32 | 11.84 | 4.6% | +1.99 | 102.3 | 0.0% | 12821 |
| `M5_HEAVY_17` | 1616 | 10.00 | 10.28 | 15.32 | 11.62 | 8.3% | +1.63 | 177.3 | 0.6% | 31084 |
| `UNIVERSE_18` | 3389 | 10.00 | 10.84 | 16.00 | 11.91 | 11.4% | +1.21 | 86.3 | 1.1% | 18877 |
| `ALL_TP` | 5783 | 10.00 | 10.71 | 15.82 | 11.82 | 9.7% | +1.43 | 102.2 | 0.8% | 22885 |
| `Tier100` | 1476 | - | `8.27n` | - | 11.79 | 9.5% | `+8.82n` | 92.9 | 1.1% | 42334 |
| `Tier200` | 1442 | - | `8.42n` | - | 11.84 | 9.5% | `+8.98n` | 94.6 | 1.2% | 34614 |
| `Tier1000` | 1433 | - | `9.03n` | - | 11.81 | 10.0% | `+9.47n` | 102.3 | 0.5% | 14117 |
| `Tier2000` | 1432 | - | `9.23n` | - | 11.83 | 9.7% | `+9.80n` | 110.4 | 0.6% | 10047 |
_Nota Tiers_: sufijo `n` denota `p50_net_bps` y `mean_net_bps` reales por tier.

### 3.2 Matriz A (`tp_p4/p8/p12`) & Matriz B (`run_5_15..10_20`) Incondicional (`E0/E1/E2`)
| Vista | Mec | n | p_up | p_fail | p_TO | p*(E1) | E0(bps) | E1(bps) | E2(bps) | dUSD(T100) | 95% Boot CI(E1) | t_NW |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `DEDUP` | `tp_p4` | 238 | 60.9% | 26.1% | 13.0% | 75.7% | -2.67 | -3.12 | -4.16 | -2.44 | `[-4.13,-2.13]` | -5.76 |
| `DEDUP` | `tp_p8` | 238 | 44.5% | 34.0% | 21.4% | 59.5% | -3.16 | -3.79 | -5.24 | -2.96 | `[-5.17,-2.48]` | -5.52 |
| `DEDUP` | `tp_p12` | 238 | 33.6% | 37.8% | 28.6% | 47.0% | -3.19 | -3.96 | -5.72 | -3.09 | `[-5.47,-2.59]` | -5.38 |
| `DEDUP` | `run_5_15` | 238 | 22.3% | 60.9% | 16.8% | 32.9% | -1.68 | -2.64 | -4.76 | -2.06 | `[-3.84,-1.38]` | -4.00 |
| `DEDUP` | `run_8_15` | 238 | 26.1% | 50.8% | 23.1% | 36.6% | -2.07 | -2.95 | -4.94 | -2.30 | `[-4.35,-1.44]` | -4.05 |
| `DEDUP` | `run_10_15` | 238 | 26.9% | 44.1% | 29.0% | 37.7% | -2.37 | -3.23 | -5.19 | -2.53 | `[-4.65,-1.74]` | -4.28 |
| `DEDUP` | `run_10_20` | 238 | 19.8% | 46.2% | 34.0% | 29.1% | -2.33 | -3.26 | -5.39 | -2.55 | `[-4.89,-1.61]` | -3.89 |
| `M3` | `tp_p4` | 40 | 62.5% | 17.5% | 20.0% | 71.3% | -1.55 | -1.99 | -2.99 | -0.26 | `-` | - |
| `M3` | `tp_p8` | 40 | 52.5% | 22.5% | 25.0% | 58.6% | -1.08 | -1.64 | -2.91 | -0.22 | `[-4.74,+1.56]` | -1.00 |
| `M3` | `tp_p12` | 40 | 27.5% | 27.5% | 45.0% | 39.1% | -2.74 | -3.54 | -5.43 | -0.46 | `-` | - |
| `M3` | `run_5_15` | 40 | 20.0% | 45.0% | 35.0% | 25.7% | -0.52 | -1.40 | -3.48 | -0.18 | `-` | - |
| `M3` | `run_8_15` | 40 | 20.0% | 37.5% | 42.5% | 28.2% | -1.41 | -2.29 | -4.36 | -0.30 | `-` | - |
| `M3` | `run_10_15` | 40 | 20.0% | 30.0% | 50.0% | 28.6% | -1.66 | -2.54 | -4.62 | -0.33 | `-` | - |
| `M3` | `run_10_20` | 40 | 10.0% | 30.0% | 60.0% | 18.8% | -2.08 | -3.05 | -5.37 | -0.40 | `[-5.66,-0.13]` | -2.17 |
| `M5H` | `tp_p4` | 87 | 66.7% | 16.1% | 17.2% | 74.3% | -1.25 | -1.67 | -2.59 | -0.48 | `-` | - |
| `M5H` | `tp_p8` | 87 | 48.3% | 27.6% | 24.1% | 58.4% | -2.02 | -2.63 | -4.01 | -0.75 | `[-5.10,-0.11]` | -1.97 |
| `M5H` | `tp_p12` | 87 | 33.3% | 31.0% | 35.6% | 43.3% | -2.22 | -2.98 | -4.73 | -0.85 | `-` | - |
| `M5H` | `run_5_15` | 87 | 24.1% | 49.4% | 26.4% | 28.3% | -0.20 | -1.02 | -2.98 | -0.29 | `-` | - |
| `M5H` | `run_8_15` | 87 | 24.1% | 43.7% | 32.2% | 31.4% | -1.20 | -2.02 | -3.98 | -0.58 | `-` | - |
| `M5H` | `run_10_15` | 87 | 25.3% | 34.5% | 40.2% | 32.2% | -1.23 | -2.05 | -4.00 | -0.59 | `-` | - |
| `M5H` | `run_10_20` | 87 | 17.2% | 35.6% | 47.1% | 23.5% | -1.27 | -2.18 | -4.32 | -0.62 | `[-5.15,+0.98]` | -1.40 |
| `M4F3` | `tp_p4` | 148 | 62.8% | 28.4% | 8.8% | 77.6% | -2.69 | -3.11 | -4.08 | -1.51 | `-` | - |
| `M4F3` | `tp_p8` | 148 | 50.7% | 34.5% | 14.9% | 62.4% | -2.44 | -2.96 | -4.23 | -1.44 | `[-4.53,-1.58]` | -3.77 |
| `M4F3` | `tp_p12` | 148 | 37.8% | 40.5% | 21.6% | 50.1% | -2.92 | -3.63 | -5.27 | -1.76 | `-` | - |
| `M4F3` | `run_5_15` | 148 | 23.0% | 64.2% | 12.8% | 33.7% | -1.71 | -2.67 | -4.79 | -1.30 | `-` | - |
| `M4F3` | `run_8_15` | 148 | 29.0% | 52.0% | 18.9% | 37.5% | -1.51 | -2.36 | -4.28 | -1.15 | `-` | - |
| `M4F3` | `run_10_15` | 148 | 29.7% | 46.6% | 23.6% | 39.1% | -1.97 | -2.79 | -4.66 | -1.35 | `-` | - |
| `M4F3` | `run_10_20` | 148 | 22.3% | 50.0% | 27.7% | 30.8% | -2.09 | -2.98 | -5.03 | -1.45 | `[-5.03,-1.01]` | -2.88 |

### 3.3 Sensibilidad Timeout (`DEDUP_PHYSICAL`, `Delta_EV E1` bps)
| Mecanismo | Measured E1 | Pessimistic E1 | Neutral E1 | Optimistic E1 | `DEDUP_1S` E1 |
|---|---:|---:|---:|---:|---:|
| `tp_p4` | -3.12 | -2.60 | -2.01 | -1.84 | -3.09 |
| `tp_p8` | -3.79 | -3.29 | -2.33 | -1.76 | -3.71 |
| `tp_p12` | -3.96 | -3.86 | -2.59 | -1.45 | -3.89 |
| `run_5_15` | -2.64 | -3.81 | -2.64 | -1.80 | -2.58 |
| `run_8_15` | -2.95 | -4.56 | -2.62 | -1.47 | -2.89 |
| `run_10_15` | -3.23 | -5.25 | -2.52 | -1.07 | -3.17 |
| `run_10_20` | -3.26 | -6.11 | -2.91 | -0.64 | -3.19 |

## 4. Analisis Condicional (`BG-05/02/03/06`, `BV-03`) & Evaluacion de las 6 Reglas Pre-Especificadas
- **Sign-Alignment (Long vs Short)**: Long `n=104` (`raw_tfi=+0.604`, `corr_raw/signed_mo60=-0.192/-0.192`); Short `n=134` (`raw/signed_tfi=-0.584/+0.584`, `corr_raw/signed_mo60=-0.146/+0.146`).
- **Dinamica de Trade (`run_10_20 E1`)**: Hold [`<1s`(n=3, E1=-15.3), `1..10s`(n=28, E1=-5.5), `10..60s`(n=57, E1=-2.2), `>60s`(n=150, E1=-3.0)]; MAE [`<=5bp`(n=80, E1=-4.6), `5..25bp`(n=92, E1=+0.7), `>25bp`(n=66, E1=-7.2)].

### 4.1 Top 12 Features Causales (`run_10_20` & `tp_p8`, Cuantil Top vs Bottom `E1`)
| Feature | Sensor | AUC(R1020) | RB(R1020) | AUC(TP8) | RB(TP8) | TopQ(R1020) | BotQ(R1020) | Top-Bot |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `exit_sigma_60s_bps` | `BG-02` | 0.360 | -0.279 | 0.382 | -0.236 | -8.09 | -1.77 | -6.32 |
| `tp_target_bps` | `BG-03/Trade Dynamics` | 0.399 | -0.202 | 0.511 | +0.021 | -5.04 | -1.70 | -3.34 |
| `l1_ratio_at_fill` | `BV-03/BV-05` | 0.580 | +0.161 | 0.524 | +0.048 | -1.26 | -5.49 | +4.23 |
| `signed_exit_tfi_10s` | `BG-05` | 0.576 | +0.151 | 0.529 | +0.058 | -0.93 | -4.50 | +3.57 |
| `signed_exit_u_bin_bps` | `BG-02` | 0.573 | +0.145 | 0.583 | +0.166 | -2.85 | -6.14 | +3.29 |
| `exit_opp_l5_to_clip_t100` | `BG-05` | 0.441 | -0.117 | 0.486 | -0.028 | -5.16 | -1.88 | -3.28 |
| `exit_opp_l5_usd` | `BG-05` | 0.441 | -0.117 | 0.486 | -0.028 | -5.16 | -1.88 | -3.28 |
| `exit_er_5m` | `BG-05` | 0.449 | -0.103 | 0.422 | -0.155 | -3.24 | -1.84 | -1.39 |
| `queue_wait_ms` | `BV-03/BV-05` | 0.547 | +0.094 | 0.539 | +0.078 | -2.46 | -5.92 | +3.46 |
| `exit_spread_byb_bps` | `BG-02` | 0.457 | -0.086 | 0.459 | -0.082 | -4.15 | -1.89 | -2.27 |
| `exit_sigma_15m_bps` | `BG-05` | 0.458 | -0.084 | 0.484 | -0.032 | -3.76 | -0.53 | -3.23 |
| `tp_clamped_16` | `BG-03/Trade Dynamics` | 0.464 | -0.073 | 0.485 | -0.029 | -5.81 | -2.96 | -2.85 |

### 4.2 Evaluacion de las 6 Reglas Pre-Especificadas (`run_10_20` y `tp_p8`)
| Rule | Tgt | Cov% | n | E0 | E1 | E2 | H1/H2(E1) | LOSOmin | ExEDEN | ExSTRK | ExSub1s | t_NW | p_plcb | p_Holm | Gate |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| `R1_TFI_ER_TREND` | `run_10_20` | 50.0% | 119 | -1.66 | -2.53 | -4.59 | `-1.7/-3.4` | -3.37 | -2.32 | -2.02 | -2.20 | -2.01 | 0.2897 | 1.0000 | `FAIL` |
| `R1_TFI_ER_TREND` | `tp_p8` | 50.0% | 119 | -3.42 | -4.05 | -5.54 | `-3.6/-4.5` | -4.63 | -3.77 | -3.65 | -3.69 | -4.07 | 0.7213 | 1.0000 | `FAIL` |
| `R2_TFI_THIN_OPP_WALL` | `run_10_20` | 36.5% | 87 | -1.06 | -1.86 | -3.79 | `-1.3/-2.6` | -2.85 | -1.74 | -1.11 | -1.55 | -1.13 | 0.4585 | 1.0000 | `FAIL` |
| `R2_TFI_THIN_OPP_WALL` | `tp_p8` | 36.5% | 87 | -2.35 | -2.83 | -4.03 | `-2.2/-3.6` | -3.23 | -2.34 | -2.84 | -2.50 | -2.56 | 0.4156 | 1.0000 | `FAIL` |
| `R3_CLEAN_FAST_HIGHVOL` | `run_10_20` | 12.6% | 30 | -5.21 | -6.18 | -8.35 | `-9.4/-2.0` | -8.15 | -5.90 | -6.80 | -5.88 | -1.90 | 0.9271 | 1.0000 | `FAIL` |
| `R3_CLEAN_FAST_HIGHVOL` | `tp_p8` | 12.6% | 30 | -5.39 | -5.97 | -7.39 | `-7.9/-3.4` | -7.19 | -5.63 | -7.03 | -5.55 | -2.51 | 0.9201 | 1.0000 | `FAIL` |
| `R4_CLAMPED16_MOMENTUM` | `run_10_20` | 9.2% | 22 | -4.36 | -5.44 | -7.81 | `-6.2/-4.8` | -6.65 | -4.97 | -3.25 | -5.44 | -1.85 | 0.6044 | 1.0000 | `FAIL` |
| `R4_CLAMPED16_MOMENTUM` | `tp_p8` | 9.2% | 22 | -6.81 | -7.57 | -9.21 | `-7.3/-7.8` | -8.31 | -6.87 | -6.35 | -7.57 | -3.46 | 0.8452 | 1.0000 | `FAIL` |
| `R5_STRONG_OFI_ORACLE_EXIT` | `run_10_20` | 35.7% | 85 | +0.20 | -0.69 | -2.73 | `+1.9/-3.1` | -1.26 | -0.76 | -1.05 | -0.34 | -0.48 | 0.0110 | 0.1319 | `FAIL` |
| `R5_STRONG_OFI_ORACLE_EXIT` | `tp_p8` | 35.7% | 85 | -1.58 | -2.12 | -3.37 | `-0.4/-3.7` | -2.49 | -2.07 | -2.45 | -1.74 | -1.88 | 0.0320 | 0.3516 | `FAIL` |
| `R6_NONSUB1S_TFI_POS` | `run_10_20` | 84.5% | 201 | -1.70 | -2.60 | -4.69 | `-0.8/-4.3` | -3.23 | -2.58 | -1.79 | -2.60 | -2.67 | 0.1039 | 1.0000 | `FAIL` |
| `R6_NONSUB1S_TFI_POS` | `tp_p8` | 84.5% | 201 | -2.99 | -3.61 | -5.03 | `-2.3/-4.8` | -4.17 | -3.43 | -3.15 | -3.61 | -4.62 | 0.3996 | 1.0000 | `FAIL` |

## 5. Auditoria de Liquidez L5 (`BG-06`) Multi-Tier (`$100..$2000`), Cola Zombi (`F-07`), `H43-09` (`< 1s`) & Simbolo/UTC

### 5.1 Liquidez L5 Multi-Tier (`stop10_same_l5` & `exit_opp_l5`)
- `stop10_same_l5`: `n=113` (`47.5%` dedup), L5 `p50=$10245`, `min=$236`; `exit_opp_l5`: `n=238`, L5 `p50=$9767`, `min=$206`.
| Tier | Clip(`$`) | Stop10 >20% | Stop10 >100% | Stop10 Max% | OppL5 >20% | OppL5 >100% | OppL5 Max% |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Tier100` | 32.81 | 0.00% | 0.00% | 13.9% | 0.00% | 0.00% | 16.0% |
| `Tier200` | 65.62 | 0.88% | 0.00% | 27.8% | 1.26% | 0.00% | 31.9% |
| `Tier1000` | 328.12 | 14.16% | 0.88% | 139.2% | 18.07% | 1.26% | 159.6% |
| `Tier2000` | 656.25 | 26.55% | 2.65% | 278.3% | 28.15% | 3.78% | 319.1% |

### 5.2 Cola Zombi (`F-07`) vs `TP_0` Garantizado, `H43-09` (`< 1s`) y Simbolos Toxicos
- **Cola Zombi (`F-07`)**: `TP_0` garantizado=`+8.75 bps`; `hit_entry%` (`tp_p4/p8/p12`)=`26.1%`/`34.0%`/`37.8%`; `post_mae_60s` (`p50/p10/p05/min`)=`-8.2`/`-30.5`/`-37.0`/`-51.5 bps` (`<= -20/-50/-100 bps`: `21.4%` / `0.4%` / `0.0%`); Timeout (`n=81`) negativo tras `E1` Taker=`55.6%` (bruto `35.8%`).
| Ablacion / Cohorte | n | R1020 E1(bps) | TP_p8 E1(bps) | Detalle |
|---|---:|---:|---:|---|
| `H43-09 ALL (DEDUP)` | 238 | -3.26 | -3.79 | `sub1s=3 (1.3%)` |
| `H43-09 EX_SUB1S` | 235 | -3.11 | -3.60 | `delta=+0.15/+0.18 bps` |
| `Ex-EDEN` | 231 | -3.20 | -3.59 | `r1020+b=19.5%, tp12=-3.80` |
| `Ex-STRK` | 201 | -2.60 | -3.46 | `r1020+b=19.4%, tp12=-3.51` |
| `Ex-1000PEPE` | 233 | -3.41 | -3.84 | `r1020+b=19.3%, tp12=-4.05` |
| `Ex-Toxic3` | 189 | -2.67 | -3.27 | `r1020+b=18.5%, tp12=-3.41` |

### 5.3 Top 12 Simbolos (LOSO) & Concentracion UTC
| Symbol | n | Share% | NetBps | Clamp16% | R1020 +b% | R1020 E1 | TP8 E1 | LOSO R1020 | LOSO TP8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ALGOUSDT` | 47 | 19.8% | +7.63 | 2.1% | 21.3% | -2.16 | -1.85 | -3.53 | -4.26 |
| `STRKUSDT` | 37 | 15.6% | +10.46 | 32.4% | 21.6% | -6.86 | -5.53 | -2.60 | -3.46 |
| `ENAUSDT` | 21 | 8.8% | +8.53 | 9.5% | 33.3% | +1.17 | -1.11 | -3.69 | -4.04 |
| `INJUSDT` | 17 | 7.1% | +9.14 | 23.5% | 17.6% | -5.25 | -8.11 | -3.11 | -3.45 |
| `OPUSDT` | 17 | 7.1% | +8.39 | 11.8% | 41.2% | +3.93 | -0.75 | -3.81 | -4.02 |
| `AAVEUSDT` | 13 | 5.5% | +9.10 | 0.0% | 15.4% | -4.03 | -4.79 | -3.22 | -3.73 |
| `LINKUSDT` | 11 | 4.6% | +8.81 | 0.0% | 9.1% | -4.15 | +2.45 | -3.22 | -4.09 |
| `DOTUSDT` | 10 | 4.2% | +9.32 | 10.0% | 20.0% | +4.00 | +3.54 | -3.58 | -4.11 |
| `HBARUSDT` | 9 | 3.8% | +7.31 | 0.0% | 0.0% | -5.86 | -6.11 | -3.16 | -3.69 |
| `UNIUSDT` | 9 | 3.8% | +9.44 | 0.0% | 0.0% | -6.18 | -5.29 | -3.15 | -3.73 |
| `DOGEUSDT` | 7 | 2.9% | +9.89 | 0.0% | 0.0% | -12.66 | -14.62 | -2.98 | -3.46 |
| `EDENUSDT` | 7 | 2.9% | +8.44 | 14.3% | 28.6% | -5.13 | -10.26 | -3.20 | -3.59 |
- **Concentracion UTC**: activas=`18/24`, peak=`13:00 UTC` (`37`, `15.6%`), top-3=`39.9%`, `HHI=0.0866`, mejor/peor hora `R1020 E1`=`0h` (`+20.00`) / `18h` (`-8.79`).

## 6. Potencia Estadistica (`N_min` y Horas `V4.3-J`) & Hoja de Ruta Examen Ciego (`>= 168h`)

| Vista (`alpha=0.01`, `power=80%`) | n | Tr/h | Std(bps) | `N_min` (+1/+2/+3 bps) | Horas (+1/+2/+3 bps) | `MDE_17h` | `MDE_168h` |
|---|---:|---:|---:|---|---|---:|---:|
| `DEDUP_PHYSICAL (run_10_20)` | 238 | 14.0 | 13.73 | `2201/551/245` | `158/39/18h` | 3.04 | 0.97 |
| `DEDUP_PHYSICAL (tp_p8)` | 238 | 14.0 | 11.60 | `1573/394/175` | `113/28/13h` | 2.57 | 0.82 |
| `M3_CycleV2 (run_10_20)` | 40 | 2.3 | 10.93 | `1396/349/156` | `595/149/66h` | 5.91 | 1.88 |
| `M5_Heavy_CycleV2 (run_10_20)` | 87 | 5.1 | 12.85 | `1930/483/215` | `378/95/42h` | 4.71 | 1.50 |
| `M4_FortressV3 (run_10_20)` | 148 | 8.7 | 14.43 | `2431/608/271` | `280/70/31h` | 4.05 | 1.29 |

### 6.1 Comando CLI Verbatim Examen Ciego (`>= 168h`) y Gates Pre-Registrados
```bash
python scripts/research/lab_v44_win_ceilings_runner.py \
  --vault-dir data_local/audit_v43j_win_ceilings_168h/vault_v4_168h \
  --out-json data_local/audit_v43j_win_ceilings_168h/lab_v44_win_ceilings_168h_results.json \
  --out-md DOCS/LAB_V44_R1_WIN_CEILINGS_168H_BLIND_REPORT.md \
  --stage-label STAGE2_BLIND_OOS_168H
```
- **Gates Pre-Registrados (`>= 168h`)**: (1) Ventana continua `>= 168.0h`, `drift_e8 = 0`, `corrupt_mid = 0`, `join_rate >= 99%`; (2) `0` re-tuning sobre el snapshot ciego (mismas 6 reglas congeladas); (3) `Delta_EV E1 > 0` y `E2 >= 0` en `DEDUP_PHYSICAL` con `95% Block Boot CI > 0`, `p_Holm <= 0.01` y `p_placebo(1000x) <= 0.01`; (4) `H1 > 0 && H2 > 0`, `LOSO_min > 0`, `Ex-EDEN > 0`, `Ex-STRK > 0`, `Ex-sub1s > 0`; (5) Friccion L5 (`% > 20% L5` acotada en tiers objetivo) y cola zombi (`F-07`) estrictamente controlada sin degradar tail MAE.
