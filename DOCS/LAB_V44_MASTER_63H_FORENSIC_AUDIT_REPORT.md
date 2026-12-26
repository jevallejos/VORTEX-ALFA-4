# VORTEX-ALFA-4.4 — Auditoria Forense Maestra 360° (`63.18h`: R1+R2+R3+R4+R5)

> **Stage**: `STAGE1_EXPLORATORY_63H` | **Gate**: `PROHIBIDO PROMOVER A PRODUCCION < 168h` | **CANONICAL_SHA256**: `0801c681d2d2f101` (`0801c681d2d2f101fb3e12c0eba985f8ff6ff9d13914ccba7a7ded34da131843`) | **Schema**: `lab_v44_master42h_v1` | **run_id**: `v4_run_1798084901130496975` | **uptime_h**: `63.18h` | **pulse_seq**: `3,791` | **drift_e8**: `0` (`64/64`) | **truncated_tail**: `0` | **Cert**: `17/17 PASS`

## 1. Veredicto Frio 360° y Evolucion `19.35h -> 63.18h` (y `R1 17.05h -> 63.18h`)
- **Estatus Global**: `0/17` pares alcanzan `t_crit=4.1806` (`max|t_NW6|=2.4501` en `M3T1-M3Ref`, `max|t_auto|=2.3827`). Faltan `104.82h` para Gate ciego `168h` (`272.82h` para `336h`).

### 1.1 Matriz de Decision Fria `V4.4` (`R1..R5`)
| Linea | Estado | Evidencia Cuantitativa Exacta | Gate Ciego `>=168h/336h` |
|---|---|---|---|
| `R1_WIN_CEILINGS` | `SCAR_LOCK_FALSIFIED` | N_dedup=1027; run_10_20=-3.59bp (t=-7.25), tp_p8=-2.76bp (t=-6.98), cond_pass=0/6, L5_T2000>20%=25.9% [FALSADO_CONFIRMA_F07]. | Scar-lock F07: reopen only if blind >=168h E1>0, t_NW>=4.1806, >=1 conditional rule passes Holm+placebo+LOSO. |
| `R2_CYCLES_V2_V3_STEPPER` | `UNDERPOWERED_INCONCLUSIVE` | flushes=286 (CycleV2=3, spared=NET_HELPFUL), T0_clean=40.2h, V3_tp_rebound=83.3%; max|t_NW6|=2.45 (M3T1-M3Ref -82.47$), M4M-M4F3=+188.08$ (ex-STRK -82.15$). | Blind >=168h (rec 336h): ex-liq & ex-STRK t_NW(lag=6)>=4.1806, boot95!=0, H1/H2 same sign, LOSO all same sign, taker_fee/VL<=25%, drift=0. |
| `R3_UNIVERSES_STRK_L2A` | `ALIVE_EXPLORATORY_WAIT_168H` | M5Ref-M3Ref=-0.35$ (t6=-0.00), M4Ref-M3Ref=-217.80$ -> ex-STRK=+1.57$ (M4Ref STRK=-219.37$, M4Ref_Sm-Lg=+9.43pp); PruneEmg=33, Liqs=12. | Blind >=168h: Cross-Universe delta holds ex-STRK & 23/23 LOSO with t_NW>=4.1806; L2A net saved > false-positive cost. |
| `R4_PA01_QUEUE_ABORTS` | `SCAR_LOCK_FALSIFIED` | PA-01=13703 (would_fill=6387, mean_mo15=-1.93bp, E1=-5.93bp, relax=0/12); queue_abort=182339 (nonT100=0, zeroCxl=0, BC01_z>=8h=58.0%). | Blind >=168h: PA-01 would-fill counterfactual beats VIP0+spread by >=+2bp net across H1/H2 & LOSO; BUG-07 stays 100% Tier100. |
| `R5_ZOMBIES_BZ02_F15` | `SCAR_LOCK_FALSIFIED` | closed>=8h=502 (BZ-02=502/502, rescued=13, cand=0), open_zombies>=8h=302, Fondo1/5_live=$119.46, R5_gates=0/3. | Blind >=168h/336h: BZ-02 >=8h rule beats hold-to-TP net of taker+funding over >=100 closed zombies, H1/H2 & LOSO; Fondo 1/5 never drains VL. |

