# VORTEX-ALFA-4.2 — Auditoría Forense Profunda 4.28h (`vault_v4_168h`)

> **Tag**: `[EMPIRICAL_REAL_4H | K = 0 | M_cum_live = 329 | NO-TOUCH]` (+ `[BOUNDED_OHLC_1M_PROXY]` en `slot_veto_signal`) | **Snapshot**: `data_local/audit_v42_4h/vault_v4_168h` (`run_id = v4_run_1797271537645961001`) | **Ventana**: `258` pulsos (`1..258`, `4.2834 h`, `2026-12-14T18:06:37Z` → `2026-12-14T22:23:37Z`) | **I/O**: `129,043` JSONL (`0` tail/mid corrupt), `44/44` `drift_e8 = 0` | **Scar-Lock**: Diagnóstico puro; **cero ajuste de umbrales** ($n = 1$ liq/universo).

## 0. Resumen Ejecutivo (Bloques 1–6)

|Bloque|Tag|Resumen Cuantitativo|Estado|
|---|---|---|---|
|1. A2.4 (`F3`/`StormShield`)|`[EMPIRICAL_REAL_4H]`|`24/24` `n4=240`; `EDENUSDT` `73.35 bps` solo `<120m` warmup; `n4>=120` max `56.31 bps`; `f3_vetoes=0`|`A24_DESIGN_EXPECTED`|
|2. `IsolatedLiquidation`|`[EMPIRICAL_REAL_4H]`|`24` liqs `EDENUSDT Short` (`6` Coh.A `87.12m`, `18` Coh.B `17.16m`) vs `Ref` `PruneEmergency` `22:12:26Z` (`0.18243`)|Confirmado 1:1|
|3. `VolCap`, Timing, Feeder|`[EMPIRICAL_REAL_4H]`|`VolCap=5,318` (`p251`)→`9,738`/`233,712` (`p258`); costo `` `-$0.4517` ``; `24/24 HOT_ENTRY`; `4` `RECONNECT` (`0` gaps)|Atribuido E8|
|4. `M3 Tier2000` (`#17`)|`[EMPIRICAL_REAL_4H]`|`#17` (`id=61`, `PENDLEUSDT Short`, `PruneAntiStub`, `fr=0.1340`, `-1.3056`) → `+1.8220` MTM (`XLMUSDT` cascada)|Puente `0` drift|
|5. L1 & `slot_veto_signal`|`[EMPIRICAL_REAL_4H]`+`[BOUNDED_OHLC_1M_PROXY]`|Clip `32.81..656.25` > L1 `p50` `S12` (`2.90..58.05x`), $W_{\text{cap}}$ `p10@25%=2.12`; `6,077` vetos (`82.15%` MFE`>=14` vs `18.00%` MAE`<=-100` `30m`)|Cuello L1 medido|
|6. Chasis 3A, E8, Disco|`[EMPIRICAL_REAL_4H]`|`0` `"symbols"`/`post_close_update`/`echo_zero`, `100%` `mid_e8`, `open_snap_15m` (`0` diff), `2,634` `TT5`, `808.18 MiB`/`168h`|`PASS` (`drift_e8=0`)|

## 1. Bloque 1 — Autopsia A2.4 (`F3` / `StormShieldTracker`) `[EMPIRICAL_REAL_4H]`

- **Veredicto**: **`A24_DESIGN_EXPECTED`** (`wiring_ok=true`). `24/24` símbolos alcanzaron `n4>=120` y `n4=240`; `0` cruces `n4>=120` ∧ `med_4h>=72.0` (`symbols_crossed_72_post_warmup=[]`, `post_cross_signals_m1_m4=0`, `recorded_f3_storm_shield_vetoes=0`). `EDENUSDT` marcó `73.35 bps` (`73.3476`) únicamente en `<120m` warmup (`first_gt72_pulse=2`, `18:07:37Z`); post-warmup (`n4>=120`) su techo fue **`56.31 bps`** (`56.3079`, cierre `46.19`, `med_2h=40.58`), pese al pico puntual `1,573.07 bps` (`p248`).
- **Rust 1:1 (`file:line`)**: `observe_storm_shield` envía `st.sigma_60s_bps()` (`BookL2|Trade`) a `observe_tick` (`ablation_runner_step.rs:11-16`), reteniendo el último tick válido del bucket `60s` hasta avanzar o `flush_closed_before(r)` (`ablation_runner.rs:222`) previo a `on_pulse` (`:245-252`). Externos no auditados (`4`): `ablation_hooks.rs`, `ablation_signals.rs`, `ablation_vault.rs` & `ablation_market_1m.rs`, `domain/arms/mod.rs` & `m2_steroids_core.rs`.

