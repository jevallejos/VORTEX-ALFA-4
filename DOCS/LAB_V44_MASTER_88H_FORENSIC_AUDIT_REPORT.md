# VORTEX-ALFA-4.4 — Auditoria Forense Maestra 360° (`88.79h`: R1+R2+R3+R4+R5)

> **Stage**: `STAGE1_EXPLORATORY_88H` | **Gate**: `PROHIBIDO PROMOVER A PRODUCCION < 168h` | **CANONICAL_SHA256**: `3af1a2967588cb94` (`3af1a2967588cb94d868c5021c447908a98dc325499812dc1297081112143bcb`) | **Schema**: `lab_v44_master42h_v1` | **run_id**: `v4_run_1798084901130496975` | **uptime_h**: `88.79h` | **pulse_seq**: `5,327` | **drift_e8**: `0` (`64/64`) | **truncated_tail**: `8` | **Cert**: `17/17 PASS`

## 1. Veredicto Frio 360° y Evolucion `19.35h -> 88.79h` (y `R1 17.05h -> 88.79h`)
- **Estatus Global**: `0/17` pares alcanzan `t_crit=4.1806` (`max|t_NW6|=2.3499` en `M3T1-M3Ref`, `max|t_auto|=2.2749`). Faltan `79.21h` para Gate ciego `168h` (`247.21h` para `336h`).

### 1.1 Matriz de Decision Fria `V4.4` (`R1..R5`)
| Linea | Estado | Evidencia Cuantitativa Exacta | Gate Ciego `>=168h/336h` |
|---|---|---|---|
| `R1_WIN_CEILINGS` | `SCAR_LOCK_FALSIFIED` | N_dedup=1233; run_10_20=-3.18bp (t=-6.60), tp_p8=-2.53bp (t=-7.03), cond_pass=0/6, L5_T2000>20%=24.4% [FALSADO_CONFIRMA_F07]. | Scar-lock F07: reopen only if blind >=168h E1>0, t_NW>=4.1806, >=1 conditional rule passes Holm+placebo+LOSO. |
| `R2_CYCLES_V2_V3_STEPPER` | `UNDERPOWERED_INCONCLUSIVE` | flushes=288 (CycleV2=3, spared=NET_HELPFUL), T0_clean=65.8h, V3_tp_rebound=92.9%; max|t_NW6|=2.35 (M3T1-M3Ref -87.53$), M4M-M4F3=+208.41$ (ex-STRK -101.55$). | Blind >=168h (rec 336h): ex-liq & ex-STRK t_NW(lag=6)>=4.1806, boot95!=0, H1/H2 same sign, LOSO all same sign, taker_fee/VL<=25%, drift=0. |
| `R3_UNIVERSES_STRK_L2A` | `ALIVE_EXPLORATORY_WAIT_168H` | M5Ref-M3Ref=-15.47$ (t6=-0.18), M4Ref-M3Ref=-300.99$ -> ex-STRK=+8.36$ (M4Ref STRK=-309.36$, M4Ref_Sm-Lg=+6.74pp); PruneEmg=45, Liqs=12. | Blind >=168h: Cross-Universe delta holds ex-STRK & 23/23 LOSO with t_NW>=4.1806; L2A net saved > false-positive cost. |
| `R4_PA01_QUEUE_ABORTS` | `SCAR_LOCK_FALSIFIED` | PA-01=16340 (would_fill=7462, mean_mo15=-1.94bp, E1=-5.94bp, relax=0/12); queue_abort=211987 (nonT100=0, zeroCxl=0, BC01_z>=8h=57.4%). | Blind >=168h: PA-01 would-fill counterfactual beats VIP0+spread by >=+2bp net across H1/H2 & LOSO; BUG-07 stays 100% Tier100. |
| `R5_ZOMBIES_BZ02_F15` | `SCAR_LOCK_FALSIFIED` | closed>=8h=541 (BZ-02=541/541, rescued=14, cand=0), open_zombies>=8h=315, Fondo1/5_live=$141.27, R5_gates=0/3. | Blind >=168h/336h: BZ-02 >=8h rule beats hold-to-TP net of taker+funding over >=100 closed zombies, H1/H2 & LOSO; Fondo 1/5 never drains VL. |

