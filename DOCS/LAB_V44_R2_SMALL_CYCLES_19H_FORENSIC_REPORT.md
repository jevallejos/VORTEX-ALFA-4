# VORTEX-ALFA-4.4 (Linea R2) — Informe Forense Small Cycles & Telemetria `V4.3.1/4.3.1b`

> **Stage**: `STAGE1_EXPLORATORY_19H` | **Schema**: `lab_v44_r2_small_cycles_v1` | **Snapshot**: `data_local/audit_v431_cycles_19h/vault_v4_168h` | **SHA-256**: `39af720159dc0100` | **Gate**: `PROHIBIDO PROMOVER < 168h` (`uptime_h=19.35h`, `engine=v4.3.1`)

## 1. Veredicto Ejecutivo Frio (`Stage-1 19.35h`, `PROHIBIDO PROMOVER < 168h`)
- **Estatus Epistemico**: `0/8` pares causales pasan `t_crit=4.1806` (`M_cum=344`, `alpha=0.01`); `max|t_NW|`: Full `1.58`, Ex-Liq `1.58`, Ex-Liq-Emg `1.58` (`runtime_meets_168h_gate=False`).
- **Familia `M3`**: `NO_EDGE_NEGATIVE_DRAG: T01 -7.36 (t=-0.38), Manual -3.76 (t=-0.18); Ref dominates.`
- **Familia `M5`**: `NO_EDGE_CONFUSER_DOMINATED: Manual vs CycleV2 -2.08 (t=-0.22); T01 -47.50 (t=-1.58) confounded by VolCap/DD OFF.`
- **Familia `M4`**: `TAIL_EVENT_DRIVEN_UNDERPOWERED: M4M-M4F3 +233.86 (t=+1.56) -> Ex-Liq +17.17 (t=+0.23, H1/H2 same=False); M4M-M4Ref Ex-LiqEmg +12.63 (t=+0.16).`
- **Escala `Small ($300)`**: `LOWER_VARIANCE_NO_CYCLE_ALPHA: Small ($300) preserves MTM better in M3 (+1.00% Ref) and M4 Ex-LiqEmg (Ref beats Manual); no pair passes t_crit.`
- **Escala `Large ($3,000)`**: `HIGH_VARIANCE_TAKER_TAXED: Large ($3,000) amplifies taker burn on small targets (M4Manual fee/VL > 150%) while Ex-LiqEmg |t_NW| <= 0.22.`
- **Piso `0-open`**: `DOMINATING_ZERO_FEE_FLOOR_WITH_ZOMBIE_CAVEAT: 5bp 0-open sim locks $7.06 (M3), $3.85 (M5), $16.19 (M4) at $0 taker fee, stalling once zombies persist.`
- **Reconciliacion Patas Flush (`RC-01` vs `trades.jsonl`)**: `435` patas cerradas atomicamente = `307` rojas + `128` verdes en `RC-01` (`leg_cash < 0` al cierre) vs `301` rojas + `134` verdes en `trades.jsonl` (`net_e8 < 0` de vida completa); diferencia exacta = `6` patas cuyo exit cashflow fue negativo en el flush pero cuyo `net_e8` acumulado cerro `>= 0` por Maker TP parcial previo o funding positivo.

| Metrica Forense | Valor | Integridad / Recursos | Valor |
|---|---|---|---|
| `run_id` / `engine` | `v4_run_1798084901130496975` / `v4.3.1` | Certificacion `V4.3.1+4.3.1b` | `17/17 PASS` |
| `uptime_h` / `pulse_seq` | `19.35h` / `1,161` | `drift_e8` / `dup_keys` | `0` (`64/64`) / `0` |
| `events` / `trades` / `open` | `166,589,703` / `10,446` / `448` | `truncated_tail` / `corrupt_mid` | `0` / `0` |
| Ciclos (`Global = M3+M5+M4`) | `241` (`46+13+182`) | Max RSS (`engine` / `feeder`) | `10,976` / `70,156 KiB` |

