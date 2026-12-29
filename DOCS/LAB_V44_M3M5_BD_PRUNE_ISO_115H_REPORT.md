# VORTEX-ALFA-4.4 — Lab Offline de Defensas M3_11 & M5_HEAVY_17 (STAGE1_EXPLORATORY_115H)

> **STAGE1_EXPLORATORY_115H** | `M_cum_live=344` (`t_crit=4.1806`) | `K_lab_bd=3` -> `M_cum_adj=347` (`t_crit_adj_347=4.1825`) | `promotion_forbidden_lt_432h=True`
> **Host produccion**: `sniper-tokio-4 NO-TOUCH` | **Corte oficial**: `2027-01-11 01:01 CLT` (`432h`) | **Schema**: `lab_v44_m3m5_defenses_v1`
> **SSOT**: `run_id=v4_run_1798084901130496975` | `engine=v4.3.1` | `pulse=6915` | `uptime=115.25h` | `market_1m=6915` | `CANONICAL_SHA256=580dd8ad2fc93d04162d433a7bf15e0746ca2ada9d7fddf086765467887a976c`
> **Integridad**: `drift_e8=0` | `corrupt_mid=0` | `truncated_tail=0` | `M4 excluded=0 rows` | `10 arms x 4 tiers (Tier100/Tier200/Tier1000/Tier2000) = 40 portafolios reales`
> **Posiciones**: `closed=12159`, `open=227`, `total=12386` | `dedup(M3/M5/physical)=343/562/642` | **Tags**: [EMPIRICAL_REAL_115H] [EXACT_REACCOUNTING_E8] [COUNTERFACTUAL_CAUSAL_1M] [MANSKI_BOUNDS] [STRESS_SIM_PROXY] [INFERENCE]

## 1. Veredicto Ejecutivo Frio (`STAGE1_EXPLORATORY_115H`) + Mapa `Formula -> file:line` Rust + Chequeo SRE `115h`

`[EMPIRICAL_REAL_115H]` `[EXACT_REACCOUNTING_E8]`

- **Veredicto Stage-1**: `any_passes_t_crit_344=NO` | `any_passes_t_crit_adj_347=NO` | `max|t_NW6|=1.841` (`BD_COMBO_123|M3_V2`) | `max|t_NW12|=1.828` | `max|t_Andrews|=1.881`.
- **Certificados de motor**: `zero_lookahead=YES` | `bd_drift_e8=0` | `all_manski_monotonic=YES` | `all_fill_tiers_monotonic=YES` | `scar_lock_verified=YES`.
- **Shortlist ciega pre-432h**: `NINGUNA` | **Rechazadas/Neutrales**: `BASE_FLAT_4BP, BD1_FUNDING_COMP, BD2_TWO_STEP_ASYM, BD3_NEARMISS_TIEBREAK, BD_COMBO_123`.
- **Alcance estricto**: `M3_11 + M5_HEAVY_17` (`M4 excluded = 0 rows`, 4 tiers reales `Tier100, Tier200, Tier1000, Tier2000`). `promotion_forbidden_lt_432h = True` (`sniper-tokio-4 NO-TOUCH` hasta `2027-01-11 01:01 CLT`).

### 1.1 Mapa `Formula -> file:line` Rust Ground-Truth

|Mecanismo|Formula / Comportamiento Rust|Fuente (file:line)|
|---|---|---|
|take_profit_sv|TP=clamp(0.60*sigma_60s,10,16)bp + funding_tp_shift_e8, cuantizado a tick|src/domain/arms/m2_steroids_core.rs:64-70,257-266 + src/application/ablation_hooks.rs:28-50|
|breakeven_decay|age>8h & MAE>120bp -> TP=4.0bp + funding_tp_shift_e8 (**UNBOUNDED** en ablation_pruning.rs:150-151)|src/application/ablation_pruning_state.rs:17-19 + src/application/ablation_pruning.rs:146-174|
|l2a_emergency|DLiq<=10.0% (MAE>=944.5bp) unconditional taker close + 30m sym cooldown|src/application/ablation_pruning_state.rs:22,193 + src/application/ablation_pruning.rs:42-57|
|l2b_chronic|age>=24h & MAE>=600bp & cost<=SF & net>0 taker close + 15m global cooldown|src/application/ablation_pruning_state.rs:20,23-24 + src/application/ablation_pruning.rs:177-199|
|isolated_liq_5x|Margen aislado 5x (clip=21/64*W0, B=2000bp, liq_adv=1944.5bp, VaR=6.5625%/slot)|src/domain/signals/ablation_types.rs:17-20 + src/application/ablation_ledger.rs:241-263|
|funding_settlement|Asentamiento causal cada 8h UTC (notional*funding_rate_e8/E8 por posicion)|src/application/ablation_ledger.rs:223-240 + src/application/ablation_policy.rs:314-335|
|bz02_near_miss|Contador BZ-02 registra near-misses en banda [-10,0) bp respecto al target BE|src/application/ablation_trade_traj.rs:201-210|
|fees_vip0|Bybit V5 Linear VIP0: maker=2.0bp, taker=5.5bp, RT taker=7.5bp (ceil E8)|src/domain/fees.rs:24-31,66-92|