### 1.2 Evolucion Cuantitativa (`17.05h / 19.35h -> 88.79h`)
| Dimension | Baseline (`17.05h` R1 / `19.35h` R2) | Actual (`88.79h`) | Delta / Lectura Fria |
|---|---|---|---|
| Pulses / Uptime R2 | `1,161` / `19.35h` | `5,327` / `88.79h` | `+4,166` pulses (`+69.44h`) |
| Ciclos Globales / `CycleV2` | `241` / `0` | `288` / `3` (`M3:2, M5:1, M4:0`) | `+47` ciclos; `CycleV2` desbloqueado `>24h` |
| `R2` `max|t_NW|` Full / Ex-Liq | `1.5802` / `1.5802` | `2.2749` / `2.2749` | `+0.6947` (sigue `< 4.1806`) |
| `R1` `BG-01` raw / dedup | `1,476` / `238` | `4,928` / `1,233` | `+995` fisicos (`5.18x` muestra) |
| `R1` `run_10_20` / `tp_p8` E1 | `-3.26bp` (`t=-3.89`) / `-3.79bp` | `-3.18bp` (`t=-6.60`) / `-2.53bp` (`t=-7.03`) | Refuerza `FALSADO_CONFIRMA_F07` (`0/6` cond) |
| Cert Telemetria (`17` checks) | R2 frozen `17/17` | R2 frozen `14/17` vs Master **`17/17 PASS`** | `mod_a` corrige 3 falsos negativos del script congelado 19h |
- **Nota `14/17` R2 congelado vs `17/17 PASS` Master**: El script congelado 19h (calibrado `<24h`, `0` `CycleV2` y `0` sweeps Option A+) asumia (1) `reds+greens==open` sin `babies_spared` de `CycleFlushV2` (`KEEP_30M`), (2) `RC-02` sin la banda post-24h (`min <= realizable_equity - w_base <= peak`), y (3) `vault_locked_e8` presente en `latest_state.json` en `Ref` (omitido en `10` portafolios `Ref` tras `12` `vault_sweep`s Option A+). `mod_a` certifica **`17/17 PASS`** y **`64/64`** contabilidad `e8` exacta (`drift=0`).
- **Deriva 4-tier `19.35h -> 88.79h`**: `M3Ref` `+$45.49` (`+0c`), `M3CycleV2` `+$29.30` (`+2c`), `M5HeavyRef` `+$81.92` (`+0c`), `M5Manual` `+$17.85` (`+4c`), `M4Ref` `-$120.16` (`+0c`), `M4FortressV3` `-$49.98` (`+0c`), `M4Manual` `-$75.44` (`+2c`).

## 2. Salud `17/17`, Pendiente RSS (`eng`/`feed`), Disco e Higiene `T0`
- **Certificacion `17/17 PASS` (`drift_e8=0`, `64/64` exactos)**: `BUG-01` `100%` (`0` colisiones: `open_snap=125,412`, `markout=20,394`, `bg01=4,928`, `bb60s=56`, `liq=12`); `TID-02` `100%` (`funding=4,909`, `prune=1,426`); `LS-01` **`444`** abiertas (`5/5`); `BZ-02` `541/541`; `12` sweeps Option A+ `Ref`; `truncated_tail=8`, `corrupt_mid=0`, `dup_keys=0`.

### 2.1 Regresion OLS RSS (`n=5,722`, `RECONNECT=40`, `HEALTH=5,326`, `RSS_15M=355`)
| Proceso | Start->End (Max KiB) | Full (KiB/h, R^2) | H1 / H2 / Q4 (KiB/h) | H2/H1 | Proy 168h / 336h (H2 / Full MiB) | Diagnostico |
|---|---|---|---|---:|---|---|
| `engine_rss` | `5,604->11,812` (`11,956`) | `24.7` (`0.605`) | `62.0 / 7.8 / 12.3` | `0.125` | `12.14/13.45` / `13.41/17.51` | `FLAT_PLATEAU` |
| `feeder_rss` | `36,156->80,464` (`80,464`) | `287.2` (`0.717`) | `666.0 / 151.5 / 136.8` | `0.228` | `90.30/100.79` / `115.16/147.91` | `SUBLINEAR_DECELERATING_PLATEAU` |
| **Combinado** | `90.12 MiB` actuales | - | `MemoryHigh=832M / Max=1024M` | - | **`102.44`/`114.24`** / **`128.57`/`165.42`** | `safe168H2=True`, `safe336H2=True` |

### 2.2 Huella en Disco (`618.67 MiB`, `6.964 MiB/h`) vs `V4.3-J` (`1237.90 MiB/168h`)
| Categoria | Files | Rows | MiB | MiB/h | Proy 168h (MiB) | Proy 336h (MiB) | Share% |
|---|---:|---:|---:|---:|---:|---:|---:|
| `regime_1m.jsonl` | 16 | 85,232 | 309.05 | 3.481 | 584.78 | 1169.55 | 49.95% |
| `events.jsonl` | 16 | 596,454 | 147.69 | 1.663 | 279.45 | 558.91 | 23.87% |
| `market_1m.jsonl` | 1 | 5,327 | 80.38 | 0.905 | 152.10 | 304.20 | 12.99% |
| `trades.jsonl` | 16 | 20,427 | 47.98 | 0.540 | 90.79 | 181.58 | 7.76% |
| `open_snap_15m.jsonl` | 16 | 5,680 | 33.17 | 0.374 | 62.76 | 125.51 | 5.36% |
| `latest_state.json` | 1 | 1 | 0.41 | 0.000 | 0.41 | 0.41 | 0.07% |
| **TOTAL** | **66** | - | **618.67** | **6.964** | **1170.29** | **2340.17** | **100.00%** |
- **Delta vs `V4.3-J`**: `-67.61 MiB/168h` (`-5.46%`), sin bloat (`regime_1m` + `events` = `73.82%`).
- **Higiene Stepper `T0 = 2026-12-25T03:00:00.000000Z`**: `93` pre-`T0` (`91` `SetManualTarget` + `2` `ManualPositionClose`), **`0` post-`T0`**; ultimo cmd `2026-12-25T02:27:45.510361Z` (`-32m 14.5s`); targets `20/40/25/50 bp` (`match=True`) en `M3/M5/M4Manual`; ventana limpia `[T0..EOF] = 65.81h` (`hygiene_pass=True`).

