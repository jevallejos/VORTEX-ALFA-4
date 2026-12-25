# VORTEX-ALFA-4.4 — Auditoria Forense Maestra 360° (`42.48h`: R1+R2+R3+R4+R5)

> **Stage**: `STAGE1_EXPLORATORY_42H` | **Gate**: `PROHIBIDO PROMOVER A PRODUCCION < 168h` | **CANONICAL_SHA256**: `f55f836abe1bb47b` (`f55f836abe1bb47bb2c19838ffe8f582d133b804ade559b82978d21f0b33b612`) | **Schema**: `lab_v44_master42h_v1` | **run_id**: `v4_run_1798084901130496975` | **uptime_h**: `42.48h` | **pulse_seq**: `2,549` | **drift_e8**: `0` (`64/64`) | **truncated_tail**: `0` | **Cert**: `17/17 PASS`

## 1. Veredicto Frio 360° y Evolucion `19.35h -> 42.48h` (y `R1 17.05h -> 42.48h`)
- **Estatus Global**: `0/17` pares alcanzan `t_crit=4.1806` (`max|t_NW6|=1.9402` en `M3T1-M3Ref`, `max|t_auto|=1.8867`). Faltan `125.52h` para Gate ciego `168h` (`293.52h` para `336h`).

### 1.1 Matriz de Decision Fria `V4.4` (`R1..R5`)
| Linea | Estado | Evidencia Cuantitativa Exacta | Gate Ciego `>=168h/336h` |
|---|---|---|---|
| `R1_WIN_CEILINGS` | `SCAR_LOCK_FALSIFIED` | N_dedup=838; run_10_20=-3.78bp (t=-7.05), tp_p8=-3.01bp (t=-6.80), cond_pass=0/6, L5_T2000>20%=26.5% [FALSADO_CONFIRMA_F07]. | Scar-lock F07: reopen only if blind >=168h E1>0, t_NW>=4.1806, >=1 conditional rule passes Holm+placebo+LOSO. |
| `R2_CYCLES_V2_V3_STEPPER` | `UNDERPOWERED_INCONCLUSIVE` | flushes=286 (CycleV2=3, spared=NET_HELPFUL), T0_clean=19.5h, V3_tp_rebound=61.9%; max|t_NW6|=1.94 (M3T1-M3Ref -57.51$), M4M-M4F3=+187.88$ (ex-STRK -82.65$). | Blind >=168h (rec 336h): ex-liq & ex-STRK t_NW(lag=6)>=4.1806, boot95!=0, H1/H2 same sign, LOSO all same sign, taker_fee/VL<=25%, drift=0. |
| `R3_UNIVERSES_STRK_L2A` | `ALIVE_EXPLORATORY_WAIT_168H` | M5Ref-M3Ref=-1.34$ (t6=-0.02), M4Ref-M3Ref=-221.33$ -> ex-STRK=+31.39$ (M4Ref STRK=-252.72$, M4Ref_Sm-Lg=+8.84pp); PruneEmg=27, Liqs=12. | Blind >=168h: Cross-Universe delta holds ex-STRK & 23/23 LOSO with t_NW>=4.1806; L2A net saved > false-positive cost. |
| `R4_PA01_QUEUE_ABORTS` | `SCAR_LOCK_FALSIFIED` | PA-01=11496 (would_fill=5480, mean_mo15=-1.88bp, E1=-5.88bp, relax=0/12); queue_abort=153784 (nonT100=0, zeroCxl=0, BC01_z>=8h=59.7%). | Blind >=168h: PA-01 would-fill counterfactual beats VIP0+spread by >=+2bp net across H1/H2 & LOSO; BUG-07 stays 100% Tier100. |
| `R5_ZOMBIES_BZ02_F15` | `SCAR_LOCK_FALSIFIED` | closed>=8h=439 (BZ-02=439/439, rescued=0, cand=0), open_zombies>=8h=142, Fondo1/5_live=$98.36, R5_gates=0/3. | Blind >=168h/336h: BZ-02 >=8h rule beats hold-to-TP net of taker+funding over >=100 closed zombies, H1/H2 & LOSO; Fondo 1/5 never drains VL. |

### 1.2 Evolucion Cuantitativa (`17.05h / 19.35h -> 42.48h`)
| Dimension | Baseline (`17.05h` R1 / `19.35h` R2) | Actual (`42.48h`) | Delta / Lectura Fria |
|---|---|---|---|
| Pulses / Uptime R2 | `1,161` / `19.35h` | `2,549` / `42.48h` | `+1,388` pulses (`+23.13h`) |
| Ciclos Globales / `CycleV2` | `241` / `0` | `286` / `3` (`M3:2, M5:1, M4:0`) | `+45` ciclos; `CycleV2` desbloqueado `>24h` |
| `R2` `max|t_NW|` Full / Ex-Liq | `1.5802` / `1.5802` | `1.8867` / `1.8867` | `+0.3065` (sigue `< 4.1806`) |
| `R1` `BG-01` raw / dedup | `1,476` / `238` | `3,584` / `838` | `+600` fisicos (`3.52x` muestra) |
| `R1` `run_10_20` / `tp_p8` E1 | `-3.26bp` (`t=-3.89`) / `-3.79bp` | `-3.78bp` (`t=-7.05`) / `-3.01bp` (`t=-6.80`) | Refuerza `FALSADO_CONFIRMA_F07` (`0/6` cond) |
| Cert Telemetria (`17` checks) | R2 frozen `17/17` | R2 frozen `14/17` vs Master **`17/17 PASS`** | `mod_a` corrige 3 falsos negativos del script congelado 19h |
- **Nota `14/17` R2 congelado vs `17/17 PASS` Master**: El script congelado 19h (calibrado `<24h`, `0` `CycleV2` y `0` sweeps Option A+) asumia (1) `reds+greens==open` sin `babies_spared` de `CycleFlushV2` (`KEEP_30M`), (2) `RC-02` sin la banda post-24h (`min <= realizable_equity - w_base <= peak`), y (3) `vault_locked_e8` presente en `latest_state.json` en `Ref` (omitido en `4` portafolios `Ref` tras `6` `vault_sweep`s Option A+). `mod_a` certifica **`17/17 PASS`** y **`64/64`** contabilidad `e8` exacta (`drift=0`).
- **Deriva 4-tier `19.35h -> 42.48h`**: `M3Ref` `+$46.54` (`+0c`), `M3CycleV2` `+$40.14` (`+2c`), `M5HeavyRef` `+$97.10` (`+0c`), `M5Manual` `+$43.39` (`+4c`), `M4Ref` `-$39.45` (`+0c`), `M4FortressV3` `-$12.32` (`+0c`), `M4Manual` `-$58.29` (`+0c`).