### 1.2 Evolucion Cuantitativa (`17.05h / 19.35h -> 63.18h`)
| Dimension | Baseline (`17.05h` R1 / `19.35h` R2) | Actual (`63.18h`) | Delta / Lectura Fria |
|---|---|---|---|
| Pulses / Uptime R2 | `1,161` / `19.35h` | `3,791` / `63.18h` | `+2,630` pulses (`+43.83h`) |
| Ciclos Globales / `CycleV2` | `241` / `0` | `286` / `3` (`M3:2, M5:1, M4:0`) | `+45` ciclos; `CycleV2` desbloqueado `>24h` |
| `R2` `max|t_NW|` Full / Ex-Liq | `1.5802` / `1.5802` | `2.3827` / `2.3827` | `+0.8025` (sigue `< 4.1806`) |
| `R1` `BG-01` raw / dedup | `1,476` / `238` | `4,285` / `1,027` | `+789` fisicos (`4.32x` muestra) |
| `R1` `run_10_20` / `tp_p8` E1 | `-3.26bp` (`t=-3.89`) / `-3.79bp` | `-3.59bp` (`t=-7.25`) / `-2.76bp` (`t=-6.98`) | Refuerza `FALSADO_CONFIRMA_F07` (`0/6` cond) |
| Cert Telemetria (`17` checks) | R2 frozen `17/17` | R2 frozen `14/17` vs Master **`17/17 PASS`** | `mod_a` corrige 3 falsos negativos del script congelado 19h |
- **Nota `14/17` R2 congelado vs `17/17 PASS` Master**: El script congelado 19h (calibrado `<24h`, `0` `CycleV2` y `0` sweeps Option A+) asumia (1) `reds+greens==open` sin `babies_spared` de `CycleFlushV2` (`KEEP_30M`), (2) `RC-02` sin la banda post-24h (`min <= realizable_equity - w_base <= peak`), y (3) `vault_locked_e8` presente en `latest_state.json` en `Ref` (omitido en `7` portafolios `Ref` tras `9` `vault_sweep`s Option A+). `mod_a` certifica **`17/17 PASS`** y **`64/64`** contabilidad `e8` exacta (`drift=0`).
- **Deriva 4-tier `19.35h -> 63.18h`**: `M3Ref` `+$51.38` (`+0c`), `M3CycleV2` `+$40.50` (`+2c`), `M5HeavyRef` `+$102.93` (`+0c`), `M5Manual` `+$42.16` (`+4c`), `M4Ref` `-$31.08` (`+0c`), `M4FortressV3` `-$49.76` (`+0c`), `M4Manual` `-$95.54` (`+0c`).

## 2. Salud `17/17`, Pendiente RSS (`eng`/`feed`), Disco e Higiene `T0`
- **Certificacion `17/17 PASS` (`drift_e8=0`, `64/64` exactos)**: `BUG-01` `100%` (`0` colisiones: `open_snap=83,012`, `markout=17,735`, `bg01=4,285`, `bb60s=45`, `liq=12`); `TID-02` `100%` (`funding=3,298`, `prune=1,230`); `LS-01` **`331`** abiertas (`5/5`); `BZ-02` `502/502`; `9` sweeps Option A+ `Ref`; `truncated_tail=0`, `corrupt_mid=0`, `dup_keys=0`.

### 2.1 Regresion OLS RSS (`n=4,074`, `RECONNECT=31`, `HEALTH=3,790`, `RSS_15M=252`)
| Proceso | Start->End (Max KiB) | Full (KiB/h, R^2) | H1 / H2 / Q4 (KiB/h) | H2/H1 | Proy 168h / 336h (H2 / Full MiB) | Diagnostico |
|---|---|---|---|---:|---|---|
| `engine_rss` | `5,604->11,492` (`11,596`) | `38.5` (`0.659`) | `83.9 / 3.9 / 2.3` | `0.046` | `11.62/15.17` / `12.26/21.49` | `FLAT_PLATEAU` |
| `feeder_rss` | `36,156->77,376` (`77,472`) | `406.0` (`0.707`) | `902.1 / 39.0 / 172.5` | `0.043` | `79.55/117.12` / `85.95/183.72` | `SUBLINEAR_DECELERATING_PLATEAU` |
| **Combinado** | `86.78 MiB` actuales | - | `MemoryHigh=832M / Max=1024M` | - | **`91.17`/`132.29`** / **`98.21`/`205.21`** | `safe168H2=True`, `safe336H2=True` |

### 2.2 Huella en Disco (`460.66 MiB`, `7.285 MiB/h`) vs `V4.3-J` (`1237.90 MiB/168h`)
| Categoria | Files | Rows | MiB | MiB/h | Proy 168h (MiB) | Proy 336h (MiB) | Share% |
|---|---:|---:|---:|---:|---:|---:|---:|
| `regime_1m.jsonl` | 16 | 60,656 | 219.27 | 3.470 | 583.01 | 1166.02 | 47.60% |
| `events.jsonl` | 16 | 491,938 | 120.28 | 1.904 | 319.81 | 639.61 | 26.11% |
| `market_1m.jsonl` | 1 | 3,791 | 57.22 | 0.906 | 152.15 | 304.30 | 12.42% |
| `trades.jsonl` | 16 | 17,735 | 41.64 | 0.659 | 110.72 | 221.44 | 9.04% |
| `open_snap_15m.jsonl` | 16 | 4,032 | 21.90 | 0.347 | 58.22 | 116.44 | 4.75% |
| `latest_state.json` | 1 | 1 | 0.35 | 0.000 | 0.35 | 0.35 | 0.08% |
| **TOTAL** | **66** | - | **460.66** | **7.285** | **1224.26** | **2448.17** | **100.00%** |
- **Delta vs `V4.3-J`**: `-13.64 MiB/168h` (`-1.10%`), sin bloat (`regime_1m` + `events` = `73.71%`).
- **Higiene Stepper `T0 = 2026-12-25T03:00:00.000000Z`**: `93` pre-`T0` (`91` `SetManualTarget` + `2` `ManualPositionClose`), **`0` post-`T0`**; ultimo cmd `2026-12-25T02:27:45.510361Z` (`-32m 14.5s`); targets `20/40/25/50 bp` (`match=True`) en `M3/M5/M4Manual`; ventana limpia `[T0..EOF] = 40.21h` (`hygiene_pass=True`).