|Archivo Whitelisted (`5/5`)|Citas `file:line`|Responsabilidad|
|---|---|---|
|`src/application/ablation_storm_shield.rs`|`:1-21,50-63`, `:29-46`, `:66-104`, `:107-132`, `:135-158`|Constantes, `f32::total_cmp`, `push_closed`, `observe_tick`, `flush`|
|`src/application/ablation_runner.rs`|`:33,90,192-209`, `:221-255`|Observe/dispatch y `flush_closed_before` previo a `on_pulse`|
|`src/application/ablation_runner_step.rs`|`:11-20`|Ingesta `sigma_60s_bps()` en `BookL2|Trade`|
|`src/application/ablation_policy.rs`|`:299-334`|Gate `StormShield` en entrada|
|`src/domain/arms/fortress_v3_variants.rs`|`:82-109`|Habilitación `M1FortressV3` / `M4FortressV3`|

|Símbolo|Univ|`max_sig60`|`max_med4h` (`n>=120`)|`max_med4h_all`|`cur_med4h`|`n4`|`crossed_72`|`post_cross`|
|---|---|---|---|---|---|---|---|---|
|EDENUSDT|H12+U18|1573.07|56.31|73.35|46.19|240|false|0|
|STRKUSDT|H12+U18|145.13|41.05|65.34|33.07|240|false|0|
|RIVERUSDT|H12|96.64|28.72|31.58|24.43|240|false|0|
|ZETAUSDT|H12|170.73|18.45|26.37|16.78|240|false|0|
|NEARUSDT|S12+U18|49.71|14.00|15.37|13.27|240|false|0|
|ALGOUSDT|H12+U18|40.96|13.48|20.50|12.25|240|false|0|
|IOTXUSDT|H12|65.06|13.40|18.55|12.61|240|false|0|
|ADAUSDT|S12+U18|46.16|11.77|11.77|11.77|240|false|0|
|ENAUSDT|H12+U18|83.12|10.30|11.70|9.58|240|false|0|
|FILUSDT|H12|61.28|10.14|12.99|9.97|240|false|0|

## 2. Bloque 2 — `IsolatedLiquidation` vs `M1Ref` / `M4Ref` `[EMPIRICAL_REAL_4H]`

- **`24` liqs (`EDENUSDT Short`, `0` en `M3*`/`*Ref`, `CycleV1==CycleV2==FortressV3`)**: **Coh. A (`n=6`)**: `M4*` `Tier100/200`, fill `20:45:32Z` (`0.16529`, `sig=80.85`) → cierre `22:12:39Z` (`87.12m`, `0.19755`); `win30m` (`129` b., `min_l1=0.16205`): `p130` `0.165435` (`sig=62.03`), `p159` `0.16308` (`sig=73.84`). **Coh. B (`n=18`)**: `M1*` (`T100..2k`) + `M4*` (`T1k/2k`), fill `21:55:34Z` (`0.16662`, `sig=92.21`) → cierre `22:12:44Z` (`17.16m`, `0.19926`); `win30m` (`59` b., `min_l1=0.16676`): `p200` `0.16876` (`27.07`), `p229` `0.16959` (`85.04`), `p230` `0.16726` (`95.95`). **Spike/reversión**: `p247` (`22:12:37Z`, `0.193955`, `sig=628.46`) → pico `p248` (`22:13:37Z`, `high=0.22953`, **`max_sigma=1,573.07`**, `L1=0.1890`) → `p258` (`22:23:37Z`, `0.17123`, `sig=146.48`, `L1=0.1701`). **`TT5`**: `mfe=0.91` (A)/`2.10` (B); `mae=1,951.72` (A)/`1,958.95` (B); `be=None`; `stub=false` (`100%` non-stub `0s`); `dist_liq=0%`; Coh. A `30m` (`25%`): `upnl=-199`, `fr=10,000`.
- **`Ref` (`PruneEmergency`)**: `22:12:26.066334Z` (`exit=0.18243`, `mae=948.87` `M1Ref T100/200` y `1,036.97` resto; `dist_liq=9.96%/9.08%`). Match `1:1` en `T100/200`; `S-diff` en `T1k/2k` (`Ref` sostenía entrada `20:45:31Z`).