## 2. Salud `17/17`, Pendiente RSS (`eng`/`feed`), Disco e Higiene `T0`
- **Certificacion `17/17 PASS` (`drift_e8=0`, `64/64` exactos)**: `BUG-01` `100%` (`0` colisiones: `open_snap=52,186`, `markout=14,916`, `bg01=3,584`, `bb60s=45`, `liq=12`); `TID-02` `100%` (`funding=2,104`, `prune=886`); `LS-01` **`543`** abiertas (`5/5`); `BZ-02` `439/439`; `6` sweeps Option A+ `Ref`; `truncated_tail=0`, `corrupt_mid=0`, `dup_keys=0`.

### 2.1 Regresion OLS RSS (`n=2,745`, `RECONNECT=27`, `HEALTH=2,548`, `RSS_15M=169`)
| Proceso | Start->End (Max KiB) | Full (KiB/h, R^2) | H1 / H2 / Q4 (KiB/h) | H2/H1 | Proy 168h / 336h (H2 / Full MiB) | Diagnostico |
|---|---|---|---|---:|---|---|
| `engine_rss` | `5,604->11,004` (`11,512`) | `66.3` (`0.772`) | `138.3 / 38.2 / 35.4` | `0.276` | `15.42/18.87` / `21.68/29.74` | `SUBLINEAR_DECELERATING_PLATEAU` |
| `feeder_rss` | `36,156->77,468` (`77,468`) | `689.3` (`0.840`) | `1353.4 / 324.5 / 355.0` | `0.240` | `115.43/160.14` / `168.68/273.23` | `MILD_POSITIVE_DRIFT_MONITOR` |
| **Combinado** | `86.40 MiB` actuales | - | `MemoryHigh=832M / Max=1024M` | - | **`130.85`/`179.01`** / **`190.36`/`302.97`** | `safe168H2=True`, `safe336H2=True` |

### 2.2 Huella en Disco (`328.38 MiB`, `7.718 MiB/h`) vs `V4.3-J` (`1237.90 MiB/168h`)
| Categoria | Files | Rows | MiB | MiB/h | Proy 168h (MiB) | Proy 336h (MiB) | Share% |
|---|---:|---:|---:|---:|---:|---:|---:|
| `regime_1m.jsonl` | 16 | 40,784 | 146.83 | 3.456 | 580.61 | 1161.22 | 44.71% |
| `events.jsonl` | 16 | 389,355 | 93.86 | 2.209 | 371.18 | 742.35 | 28.58% |
| `market_1m.jsonl` | 1 | 2,549 | 38.49 | 0.906 | 152.20 | 304.40 | 11.72% |
| `trades.jsonl` | 16 | 14,916 | 35.00 | 0.824 | 138.40 | 276.80 | 10.66% |
| `open_snap_15m.jsonl` | 16 | 2,704 | 13.74 | 0.323 | 54.33 | 108.66 | 4.18% |
| `latest_state.json` | 1 | 1 | 0.46 | 0.000 | 0.46 | 0.46 | 0.14% |
| **TOTAL** | **66** | - | **328.38** | **7.718** | **1297.18** | **2593.89** | **100.00%** |
- **Delta vs `V4.3-J`**: `+59.28 MiB/168h` (`+4.79%`), sin bloat (`regime_1m` + `events` = `73.29%`).
- **Higiene Stepper `T0 = 2026-12-25T03:00:00.000000Z`**: `93` pre-`T0` (`91` `SetManualTarget` + `2` `ManualPositionClose`), **`0` post-`T0`**; ultimo cmd `2026-12-25T02:27:45.510361Z` (`-32m 14.5s`); targets `20/40/25/50 bp` (`match=True`) en `M3/M5/M4Manual`; ventana limpia `[T0..EOF] = 19.51h` (`hygiene_pass=True`).