### 1.1 Contrato Rust Exacto (`formula -> file:line`)
| Componente | Formula / Regla Exacta | Referencia Rust (`file:line`) |
|---|---|---|
| **CycleV2 Trigger & Theta Ramp** | `LOCKED_24H=24h; theta=min(3500, 1000+100*floor(h-24)) bps; G_min=floor(W_op/100); KEEP_30M baby red (age<30m & upnl>-250bp); L_mat*10000 <= G*theta` | `src/domain/cycle_flush_types.rs:8-12,189-263; src/domain/cycle_flush.rs:78-127; src/application/ablation_cycle_flush.rs:116-224` |
| **TargetMtmAll (V3/V4/Target01/Stepper)** | `w_base=max(W0,cycle_start_w_op); target=w_base+floor(w_base*target_bps/10000); e_realizable=wallet+uPnL_MTM(BBO-5.5bp ceil); fire if e_realizable>=target (atomic ALL close)` | `src/application/ablation_target_cycle.rs:130-217; src/domain/arms/target_cycle_variants.rs:10-20; src/domain/arms/target01_ref_variants.rs:10-16` |
| **NET_50_50 + Liq-Debt Carve-Out** | `net_gain=max(0,w_post-w_base); debt_paid=min(net_gain,liq_debt); vault_swept=min((net_gain-debt_paid)/2, max(0,w_post-W0)) if w_post>W0 else 0; E_MTM=OpW+VL+F1/5+uPnL` | `src/domain/cycle_flush_types.rs:285-311; src/application/ablation_target_cycle.rs:219-242; src/application/ablation_manual_state.rs:214-234; src/application/ablation_ledger_ops.rs:79-88` |
| **Manual Stepper & Fondo 1/5 Hard-Lock** | `Every 5th win (win_cnt%5==0, 0.80x retained in OpW / 0.20x to F1/5): dep=min(net,max(0,OpW)); 1-a-1 ManualPositionClose requires loss<=F1/5 (1:1 exact cover); SetManualTarget mounts TargetCycle preserving F1/5` | `src/application/ablation_ledger_ops.rs:29-66; src/application/ablation_manual_reserve.rs:11-49; src/application/ablation_manual_cmd.rs:180-209; src/application/ablation_operator_ctrl.rs:101-156` |
| **RC-01 Flush Ticket Accounting** | `FlushCloseAccum via close_flush_leg: reds_closed (leg_cash<0) vs green_count_at_flush (leg_cash>=0), actual_red_cost=sum(-leg_cash|red), taker_fee=sum(leg_gross-leg_cash), flush_gross=sum(leg_gross)` | `src/application/ablation_target_cycle.rs:22-69,250-282; src/application/ablation_manual_state.rs:206-272; src/application/ablation_cycle_flush.rs:195-282; src/domain/cycle_flush_types.rs:133-179` |
| **RC-02 1Hz Cycle Extrema** | `CycleExtremaState (64B) sampled 1Hz (ts_ns/1e9) + pre-close stamp (peak, peak_ts, min, min_ratio_post24h_bps); post-flush resets to min(0, op_post-w_base_new)` | `src/application/ablation_cycle_counters.rs:64-156,224-277; src/application/ablation_runner_step.rs:21-33; src/application/ablation_policy_ops.rs:95-115` |
| **Confuser Wiring (VolCap/DirDrift/L2A/Slot Short-Circuit)** | `try_entry_signal returns None BEFORE VolCap/DirDrift if positions.contains_key(sym); M4Ref/T01 have L2A=ON & VolCap/DD=OFF; M4F3 has VolCap=120/A2.4 & DD=OFF/L2A=OFF; M4V3/V4/M4M have VolCap=120/A2.4/DD=ON & L2A=OFF` | `src/application/ablation_policy_ops.rs:173-214; src/domain/arms/m2_steroids_core.rs:199-203; src/application/ablation_pruning.rs:46-65; src/domain/arms/manual_variant.rs:249-275` |

## 2. Certificacion Integral en Vivo de Telemetria `V4.3.1 + 4.3.1b` (`17/17 PASS`)
| Check | Contrato | Evidencia Exacta en Vivo | Gate |
|---|---|---|---|
| `DRIFT_ZERO` | Contabilidad `e8` & archivos | `drift=0` (`64/64`), `trades!=0`: `0`, `regime!=0`: `0`, `trunc_tail=0` | `PASS` |
| `BUG-01` | `open_trade_id` 1:1 (6 streams) | `bb60s=24/24`, `liq=12/12`, `open_snap=21,020/21,020` (`0` colisiones), `markout=10,446`, `bg01=2,511` (`100%`) | `PASS` |
| `BUG-02+BG-01B` | `exit_qwait` & BBO 60s | `exit_qwait>0`: `2,498/2,511` (`99.48%`, all TP `97.89%`); 4/4 BBO finitos `100.00%` | `PASS` |
| `BUG-03+BUG-04+RC-01` | Flush ticket & `w_base` | `red_cost>0`: `138/138` (`100%`); `r+g==open`: `241/241`; `taker_fee`/`flush_gross`/`w_base>0`: `100%` (`0` V2 `<24h`) | `PASS` |
| `BUG-06` | `dual_clock_gap_ns == 0` | `0/9,830` (`0.00%` vs `54.0%` baseline `V4.3-J`) | `PASS` |
| `BUG-07` | `queue_abort` `Tier100`-only | `95,611/95,611` (`100.00%`), `non_T100=0`, `zero_cancelled=0` | `PASS` |
| `BUG-08` | `BC-01` `slot_veto_signal` | `104,188` ev (`76,740` side + `27,448` slot); ledger `5,314,893`, `vetoes_caused=13,453,153` | `PASS` |
| `BUG-09` | `FlightRecorder` BBO/liq | `12/12` liqs (`100.0%`), `24` blackboxes totales, `fast_dd<500bp=0` | `PASS` |
| `BUG-10` | `stop10` vs `run_10_20` | `stop10_hit=1,227 == run1020_-a=1,227`, `stop10_after_+b=0` | `PASS` |
| `PA-01` | `post_abort_15s` (`[1T]`) | `7,159` ev en `3` brazos canonicos (`23` syms, `non_T100=0`), `23.04 MiB/168h` | `PASS` |
| `PA-02` | Contadores reject/stale | `100.0%` (`64/64`): `post_only=13,174`, `stale_cancel=129,614` | `PASS` |
| `BZ-01+BZ-02` | Zombie recovery & `>=8h` | `BZ-01`: `10,176/10,446` (`97.42%`); `BZ-02`: `43/43` (`100%`, `near_miss>0=30`) | `PASS` |
| `BV-07-OI` | Open Interest (`market_1m`) | `27,864/27,864` (`100.0%`) en `24/24` simbolos (`0` WS nuevos) | `PASS` |
| `BV-03B` | `4.3.1b` EntryMicroSnap 56B | `10,446/10,446` (`100.0%`) 5 campos finitos, `same_l5>0=100.0%` | `PASS` |
| `TID-02` | `4.3.1b` `prune` & `funding` | `prune=295/295` (`100%`), `funding=745/745` (`100%`), `0` colisiones/huerfanos | `PASS` |
| `LS-01` | `4.3.1b` `latest_state` +5 | `engine_version=v4.3.1`, `open_positions=448/448` (`100.0%`) | `PASS` |
| `RC-02` | `4.3.1b` Extrema 1Hz 64B | `241/241` flushes `min<=g<=peak` & `peak_ts>0`, `52/52` cycle arms, `12/12` Ref cero | `PASS` |