|Coh|Brazo|Tier|Dur(m)|`fr`|`exit_px`|Net|SF|Ref/Match|Ref `exit_px`|Ref Net|Ref SF Pre|Delta|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|B|M1CycleV1|T100|17.16|1.0000|0.19926|-6.5380|0|M1Ref 1:1|0.18243|-3.1409|2.0862|-3.3971|
|B|M1CycleV1|T200|17.16|1.0000|0.19926|-13.1094|0|M1Ref 1:1|0.18243|-6.2818|3.9454|-6.8276|
|B|M1CycleV1|T1000|17.16|0.7613|0.19926|-50.0026|0|M1Ref S-diff|0.18243|-4.8020|11.9756|-45.2006|
|B|M1CycleV1|T2000|17.16|0.3807|0.19926|-50.0026|0|M1Ref S-diff|0.18243|-4.8020|17.2557|-45.2006|
|B|M1CycleV2|T100|17.16|1.0000|0.19926|-6.5380|0|M1Ref 1:1|0.18243|-3.1409|2.0862|-3.3971|
|B|M1CycleV2|T200|17.16|1.0000|0.19926|-13.1094|0|M1Ref 1:1|0.18243|-6.2818|3.9454|-6.8276|
|B|M1CycleV2|T1000|17.16|0.7613|0.19926|-50.0026|0|M1Ref S-diff|0.18243|-4.8020|11.9756|-45.2006|
|B|M1CycleV2|T2000|17.16|0.3807|0.19926|-50.0026|0|M1Ref S-diff|0.18243|-4.8020|17.2557|-45.2006|
|B|M1FortressV3|T100|17.16|1.0000|0.19926|-6.5380|0|M1Ref 1:1|0.18243|-3.1409|2.0862|-3.3971|
|B|M1FortressV3|T200|17.16|1.0000|0.19926|-13.1094|0|M1Ref 1:1|0.18243|-6.2818|3.9454|-6.8276|
|B|M1FortressV3|T1000|17.16|0.7613|0.19926|-50.0026|0|M1Ref S-diff|0.18243|-4.8020|11.9756|-45.2006|
|B|M1FortressV3|T2000|17.16|0.3807|0.19926|-50.0026|0|M1Ref S-diff|0.18243|-4.8020|17.2557|-45.2006|
|B|M4CycleV1|T1000|17.16|0.7613|0.19926|-50.0026|0|M4Ref S-diff|0.18243|-4.8020|12.4826|-45.2006|
|B|M4CycleV1|T2000|17.16|0.3807|0.19926|-50.0026|0|M4Ref S-diff|0.18243|-4.8020|20.0718|-45.2006|
|B|M4CycleV2|T1000|17.16|0.7613|0.19926|-50.0026|0|M4Ref S-diff|0.18243|-4.8020|12.4826|-45.2006|
|B|M4CycleV2|T2000|17.16|0.3807|0.19926|-50.0026|0|M4Ref S-diff|0.18243|-4.8020|20.0718|-45.2006|
|B|M4FortressV3|T1000|17.16|0.7613|0.19926|-50.0026|0|M4Ref S-diff|0.18243|-4.8020|12.4826|-45.2006|
|B|M4FortressV3|T2000|17.16|0.3807|0.19926|-50.0026|0|M4Ref S-diff|0.18243|-4.8020|20.0718|-45.2006|
|A|M4CycleV1|T100|87.12|1.0000|0.19755|-6.5520|0|M4Ref 1:1|0.18243|-3.4201|1.9004|-3.1319|
|A|M4CycleV1|T200|87.12|0.7003|0.19755|-9.1993|0|M4Ref 1:1|0.18243|-4.8020|3.6004|-4.3973|
|A|M4CycleV2|T100|87.12|1.0000|0.19755|-6.5520|0|M4Ref 1:1|0.18243|-3.4201|1.9004|-3.1319|
|A|M4CycleV2|T200|87.12|0.7003|0.19755|-9.1993|0|M4Ref 1:1|0.18243|-4.8020|3.6004|-4.3973|
|A|M4FortressV3|T100|87.12|1.0000|0.19755|-6.5520|0|M4Ref 1:1|0.18243|-3.4201|1.9004|-3.1319|
|A|M4FortressV3|T200|87.12|0.7003|0.19755|-9.1993|0|M4Ref 1:1|0.18243|-4.8020|3.6004|-4.3973|

## 3. Bloque 3 — `VolCap = 5,318`, Timing, Atribución y Feeder `[EMPIRICAL_REAL_4H]`

- **Mercado `sigma_60s` y contadores**: Sobre `6,192` sym-min: `>120 bps` = `17` (`3` sym: `EDENUSDT` `15` [`1,573.07`, `p248`], `ZETAUSDT` `1` [`170.73`, `p248`], `STRKUSDT` `1` [`145.13`, `p53`]); `>72 bps` = `64` (`5` sym: + `RIVERUSDT` `2` [`96.64`, `p29`], `ENAUSDT` `1` [`83.12`, `p86`]). Split: `HIVOL_12` (`17`/`64`), `UNIVERSE_18` (`16`/`61`), `STANDARD_12` (`0`/`0` → `vol_cap_vetoes=0` en `M3*`). En `p251` (`22:16:37Z`): **`5,318`** por `(brazo,tier)` gated (`127,632` suma en `24` gated); en `p258`: **`9,738`** c/u → `233,712` (`latest_state == regime_1m`, `0` discrepancias).
- **Atribución E8 `Ref` vs `CycleV1`**: `VolCap <= 120` bloqueó `3` `EDENUSDT Short` (`20:43:32–51Z`, `128.57..133.20 bps`), aportando exactamente **`-$0.4517`** (`0.43%` M1 / `0.46%` M4).