## 3. `R1` Actualizado (`n = 3,584` raw / `838` dedup — `FALSADO_CONFIRMA_F07`)
| Metrica `R1` (`BG-01` Techos `TakeProfitSv`) | `17.05h` (`V4.3-J`) | Actual (`V4.3.1`) | Delta |
|---|---:|---:|---:|
| `raw_bg01_16arms` / `dedup_physical_exact` | `1,476` / `238` | **`3,584` / `838`** | `+2,108` / `+600` |
| `run_10_20` E1 (bps / `t_NW`) | `-3.261` / `-3.89` | **`-3.781` / `-7.05`** | `-0.520` / `-3.17` |
| `tp_p8` E1 (bps / `t_NW`) | `-3.785` / `-5.52` | **`-3.009` / `-6.80`** | `+0.776` / `-1.28` |
| Reglas condicionales (`Holm+Placebo`) | `0/6` | **`0/6`** | `0` candidatas |
| `L5` `Tier2000 >20%` share | `28.15%` | `26.49%` | `-1.66 pp` |
- **Dictamen `R1`**: `F07_CONFIRMED_UNCONDITIONAL: run_10_20 E1=-3.781bps (t=-7.05, CI95=[-4.872,-2.729]); tp_p8 E1=-3.009bps (t=-6.80, CI95=[-3.866,-2.165]).` | `inflation_16arms_vs_dedup=4.277x` (`raw_tp_all_tiers=14,012`, `canonical_3fam_dedup=414`); `verdict_changed=False` -> **`SCAR_LOCK_FALSIFIED` (`FALSADO_CONFIRMA_F07`)**.

## 4. `R2` Profundo (`CycleFlushV2`, Enigma `TargetV3`, Bloque Stepper `20/40/25/50 bp` Post-`T0`, Paralisis `M4`)
### 4.1 `CycleFlushV2` Post-24h (`3` flushes, `BUG-04 w_base>0=True`)
| Arm:Tier | Elapsed | `w_base` | `theta` / `ratio` | `RC-02 minR` | Reds / Spared | RedCost / Fee | VL | Spared Net | vs Ref (`atFl -> EOF`) |
|---|---:|---:|---|---:|---|---|---:|---:|---|
| `M3CycleV2:Tier1000` | `35.46h` | `$1000` | `21%` / `20.97%` | `2097bp` | `2 / 3` | `$6.09` / `$0.15` | `$11.47` | `+$0.64` | `+$0.11 -> -$2.05` |
| `M3CycleV2:Tier2000` | `38.27h` | `$2000` | `24%` / `23.96%` | `2158bp` | `3 / 0` | `$12.25` / `$0.71` | `$19.43` | `+$0.00` | `+$0.42 -> -$5.18` |
| `M5HeavyCycleV2:Tier200` | `40.54h` | `$200` | `26%` / `25.91%` | `2592bp` | `2 / 1` | `$1.99` / `$0.07` | `$2.84` | `-$0.58` | `-$0.84 -> -$0.45` |
- **Lectura `CycleFlushV2`**: `4` `babies_spared` (`3` TP, `1` abierta, neto `+$0.06` -> `NET_HELPFUL`); post-flush vs Ref `-$7.37` (EOF `-$7.68`, VL `$33.74`, Fee `$0.93`).

### 4.2 Enigma `TargetV3 (+100bp)` — Balance Contable Exacto (`max_err = $0.0000`)
| Par (`4T`) | Fl | Pre-Flush | LegsDiff vs Ref | Post-Flush Div | **Total Delta** | RedCost / Fee | Rebote `market_1m` (`TP12%` / `$`) |
|---|---:|---:|---:|---:|---:|---:|---|
| `M3V3 - M3Ref` | 4 | +$5.52 | -$34.33 | -$13.61 | **-$42.42** | `$42.27` / `$1.44` | `12/16` (`75.0%`) / `+$27.38` |
| `M5V3 - M5Ref` | 4 | +$37.10 | -$32.06 | -$48.33 | **-$43.29** | `$65.24` / `$2.81` | `14/26` (`53.9%`) / `+$12.95` |
| **GRAND TOTAL** | 8 | +$42.62 | -$66.39 | -$61.94 | **-$85.71** | `$107.51` / `$4.25` | `26/42` (`61.9%`) / `+$40.33` |
- **Explicacion del Enigma**: Identidad exacta `pre_flush + legs_diff_vs_ref + post_flush_phase_div == total_delta` (`err=$0.0000`). `TargetV3` liquida patas rojas por `$107.51` (`fee=$4.25`): `26/42` (`61.9%`) rebotaron a TP (`+$40.33` perdidos) y la desincronizacion post-flush concentro divergencia en `DOTUSDT` (`M3V3:Tier1000` `-$11.13`, `M5V3:Tier1000` `-$11.13`, `M5V3:Tier2000` `-$16.95`).

