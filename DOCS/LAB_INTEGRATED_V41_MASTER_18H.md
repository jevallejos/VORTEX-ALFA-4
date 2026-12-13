# VORTEX-ALFA-4 — Laboratorio Maestro Integrado de Ablación V4.1 (`18.05 h`)

> **Estado**: Investigación Offline SCAR-LOCK (`0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py` ni scripts previos en `scripts/research/`) | **Script Congelado**: [`scripts/research/lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) (`182,155` B, Python 3.12 stdlib pura, `0` red, UTF-8 sin BOM, LF) | **Determinismo**: `SHA-256 = 81785ce7ef565bd3695fe1f3c3ec6ea04c1f0a70687a73a22056486d8bd760ff` (`95,368` B, `808` líneas, idéntico en 2 corridas de `52.51 s` y `50.81 s`) | **`--self-test`**: `8/8` suites `PASS` (`drift_e8 == 0`) | **Snapshot**: [`data_local/audit_v4_18h/`](../data_local/audit_v4_18h) (`run_id = v4_run_1796971295642423523`, `pulse_seq = 1083`, `obs_h = 18.0501 h`, `164,831,136` eventos, `global_drift_e8 = 0`, `bad_lines = 0`)

---

## 1. Veredicto Ejecutivo Integrado y Separación Epistémica

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA (PROHIBIDO MEZCLAR REAL CON SINTÉTICO)**:
> - **`[EMPIRICAL_REAL 0..18.05h]`**: Mediciones causales directas sobre los 9 baúles en `data_local/audit_v4_18h/vault_v4_168h/` (`9,253` trades cerrados, `208` posiciones abiertas, paridad `100.0%` con `markout_update`, `V1 == V2 == V3` en `LOCKED_24H`, reconstrucción estrictamente causal `ts_ns <= t` sin listas negras por símbolo).
> - **`[BOUNDED_EV_MODEL]`**: Para `g_sweet`, `BELL_MAKER_TP` y `M3_Ref` (sin cinta cruda L2 ni telemetría continua `post_close_update`), **no** se simula un backtest FIFO exacto; se reportan cotas discretas de 4 puntos (`+1s/+5s/+15s/+60s`): `Hit_4pt_LB = 1 iff max(mk1,mk5,mk15,mk60) >= delta_tp`, `Hit_60s`, `Miss_Neg60`, `Miss_Mean60` y rango de EV `[Pesimista / Base / Optimista]` en `bps` y `$`.
> - **`[SYNTHETIC_CONTINUATION 18.05..72.00h]`**: Toda proyección posterior a `pulse_seq = 1083` (`S1..S4` + `BOOT_EMP_200`, `seed = 42`, aritmética entera exacta `i128 E8`, `assert drift_e8 == 0`) es una continuación sintética calibrada y **NO constituye evidencia OOS real**. Al ejecutar el script congelado con `--snapshot-dir data_local/audit_v4_72h` (`obs_h >= 72.0h`), la rama sintética se omite automáticamente.

### 1.1 Matriz Maestra de Veredictos y Falsación Activa (5 Capas)

| Capa / Módulo Evaluado | Ámbito Epistémico | Veredicto SCAR-LOCK | Evidencia Cuantitativa Exacta |
|---|---|---|---|
| **Capa 0 — Snapshot `18.05h` y Paridad `V1==V2==V3`** | `[EMPIRICAL_REAL]` | **`VALIDADO (ÍNTEGRO)`** | `9,253/9,253` trades paridad `100%` con `markout_update`; `drift_e8 = 0`; `bad_lines = 0`; `V1==V2==V3` byte-idénticos en `LOCKED_24H` (`9,747` registros/familia). Entre `15.67h (p=940)` y `18.05h (p=1083)` hubo `+2` `PruneEmergency` en `M4_Ref` y `0` nuevas liquidaciones. |
| **Capa 1a — `BELL_MAKER_TP` (Control Negativo)** | `[BOUNDED_EV_MODEL]` | **`FALSADO`** | Rebote en N a `21–22 bps` para `sig60 >= 35`; `Miss_Mean60 = -38.98` a `-65.29 bps` en alta volatilidad. **Agg Base EV agregado en 4 brazos**: **`-$30.82`** (`Pess -$220.88`, `Opt +$137.47`). |
| **Capa 1b — `g_sweet` (`d=2, 3, 4` sin rebote N)** | `[BOUNDED_EV_MODEL]` | **`CONDICIONADO A post_close_update`** | Rebote cero verificado (`0.00 bps` para `sig60 >= 25.0`). Sobre `n_bumped = 1,027` trades en 4 brazos: `d=3` Base **`+$1.96`** (`Pess -$18.16`, `Opt +$17.24`); `d=4` Base **`+$8.55`** (`Pess -$12.15`, `Opt +$24.23`). Hallazgo crítico: la cola de transición `0.60 <= |s| < 0.62` (`17–20` trades/brazo) pierde `-$0.91..-1.38` Base (`MissM60 = -33.42..-45.57 bps`), mientras `sig<25 & |s|<0.60` rinde `+$6.26` (`d=3`) / `+$12.82` (`d=4`) Base; sin embargo `Pess < 0`, por lo que requiere medición viva con `post_close_update`. |
| **Capa 1c — `M3_Ref` (`STANDARD_12`) In-Place** | `[EMPIRICAL_REAL]` + `[BOUNDED_EV_MODEL]` | **`FALSADO / NO-GO (CONGELAR)`** | `mk60` cae a **`+0.31 bps`** (`trim5 = -0.09 bps`; `Control2000 = -0.32 bps`), zombis abiertos escalan de `3 (-$7.27)` en `15.65h` a **`17 (-$28.11)`** frente a `+$39.18` neto realizado, `Control2000 fill_ratio = 0.736`. Con `g_sweet(d=3)`: `Pess = -$2.18`, `Base = +$0.54`, `Opt = +$2.64`. Mantener congelado como control experimental. |
| **Capa 2a — `P1 (sigma_60s <= 60)` Pre-Entrada** | `[EMPIRICAL_REAL]` | **`GO (BASELINE SÓLIDO)`** | Evita **`40/40 (100%)`** catastróficos y **`6/6`** liquidaciones en 4 brazos; **`MTM_d = +$195.70`** (`Real_d = +$183.64`, `TP_Sac = 31.3%`). **Supera ambos pliegues LOSO** (`Ex-EDEN`: `30/30, +$183.71`; `Ex-RIVER`: `10/10, +$29.91`). |
| **Capa 2b — `P2 (M2_0m k=0.30, Pe=0.50, Ps=0.40)`** | `[EMPIRICAL_REAL]` | **`CONDICIONADO A BARRAS 1m DENSAS`** | Mayor `MTM_d` agregado (**`+$215.43`**, `TP_Sac = 30.8%`), pero cae a **`38/40` Cat**: pierde las 2 nuevas emergencias de `M4_Ref` (`EDENUSDT Long @ 17.364h`, `has_1m = False`, `P_0 = 0.3170 < 0.40`). En subconjunto con cobertura 1m (`56.6%` items): `32/32` Cat, `MTM_d = +$84.33` vs `P1 +$73.62`. |
| **Capa 2c — Híbridos `P3a / P3b / P3c`** | `[EMPIRICAL_REAL]` | **`FALSADO`** | `P3a (sig<=60 & P2)`: `40/40` Cat pero sacrifica `34.6%` TPs y cae a `MTM_d = +$173.30` (**`-$22.40` vs `P1`**). `P3b (70 & P2)` y `P3c (80 & P2)` fallan las 2 emergencias nuevas (`38/40`) y pierden `MTM_d` frente a `P2` (`+$188.49` / `+$199.59` vs `+$215.43`). |
| **Capa 2d — Híbrido `P3d` (`sig>60 & (Pl>=0.20 | P0>=0.25) OR M2_0m`)** | `[EMPIRICAL_REAL]` | **`FALSADO EN LOSO Ex-EDEN / CONDICIONADO A 72H`** | En muestra completa recupera **`40/40`** Cat y supera ligeramente a `P1` (**`+$196.76` vs `+$195.70`**, `+$1.06`; `M1_CycleV1 C2 -$45.66` vs `-$49.76`), pero **falla LOSO `Ex-EDEN -> EDEN`** (`MTM_d = +$167.21` vs `P1 +$183.71`, `-16.50$`; también falla grid `LOSO_P3`: `28/30`, `+$171.37`) al pasar solo `Ex-RIVER -> RIVER` (`+$33.70` vs `+$29.91`). |
| **Capa 3 — `Q3 (ELASTIC_POST_LIQ_LOCK)`** | `[EMPIRICAL_REAL]` | **`FALSADO (EN FORMULACIÓN ACTUAL)`** | En `0..18.05h`, **`Q3 == Q2` idénticamente** en los 4 brazos: picos de `sp_byb > 4.0` cortan la racha consecutiva de `20m` para `-d_liq` (`max_streak = 16m EDEN / 3m RIVER`). En `M1_Ref` gana solo `+$0.42` (`80.3h` lock) vs `+$25.91` del fijo simple `Q1a(6h)` (`36.0h` lock); en `Cycle` aislado (disparo tardío) degrada `-$23.56` (`M1_CycleV1`) y `-$9.23` (`M4_CycleV1`). Acoplado sobre `L1(P1/P3d)`: aporta **`$0.00`** marginal (`0` disparos); con `1` liq escapada de `L1`, `Q3` aporta marginal negativo (`-$33.53` / `-$20.01`). |
| **Capa 4a — Inmunidad de Bebés (`<30m & uPnL > -250bp`)** | `[EMPIRICAL_REAL]` + `[SYNTHETIC_CONTINUATION]` | **`GO (VALIDADO)`** | Empírico `[8.0h..17.0h]`: **`83.3%` TP** (`75/90`, `+$10.35`, `0` liqs) en `M1_CycleV1` y **`90.1%` TP** (`100/111`, `+$19.96`, `0` liqs) en `M4_CycleV1`; el tope `-250 bps` captura `16` y `12` fast-crashes `<30m` (hasta `1041.5 bps` MAE). Reduce `r_all -> r_mature` `-0.83..-1.94 pp` medio (`-1.13..-4.80 pp` al corte). Sintético `ON-OFF`: mejora `E_MTM$` y reduce limbo en `S2`, `S3` (baja `Decap%` Bloque B de `33.3% -> 16.7%`), `S4` (`Blk B`) y `BOOT_EMP_200` (`+$1.35..+$3.48`). |
| **Capa 4b — `NET_50_50 + Carve-Out` vs `GROSS_50_HWM`** | `[SYNTHETIC_CONTINUATION]` | **`GO`** | En `S3_ONE_LIQ_PER_DAY` recorta `Decap%` de `66.7%–83.3%` a **`16.7%`** y suma **`+$34.47`** en `Cvx24`; en `S2` reduce limbo en **`-27.0h`** (`42.3h -> 15.3h`); en `BOOT_EMP_200` baja limbo `-24.5h` (`90.0h -> 65.5h`) con peaje `-$7.37` por amortización de deuda previa al Vault. |
| **Capa 4c — Piso `18h` (`@18h`) vs Piso `24h` (`@24h`) y `V2-Convex24`** | `[SYNTHETIC_CONTINUATION]` | **`@18h FALSADO` / `V2-Convex24 GO CONDICIONADO`** | `V2-Convex24` vence a `V2-Convex18` en `S1 (+$19.18)`, `S2 (+$5.66)`, `S4 (+$20.03)` y `BOOT_EMP_200 (+$5.60)` (`S3` cede solo `-$2.35`). En Bloque B + Baby ON, `V2-Convex24` supera a `V2@24h` (`S1 +$18.59`, `S4 +$27.22`, `BOOT_EMP +$0.59`) y compite en empate técnico con `V1@24h` (`+$12.78` en `S4`, `-$2.00` y `+20.7h` limbo en `BOOT_EMP_200`). |
| **Capa 5 — Escalera Integrada `L0 -> L4`** | `[EMPIRICAL_REAL]` + `[SYNTHETIC_CONTINUATION]` | **`SINERGIA P3d/P1 + L4 VALIDADA (0 DOBLE CONTEO)`** | `P1` es 100% ortogonal con `g_sweet` (`0/1027` vetados); `P3d` solo solapa en `2/1027` (`-$0.02`). En `BOOT_EMP_200` (`72h` sintético), `L1(P3d) + L4(V1@24h o Cvx24 NET+Crv+Baby)` logra **`Decap = 0.0%`** (vs `17.6%` en `L0b`), `E_MTM$ = $5,626.33 / $5,624.55` (`+$10.87 / +$9.09` sobre `L0b`), y en `S3` **`+$281.19 / +$275.61`**. |

---

## 2. Foto Real del Corte `18.05h` (Integridad, `V1==V2==V3` y Evolución vs `15.67h`)

*Fuente: Sección 0 `[EMPIRICAL_REAL 0..18.05h]` (`run_id = v4_run_1796971295642423523`, último pulso `pulse_seq = 1083` a `2026-12-12 00:44:36 UTC`, `obs_h = 18.0501 h`, `events_processed = 164,831,136`, `global_drift_e8 = 0`).*

### 2.1 Inventario de los 9 Baúles, Paridad y Evolución desde `p=940` (`15.67 h`)

| Brazo | `Trades` | `Events` | `Regime_1m` | `Bad` | `Drift` | Duración (`h`) | Exits (`TP / Stub / Emg / Liq`) | Eventos (`QA / MK / FD / PR / LQ`) | Delta vs `15.67h (p=940)` |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| `M3_Ref` | `179` | `78,769` | `1,083` | `0` | `0` | `18.03` | `177 / 2 / 0 / 0` | `78,564 / 179 / 21 / 5 / 0` | `+143`p, `+16` tr (`15 TP, 1 Stub`) |
| `M1_Ref` | `1,532` | `119,295` | `1,083` | `0` | `0` | `18.04` | `1,502 / 11 / 19 / 0` | `117,550 / 1,532 / 174 / 39 / 0` | `+143`p, `+126` tr (`126 TP`) |
| `M1_CycleV1` | `1,228` | `97,703` | `1,083` | `0` | `0` | `18.04` | `1,211 / 14 / 0 / 3` | `96,262 / 1,228 / 180 / 30 / 3` | `+143`p, `+50` tr (`50 TP`) |
| `M1_CycleV2` | `1,228` | `97,703` | `1,083` | `0` | `0` | `18.04` | `1,211 / 14 / 0 / 3` | `96,262 / 1,228 / 180 / 30 / 3` | Idéntico byte a byte a `M1_CycleV1` |
| `M1_CycleV3` | `1,228` | `97,703` | `1,083` | `0` | `0` | `18.04` | `1,211 / 14 / 0 / 3` | `96,262 / 1,228 / 180 / 30 / 3` | Idéntico byte a byte a `M1_CycleV1` |
| `M4_Ref` | `1,098` | `114,975` | `1,083` | `0` | `0` | `18.04` | `1,075 / 8 / 15 / 0` | `113,796 / 1,098 / 55 / 26 / 0` | `+143`p, `+68` tr (`65 TP, 1 Stub, 2 Emg`) |
| `M4_CycleV1` | `920` | `106,225` | `1,083` | `0` | `0` | `18.04` | `906 / 11 / 0 / 3` | `105,229 / 920 / 56 / 17 / 3` | `+143`p, `+102` tr (`101 TP, 1 Stub`) |
| `M4_CycleV2` | `920` | `106,225` | `1,083` | `0` | `0` | `18.04` | `906 / 11 / 0 / 3` | `105,229 / 920 / 56 / 17 / 3` | Idéntico byte a byte a `M4_CycleV1` |
| `M4_CycleV3` | `920` | `106,225` | `1,083` | `0` | `0` | `18.04` | `906 / 11 / 0 / 3` | `105,229 / 920 / 56 / 17 / 3` | Idéntico byte a byte a `M4_CycleV1` |

- **Paridad cruzada**: `latest_state.json = 9,253` trades = suma de 9 baúles (`bad = 0`), `208` posiciones abiertas. Paridad `trades <-> markout_update`: **`9,253 / 9,253 (100.0%, ref_ts == close_ts, ref_px == exit_px, completed = True)`**.
- **Equivalencia de ciclos `< 24 h`**: En `M1_CycleV1..V3` y `M4_CycleV1..V3`, `trades_eq = [('V2', True), ('V3', True)]`, `events_eq = [('V2', True), ('V3', True)]`, y `100%` de registros de régimen en fase `LOCKED_24H` (`9,747` por familia).
- **Dos nuevas emergencias en `M4_Ref` (cruciales para Capa 2)**:
  - `Micro64 EDENUSDT Long PruneEmergency @ 17.364h sig60=62.61 sp=4.31 net=-$1.57`
  - `Tier500 EDENUSDT Long PruneEmergency @ 17.364h sig60=62.61 sp=4.31 net=-$1.57`
  - Con esto, el total catastrófico en los 4 brazos de evaluación pasa de `38` (`15.67h`) a **`40`** (`19` `PruneEmergency` en `M1_Ref`, `15` en `M4_Ref`, `3` `IsolatedLiquidation` de `RIVERUSDT Short` en `M1_CycleV1`, `3` de `EDENUSDT Long` en `M4_CycleV1`).
- **Deterioro de `M3_Ref` al corte `18.05h`**: Sus zombis abiertos suben de `3 (-$7.27)` en `15.65h` a **`17 (-$28.11)`** (`-$0.87 / -$5.79 / -$21.44` en `Micro64 / Tier500 / Control2000`) frente a `+$39.18` de neto cerrado (`+$0.98 / +$7.60 / +$30.60`; `EqMTM = $64.09 / $501.67 / $2,008.65`).

### 2.2 Estado de Cartera en Vivo al Corte `18.05h` (Brazos Canónicos + Referencia)

| Brazo | Tier | `W0` | `Wallet$` | `EqMTM$` | `uPnL$` | `SnapNet$` | `TrNet$` | `OpenFeeF` | `Tr` | `TP / St / Em / Lq` | `Zmb` | `Drift` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| `M3_Ref` | `Micro64` / `Tier500` / `Control2000` | `64/500/2000` | `64.96 / 507.46 / 2030.09` | `64.09 / 501.67 / 2008.65` | `-0.87 / -5.79 / -21.44` | `+0.96 / +7.46 / +30.09` | `+0.98 / +7.60 / +30.60` | `-0.02 / -0.14 / -0.51` | `59 / 59 / 61` | `177 / 2 / 0 / 0` (sum) | `6 / 6 / 5` | `0` |
| `M1_Ref` | `Micro64` / `Tier500` / `Control2000` | `64/500/2000` | `63.54 / 512.11 / 2016.78` | `62.07 / 487.26 / 1951.15` | `-1.47 / -24.85 / -65.62` | `-0.46 / +12.11 / +16.78` | `-0.01 / +15.77 / +20.54` | `-0.45 / -3.66 / -3.76` | `579 / 485 / 468` | `1502 / 11 / 19 / 0` | `6 / 8 / 8` | `0` |
| `M1_CycleV1..V3` | `Micro64` / `Tier500` / `Control2000` | `64/500/2000` | `67.28 / 532.83 / 2141.98` | `61.55 / 504.11 / 2070.16` | `-5.73 / -28.72 / -71.82` | `+3.28 / +32.83 / +141.98` | `+3.76 / +36.52 / +145.87` | `-0.48 / -3.68 / -3.89` | `383 / 387 / 458` | `1211 / 14 / 0 / 3` | `8 / 8 / 9` | `0` |
| `M4_Ref` | `Micro64` / `Tier500` / `Control2000` | `64/500/2000` | `63.15 / 513.65 / 1973.76` | `61.22 / 500.70 / 1929.95` | `-1.93 / -12.95 / -43.82` | `-0.85 / +13.65 / -26.24` | `-0.81 / +13.91 / -25.64` | `-0.04 / -0.26 / -0.60` | `375 / 368 / 355` | `1075 / 8 / 15 / 0` | `9 / 9 / 7` | `0` |
| `M4_CycleV1..V3` | `Micro64` / `Tier500` / `Control2000` | `64/500/2000` | `65.91 / 522.08 / 2095.19` | `63.99 / 508.09 / 2051.38` | `-1.92 / -13.99 / -43.82` | `+1.91 / +22.08 / +95.19` | `+1.95 / +22.36 / +95.80` | `-0.04 / -0.28 / -0.60` | `320 / 306 / 294` | `906 / 11 / 0 / 3` | `8 / 8 / 7` | `0` |

---

## 3. Resultados Capa 1 — Techo Positivo Elástico `g_sweet` (Sin Rebote en N) y Chequeo `M3_Ref`

### 3.1 Re-Verificación 2x2 de Markout (`sigma_60s` x `|s_3f|`) a las `18.05h` (`[EMPIRICAL_REAL]`)

La fórmula evaluada corrige el defecto de rebote en N de `BELL_MAKER_TP` aplicando un bump suave estrictamente acotado a $\sigma_{60\text{s}} < 25$ bps y $|s_{3f}| < 0.62$:

$$g_{\text{sweet}}(\sigma_{60\text{s}}, s_{3f}, S_{\text{BYB}}) = \operatorname{clip}_{[10.0, 16.0]}(0.60\,\sigma_{60\text{s}}) + \Delta_{\max}\big(1 - S_3(\sigma_{60\text{s}}; 19, 25)\big)\big(1 - S_3(|s_{3f}|; 0.54, 0.62)\big)\frac{1}{1 + 0.15\max(0, S_{\text{BYB}} - 2.0)}$$

| Brazo | Corte | `n_TP` | `sig<25 x |s|<0.60` (`n`, `mk15`, `mk60`, `trim5`) | `sig<25 x |s|>=0.60` (`n`, `mk60`) | `sig>=25 x |s|<0.60` (`n`, `mk60`) | `sig>=25 x |s|>=0.60` (`n`, `mk60`) | Welch `t60` (`sig<25` vs `>=25`) |
|---|---|---:|---|---|---|---|---|---:|
| `M3_Ref` | `ALL` | `177` | `91`, `+3.33`, **`-0.27`** (`-0.55`) | `70`, `+1.21` (`+1.29`) | `4`, `+4.90` | `12`, `-2.02` | `+0.09` |
| `M1_Ref` | `ALL` | `1,502` | `224`, `+4.38`, **`+9.73`** (`+7.75`) | `171`, `+0.15` (`-0.49`) | `820`, `+0.24` | `287`, `+8.28` | `+1.21` |
| `M1_Ref` | `Ex-ED/RV` | `597` | `214`, `+4.32`, **`+8.98`** (`+7.30`) | `154`, `+1.01` (`+0.45`) | `142`, **`-6.07`** | `87`, `+4.60` | **`+3.28`** |
| `M1_CycleV1` | `ALL` | `1,211` | `211`, `+6.59`, **`+11.78`** (`+10.15`) | `197`, `-1.40` (`-1.96`) | `553`, **`-8.63`** | `250`, `+14.77` | **`+2.15`** |
| `M1_CycleV1` | `Ex-ED/RV` | `672` | `211`, `+6.59`, **`+11.78`** (`+10.15`) | `196`, `-1.21` (`-1.76`) | `159`, **`-4.67`** | `106`, `-0.10` | **`+3.85`** |
| `M4_Ref` | `ALL` | `1,075` | `257`, `+5.06`, **`+7.02`** (`+6.26`) | `231`, `-0.14` (`-0.40`) | `430`, `-2.99` | `157`, `+2.35` | `+1.61` |
| `M4_Ref` | `Ex-ED/RV` | `709` | `255`, `+4.99`, **`+6.73`** (`+6.13`) | `228`, `-0.02` (`-0.27`) | `135`, **`-13.61`** | `91`, `+5.96` | **`+4.04`** |
| `M4_CycleV1` | `ALL` | `906` | `262`, `+5.49`, **`+7.42`** (`+6.55`) | `223`, `-0.99` (`-1.32`) | `298`, `-6.18` | `123`, `+16.58` | `+0.86` |
| `M4_CycleV1` | `Ex-ED/RV` | `683` | `253`, `+5.22`, **`+6.64`** (`+6.07`) | `212`, `-0.58` (`-0.82`) | `134`, **`-12.34`** | `84`, `+6.21` | **`+3.64`** |

### 3.2 Verificación Analítica de Cero Rebote en Alta Volatilidad vs Control Negativo `BELL_MAKER_TP`

- **Confirmación empírica en todos los trades con `sig60 >= 25.0`**: `n_bumped = 0`, `bump = +0.00 bps` exacto en los 4 brazos (`assert abs(cand - cur) == 0.0` superado).
- **Superficie puntual (`sp = 2.0`)**: para `sig60 <= 19, |s| = 0.45`, `g_sweet(3) = cur + 3.00 bps`; en `sig60 = 22` amortigua a `+1.50 bps`; desde `sig60 >= 25` (`|s| = 0.45` o `0.65`) el bump cae exactamente a `+0.00 bps` (`15.00 / 16.00`), mientras `BELL_MAKER_TP` rebota en N a `21.00–22.00 bps` (`+5.00..+6.00 bps` sobre `16.00`).

### 3.3 Cotas EV Discretas (`[BOUNDED_EV_MODEL]`) en los 4 Brazos (`d_max = 2, 3, 4` vs `BELL_NEG_CTRL`)

| Brazo (`ALL`) | Regla / Cuadrante | `n` | `Bmp` | `tp_cur` -> `tp_cand` (`bump`) | `Hit_4pt_LB` | `Hit_60s` | `Miss_Neg60` | `Miss_Mean60` | `EV_Bmp (P/B/O bps)` | `Agg_EV$ (Pess / Base / Opt)` |
|---|---|---:|---:|---|---|---:|---:|---:|---|---|
| `M1_Ref` | `g_sweet(d=2)` `OVERALL` | `1502` | `242` | `14.84 -> 15.04 (+1.26)` | `80.6%` | `52.5%` | `18.2%` | `-16.21` | `-2.14 / -0.55 / +0.68` | `-$5.66 / -$1.25 / +$2.02` |
| `M1_Ref` | `g_sweet(d=3)` `OVERALL` | `1502` | `242` | `14.84 -> 15.14 (+1.88)` | `79.3%` | `52.1%` | `18.2%` | `-15.24` | `-1.65 / -0.07 / +1.16` | **`-$4.23 / +$0.18 / +$3.45`** |
| `M1_Ref` | `  sig<25 & |s|<0.60` / `sig<25 & |s|>=0.60` | `224 / 171` | `224 / 18` | `13.40 (+2.02)` / `12.00 (+0.16)` | `81.7% / 50.0%` | `55.4% / 11.1%` | `15.6% / 50.0%` | `-11.24 / -33.42` | `-0.44..+1.33` / `-16.63..-0.92` | `-$1.44/+$1.56/+$3.68` \| `-$2.79/-$1.38/-$0.23` |
| `M1_Ref` | `g_sweet(d=4)` `OVERALL` | `1502` | `242` | `14.84 -> 15.24 (+2.51)` | `78.9%` | `52.1%` | `18.6%` | `-15.34` | `-1.24 / +0.38 / +1.65` | **`-$2.75 / +$1.68 / +$4.97`** |
| `M1_Ref` | `BELL_NEG_CTRL` `OVERALL` | `1502` | `1346` | `14.84 -> 18.93 (+4.74)` | `73.0%` | `44.9%` | `23.8%` | `-38.98` | `-7.14 / -1.86 / +2.96` | **`-$85.00 / -$20.52 / +$37.79`** |
| `M1_CycleV1` | `g_sweet(d=2)` `OVERALL` | `1211` | `228` | `14.53 -> 14.76 (+1.21)` | `82.9%` | `59.2%` | `15.8%` | `-16.97` | `-1.90 / -0.44 / +0.71` | `-$3.64 / -$0.35 / +$2.13` |
| `M1_CycleV1` | `g_sweet(d=3)` `OVERALL` | `1211` | `228` | `14.53 -> 14.87 (+1.82)` | `81.6%` | `58.8%` | `15.8%` | `-15.76` | `-1.43 / +0.04 / +1.19` | **`-$2.31 / +$0.98 / +$3.46`** |
| `M1_CycleV1` | `  sig<25 & |s|<0.60` / `sig<25 & |s|>=0.60` | `211 / 197` | `211 / 17` | `13.51 (+1.95)` / `11.89 (+0.16)` | `83.9% / 52.9%` | `62.1% / 17.6%` | `13.3% / 47.1%` | `-11.15 / -35.36` | `-0.21..+1.36` / `-16.56..-0.87` | `-$0.28/+$1.99/+$3.61` \| `-$2.03/-$1.01/-$0.15` |
| `M1_CycleV1` | `g_sweet(d=4)` `OVERALL` | `1211` | `228` | `14.53 -> 14.99 (+2.43)` | `81.1%` | `58.8%` | `16.2%` | `-15.87` | `-1.03 / +0.48 / +1.67` | **`-$0.94 / +$2.38 / +$4.88`** |
| `M1_CycleV1` | `BELL_NEG_CTRL` `OVERALL` | `1211` | `1052` | `14.53 -> 18.29 (+4.55)` | `73.2%` | `45.2%` | `24.0%` | `-40.98` | `-7.71 / -2.20 / +2.85` | **`-$78.91 / -$19.13 / +$35.26`** |
| `M4_Ref` | `g_sweet(d=2)` `OVERALL` | `1075` | `277` | `13.93 -> 14.25 (+1.25)` | `80.1%` | `58.5%` | `19.9%` | `-19.09` | `-2.80 / -0.90 / +0.60` | `-$8.72 / -$2.23 / +$2.78` |
| `M4_Ref` | `g_sweet(d=3)` `OVERALL` | `1075` | `277` | `13.93 -> 14.41 (+1.88)` | `78.3%` | `57.0%` | `20.6%` | `-17.73` | `-2.38 / -0.45 / +1.07` | **`-$6.90 / -$0.27 / +$4.80`** |
| `M4_Ref` | `  sig<25 & |s|<0.60` / `sig<25 & |s|>=0.60` | `257 / 231` | `257 / 20` | `13.38 (+2.01)` / `11.62 (+0.15)` | `79.4% / 65.0%` | `58.4% / 40.0%` | `19.5% / 35.0%` | `-14.74 / -40.41` | `-1.47..+1.20` / `-14.08..-0.63` | `-$4.90/+$0.72/+$4.89` \| `-$2.00/-$0.98/-$0.09` |
| `M4_Ref` | `g_sweet(d=4)` `OVERALL` | `1075` | `277` | `13.93 -> 14.57 (+2.50)` | `78.0%` | `56.3%` | `20.9%` | `-17.50` | `-1.91 / +0.02 / +1.54` | **`-$4.79 / +$1.84 / +$6.91`** |
| `M4_Ref` | `BELL_NEG_CTRL` `OVERALL` | `1075` | `974` | `13.93 -> 18.01 (+4.58)` | `74.6%` | `45.9%` | `23.5%` | `-37.15` | `-6.04 / -1.30 / +2.98` | `-$32.55 / +$3.77 / +$34.94` |
| `M4_CycleV1` | `g_sweet(d=2)` `OVERALL` | `906` | `280` | `13.57 -> 13.96 (+1.25)` | `82.5%` | `58.2%` | `17.5%` | `-19.45` | `-2.37 / -0.67 / +0.69` | `-$6.83 / -$1.12 / +$3.31` |
| `M4_CycleV1` | `g_sweet(d=3)` `OVERALL` | `906` | `280` | `13.57 -> 14.15 (+1.88)` | `80.7%` | `56.8%` | `18.2%` | `-18.06` | `-1.96 / -0.22 / +1.17` | **`-$4.72 / +$1.06 / +$5.52`** |
| `M4_CycleV1` | `  sig<25 & |s|<0.60` / `sig<25 & |s|>=0.60` | `262 / 223` | `262 / 18` | `13.40 (+2.00)` / `11.67 (+0.14)` | `81.7% / 66.7%` | `57.6% / 44.4%` | `17.2% / 33.3%` | `-14.62 / -45.57` | `-1.06..+1.29` / `-15.13..-0.61` | `-$2.86/+$1.99/+$5.60` \| `-$1.86/-$0.93/-$0.08` |
| `M4_CycleV1` | `g_sweet(d=4)` `OVERALL` | `906` | `280` | `13.57 -> 14.35 (+2.51)` | `79.3%` | `56.1%` | `19.6%` | `-17.53` | `-1.64 / +0.18 / +1.62` | **`-$3.67 / +$2.65 / +$7.47`** |
| `M4_CycleV1` | `BELL_NEG_CTRL` `OVERALL` | `906` | `804` | `13.57 -> 17.29 (+4.28)` | `72.5%` | `43.5%` | `25.5%` | `-26.26` | `-4.19 / -0.55 / +2.60` | `-$24.42 / +$5.06 / +$29.48` |

*(Agregado 4 brazos `ALL`: `g_sweet(d=3)` rinde **`+$1.96`** Base [`-$18.16` Pess, `+$17.24` Opt]; `g_sweet(d=4)` rinde **`+$8.55`** Base [`-$12.15` Pess, `+$24.23` Opt]; `BELL_NEG_CTRL` se desploma a **`-$30.82`** Base [`-$220.88` Pess]. Además, si se cerrara el smoothstep superior de `|s_3f|` en `[0.52, 0.60]` en lugar de `[0.54, 0.62]`, se eliminaría la fuga de `-$4.30` Base / `-$8.68` Pess en el cuadrante `|s| >= 0.60`.)*

### 3.4 Chequeo Obligatorio de `M3_Ref` a las `18.05h` -> **`NO-GO (CONGELAR)`**

| Tier `M3_Ref` | `n` (`TP`) | `Net$` | `Zombies (uPnL$)` | `fill_ratio` | `hold (med / p95)` | `mk1 / mk5 / mk15 / mk60` (`trim5_60`) | Veredicto |
|---|---:|---:|---|---:|---|---|---|
| `Micro64` | `59 (59)` | `+$0.98` | `6 (-$0.87)` | `0.948` | `94.1s / 5366s` | `+2.62 / +2.85 / +3.23 / +0.71 (+0.13)` | Congelar |
| `Tier500` | `59 (59)` | `+$7.60` | `6 (-$5.79)` | `0.846` | `94.1s / 10372s` | `+2.98 / +3.55 / +3.14 / +0.55 (+0.06)` | Congelar |
| `Control2000` | `61 (59)` | `+$30.60` | `5 (-$21.44)` | **`0.736`** | `132.9s / 11740s` | `+4.06 / +4.10 / +2.82 / -0.32 (-0.51)` | Congelar |
| **`ALL`** | **`179 (177)`** | **`+$39.18`** | **`17 (-$28.11)`** | **`0.842`** | **`96.2s / 11740s`** | **`+3.22 / +3.50 / +3.06 / +0.31 (-0.09)`** | **`NO-GO (CONGELAR)`** |

- Con `g_sweet(d=2 / d=3 / d=4)` sobre `M3_Ref` (`98/177` bumped, `11.30 -> 12.07 / 12.45 / 12.83 bps`): `Hit_4pt_LB = 80.6% / 79.6% / 79.6%`, `Hit_60s = 48.0% / 46.9% / 44.9%`, `Neg60 = 16.3%` (`MissM60 = -17.79 / -16.77 / -16.77 bps`), y `Agg_EV$(P/B/O) = (-$3.26 / -$0.54 / +$1.56)`, **`(-$2.18 / +$0.54 / +$2.64)`**, `(-$1.09 / +$1.63 / +$3.73)`. Con cota pesimista negativa y `17` zombis consumiendo `-71.7%` del neto realizado, `M3_Ref` permanece **`NO-GO (CONGELAR)`**.

---

## 4. Resultados Capas 2 y 3 — Híbrido `P3` y Bloqueo Elástico Post-Liquidación (`Q0..Q3`)

### 4.1 Frontera de Pareto Anti-Liquidación (`P0..P3d`, Muestra Completa vs Barras `1m`) `[EMPIRICAL_REAL]`

| Regla | `M1_Ref` (`Cat, s, M$`) | `M1_CycleV1` (`Cat, s, M$`) | `M4_Ref` (`Cat, s, M$`) | `M4_CycleV1` (`Cat, s, M$`) | `POOLED` (`CatAv`, `LiqAv`, `TP_Sac`, `MTM_d$`) | Subconjunto `1m` (`56.6%`: `2760/4873`) |
|---|---|---|---|---|---|---|
| `P0: Baseline` | `0/19, 0.0%, $0.0` | `0/3, 0.0%, $0.0` | `0/15, 0.0%, $0.0` | `0/3, 0.0%, $0.0` | `0/40, 0/6, 0.0%, $0.00` | `0/32 Cat, $0.00` |
| **`P1: M1a (sig60<=60)`** | `19/19, 37.9%, +$101.6` | `3/3, 32.7%, -$43.0` | `15/15, 31.0%, +$135.0` | `3/3, 18.7%, +$2.1` | **`40/40, 6/6, 31.3%, +$195.70`** | `32/32, 6/6, 40.3%, +$73.62` |
| `P2: M2_0m(0.30,0.50,0.40)` | `19/19, 37.9%, +$108.3` | `3/3, 30.7%, -$30.9` | **`13/15`**, `31.8%, +$134.0` | `3/3, 18.0%, +$4.0` | `38/40, 6/6, 30.8%, +$215.43` | `32/32, 6/6, 40.5%, +$84.33` |
| `P3a: sig60<=60 & P2` | `19/19, 43.6%, +$89.2` | `3/3, 34.7%, -$46.0` | `15/15, 34.0%, +$131.0` | `3/3, 20.2%, -$0.8` | `40/40, 6/6, 34.6%, +$173.30` | `32/32, 6/6, 45.7%, +$53.81` |
| `P3b: sig60<=70 & P2` | `19/19, 41.2%, +$95.9` | `3/3, 32.6%, -$40.0` | `13/15, 32.9%, +$130.6` | `3/3, 18.7%, +$2.0` | `38/40, 6/6, 32.7%, +$188.49` | `32/32, 6/6, 43.0%, +$69.07` |
| `P3c: sig60<=80 & P2` | `19/19, 39.8%, +$101.9` | `3/3, 32.0%, -$35.3` | `13/15, 32.7%, +$131.0` | `3/3, 18.7%, +$2.0` | `38/40, 6/6, 32.1%, +$199.59` | `32/32, 6/6, 42.1%, +$71.73` |
| **`P3d: sig>60&(Pl>=.2|P0>=.25)|P2`** | `19/19, 41.2%, +$97.2` | `3/3, 32.9%, -$38.3` | `15/15, 32.7%, +$134.8` | `3/3, 18.3%, +$3.1` | **`40/40, 6/6, 32.7%, +$196.76`** | `32/32, 6/6, 42.9%, +$76.26` |

- **Diagnóstico de las 2 emergencias perdidas por `P2`**: En `M4_Ref` (`Micro64` y `Tier500`, `EDENUSDT Long`, `sig60 = 62.61`, `sp = 4.31`, `net = -$1.57`), `has_1m_bars = False` (barra 1m ausente en corte causal), por lo que Bachelier-Lévy cae al piso conservador `P_liq = P_0 = 0.3170 < P_sym = 0.40`. Tanto `P1` como `P3a` y `P3d` (`P_0 >= 0.25 & sig60 > 60`) las bloquean (`40/40 = 100%` recall).
- **Descomposición `M1_CycleV1 Control2000` (`RIVERUSDT` / `EDENUSDT`, `Table 2C`)**:
  - En `M1_CycleV1 Control2000`, `P1` retiene `34/75` `RIVERUSDT Long` TPs (`RV_L_d = -$23.89`), bloquea `1/1` liquidación `Short` (`+$3.18`), cede `-$25.40` en `EDENUSDT` -> `C2_MTM_d = -$49.76` (`TP_Sac = 36.2%`).
  - `P2` retiene `40/75` (`RV_L_d = -$15.74`, `RV_S = +$2.84`, `EDEN = -$26.14`) -> `C2_MTM_d = -$39.16`.
  - `P3d` retiene `33/75` (`RV_L_d = -$21.24`, `RV_S = +$2.52`, `EDEN = -$26.14`) -> `C2_MTM_d = -$45.66` (`+$4.10` sobre `P1`).

### 4.2 `ROC-AUC / PR-AUC` (`TAIL_300 / TAIL_500 / CAT`) y Validación LOSO

- **Discriminación en muestra completa (`T300=270/4873`, `T500=139/4778`, `CAT=40/4778`, `Table 2D`)**:
  - `P_liq(d, k=0.30)`: `T300 0.686/0.119 | T500 0.772/0.099 | CAT 0.835/0.126` (`1m_cov`: `0.581/0.122 | 0.723/0.114 | 0.822/0.156`).
  - `sigma_60s_bps`: `T300 0.682/0.125 | T500 0.796/0.089 | CAT 0.853/0.037`.
  - `S_P3_hybrid`: `T300 0.675/0.109 | T500 0.788/0.079 | CAT 0.850/0.029`.
  - Puntos operativos sobre `CAT`: `P1` (`Rec 1.00 / Prec 0.03 / FPR 0.31`), `P2` (`0.95 / 0.03 / 0.31`), `P3a` (`1.00 / 0.02 / 0.35`), **`P3d` (`1.00 / 0.03 / 0.33`)**.

| Pliegue LOSO (`Table 2E`) | Regla Evaluada | `CatAv` | `TP_Sac%` | `Real_d$` | `MTM_d$` | Veredicto Pliegue vs `P1` |
|---|---|---:|---:|---:|---:|---|
| `Ex-EDENUSDT -> EDENUSDT` | `P1: M1a (sig60 <= 60)` | **`30/30`** | `81.6%` | `+$179.47` | **`+$183.71`** | Baseline LOSO |
| `Ex-EDENUSDT -> EDENUSDT` | `P2: M2_0m(0.30,0.50,0.40)` | `28/30` | `87.3%` | `+$162.75` | `+$166.99` | Falla recall (`28/30`) & `MTM` |
| `Ex-EDENUSDT -> EDENUSDT` | `P3d: sig>60&(Pl>=.2|P0>=.25)|P2` | `30/30` | `88.3%` | `+$162.97` | **`+$167.21`** | **`FALSADO`** (`-$16.50` vs `P1`) |
| `Ex-EDENUSDT -> EDENUSDT` | `LOSO_P3: P3(s<=80,0.30,0.50,0.55)` | `28/30` | `83.9%` | `+$167.12` | `+$171.37` | **`FALSADO`** (`28/30`, `-$12.34`) |
| `Ex-RIVERUSDT -> RIVERUSDT` | `P1: M1a (sig60 <= 60)` | `10/10` | `44.0%` | `+$22.09` | `+$29.91` | Baseline LOSO |
| `Ex-RIVERUSDT -> RIVERUSDT` | `P2: M2_0m(0.30,0.50,0.40)` | `10/10` | `40.0%` | `+$42.00` | `+$49.81` | `PASS` |
| `Ex-RIVERUSDT -> RIVERUSDT` | `P3d: sig>60&(Pl>=.2|P0>=.25)|P2` | `10/10` | `48.9%` | `+$25.89` | **`+$33.70`** | **`PASS`** (`+$3.79` vs `P1`) |
| `Ex-RIVERUSDT -> RIVERUSDT` | `LOSO_P3: P3d(0.30,0.50,0.55)` | `10/10` | `45.0%` | `+$28.70` | **`+$36.51`** | **`PASS`** (`+$6.60` vs `P1`) |

*(Causa del fracaso LOSO de `P3d` en `EDENUSDT`: fuera de muestra sobre `EDENUSDT`, la condición `P2` + umbral de emergencia sacrifica `88.3%` de TPs de `EDENUSDT` vs `81.6%` en `P1`. Por rigor SCAR-LOCK, `P1` sigue siendo el baseline validado pre-entrada mientras `P3d` queda condicionado a validación OOS `72h` con barras 1m densas.)*

### 4.3 Capa 3 — `ELASTIC_POST_LIQ_LOCK (Q0..Q3)` `[EMPIRICAL_REAL]` -> **`FALSADO`**

| Brazo | Modo (`Q0..Q3`) | `Trig` | `CatAv` | `ZmbAv` | `Blk (Same / Opp)` | `LockH (Same / Opp)` | `Real_d$` | `Open_d$` | `MTM_d$` |
|---|---|---:|---|---|---|---|---:|---:|---:|
| `M1_Ref` | `Q0: Fixed 30m Bidir` | `19` | `0/19` | `0/22` | `0 / 0` | `9.5 / 9.5` | `-$0.00` | `-$0.00` | `-$0.00` |
| `M1_Ref` | **`Q1a: Fixed 6h Sym`** | `6` | `13/19` | `0/22` | `232 / 184` | `36.0 / 36.0` | `+$25.91` | `-$0.00` | **`+$25.91`** |
| `M1_Ref` | `Q1b: Fixed 12h Sym` | `6` | `13/19` | `3/22` | `358 / 241` | `67.1 / 67.1` | `-$0.02` | `+$13.20` | `+$13.18` |
| `M1_Ref` | `Q2: Elastic Calm Sym` | `6` | `13/19` | `3/22` | `408 / 295` | `80.3 / 80.3` | `-$12.79` | `+$13.20` | `+$0.42` |
| `M1_Ref` | **`Q3: ELASTIC_POST_LIQ_LOCK Asym`** | `6` | `13/19` | `3/22` | `408 / 295` | `80.3 / 80.3` | `-$12.79` | `+$13.20` | **`+$0.42`** |
| `M4_Ref` | `Q1a: Fixed 6h Sym` | `6` | `9/15` | `2/25` | `142 / 122` | `23.1 / 23.1` | `+$40.07` | `+$0.21` | `+$40.28` |
| `M4_Ref` | `Q1b: Fixed 12h Sym` | `3` | `12/15` | `0/25` | `161 / 125` | `36.0 / 36.0` | `+$56.16` | `+$0.00` | **`+$56.16`** |
| `M4_Ref` | **`Q2 / Q3`** *(idénticos)* | `3` | `12/15` | `2/25` | `170 / 140` | `49.2 / 49.2` | `+$53.45` | `+$0.21` | `+$53.65` |
| `M1_CycleV1` | `Q1a / Q1b / Q2 / Q3` (`Late trig`) | `3` | `0/3` | `2..3/25` | `48/80` .. `58/86` | `18.0` .. `30.2 / 30.2` | `-36.68` .. `-40.54` | `+7.81` .. `+16.98` | **`-$28.87 / -$23.56`** |
| `M4_CycleV1` | `Q1a / Q1b / Q2 / Q3` (`Late trig`) | `3` | `0/3` | `0/23` | `39 / 30` | `11.3 / 11.3` | `-$9.23` | `-$0.00` | **`-$9.23`** |

- **Causa raíz exacta del colapso `Q3 == Q2`**: En el periodo post-liquidación sobre `data_local/audit_v4_18h`, el filtro de desbloqueo del lado opuesto `-d_liq` exige `20` minutos consecutivos con `sig60 <= 50 & sp_byb <= 4.0 & P_liq(-d) <= 0.25`. Medición directa en `data_local/audit_v4_18h`: en `EDENUSDT` (`225` pulsos post-liq), `59` pulsos tienen `sp_byb > 4.0` y la racha estable máxima consecutiva alcanza **`16` minutos** (`< 20`); en `RIVERUSDT` (`605` pulsos post-liq), `504` pulsos tienen `sp_byb > 4.0` y la racha máxima alcanza **`3` minutos** (`< 20`). Al no completarse nunca los `20` min consecutivos en ninguno de los 4 brazos, la liberación asimétrica jamás dispara y `Q3` degenera en `Q2` simétrico (`408/295`, `80.3h/80.3h` en `M1_Ref`), perdiendo `-$25.49` vs `Q1a(6h)` y degradando ambos brazos `Cycle`.

---

## 5. Resultados Capa 4 — Inmunidad de Bebés + Motores `CycleFlush` (`18.05 h` Real + `72 h` Sintético)

### 5.1 Barrido Empírico de Zombis Bebés (`19` Cortes Cada `30 min` `[8.0h..17.0h]`, `>= 60m` Horizonte Visible) `[EMPIRICAL_REAL]`

| Brazo | Ventana (`Age< x Cap>`) | `n_baby` | `TP` | `TP%` | `TP_Net$` | `Stub` | `Liq` | `Open` | `n_mature` | `Mat_TP%` | `Mat_Liq` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_CycleV1` | `15m x -250bp` / `NO_CAP` | `68 / 70` | `60 / 60` | `88.2% / 85.7%` | `+$7.05` | `3` | `0` | `5 / 7` | `368 / 366` | `22.3% / 22.4%` | `0` |
| `M1_CycleV1` | `20m x -250bp` / `NO_CAP` | `74 / 76` | `64 / 64` | `86.5% / 84.2%` | `+$7.70` | `3` | `0` | `7 / 9` | `362 / 360` | `21.5% / 21.7%` | `0` |
| `M1_CycleV1` | **`30m x -150bp`** | `85` | `70` | `82.4%` | `+$9.91` | `5` | `0` | `10` | `351` | `20.5%` | `0` |
| **`M1_CycleV1`** | **`30m x -250bp`** *(óptimo)* | **`90`** | **`75`** | **`83.3%`** | **`+$10.35`** | `5` | **`0`** | `10` | `346` | **`19.4%`** | `0` |
| `M1_CycleV1` | `30m x NO_CAP` | `95` | `75` | `78.9%` | `+$10.35` | `5` | `0` | `15` | `341` | `19.6%` | `0` |
| `M1_CycleV1` | `40m x -250bp` / `45m x -250bp` | `102 / 110` | `85 / 87` | `83.3% / 79.1%` | `+$13.10 / +$13.24` | `7 / 8` | `0` | `10 / 15` | `334 / 326` | `17.1% / 16.9%` | `0` |
| `M4_CycleV1` | `15m x -250bp` / `20m x -250bp` | `93 / 100` | `83 / 89` | `89.2% / 89.0%` | `+$16.34 / +$17.32` | `3 / 3` | `0` | `7 / 8` | `248 / 241` | `46.0% / 44.8%` | `39` |
| `M4_CycleV1` | `30m x -150bp` | `107` | `96` | `89.7%` | `+$19.55` | `3` | `0` | `8` | `234` | `43.2%` | `39` |
| **`M4_CycleV1`** | **`30m x -250bp`** *(óptimo)* | **`111`** | **`100`** | **`90.1%`** | **`+$19.96`** | `3` | **`0`** | `8` | `230` | **`42.2%`** | **`39`** |
| `M4_CycleV1` | `40m x -250bp` / `45m x -250bp` | `134 / 136` | `116 / 116` | `86.6% / 85.3%` | `+$23.21 / +$23.21` | `5 / 5` | `0` | `13 / 15` | `207 / 205` | `39.1% / 39.5%` | `39` |

- **Validación del tope `-250 bps` contra choques rápidos (`Fast-Crash Audit < 30 min`)**: En `M1_CycleV1`, el tope `-250 bps` excluye los `5` bebés hundidos respecto a `NO_CAP` (`95 -> 90`) sin perder un solo TP (`75/75`); además, en `M1_Ref` (`16` trades) y `M4_Ref` (`12` trades) ocurren emergencias `< 30m` con `max_mae = 1041.5 bps` — sin tope de pérdida, la inmunidad por edad protegería posiciones en caída libre.

### 5.2 Reducción del Ratio de Cierre (`r_all -> r_mature`) y Parámetros Calibrados (`Table 4B`)

| Brazo | Tier | `L_baby / L_red` | `N_baby / N_red` | `Mean rc_all -> rc_mat` | `End rc_all -> rc_mat` | `RedBabyTP%` | `AvgTP$` |
|---|---|---:|---:|---|---|---:|---:|
| `M1_CycleV1` | `Micro64` / `Tier500` / `Control2000` | `1.57% / 1.80% / 2.18%` | `6.04% / 6.04% / 8.02%` | `-1.13 / -1.15 / -0.83 pp` | `76.70->75.57%` / `67.08->64.05%` / `47.26->43.36%` | `66.7% / 66.7% / 63.6%` | `$0.02 / $0.15 / $0.27` |
| `M4_CycleV1` | `Micro64` / `Tier500` / `Control2000` | `2.06% / 3.33% / 3.48%` | `7.14% / 7.96% / 7.14%` | `-1.56 / -1.94 / -1.46 pp` | `31.46->28.73%` / `39.76->36.06%` / `40.46->35.66%` | `87.5% / 88.9% / 87.5%` | `$0.02 / $0.14 / $0.56` |

*(Supuestos calibrados en simulación sintética: cuando dispara un cierre, el bloque `l_baby` retiene `(1 - p_tp)` en arrastre rojo abierto `l_core` y la fracción empírica `p_tp = RedBabyTP%` recupera `AvgTP$` ya neto de comisión Maker en `CycleLedgerE8`, conservando `drift_e8 == 0` exacto.)*

### 5.3 Continuación Sintética `18.05..72.00 h`: `V1 / V2 / V2-Convex` (`@24h` vs `@18h`, `Baby OFF/ON`, `Bloque A/B`)

*`[SYNTHETIC_CONTINUATION 18.05..72.00h]`, `seed = 42`, `drift_e8 == 0` en las 28,800 corridas de sección 4B (`6` portafolios sumados en `$`):*

| Blk | Suite | Estrategia (`Baby OFF -> ON`) | `Cyc` (`OFF->ON`) | `LmbH` (`OFF->ON`) | `Vault$` (`ON`) | `E_MTM$` (`OFF -> ON`) | `dMTM (ON-OFF)` | `Decap%` (`OFF->ON`) | `RecTP$/TkrSv$` |
|---|---|---|---:|---:|---:|---|---:|---:|---:|
| `A` | `S1_STEADY_REVERT` | `V1@24h` / `V2@24h` / `V2-Convex24` | `12 / 12 / 12` | `0.0 / 0.0 / 0.0` | `$562.7 / $540.1 / $575.5` | `$6,293.03->$6,298.34` \| `$6,277.41->$6,284.85` \| `$6,294.86->$6,298.15` | `+$5.30 / +$7.44 / +$3.29` | `0.0%` | `$1.82 / $1.00` |
| `A` | `S2_CONGESTED_LIMBO` | `V1@24h` / `V2@24h` / `V2-Convex24` | `5 / 5 / 5` | `23.3->21.3` \| `43.5->39.3` \| `46.5->42.3` | `$400.3 / $363.8 / $363.0` | `$5,864.35->$5,869.57` \| `$5,856.95->$5,860.75` \| `$5,855.65->$5,860.59` | `+$5.23 / +$3.80 / +$4.94` | `0.0%` | `$0.89 / $0.49` |
| `A` | `S3_ONE_LIQ_PER_DAY` | `V1@24h` / `V2@24h` / `V2-Convex24` | `7 / 9 / 7` | `0.0 / 0.0 / 0.0` | `$168.9 / $198.1 / $219.1` | `$5,672.21->$5,674.82` \| `$5,666.52->$5,670.05` \| `$5,660.32->$5,663.89` | `+$2.61 / +$3.53 / +$3.57` | `66.7 / 66.7 / 83.3%` | `$1.08..$1.22` |
| `A` | `S4_STRESS_REVERT_TRAP` | `V1@24h` / `V2@24h` / `V2-Convex24` | `12 / 12 / 12` | `0.0 / 0.0 / 0.0` | `$379.3 / $373.6 / $400.0` | `$6,024.56->$6,023.65` \| `$6,006.73->$6,007.35` \| `$6,034.08->$6,037.98` | `-$0.91 / +$0.62 / +$3.89` | `16.7%` | `$1.82 / $1.00` |
| `A` | **`BOOT_EMP_200`** | `V1@24h` / `V2@24h` / `V2-Convex24` | `2.8 / 3.0 / 2.9` | `59.1->58.8` \| `84.6->83.9` \| `90.9->90.0` | `$177.1 / $185.9 / $188.7` | `$5,617.75->$5,619.35` \| `$5,615.46->$5,616.81` \| `$5,614.88->$5,617.02` | `+$1.60 / +$1.35 / +$2.14` | `17.2 / 17.6 / 17.7%` | `$0.56..$0.59` |
| `A` | `BOOT_EMP_200 (@18h)` | `V1@18h` / `V2@18h` / `V2-Convex18` | `3.5 / 3.7 / 3.6` | `75.9 / 102.7 / 109.2` | `$191.9 / $199.1 / $199.7` | `$5,613.19->$5,614.99` \| `$5,609.79->$5,611.38` \| `$5,609.50->$5,612.45` | `+$1.80 / +$1.59 / +$2.95` | `18.4 / 18.2 / 18.3%` | `$0.71..$0.73` |
| `B` | `S1_STEADY_REVERT` | `V1@24h` / `V2@24h` / **`V2-Convex24`** | `12 / 12 / 12` | `0.0 / 0.0 / 0.0` | `$473.1 / $449.4 / $494.9` | `$6,291.01->$6,293.90` \| `$6,278.38->$6,278.36` \| `$6,293.00->$6,296.94` | `+$2.89 / -$0.02 / +$3.94` | `0.0%` | `$1.82 / $1.00` |
| `B` | `S2_CONGESTED_LIMBO` | `V1@24h` / `V2@24h` / **`V2-Convex24`** | `6 / 6 / 6` | `4.3->3.2` \| `16.3->13.3` \| `18.3->15.3` | `$267.9 / $235.0 / $237.5` | `$5,860.20->$5,864.41` \| `$5,851.05->$5,855.07` \| `$5,849.85->$5,855.63` | `+$4.21 / +$4.01 / +$5.79` | `0.0%` | `$0.91 / $0.50` |
| `B` | `S3_ONE_LIQ_PER_DAY` | `V1@24h` / `V2@24h` / **`V2-Convex24`** | `12 / 12 / 12` | `0.0 / 0.0 / 0.0` | `$106.9 / $102.5 / $104.9` | `$5,695.54->$5,698.07` \| `$5,695.75->$5,698.99` \| `$5,696.17->$5,698.35` | `+$2.53 / +$3.24 / +$2.18` | `33.3% -> 16.7%` | `$1.82 / $1.00` |
| `B` | `S4_STRESS_REVERT_TRAP` | `V1@24h` / `V2@24h` / **`V2-Convex24`** | `12 / 12 / 12` | `0.0 / 0.0 / 0.0` | `$257.5 / $249.0 / $272.9` | `$5,989.85->$5,994.30` \| `$5,975.31->$5,979.87` \| `$6,003.21->$6,007.08` | `+$4.45 / +$4.55 / +$3.87` | `0.0%` | `$1.82 / $1.00` |
| `B` | **`BOOT_EMP_200`** | `V1@24h` / `V2@24h` / **`V2-Convex24`** | `4.2 / 4.5 / 4.5` | `44.8 / 62.5 / 65.5` | `$151.1 / $156.6 / $158.7` | `$5,610.07->$5,611.65` \| `$5,606.00->$5,609.07` \| `$5,606.58->$5,609.65` | `+$1.58 / +$3.06 / +$3.07` | `19.4 / 19.8 / 19.9%` | `$0.67..$0.71` |
| `B` | `BOOT_EMP_200 (@18h)` | `V1@18h` / `V2@18h` / `V2-Convex18` | `5.3 / 5.5 / 5.5` | `57.3 / 77.7 / 81.2` | `$162.4 / $170.1 / $170.6` | `$5,604.57->$5,606.29` \| `$5,600.15->$5,602.70` \| `$5,600.57->$5,604.05` | `+$1.71 / +$2.55 / +$3.48` | `20.8 / 21.2 / 21.3%` | `$0.84..$0.87` |

- **Deltas clave de `Table 4D` (Bloque B `NET_50_50 + Carve-Out`, `Baby=ON`)**:
  - `V2-Convex24` vs `V2-Convex18`: **`+$19.18`** (`S1`), **`+$5.66`** (`S2`, `-12.0h` limbo), `-$2.35` (`S3`), **`+$20.03`** (`S4`), **`+$5.60`** (`BOOT_EMP_200`, `-15.7h` limbo) -> el piso `18h` queda **FALSADO**.
  - `V2-Convex24` vs `V2@24h`: `+$18.59` (`S1`), `+$0.57` (`S2`), `-$0.64` (`S3`), `+$27.22` (`S4`), `+$0.59` (`BOOT_EMP_200`).
  - `V2-Convex24` vs `V1@24h`: `+$3.05` (`S1`), `-$8.78` (`S2`, `+12.1h` limbo), `+$0.29` (`S3`), `+$12.78` (`S4`), `-$2.00` (`BOOT_EMP_200`, `+20.7h` limbo).
  - `Blk B - Blk A` (`Cvx24`): `+$34.47` (`S3`, `Decap -66.7 pp`), `-27.0h` limbo (`S2`), `-24.5h` limbo con `-$7.37` (`BOOT_EMP_200`).

---

## 6. Resultados Capa 5 — Escalera Integrada de Ablación `L0 -> L4` (Sin Doble Conteo)

### 6.1 Escalera Empírica `0..18.05h` (`[EMPIRICAL_REAL]` + `[BOUNDED_EV_MODEL]`, `Table 5A`)

*En `L3`, `g_sweet` se evalúa **únicamente** sobre los `TakeProfitSv` que sobreviven simultáneamente a `L1` y `L2`.*

| Ámbito (`0..18.05h`) | `L1` Elegido | `L0` Base MTM | `L1` (`Marg / Cum / CatAv / TP_Sac`) | `L2 +Q3` (`Coupled` \| `If 1-Liq Escapes L1`) | `L3 +g_sweet(d=3)` (`Surv / Pess / Base / Opt`) | `L3 +g_sweet(d=4)` (`Base`) | `L4` (`<24h` real) |
|---|---|---:|---|---|---|---|---|
| `4 Eval Arms (12 Port)` | `P1` | `+$13.37` (`Cat=40`) | `+$195.70` / `+$209.07` (`40/40`, `31.3%`) | `$0.00 (0,0)` \| `-$33.53 (Blk=147/121)` | `1027 -> veto 0 -> 1027` \| `(-$18.16 / +$1.96 / +$17.24)` -> Cum `$+211.02` | `+$8.55` -> Cum `+$217.62` | `$0.00` (`0` flushes `<24h`) |
| `4 Eval Arms (12 Port)` | `P3d` | `+$13.37` (`Cat=40`) | `+$196.76` / `+$210.13` (`40/40`, `32.7%`) | `$0.00 (0,0)` \| `-$20.01 (Blk=97/91)` | `1027 -> veto 2 -> 1025` \| `(-$18.18 / +$1.94 / +$17.22)` -> Cum `$+212.06` | `+$8.52` -> Cum `+$218.65` | `$0.00` (`0` flushes `<24h`) |
| `6 Cycle Port` | `P1` | `+$140.26` (`Cat=6`) | `-$40.85` / `+$99.41` (`6/6`, `26.7%`) | `$0.00 (0,0)` \| `-$11.51 (Blk=57/46)` | `508 -> veto 0 -> 508` \| `(-$7.04 / +$2.04 / +$8.99)` -> Cum `$+101.45` | `+$5.03` -> Cum `+$104.44` | `$0.00` (baja `rc` vía Baby+Carve) |
| `6 Cycle Port` | `P3d` | `+$140.26` (`Cat=6`) | `-$35.20` / `+$105.05` (`6/6`, `26.6%`) | `$0.00 (0,0)` \| `-$9.44 (Blk=53/38)` | `508 -> veto 1 -> 507` \| `(-$7.04 / +$2.04 / +$8.98)` -> Cum `$+107.09` | `+$5.02` -> Cum `+$110.07` | `$0.00` (baja `rc` vía Baby+Carve) |

### 6.2 Escalera Integrada `18.05..72.00 h` (`[SYNTHETIC_CONTINUATION]`, 6 Portafolios `Cycle`, `seed=42`, `drift_e8=0`, `Table 5B`)

| Etapa (`L0 -> L4`) | `S1_STEADY` (`E_MTM$ / dL0b`) | `S2_LIMBO` (`E_MTM$ / LmbH / dL0b`) | `S3_LIQ/DAY` (`E_MTM$ / dL0b / Decap`) | `S4_STRESS` (`E_MTM$ / dL0b / Decap`) | **`BOOT_EMP_200`** (`E_MTM$ / dL0b / Marg$ / LmbH / Decap`) |
|---|---|---|---|---|---|
| `L0 (V1@24h GROSS, Baby=OFF)` | `$6,293.03 (+$15.62)` | `$5,864.35 (23.3h, +$7.40)` | `$5,672.21 (+$5.69, 66.7%)` | `$6,024.56 (+$17.83, 16.7%)` | `$5,617.75 (+$2.29, +$0.00, 59.1h, 17.1%)` |
| `L0b (V2@24h GROSS, Baby=OFF)` | `$6,277.41 (+$0.00)` | `$5,856.95 (43.5h, +$0.00)` | `$5,666.52 (+$0.00, 66.7%)` | `$6,006.73 (+$0.00, 16.7%)` | `$5,615.46 (+$0.00, +$0.00, 84.6h, 17.6%)` |
| `L0+L4_Cvx24 (Sin L1/L3)` | `$6,296.94 (+$19.53)` | `$5,855.63 (15.3h, -$1.31)` | `$5,698.35 (+$31.83, 16.7%)` | `$6,007.08 (+$0.35, 0.0%)` | `$5,609.65 (-$5.81, -$5.81, 65.5h, 19.9%)` |
| `L1(P3d) + V2@24h GROSS` | `$5,983.32 (-$294.09)` | `$5,671.68 (19.3h, -$185.27)` | `$5,933.69 (+$267.16, 0.0%)` | `$6,017.54 (+$10.81, 0.0%)` | **`$5,619.28 (+$3.82, +$3.82, 67.3h, 0.0%)`** |
| `L1(P1) + V2@24h GROSS` | `$5,962.34 (-$315.07)` | `$5,660.63 (23.3h, -$196.32)` | `$5,913.65 (+$247.12, 0.0%)` | `$5,999.47 (-$7.25, 0.0%)` | `$5,605.45 (-$10.01, -$10.01, 68.1h, 0.0%)` |
| `L2(L1_P3d+Q3, 0 esc liq)` | `$5,983.32 (Marg +$0.00)` | `$5,671.68 (Marg +$0.00)` | `$5,933.69 (Marg +$0.00)` | `$6,017.54 (Marg +$0.00)` | `$5,619.28 (+$3.82, +$0.00, 67.3h, 0.0%)` |
| `L2_Stress(1 esc liq->Q3 blk 2nd)` | `$5,983.32 (+$0.00)` | `$5,671.68 (+$0.00)` | `$5,680.02 (Marg -$253.66, 33.3%)` | `$5,705.19 (Marg -$312.35, 33.3%)` | `$5,619.28 (+$3.82, +$0.00, 67.3h, 0.0%)` |
| `L3(+g_sweet d=3 Pess)` | `$5,974.10 (Marg -$9.22)` | `$5,664.29 (Marg -$7.39)` | `$5,923.80 (Marg -$9.88)` | `$6,006.73 (Marg -$10.81)` | `$5,608.69 (-$6.77, -$10.59, 68.0h, 0.0%)` |
| `L3(+g_sweet d=3 Base)` | `$5,986.02 (Marg +$2.70)` | `$5,674.28 (Marg +$2.60)` | `$5,936.29 (Marg +$2.60)` | `$6,020.74 (Marg +$3.20)` | `$5,622.39 (+$6.93, +$3.12, 67.4h, 0.0%)` |
| `L3(+g_sweet d=3 Opt)` | `$5,995.10 (Marg +$11.78)` | `$5,682.84 (Marg +$11.16)` | `$5,942.84 (Marg +$9.16)` | `$6,030.30 (Marg +$12.77)` | `$5,632.89 (+$17.43, +$13.62, 67.0h, 0.0%)` |
| **`L4(V1@24h NET+Crv+Bby+P3d+swB)`** | `$5,999.54 (Marg +$13.52)` | `$5,680.69 (1.3h, Marg +$6.41)` | **`$5,947.71 (+$281.19, 0.0%)`** | `$6,032.49 (+$25.76, 0.0%)` | **`$5,626.33 (+$10.87, +$3.93, 46.9h, 0.0%)`** |
| `L4(V2@24h NET+Crv+Bby+P3d+swB)` | `$5,988.57 (Marg +$2.55)` | `$5,677.26 (15.3h, Marg +$2.98)` | `$5,938.33 (+$271.81, 0.0%)` | `$6,022.81 (+$16.09, 0.0%)` | `$5,624.53 (+$9.06, +$2.13, 66.5h, 0.0%)` |
| **`L4(Cvx24 NET+Crv+Bby+P3d+swB)`** | **`$5,999.83 (Marg +$13.81)`** | `$5,674.56 (17.3h, Marg +$0.28)` | `$5,942.13 (+$275.61, 0.0%)` | **`$6,045.61 (+$38.88, 0.0%)`** | **`$5,624.55 (+$9.09, +$2.16, 69.4h, 0.0%)`** |
| `L4(Cvx18 NET+Crv+Bby+P3d+swB)` | `$5,986.03 (Marg +$0.01)` | `$5,674.16 (29.3h, Marg -$0.12)` | `$5,927.09 (+$260.57, 0.0%)` | `$6,016.09 (+$9.36, 0.0%)` | `$5,619.87 (+$4.41, -$2.52, 86.0h, 0.0%)` |

*(Lectura de interacciones reales: `L1` y `L4` actúan en ejes distintos: `L1` reduce el flujo positivo en regímenes tranquilos `S1/S2` pero elimina las liquidaciones llevando `Decap%` de `17.6% -> 0.0%` en `BOOT_EMP_200` y de `66.7% -> 0.0%` en `S3`; sobre el flujo sobreviviente, `L4` añade `+$2.16..+$3.93` en `BOOT_EMP_200` [`-20.5h` extra de limbo con `V1@24h`], `+$13.52..+$13.81` en `S1`, y `+$11.75..+$24.87` en `S4`.)*

---

## 7. Evidencia Forense Cruda (`--self-test`, Doble Corrida `SHA-256` y `git status`)

### 7.1 Salida Cruda Sin Editar de `--self-test` (`8/8 PASS`)

```text
[PASS] 1. g_sweet Analytical Exactness & Zero Rebound (sigma >= 25)
[PASS] 2. Bachelier-Levy Overflow-Safe Physics & Guards
[PASS] 3. Strict Causal Invariance & Zero Symbol Blacklist
[PASS] 4. ELASTIC_POST_LIQ_LOCK (Storm, Asym Release, Dead-Cat, Recidivism, NaN)
[PASS] 5. Integer CycleFlush Curves (V1/V2/Cvx18/Cvx24) & Monotonicity
[PASS] 6. Exact Integer E8 Conservation (drift_e8 == 0) & Debt Amortization
[PASS] 7. Baby Immunity Rules (<30m/-250bp vs Fast Crash vs 0 Mature)
[PASS] 8. Zero Double-Count Ladder L0->L4 & Synthetic Determinism (seed=42)
ALL 8 SELF-TEST SUITES PASSED (drift_e8 == 0)
```

### 7.2 Doble Ejecución Determinista (`SHA-256` Idéntico) y Codificación

```text
RUN 1: rc=0 dt=52.51s bytes=95368 lines=808 sha256=81785ce7ef565bd3695fe1f3c3ec6ea04c1f0a70687a73a22056486d8bd760ff traceback=False
RUN 2: rc=0 dt=50.81s bytes=95368 lines=808 sha256=81785ce7ef565bd3695fe1f3c3ec6ea04c1f0a70687a73a22056486d8bd760ff traceback=False
SHA256 IDENTICAL: 81785ce7ef565bd3695fe1f3c3ec6ea04c1f0a70687a73a22056486d8bd760ff
```

*(Además se verificó vía `difflib` contra la salida pre-optimización: `0` diferencias numéricas en los `808` renglones.)*

### 7.3 Integridad SCAR-LOCK del Repositorio (`0` Bytes en `src/` y Producción)

```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/LAB_18H_V1_V2_V3_CONVEX_18H.md
?? DOCS/LAB_INTEGRATED_V41_MASTER_18H.md
?? DOCS/LAB_V2_CONVEX12_FIRST_PASS_15H.md
?? DOCS/LIQ_PREDICTOR_BENCHMARK_15H.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/

$ git diff --stat -- src Cargo.toml deploy scripts/web_observatory scripts/vortex_alfa4_telegram.py scripts/research
(empty — 0 bytes changed in production or prior research scripts)
```

---

## 8. Protocolo Congelado de Validación OOS a las `72 h`

El laboratorio maestro [`scripts/research/lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) queda congelado bit a bit para evaluarse sin editar al cierre de `data_local/audit_v4_72h/`:

```powershell
# 1. Pre-check de invariantes exactos E8, causalidad y cero rebote en N
python scripts/research/lab_integrated_v41_master.py --self-test

# 2. Auditoría maestra OOS real (omisión automática de sintético al detectar obs_h >= 72.0h)
python scripts/research/lab_integrated_v41_master.py --snapshot-dir data_local/audit_v4_72h
```

**Criterios pre-registrados de promoción a `V4.1` desde el corte OOS `72 h`**:
1. **`g_sweet`**: No promover con base únicamente en cota discreta 4-pt si `Agg_EV_Pess < 0`; validar excursión continua mediante telemetría `post_close_update` y evaluar ajustar el corte superior de `|s_3f|` a `[0.52, 0.60]` para eliminar la fuga observada en `0.60 <= |s_3f| < 0.62`.
2. **Capa 2 (`P1` vs `P3d`)**: Comparar `P1 (sigma_60s <= 60)` vs `P3d` OOS sobre `72 h`; exigir que `P3d` supere a `P1` en ambos pliegues LOSO y mantenga `100%` de captura catastrófica con barras `1m` densas antes de sustituir a `P1`.
3. **Capa 3 (`ELASTIC_POST_LIQ_LOCK Q3`)**: Rechazada en su formulación actual (`sp_byb <= 4.0` en racha de `20 min`); cualquier sucesor post-liq debe compararse contra el control fijo simple `Q1a (6h)` y demostrar aporte marginal positivo encima de `L1`.
4. **Capa 4 (`CycleV4`)**: Mantener piso `24h`, activar `NET_50_50 + Liq-Debt Carve-Out + Inmunidad de Bebés (<30m & uPnL > -250 bps)`, congelar `M3_Ref`, y dirimir `V1@24h` vs `V2-Convex24` con los flushes reales ejecutados entre `24 h` y `72 h`.