|Par|Tier|Tr|ΔMTM|ΔWal|ΔuPnL|`VolCap>120`|`Liq vs Emg`|`Liq Alone`|`Emg/Stub`|Otros+Adj|
|---|---|---|---|---|---|---|---|---|---|---|
|M1 Ref vs V1|T100|93→90|-3.4568|-3.4576|+0.0008|-0.0602|-3.3971|+0.0000|+0.0000|-0.0002|
|M1 Ref vs V1|T200|92→89|-6.9291|-6.9297|+0.0006|-0.1017|-6.8276|+0.0000|+0.0000|-0.0004|
|M1 Ref vs V1|T1000|70→72|-45.3327|-45.3327|+0.0000|-0.1449|+0.0000|-50.0026|+3.8716|+0.9433|
|M1 Ref vs V1|T2000|70→79|-48.6182|-47.1042|-1.5140|-0.1449|+0.0000|-50.0026|+3.8716|-0.8282|
|**M1 Ref vs V1**|**Tot**|—|**-104.3367**|**-102.8241**|**-1.5126**|**-0.4517**|**-10.2248**|**-100.0053**|**+7.7432**|**+0.1145**|
|M4 Ref vs V1|T100|72→69|-3.1918|-3.1922|+0.0003|-0.0602|-3.1319|+0.0000|+0.0000|-0.0000|
|M4 Ref vs V1|T200|71→68|-4.4990|-4.4990|+0.0000|-0.1017|-4.3973|+0.0000|+0.0000|+0.0000|
|M4 Ref vs V1|T1000|65→66|-45.7215|-45.7215|+0.0000|-0.1449|+0.0000|-50.0026|+3.8716|+0.5544|
|M4 Ref vs V1|T2000|65→81|-44.9485|-43.3470|-1.6015|-0.1449|+0.0000|-50.0026|+2.9232|+3.8774|
|**M4 Ref vs V1**|**Tot**|—|**-98.3608**|**-96.7596**|**-1.6012**|**-0.4517**|**-7.5292**|**-100.0053**|**+6.7948**|**+4.4318**|

|Coh|`n`|Brazos/Tiers|`entry_sig`|`bar_sig`|`>72` post-fill|`>120` post-fill|Hold|`max_hold_sig`|`CALM_SWAN`|`HOT_ENTRY`|
|---|---|---|---|---|---|---|---|---|---|---|
|A|6|M4* T100/T200|80.85|73.84|0.0934m|87.09m|87.12m|628.46|0|6|
|B|18|M1* T100..2k + M4* T1k/2k|92.21|85.04|0.0525m|17.05m|17.16m|628.46|0|18|

**Feeder (`2,827` health, `44` raw = `4` `RECONNECT` únicos `11/11` paridad, `trade=0`, `bybit=0`)**:

|`#`|UTC|Stream (Backoff)|Pulso (Offset)|Gaps `ticks==0`|Ratio Mín.|Ticks `p-2..p+2`|
|---|---|---|---|---|---|---|
|1|21:01:06.144502Z|binance_bbo (1.0s)|p175 (+28.34s)|0|0.8534|33579/32935/46006/57445/54441|
|2|21:01:11.561827Z|binance_bbo (2.0s)|p176 (-26.24s)|0|1.0576|32935/46006/57445/54441/51272|
|3|21:01:28.533169Z|binance_bbo (1.0s)|p176 (-9.27s)|0|1.0576|32935/46006/57445/54441/51272|
|4|22:12:48.616085Z|binance_bbo (1.0s)|p247 (+10.73s)|0|0.7525|26136/25397/26562/40174/32255|

## 4. Bloque 4 — Divergencia Exacta `M3 Tier2000` (`#17` / `trade_id = 61`) `[EMPIRICAL_REAL_4H]`