### 4.3 Bloque Limpio Stepper `20/40/25/50 bp` `[T0..EOF]` (`16` Brazos `4T`) + Autopsia `M5Manual T2000` & Paralisis `M4`
| Arm (`M3/M5`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` | Arm (`M4`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `M3Ref` | 0 | +$35.52 | +$35.52 | $0.00 | $0.00 | `M4Ref` | 0 | -$40.24 | -$40.24 | $6.18 | $0.00 |
| `M3CycleV2` | 2 | +$18.37 | +$17.28 | $30.90 | $0.00 | `M4FortressV3` | 0 | -$7.06 | -$7.06 | $0.00 | $0.00 |
| `M3TargetV3` | 2 | -$15.18 | -$15.64 | $15.07 | $0.00 | `M4TargetV3` | 0 | -$7.09 | -$7.09 | $0.00 | $0.00 |
| `M3Target01` | 8 | -$12.43 | -$13.61 | $3.33 | $0.00 | `M4TargetV4` | 0 | -$7.13 | -$7.13 | $0.00 | $0.00 |
| `M3Manual` | 2 | -$0.72 | -$1.11 | $6.37 | $5.98 | `M4Target01` | 0 | -$114.27 | -$114.27 | $0.00 | $0.00 |
| `M5HeavyRef` | 0 | +$60.49 | +$60.49 | $3.02 | $0.00 | `M4Manual` | 0 | -$47.04 | -$47.04 | $0.00 | $7.93 |
| `M5HeavyCycleV2` | 1 | -$1.29 | -$1.32 | $2.84 | $0.00 | - | - | - | - | - | - |
| `M5HeavyTargetV3` | 4 | -$23.67 | -$24.79 | $16.56 | $0.00 | - | - | - | - | - | - |
| `M5HeavyTarget01` | 16 | +$6.68 | +$3.53 | $3.88 | $0.00 | - | - | - | - | - | - |
| `M5Manual` | 4 | +$13.10 | +$11.98 | $10.58 | $10.15 | - | - | - | - | - | - |
- **Autopsia Fria `M5Manual T2000` (`FORTUITOUS_PHASE_AND_PRE_T0_NOT_STRUCTURAL`)**: En `[T0..EOF]` **pierde `-$17.23` vs `M5HeavyRef T2000`** (`+$14.61` vs `+$31.85`; los 4 tiers pierden vs Ref: `T100 -$2.06`, `T200 -$3.39`, `T1000 -$24.70`, `T2000 -$17.23`). Su ventaja `+$30.22` vs `M5HeavyCycleV2` proviene **`117.59%`** de 2 simbolos por fase fortuita (`DOTUSDT` `+$20.26` + `INJUSDT` `+$15.28`) + ventaja pre-`T0` (`+$14.89`).
- **Paralisis `0/0` Ciclos en `M4` Post-`T0`**: `M4Manual` (`0` cyc, `-$47.04`, open uPnL `-$173.57`) anclado por `STRKUSDT` (`MAE 1139.9bp`, `RC-02` picos `$0.00..$0.04`); `M4Target01` (`0` cyc, `-$114.27`) sufrio `4` `L2A` post-`T0` (`-$89.98` drag) + anclas open (`-$146.07`, `RC-02` picos `$0.00..$0.20`).

## 5. `R3` Profundo (`STRKUSDT` Doble Latigazo, `33` `near_liq`, `M4Ref` Small vs Large, Ranking `23/23`)
- **Doble Latigazo `STRKUSDT` (`45` blackboxes `100%` 1:1)**: `12` liqs Short + `12` `near_liq` Short (Wave 1) + `21` `near_liq` Long (Wave 2); `17` cerradas (`-$787.74`) y **`16` abiertas sobrevivientes** en `M4F3/M4M/M4V3/M4V4` (`uPnL -$346.40`, `MAE max 1139.87bp`, `min dist_liq 8.05%`, actual `11.38%..13.06%`).
- **Microdinamica `1 Hz` + `BV-03B` + `BV-07-OI` + `BZ-01`**: Wave 1 Short (`sigma 137.94bp`, `rho 0.964`, `OFI +0.388`, `L1 min $0.59/$2.64`, `dOI -60m->trig +0.61%`, `liq->+15m -1.13%`, `px exc 17.36%`); Wave 2 Long (`sigma 200.23bp`, `rho 0.982`, `OFI -0.740`, `L1 min $1.64/$1.27`, `dOI -60m->trig -1.46%`, `trig->+15m +1.49%`). `BV-03B` med (`sigma15m=64.20bp`, `tfi10s=-0.620`, `er5m=0.133`, `btc_u=+1.13bp`, `same_l5=$8020`); `BZ-01` med (`>200bp=-195bp`, `>500bp=-269bp`).
- **`M4Ref` Small vs Large (`2.67%` vs `-6.17%`, gap `+8.84 pp`)**: Small (`$300`: `+$8.00`, `2` L2A, `4` L2B, `VL $6.18`) vs Large (`$3,000`: `-$185.10`, `6` L2A, `0` L2B). **`STRKUSDT` explica `+914.85 bp` (`103.5%` del gap)** via `6` L2A Large vs `2` Small (`-$254.51` vs `+$1.99`); 2do driver `PENDLEUSDT` (`+111.93 bp`, `12.7%`).

### 5.1 Auditoria `27` `PruneEmergency` (`L2A` + `L2B`) y Estres `L5` (`H43-09`)
| Accion | n | Edad (h) | MAE (bp) | `E0` ($) | `E1` ($) | `E2` ($) | Extra `E2` | Max `Clip/L5%` (`>100%`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `L2A` Emergency | 15 | 9.8 | 952.6 | -$392.45 | -$395.50 | **-$433.68** | `$38.18` | **`304.8%`** (`3`) |
| `L2B` Chronic | 12 | 24.0 | 689.8 | -$33.42 | -$33.77 | **-$33.77** | `$0.00` | **`6.2%`** (`0`) |
| **TOTAL** | 27 | 16.1 | 835.8 | -$425.88 | -$429.27 | **-$467.45** | `$38.18` | **`304.8%`** (`3`) |

### 5.2 Ranking Completo `23/23` Simbolos (`16` Brazos) & `UNIVERSE_18`
| Simbolo | Blk | Trades | Realizado | Open uPnL | **Total MTM** | Liq | L2A/B | nLiq | Med / Min L5 ($) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `STRKUSDT` | `M4+6` | 1,260 | -$833.49 | -$412.28 | **-$1245.77** | 12 | `15/0` | 33 | `3,968 / 87` |
| `DOTUSDT` | `M3` | 1,079 | +$4.30 | -$252.34 | **-$248.03** | 0 | `0/4` | 0 | `6,207 / 334` |
| `PENDLEUSDT` | `M4+6` | 351 | +$30.36 | -$140.34 | **-$109.99** | 0 | `0/0` | 0 | `250 / 28` |
| `SOLUSDT` | `M3` | 487 | +$38.48 | -$130.03 | **-$91.56** | 0 | `0/0` | 0 | `269,647 / 2,538` |
| `INJUSDT` | `M5+6` | 168 | -$54.68 | -$30.46 | **-$85.14** | 0 | `0/4` | 0 | `5,232 / 292` |
| `ALGOUSDT` | `M4+6` | 1,049 | +$99.96 | -$133.76 | **-$33.80** | 0 | `0/2` | 0 | `154 / 22` |
| `APTUSDT` | `M5+6` | 192 | +$4.16 | -$17.55 | **-$13.40** | 0 | `0/0` | 0 | `18,469 / 2,363` |
| `XLMUSDT` | `M3` | 256 | +$57.92 | -$57.40 | **+$0.52** | 0 | `0/0` | 0 | `282,546 / 72,037` |
| `LTCUSDT` | `M5+6` | 299 | +$12.18 | -$5.30 | **+$6.88** | 0 | `0/0` | 0 | `39,196 / 6,308` |
| `OPUSDT` | `M5+6` | 314 | +$13.67 | +$0.00 | **+$13.67** | 0 | `0/0` | 0 | `3,251 / 113` |
| `HBARUSDT` | `M5+6` | 293 | +$45.03 | -$18.00 | **+$27.03** | 0 | `0/0` | 0 | `22,554 / 1,228` |
| `ADAUSDT` | `M3` | 187 | +$42.29 | +$0.00 | **+$42.29** | 0 | `0/0` | 0 | `403,744 / 118,003` |
| `AVAXUSDT` | `M3` | 518 | +$42.77 | +$0.00 | **+$42.77** | 0 | `0/0` | 0 | `30,442 / 1,173` |
| `LINKUSDT` | `M3` | 1,005 | +$108.76 | -$65.75 | **+$43.01** | 0 | `0/0` | 0 | `22,838 / 1,363` |
| `ENAUSDT` | `M4+6` | 869 | +$85.25 | -$13.46 | **+$71.78** | 0 | `0/2` | 0 | `417 / 30` |
| `1000PEPEUSDT` | `M4+6` | 399 | +$84.72 | -$12.16 | **+$72.56** | 0 | `0/0` | 0 | `87,649 / 8,721` |
| `NEARUSDT` | `M3` | 582 | +$103.04 | -$28.43 | **+$74.60** | 0 | `0/0` | 0 | `236,610 / 5,832` |
| `EDENUSDT` | `M4+6` | 934 | +$123.10 | -$45.44 | **+$77.66** | 0 | `0/0` | 0 | `502 / 36` |
| `SUIUSDT` | `M3` | 612 | +$86.98 | +$0.00 | **+$86.98** | 0 | `0/0` | 0 | `44,768 / 4,869` |
| `DOGEUSDT` | `M3` | 954 | +$151.98 | -$51.90 | **+$100.08** | 0 | `0/0` | 0 | `94,611 / 7,211` |
| `UNIUSDT` | `M3` | 1,143 | +$188.23 | -$70.17 | **+$118.06** | 0 | `0/0` | 0 | `26,748 / 1,474` |
| `XRPUSDT` | `M3` | 1,045 | +$144.95 | +$0.00 | **+$144.95** | 0 | `0/0` | 0 | `101,368 / 29` |
| `AAVEUSDT` | `M5+6` | 920 | +$152.90 | -$0.13 | **+$152.77** | 0 | `0/0` | 0 | `3,268 / 30` |
- **Bloques & `UNIVERSE_18`**: `M3_11` `+$313.67` | `M5+6` `+$101.81` | `M4+6` `-$1167.55` | `UNIVERSE_18` con `STRK` **`-$701.11`** -> sin `STRK` **`+$544.66`** -> sin `STRK+PENDLE` **`+$654.65`** (`ALL_23=-$752.07`).

## 6. `R4` (`PA-01` `11,496` Falsos Abortos vs Seleccion Adversa + `PA-02` + `BC-01`)
| Motivo (`Tier100` `3` brazos) | n | `wf%` | Uncond `mo15` | Cond `wf_mo15` (`E0`) | `tp12%` | `mo>4%` | `mo<-4%` | `E1 / E2` (bp) | `E1` Boot CI95 | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `OracleToxic` | 6,926 | 50.45% | `+2.60` | **`-1.83`** | 6.84% | 17.06% | 35.69% | `-5.83 / -7.83` | `[-6.12,-5.55]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| `StaleBehindBbo` | 3,257 | 31.72% | `+4.16` | **`-1.52`** | 3.29% | 13.75% | 29.91% | `-5.52 / -7.52` | `[-5.88,-5.20]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| `AdverseQueueDepl` | 1,313 | 72.58% | `-0.22` | **`-2.43`** | 3.36% | 13.75% | 38.09% | `-6.43 / -8.43` | `[-6.85,-5.94]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| **GLOBAL** | 11,496 | 47.67% | `+2.72` | **`-1.88`** | 5.57% | 15.86% | 35.02% | `-5.88 / -7.88` | `[-6.08,-5.69]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
- **Relajaciones (`0/12` pasan) & Estratificacion**: `0/12` pasan `E1>0 & CI95_lo>0` (mejor `stale_bbo_wait_ms_le_2500` `E1=-5.49bp`, `n_wf=868`). Paradoja incondicional (`+2.72bp`) vs condicional (`-1.88bp`) prueba seleccion adversa pura. `u_bps` D10 `wf=33.57%` (`wf_mo15=-1.91bp`), `q_ratio=0` `wf=75.09%` (`-2.39bp`), `wait_ms` `250-1000` `wf=59.84%` (`-1.91bp`).
- **`PA-02` & `BC-01`**: `PA-02` `207,253` `stale_entry_cancels` (`13.89/tr`) y `18,112` `post_only_rejects` (`1.21/tr`), escalando **`4.31x`** de `Tier100` (`0.481/tr`) a `Tier2000` (`2.074/tr`). `BC-01`: `157,998` `slot_veto_signal` (`120,957` `side_cap` + `37,041` `slot_cap`); zombis `>=8h` (`439` = **`2.94%`**) causan **`59.72%`** de `35,367,138` vetos (`>=1h`: `7.79%` -> `81.41%`). Costo oportunidad `>=8h`: banda `[1%..10%]` **`$152.21..$1522.12`**, empirico (`1.834%`) = **`$279.08`** (`$4.36/port`).

## 7. `R5` (Zombis Sin Censura Derecha, `BZ-02` `BreakevenDecay` + Simulacion 1-a-1 `Fondo 1/5` + `TID-02`)
### 7.1 Poblacion Unificada (`14,916` closed + `543` open = `15,459`) & `TID-02` Funding
| Cohorte | Closed | Open | Open% | Closed Net ($) | Open MTM ($) | **Unified MTM ($)** | Closed Mean | Unified Mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `<1h` | 13,754 | 278 | 1.98% | +$2150.89 | -$343.17 | **+$1807.72** | +$0.16 | +$0.13 |
| `1-4h` | 591 | 109 | 15.57% | -$221.08 | -$216.58 | **-$437.66** | -$0.37 | -$0.63 |
| `4-8h` | 132 | 14 | 9.59% | -$69.57 | -$18.41 | **-$87.98** | -$0.53 | -$0.60 |
| `8-24h` | 398 | 76 | 16.03% | -$1038.63 | -$410.84 | **-$1449.47** | -$2.61 | -$3.06 |
| `>=24h` | 41 | 66 | 61.68% | -$88.76 | -$521.42 | **-$610.18** | -$2.16 | -$5.70 |
| **TOTAL** | **14,916** | **543** | **3.51%** | **+$732.85** | **-$1510.41** | **-$777.56** | - | - |
- **Censura Derecha & `TID-02`**: El cerrado `+$732.85` oculta `-$1510.41` vivo (`>=24h` `61.68%` aun abierto; `>=8h` `439` cerrados `-$1127.39` + `142` vivos `-$932.25` = `-$2059.64`). `TID-02` (`2,104` ev, neto `+$2.76`, sangria `$20.86`): `>=8h` concentra `$9.46` (**`45.33%`**; top: `UNIUSDT` `$3.07`, `XRPUSDT` `$3.06`, `EDENUSDT` `$2.34`, `XLMUSDT` `$1.96`).

### 7.2 `BZ-02` `BreakevenDecay` (`r=0.9992` `market_1m`; max BBO `142` open `>=8h` = `-11.88 bp`)
| Umbral `tau` | Early Closed | Open Rescued | False Cut% | `dEV E0 / E1 / E2` ($) | vs Actual `E1` | Slot-h Freed | Veredicto |
|---|---:|---:|---:|---|---:|---:|---|
| `+4.0bp` | 57 | **0** | 0.0% | `+$0.00 / +$0.00 / +$0.00` | -$10.75 | 11.28 | `BASELINE_V431` |
| `+2.0bp` | 76 | **0** | 100.0% | `-$6.29 / -$6.29 / -$7.99` | -$17.04 | 12.75 | `SCAR_LOCK_F12_F15` |
| `+0.0bp` | 90 | **0** | 100.0% | `-$12.01 / -$12.01 / -$13.80` | -$22.75 | 13.54 | `SCAR_LOCK_F12_F15` |
| `-2.0bp` | 144 | **0** | 100.0% | `-$32.41 / -$32.50 / -$37.70` | -$43.25 | 16.02 | `SCAR_LOCK_F12_F15` |
| `-5.0bp` | 186 | **0** | 100.0% | `-$56.29 / -$56.38 / -$63.67` | -$67.13 | 17.92 | `SCAR_LOCK_F12_F15` |
- **Dictamen `BZ-02`**: En `439/439` cerrados `>=8h`, `p50=+2.0bp`, `p90=+8.0bp`, `near_miss=72.67%`; en los `142` abiertos ningun trade supera `-11.88bp` (`p50=-104.4bp`), por lo que bajar `+4bp -> -5bp` rescata **`0` abiertos**, genera **`100%` false cuts** y destruye **`-$6.29..-$56.38`** (`SCAR_LOCK_F12_F15`).

### 7.3 Simulacion 1-a-1 `Fondo 1/5` (`vl_touched = $0.00`, `0/3` pasan `REJECT_R5_GATE`)
| Pool (`F1/5`) : Regla | Exec/Cand | `F1/5` Spent | `dE1` / `dE2` ($) | `BE Amp%` | `p_placebo` | Veredicto |
|---|---:|---:|---|---:|---:|---|
| `Manual($97.36):R5_A` | `20/21` | $15.12 | `-$4.40 / -$6.02` | 60.0% | `0.3397` | `REJECT_R5_GATE` |
| `Manual($97.36):R5_B` | `25/53` | $74.86 | `-$50.38 / -$53.26` | 76.0% | `0.8452` | `REJECT_R5_GATE` |
| `Manual($97.36):R5_C` | `8/52` | $46.87 | `-$28.06 / -$28.58` | 25.0% | `0.9251` | `REJECT_R5_GATE` |
| `RefShd($89.52):R5_A` | `38/39` | $26.54 | `-$12.89 / -$14.09` | 42.1% | `0.3307` | `REJECT_R5_GATE` |
| `RefShd($89.52):R5_B` | `31/56` | $63.83 | `-$39.35 / -$41.29` | 61.3% | `0.5015` | `REJECT_R5_GATE` |
| `RefShd($89.52):R5_C` | `15/67` | $33.62 | `-$7.92 / -$8.37` | 26.7% | `0.0809` | `REJECT_R5_GATE` |
| `Comb($186.88):R5_A` | `58/60` | $41.67 | `-$17.29 / -$20.11` | 48.3% | `0.3197` | `REJECT_R5_GATE` |
| `Comb($186.88):R5_B` | `56/109` | $138.68 | `-$89.73 / -$94.56` | 67.9% | `0.7502` | `REJECT_R5_GATE` |
| `Comb($186.88):R5_C` | `23/119` | $80.49 | `-$35.98 / -$36.94` | 26.1% | `0.5844` | `REJECT_R5_GATE` |

## 8. Sintesis Estadistica (`t_NW`, `H1/H2`, `LOSO`, Potencia) & Comandos Verbatim `72h / 168h / 336h`
### 8.1 Inferencia Global `17` Pares (`M_cum=344`, `t_crit=4.1806`, `lag=6`+auto, `N_boot=1000`, `block=60m`, `0/17` PASS)
| Par | Grp | `Delta MTM` | `t_NW6` | `t_auto` | Boot CI95 ($) | `H1 / H2` ($) | `ex-STRK` | LOSO (`worst`) | `h_req` | MDE `168h` |
|---|---|---:|---:|---:|---|---|---:|---|---:|---:|
| `M3T1-M3Ref` | `R2` | -$57.51 | `-1.94` | `-1.89` | `[-137,+9]` | `-4/-54` | -$57.51 | OK (`SOL`) | `285h` | `$296` |
| `M3M-M3Ref` | `R2` | -$30.12 | `-0.94` | `-0.93` | `[-97,+32]` | `+2/-32` | -$30.12 | OK (`SOL`) | `1226h` | `$322` |
| `M5T1-M5V2` | `R2` | -$37.80 | `-0.72` | `-0.72` | `[-153,+71]` | `-37/-1` | -$37.80 | OK (`OP`) | `2071h` | `$525` |
| `M5M-M5V2` | `R2` | +$7.70 | `+0.20` | `+0.19` | `[-79,+97]` | `-6/+13` | +$7.70 | FLIP (`INJ`) | `28.0kh` | `$393` |
| `M4T1-M4Ref` | `R2` | +$51.00 | `+0.37` | `+0.37` | `[-194,+286]` | `+138/-87` | -$102.54 | FLIP (`STRK`) | `8011h` | `$1393` |
| `M4T1-M4V3` | `R2` | +$79.46 | `+0.50` | `+0.50` | `[-187,+353]` | `+197/-118` | -$114.73 | FLIP (`STRK`) | `4320h` | `$1593` |
| `M4M-M4F3` | `R2` | +$187.88 | `+1.18` | `+1.17` | `[-98,+495]` | `+236/-48` | -$82.65 | FLIP (`STRK`) | `775h` | `$1596` |
| `M4M-M4Ref` | `R2` | +$162.98 | `+1.03` | `+1.03` | `[-127,+456]` | `+180/-17` | -$70.34 | FLIP (`STRK`) | `1019h` | `$1587` |
| `M3V2-M3Ref` | `V2V3` | -$7.22 | `-0.25` | `-0.25` | `[-57,+40]` | `+4/-11` | -$7.22 | OK (`SOL`) | `16.8kh` | `$285` |
| `M3V3-M3Ref` | `V2V3` | -$42.42 | `-1.12` | `-1.11` | `[-134,+32]` | `+4/-46` | -$42.42 | OK (`DOT`) | `852h` | `$378` |
| `M5V2-M5Ref` | `V2V3` | -$20.92 | `-0.43` | `-0.44` | `[-123,+85]` | `+32/-53` | -$20.92 | FLIP (`INJ`) | `5678h` | `$481` |
| `M5V3-M5Ref` | `V2V3` | -$43.29 | `-0.68` | `-0.68` | `[-201,+100]` | `+32/-75` | -$43.29 | OK (`DOT`) | `2292h` | `$632` |
| `M5Ref-M3Ref` | `X_UNIV` | -$1.34 | `-0.02` | `-0.02` | `[-145,+141]` | `-33/+31` | -$1.34 | FLIP (`XRP`) | `3991.2kh` | `$818` |
| `M5V2-M3V2` | `X_UNIV` | -$15.04 | `-0.18` | `-0.18` | `[-171,+146]` | `-5/-11` | -$15.04 | FLIP (`INJ`) | `31.8kh` | `$818` |
| `M5V3-M3V3` | `X_UNIV` | -$2.22 | `-0.03` | `-0.03` | `[-135,+134]` | `-5/+2` | -$2.22 | FLIP (`DOT`) | `1161.2kh` | `$729` |
| `M4Ref-M3Ref` | `X_UNIV` | -$221.33 | `-1.47` | `-1.47` | `[-467,+10]` | `-148/-74` | +$31.39 | FLIP (`STRK`) | `498h` | `$1507` |
| `M4F3-M3V2` | `X_UNIV` | -$239.02 | `-1.39` | `-1.39` | `[-528,+57]` | `-208/-31` | +$50.93 | FLIP (`STRK`) | `557h` | `$1721` |
- **Lectura de Potencia**: `0/17` cruzan `t_crit=4.1806` (`max|t_NW6|=1.9402` en `M3T1-M3Ref`); sensibilidad `ex-STRK`: `M4Ref-M3Ref` `-$221.33 -> +$31.39`, `M4F3-M3V2` `-$239.02 -> +$50.93`, `M4M-M4F3` `+$187.88 -> -$82.65`.

### 8.2 Mapa de Formulas Rust (`file:line`)
| Componente | Formula / Contrato | Referencia Rust (`file:line`) |
|---|---|---|
| **PA-01 post_abort_15s** | `3 canonical owners (M3_11->M3V2, M5_EXTRA_6->M5V2, M4_ONLY_6->M4F3) Tier100; done_mask bits 1=5s,2=15s,4=would_fill; BBO exit vs limit_px` | `src/application/ablation_post_abort.rs:14-179` |
| **BZ-01 / BZ-02 TradeTrajectory5** | `72B Copy: age_at_max_mae_s, best_upnl_after_200bp_bps, best_upnl_after_max_mae_bps, best_bbo_after_8h_bps (>=8h), be_near_miss_cnt ([-10,0) bp)` | `src/application/ablation_trade_traj.rs:34-338` |
| **Surgical Pruning L0/L1/L2A/L2B** | `L0 AntiStub(fr<15%,>30m); L1 BreakevenDecay(>8h,MAE>120bp->TP=+4bp+fund); L2A Emergency(dist_liq<=10%); L2B Chronic(>=24h,MAE>=600bp,cost<=SF)` | `src/application/ablation_pruning.rs:21-200; src/application/ablation_pruning_state.rs:14-30` |
| **CycleFlushV2 & Spared** | `LOCKED_24H; theta=min(35%,10%+1%*floor(h-24)); KEEP_30M babies_spared; w_base=max(W0,cycle_start_w_op); NET_50_50 + Liq-Debt Carve-Out` | `src/application/ablation_cycle_flush.rs:108-296` |
| **TargetMtmAll (V3/V4/T01/Stepper)** | `Atomic ALL close at BBO - 5.5bp ceil taker when e_realizable >= w_base + floor(w_base*target_bps/10000); FlushCloseAccum exact RC-01` | `src/application/ablation_target_cycle.rs:22-282` |
| **Fondo 1/5 & LS-01 OpenPositionView** | `ManualReserveState 64B: 1-a-1 close requires loss<=manual_reserve_e8 (1:1 cover, never drains VL); OpenPositionView adds trade_id/fund/fee/fr/mae` | `src/application/ablation_manual_reserve.rs:10-50; src/application/ablation_telemetry_views.rs:18-184` |
| **V4.3 Universes (23+BTC)** | `ORACLE=BTCUSDT; M3_11(11), M5_HEAVY_EXTRA_6(6), M4_ONLY_6(6), UNIVERSE_18(18), union=23 operable` | `src/domain/arms/universes.rs:7-63` |

### 8.3 Comandos CLI Verbatim Reproducibles (`72h / 168h / 336h`, Sin Cambios de Codigo)
```bash
# Sustituir SNAP=72h|168h|336h y STAGE=STAGE1_EXPLORATORY_72H|STAGE2_BLIND_OOS_168H|STAGE3_BLIND_OOS_336H
python -B scripts/research/lab_v44_win_ceilings_runner.py \
  --vault-dir data_local/audit_v431_${SNAP}/vault_v4_168h \
  --out-json data_local/audit_v431_${SNAP}/lab_v44_r1_${SNAP}_results.json \
  --stage-label ${STAGE}
python -B scripts/research/lab_v44_cycles_runner.py \
  --vault-dir data_local/audit_v431_${SNAP}/vault_v4_168h \
  --out-json data_local/audit_v431_${SNAP}/lab_v44_r2_${SNAP}_results.json \
  --stage-label ${STAGE}
python -B scripts/research/lab_v44_master42h_runner.py \
  --vault-dir data_local/audit_v431_${SNAP}/vault_v4_168h \
  --out-json data_local/audit_v431_${SNAP}/lab_v44_master_${SNAP}_results.json \
  --out-md DOCS/LAB_V44_MASTER_${SNAP^^}_FORENSIC_AUDIT_REPORT.md \
  --r1-json data_local/audit_v431_${SNAP}/lab_v44_r1_${SNAP}_results.json \
  --r2-json data_local/audit_v431_${SNAP}/lab_v44_r2_${SNAP}_results.json \
  --stage-label ${STAGE}
```