> **Hallazgo critico Rust (`ablation_pruning.rs:150-151`)**: `BreakevenDecay` en produccion **ya suma `funding_tp_shift_e8` sin tope (unbounded)** sobre `BREAKEVEN_TP_BPS = 4.0`. Por ello `BASE_CURRENT != BASE_FLAT_4BP`, y `BD1_FUNDING_COMP` (`+min(6, max(0, phi)) bp` si `age<24h & MAE<400bp`) acota/recalibra un shift ya activo en Rust.

### 1.2 Chequeo SRE `115h` (`sniper-tokio-4`, cgroup v2) `[EMPIRICAL_REAL_115H]`

|Unidad|Mem/Cap (MiB)|Composicion / Delta 112h->115h|Presion / Proyecciones 168h-432h|Veredicto|
|---|---|---|---|---|
|168h.service|830.36/832.00 (max 1024.00)|anon=74.18 (8.9%), inact_file=733.09 (88.3%)|ev.high=47 (+12), pgsteal=100.00%, PSI=908us (+161), swap=0B|HEALTHY_PAGE_CACHE_RECLAIM_PROVEN|
|web.service|104.85/160.00 (max 256.00)|anon=95.24 (90.8%), dCur=+0.35, dAnon=+0.52 MiB|slope=+128.1 KiB/h (anon +190.3), proj168=111.45, proj432=144.48 MiB, swap=0B|WATCH_WEB_ANON_DOMINATED_SAFE_432H|
|host|RAM avail=1415MB, swap=0MB|disk avail=13.00GB (34.0% used)|vault=821.0MB (+20.2MB vs 112h), dt=2.81h, UTC=2026-12-28 23:17:33 UTC|NO_TOUCH_OK|

## 2. Evaluacion Rigurosa de `BreakevenDecay` (`BD-1`, `BD-2`, `BD-3`, `BD-COMBO` vs `BASE_CURRENT` / `BASE_FLAT_4BP` y `CTRL_SCAR_MINUS2BP`) `[COUNTERFACTUAL_CAUSAL_1M]` + `[MANSKI_BOUNDS]`

### 2.1 Calibracion de Paridad 1:1 (`BASE_CURRENT` vs `trades.jsonl` real) `[EXACT_REACCOUNTING_E8]`

|FillTier|n_BD|FillMatch%|Med|PxErr|bp|RealNet(USD)|SimNet(USD)|ParityDiff|
|---|---|---|---|---|---|---|
|FILL_OPT|272|100.00%|0.000|+20.72|+22.79|+2.06|
|FILL_BASE|272|100.00%|0.000|+20.72|+21.52|+0.79|
|FILL_PESS|272|100.00%|0.000|+20.72|+21.52|+0.79|

### 2.2 Matriz Maestra `BreakevenDecay` (deltas USD vs `BASE_CURRENT` `FILL_BASE`: M3_ALL=-64.60 | M5_ALL=-356.17 | M3M5_ALL=-420.77 | dedup_physical=+13.82)