`M3CycleV1 == M3CycleV2` son idénticos 1:1, y `T100/T200/T1000` igualan `M3Ref`. En `Tier2000`, todo deriva del trade `#17` (`trade_id=61`): `PENDLEUSDT Short` (`21:01:40Z`→`21:01:41Z`→`21:32:41Z`), cerrado por **`PruneAntiStub`** (`fr=0.1340`, `gross=-1.2416`, `fee_in=0.0176`, `fee_out=0.0464`, **`net=-1.3056 USD`**; `maker_bbo_evict` `21:31:41Z` `1.3003` → `taker_fallback_close` `21:32:41Z` `1.1841`). En `p251`: `MTM +0.6391`, `Net -1.1466`, `uPnL +1.7858`; en `p258`: `MTM +1.8220` (`1977.7677` vs `1975.9457`), `Wallet -1.1466` (`2004.7699` vs `2005.9165`, `17` vs `16`), `uPnL +2.9686` (`-27.0021` vs `-29.9708`, `6` vs `7`). Así evitó `uPnL=-0.4656` del `PENDLEUSDT` abierto en `M3Ref` (`qty=97`, `0.9053→0.9096`) y cambió la cascada: `M3Ref` abrió `XLMUSDT Short` (`22:13:21Z`, `qty=5491`, `uPnL=-2.5585`), mientras `M3Cycle*` reabrió `PENDLEUSDT Short` (`22:13:18Z`, `qty=37`, `uPnL=-0.0555`). Puente E8 (`reconciled_to_zero_e8=true`): `trade_61_hit (-1.288010)` + `ref_xlm_fee_avoided (+0.131235)` + `v1_new_pendle_partial_tp_net (+0.010139; +0.023400 - 0.013261)` = **`-1.146636` Wallet** + `+2.968621` uPnL = **`+1.821985` MTM**.

## 5. Bloque 5 — Profundidad L1, $W_{\text{cap}}$ y Contrafactual `slot_veto_signal`

### 5.1 `[EMPIRICAL_REAL_4H]` L1 (`min_l1_depth_e8`), Saturación y Cuellos `M3` (`STANDARD_12`)

|Universo|`n`|L1 `min`|L1 `p10`|L1 `p25`|L1 `p50`|L1 `p90`|`sp p50`|`tk p50`|
|---|---|---|---|---|---|---|---|---|
|STANDARD_12|3,096|0.0546|2.7855|5.5920|11.3050|644.89|1.87|1,344.5|
|HIVOL_12|3,096|0.0032|0.0892|0.1702|1.2081|18.12|2.60|1,163.0|
|UNIVERSE_18|4,644|0.0040|0.1652|1.8322|5.6808|296.52|1.89|1,371.0|

|Univ|Tier (`Clip`)|`Clip/p10`|`Clip/p50`|`%>25%`|`%>100%`|$W_{\text{cap}}$ `p10@25%`|$W_{\text{cap}}$ `p50@25%`|$W_{\text{cap}}$ `p10@100%`|
|---|---|---|---|---|---|---|---|---|
|S12|T100 (32.81)|11.78x|2.90x|77.81%|65.67%|2.12|8.61|8.49|
|S12|T200 (65.62)|23.56x|5.80x|83.85%|71.93%|2.12|8.61|8.49|
|S12|T1000 (328.12)|117.80x|29.02x|93.12%|85.95%|2.12|8.61|8.49|
|S12|T2000 (656.25)|235.60x|58.05x|94.74%|90.08%|2.12|8.61|8.49|
|H12|T100 (32.81)|367.94x|27.16x|98.74%|93.90%|0.07|0.92|0.27|
|H12|T200 (65.62)|735.87x|54.32x|99.55%|96.96%|0.07|0.92|0.27|
|H12|T1000 (328.12)|3679.36x|271.61x|99.97%|99.74%|0.07|0.92|0.27|
|H12|T2000 (656.25)|7358.71x|543.22x|100.00%|99.94%|0.07|0.92|0.27|
|U18|T100 (32.81)|198.63x|5.78x|84.84%|75.15%|0.13|4.33|0.50|
|U18|T200 (65.62)|397.27x|11.55x|89.13%|80.34%|0.13|4.33|0.50|
|U18|T1000 (328.12)|1986.35x|57.76x|95.41%|90.57%|0.13|4.33|0.50|
|U18|T2000 (656.25)|3972.70x|115.52x|96.49%|93.37%|0.13|4.33|0.50|

|Top `STANDARD_12`|L1 `p10`|L1 `p50`|`T100>25%`|`T100>100%`|`T2k>100%`|$W_{\text{cap}}$ `p10@25%`|$W_{\text{cap}}$ `p50@25%`|$W_{\text{cap}}$ `p10@100%`|
|---|---|---|---|---|---|---|---|---|
|DOTUSDT|0.7377|5.0689|100.00%|99.22%|100.00%|0.5620|3.8620|2.2481|
|PENDLEUSDT|0.9302|1.8610|100.00%|99.61%|100.00%|0.7087|1.4179|2.8349|
|UNIUSDT|3.9101|5.7622|100.00%|96.12%|100.00%|2.9791|4.3903|11.9165|
|AVAXUSDT|5.0917|6.2210|98.84%|94.19%|100.00%|3.8794|4.7398|15.5174|
|NEARUSDT|5.1960|21.5300|81.40%|56.59%|98.06%|3.9588|16.4038|15.8353|
|DOGEUSDT|5.5121|22.6895|91.47%|65.50%|99.61%|4.1997|17.2872|16.7987|