### 2.1 Huella en Disco por Categoria vs Baseline `V4.3-J` (`1,237.90 MiB/168h`)
| Categoria | Files | Rows | MiB | MiB/h | Proy 168h (MiB) | Proy 336h (MiB) | Share% |
|---|---:|---:|---:|---:|---:|---:|---:|
| `regime_1m.jsonl` | 16 | 18,576 | 66.41 | 3.432 | 576.54 | 1153.08 | 38.59% |
| `events.jsonl` | 16 | 241,570 | 57.76 | 2.985 | 501.44 | 1002.88 | 33.56% |
| `trades.jsonl` | 16 | 10,446 | 24.48 | 1.265 | 212.56 | 425.12 | 14.23% |
| `market_1m.jsonl` | 1 | 1,161 | 17.54 | 0.906 | 152.28 | 304.55 | 10.19% |
| `open_snap_15m.jsonl` | 16 | 1,232 | 5.49 | 0.284 | 47.66 | 95.32 | 3.19% |
| `latest_state.json` | 1 | 1 | 0.41 | 0.000 | 0.41 | 0.41 | 0.24% |
| **TOTAL** | **66** | - | **172.08** | **8.872** | **1490.88** | **2981.35** | **100.00%** |
- **Diagnostico Anti-Bloat**: Delta vs `V4.3-J` (`1237.90 MiB/168h`) = `+252.98 MiB/168h (+20.44%)`; proviene mayormente de mayor actividad/volatilidad de mercado (`104,188` `slot_veto_signal`, `95,611` `queue_abort`, `10,446` `trades`, `241,570` `events`) y NO de bloat directo de campos `4.3.1` (`PA-01` proyecta solo `23.04 MiB/168h` = `9.1%` del delta).

## 3. Anatomia Exacta de los `241` Ciclos (`RC-01` + `RC-02`)
### 3.1 Descomposicion `RC-01` por Brazo, Familia y `target_bps` (Taker-Fee Cliff)
| Grupo / Brazo | Cyc | c/d | 0-op / >=1-op | Reds / Grn | RedCost | TakerFee | VL | VL/Real% | Fee/NP% | Fee/VL% |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| `M3CycleV2` | 0 | 0.0 | `0/0` | `0/0` | $0.00 | $0.00 | $0.00 | 0.0% | - | - |
| `M3TargetV3` | 1 | 1.2 | `0/1` | `4/0` | $3.47 | $0.14 | $1.00 | 1.6% | 7.2% | 14.4% |
| `M3Target01` | 23 | 28.5 | `7/16` | `25/9` | $17.14 | $2.13 | $6.64 | 12.2% | 16.0% | 32.0% |
| `M3Manual` | 22 | 27.3 | `5/17` | `14/12` | $2.10 | $1.88 | $5.23 | 8.5% | 18.0% | 36.0% |
| `M5HeavyCycleV2` | 0 | 0.0 | `0/0` | `0/0` | $0.00 | $0.00 | $0.00 | 0.0% | - | - |
| `M5HeavyTargetV3` | 0 | 0.0 | `0/0` | `0/0` | $0.00 | $0.00 | $0.00 | 0.0% | - | - |
| `M5HeavyTarget01` | 4 | 5.0 | `0/4` | `5/4` | $1.05 | $0.89 | $1.22 | 1.6% | 36.6% | 73.1% |
| `M5Manual` | 9 | 11.2 | `3/6` | `10/3` | $20.06 | $1.63 | $1.73 | 2.2% | 47.0% | 94.0% |
| `M4FortressV3` | 0 | 0.0 | `0/0` | `0/0` | $0.00 | $0.00 | $0.00 | - | - | - |
| `M4TargetV3` | 3 | 3.7 | `1/2` | `1/1` | $0.02 | $0.07 | $6.55 | - | 0.6% | 1.1% |
| `M4TargetV4` | 1 | 1.2 | `0/1` | `0/1` | $0.00 | $0.05 | $5.00 | - | 0.6% | 1.1% |
| `M4Target01` | 68 | 84.3 | `4/64` | `96/38` | $122.49 | $16.82 | $25.72 | 47.8% | 32.7% | 65.4% |
| `M4Manual` | 110 | 136.4 | `10/100` | `152/60` | $86.98 | $18.47 | $12.80 | 11.1% | 72.2% | 144.4% |
| **Fam `M3`** | **46** | **57.1** | `12/34` | `43/21` | **$22.71** | **$4.15** | **$12.87** | 5.3% | 16.1% | 32.3% |
| **Fam `M5`** | **13** | **16.1** | `3/10` | `15/7` | **$21.10** | **$2.52** | **$2.95** | 0.9% | 42.7% | 85.4% |
| **Fam `M4`** | **182** | **225.7** | `15/167` | `249/100` | **$209.49** | **$35.42** | **$50.07** | - | 35.4% | 70.7% |
| **GLOBAL (`29/52` fl)** | **241** | **298.9** | `30/211` | `307/128` | **$253.30** | **$42.09** | **$65.89** | 14.0% | 31.9% | 63.9% |