## 3. `R1` Actualizado (`n = 4,285` raw / `1,027` dedup — `FALSADO_CONFIRMA_F07`)
| Metrica `R1` (`BG-01` Techos `TakeProfitSv`) | `17.05h` (`V4.3-J`) | Actual (`V4.3.1`) | Delta |
|---|---:|---:|---:|
| `raw_bg01_16arms` / `dedup_physical_exact` | `1,476` / `238` | **`4,285` / `1,027`** | `+2,809` / `+789` |
| `run_10_20` E1 (bps / `t_NW`) | `-3.261` / `-3.89` | **`-3.591` / `-7.25`** | `-0.329` / `-3.36` |
| `tp_p8` E1 (bps / `t_NW`) | `-3.785` / `-5.52` | **`-2.761` / `-6.98`** | `+1.024` / `-1.46` |
| Reglas condicionales (`Holm+Placebo`) | `0/6` | **`0/6`** | `0` candidatas |
| `L5` `Tier2000 >20%` share | `28.15%` | `25.90%` | `-2.25 pp` |
- **Dictamen `R1`**: `F07_CONFIRMED_UNCONDITIONAL: run_10_20 E1=-3.591bps (t=-7.25, CI95=[-4.563,-2.691]); tp_p8 E1=-2.761bps (t=-6.98, CI95=[-3.568,-1.992]).` | `inflation_16arms_vs_dedup=4.172x` (`raw_tp_all_tiers=16,725`, `canonical_3fam_dedup=485`); `verdict_changed=False` -> **`SCAR_LOCK_FALSIFIED` (`FALSADO_CONFIRMA_F07`)**.

## 4. `R2` Profundo (`CycleFlushV2`, Enigma `TargetV3`, Bloque Stepper `20/40/25/50 bp` Post-`T0`, Paralisis `M4`)
### 4.1 `CycleFlushV2` Post-24h (`3` flushes, `BUG-04 w_base>0=True`)
| Arm:Tier | Elapsed | `w_base` | `theta` / `ratio` | `RC-02 minR` | Reds / Spared | RedCost / Fee | VL | Spared Net | vs Ref (`atFl -> EOF`) |
|---|---:|---:|---|---:|---|---|---:|---:|---|
| `M3CycleV2:Tier1000` | `35.46h` | `$1000` | `21%` / `20.97%` | `2097bp` | `2 / 3` | `$6.09` / `$0.15` | `$11.47` | `+$0.64` | `+$0.11 -> -$2.52` |
| `M3CycleV2:Tier2000` | `38.27h` | `$2000` | `24%` / `23.96%` | `2158bp` | `3 / 0` | `$12.25` / `$0.71` | `$19.43` | `+$0.00` | `+$0.42 -> -$9.29` |
| `M5HeavyCycleV2:Tier200` | `40.54h` | `$200` | `26%` / `25.91%` | `2592bp` | `2 / 1` | `$1.99` / `$0.07` | `$2.84` | `+$0.09` | `-$0.84 -> -$2.80` |
- **Lectura `CycleFlushV2`**: `4` `babies_spared` (`4` TP, `0` abierta, neto `+$0.73` -> `NET_HELPFUL`); post-flush vs Ref `-$14.31` (EOF `-$14.62`, VL `$33.74`, Fee `$0.93`).

### 4.2 Enigma `TargetV3 (+100bp)` — Balance Contable Exacto (`max_err = $0.0000`)
| Par (`4T`) | Fl | Pre-Flush | LegsDiff vs Ref | Post-Flush Div | **Total Delta** | RedCost / Fee | Rebote `market_1m` (`TP12%` / `$`) |
|---|---:|---:|---:|---:|---:|---:|---|
| `M3V3 - M3Ref` | 4 | +$5.52 | -$36.59 | -$38.92 | **-$70.00** | `$42.27` / `$1.44` | `16/16` (`100.0%`) / `+$44.60` |
| `M5V3 - M5Ref` | 4 | +$37.10 | -$30.56 | -$88.57 | **-$82.03** | `$65.24` / `$2.81` | `19/26` (`73.1%`) / `+$34.67` |
| **GRAND TOTAL** | 8 | +$42.62 | -$67.15 | -$127.49 | **-$152.03** | `$107.51` / `$4.25` | `35/42` (`83.3%`) / `+$79.26` |
- **Explicacion del Enigma**: Identidad exacta `pre_flush + legs_diff_vs_ref + post_flush_phase_div == total_delta` (`err=$0.0000`). `TargetV3` liquida patas rojas por `$107.51` (`fee=$4.25`): `35/42` (`83.3%`) rebotaron a TP (`+$79.26` perdidos) y la desincronizacion post-flush concentro divergencia en `DOTUSDT` (`M3V3:Tier1000` `-$25.58`, `M5V3:Tier1000` `-$25.35`, `M5V3:Tier2000` `-$44.74`).