*Resto `STANDARD_12`*: `LINKUSDT` (`p10=5.58`, `W=4.25`), `SUIUSDT` (`5.59`, `4.26`), `XRPUSDT` (`5.98`, `4.55`), `SOLUSDT` (`11.41`, `8.69`), `XLMUSDT` (`89.71`, `68.35`), `ADAUSDT` (`95.67`, `72.89`, `T2k>100%=39.53%`).

### 5.2 `[BOUNDED_OHLC_1M_PROXY]` Contrafactual `slot_veto_signal` (`6,077` eventos)

> **Caveat**: Barras OHLC `1m` no observan precedencia intrabarra MFE vs MAE ni fill maker. `6,077` vs `295,050` `latest_state.slot_cap` (`2.06%`); `side_cap=5,298` (`slots=4..9`, `same=4..6`, `score=-0.5407`, `sig60=14.63`), `slot_cap=779` (`slots=10`, `same=5`, `score=+0.5216`, `sig60=19.52`); `Short=4,057`, `Long=2,020`; top: `NEARUSDT` `940`, `1000PEPEUSDT` `587`, `ALGOUSDT` `547`, `ADAUSDT` `537`. `CycleV1==CycleV2==FortressV3` (`M1*` `496`, `M3*` `187`, `M4*` `872`).

|Horizonte/Seg|`n`|Cens. Der.|`missed>=14`|`dodged<=-100`|`both`|`mfe p50`|`mae p50`|`close p50`|
|---|---|---|---|---|---|---|---|---|
|+5m|6,077|18 (0.30%)|4,107 (67.58%)|255 (4.20%)|88 (1.45%)|+19.70|-17.54|+0.00|
|+15m|6,077|342 (5.63%)|4,827 (79.43%)|711 (11.70%)|413 (6.80%)|+30.93|-28.21|+0.00|
|+30m|6,077|602 (9.91%)|4,992 (82.15%)|1,094 (18.00%)|735 (12.09%)|+37.43|-34.68|+1.77|
|+60m|6,077|1,252 (20.60%)|5,413 (89.07%)|1,572 (25.87%)|1,304 (21.46%)|+50.61|-47.71|+4.30|
|30m Long/Short|2,020/4,057|1.68/14.00%|86.14/80.16%|31.04/11.51%|19.80/8.26%|+37.43/+37.36|-43.90/-33.63|+7.08/+0.00|
|60m Long/Short|2,020/4,057|7.57/27.09%|91.29/87.97%|42.77/17.45%|34.06/15.18%|+45.14/+58.55|-85.89/-39.40|+14.81/+1.86|
|30m M1 Ref/Cyc*|490/496|10.20/10.08%|86.53/86.29%|24.08/24.19%|18.78/18.55%|+46.64/+46.64|-43.85/-42.76|+11.26/+11.26|
|30m M3 Ref/Cyc*|192/187|18.75/18.18%|66.67/66.31%|20.83/21.39%|10.42/10.70%|+20.30/+19.34|-34.23/-34.25|-10.75/-13.10|
|30m M4 Ref/Cyc*|917/872|8.29/8.49%|82.55/82.22%|13.52/14.22%|8.29/8.83%|+36.57/+36.57|-33.40/-33.51|+1.77/+0.00|
|60m M1 Ref/Cyc*|490/496|18.37/18.15%|92.24/91.94%|34.69/35.08%|31.84/31.85%|+67.73/+67.33|-63.62/-64.68|+6.44/+6.03|
|60m M3 Ref/Cyc*|192/187|27.08/25.13%|79.17/79.14%|25.00/25.67%|18.75/19.25%|+28.43/+26.95|-48.73/-50.36|-4.61/-4.91|
|60m M4 Ref/Cyc*|917/872|21.81/20.87%|89.09/88.99%|20.07/21.10%|15.27/16.28%|+44.80/+45.14|-41.89/-42.91|+8.39/+8.02|

## 6. Bloque 6 — Chasis 3A, E8 (`44`), `open_snap_15m`, `TT5`, Disco y SHA-256 `[EMPIRICAL_REAL_4H]`

### 6.1 Reconciliación Exacta E8 (`44/44`, `M1 → M3 → M4`, `max_abs_drift_e8 = 0`)