| `target_bps` | Cyc | c/d | 0-op / >=1-op | Reds / Grn | RedCost | TakerFee | NetPost | VL | Fee/NP% | Fee/VL% |
|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| `2` | 66 | 81.9 | `7/59` | `81/43` | $75.05 | $16.69 | $22.05 | $11.02 | **75.7%** | **151.4%** |
| `4` | 2 | 2.5 | `0/2` | `6/1` | $19.20 | $0.97 | $0.88 | $0.44 | **110.2%** | **220.4%** |
| `5` | 58 | 71.9 | `6/52` | `76/27` | $13.02 | $3.97 | $14.79 | $7.40 | **26.8%** | **53.6%** |
| `6` | 4 | 5.0 | `2/2` | `2/0` | $0.03 | $0.05 | $0.42 | $0.21 | **13.0%** | **26.0%** |
| `7` | 49 | 60.8 | `5/44` | `73/31` | $129.42 | $18.27 | $59.98 | $29.99 | **30.5%** | **60.9%** |
| `8` | 11 | 13.6 | `3/8` | `11/4` | $1.83 | $0.30 | $1.38 | $0.69 | **21.9%** | **43.8%** |
| `10` | 46 | 57.1 | `6/40` | `53/20` | $11.26 | $1.57 | $7.18 | $3.59 | **21.8%** | **43.6%** |
| `100` | 5 | 6.2 | `1/4` | `5/2` | $3.50 | $0.27 | $25.11 | $12.55 | **1.1%** | **2.2%** |

### 3.2 `Fondo 1/5` Asistido, `SetManualTarget` Stepper (4 Olas) y `RC-02` Pain/Gain + Stuck Near-Miss
- **`Fondo 1/5` (`3` brazos Manual)**: F1/5 `$73.33` (`28.87%` de `$254.03` realizado) vs VL `$19.76` (**`3.71x`**); protegido total `$93.09` (`36.65%`); `ManualPositionClose=0`, `ManualCycleFlush=0`, `reimbursed=$0.00`. `M3Manual` F1/5 `$12.48` vs VL `$5.23` (`28.8%` prot), `M5Manual` F1/5 `$22.82` vs VL `$1.73` (`31.7%` prot), `M4Manual` F1/5 `$38.03` vs VL `$12.80` (`44.2%` prot).
- **Cronologia `SetManualTarget` (`40` acks en `4` olas)**: O1 `+17.4..19.3m` (25 acks: `M3Manual:T100=7/T200=7/T1000=5/T2000=5; M4Manual:T100=5/T200=5/T1000=2/T2000=2; M5Manual:T100=6/T200=6/T1000=5/T2000=5`) | O2 `+104.2..104.3m` (2 acks: `M3Manual:T100=8/T200=8`) | O3 `+738.4..739.0m` (6 acks: `M3Manual:T1000=4/T2000=4; M5Manual:T100=5/T200=5/T1000=4/T2000=4`) | O4 `+1152.6..1153.4m` (7 acks: `M3Manual:T100=5/T200=5/T1000=2/T2000=2; M5Manual:T1000=3/T2000=3`).
- **`RC-02` Pain/Gain (`241` ciclos cerrados)**: `|min|/gain` med **`2.38x`**, p90 **`18.83x`**, mean `7.19x`, max **`149.89x`** (peor `min_realizable=-$43.18`); overshoot pico med `0.30 bp`, max `4.28 bp`.

| Portfolio Stuck (`Cyc=0`) | Target | Peak (bp / $) | Short (bp / $) | Peak t+h | Min Realiz ($) | Diagnostico `RC-02` |
|---|---:|---|---:|---:|---:|---|
| `M3CycleV2:Tier200` | `100bp` | `126.68bp` / `$2.53` | `-26.68bp` / `-$0.53` | `19.25h` | `-$3.60` | Breach >100bp bloqueado `LOCKED_24H` |
| `M3TargetV3:Tier100` | `100bp` | `87.05bp` / `$0.87` | `+12.95bp` / `+$0.13` | `19.25h` | `-$2.00` | Bajo umbral `100 bp` |
| `M5HeavyTargetV3:Tier1000` | `100bp` | `80.04bp` / `$8.00` | `+19.96bp` / `+$2.00` | `14.31h` | `-$28.50` | Bajo umbral `100 bp` |
| `M4FortressV3:Tier100` | `100bp` | `137.31bp` / `$1.37` | `-37.31bp` / `-$0.37` | `4.16h` | `-$7.75` | Breach >100bp bloqueado `LOCKED_24H` |
| `M4FortressV3:Tier200` | `100bp` | `128.68bp` / `$2.57` | `-28.68bp` / `-$0.57` | `4.16h` | `-$16.37` | Breach >100bp bloqueado `LOCKED_24H` |
| `M4FortressV3:Tier1000` | `100bp` | `113.48bp` / `$11.35` | `-13.48bp` / `-$1.35` | `4.16h` | `-$82.48` | Breach >100bp bloqueado `LOCKED_24H` |
| `M4FortressV3:Tier2000` | `100bp` | `96.22bp` / `$19.24` | `+3.78bp` / `+$0.76` | `4.16h` | `-$162.29` | Near-miss extremo `<4 bp` antes de STRK |
| `M4TargetV3:Tier2000` | `100bp` | `96.22bp` / `$19.24` | `+3.78bp` / `+$0.76` | `4.16h` | `-$163.79` | Near-miss extremo `<4 bp` antes de STRK |
| `M4TargetV4:Tier100` | `300bp` | `137.31bp` / `$1.37` | `+162.69bp` / `+$1.63` | `4.16h` | `-$7.83` | Techo `300 bp` inalcanzable en 19h |
| `M4TargetV4:Tier200` | `300bp` | `128.68bp` / `$2.57` | `+171.32bp` / `+$3.43` | `4.16h` | `-$16.52` | Techo `300 bp` inalcanzable en 19h |
| `M4TargetV4:Tier2000` | `100bp` | `96.22bp` / `$19.24` | `+3.78bp` / `+$0.76` | `4.16h` | `-$163.79` | Near-miss extremo `<4 bp` antes de STRK |
- **Resumen Stuck (`23/52` con `Cyc=0`)**: `4` portafolios `CycleV2/FortressV3` superaron `+100 bp` bloqueados por `<24h`; `9` de `TargetV3/V4 100bp` y `2` de `300bp` quedaron sin cerrar (`closest=M4TargetV3:Tier2000` a `3.78 bp`).