## 3. `R1` Actualizado (`n = 4,928` raw / `1,233` dedup — `FALSADO_CONFIRMA_F07`)
| Metrica `R1` (`BG-01` Techos `TakeProfitSv`) | `17.05h` (`V4.3-J`) | Actual (`V4.3.1`) | Delta |
|---|---:|---:|---:|
| `raw_bg01_16arms` / `dedup_physical_exact` | `1,476` / `238` | **`4,928` / `1,233`** | `+3,452` / `+995` |
| `run_10_20` E1 (bps / `t_NW`) | `-3.261` / `-3.89` | **`-3.176` / `-6.60`** | `+0.085` / `-2.71` |
| `tp_p8` E1 (bps / `t_NW`) | `-3.785` / `-5.52` | **`-2.534` / `-7.03`** | `+1.251` / `-1.51` |
| Reglas condicionales (`Holm+Placebo`) | `0/6` | **`0/6`** | `0` candidatas |
| `L5` `Tier2000 >20%` share | `28.15%` | `24.41%` | `-3.74 pp` |
- **Dictamen `R1`**: `F07_CONFIRMED_UNCONDITIONAL: run_10_20 E1=-3.176bps (t=-6.60, CI95=[-4.081,-2.240]); tp_p8 E1=-2.534bps (t=-7.03, CI95=[-3.288,-1.865]).` | `inflation_16arms_vs_dedup=3.997x` (`raw_tp_all_tiers=19,321`, `canonical_3fam_dedup=560`); `verdict_changed=False` -> **`SCAR_LOCK_FALSIFIED` (`FALSADO_CONFIRMA_F07`)**.

## 4. `R2` Profundo (`CycleFlushV2`, Enigma `TargetV3`, Bloque Stepper `20/40/25/50 bp` Post-`T0`, Paralisis `M4`)
### 4.1 `CycleFlushV2` Post-24h (`3` flushes, `BUG-04 w_base>0=True`)
| Arm:Tier | Elapsed | `w_base` | `theta` / `ratio` | `RC-02 minR` | Reds / Spared | RedCost / Fee | VL | Spared Net | vs Ref (`atFl -> EOF`) |
|---|---:|---:|---|---:|---|---|---:|---:|---|
| `M3CycleV2:Tier1000` | `35.46h` | `$1000` | `21%` / `20.97%` | `2097bp` | `2 / 3` | `$6.09` / `$0.15` | `$11.47` | `+$0.64` | `+$0.11 -> -$0.94` |
| `M3CycleV2:Tier2000` | `38.27h` | `$2000` | `24%` / `23.96%` | `2158bp` | `3 / 0` | `$12.25` / `$0.71` | `$19.43` | `+$0.00` | `+$0.42 -> -$16.04` |
| `M5HeavyCycleV2:Tier200` | `40.54h` | `$200` | `26%` / `25.91%` | `2592bp` | `2 / 1` | `$1.99` / `$0.07` | `$2.84` | `+$0.09` | `-$0.84 -> -$3.25` |
- **Lectura `CycleFlushV2`**: `4` `babies_spared` (`4` TP, `0` abierta, neto `+$0.73` -> `NET_HELPFUL`); post-flush vs Ref `-$19.92` (EOF `-$20.23`, VL `$33.74`, Fee `$0.93`).

### 4.2 Enigma `TargetV3 (+100bp)` — Balance Contable Exacto (`max_err = $0.0000`)
| Par (`4T`) | Fl | Pre-Flush | LegsDiff vs Ref | Post-Flush Div | **Total Delta** | RedCost / Fee | Rebote `market_1m` (`TP12%` / `$`) |
|---|---:|---:|---:|---:|---:|---:|---|
| `M3V3 - M3Ref` | 4 | +$5.52 | -$36.59 | -$51.61 | **-$82.69** | `$42.27` / `$1.44` | `16/16` (`100.0%`) / `+$44.60` |
| `M5V3 - M5Ref` | 4 | +$37.10 | -$30.49 | -$94.93 | **-$88.32** | `$65.24` / `$2.81` | `23/26` (`88.5%`) / `+$48.83` |
| **GRAND TOTAL** | 8 | +$42.62 | -$67.08 | -$146.54 | **-$171.01** | `$107.51` / `$4.25` | `39/42` (`92.9%`) / `+$93.43` |
- **Explicacion del Enigma**: Identidad exacta `pre_flush + legs_diff_vs_ref + post_flush_phase_div == total_delta` (`err=$0.0000`). `TargetV3` liquida patas rojas por `$107.51` (`fee=$4.25`): `39/42` (`92.9%`) rebotaron a TP (`+$93.43` perdidos) y la desincronizacion post-flush concentro divergencia en `DOTUSDT` (`M3V3:Tier1000` `-$28.42`, `M5V3:Tier1000` `-$27.53`, `M5V3:Tier2000` `-$49.35`).