### 4.3 Bloque Limpio Stepper `20/40/25/50 bp` `[T0..EOF]` (`16` Brazos `4T`) + Autopsia `M5Manual T2000` & Paralisis `M4`
| Arm (`M3/M5`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` | Arm (`M4`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `M3Ref` | 0 | +$40.36 | +$40.36 | $11.06 | $0.00 | `M4Ref` | 0 | -$31.87 | -$31.87 | $6.18 | $0.00 |
| `M3CycleV2` | 2 | +$18.72 | +$17.64 | $30.90 | $0.00 | `M4FortressV3` | 0 | -$44.51 | -$44.51 | $0.00 | $0.00 |
| `M3TargetV3` | 2 | -$37.92 | -$38.39 | $15.07 | $0.00 | `M4TargetV3` | 0 | -$44.54 | -$44.54 | $0.00 | $0.00 |
| `M3Target01` | 8 | -$32.55 | -$33.72 | $3.33 | $0.00 | `M4TargetV4` | 0 | -$44.56 | -$44.56 | $0.00 | $0.00 |
| `M3Manual` | 2 | -$1.97 | -$2.36 | $6.37 | $11.88 | `M4Target01` | 0 | -$96.45 | -$96.45 | $0.00 | $0.00 |
| `M5HeavyRef` | 0 | +$66.32 | +$66.32 | $13.37 | $0.00 | `M4Manual` | 0 | -$84.29 | -$84.29 | $0.00 | $16.26 |
| `M5HeavyCycleV2` | 1 | +$1.11 | +$1.09 | $2.84 | $0.00 | - | - | - | - | - | - |
| `M5HeavyTargetV3` | 4 | -$56.57 | -$57.69 | $16.56 | $0.00 | - | - | - | - | - | - |
| `M5HeavyTarget01` | 16 | +$1.60 | -$1.55 | $3.88 | $0.00 | - | - | - | - | - | - |
| `M5Manual` | 4 | +$11.88 | +$10.75 | $10.58 | $17.03 | - | - | - | - | - | - |
- **Autopsia Fria `M5Manual T2000` (`FORTUITOUS_PHASE_AND_PRE_T0_NOT_STRUCTURAL`)**: En `[T0..EOF]` **pierde `-$16.14` vs `M5HeavyRef T2000`** (`+$18.64` vs `+$34.78`; los 4 tiers pierden vs Ref: `T100 -$2.93`, `T200 -$5.55`, `T1000 -$29.82`, `T2000 -$16.14`). Su ventaja `+$33.30` vs `M5HeavyCycleV2` proviene **`95.51%`** de 2 simbolos por fase fortuita (`DOTUSDT` `+$47.28` + `DOGEUSDT` `-$15.48`) + ventaja pre-`T0` (`+$14.89`).
- **Paralisis `0/0` Ciclos en `M4` Post-`T0`**: `M4Manual` (`0` cyc, `-$84.29`, open uPnL `-$250.88`) anclado por `STRKUSDT` (`MAE 1284.0bp`, `RC-02` picos `$0.00..$0.04`); `M4Target01` (`0` cyc, `-$96.45`) sufrio `4` `L2A` post-`T0` (`-$89.98` drag) + anclas open (`-$180.38`, `RC-02` picos `$0.00..$0.20`).

## 5. `R3` Profundo (`STRKUSDT` Doble Latigazo, `33` `near_liq`, `M4Ref` Small vs Large, Ranking `23/23`)
- **Doble Latigazo `STRKUSDT` (`45` blackboxes `100%` 1:1)**: `12` liqs Short + `12` `near_liq` Short (Wave 1) + `21` `near_liq` Long (Wave 2); `17` cerradas (`-$787.74`) y **`16` abiertas sobrevivientes** en `M4F3/M4M/M4V3/M4V4` (`uPnL -$476.70`, `MAE max 1284.01bp`, `min dist_liq 6.60%`, actual `8.38%..10.01%`).
- **Microdinamica `1 Hz` + `BV-03B` + `BV-07-OI` + `BZ-01`**: Wave 1 Short (`sigma 137.94bp`, `rho 0.964`, `OFI +0.388`, `L1 min $0.59/$2.64`, `dOI -60m->trig +0.61%`, `liq->+15m -1.13%`, `px exc 17.36%`); Wave 2 Long (`sigma 200.23bp`, `rho 0.982`, `OFI -0.740`, `L1 min $1.64/$1.27`, `dOI -60m->trig -1.46%`, `trig->+15m +1.49%`). `BV-03B` med (`sigma15m=64.20bp`, `tfi10s=-0.620`, `er5m=0.133`, `btc_u=+1.13bp`, `same_l5=$8020`); `BZ-01` med (`>200bp=-195bp`, `>500bp=-269bp`).
- **`M4Ref` Small vs Large (`3.46%` vs `-5.97%`, gap `+9.43 pp`)**: Small (`$300`: `+$10.38`, `2` L2A, `6` L2B, `VL $6.18`) vs Large (`$3,000`: `-$179.11`, `6` L2A, `0` L2B). **`STRKUSDT` explica `+920.29 bp` (`97.6%` del gap)** via `6` L2A Large vs `2` Small (`-$224.34` vs `+$5.17`); 2do driver `PENDLEUSDT` (`+190.81 bp`, `20.2%`).

### 5.1 Auditoria `33` `PruneEmergency` (`L2A` + `L2B`) y Estres `L5` (`H43-09`)
| Accion | n | Edad (h) | MAE (bp) | `E0` ($) | `E1` ($) | `E2` ($) | Extra `E2` | Max `Clip/L5%` (`>100%`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `L2A` Emergency | 15 | 9.8 | 952.6 | -$392.45 | -$395.50 | **-$433.68** | `$38.18` | **`304.8%`** (`3`) |
| `L2B` Chronic | 18 | 25.8 | 717.0 | -$59.45 | -$59.86 | **-$59.86** | `$0.00` | **`6.2%`** (`0`) |
| **TOTAL** | 33 | 18.5 | 824.1 | -$451.90 | -$455.36 | **-$493.54** | `$38.18` | **`304.8%`** (`3`) |

### 5.2 Ranking Completo `23/23` Simbolos (`16` Brazos) & `UNIVERSE_18`
| Simbolo | Blk | Trades | Realizado | Open uPnL | **Total MTM** | Liq | L2A/B | nLiq | Med / Min L5 ($) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `STRKUSDT` | `M4+6` | 1,464 | -$800.47 | -$509.49 | **-$1309.96** | 12 | `15/0` | 33 | `4,944 / 87` |
| `SOLUSDT` | `M3` | 487 | +$38.48 | -$457.79 | **-$419.31** | 0 | `0/0` | 0 | `303,953 / 2,538` |
| `PENDLEUSDT` | `M4+6` | 380 | +$30.45 | -$277.36 | **-$246.91** | 0 | `0/0` | 0 | `309 / 28` |
| `DOTUSDT` | `M3` | 1,272 | +$36.42 | -$208.20 | **-$171.78** | 0 | `0/8` | 0 | `6,155 / 334` |
| `INJUSDT` | `M5+6` | 211 | -$43.59 | -$38.24 | **-$81.84** | 0 | `0/4` | 0 | `5,464 / 272` |
| `XLMUSDT` | `M3` | 315 | +$70.75 | -$129.73 | **-$58.98** | 0 | `0/0` | 0 | `296,286 / 72,037` |
| `ALGOUSDT` | `M4+6` | 1,089 | +$101.14 | -$142.34 | **-$41.20** | 0 | `0/2` | 0 | `191 / 22` |
| `DOGEUSDT` | `M3` | 1,097 | +$189.86 | -$218.66 | **-$28.80** | 0 | `0/0` | 0 | `96,109 / 7,211` |
| `APTUSDT` | `M5+6` | 207 | -$7.40 | -$11.72 | **-$19.11** | 0 | `0/2` | 0 | `19,254 / 2,363` |
| `OPUSDT` | `M5+6` | 349 | +$17.98 | -$29.05 | **-$11.07** | 0 | `0/0` | 0 | `3,681 / 113` |
| `1000PEPEUSDT` | `M4+6` | 409 | +$90.31 | -$93.74 | **-$3.43** | 0 | `0/0` | 0 | `89,825 / 8,721` |
| `LTCUSDT` | `M5+6` | 308 | +$13.74 | +$0.00 | **+$13.74** | 0 | `0/0` | 0 | `40,608 / 6,308` |
| `ADAUSDT` | `M3` | 187 | +$42.29 | +$0.00 | **+$42.29** | 0 | `0/0` | 0 | `417,654 / 118,003` |
| `HBARUSDT` | `M5+6` | 329 | +$51.55 | +$0.00 | **+$51.55** | 0 | `0/0` | 0 | `22,658 / 1,228` |
| `AVAXUSDT` | `M3` | 843 | +$93.37 | +$0.00 | **+$93.37** | 0 | `0/0` | 0 | `31,987 / 1,173` |
| `ENAUSDT` | `M4+6` | 1,000 | +$109.60 | -$12.26 | **+$97.33** | 0 | `0/2` | 0 | `616 / 30` |
| `SUIUSDT` | `M3` | 694 | +$99.63 | +$0.00 | **+$99.63** | 0 | `0/0` | 0 | `45,048 / 2,994` |
| `LINKUSDT` | `M3` | 1,170 | +$133.96 | -$17.61 | **+$116.35** | 0 | `0/0` | 0 | `24,689 / 1,363` |
| `EDENUSDT` | `M4+6` | 1,282 | +$202.63 | -$55.57 | **+$147.06** | 0 | `0/0` | 0 | `605 / 36` |
| `XRPUSDT` | `M3` | 1,096 | +$152.27 | +$0.00 | **+$152.27** | 0 | `0/0` | 0 | `114,351 / 29` |
| `NEARUSDT` | `M3` | 859 | +$163.50 | +$0.00 | **+$163.50** | 0 | `0/0` | 0 | `233,898 / 5,832` |
| `AAVEUSDT` | `M5+6` | 1,278 | +$196.98 | +$0.00 | **+$196.98** | 0 | `0/0` | 0 | `3,720 / 30` |
| `UNIUSDT` | `M3` | 1,409 | +$265.36 | +$0.00 | **+$265.36** | 0 | `0/0` | 0 | `30,509 / 1,474` |
- **Bloques & `UNIVERSE_18`**: `M3_11` `+$253.89` | `M5+6` `+$150.26` | `M4+6` `-$1357.10` | `UNIVERSE_18` con `STRK` **`-$906.23`** -> sin `STRK` **`+$403.73`** -> sin `STRK+PENDLE` **`+$650.64`** (`ALL_23=-$952.95`).

## 6. `R4` (`PA-01` `13,703` Falsos Abortos vs Seleccion Adversa + `PA-02` + `BC-01`)
| Motivo (`Tier100` `3` brazos) | n | `wf%` | Uncond `mo15` | Cond `wf_mo15` (`E0`) | `tp12%` | `mo>4%` | `mo<-4%` | `E1 / E2` (bp) | `E1` Boot CI95 | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `OracleToxic` | 8,313 | 49.28% | `+2.58` | **`-1.87`** | 6.49% | 16.52% | 35.64% | `-5.87 / -7.87` | `[-6.10,-5.64]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| `StaleBehindBbo` | 3,889 | 30.75% | `+4.20` | **`-1.58`** | 3.68% | 13.71% | 30.35% | `-5.58 / -7.58` | `[-5.92,-5.25]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| `AdverseQueueDepl` | 1,501 | 72.88% | `-0.33` | **`-2.53`** | 3.29% | 13.07% | 38.48% | `-6.53 / -8.53` | `[-6.93,-6.12]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| **GLOBAL** | 13,703 | 46.61% | `+2.72` | **`-1.93`** | 5.42% | 15.41% | 35.13% | `-5.93 / -7.93` | `[-6.11,-5.74]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
- **Relajaciones (`0/12` pasan) & Estratificacion**: `0/12` pasan `E1>0 & CI95_lo>0` (mejor `oracle_toxic_favorable_signed_u` `E1=-5.42bp`, `n_wf=882`). Paradoja incondicional (`+2.72bp`) vs condicional (`-1.93bp`) prueba seleccion adversa pura. `u_bps` D10 `wf=31.51%` (`wf_mo15=-1.61bp`), `q_ratio=0` `wf=76.19%` (`-2.46bp`), `wait_ms` `250-1000` `wf=59.44%` (`-1.93bp`).
- **`PA-02` & `BC-01`**: `PA-02` `249,443` `stale_entry_cancels` (`14.06/tr`) y `21,002` `post_only_rejects` (`1.18/tr`), escalando **`4.68x`** de `Tier100` (`0.444/tr`) a `Tier2000` (`2.079/tr`). `BC-01`: `203,494` `slot_veto_signal` (`158,510` `side_cap` + `44,984` `slot_cap`); zombis `>=8h` (`502` = **`2.83%`**) causan **`58.00%`** de `39,629,518` vetos (`>=1h`: `9.51%` -> `81.83%`). Costo oportunidad `>=8h`: banda `[1%..10%]` **`$199.43..$1994.29`**, empirico (`1.803%`) = **`$359.64`** (`$5.62/port`).

## 7. `R5` (Zombis Sin Censura Derecha, `BZ-02` `BreakevenDecay` + Simulacion 1-a-1 `Fondo 1/5` + `TID-02`)
### 7.1 Poblacion Unificada (`17,735` closed + `331` open = `18,066`) & `TID-02` Funding
| Cohorte | Closed | Open | Open% | Closed Net ($) | Open MTM ($) | **Unified MTM ($)** | Closed Mean | Unified Mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `<1h` | 16,049 | 8 | 0.05% | +$2579.51 | -$33.22 | **+$2546.29** | +$0.16 | +$0.16 |
| `1-4h` | 878 | 21 | 2.34% | -$163.73 | -$52.50 | **-$216.23** | -$0.19 | -$0.24 |
| `4-8h` | 306 | 0 | 0.00% | -$21.22 | +$0.00 | **-$21.22** | -$0.07 | -$0.07 |
| `8-24h` | 436 | 198 | 31.23% | -$1033.34 | -$886.56 | **-$1919.90** | -$2.37 | -$3.03 |
| `>=24h` | 66 | 104 | 61.18% | -$112.42 | -$1244.18 | **-$1356.60** | -$1.70 | -$7.98 |
| **TOTAL** | **17,735** | **331** | **1.83%** | **+$1248.80** | **-$2216.45** | **-$967.65** | - | - |
- **Censura Derecha & `TID-02`**: El cerrado `+$1248.80` oculta `-$2216.45` vivo (`>=24h` `61.18%` aun abierto; `>=8h` `502` cerrados `-$1145.75` + `302` vivos `-$2130.74` = `-$3276.49`). `TID-02` (`3,298` ev, neto `+$1.47`, sangria `$27.48`): `>=8h` concentra `$12.72` (**`46.29%`**; top: `EDENUSDT` `$5.31`, `UNIUSDT` `$3.21`, `XRPUSDT` `$3.06`, `XLMUSDT` `$2.64`).

### 7.2 `BZ-02` `BreakevenDecay` (`r=0.9984` `market_1m`; max BBO `302` open `>=8h` = `+16.78 bp`)
| Umbral `tau` | Early Closed | Open Rescued | False Cut% | `dEV E0 / E1 / E2` ($) | vs Actual `E1` | Slot-h Freed | Veredicto |
|---|---:|---:|---:|---|---:|---:|---|
| `+4.0bp` | 70 | **13** | 0.0% | `+$0.00 / +$0.00 / +$0.00` | +$79.10 | 250.06 | `BASELINE_V431` |
| `+2.0bp` | 92 | **13** | 100.0% | `-$7.95 / -$7.95 / -$9.79` | +$71.15 | 252.55 | `SCAR_LOCK_F12_F15` |
| `+0.0bp` | 106 | **13** | 100.0% | `-$15.28 / -$15.28 / -$17.21` | +$63.82 | 253.34 | `SCAR_LOCK_F12_F15` |
| `-2.0bp` | 160 | **13** | 100.0% | `-$37.29 / -$37.39 / -$42.73` | +$41.72 | 255.81 | `SCAR_LOCK_F12_F15` |
| `-5.0bp` | 209 | **13** | 100.0% | `-$65.58 / -$65.67 / -$73.50` | +$13.43 | 257.88 | `SCAR_LOCK_F12_F15` |
- **Dictamen `BZ-02`**: En `502/502` cerrados `>=8h`, `p50=+2.0bp`, `p90=+8.0bp`, `near_miss=74.90%`; en los `302` abiertos ningun trade supera `+16.78bp` (`p50=-135.5bp`), por lo que bajar `+4bp -> -5bp` rescata **`13` abiertos**, genera **`100%` false cuts** y destruye **`-$7.95..-$65.67`** (`SCAR_LOCK_F12_F15`).

### 7.3 Simulacion 1-a-1 `Fondo 1/5` (`vl_touched = $0.00`, `0/3` pasan `REJECT_R5_GATE`)
| Pool (`F1/5`) : Regla | Exec/Cand | `F1/5` Spent | `dE1` / `dE2` ($) | `BE Amp%` | `p_placebo` | Veredicto |
|---|---:|---:|---|---:|---:|---|
| `Manual($118.84):R5_A` | `24/25` | $21.08 | `-$9.37 / -$11.12` | 66.7% | `0.5874` | `REJECT_R5_GATE` |
| `Manual($118.84):R5_B` | `34/66` | $97.99 | `-$15.90 / -$18.49` | 70.6% | `0.1089` | `REJECT_R5_GATE` |
| `Manual($118.84):R5_C` | `15/70` | $81.98 | `-$20.77 / -$21.91` | 20.0% | `0.6254` | `REJECT_R5_GATE` |
| `RefShd($111.52):R5_A` | `49/50` | $31.34 | `-$12.45 / -$13.81` | 38.8% | `0.4426` | `REJECT_R5_GATE` |
| `RefShd($111.52):R5_B` | `32/68` | $64.83 | `-$21.98 / -$23.68` | 68.8% | `0.1838` | `REJECT_R5_GATE` |
| `RefShd($111.52):R5_C` | `19/87` | $58.98 | `-$15.82 / -$16.46` | 26.3% | `0.5265` | `REJECT_R5_GATE` |
| `Comb($230.36):R5_A` | `73/75` | $52.42 | `-$21.82 / -$24.93` | 47.9% | `0.5285` | `REJECT_R5_GATE` |
| `Comb($230.36):R5_B` | `66/134` | $162.82 | `-$37.88 / -$42.17` | 69.7% | `0.0819` | `REJECT_R5_GATE` |
| `Comb($230.36):R5_C` | `34/157` | $140.95 | `-$36.60 / -$38.37` | 23.5% | `0.6444` | `REJECT_R5_GATE` |

## 8. Sintesis Estadistica (`t_NW`, `H1/H2`, `LOSO`, Potencia) & Comandos Verbatim `72h / 168h / 336h`
### 8.1 Inferencia Global `17` Pares (`M_cum=344`, `t_crit=4.1806`, `lag=6`+auto, `N_boot=1000`, `block=60m`, `0/17` PASS)
| Par | Grp | `Delta MTM` | `t_NW6` | `t_auto` | Boot CI95 ($) | `H1 / H2` ($) | `ex-STRK` | LOSO (`worst`) | `h_req` | MDE `168h` |
|---|---|---:|---:|---:|---|---|---:|---|---:|---:|
| `M3T1-M3Ref` | `R2` | -$82.47 | `-2.45` | `-2.38` | `[-166,-11]` | `-23/-60` | -$82.47 | OK (`DOT`) | `265h` | `$276` |
| `M3M-M3Ref` | `R2` | -$36.22 | `-1.11` | `-1.11` | `[-100,+24]` | `-2/-35` | -$36.22 | OK (`SOL`) | `1293h` | `$267` |
| `M5T1-M5V2` | `R2` | -$45.28 | `-0.72` | `-0.72` | `[-177,+87]` | `-17/-28` | -$45.28 | OK (`DOGE`) | `3100h` | `$517` |
| `M5M-M5V2` | `R2` | +$4.07 | `+0.08` | `+0.08` | `[-104,+112]` | `+33/-29` | +$4.07 | FLIP (`DOT`) | `240.5kh` | `$409` |
| `M4T1-M4Ref` | `R2` | +$60.46 | `+0.42` | `+0.42` | `[-187,+331]` | `+101/-40` | -$92.50 | FLIP (`STRK`) | `8906h` | `$1170` |
| `M4T1-M4V3` | `R2` | +$134.74 | `+0.72` | `+0.72` | `[-165,+444]` | `+181/-47` | -$124.80 | FLIP (`STRK`) | `3089h` | `$1536` |
| `M4M-M4F3` | `R2` | +$188.08 | `+1.18` | `+1.17` | `[-71,+503]` | `+233/-45` | -$82.15 | FLIP (`STRK`) | `1154h` | `$1311` |
| `M4M-M4Ref` | `R2` | +$117.36 | `+0.63` | `+0.63` | `[-226,+439]` | `+156/-38` | -$49.79 | FLIP (`STRK`) | `4057h` | `$1534` |
| `M3V2-M3Ref` | `V2V3` | -$11.71 | `-0.40` | `-0.40` | `[-59,+34]` | `+1/-12` | -$11.71 | OK (`XLM`) | `9885h` | `$239` |
| `M3V3-M3Ref` | `V2V3` | -$70.00 | `-1.63` | `-1.61` | `[-161,+8]` | `+2/-72` | -$70.00 | OK (`DOT`) | `603h` | `$353` |
| `M5V2-M5Ref` | `V2V3` | -$24.34 | `-0.43` | `-0.43` | `[-146,+100]` | `-17/-7` | -$24.34 | FLIP (`DOT`) | `8617h` | `$464` |
| `M5V3-M5Ref` | `V2V3` | -$82.03 | `-1.12` | `-1.11` | `[-242,+72]` | `+26/-108` | -$82.03 | OK (`DOT`) | `1281h` | `$602` |
| `M5Ref-M3Ref` | `X_UNIV` | -$0.35 | `-0.00` | `-0.00` | `[-143,+141]` | `-27/+27` | -$0.35 | FLIP (`INJ`) | `91047.0kh` | `$685` |
| `M5V2-M3V2` | `X_UNIV` | -$12.99 | `-0.15` | `-0.15` | `[-180,+152]` | `-44/+31` | -$12.99 | FLIP (`DOT`) | `71.4kh` | `$712` |
| `M5V3-M3V3` | `X_UNIV` | -$12.38 | `-0.16` | `-0.17` | `[-140,+136]` | `-3/-9` | -$12.38 | FLIP (`DOT`) | `59.7kh` | `$620` |
| `M4Ref-M3Ref` | `X_UNIV` | -$217.80 | `-1.33` | `-1.34` | `[-515,+59]` | `-240/+22` | +$1.57 | FLIP (`STRK`) | `906h` | `$1345` |
| `M4F3-M3V2` | `X_UNIV` | -$276.81 | `-1.50` | `-1.50` | `[-592,+19]` | `-318/+41` | +$45.64 | FLIP (`STRK`) | `713h` | `$1516` |
- **Lectura de Potencia**: `0/17` cruzan `t_crit=4.1806` (`max|t_NW6|=2.4501` en `M3T1-M3Ref`); sensibilidad `ex-STRK`: `M4Ref-M3Ref` `-$217.80 -> +$1.57`, `M4F3-M3V2` `-$276.81 -> +$45.64`, `M4M-M4F3` `+$188.08 -> -$82.15`.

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