## 4. Autopsia de las `12` Liquidaciones `M4` (`n_eff = 1`) y Deconfounding Causal Exacto
- **Evento Unico (`n_eff=1`, `n_raw=12`)**: `STRKUSDT Short` en `M4FortressV3 / M4TargetV3 / M4TargetV4` x 4 tiers (`entry +242.53m` a `$0.05534`, `open_slots_before=0` en los 24 portafolios M4 -> `liq +744.40m` a `$0.06613`, hold `501.87m`, MAE `1949.77 bp`, MFE `4.52 bp`, perdida **`-$650.84`**).
- **Sensores `V4.3.1/4.3.1b`**: `BV-03B` (`sigma_15m=64.20bp`, `tfi_10s=-0.620`, `er_5m=0.133`, `btc_u=+1.13bp`, `same_l5=$8020`); `BV-07-OI` (`502` bars, `dOI=+1.51%`, `pre15m=+0.36%`, `max_sigma=120.58bp`, `max_spr=43.21bp`, `min_l5=$86.84`); `BZ-01` (`>200bp=-195bp`, `>500bp=-269bp`; t `200/500/945/1500bp`=`1262/1615/13591/24174s`).
- **`flight_blackbox_60s` (`24/24` 1:1, 1 Hz)**: `near_liq_10pct` (`+469.06m`, `-949.58bp`, `spr 8.25bp`, `sigma 137.94bp`, `rho 0.964`): L1 bid `$1514.95->min $0.59`, ask `$1078.97->min $2.64`, ask L5 `$215.34`. `isolated_liq` (`+744.40m`, `-1949.77bp`, `rho 0.931`): L1 bid `$114.75->min $2.38`, ask `$364.87->min $4.43`, L5 min `$2214.95`.

### 4.1 Deconfounding Causal en Dos Olas (Wave 1 `+242.53m` vs Wave 2 `+616.30m`)
| Brazo `M4` | Wave 1 (`242.53m`) | Wave 2 (`616.30m`) | STRK Long / Short | `VolCap` / `DirDrift` (4T) |
|---|---|---|---:|---|
| `M4FortressV3` | Hold -> 4 Liqs (`-$216.69`) | Ocupado (hold hasta `744.40m`) | `+$6.18` / `-$207.89` | `0` / `0` |
| `M4TargetV3` | Hold -> 4 Liqs (`-$217.12`) | Ocupado (hold hasta `744.40m`) | `+$6.18` / `-$211.14` | `0` / `1,130` |
| `M4TargetV4` | Hold -> 4 Liqs (`-$217.02`) | Ocupado (hold hasta `744.40m`) | `+$6.18` / `-$211.04` | `0` / `1,130` |
| `M4Ref` | `L2A` 4T (`+469.1m`, `-$103.79`) | T100/200 `short_cap` (`4/5`); T1000/2000 `L2A` (`-$65.40`) | `+$18.14` / `-$160.03` | `0` / `0` |
| `M4Target01` | **Escape Flush** 4T (`+248.6..249.4m`, `-$1.33`) | T100/200/1000 **`L2A`** (`-$40.96`); T2000 Flush (`-$4.85`) | `+$39.59` / `-$22.02` | `0` / `0` |
| `M4Manual` | **Escape Flush** 4T (`+248.4..249.4m`, `-$0.68`) | **Bloqueado `DirDrift/VolCap`** (confuser, 0 Short W2) | `+$53.66` / `+$9.97` | `545` / `9,819..10,583` |
- **Prueba Matematica Short-Circuit (`try_entry_signal`)**: `positions.contains_key(sym)` retorna `None` ANTES de evaluar `VolCap`/`DirDrift`. Por ello `M4F3` (`DD=OFF`) registro `0/0` y `M4V3/V4` (`DD=ON`) registraron `VolCap=0 / DirDrift=1,130` (solo en `[787.10..796.43m]`, tras reentrada post-cooldown 30m en `+774.43m`), mientras `M4Manual` (flat tras flush `249.4m`) registro `VolCap=545` (`2` ev en `469.05/469.46m`) y `DirDrift=9,819..10,583` (`141` vetos dedup STRK Short = `116` pre-liq short-circuiteados en brazos liq + `17` en cooldown 30m + **`8` post-cooldown 1-a-1 con `M4V3/V4`**; mas `11` `ENAUSDT`), cosechando **`+$53.66`** en Long TPs de STRK.