|Brazo|Tier|Wallet|uPnL|MTM|Net|Tr|Op|`open_br`|`drift`|
|---|---|---|---|---|---|---|---|---|---|
|M1Ref|T100|99.4927|-5.9461|93.5466|-0.5073|93|8|-0.0877|0|
|M1Ref|T200|198.4272|-11.9027|186.5245|-1.5728|92|8|-0.1759|0|
|M1Ref|T1000|1007.1827|-33.5304|973.6523|+7.1827|70|8|-0.5639|0|
|M1Ref|T2000|2012.4629|-40.1539|1972.3090|+12.4629|70|8|-1.0863|0|
|M1CycleV1|T100|96.0351|-5.9453|90.0898|-3.9649|90|8|-0.0877|0|
|M1CycleV1|T200|191.4975|-11.9021|179.5955|-8.5025|89|8|-0.1759|0|
|M1CycleV1|T1000|961.8501|-33.5304|928.3197|-38.1499|72|8|-0.5639|0|
|M1CycleV1|T2000|1965.3587|-41.6679|1923.6909|-34.6413|79|8|-1.1075|0|
|M1CycleV2|T100|96.0351|-5.9453|90.0898|-3.9649|90|8|-0.0877|0|
|M1CycleV2|T200|191.4975|-11.9021|179.5955|-8.5025|89|8|-0.1759|0|
|M1CycleV2|T1000|961.8501|-33.5304|928.3197|-38.1499|72|8|-0.5639|0|
|M1CycleV2|T2000|1965.3587|-41.6679|1923.6909|-34.6413|79|8|-1.1075|0|
|M1FortressV3|T100|96.0351|-5.9453|90.0898|-3.9649|90|8|-0.0877|0|
|M1FortressV3|T200|191.4975|-11.9021|179.5955|-8.5025|89|8|-0.1759|0|
|M1FortressV3|T1000|961.8501|-33.5304|928.3197|-38.1499|72|8|-0.5639|0|
|M1FortressV3|T2000|1965.3587|-41.6679|1923.6909|-34.6413|79|8|-1.1075|0|
|M3Ref|T100|100.3917|-1.7784|98.6133|+0.3917|16|7|-0.0444|0|
|M3Ref|T200|200.7283|-3.6149|197.1134|+0.7283|16|7|-0.0904|0|
|M3Ref|T1000|1003.3160|-17.0155|986.3005|+3.3160|16|7|-0.4101|0|
|M3Ref|T2000|2005.9165|-29.9708|1975.9457|+5.9165|16|7|-0.7288|0|
|M3CycleV1|T100|100.3917|-1.7784|98.6133|+0.3917|16|7|-0.0444|0|
|M3CycleV1|T200|200.7283|-3.6149|197.1134|+0.7283|16|7|-0.0904|0|
|M3CycleV1|T1000|1003.3160|-17.0155|986.3005|+3.3160|16|7|-0.4101|0|
|M3CycleV1|T2000|2004.7699|-27.0021|1977.7677|+4.7699|17|6|-0.5699|0|
|M3CycleV2|T100|100.3917|-1.7784|98.6133|+0.3917|16|7|-0.0444|0|
|M3CycleV2|T200|200.7283|-3.6149|197.1134|+0.7283|16|7|-0.0904|0|
|M3CycleV2|T1000|1003.3160|-17.0155|986.3005|+3.3160|16|7|-0.4101|0|
|M3CycleV2|T2000|2004.7699|-27.0021|1977.7677|+4.7699|17|6|-0.5699|0|
|M4Ref|T100|98.7181|-3.3111|95.4070|-1.2819|72|8|-0.0497|0|
|M4Ref|T200|198.9739|-6.4945|192.4794|-1.0261|71|8|-0.0957|0|
|M4Ref|T1000|1007.6898|-21.9300|985.7598|+7.6898|65|8|-0.3699|0|
|M4Ref|T2000|2015.2790|-33.0781|1982.2008|+15.2790|65|8|-0.5750|0|
|M4CycleV1|T100|95.5259|-3.3108|92.2151|-4.4741|69|8|-0.0497|0|
|M4CycleV1|T200|194.4750|-6.4945|187.9805|-5.5250|68|8|-0.0957|0|
|M4CycleV1|T1000|961.9683|-21.9300|940.0383|-38.0317|66|8|-0.3699|0|
|M4CycleV1|T2000|1971.9320|-34.6796|1937.2524|-28.0680|81|7|-0.5412|0|
|M4CycleV2|T100|95.5259|-3.3108|92.2151|-4.4741|69|8|-0.0497|0|
|M4CycleV2|T200|194.4750|-6.4945|187.9805|-5.5250|68|8|-0.0957|0|
|M4CycleV2|T1000|961.9683|-21.9300|940.0383|-38.0317|66|8|-0.3699|0|
|M4CycleV2|T2000|1971.9320|-34.6796|1937.2524|-28.0680|81|7|-0.5412|0|
|M4FortressV3|T100|95.5259|-3.3108|92.2151|-4.4741|69|8|-0.0497|0|
|M4FortressV3|T200|194.4750|-6.4945|187.9805|-5.5250|68|8|-0.0957|0|
|M4FortressV3|T1000|961.9683|-21.9300|940.0383|-38.0317|66|8|-0.3699|0|
|M4FortressV3|T2000|1971.9320|-34.6796|1937.2524|-28.0680|81|7|-0.5412|0|