### 4.3 Bloque Limpio Stepper `20/40/25/50 bp` `[T0..EOF]` (`16` Brazos `4T`) + Autopsia `M5Manual T2000` & Paralisis `M4`
| Arm (`M3/M5`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` | Arm (`M4`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `M3Ref` | 0 | +$34.47 | +$34.47 | $33.58 | $0.00 | `M4Ref` | 0 | -$120.95 | -$120.95 | $6.18 | $0.00 |
| `M3CycleV2` | 2 | +$7.52 | +$6.44 | $30.90 | $0.00 | `M4FortressV3` | 0 | -$44.73 | -$44.73 | $0.00 | $0.00 |
| `M3TargetV3` | 2 | -$56.50 | -$56.97 | $15.07 | $0.00 | `M4TargetV3` | 0 | -$44.85 | -$44.85 | $0.00 | $0.00 |
| `M3Target01` | 8 | -$43.51 | -$44.68 | $3.33 | $0.00 | `M4TargetV4` | 0 | -$44.81 | -$44.81 | $0.00 | $0.00 |
| `M3Manual` | 2 | -$14.52 | -$14.91 | $6.37 | $17.13 | `M4Target01` | 0 | -$196.56 | -$196.56 | $0.00 | $0.00 |
| `M5HeavyRef` | 0 | +$45.31 | +$45.31 | $33.63 | $0.00 | `M4Manual` | 2 | -$64.19 | -$70.12 | $10.19 | $26.58 |
| `M5HeavyCycleV2` | 1 | -$14.35 | -$14.37 | $2.84 | $0.00 | - | - | - | - | - | - |
| `M5HeavyTargetV3` | 4 | -$83.88 | -$85.00 | $16.56 | $0.00 | - | - | - | - | - | - |
| `M5HeavyTarget01` | 16 | -$23.28 | -$26.43 | $3.88 | $0.00 | - | - | - | - | - | - |
| `M5Manual` | 4 | -$12.44 | -$13.56 | $10.58 | $23.26 | - | - | - | - | - | - |
- **Autopsia Fria `M5Manual T2000` (`FORTUITOUS_PHASE_AND_PRE_T0_NOT_STRUCTURAL`)**: En `[T0..EOF]` **pierde `-$16.34` vs `M5HeavyRef T2000`** (`+$5.87` vs `+$22.21`; los 4 tiers pierden vs Ref: `T100 -$2.81`, `T200 -$5.97`, `T1000 -$32.62`, `T2000 -$16.34`). Su ventaja `+$30.15` vs `M5HeavyCycleV2` proviene **`101.67%`** de 2 simbolos por fase fortuita (`DOTUSDT` `+$52.47` + `DOGEUSDT` `-$21.82`) + ventaja pre-`T0` (`+$14.89`).
- **Paralisis `2/0` Ciclos en `M4` Post-`T0`**: `M4Manual` (`2` cyc, `-$64.19`, open uPnL `-$204.48`) anclado por `STRKUSDT` (`MAE 1299.5bp`, `RC-02` picos `$0.00..$2.42`); `M4Target01` (`0` cyc, `-$196.56`) sufrio `8` `L2A` post-`T0` (`-$194.04` drag) + anclas open (`-$236.11`, `RC-02` picos `$0.00..$0.20`).

## 5. `R3` Profundo (`STRKUSDT` Doble Latigazo, `41` `near_liq`, `M4Ref` Small vs Large, Ranking `23/23`)
- **Doble Latigazo `STRKUSDT` (`56` blackboxes `100%` 1:1)**: `12` liqs Short + `20` `near_liq` Short (Wave 1) + `21` `near_liq` Long (Wave 2); `27` cerradas (`-$1011.04`) y **`17` abiertas sobrevivientes** en `M4F3/M4M/M4V3/M4V4` (`uPnL -$418.24`, `MAE max 1299.46bp`, `min dist_liq 6.45%`, actual `7.25%..9.58%`).
- **Microdinamica `1 Hz` + `BV-03B` + `BV-07-OI` + `BZ-01`**: Wave 1 Short (`sigma 137.94bp`, `rho 0.964`, `OFI +0.378`, `L1 min $0.59/$2.64`, `dOI -60m->trig +0.61%`, `liq->+15m -1.13%`, `px exc 17.36%`); Wave 2 Long (`sigma 200.23bp`, `rho 0.982`, `OFI -0.740`, `L1 min $1.64/$1.27`, `dOI -60m->trig -1.46%`, `trig->+15m +1.49%`). `BV-03B` med (`sigma15m=64.20bp`, `tfi10s=-0.620`, `er5m=0.407`, `btc_u=+1.13bp`, `same_l5=$11912`); `BZ-01` med (`>200bp=-172bp`, `>500bp=-269bp`).
- **`M4Ref` Small vs Large (`-1.69%` vs `-8.43%`, gap `+6.74 pp`)**: Small (`$300`: `-$5.06`, `4` L2A, `8` L2B, `VL $6.18`) vs Large (`$3,000`: `-$252.76`, `8` L2A, `0` L2B). **`STRKUSDT` explica `+786.10 bp` (`116.7%` del gap)** via `8` L2A Large vs `4` Small (`-$302.57` vs `-$6.67`); 2do driver `PENDLEUSDT` (`+153.87 bp`, `22.8%`).

### 5.1 Auditoria `45` `PruneEmergency` (`L2A` + `L2B`) y Estres `L5` (`H43-09`)
| Accion | n | Edad (h) | MAE (bp) | `E0` ($) | `E1` ($) | `E2` ($) | Extra `E2` | Max `Clip/L5%` (`>100%`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `L2A` Emergency | 23 | 9.5 | 950.9 | -$598.77 | -$602.14 | **-$645.39** | `$43.25` | **`304.8%`** (`7`) |
| `L2B` Chronic | 22 | 27.0 | 701.8 | -$66.29 | -$66.73 | **-$66.73** | `$0.00` | **`6.2%`** (`0`) |
| **TOTAL** | 45 | 18.0 | 829.1 | -$665.06 | -$668.87 | **-$712.12** | `$43.25` | **`304.8%`** (`7`) |

### 5.2 Ranking Completo `23/23` Simbolos (`16` Brazos) & `UNIVERSE_18`
| Simbolo | Blk | Trades | Realizado | Open uPnL | **Total MTM** | Liq | L2A/B | nLiq | Med / Min L5 ($) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `STRKUSDT` | `M4+6` | 1,805 | -$945.33 | -$552.28 | **-$1497.61** | 12 | `23/0` | 41 | `4,942 / 87` |
| `SOLUSDT` | `M3` | 490 | +$21.00 | -$311.43 | **-$290.43** | 0 | `0/0` | 0 | `341,656 / 2,538` |
| `DOTUSDT` | `M3` | 1,379 | +$51.51 | -$229.78 | **-$178.27** | 0 | `0/8` | 0 | `6,496 / 334` |
| `PENDLEUSDT` | `M4+6` | 397 | +$9.86 | -$179.27 | **-$169.41** | 0 | `0/0` | 0 | `297 / 28` |
| `XLMUSDT` | `M3` | 316 | +$62.85 | -$175.87 | **-$113.02** | 0 | `0/0` | 0 | `307,821 / 72,037` |
| `DOGEUSDT` | `M3` | 1,157 | +$197.65 | -$307.08 | **-$109.43** | 0 | `0/0` | 0 | `99,984 / 7,211` |
| `ALGOUSDT` | `M4+6` | 1,129 | +$98.61 | -$198.46 | **-$99.86** | 0 | `0/2` | 0 | `209 / 22` |
| `NEARUSDT` | `M3` | 1,036 | +$237.32 | -$329.14 | **-$91.82** | 0 | `0/0` | 0 | `238,209 / 5,832` |
| `APTUSDT` | `M5+6` | 241 | -$2.75 | -$85.28 | **-$88.03** | 0 | `0/4` | 0 | `20,005 / 2,363` |
| `INJUSDT` | `M5+6` | 244 | -$31.59 | -$34.87 | **-$66.46** | 0 | `0/4` | 0 | `6,082 / 272` |
| `1000PEPEUSDT` | `M4+6` | 437 | +$99.06 | -$135.12 | **-$36.06** | 0 | `0/2` | 0 | `90,279 / 2,387` |
| `OPUSDT` | `M5+6` | 356 | +$18.97 | -$46.36 | **-$27.39** | 0 | `0/0` | 0 | `4,148 / 113` |
| `LTCUSDT` | `M5+6` | 383 | +$19.25 | +$0.00 | **+$19.25** | 0 | `0/0` | 0 | `40,993 / 3,199` |
| `HBARUSDT` | `M5+6` | 391 | +$61.24 | -$26.15 | **+$35.09** | 0 | `0/0` | 0 | `23,323 / 1,228` |
| `ADAUSDT` | `M3` | 187 | +$42.29 | +$0.00 | **+$42.29** | 0 | `0/0` | 0 | `431,771 / 118,003` |
| `ENAUSDT` | `M4+6` | 1,097 | +$122.88 | -$71.56 | **+$51.32** | 0 | `0/2` | 0 | `753 / 30` |
| `SUIUSDT` | `M3` | 770 | +$111.10 | -$52.51 | **+$58.59** | 0 | `0/0` | 0 | `47,320 / 2,994` |
| `AVAXUSDT` | `M3` | 1,015 | +$113.77 | -$0.07 | **+$113.70** | 0 | `0/0` | 0 | `33,453 / 1,173` |
| `LINKUSDT` | `M3` | 1,243 | +$162.66 | -$22.79 | **+$139.88** | 0 | `0/0` | 0 | `26,783 / 1,363` |
| `XRPUSDT` | `M3` | 1,250 | +$190.43 | +$0.00 | **+$190.43** | 0 | `0/0` | 0 | `132,917 / 29` |
| `AAVEUSDT` | `M5+6` | 1,446 | +$219.73 | -$0.34 | **+$219.40** | 0 | `0/0` | 0 | `4,205 / 30` |
| `EDENUSDT` | `M4+6` | 1,619 | +$240.45 | -$20.08 | **+$220.36** | 0 | `0/0` | 3 | `587 / 36` |
| `UNIUSDT` | `M3` | 2,039 | +$388.26 | -$0.49 | **+$387.77** | 0 | `0/0` | 0 | `29,346 / 1,474` |
- **Bloques & `UNIVERSE_18`**: `M3_11` `+$149.71` | `M5+6` `+$91.86` | `M4+6` `-$1531.25` | `UNIVERSE_18` con `STRK` **`-$1162.15`** -> sin `STRK` **`+$335.46`** -> sin `STRK+PENDLE` **`+$504.87`** (`ALL_23=-$1289.68`).

## 6. `R4` (`PA-01` `16,340` Falsos Abortos vs Seleccion Adversa + `PA-02` + `BC-01`)
| Motivo (`Tier100` `3` brazos) | n | `wf%` | Uncond `mo15` | Cond `wf_mo15` (`E0`) | `tp12%` | `mo>4%` | `mo<-4%` | `E1 / E2` (bp) | `E1` Boot CI95 | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `OracleToxic` | 9,916 | 48.31% | `+2.56` | **`-1.89`** | 6.30% | 16.03% | 35.72% | `-5.89 / -7.89` | `[-6.11,-5.67]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| `StaleBehindBbo` | 4,662 | 30.09% | `+4.31` | **`-1.64`** | 3.49% | 13.33% | 30.43% | `-5.64 / -7.64` | `[-5.94,-5.33]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| `AdverseQueueDepl` | 1,762 | 72.02% | `-0.27` | **`-2.47`** | 3.15% | 13.40% | 37.59% | `-6.47 / -8.47` | `[-6.85,-6.09]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
| **GLOBAL** | 16,340 | 45.67% | `+2.75` | **`-1.94`** | 5.24% | 15.08% | 35.04% | `-5.94 / -7.94` | `[-6.09,-5.78]` | `SCAR_LOCK_PROTECTIVE_ABORT` |
- **Relajaciones (`0/12` pasan) & Estratificacion**: `0/12` pasan `E1>0 & CI95_lo>0` (mejor `oracle_toxic_favorable_signed_u` `E1=-5.50bp`, `n_wf=1,065`). Paradoja incondicional (`+2.75bp`) vs condicional (`-1.94bp`) prueba seleccion adversa pura. `u_bps` D10 `wf=30.35%` (`wf_mo15=-1.88bp`), `q_ratio=0` `wf=75.19%` (`-2.52bp`), `wait_ms` `250-1000` `wf=58.71%` (`-1.93bp`).
- **`PA-02` & `BC-01`**: `PA-02` `290,468` `stale_entry_cancels` (`14.24/tr`) y `23,170` `post_only_rejects` (`1.14/tr`), escalando **`4.63x`** de `Tier100` (`0.430/tr`) a `Tier2000` (`1.993/tr`). `BC-01`: `244,232` `slot_veto_signal` (`189,928` `side_cap` + `54,304` `slot_cap`); zombis `>=8h` (`541` = **`2.65%`**) causan **`57.43%`** de `42,310,645` vetos (`>=1h`: `10.28%` -> `82.01%`). Costo oportunidad `>=8h`: banda `[1%..10%]` **`$243.78..$2437.80`**, empirico (`1.795%`) = **`$437.66`** (`$6.84/port`).

## 7. `R5` (Zombis Sin Censura Derecha, `BZ-02` `BreakevenDecay` + Simulacion 1-a-1 `Fondo 1/5` + `TID-02`)
### 7.1 Poblacion Unificada (`20,427` closed + `444` open = `20,871`) & `TID-02` Funding
| Cohorte | Closed | Open | Open% | Closed Net ($) | Open MTM ($) | **Unified MTM ($)** | Closed Mean | Unified Mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `<1h` | 18,327 | 4 | 0.02% | +$3003.89 | -$7.57 | **+$2996.32** | +$0.16 | +$0.16 |
| `1-4h` | 1,103 | 23 | 2.04% | -$119.97 | -$56.76 | **-$176.73** | -$0.11 | -$0.16 |
| `4-8h` | 456 | 102 | 18.28% | +$25.05 | -$434.31 | **-$409.26** | +$0.05 | -$0.73 |
| `8-24h` | 464 | 28 | 5.69% | -$1228.95 | -$217.27 | **-$1446.22** | -$2.65 | -$2.94 |
| `>=24h` | 77 | 287 | 78.85% | -$190.79 | -$2080.31 | **-$2271.10** | -$2.48 | -$6.24 |
| **TOTAL** | **20,427** | **444** | **2.13%** | **+$1489.23** | **-$2796.22** | **-$1306.99** | - | - |
- **Censura Derecha & `TID-02`**: El cerrado `+$1489.23` oculta `-$2796.22` vivo (`>=24h` `78.85%` aun abierto; `>=8h` `541` cerrados `-$1419.74` + `315` vivos `-$2297.58` = `-$3717.32`). `TID-02` (`4,909` ev, neto `-$2.03`, sangria `$34.18`): `>=8h` concentra `$14.44` (**`42.25%`**; top: `EDENUSDT` `$6.46`, `NEARUSDT` `$5.23`, `UNIUSDT` `$3.96`, `XRPUSDT` `$3.06`).

### 7.2 `BZ-02` `BreakevenDecay` (`r=0.9979` `market_1m`; max BBO `315` open `>=8h` = `+21.72 bp`)
| Umbral `tau` | Early Closed | Open Rescued | False Cut% | `dEV E0 / E1 / E2` ($) | vs Actual `E1` | Slot-h Freed | Veredicto |
|---|---:|---:|---:|---|---:|---:|---|
| `+4.0bp` | 89 | **14** | 0.0% | `+$0.00 / +$0.00 / +$0.00` | +$121.90 | 628.95 | `BASELINE_V431` |
| `+2.0bp` | 111 | **14** | 100.0% | `-$9.31 / -$9.31 / -$11.15` | +$112.58 | 631.45 | `SCAR_LOCK_F12_F15` |
| `+0.0bp` | 125 | **14** | 100.0% | `-$18.00 / -$18.07 / -$20.00` | +$103.83 | 654.17 | `SCAR_LOCK_F12_F15` |
| `-2.0bp` | 179 | **14** | 100.0% | `-$41.38 / -$41.54 / -$46.88` | +$80.36 | 656.64 | `SCAR_LOCK_F12_F15` |
| `-5.0bp` | 232 | **14** | 100.0% | `-$74.33 / -$74.49 / -$82.85` | +$47.41 | 658.97 | `SCAR_LOCK_F12_F15` |
- **Dictamen `BZ-02`**: En `541/541` cerrados `>=8h`, `p50=+2.0bp`, `p90=+8.0bp`, `near_miss=73.94%`; en los `315` abiertos ningun trade supera `+21.72bp` (`p50=-79.2bp`), por lo que bajar `+4bp -> -5bp` rescata **`14` abiertos**, genera **`100%` false cuts** y destruye **`-$9.31..-$74.49`** (`SCAR_LOCK_F12_F15`).

### 7.3 Simulacion 1-a-1 `Fondo 1/5` (`vl_touched = $0.00`, `0/3` pasan `REJECT_R5_GATE`)
| Pool (`F1/5`) : Regla | Exec/Cand | `F1/5` Spent | `dE1` / `dE2` ($) | `BE Amp%` | `p_placebo` | Veredicto |
|---|---:|---:|---|---:|---:|---|
| `Manual($139.91):R5_A` | `28/29` | $25.89 | `-$8.79 / -$10.89` | 67.9% | `0.4755` | `REJECT_R5_GATE` |
| `Manual($139.91):R5_B` | `38/63` | $109.97 | `-$48.95 / -$51.81` | 71.1% | `0.9241` | `REJECT_R5_GATE` |
| `Manual($139.91):R5_C` | `16/100` | $82.93 | `-$6.06 / -$7.21` | 18.8% | `0.3197` | `REJECT_R5_GATE` |
| `RefShd($133.78):R5_A` | `62/63` | $33.82 | `-$10.24 / -$11.68` | 33.9% | `0.5075` | `REJECT_R5_GATE` |
| `RefShd($133.78):R5_B` | `34/70` | $86.01 | `+$42.48 / +$40.39` | 64.7% | `0.1718` | `REJECT_R5_GATE` |
| `RefShd($133.78):R5_C` | `23/118` | $65.98 | `-$1.63 / -$2.31` | 21.7% | `0.4256` | `REJECT_R5_GATE` |
| `Comb($273.69):R5_A` | `90/92` | $59.71 | `-$19.03 / -$22.56` | 44.4% | `0.4625` | `REJECT_R5_GATE` |
| `Comb($273.69):R5_B` | `72/133` | $195.97 | `-$6.47 / -$11.42` | 68.1% | `0.4675` | `REJECT_R5_GATE` |
| `Comb($273.69):R5_C` | `39/218` | $148.91 | `-$7.69 / -$9.51` | 20.5% | `0.3417` | `REJECT_R5_GATE` |

## 8. Sintesis Estadistica (`t_NW`, `H1/H2`, `LOSO`, Potencia) & Comandos Verbatim `72h / 168h / 336h`
### 8.1 Inferencia Global `17` Pares (`M_cum=344`, `t_crit=4.1806`, `lag=6`+auto, `N_boot=1000`, `block=60m`, `0/17` PASS)
| Par | Grp | `Delta MTM` | `t_NW6` | `t_auto` | Boot CI95 ($) | `H1 / H2` ($) | `ex-STRK` | LOSO (`worst`) | `h_req` | MDE `168h` |
|---|---|---:|---:|---:|---|---|---:|---|---:|---:|
| `M3T1-M3Ref` | `R2` | -$87.53 | `-2.35` | `-2.27` | `[-180,-9]` | `-57/-30` | -$87.53 | OK (`DOT`) | `406h` | `$257` |
| `M3M-M3Ref` | `R2` | -$42.88 | `-1.18` | `-1.18` | `[-116,+22]` | `-30/-13` | -$42.88 | OK (`SOL`) | `1608h` | `$251` |
| `M5T1-M5V2` | `R2` | -$54.70 | `-0.70` | `-0.70` | `[-209,+86]` | `-25/-30` | -$54.70 | OK (`DOGE`) | `4548h` | `$539` |
| `M5M-M5V2` | `R2` | -$4.78 | `-0.07` | `-0.07` | `[-137,+117]` | `+22/-27` | -$4.78 | FLIP (`DOGE`) | `420.7kh` | `$453` |
| `M4T1-M4Ref` | `R2` | +$49.43 | `+0.33` | `+0.34` | `[-204,+332]` | `+52/-3` | -$105.49 | FLIP (`STRK`) | `20.0kh` | `$1020` |
| `M4T1-M4V3` | `R2` | +$34.93 | `+0.15` | `+0.16` | `[-371,+432]` | `+74/-39` | -$148.46 | FLIP (`STRK`) | `94.0kh` | `$1563` |
| `M4M-M4F3` | `R2` | +$208.41 | `+1.26` | `+1.25` | `[-71,+517]` | `+188/+21` | -$101.55 | FLIP (`STRK`) | `1417h` | `$1145` |
| `M4M-M4Ref` | `R2` | +$226.54 | `+1.00` | `+1.01` | `[-180,+677]` | `+169/+57` | -$58.47 | FLIP (`STRK`) | `2234h` | `$1563` |
| `M3V2-M3Ref` | `V2V3` | -$17.01 | `-0.52` | `-0.52` | `[-72,+38]` | `-8/-9` | -$17.01 | OK (`XLM`) | `8400h` | `$228` |
| `M3V3-M3Ref` | `V2V3` | -$82.69 | `-1.68` | `-1.66` | `[-185,+18]` | `-42/-41` | -$82.69 | OK (`DOT`) | `792h` | `$340` |
| `M5V2-M5Ref` | `V2V3` | -$18.79 | `-0.27` | `-0.27` | `[-159,+126]` | `-34/+15` | -$18.79 | FLIP (`DOT`) | `29.7kh` | `$473` |
| `M5V3-M5Ref` | `V2V3` | -$88.32 | `-1.13` | `-1.12` | `[-240,+74]` | `-42/-47` | -$88.32 | OK (`DOT`) | `1766h` | `$542` |
| `M5Ref-M3Ref` | `X_UNIV` | -$15.47 | `-0.18` | `-0.18` | `[-163,+140]` | `-0/-15` | -$15.47 | FLIP (`APT`) | `72.2kh` | `$607` |
| `M5V2-M3V2` | `X_UNIV` | -$17.25 | `-0.18` | `-0.18` | `[-192,+156]` | `-27/+10` | -$17.25 | FLIP (`DOT`) | `66.6kh` | `$650` |
| `M5V3-M3V3` | `X_UNIV` | -$21.10 | `-0.26` | `-0.26` | `[-177,+139]` | `-0/-21` | -$21.10 | FLIP (`DOT`) | `32.9kh` | `$558` |
| `M4Ref-M3Ref` | `X_UNIV` | -$300.99 | `-1.66` | `-1.68` | `[-631,+4]` | `-231/-70` | +$8.36 | FLIP (`STRK`) | `810h` | `$1251` |
| `M4F3-M3V2` | `X_UNIV` | -$265.84 | `-1.26` | `-1.27` | `[-649,+99]` | `-242/-24` | +$68.46 | FLIP (`STRK`) | `1405h` | `$1455` |
- **Lectura de Potencia**: `0/17` cruzan `t_crit=4.1806` (`max|t_NW6|=2.3499` en `M3T1-M3Ref`); sensibilidad `ex-STRK`: `M4Ref-M3Ref` `-$300.99 -> +$8.36`, `M4F3-M3V2` `-$265.84 -> +$68.46`, `M4M-M4F3` `+$208.41 -> -$101.55`.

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