|Regla|Vista|dOPT|dBASE|dPESS|vsFLAT4|Manski_d[P,B,O]|NewZ/RescZ|dHold(h)|dBC01(h)|QueueIllus|
|---|---|---|---|---|---|---|---|---|---|---|
|BASE_FLAT_4BP|M3_ALL|-3.56|-3.56|-3.56|+0.00|[-4.17,-3.56,-3.56]|0/0|+0.0|+0.0|NO|
|BASE_FLAT_4BP|M5_ALL|+5.29|-2.94|-2.94|+0.00|[-6.18,-2.94,-2.94]|0/0|+0.0|+0.0|YES|
|BASE_FLAT_4BP|M3M5_ALL|+1.73|-6.49|-6.49|+0.00|[-10.35,-6.49,-6.49]|0/0|+0.0|+0.0|YES|
|BASE_FLAT_4BP|dedup_physical|+0.88|-0.12|-0.12|+0.00|[-0.38,-0.12,-0.12]|0/0|+0.0|+0.0|YES|
|BD1_FUNDING_COMP|M3_ALL|-0.32|-0.32|-0.32|+3.23|[-0.94,-0.32,-0.32]|0/0|+0.0|+0.0|NO|
|BD1_FUNDING_COMP|M5_ALL|-0.26|-0.26|-0.26|+2.68|[-2.30,-0.26,-0.26]|0/0|+0.0|+0.0|NO|
|BD1_FUNDING_COMP|M3M5_ALL|-0.58|-0.58|-0.58|+5.91|[-3.24,-0.58,-0.58]|0/0|+0.0|+0.0|NO|
|BD1_FUNDING_COMP|dedup_physical|-0.06|-0.06|-0.06|+0.05|[-0.22,-0.06,-0.06]|0/0|+0.0|+0.0|NO|
|BD2_TWO_STEP_ASYM|M3_ALL|+0.98|+0.98|+0.98|+4.54|[+0.36,+0.98,+0.98]|0/0|+0.0|+0.0|NO|
|BD2_TWO_STEP_ASYM|M5_ALL|-5.23|-4.80|-4.80|-1.86|[-7.43,-4.80,-4.19]|0/0|-110.5|-99.0|NO|
|BD2_TWO_STEP_ASYM|M3M5_ALL|-4.25|-3.82|-3.82|+2.68|[-7.07,-3.82,-3.21]|0/0|-110.5|-99.0|NO|
|BD2_TWO_STEP_ASYM|dedup_physical|-0.10|+0.04|+0.04|+0.16|[-0.15,+0.04,+0.11]|0/0|-0.4|-0.4|NO|
|BD3_NEARMISS_TIEBREAK|M3_ALL|+0.00|+0.00|+0.00|+3.56|[+0.00,+0.00,+0.00]|0/0|+0.0|+0.0|NO|
|BD3_NEARMISS_TIEBREAK|M5_ALL|+0.00|+0.00|+0.00|+2.94|[+0.00,+0.00,+0.00]|0/0|+0.0|+0.0|NO|
|BD3_NEARMISS_TIEBREAK|M3M5_ALL|+0.00|+0.00|+0.00|+6.49|[+0.00,+0.00,+0.00]|0/0|+0.0|+0.0|NO|
|BD3_NEARMISS_TIEBREAK|dedup_physical|+0.00|+0.00|+0.00|+0.12|[+0.00,+0.00,+0.00]|0/0|+0.0|+0.0|NO|
|BD_COMBO_123|M3_ALL|+8.19|+8.19|+8.19|+11.75|[+7.57,+8.19,+8.19]|0/0|+0.4|+0.0|NO|
|BD_COMBO_123|M5_ALL|+0.37|+0.80|+0.80|+3.74|[-1.24,+0.80,+1.41]|0/0|-110.3|-98.7|NO|
|BD_COMBO_123|M3M5_ALL|+8.56|+8.99|+8.99|+15.48|[+6.33,+8.99,+9.60]|0/0|-109.8|-98.7|NO|
|BD_COMBO_123|dedup_physical|+0.21|+0.35|+0.35|+0.47|[+0.20,+0.35,+0.43]|0/0|-0.4|-0.5|NO|
|CTRL_SCAR_MINUS2BP|M3_ALL|-27.27|-27.27|-27.27|-23.71|[-41.17,-27.27,-27.27]|0/0|-1.5|-0.6|NO|
|CTRL_SCAR_MINUS2BP|M5_ALL|-22.67|-24.45|-24.45|-21.52|[-54.33,-24.45,+2.83]|0/7|-58.9|-53.9|NO|
|CTRL_SCAR_MINUS2BP|M3M5_ALL|-49.93|-51.72|-51.72|-45.23|[-95.50,-51.72,-24.43]|0/7|-60.3|-54.4|NO|
|CTRL_SCAR_MINUS2BP|dedup_physical|-2.01|-2.51|-2.51|-2.39|[-5.17,-2.51,+0.79]|0/1|-11.9|-10.3|NO|

### 2.3 Cortes Limpios (`M3_REF`, `M5_REF`, `M3_V2`, `M5_V2`, `FILL_BASE` delta USD vs `BASE_CURRENT`)

|Regla|M3_REF|M5_REF|M3_V2|M5_V2|
|---|---|---|---|---|
|BASE_FLAT_4BP|-0.87|-0.70|-0.68|-0.51|
|BD1_FUNDING_COMP|-0.19|-0.13|+0.00|+0.00|
|BD2_TWO_STEP_ASYM|-0.02|-1.50|+0.56|-0.44|
|BD3_NEARMISS_TIEBREAK|+0.00|+0.00|+0.00|+0.00|
|BD_COMBO_123|+1.56|-0.36|+2.14|+0.67|
|CTRL_SCAR_MINUS2BP|-6.51|-4.57|-6.33|-7.15|

### 2.4 Atribucion `BD-2` + Diagnostico `BD-3` y `CTRL_SCAR_MINUS2BP`

|Vista|cap_8bp|miss_4bp|miss_eof|extra_8bp(USD)|drag_miss(USD)|net_attr(USD)|
|---|---|---|---|---|---|---|
|M3_ALL|52|0|0|+2.04|+0.00|+2.04|
|M5_ALL|119|0|0|-4.36|+0.00|-4.36|
|M3M5_ALL|171|0|0|-2.32|+0.00|-2.32|
|dedup_physical|8|0|0|+0.16|+0.00|+0.16|

- **Diagnostico `BD-3` (`bd3_triggered_cnt=0` en `M3M5_ALL`)**: Rust `BZ-02` (`ablation_trade_traj.rs:201-210`) mide near-misses en `[-10, 0) bp` respecto al target BE; en el replay causal 1m los rebotes `[+2, +4) bp` tras `8h` atraviesan de largo hacia `+4 bp` sin acumular `>=2` near-misses previos bajo saturacion `BC-01` (`>=12h`). Resultado en este corte: `0` disparos causales (`dBASE = +0.00 USD`).
- **Control negativo `CTRL_SCAR_MINUS2BP` (`SCAR-LOCK H-07`)**: `M3M5_ALL=-51.72 USD`, `dedup_physical=-2.51 USD` (`sanity_scar_lock_reproduced=YES`), confirmando que aceptar TP `-2 bp` cristaliza perdida y destruye edge.

## 3. Inferencia Estadistica Completa (`NW-6 / NW-12 / Andrews`, `Bootstrap 1,000x`, `Placebo 500x`, `H1/H2`, `Regime A/B`, `LOSO`) `[INFERENCE]`