### 4.2 Seguro vs Edge (`Full` -> `Ex-STRK-All`) y Desbloqueo de Slots (`BC-01`)
| Brazo `M4` | Full (`4T`) | Ex-Liq | Ex-Liq-Emg | **`Ex-STRK-All`** | `slot_cap` vs Ref | Extra TP vs F3 | Flush Net | **Net Unblock (TP+Fl)** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `M4FortressV3` | -$189.70 | +$27.00 | +$27.00 | **+$40.78** | `+0.7%` | +$0.00 | +$0.00 | **+$0.00** |
| `M4TargetV3` | -$193.17 | +$23.95 | +$23.95 | **+$40.62** | `+0.3%` | -$3.14 | +$0.33 | **-$2.81** |
| `M4TargetV4` | -$192.98 | +$24.04 | +$24.04 | **+$40.70** | `+0.3%` | -$3.14 | +$0.36 | **-$2.78** |
| `M4Ref` | -$137.66 | -$137.66 | +$31.53 | **+$32.62** | `+0.0%` | +$4.98 | +$0.00 | **+$4.98** |
| `M4Target01` | +$2.22 | +$2.22 | +$43.19 | **+$0.49** | `-12.3%` | +$84.04 | -$116.35 | **-$32.30** |
| `M4Manual` | +$44.16 | +$44.16 | +$44.16 | **+$3.55** | `-32.2%` | +$68.42 | -$77.47 | **-$9.05** |
- **Veredicto Seguro vs Edge**: Excluyendo `STRKUSDT` (`n_eff=1`), `M4FortressV3` (**`+$40.78`**) y `M4Ref` (`+$32.62`) superan ampliamente a `M4Manual` (`+$3.55`) y `M4Target01` (`+$0.49`). Los TPs extra por desbloqueo de slots (`BC-01`) NO cubren el costo de realizacion del flush vs `CycleV2/F3`: `M4M -$9.05`, `M4T1 -$32.30`, `M3T1 -$11.78`, `M3M -$4.19`, `M5M -$16.80`, `M5T1 -$23.71`.