### 6.2 Invariantes Fase 3A, `open_snap_15m`, `TradeTrajectory5`, Disco 168h y SHA-256

- **Fase 3A (`5/5 PASS`)**: `"symbols"` en `regime_1m`=`0`; `post_close_update`=`0` (`0` viol.); `echo_zero`=`0` (`15,393` `queue_abort`: `12,390` `OracleToxic`, `3,003` `AdverseQueueDepletion`); `mid_e8`=`100.0%` (`6,192/6,192`); `pulse_seq` `0` gaps (`258` `market_1m`, `258×11` `regime_1m`). Eventos: `27,207`.
- **`open_snap_15m` (`PASS`)**: `187` snaps (`17`/brazo), `748` checks, `3,859` pos (`1,159` `is_baby`=`30.03%`), `0` mismatches, `max_abs_upnl_diff_e8=0`.
- **`TradeTrajectory5` (`2,634`)**: `621` (`23.58%`) `stub_fill`; `2,013` (`76.42%`) `reached_non_stub` (tardíos `257`=`9.76%`, `0.0011s`); `76` (`2.89%`) `be_touch` (`4,478.5s`); `180` (`6.83%`) `upnl_30m` (`p50=-199`, `fr=10,000`). Familias `M1/M3/M4` (`1,315/194/1,125`): `mfe=16.25/16.19/16.25`, `mae=11.90/6.45/10.07`; salidas: `TakeProfitSv` (`2,575`, `16.26/9.67`), `PruneAntiStub` (`27`, `100% stub`, `mae=261.66`), `IsolatedLiquidation` (`24`, `mae=1,958.95`), `PruneEmergency` (`8`, `mae=1,036.97`).

|Archivo|Bytes|MiB|MiB/h|168h MiB|168h GiB|
|---|---|---|---|---|---|
|market_1m.jsonl|1,977,535|1.89|0.4403|73.97|0.0722|
|latest_state.json|211,139|0.20|0.0470|7.90|0.0077|
|regime_1m.jsonl|8,534,559|8.14|1.9002|319.23|0.3117|
|events.jsonl|5,936,756|5.66|1.3218|222.06|0.2169|
|trades.jsonl|3,896,818|3.72|0.8676|145.76|0.1423|
|open_snap_15m.jsonl|1,049,923|1.00|0.2338|39.27|0.0384|
|**Total**|**21,606,730**|**20.61**|**4.8106**|**808.18**|**0.7892**|

|Artefacto|SHA-256|
|---|---|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/lab_v42_4h/__init__.py`|`70c3714a2465dff8db0770c2f2fccdece2ae3481b93511c5216f721ee6a638ec`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/lab_v42_4h/loader.py`|`0cc0ff653df29637e756e8624202a0b444b3822143c6f8e5ad411d670bff195f`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/lab_v42_4h/mod_a24_liqs.py`|`0480b1c3f880ec26aac9c1415cff37d65921f2843bf552014e24c3dc2995e13b`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/lab_v42_4h/mod_volcap_m3.py`|`10f68270e7e137888a12c18723b0592f303265ef85acc941ccb77178e5eef7c8`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/lab_v42_4h/mod_depth_slots.py`|`d218873aeecb533e29dda6792357151eed89e6912f07be201a411d8826bc4345`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/lab_v42_4h/mod_chassis_e8.py`|`72576bdb5a0e1d324d171f4df1b6d2e1fbad9f8d1f3a2b2aa8419733ab6d3889`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/audit_v42_4h_deep_lab.py`|`712850ba81cfa410823071fe7ed700252022b8ba82ff006002ce527c35dfb633`|
|`D:/Desarrollo/VORTEX-ALFA-4/scripts/research/test_audit_v42_4h_deep_lab.py`|`a7eafa46b3ec9bd05f3a560b6fc100b2bbf53ce3409d6ca33769cc0c001c3df4`|
|`data_local/audit_v42_4h/vault_v4_168h/latest_state.json`|`e404fd69b53fe6867c5ca2ab7f56a22fefa3c3ebfd4f95a0642ab582677c205e`|
|`data_local/audit_v42_4h/vault_v4_168h/market_1m.jsonl`|`b061817d724bd9f0fcea70458e202ab2af8469cfd591c8b5e2ad95a377440474`|