- **Parametros**: `n_hours=116`, `split_hour=89`, `t_crit_344=4.1806`, `t_crit_adj_347=4.1825` (`K_lab_bd=3`), `Bootstrap=1000x` (seed `44115`), `Placebo=500x` (seed `55115`).

### 3.1 Inferencia `BreakevenDecay` (`FILL_BASE` vs `BASE_CURRENT`)

|Regla|Vista|t_NW6|t_NW12|t_And(L)|CI95%(USD)|P(>0)|p_plac|H1/H2|RegA/B|LOSO(worst/flip)|Veredicto|
|---|---|---|---|---|---|---|---|---|---|---|---|
|BASE_FLAT_4BP|M3_ALL|-1.39|-1.46|-1.32(0)|[-9.61,+0.00]|0.000|N/A|-1.06/-2.50(Y)|-1.06/-2.50(Y)|NEARUSDT(-1.06/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BASE_FLAT_4BP|M5_ALL|-1.21|-1.26|-1.17(0)|[-8.36,+0.00]|0.000|N/A|-0.44/-2.49(Y)|-0.44/-2.49(Y)|NEARUSDT(-0.44/OK)|FAIL_MAKER_QUEUE_ILLUSION|
|BASE_FLAT_4BP|M3M5_ALL|-1.31|-1.38|-1.25(0)|[-17.98,+0.00]|0.000|N/A|-1.50/-4.99(Y)|-1.50/-4.99(Y)|NEARUSDT(-1.50/OK)|FAIL_MAKER_QUEUE_ILLUSION|
|BASE_FLAT_4BP|dedup_physical|-1.03|-1.06|-1.00(0)|[-0.35,+0.00]|0.000|N/A|-0.12/+0.00(N)|-0.12/+0.00(N)|DOGEUSDT(-0.05/OK)|FAIL_MAKER_QUEUE_ILLUSION|
|BD1_FUNDING_COMP|M3_ALL|-1.03|-1.06|-1.00(0)|[-0.96,+0.00]|0.000|N/A|-0.32/+0.00(N)|-0.32/+0.00(N)|DOGEUSDT(+0.00/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD1_FUNDING_COMP|M5_ALL|-1.03|-1.06|-1.00(0)|[-0.77,+0.00]|0.000|N/A|-0.26/+0.00(N)|-0.26/+0.00(N)|DOGEUSDT(+0.00/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD1_FUNDING_COMP|M3M5_ALL|-1.03|-1.06|-1.00(0)|[-1.73,+0.00]|0.000|N/A|-0.58/+0.00(N)|-0.58/+0.00(N)|DOGEUSDT(+0.00/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD1_FUNDING_COMP|dedup_physical|-1.03|-1.06|-1.00(0)|[-0.19,+0.00]|0.000|N/A|-0.06/+0.00(N)|-0.06/+0.00(N)|DOGEUSDT(+0.00/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD2_TWO_STEP_ASYM|M3_ALL|+0.75|+1.00|+0.55(0)|[-1.32,+3.88]|0.710|N/A|+0.98/+0.00(N)|+0.98/+0.00(N)|SOLUSDT(+0.11/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD2_TWO_STEP_ASYM|M5_ALL|-0.94|-0.97|-0.91(0)|[-16.47,+3.34]|0.186|N/A|-0.19/-4.60(Y)|-0.19/-4.61(Y)|HBARUSDT(-0.17/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD2_TWO_STEP_ASYM|M3M5_ALL|-0.67|-0.70|-0.63(0)|[-16.29,+6.17]|0.270|N/A|+0.79/-4.60(N)|+0.79/-4.61(N)|HBARUSDT(+0.81/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD2_TWO_STEP_ASYM|dedup_physical|+0.10|+0.11|+0.09(0)|[-0.80,+0.82]|0.554|N/A|+0.30/-0.26(N)|+0.30/-0.26(N)|OPUSDT(-0.12/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD3_NEARMISS_TIEBREAK|M3_ALL|+0.00|+0.00|+0.00(0)|[+0.00,+0.00]|0.000|1.000|+0.00/+0.00(Y)|+0.00/+0.00(Y)|ADAUSDT(+0.00/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD3_NEARMISS_TIEBREAK|M5_ALL|+0.00|+0.00|+0.00(0)|[+0.00,+0.00]|0.000|1.000|+0.00/+0.00(Y)|+0.00/+0.00(Y)|AAVEUSDT(+0.00/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD3_NEARMISS_TIEBREAK|M3M5_ALL|+0.00|+0.00|+0.00(0)|[+0.00,+0.00]|0.000|1.000|+0.00/+0.00(Y)|+0.00/+0.00(Y)|AAVEUSDT(+0.00/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD3_NEARMISS_TIEBREAK|dedup_physical|+0.00|+0.00|+0.00(0)|[+0.00,+0.00]|0.000|1.000|+0.00/+0.00(Y)|+0.00/+0.00(Y)|AAVEUSDT(+0.00/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD_COMBO_123|M3_ALL|+1.68|+1.75|+1.68(0)|[+0.22,+18.81]|0.975|1.000|+5.69/+2.50(Y)|+5.69/+2.50(Y)|XLMUSDT(+4.21/OK)|SHORTLIST_FOR_432H_BLIND_OOS|
|BD_COMBO_123|M5_ALL|+0.14|+0.14|+0.12(0)|[-10.09,+12.16]|0.540|1.000|+2.91/-2.11(N)|+2.91/-2.11(N)|XLMUSDT(-2.33/F)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|BD_COMBO_123|M3M5_ALL|+0.95|+0.96|+0.86(0)|[-6.85,+29.52]|0.821|1.000|+8.60/+0.39(Y)|+8.60/+0.39(Y)|XLMUSDT(+1.89/OK)|SHORTLIST_FOR_432H_BLIND_OOS|
|BD_COMBO_123|dedup_physical|+0.64|+0.62|+0.70(0)|[-0.60,+1.46]|0.744|1.000|+0.61/-0.26(N)|+0.61/-0.26(N)|XLMUSDT(+0.08/OK)|REJECT_OR_NEUTRAL_NO_PROMOTION|
|CTRL_SCAR_MINUS2BP|M3_ALL|-2.07|-1.93|-2.11(0)|[-53.96,-2.94]|0.000|N/A|-19.51/-7.76(Y)|-19.52/-7.75(Y)|XLMUSDT(-19.31/OK)|SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED|
|CTRL_SCAR_MINUS2BP|M5_ALL|-1.67|-1.60|-1.84(0)|[-54.29,+1.24]|0.033|N/A|-19.83/-4.63(Y)|-22.09/-2.37(Y)|NEARUSDT(-16.97/OK)|SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED|
|CTRL_SCAR_MINUS2BP|M3M5_ALL|-1.96|-1.84|-2.10(0)|[-105.32,-5.82]|0.009|N/A|-39.34/-12.38(Y)|-41.60/-10.12(Y)|NEARUSDT(-36.74/OK)|SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED|
|CTRL_SCAR_MINUS2BP|dedup_physical|-1.55|-1.34|-1.71(1)|[-5.71,+0.24]|0.040|N/A|-2.95/+0.44(N)|-3.22/+0.71(N)|OPUSDT(-1.72/OK)|SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED|

- **Placebo 500x**: `BD3_NEARMISS_TIEBREAK|M3M5_ALL`: elig=367, trig=0, obs=+0.00, null=+0.00 (p95=+0.00), p=1.000, beats05=NO ; `BD3_NEARMISS_TIEBREAK|dedup_physical`: elig=23, trig=0, obs=+0.00, null=+0.00 (p95=+0.00), p=1.000, beats05=NO ; `BD_COMBO_123|M3M5_ALL`: elig=367, trig=0, obs=+0.00, null=+0.00 (p95=+0.00), p=1.000, beats05=NO ; `BD_COMBO_123|dedup_physical`: elig=23, trig=0, obs=+0.00, null=+0.00 (p95=+0.00), p=1.000, beats05=NO.

### 3.2 Inferencia `PruneEmergency` (`L2A / L2B OFF vs ON`, `dUSD = CF_HOLD - Real E1/E2`)

|Contraste|Vista|dUSD|t_NW6|t_NW12|t_And|CI95%(USD)|P(>0)|H1/H2|RegA/B|LOSO(worst/flip)|Veredicto|
|---|---|---|---|---|---|---|---|---|---|---|---|
|L2A_OFF_vs_ON_E1|M3_ALL|-6.13|-1.03|-1.06|-1.00|[-18.39,+0.00]|0.000|+0.00/-6.13(N)|+0.00/-6.13(N)|DOTUSDT(+0.00/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2A_OFF_vs_ON_E1|M5_ALL|+9.84|+1.02|+1.03|+1.00|[+0.00,+29.52]|0.658|+0.00/+9.84(N)|+0.00/+9.84(N)|OPUSDT(+0.00/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2A_OFF_vs_ON_E1|M3M5_ALL|+3.71|+0.32|+0.32|+0.32|[-18.39,+29.52]|0.555|+0.00/+3.71(N)|+0.00/+3.71(N)|OPUSDT(-6.13/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2A_OFF_vs_ON_E2|M3_ALL|-6.13|-1.03|-1.06|-1.00|[-18.39,+0.00]|0.000|+0.00/-6.13(N)|+0.00/-6.13(N)|DOTUSDT(+0.00/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2A_OFF_vs_ON_E2|M5_ALL|+9.84|+1.02|+1.03|+1.00|[+0.00,+29.52]|0.658|+0.00/+9.84(N)|+0.00/+9.84(N)|OPUSDT(+0.00/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2A_OFF_vs_ON_E2|M3M5_ALL|+3.71|+0.32|+0.32|+0.32|[-18.39,+29.52]|0.555|+0.00/+3.71(N)|+0.00/+3.71(N)|OPUSDT(-6.13/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2B_OFF_vs_ON_E1|M3_ALL|-26.22|-0.81|-0.84|-0.79|[-98.25,+18.25]|0.305|+3.56/-29.78(N)|+3.56/-29.78(N)|XLMUSDT(+6.21/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2B_OFF_vs_ON_E1|M5_ALL|-29.23|-0.66|-0.68|-0.66|[-130.74,+46.09]|0.288|-0.59/-28.64(Y)|-1.05/-28.19(Y)|XLMUSDT(+3.20/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2B_OFF_vs_ON_E1|M3M5_ALL|-55.45|-0.76|-0.79|-0.77|[-218.00,+58.94]|0.273|+2.97/-58.42(N)|+2.51/-57.96(N)|XLMUSDT(+9.40/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2B_OFF_vs_ON_E2|M3_ALL|-26.22|-0.81|-0.84|-0.79|[-98.25,+18.25]|0.305|+3.56/-29.78(N)|+3.56/-29.78(N)|XLMUSDT(+6.21/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2B_OFF_vs_ON_E2|M5_ALL|-29.23|-0.66|-0.68|-0.66|[-130.74,+46.09]|0.288|-0.59/-28.64(Y)|-1.05/-28.19(Y)|XLMUSDT(+3.20/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|
|L2B_OFF_vs_ON_E2|M3M5_ALL|-55.45|-0.76|-0.79|-0.77|[-218.00,+58.94]|0.273|+2.97/-58.42(N)|+2.51/-57.96(N)|XLMUSDT(+9.40/F)|UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION|

## 4. Auditoria `PruneEmergency` (`L2A / L2B`) en `M3` y `M5` + Teorema Martingala `[EMPIRICAL_REAL_115H]` + `[EXACT_REACCOUNTING_E8]`

### 4.1 Contabilidad Exacta `E0 / E1 / E2 (H43-09 L5)` y Contrafactual `HOLD_NO_L2`

|Alcance|Clase|n|E0(USD)|E1(USD)|E2(USD)|SlipL5|CF_HOLD|Sav_E1|Sav_E2|L5>20/100|CF(L/T/O)|
|---|---|---|---|---|---|---|---|---|---|---|---|
|M3M5_ALL|L2A|6|-81.18|-81.60|-81.60|0.00|-77.89|-3.71|-3.71|0/0|0/0/6|
|M3M5_ALL|L2B|30|-263.00|-266.61|-266.61|0.00|-322.06|+55.45|+55.45|0/0|0/8/22|
|M3M5_ALL|combined|36|-344.17|-348.21|-348.21|0.00|-399.96|+51.74|+51.74|0/0|0/8/28|
|M3|L2A|1|-30.97|-31.14|-31.14|0.00|-37.27|+6.13|+6.13|0/0|0/0/1|
|M3|L2B|10|-104.40|-105.66|-105.66|0.00|-131.88|+26.22|+26.22|0/0|0/2/8|
|M3|combined|11|-135.38|-136.80|-136.80|0.00|-169.15|+32.35|+32.35|0/0|0/2/9|
|M5|L2A|5|-50.21|-50.47|-50.47|0.00|-40.63|-9.84|-9.84|0/0|0/0/5|
|M5|L2B|20|-158.59|-160.95|-160.95|0.00|-190.18|+29.23|+29.23|0/0|0/6/14|
|M5|combined|25|-208.80|-211.41|-211.41|0.00|-230.81|+19.39|+19.39|0/0|0/6/19|

- **Monotonicidad `E0 >= E1 >= E2`**: `YES` | **Concentracion por gemelos**: `XLMUSDT Tier2000` explica `+64.85 USD` (`117.0%` del ahorro neto `L2B`, `47.4%` absoluto); en `L2A`, `OPUSDT=83.3%` y `DOTUSDT=16.7%`.
- **Contrafactual `L2A_MAKER15S_CD6H` `[COUNTERFACTUAL_CAUSAL_1M]`**: `n=6`, maker15s fills=`6` / fallback=`0` (`100.0%`), mejora exec vs `E2`=`+0.27 USD`; `CD6h` bloquea `5` reentradas (neto `+0.44 USD`, ahorro `-0.44 USD`); delta combinado vs `L2A E2` = **`-0.17 USD`**.

- **Top eventos `class|arm|tier|sym`** (6/33 por `|Sav_E1|`): `L2B|M5HeavyRef|Tier2000|XLMUSDT`(n=1, E1=-14.22, E2=-14.22, SavE1=+32.43) ; `L2B|M3Ref|Tier2000|XLMUSDT`(n=1, E1=-14.20, E2=-14.20, SavE1=+32.43) ; `L2B|M5HeavyRef|Tier1000|APTUSDT`(n=1, E1=-5.39, E2=-5.39, SavE1=+11.87) ; `L2B|M5HeavyRef|Tier2000|APTUSDT`(n=1, E1=-5.39, E2=-5.39, SavE1=+11.87) ; `L2B|M5HeavyRef|Tier2000|INJUSDT`(n=1, E1=-8.97, E2=-8.97, SavE1=-9.69) ; `L2A|M5HeavyTarget01|Tier1000|OPUSDT`(n=1, E1=-31.51, E2=-31.51, SavE1=-6.14).

### 4.2 Teorema Martingala (`p_liq*(d) = (d + F_RT + S_L5 - Psi) / (B - Psi)`) y Recuperacion `115h` `[INFERENCE]`

|d(bp)|F_RT(bp)|B(bp)|p_liq*(Psi=0)|p_liq*(Psi=50)|
|---|---|---|---|---|
|600|7.5|2000|30.38%|28.59%|
|945|7.5|2000|47.62%|46.28%|
|1400|7.5|2000|70.38%|69.62%|

|Vista|MAE(bp)|n(open)|obs_liq%|LB_rec%|AJ_115h%|p*(0)|p*(50)|obs<p*(0/50)|
|---|---|---|---|---|---|---|---|---|
|M3_ALL|<100|4701(20)|0.00%|96.47%|96.84%|0.96%|-1.58%|Y/N|
|M3_ALL|100-200|274(0)|0.00%|85.40%|85.40%|7.91%|5.55%|Y/Y|
|M3_ALL|200-400|212(0)|0.00%|81.60%|81.60%|14.63%|12.44%|Y/Y|
|M3_ALL|400-600|10(0)|0.00%|70.00%|70.00%|20.47%|18.44%|Y/Y|
|M3_ALL|600-900|74(58)|0.00%|0.00%|0.00%|32.47%|30.73%|Y/Y|
|M3_ALL|>=900|8(7)|0.00%|0.00%|0.00%|63.52%|62.58%|Y/Y|
|M5_ALL|<100|6230(20)|0.00%|97.03%|97.31%|0.98%|-1.56%|Y/N|
|M5_ALL|100-200|459(20)|0.00%|78.65%|82.90%|7.35%|4.98%|Y/Y|
|M5_ALL|200-400|240(22)|0.00%|75.00%|81.88%|15.94%|13.78%|Y/Y|
|M5_ALL|400-600|55(1)|0.00%|56.36%|58.18%|21.59%|19.58%|Y/Y|
|M5_ALL|600-900|103(64)|0.00%|3.88%|60.50%|33.69%|31.99%|Y/Y|
|M5_ALL|>=900|20(15)|0.00%|0.00%|0.00%|48.07%|46.73%|Y/Y|
|dedup_physical|<100|562(1)|0.00%|98.04%|98.20%|0.97%|-1.57%|Y/N|
|dedup_physical|100-200|42(2)|0.00%|76.19%|80.75%|7.36%|4.98%|Y/Y|
|dedup_physical|200-400|22(2)|0.00%|72.73%|77.84%|14.86%|12.67%|Y/Y|
|dedup_physical|400-600|6(1)|0.00%|83.33%|100.00%|21.93%|19.93%|Y/Y|
|dedup_physical|600-900|9(2)|0.00%|0.00%|0.00%|31.36%|29.60%|Y/Y|
|dedup_physical|>=900|1(0)|0.00%|0.00%|0.00%|47.72%|46.38%|Y/Y|

## 5. Resiliencia ante `IsolatedLiquidation` en `M3` y `M5` (`115h` Real + `[STRESS_SIM_PROXY]`)

### 5.1 Evidencia Empirica Real `115h` `[EMPIRICAL_REAL_115H]`

- **Estado epistemico**: `liqs_m3=0`, `liqs_m5=0`, `liqs_total=0`, `n_eff_liq=0 < 5` -> **`UNDERPOWERED_N_EFF_LIQ_LT_5`** (`l2_promotion_forbidden=YES`).
- **Censo `near10` (`flight_blackbox_60s`)**: total=`27` (`near_liq_10pct=27`, `M3=7`, `M5=20`) | `pre_112h`: `14` (DOTUSDT:11, APTUSDT:3) | nueva ola `112h->115h`: `13` (OPUSDT:13).
- **Exposicion simultanea**: `max_simultaneous_red_slots_same_side`: `M3=5`, `M5=5`, `M3M5=5` (peor `M3Ref|Tier100`) | `peak_adverse_upnl_pct_cap`: `M3=-12.38%`, `M5=-12.60%`, `M3M5=-12.60%` (peor `M5HeavyCycleV2|Tier200`).
- **Certificado `TP_Sac == 0.00%` (`115h` real, `entries=12386`, `tp_wins=11629`)**: `PostLiqCooldown_8h` (`blk=0`, `TP_Sac=0.00%`), `PostLiqCooldown_12h` (`blk=0`, `TP_Sac=0.00%`), `CircuitBreaker_2Liq_24h` (`blk=0`, `TP_Sac=0.00%`), `all_zero_sacrifice=YES`.

|k slots|VaR_extremo (%W0 = k*6.5625%)|Perdida Tier2000 (USD)|
|---|---|---|
|1|6.5625%|131.25|
|2|13.1250%|262.50|
|3|19.6875%|393.75|
|4|26.2500%|525.00|
|5|32.8125%|656.25|
|6|39.3750%|787.50|

### 5.2 Simulacion Sintetica de Estres `[STRESS_SIM_PROXY]` (Estrictamente Separada de `115h` Real)

> **Separacion epistemica estricta**: Toda esta subseccion es `[STRESS_SIM_PROXY]` (contable/sintetica, **NUNCA** mezclada con evidencia empirica `115h`).

- **Reconstruccion exacta `167-TP` (`Tier2000`, `tp_net=12.0bp`, `drift_e8=0`) `[EXACT_REACCOUNTING_E8]`**: `OPT1 + HWM_OpW` reconstruye `W0` en **`167 TP`** con **`decap_below_w0=0`** (con fee entrada: `167 TP`, `decap=0`) vs **`223 TP`** sin HWM `Large 1/4` (`+56 TP`, `+33.53%`; `Small 1/7=195 TP`; discreto peor caso=`223 TP`) | 4 tiers: `Tier100:167TP/decap=0, Tier200:167TP/decap=0, Tier1000:167TP/decap=0, Tier2000:167TP/decap=0`.
- **Proteccion pre-liq `300-TP` (`open_red=-3.0%`)**: `HWM_OpW` preserva `VL_surv_liq=59.06 USD` (`deps=75`, `choked=0`) vs `HWM_MTM` `VL_surv_liq=44.10 USD` (`choked=19`, ventaja `HWM_OpW` = **`+14.96 USD`**).
- **Cascada doble ola (`Tier2000`, `margin/slot=131.25 USD`, anclas 115h: OPUSDT(1321bp/101.7h), DOTUSDT(1273bp/68.6h), APTUSDT(1243bp/89.4h), XLMUSDT(1054bp/97.2h))**:

|Escenario(ev)|Politica|Liq(tk/blk)|Loss(USD)|Saved(USD)|VaR(%W0/red)|drift_e8|
|---|---|---|---|---|---|---|
|S1(2)|NO_DEFENSE|2/0|-262.50|+0.00|13.12% (-0.00pp)|0|
|S1(2)|PostLiqCooldown_8h|1/1|-131.25|+131.25|6.56% (-6.56pp)|0|
|S1(2)|PostLiqCooldown_12h|1/1|-131.25|+131.25|6.56% (-6.56pp)|0|
|S1(2)|CircuitBreaker_2Liq_24h|2/0|-262.50|+0.00|13.12% (-0.00pp)|0|
|S2(3)|NO_DEFENSE|3/0|-393.75|+0.00|19.69% (-0.00pp)|0|
|S2(3)|PostLiqCooldown_8h|3/0|-393.75|+0.00|19.69% (-0.00pp)|0|
|S2(3)|PostLiqCooldown_12h|3/0|-393.75|+0.00|19.69% (-0.00pp)|0|
|S2(3)|CircuitBreaker_2Liq_24h|2/1|-262.50|+131.25|13.12% (-6.56pp)|0|
|S3(7)|NO_DEFENSE|7/0|-918.75|+0.00|45.94% (-0.00pp)|0|
|S3(7)|PostLiqCooldown_8h|4/3|-525.00|+393.75|26.25% (-19.69pp)|0|
|S3(7)|PostLiqCooldown_12h|4/3|-525.00|+393.75|26.25% (-19.69pp)|0|
|S3(7)|CircuitBreaker_2Liq_24h|3/4|-393.75|+525.00|19.69% (-26.25pp)|0|

## 6. Recomendacion Fria Pre-`168h` / `432h` (`2027-01-11 01:01 CLT`) & CLI Verbatim Reutilizable

### 6.1 Clasificacion Fria de Hipotesis

- **Sobreviven para evaluacion ciega OOS (`168h` / `432h`, sin promocion hoy)**: `BD shortlist = NINGUNA (pendiente potencia OOS 168h/432h)`; escudos estructurales de sacrificio cero (`TP_Sac == 0.00%`): `PostLiqCooldown (8h/12h)` y `CircuitBreaker_2Liq_24h`; y regla contable `OPT1 + HWM_OpW` (`167-TP`, `decap_below_w0 == 0`).
- **Mueren / Rechazadas o Neutrales hoy**: `rejected_or_neutral = BASE_FLAT_4BP, BD1_FUNDING_COMP, BD2_TWO_STEP_ASYM, BD3_NEARMISS_TIEBREAK, BD_COMBO_123` | `FAIL_MAKER_QUEUE_ILLUSION`: `BASE_FLAT_4BP` | `BD3_NEARMISS_TIEBREAK` (`0` disparos causales) | `L2A/L2B` (`UNDERPOWERED_N_EFF_LIQ_LT_5`, dominado por gemelos `XLMUSDT/OPUSDT/DOTUSDT`) | `CTRL_SCAR_MINUS2BP` (falsificado, confirma `SCAR-LOCK H-07`).
- **Regla operativa vinculante**: `promotion_forbidden_lt_432h = True`. Mantener **`sniper-tokio-4 NO-TOUCH`** sin mutaciones de codigo ni parametros hasta el corte oficial **`2027-01-11 01:01 CLT` (`432h`)**.

### 6.2 CLI Verbatim Reutilizable (`115h`, `168h`, `432h`)

```bash
# 115h (Stage-1 Exploratory SSOT):
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_115h/vault_v4_168h --out-json data_local/audit_v431_115h/lab_v44_m3m5_defenses_115h_results.json --out-md DOCS/LAB_V44_M3M5_BD_PRUNE_ISO_115H_REPORT.md --stage-label STAGE1_EXPLORATORY_115H --regime-split-pulse 5327
# 168h (Stage-2 Checkpoint Blind OOS):
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_m3m5_defenses_168h_results.json --out-md DOCS/LAB_V44_M3M5_BD_PRUNE_ISO_168H_REPORT.md --stage-label STAGE2_CHECKPOINT_168H --regime-split-pulse 5327
# 432h (Stage-3 Official Cut — 2027-01-11 01:01 CLT):
python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_168h --out-json data_local/audit_v431_432h/lab_v44_m3m5_defenses_432h_results.json --out-md DOCS/LAB_V44_M3M5_BD_PRUNE_ISO_432H_REPORT.md --stage-label STAGE3_OFFICIAL_432H --regime-split-pulse 5327
```