## 5. Contrafactual Forward (`market_1m`) + Estres de Liquidez `L5` (`E0/E1/E2`, `H43-09`)
### 5.1 Contrafactual Forward `EOF` (`435` patas, `missing_bars=0`, `DeltaEV = Actual - LetRun`)
| Universo | Pata | n | Actual ($ / bp) | TP+12bp% | Hit L2A(-945)% | Hit Liq(-1945)% | DeltaEV no-L2A ($ / bp) | DeltaEV w/L2A ($ / bp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `All` | `All` | 435 | `-$230.79` / `-25.27` | 84.4% | 2.3% | 2.1% | `+$373.29` / `+40.87` | `+$124.52` / `+13.63` |
| `All` | `Red` | 301 | `-$259.85` / `-53.50` | 78.4% | 3.0% | 2.7% | `+$318.36` / `+65.55` | `+$102.47` / `+21.10` |
| `All` | `Green` | 134 | `+$29.06` / `+6.79` | 97.8% | 0.8% | 0.8% | `+$54.93` / `+12.84` | `+$22.05` / `+5.15` |
| `Ex-STRKUSDT` | `All` | 379 | `-$216.79` / `-28.38` | 85.2% | 0.0% | 0.0% | `-$136.43` / `-17.86` | `-$136.43` / `-17.86` |
| `Ex-STRKUSDT` | `Red` | 269 | `-$240.02` / `-55.06` | 79.9% | 0.0% | 0.0% | `-$132.30` / `-30.35` | `-$132.30` / `-30.35` |
| `Ex-STRKUSDT` | `Green` | 110 | `+$23.23` / `+7.08` | 98.2% | 0.0% | 0.0% | `-$4.12` / `-1.26` | `-$4.12` / `-1.26` |
| `STRKUSDT-only` | `All` | 56 | `-$14.00` / `-9.36` | 78.6% | 17.9% | 16.1% | `+$509.72` / `+340.74` | `+$260.95` / `+174.44` |
| `STRKUSDT-only` | `Red` | 32 | `-$19.83` / `-39.87` | 65.6% | 28.1% | 25.0% | `+$450.67` / `+906.00` | `+$234.78` / `+471.98` |
| `STRKUSDT-only` | `Green` | 24 | `+$5.83` / `+5.84` | 95.8% | 4.2% | 4.2% | `+$59.05` / `+59.14` | `+$26.17` / `+26.21` |
- **Hallazgo Contrafactual**: Fuera de `STRKUSDT` (`n=379`), **`0.0%` tocaron `-945/-1945 bp`**, **`79.9%` de las rojas revirtieron a `+12 bp` TP**, **`98.2%` de las verdes completaron TP**, y el flush forzado destruyo **`-$136.43` (`-17.86 bp`)**.

### 5.2 Utilizacion `L5` por Tier (`H43-09`), Degradacion `E0/E1/E2` y `target_bps` Minimo Viable
| Tier | Fl(>=1) | Legs | Med L5% | p90 L5% | Max L5% | Fl >20% | Fl >100% | Slip E1/E2 (bp) | BE E2 (bp) | Fail E2 | MinViable E2 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| `Tier100` | 48 | 98 | 0.6% | 28.0% | 63.10% | 25.0% | **0.0%** | `1.28/2.60` | 1.59 | `none` | `2bp` |
| `Tier200` | 45 | 85 | 1.9% | 33.3% | 126.18% | 37.8% | **2.2%** | `1.32/2.74` | 1.51 | `none` | `2bp` |
| `Tier1000` | 62 | 129 | 7.0% | 259.3% | 508.65% | 61.3% | **41.9%** | `2.33/5.21` | 2.93 | `2` | `3bp` |
| `Tier2000` | 56 | 123 | 15.6% | 261.1% | 1017.65% | 69.6% | **53.6%** | `2.88/7.06` | 4.14 | `2,3` | `5bp` |
| `ALL` | 211 | 435 | 3.4% | 143.4% | 1017.65% | 50.2% | **27.0%** | `2.05/4.66` | - | `-` | - |
- **Cuellos `L5` & Monotonicidad**: Peores simbolos: `ALGOUSDT` (`35` >100%, max `1017.65%`, med L5 `$99`), `ENAUSDT` (`22` >100%, max `824.24%`, med L5 `$382`), `EDENUSDT` (`3` >100%, max `286.48%`, med L5 `$751`), `PENDLEUSDT` (`1` >100%, max `235.81%`, med L5 `$279`). Nocional barrido implicito `$76526.71` (`83.8%` de `$91346.17`). Monotonicidad `E0>=E1>=E2`: `True` (`0` violaciones). En `E2`, `Tier1000` falla `{2} bp` y **`Tier2000` falla `{2, 3} bp` (minimo viable `5 bp`)**.

| Brazo:Tier (Estres `E0->E1->E2`) | Cyc | `E_MTM-W0` E0 | E1 | **E2** | Costo E1/E2 | VL `E0->E2` | Neg Cyc E2 |
|---|---:|---:|---:|---:|---|---|---:|
| `M4Manual:Tier2000` | 26 | +$19.57 | +$10.35 | **-$2.44** | `$9.22/$22.01` | `$6.01->$2.10` | 13 |
| `M4Manual:Tier1000` | 40 | +$19.41 | +$14.12 | **+$7.27** | `$5.28/$12.14` | `$5.02->$1.78` | 17 |
| `M4Manual:Tier200` | 21 | +$3.64 | +$3.27 | **+$2.86** | `$0.37/$0.78` | `$1.15->$0.80` | 1 |
| `M4Target01:Tier2000` | 25 | +$34.33 | +$25.77 | **+$12.48** | `$8.56/$21.85` | `$18.85->$11.11` | 3 |
| `M4Target01:Tier1000` | 12 | -$28.39 | -$30.26 | **-$32.48** | `$1.87/$4.08` | `$4.43->$2.51` | 1 |
| `M3Target01:Tier2000` | 5 | -$11.47 | -$12.07 | **-$12.67** | `$0.60/$1.20` | `$3.82->$3.22` | 0 |
| `M3Manual:Tier2000` | 5 | -$7.80 | -$8.04 | **-$8.28** | `$0.24/$0.49` | `$2.92->$2.68` | 0 |
| `M5Manual:Tier1000` | 4 | -$0.36 | -$0.68 | **-$1.01** | `$0.32/$0.65` | `$1.01->$0.69` | 0 |

## 6. Frontera de Pareto `2..300 bps`, Inferencia `t_NW` / `H1 vs H2` / `Ex-Liq`, Potencia y Examen Ciego `>= 168h / 336h`
### 6.1 Inferencia Causal (`8` Pares, `M_cum=344`, `t_crit=4.1806`, `N_boot=1000`, `block=60m`, `lag=6`)
| Par Causal (`A - B`) | Full (`t_NW`) | Ex-Liq (`t_NW`) | Ex-LiqEmg (`t_NW`) | Boot CI95 (Ex-Liq) | `H1 / H2` (Ex-Liq) | `h_req` (ExL/ExLE) | MDE `19h/168h/336h` ($) |
|---|---|---|---|---|---|---|---:|
| `M3T1-M3Ref` | `-$7.36` (`-0.38`) | `-$7.36` (`-0.38`) | `-$7.36` (`-0.38`) | `[-57.0,+34.8]` | `+1.3/-8.6` | `3293h/3293h` | `96/283/400` |
| `M3M-M3Ref` | `-$3.76` (`-0.18`) | `-$3.76` (`-0.18`) | `-$3.76` (`-0.18`) | `[-43.8,+34.2]` | `-2.8/-1.0` | `14.7kh/14.7kh` | `104/306/432` |
| `M5T1-M5V2` | `-$47.50` (`-1.58`) | `-$47.50` (`-1.58`) | `-$47.50` (`-1.58`) | `[-116.2,+14.3]` | `-3.6/-43.9` | `195h/195h` | `151/445/629` |
| `M5M-M5V2` | `-$2.08` (`-0.22`) | `-$2.08` (`-0.22`) | `-$2.08` (`-0.22`) | `[-18.3,+15.0]` | `-2.8/+0.7` | `9775h/9775h` | `47/138/195` |
| `M4T1-M4Ref` | `+$139.88` (`+1.10`) | `+$139.88` (`+1.10`) | `+$11.65` (`+0.14`) | `[-71.0,+361.5]` | `+115.6/+24.3` | `400h/25.1kh` | `636/1874/2650` |
| `M4T1-M4V3` | `+$195.40` (`+1.39`) | `-$21.73` (`-0.21`) | `+$19.23` (`+0.21`) | `[-187.7,+142.4]` | `+20.6/-42.3` | `10.8kh/11.5kh` | `513/1510/2136` |
| `M4M-M4F3` | `+$233.86` (`+1.56`) | `+$17.17` (`+0.23`) | `+$17.17` (`+0.23`) | `[-132.9,+162.8]` | `-7.9/+25.1` | `9249h/9249h` | `375/1106/1564` |
| `M4M-M4Ref` | `+$181.82` (`+1.35`) | `+$181.82` (`+1.35`) | `+$12.63` (`+0.16`) | `[-48.6,+399.2]` | `+87.3/+94.5` | `269h/20.1kh` | `678/1997/2824` |

### 6.2 Frontera de Pareto (`Family x Scale`, `2..300 bps`) y Simulacion Piso Puro `0-open` (`$0` Fee)
| Fam:Escala | Brazos en Frontera Pareto `(eMTM, VL)` | Mejor `Ex-LiqEmg` | `Fee/VL%` Ciclo Chico |
|---|---|---|---|
| `M3:Small` | `M3Target01`(10bp: `+$2.02`, VL `$1.00`), `M3TargetV3`(100bp: `+$2.68`, VL `$1.00`), `M3Ref`(Ref: `+$3.01`, VL `$0.00`) | `M3Ref` (`+$3.01`) | `M3Manual` `43.8%`, `M3Target01` `49.2%` |
| `M3:Large` | `M3Manual`(2bp: `-$8.28`, VL `$4.54`), `M3Target01`(7bp: `-$11.69`, VL `$5.64`), `M3Ref`(Ref: `-$5.33`, VL `$0.00`) | `M3Ref` (`-$5.33`) | `M3Manual` `34.9%`, `M3Target01` `29.0%` |
| `M5:Small` | `M5Manual`(5bp: `-$5.06`, VL `$0.21`), `M5HeavyTargetV3`(100bp: `-$4.88`, VL `$0.00`), `M5HeavyCycleV2`(CycleV2: `-$4.88`, VL `$0.00`) | `M5HeavyTargetV3` (`-$4.88`) | `M5Manual` `26.0%`, `M5HeavyTarget01` `70.7%` |
| `M5:Large` | `M5Manual`(3bp: `-$8.66`, VL `$1.52`), `M5HeavyTargetV3`(100bp: `-$6.77`, VL `$0.00`), `M5HeavyCycleV2`(CycleV2: `-$6.77`, VL `$0.00`) | `M5HeavyTargetV3` (`-$6.77`) | `M5Manual` `103.3%`, `M5HeavyTarget01` `73.5%` |
| `M4:Small` | `M4Manual`(5bp: `+$5.19`, VL `$1.77`), `M4Target01`(10bp: `-$3.71`, VL `$2.44`) | `M4Ref` (`+$7.99`) | `M4Manual` `100.4%`, `M4Target01` `39.7%` |
| `M4:Large` | `M4Manual`(2bp: `+$38.98`, VL `$11.02`), `M4Target01`(7bp: `+$5.94`, VL `$23.28`) | `M4Manual` (`+$38.98`) | `M4Manual` `151.4%`, `M4Target01` `68.1%` |
- **Piso Puro `0-open` (`$0` Taker Fee)**: Empirico `0-open` (`30` fl, `12.4%`) bloqueo `$7.23` VL con `$0.00` fee vs `>=1-open` (`211` fl, `$58.66` VL pagando `$42.09` fee = `71.8%` de VL, VL neto `$16.57`). Simulacion pura `0-open` (`$0` fee/red): `M3Ref` 5bp=`$7.06` (26c) / 10bp=`$6.26` (14c), flat=`69`, stall>`8.36h`; `M5HeavyCycleV2` 5bp=`$3.85` (7c) / 10bp=`$3.85` (4c), flat=`14`, stall>`2.85h`; `M4FortressV3` 5bp=`$16.19` (18c) / 10bp=`$15.86` (11c), flat=`32`, stall>`4.00h` — bloquea mas VL libre de friccion hasta que un zombi impide volver a `0` abiertas.

### 6.3 Comandos CLI Verbatim Examen Ciego (`>= 168h / 336h`) y Gates Duros de Promocion
```bash
# Gate Stage-2 Blind OOS >= 168h
python -B scripts/research/lab_v44_cycles_runner.py \
  --vault-dir data_local/audit_v431_cycles_168h/vault_v4_168h \
  --out-json data_local/audit_v431_cycles_168h/lab_v44_cycles_168h_results.json \
  --out-md DOCS/LAB_V44_R2_SMALL_CYCLES_168H_BLIND_REPORT.md \
  --stage-label STAGE2_BLIND_OOS_168H

# Gate Stage-3 Blind OOS >= 336h (recomendado para MDE M4 y n_eff multi-evento)
python -B scripts/research/lab_v44_cycles_runner.py \
  --vault-dir data_local/audit_v431_cycles_336h/vault_v4_168h \
  --out-json data_local/audit_v431_cycles_336h/lab_v44_cycles_336h_results.json \
  --out-md DOCS/LAB_V44_R2_SMALL_CYCLES_336H_BLIND_REPORT.md \
  --stage-label STAGE3_BLIND_OOS_336H
```
- **Gates Duros Pre-Registrados (`0` re-tuning)**: (1) `uptime_h >= 168.0h` (recomendado `336.0h`), `drift_e8 == 0`, `truncated_tail == 0`, `17/17` telemetria `PASS`; (2) `zero_confuser_parity` (identico `VolCap`/`DirDrift`/`L2A` entre brazo A y control B); (3) `t_NW >= 4.1806` (`M_cum=344`, `alpha=0.01`) en `Ex-Liq` y `Ex-Liq-Emg` con `Boot CI95 > 0`, `H1/H2` mismo signo y estabilidad `Ex-STRK`/LOSO; (4) `taker_fee / VL <= 25%` y borde positivo bajo estres `E2` `L5` (`min_viable >= 5 bp` en `Tier2000`).
