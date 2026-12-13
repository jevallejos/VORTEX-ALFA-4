# VORTEX-ALFA-4 — Auditoría Forense de Corte 22 h (`22.58 h`) y Radiografía Pre-Desbloqueo `24.00 h`

> **Estado**: Auditoría Forense Offline SCAR-LOCK (`0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `test_liq_predictor_offline.py`, `lab_18h_v1_v2_v3_convex.py`, `lab_v2_convex12_first_pass.py` ni `data_local/`) | **Snapshot Fuente**: [`data_local/audit_v4_22h/`](../data_local/audit_v4_22h) (`run_id = v4_run_1796971295642423523`, `pulse_seq = 1355`, `2026-12-12 05:16:36 UTC`, `obs_h = 22.5836 h`, `events_processed = 192,288,028`, `global_max_abs_drift_e8 = 0`, LITE `QA = 0`) | **Scripts Ejecutados**: [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py), [`lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py), [`lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) (con micro-ajuste de infraestructura autorizado para paridad `mk60 <= 65s` y `events_non_qa_eq`, `9/9 --self-test`), y [`audit_v4_22h_delta.py`](../scripts/research/audit_v4_22h_delta.py) (`3/3 --self-test`)

---

## 1. Resumen Ejecutivo, Separación Epistémica e Integridad

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA Y CERO DATA PEEKING**:
> - **`[EMPIRICAL_REAL 0..22.58h]`**: Toda medición de integridad, delta `18.05h -> 22.58h`, ventana viva `18.00h..22.58h`, rescates `BreakevenDecay`, validación OOS de Capas 2/3 y radiografía pre-desbloqueo `24.00h` procede directamente de [`data_local/audit_v4_22h/`](../data_local/audit_v4_22h) sellado causalmente al instante exacto de `latest_state.json` (`pulse_seq = 1355`, `ts_ns = 1797052596885254379`).
> - **`[BOUNDED_EV_MODEL]`**: Las cotas `[Pesimista / Base / Optimista]` de `g_sweet` (`L1/L3`) y `M3_Ref` usan exclusivamente los 4 puntos discretos de `markout_update` (`+1s/+5s/+15s/+60s`) sin imputar ni fabricar markouts.
> - **`[SYNTHETIC_CONTINUATION 22.58..72.00h]`**: Las proyecciones `S1..S4` y `BOOT_EMP_200` (`seed = 42`, `drift_e8 == 0`) posteriores a `pulse_seq = 1355` son proyecciones de modelo offline y **NO constituyen evidencia OOS real**.
> - **Cero re-ajuste sobre `18.05h..22.58h`**: No se calibró ni modificó ningún umbral, fórmula matemática, regla ni parámetro sobre el bloque OOS `+4.53 h`; este corte valida limpiamente los bancos congelados y diagnostica la apertura de `LOCKED_24H`.

### 1.1 Integridad del Snapshot LITE y Hallazgo de Sesgo de Copia en Vivo (`+5.05 s`)

- **Verificación de formato y conservación E8**: `bad_lines = 0` en los `9` baúles (`trades.jsonl`, `events.jsonl`, `regime_1m.jsonl`), `max_trade_drift_e8 = 0`, `max_reg_drift_e8 = 0`, `global_max_abs_drift_e8 = 0`, y `QA = 0` esperado por pre-filtrado de `"queue_abort"` en servidor (snapshot LITE). Todas las `9` series `regime_1m.jsonl` cierran exactamente en `pulse_seq = 1355` (`2026-12-12 05:16:36 UTC`, `+0.000 s` respecto a `latest_state.json`).
- **Sesgo de copia en vivo (`+5.05 s`) detectado en crudo y sellado causal sin mutar fuente**:
  - En el snapshot crudo [`data_local/audit_v4_22h/`](../data_local/audit_v4_22h), `latest_state.json` registra `10,364` trades cerrados y `197` posiciones abiertas, mientras `M1_CycleV1..V3/trades.jsonl` contiene `1,335` líneas (`+2` líneas por brazo = `10,370` totales, delta `+6`).
  - Causa exacta verificada por [`audit_v4_22h_delta.py`](../scripts/research/audit_v4_22h_delta.py): los `2` trades `tid=1334` (`Tier500 EDENUSDT Long TakeProfitSv`, `+$0.1970`) y `tid=1335` (`Control2000 EDENUSDT Long TakeProfitSv`, `+$0.2734`), abiertos `65.52 s` antes de `latest_state.json` (y presentes en `latest_state.open_positions`), cerraron **`+5.05 s` después** del volcado de `latest_state.json` (durante la ventana de copia en servidor). Sus `markout_update` (`+60 s`) aún no habían vencido, mientras todos los `10,364` trades `<= ls_ts` tienen `markout_update` completo.
  - Para preservar **`data_local/audit_v4_22h/` intacto byte a byte** y ejecutar sin alterar `test_liq_predictor_offline.py` ni `lab_18h_v1_v2_v3_convex.py`, [`audit_v4_22h_delta.py --seal-out`](../scripts/research/audit_v4_22h_delta.py) generó un espejo sellado causalmente (`close_ts_ns <= latest_state.ts_ns`) en scratch recortando únicamente esas `2` líneas trailing en `M1_CycleV1..V3/trades.jsonl` (`0` líneas recortadas en los otros `24` archivos). Sobre el espejo `p=1355` sellado:
    - **`ls_trades == vault_trades = 10,364`**.
    - **Paridad `trades <-> markout_update`**: **`10,364 / 10,364`** (`mature>65s = 10,364 / 10,364 [100.0%]`, `in_flight_mk60_count = 0`, `ref_ts == close_ts`, `ref_px == exit_px`, `completed = True`).
    - **Equivalencia `V1 == V2 == V3` en `LOCKED_24H`**: `M1_CycleV1..V3` y `M4_CycleV1..V3` son idénticos en `trades_eq = [('V2', True), ('V3', True)]`, `events_non_qa_eq = [('V2', True), ('V3', True)]`, `reg_mism = 0`, `tr_mism = 0`, y `cycle_phases = {'LOCKED_24H': 12195}` por familia.
    - **Paridad `L_red`**: `sum(-open_red_upnl_e8) == red_close_cost_e8` exacto en los `6/6` portafolios `Cycle`.
    - *(Nota de contraste crudo vs sellado en [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py): `exit 0` en ambos; el agregado `M1a MTM_d$` pasa de `+$250.86` crudo a `+$251.33` sellado — diferencia exacta de `$0.47`, correspondiente a los `2` TPs de `EDENUSDT Long` de `+$0.1970 + $0.2734` cerrados `+5.05 s` después de `p=1355`.)*

### 1.2 Tabla Delta Global `18.05 h (p=1083) -> 22.58 h (p=1355)` (`+272` Pulsos, `+4.5334 h`)

| Brazo | `Tr@18.05h` | `Tr@22.58h` | `Delta Tr` | `Delta Exits (TP / Stub / Emg / Liq)` | `Total Exits @22.58h` | Eventos `@22.58h (QA/MK/FD/PR/LQ)` |
|---|---:|---:|---:|---|---|---|
| `M3_Ref` | `179` | `210` | `+31` | `29 / 2 / 0 / 0` | `206 / 4 / 0 / 0` | `0 / 210 / 21 / 9 / 0` |
| `M1_Ref` | `1,532` | `1,675` | `+143` | `136 / 1 / 6 / 0` | `1,638 / 12 / 25 / 0` | `0 / 1,675 / 219 / 50 / 0` |
| `M1_CycleV1..V3` *(c/u)* | `1,228` | `1,333` | `+105` | `99 / 1 / 0 / 5` | `1,310 / 15 / 0 / 8` | `0 / 1,333 / 218 / 34 / 8` |
| `M4_Ref` | `1,098` | `1,267` | `+169` | `163 / 1 / 5 / 0` | `1,238 / 9 / 20 / 0` | `0 / 1,267 / 62 / 35 / 0` |
| `M4_CycleV1..V3` *(c/u)* | `920` | `1,071` | `+151` | `150 / 1 / 0 / 0` | `1,056 / 12 / 0 / 3` | `0 / 1,071 / 65 / 21 / 3` |

| Brazo | Tier | `Wal@18h` | `Wal@22h` | `dWal` | `Eq@18h` | `Eq@22h` | `dEq` | `uPnL@18h -> @22h` | `Zmb` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | `Micro64 / Tier500 / Control2000` | `$64.96 / $507.46 / $2,030.09` | `$65.18 / $509.01 / $2,035.51` | `+$0.21 / +$1.55 / +$5.42` | `$64.09 / $501.67 / $2,008.65` | `$64.60 / $505.47 / $2,021.64` | `+$0.51 / +$3.80 / +$12.99` | `-$0.87/-$5.79/-$21.44 -> -$0.57/-$3.54/-$13.87` | `6->4 / 6->3 / 5->3` |
| `M1_Ref` | `Micro64 / Tier500 / Control2000` | `$63.54 / $512.11 / $2,016.78` | `$60.76 / $490.27 / $1,947.39` | `-$2.79 / -$21.84 / -$69.38` | `$62.07 / $487.26 / $1,951.15` | `$57.51 / $458.90 / $1,878.16` | `-$4.56 / -$28.36 / -$72.99` | `-$1.47/-$24.85/-$65.62 -> -$3.25/-$31.38/-$69.23` | `6->6 / 8->7 / 8->7` |
| `M1_CycleV1..V3` | `Micro64 / Tier500 / Control2000` | `$67.28 / $532.83 / $2,141.98` | `$64.65 / $528.42 / $2,149.53` | `-$2.62 / -$4.41 / +$7.54` | `$61.55 / $504.11 / $2,070.16` | `$59.11 / $484.36 / $2,014.48` | `-$2.44 / -$19.74 / -$55.68` | `-$5.73/-$28.72/-$71.82 -> -$5.54/-$44.06/-$135.05` | `8->8 / 8->8 / 9->9` |
| `M4_Ref` | `Micro64 / Tier500 / Control2000` | `$63.15 / $513.65 / $1,973.76` | `$61.54 / $512.36 / $1,972.99` | `-$1.62 / -$1.29 / -$0.77` | `$61.22 / $500.70 / $1,929.95` | `$59.13 / $496.19 / $1,908.79` | `-$2.10 / -$4.51 / -$21.15` | `-$1.93/-$12.95/-$43.82 -> -$2.41/-$16.17/-$64.19` | `9->8 / 9->8 / 7->7` |
| `M4_CycleV1..V3` | `Micro64 / Tier500 / Control2000` | `$65.91 / $522.08 / $2,095.19` | `$67.05 / $528.52 / $2,107.05` | `+$1.14 / +$6.44 / +$11.86` | `$63.99 / $508.09 / $2,051.38` | `$62.46 / $503.08 / $2,029.35` | `-$1.53 / -$5.01 / -$22.03` | `-$1.92/-$13.99/-$43.82 -> -$4.59/-$25.44/-$77.70` | `8->8 / 8->8 / 7->7` |

### 1.3 Nuevas Catástrofes (`+16` en `18.05h..22.58h`), `BreakevenDecay (@ 8h)` y Estado `M3_Ref`

#### A. Desglose Completo de los `16` Nuevos Eventos Catastróficos (`18.05h -> 22.58h`, `[EMPIRICAL_REAL]`)

El total catastrófico en los `4` brazos evaluados sube de `40` (`18.05h`) a **`56`** (`25` `PruneEmergency` en `M1_Ref`, `20` `PruneEmergency` en `M4_Ref`, `8` `IsolatedLiquidation` en `M1_CycleV1`, `3` `IsolatedLiquidation` en `M4_CycleV1`):

| Brazo | Tier | Símbolo / Lado | Razón | `Open -> Close (Hold)` | `sig60` / `sp` | `Net$` | Filtro `P1 (sig60<=60)` |
|---|---|---|---|---|---|---:|---|
| `M1_CycleV1` | `Micro64 / Tier500 / Control2000` (`x3`) | `EDENUSDT Long` | `IsolatedLiquidation` | `8.032h -> 20.758h` (`12.73h`) | `78.08` / `7.13` | `-$2.08` c/u (`-$6.24`) | `P1_CAPTURED (sig>60)` |
| `M4_Ref` | `Micro64 / Tier500` (`x2`) | `EDENUSDT Long` | `PruneEmergency` | `17.899h -> 20.879h` (`2.98h`) | `21.07` / `3.49` | `-$0.82` c/u (`-$1.64`) | **`P1_ESCAPED (sig<=60)`** |
| `M1_CycleV1` | `Tier500` / `Micro64` (`x2`) | `EDENUSDT Short` | `IsolatedLiquidation` | `21.277h/21.364h -> 21.974h/22.004h` (`0.70/0.64h`) | `42.97 / 57.25` / `1.26 / 2.49` | `-$1.82 / -$1.01` (`-$2.83`) | **`P1_ESCAPED (sig<=60)`** |
| `M1_Ref` | `Micro64 / Tier500 / Control2000` (`x3`) | `RIVERUSDT Short` | `PruneEmergency` | `20.072h -> 22.187h` (`2.12h`) | `50.01` / `5.39` | `-$2.00 / -$15.68 / -$62.61` (`-$80.29`) | **`P1_ESCAPED (sig<=60)`** |
| `M1_Ref` | `Micro64 / Tier500 / Control2000` (`x3`) | `EDENUSDT Short` | `PruneEmergency` | `22.302h -> 22.508–22.509h` (`0.21h`) | `190.23..198.44` / `1.97..6.89` | `-$2.00 / -$7.02 / -$12.40` (`-$21.42`) | `P1_CAPTURED (sig>60)` |
| `M4_Ref` | `Micro64 / Tier500 / Control2000` (`x3`) | `EDENUSDT Short` | `PruneEmergency` | `22.302h -> 22.508–22.509h` (`0.21h`) | `190.23..198.44` / `1.97..6.89` | `-$2.00 / -$7.09 / -$12.40` (`-$21.49`) | `P1_CAPTURED (sig>60)` |

#### B. Auditoría de Rescates Gratuitos `BreakevenDecay (@ 8h)` (`0..22.58 h`)

Entre los `5` brazos canónicos se emitieron **`47`** acciones `BreakevenDecay` (`requote_breakeven_tp` a exactamente `8.00 h` de hold): `34` en `<= 18.05 h` y **`13` nuevas en `(18.05 h .. 22.58 h]`** (`STRKUSDT Short` en `M1_Ref [T/C]`, `M1_CycleV1 [M/T/C]`, `M4_Ref [M/T/C]`, `M4_CycleV1 [M/T/C]` a `18.23–18.28 h`; `ALGOUSDT Long` en `M1_Ref [T/C]` a `19.38 h`):
- **`FREE_RESCUE_TP`: `2 / 47` (`4.3%`)** — únicamente `M1_CycleV1 Micro64` y `Tier500` `RIVERUSDT Long` (decay `@ 17.77 h`, `mae = 1335.3 bp`), rescatadas por TP tras `+272.0 min` a `22.30 h` (`+$0.00` y `+$0.01`, total **`+$0.01`**).
- **`IsolatedLiquidation` posterior al decay: `6 / 47` (`12.8%`)** — `M1_CycleV1 EDENUSDT Long` (`x3`, decay `16.03 h` -> liq `20.76 h`, `-$2.08` c/u) y `M4_CycleV1 EDENUSDT Long` (`x3`, decay `12.46 h` -> liq `14.31 h`, `-$4.19 / -$13.10 / -$13.10`).
- **`STILL_OPEN` a las `22.58 h`: `39 / 47` (`83.0%`)** — arrastrando **`-$247.21`** de `uPnL` acumulado (de las `13` nuevas `>18.05 h`, `13 / 13` siguen abiertas al corte `22.58 h`, notablemente `STRKUSDT Short` con `-$7.51` por brazo `Cycle`/`M4_Ref`).

#### C. Estado Actualizado de `M3_Ref (STANDARD_12)` al Corte `22.58 h` -> **`NO-GO (CONGELAR)`**

| Tier `M3_Ref` | `n (TP)` | `Net$ (@18h -> @22h)` | `Zombies (uPnL$ @18h -> @22h)` | `fill_ratio` | `hold (med / p95)` | `mk1 / mk5 / mk15 / mk60 (trim5)` |
|---|---:|---:|---|---:|---|---|
| `Micro64` | `69 (69)` | `+$0.98 -> +$1.19` | `6 (-$0.87) -> 4 (-$0.57)` | `0.956` | `96.4s / 12475s` | `+2.78 / +3.32 / +3.19 / +1.37 (+0.37)` |
| `Tier500` | `70 (69)` | `+$7.60 -> +$9.07` | `6 (-$5.79) -> 3 (-$3.54)` | `0.843` | `104.9s / 13820s` | `+3.08 / +3.92 / +3.11 / +1.23 (+0.30)` |
| `Control2000` | `71 (68)` | `+$30.60 -> +$35.74` | `5 (-$21.44) -> 3 (-$13.87)` | **`0.740`** | `144.8s / 12475s` | `+3.96 / +4.21 / +2.58 / +0.37 (-0.34)` |
| **`ALL`** | **`210 (206)`** | **`+$39.18 -> +$46.00`** | **`17 (-$28.11) -> 10 (-$17.98)`** | **`0.845`** | **`126.7s / 14423s`** | **`+3.27 / +3.82 / +2.96 / +1.00 (+0.11)`** |

- Aunque `M3_Ref` cerró `7` zombis (`17 -> 10`) y su `mk60` subió levemente (`+0.31 -> +1.00 bps`, `trim5 = +0.11 bps`), `Control2000` mantiene `fill_ratio = 0.740` y `trim5_60 = -0.34 bps`, los `10` zombis aún consumen `-39.1%` del neto realizado (`-$17.98 / +$46.00`), y `g_sweet(d=3)` sobre `M3_Ref` (`110/206` bumped) da **`Agg_EV$(P/B/O) = (-$2.26 / +$0.65 / +$2.77)`** (`Pess < 0`). Sigue **`NO-GO (CONGELAR)`**.

---

## 2. Ventana Viva Real `18.00 h -> 22.58 h` (`4.58 h` Desbloqueadas para `@18h`) y Estabilidad `@18h vs @24h`

### 2.1 Auditoría Empírica en Ventana Viva `>= 18.00 h` (`276` Pulsos Reales) `[EMPIRICAL_REAL]`

Durante las **`4.5836 h`** reales ya transcurridas tras el umbral hipotético `18.00 h` (`p = 1080..1355`, `18.0001 h .. 22.5836 h`):
- **`0 / 6` portafolios disparan** bajo `V1@18h`, `V2@18h`, `V3@18h` o `V2-Convex18` en **ninguno** de los dos bloques (`A` o `B`), ni bajo `V2-Convex12` en `>= 18.00 h`.
- La compuerta temprana `<18h` de `V3` (`G >= 10% W_op && L/G <= 8%`, con Guarda 2 `liq_debt == 0`) tampoco dispara (`0 / 6` en ambos bloques).
- El **único disparo real en todo `[0 .. 22.58 h]`** sigue siendo `V2-Convex12` (`G_min = 2.5%`) en Bloque B (`M4_CycleV1 Micro64 @ 16.3668 h, p=982`):
  - **`MTM@flush = $64.91`** (`Vault = $0.46`, `OpAfter = $64.46`, amortizó `$4.19` de deuda `EDENUSDT`) vs **`Hold@18.05h = $63.99`** (`+$0.92`) y **`Hold@22.58h = $62.46` (`+$2.45` de ventaja acumulada a las `22.58 h`)**, con `drift_e8 = 0`.

| Brazo / Tier | `18.00h r% / rc%` | `22.58h r% / rc%` | `min rc% [18..22.58h]` | Min Gap `[>=18h]` `V1@18h (A / B)` | Min Gap `[>=18h]` `V2@18h (A / B)` | Min Gap `[>=18h]` `V3@18h (A / B)` | Min Gap `[>=18h]` `V2-Cvx18 (A / B)` | `[0..22.58h]` `V2-Cvx12 (A / B)` |
|---|---|---|---|---:|---:|---:|---:|---|
| `M1 Micro64` | `177.00% / 77.71%` | `848.38% / 69.85%` | `48.74%@22.32h` | `+15343 / +3374bp` | `+15843 / +3474bp` | `+15714 / +3195bp` | `+15760 / +3610bp` | `+14330 / +3107bp` |
| `M1 Tier500` | `86.96% / 66.68%` | `155.01% / 104.14%` | `64.43%@18.37h` | `+6910 / +4943bp` | `+7410 / +5443bp` | `+7339 / +5359bp` | `+7394 / +5405bp` | `+6769 / +4780bp` |
| `M1 Control2000` | `47.62% / 44.49%` | `90.32% / 83.58%` | `42.44%@18.12h` | `+3043 / +2744bp` | `+3543 / +3244bp` | `+3511 / +3209bp` | `+3531 / +3231bp` | `+1812 / +1607bp` |
| `M4 Micro64` | `97.69% / 30.60%` | `150.27% / 63.37%` | `26.55%@18.55h` | `+5374 / +1155bp` | `+5474 / +1259bp` | `+5213 / +998bp` | `+5632 / +1417bp` | `+5137bp` / **`HIT@16.37h`** |
| `M4 Tier500` | `61.41% / 38.54%` | `89.19% / 61.12%` | `32.95%@18.55h` | `+3576 / +1795bp` | `+3676 / +2009bp` | `+3415 / +1748bp` | `+3834 / +2167bp` | `+987 / +172bp` |
| `M4 Control2000` | `44.42% / 39.05%` | `72.59% / 64.67%` | `30.98%@18.55h` | `+2018 / +1598bp` | `+2518 / +2098bp` | `+2438 / +2018bp` | `+2489 / +2069bp` | `+332 / +152bp` |

### 2.2 Verificación Sintética `@18h` vs `@24h` y `V3` desde `22.58 h` `[SYNTHETIC_CONTINUATION 22.58..72.00h]`

Ejecutando [`lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py) sin editar sobre el corte `22.58 h`:
- **`@18h` vs `@24h` (`BOOT_EMP_200`)**: el piso `18h` continúa **FALSADO** frente a `24h` en ambos bloques:
  - Bloque A (`GROSS`): `V1@18h - V1@24h = -$2.78` (`+26.3h` limbo), `V2@18h - V2@24h = -$3.84` (`+27.2h` limbo), `V3@18h - V3@24h = -$4.23` (`+28.5h` limbo).
  - Bloque B (`NET_50_50 + Carve-Out`): `V1@18h - V1@24h = -$3.53` (`+21.6h` limbo, `+0.8%` decap), `V2@18h - V2@24h = -$4.68` (`+21.1h` limbo, `+0.6%` decap), `V3@18h - V3@24h = -$5.57` (`+23.1h` limbo, `+1.0%` decap).
- **`V3@18h` (Maker `50%`) vs `V2-Convex18` y `V2@18h`**: `V3@18h` sigue **FALSADO** en todas las suites y ambos bloques: Bloque B `-$39.17` (`S1`), `-$16.02` (`S2`), `-$12.30` (`S3`), `-$47.98` (`S4`), `-$5.09` (`BOOT_EMP_200`, `+39.1h` limbo vs `Cvx18`). Incluso con `Maker = 100%` queda por debajo en las `5` suites (Bloque B: `-$38.01 / -$15.17 / -$10.57 / -$46.02 / -$4.35`).

---

## 3. Estabilidad OOS `+4.53 h` de las 5 Capas (`L0 -> L4`) a las `22.58 h`

Evaluación limpia de [`lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) (`exit 0`, `0 Traceback`) y [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py) (`exit 0`, `0 Traceback`) a las `22.58 h`:

### 3.1 Capa 1 — `g_sweet` (Sin Rebote en N) y Cuadrante `sig<25 & |s|<0.60`

- **Estabilidad de signo en `sig<25 & |s|<0.60` (`[EMPIRICAL_REAL]`)**: El signo positivo de `mk60` (y `trim5`) se **sostiene en los `4` brazos** tras `+4.53 h` OOS:
  - `M1_Ref`: `ALL mk60 = +8.42` (`trim5 = +6.62`, `n=244`), `Ex-ED/RV = +8.22` (`+6.61`, `n=231`); `Welch t60 (Ex-ED/RV) = +3.26`.
  - `M1_CycleV1`: `ALL mk60 = +10.92` (`trim5 = +9.35`, `n=235`), `Ex-ED/RV = +10.92` (`+9.35`, `n=235`); `Welch t60 (Ex-ED/RV) = +4.02`.
  - `M4_Ref`: `ALL mk60 = +6.48` (`trim5 = +5.74`, `n=295`), `Ex-ED/RV = +6.27` (`+5.67`, `n=290`); `Welch t60 (Ex-ED/RV) = +4.13`.
  - `M4_CycleV1`: `ALL mk60 = +6.33` (`trim5 = +5.47`, `n=292`), `Ex-ED/RV = +5.94` (`+5.34`, `n=278`); `Welch t60 (Ex-ED/RV) = +3.91`.
- **Cotas EV discretas (`[BOUNDED_EV_MODEL]`, `ALL`)**:
  - `g_sweet(d=3)` (`1,155` bumped en 4 brazos): `Agg_EV$ Base` acumulado pasa de `+$1.96` (`18.05 h`) a **`+$0.59`** (`Pess = -$23.09`, `Opt = +$18.50`): `M1_Ref +$0.34`, `M1_CycleV1 +$1.09`, `M4_Ref -$1.04` (erosionado por `-$0.98` en la fuga `sig<25 & |s|>=0.60` y `-$0.05` en `sig<25 & |s|<0.60`), `M4_CycleV1 +$0.19`.
  - `g_sweet(d=4)` acumulado: Base **`+$7.90`** (`Pess = -$16.36`, `Opt = +$26.21`; `sig<25 & |s|<0.60` Base es positivo en los 4 brazos: `+$3.31 / +$3.60 / +$2.32 / +$2.95 = +$12.18`).
  - `BELL_NEG_CTRL` acumulado: **`-$33.07` Base** (`FALSADO`). `g_sweet` mantiene **cero rebote exacto (`0.00 bps`)** en `sig60 >= 25.0`, y permanece **CONDICIONADO A `post_close_update`** por `Pess < 0`.

### 3.2 Capa 2 — Anti-Liquidación (`P1` vs `P2` vs `P3d`) y Validación LOSO `[EMPIRICAL_REAL]`

| Regla | `M1_Ref` (`Cat, s, M$`) | `M1_CycleV1` (`Cat, s, M$`) | `M4_Ref` (`Cat, s, M$`) | `M4_CycleV1` (`Cat, s, M$`) | `POOLED` (`Cat, Liq, TP_Sac, MTM_d$`) | Subconjunto `1m` (`57.5%`) |
|---|---|---|---|---|---|---|
| `P0: Baseline` | `0/25, 0.0%, $0.0` | `0/8, 0.0%, $0.0` | `0/20, 0.0%, $0.0` | `0/3, 0.0%, $0.0` | `0/56, 0/11, 0.0%, $0.00` | `0/44 Cat, $0.00` |
| **`P1: M1a (sig60<=60)`** | `22/25, 39.3%, +$119.7` | `6/8, 33.7%, -$38.9` | `18/20, 32.7%, +$150.5` | `3/3, 22.3%, +$20.0` | **`49/56 (87.5%), 9/11, 32.9%, +$251.33`** | `41/44, 9/9, 43.6%, +$116.74` |
| `P2: M2_0m(0.30,0.50,0.40)` | `22/25, 39.3%, +$125.3` | `6/8, 31.3%, -$40.1` | `16/20, 33.9%, +$148.3` | `3/3, 21.8%, +$22.1` | `47/56 (83.9%), 9/11, 32.5%, +$255.67` | `41/44, 9/9, 44.4%, +$124.57` |
| `P3a: sig60<=60 & P2` | `22/25, 44.6%, +$107.3` | `6/8, 35.6%, -$42.0` | `18/20, 35.7%, +$146.3` | `3/3, 24.1%, +$16.8` | `49/56 (87.5%), 9/11, 36.1%, +$228.33` | `41/44, 9/9, 48.8%, +$96.33` |
| **`P3d: sig>60&(Pl>=.2|P0>=.25)|P2`** | `22/25, 42.0%, +$115.5` | `6/8, 33.7%, -$34.2` | `18/20, 34.2%, +$150.6` | `3/3, 22.1%, +$21.2` | **`49/56 (87.5%), 9/11, 34.1%, +$253.12`** | `41/44, 9/9, 46.1%, +$119.29` |

- **Cambio crítico OOS respecto a `18.05 h` (`40/40 = 100%` -> `49/56 = 87.5%`)**:
  - Entre `18.05 h` y `22.58 h` entraron **7 trades catastróficos con `sigma_60s <= 60`** (`3` `RIVERUSDT Short` a `sig60 = 50.01` en `M1_Ref` `-$80.29`; `2` `EDENUSDT Long` a `sig60 = 21.07` en `M4_Ref` `-$1.64`; `2` `EDENUSDT Short` a `sig60 = 42.97` y `57.25` en `M1_CycleV1` `-$2.83`), todos los cuales **escapan a `P1`, `P2`, `P3a` y `P3d`**, rompiendo el `100%` de recall empírico previo (`P1` y `P3d` capturan `49/56 = 87.5%` y `9/11` liquidaciones; `P2` cae a `47/56`).
  - `P_liq(d, k=0.30)` vs `sigma_60s_bps` en [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py): en muestra completa (`T300=332/5437`, `T500=185/5346`, `CAT=56/5346`), `CAT ROC/PR-AUC = 0.807/0.050` (`P_liq`) vs `0.809/0.040` (`sigma_60s`); `T500 = 0.757/0.126` vs `0.776/0.111`. El benchmark estricto `M2 (hyst 30m)` sigue **`FALSADO_VS_M1_SYMMETRIC`** (`M2 MTM = +$137.68` vs `M1a = +$251.33`).
  - **Estabilidad LOSO (`Table 2E`)**: Idéntico patrón al de `18.05 h`: `P3d` **falla en `Ex-EDENUSDT -> EDENUSDT`** (`MTM_d = +$218.53` vs `P1 +$235.02`, `TP_Sac = 88.4% vs 82.8%`, ambos `39/43`), y **pasa en `Ex-RIVERUSDT -> RIVERUSDT`** (`+$39.35` vs `+$35.27`, ambos `10/13`). **`P1` sigue siendo el baseline validado** frente a `P3d`.

### 3.3 Capa 3 — `ELASTIC_POST_LIQ_LOCK (Q0..Q3)` `[EMPIRICAL_REAL]`

- **`Q3 == Q2` sigue colapsando idénticamente (`True` en los `4` brazos)**: los picos de `sp_byb > 4.0` continúan interrumpiendo la racha consecutiva de `20 min` necesaria para el desbloqueo asimétrico `-d_liq`, por lo que `Q3` y `Q2` producen valores idénticos (`M1_Ref: 445/351 blk, 107.5h/107.5h, 19/25 Cat, MTM=+$81.06`; `M4_Ref: 206/187 blk, 62.8h/62.8h, 17/20 Cat, MTM=+$69.24`; `M1_CycleV1: 97/100 blk, 49.3h/49.3h, 2/8 Cat, MTM=+$14.79`; `M4_CycleV1: 83/66 blk, 24.8h/24.8h, 0/3 Cat, MTM=+$7.03`).
- **Delta OOS notable en aislado, pero `$0.00` marginal sobre `L1`**: Aunque en `M1_Ref` aislado `Q2/Q3` saltó de `+$0.42` (`18.05 h`) a `+$81.06` (`22.58 h`, batiendo a `Q1a(6h)` `+$25.91` gracias a evitar los `3` `RIVERUSDT PruneEmergency` de `22.187 h` durante el bloqueo extendido), sigue idéntico a `Q2` simétrico y **acoplado encima de `L1 (P1/P3d)` aporta `$0.00` marginal (`Blk = (0, 0)`)** en `0..22.58 h` (y en `L2_Stress` sintético con `1` liq escapada de `L1` destruye `-$244.56` en `S3` y `-$315.17` en `S4`).

### 3.4 Capa 4 y Capa 5 — Inmunidad de Bebés `<30m & uPnL > -250bp` y Escalera `L0 -> L4`

- **Inmunidad de Bebés extendida a `21.50 h` (`28` cortes de `30 min` `[8.0h..21.5h]`, `>= 60 min` de horizonte visible, `[EMPIRICAL_REAL]`)**:
  - **`M1_CycleV1`** (`<30m & > -250bp` vs `>=30m`): **`79.6%` TP** (`90/113`, `+$13.63`, `6` Stub, **`0` Liqs**, `17` Open) vs **`23.4%` TP** (`127/542`, `+$15.16`, `77` Liqs contando repeticiones de corte). Sin el tope `-250 bp` (`30m x NO_CAP`), entrarían `5` liquidaciones (`7` trades añadidos, `TP%` cae a `76.7%`).
  - **`M4_CycleV1`** (`<30m & > -250bp` vs `>=30m`): **`87.7%` TP** (`136/155`, `+$25.81`, `4` Stub, **`0` Liqs**, `15` Open) vs **`37.6%` TP** (`154/410`, `+$34.10`, `39` Liqs). Además, el `Fast-Crash Audit (<30m)` detecta `19` (`M1_Ref`) y `15` (`M4_Ref`) emergencias con `max_mae = 1041.5 bps` (`0` en `Cycle`), validando el piso de seguridad `-250 bps`.
  - **Reducción de ratio de cierre (`r_all -> r_mature`, `Table 4B`)**: reduce `rc` en `-0.62..-1.57 pp` de media y hasta **`-2.65 / -2.18 / -2.90 / -3.57 pp`** al corte `22.58 h` (`M1 Micro64 69.84->67.19%`, `M1 Tier500 104.13->101.95%`, `M4 Micro64 63.37->60.46%`, `M4 Tier500 61.11->57.54%`).
- **Escalera Integrada `L0 -> L4` a las `22.58 h` (`Table 5A` empírica & `Table 5B` sintética)**:
  - **Empírico `0..22.58 h` (`12` portafolios `Eval`)**: `L0 Base EqMTM = -$217.53` (`Cat=56`) -> `L1 (+P1 / +P3d) = +$33.80 / +$35.59` (`+$251.33 / +$253.12`, `49/56 Cat`) -> `L2 (+Q3) = +$0.00` marginal -> `L3 (+g_sweet d=3) = +$0.59 / +$0.57` Base (`Cum = +$34.39 / +$36.16`, Pess `+$10.70 / +$12.47`). `L1` es `100%` ortogonal con `g_sweet` bajo `P1` (`0/1155` vetados) y casi ortogonal bajo `P3d` (`2/1155`).
  - **Sintético `22.58..72.00 h` (`6` portafolios `Cycle`, `BOOT_EMP_200`, `seed=42`)**: `L0b (V2@24h GROSS, Baby=OFF) = $5,345.06` (`Decap = 20.2%`, `Limbo = 103.8 h`) -> `L1(P3d) + V2@24h = $5,403.68` (`+$58.61`, **`Decap = 0.0%`**) -> `L3(d=3 Base) = $5,404.92` (`+$1.24`) -> **`L4(V1@24h NET+Crv+Bby+P3d+swB) = $5,407.17` (`+$62.10 vs L0b`, `Limbo = 57.0 h`, `Decap = 0.0%`)** y **`L4(Cvx24 NET+Crv+Bby+P3d+swB) = $5,406.21` (`+$61.15`, `Limbo = 85.4 h`, `Decap = 0.0%`)**, mientras `L4(Cvx18)` cede a `$5,402.79` (`Limbo = 105.7 h`).

---

## 4. Radiografía T-1.42h Pre-Desbloqueo `24.00 h` (`p = 1355`, `obs_h = 22.5836 h`) `[EMPIRICAL_REAL]`

### 4.1 Estado Exacto `E8` de los 6 Portafolios `Cycle` (`V1 == V2 == V3`) a T-1.42h

| Brazo | Tier | `Wallet$` | `EqMTM$` | `G` | `G_min` (`V1/2` \| `V3`) | `G_carve` (`Debt$`) | `L_red` (`N`) | `L_mat` (`N_mat`) | `r%` | `rc%` | `r_mat(G)` \| `r_mat(Gc)` |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `M1_CycleV1` | `Micro64` | `$64.65` | `$59.11` | `+$0.65` | `$0.64` \| **`$0.96`** | `+$7.94` (`$7.28`) | `$5.54` (`8`) | `$5.33` (`7`) | `848.38%` | `69.85%` | `816.21%` \| `67.20%` |
| `M1_CycleV1` | `Tier500` | `$528.42` | `$484.36` | `+$28.42` | `$5.00` \| `$7.50` | `+$42.31` (`$13.89`) | `$44.06` (`8`) | `$43.14` (`7`) | `155.01%` | `104.14%` | `151.77%` \| `101.96%` |
| `M1_CycleV1` | `Control2000` | `$2,149.53` | `$2,014.48` | `+$149.53` | `$20.00` \| `$30.00` | `+$161.60` (`$12.07`) | `$135.05` (`9`) | `$133.77` (`8`) | `90.32%` | `83.58%` | `89.47%` \| `82.78%` |
| `M4_CycleV1` | `Micro64` | `$67.05` | `$62.46` | `+$3.05` | `$0.64` \| `$0.96` | `+$7.24` (`$4.19`) | `$4.59` (`8`) | `$4.38` (`7`) | `150.27%` | `63.37%` | `143.38%` \| `60.47%` |
| `M4_CycleV1` | `Tier500` | `$528.52` | `$503.08` | `+$28.52` | `$5.00` \| `$7.50` | `+$41.63` (`$13.10`) | `$25.44` (`8`) | `$23.95` (`7`) | `89.19%` | `61.12%` | `83.98%` \| `57.54%` |
| `M4_CycleV1` | `Control2000` | `$2,107.05` | `$2,029.35` | `+$107.05` | `$20.00` \| `$30.00` | `+$120.15` (`$13.10`) | `$77.70` (`7`) | `$77.70` (`7`) | `72.59%` | `64.67%` | `72.59%` \| `64.67%` |

### 4.2 Diagnóstico Determinista al Abrir `24.00 h` (`V1 @ 15%`, `V2/V3 @ 10%`) y Riesgo de Limbo

1. **Cero disparos inmediatos (`0 / 6` en todos los motores y bloques)**:
   - Si el libro permanece en niveles de `22.58 h` al cruzar `24.00 h`, **ninguno** de los `6` portafolios dispara inmediatamente ni en `V1` (`theta = 15.00%`, `r >= 72.59%`), ni en `V2/V3` (`theta = 10.00%`, `r >= 72.59%`), ni siquiera bajo `NET_50_50 + Carve-Out + Baby Immunity` (`min r_mat(Gc) = 57.54%`).
   - Los `6 / 6` portafolios pasarán a fase **`WATCHING`** (con excepción parcial de `M1_CycleV1 Micro64` bajo `V3`, cuyo `G = +$0.65 < G_min(V3) = $0.96`, lo que bloquea el armado hasta sumar `+$0.31` adicionales de TP neto — o sufre recaída a `G < $0.64` en `V1/V2` si ocurre otro stub/liq).
2. **Brecha exacta de descompresión (`Unwind` de `L_red` requerido a `G` constante)**:

| Brazo / Tier | Estado `G` vs `G_min` | Diagnóstico `24.00 h` | `Unwind L` Blk A `V1@15%` | `Unwind L` Blk A `V2/3@10%` | `Unwind L` Blk A `Cap 35%` | `Unwind L_mat` Blk B `10%` \| `35%` |
|---|---|---|---:|---:|---:|---:|
| `M1_CycleV1 Micro64` | `G < G_min3` (`$0.65` vs `$0.96`) | **`WATCHING` crítico / Riesgo `G < G_min`** | `$5.45` (`98.4%`) | `$5.48` (`98.9%`) | `$5.32` (`96.0%`) | `$4.54` \| `$2.56` |
| `M1_CycleV1 Tier500` | `G >= 2x G_min` | **`WATCHING` / Alto riesgo de Limbo (`rc > 100%`)** | `$39.80` (`90.3%`) | `$41.22` (`93.6%`) | `$34.11` (`77.4%`) | `$38.91` \| `$28.33` |
| `M1_CycleV1 Control2000` | `G >= 2x G_min` | **`WATCHING` / Limbo probable (`L` duplicado vs `18h`)** | `$112.62` (`83.4%`) | `$120.09` (`88.9%`) | `$82.71` (`61.2%`) | `$117.61` \| `$77.21` |
| `M4_CycleV1 Micro64` | `G >= 2x G_min` | **`WATCHING` / Limbo moderado** | `$4.13` (`90.0%`) | `$4.28` (`93.2%`) | `$3.52` (`76.7%`) | `$3.66` \| `$1.84` |
| `M4_CycleV1 Tier500` | `G >= 2x G_min` | **`WATCHING` / Limbo moderado (`min r_mat(Gc)`)** | `$21.16` (`83.2%`) | `$22.59` (`88.8%`) | `$15.46` (`60.8%`) | `$19.79` \| `$9.38` |
| `M4_CycleV1 Control2000` | `G >= 2x G_min` | **`WATCHING` / Limbo moderado** | `$61.65` (`79.3%`) | `$67.00` (`86.2%`) | `$40.24` (`51.8%`) | `$65.69` \| `$35.65` |

3. **Concentración de riesgo rojo abierto y amenazas pre-24h (`Table 3C`)**:
   - **`M1_CycleV1` (`25` rojas, `$184.65` totales)**: `RIVERUSDT Short x1 (C)` `-$45.97` (`dist_liq = 11.69%`), `1000PEPEUSDT Short x3 (MTC)` `-$37.44` (`13.02 h`, `dist_liq = 14.42%`), `ZETAUSDT Long x3 (MTC)` `-$25.34` (`22.42–22.44 h`, `15.14%`), `ALGOUSDT Long x3 (MTC)` `-$24.59` (`17.04%`), `IOTXUSDT Short x3 (MTC)` `-$19.34` (`13.81 h`, **`dist_liq = 13.26%`**), `RIVERUSDT Long x2 (MT)` `-$13.51` (`0.27 h`, **`dist_liq = 13.15%`**), `STRKUSDT Short x3` `-$7.51`, `NMRUSDT Long x2` `-$5.15`, `ENAUSDT Short x2` `-$3.39`, más `3` bebés inmunes (`EDENUSDT Long x2` `-$2.20`, `ENAUSDT Long x1` `-$0.21`).
   - **`M4_CycleV1` (`23` rojas, `$107.73` totales)**: `AVAXUSDT Short x3 (MTC)` `-$30.63` (`5.04 h`, `15.31%`), `ALGOUSDT Long x3 (MTC)` `-$24.87` (`4.66 h`, `17.04%`), **`EDENUSDT Short x3 (MTC)` `-$23.28` (`0.28 h`, `dist_liq = 8.19%`, ya superó `-250 bps` -> `baby_exempt = False`)**, `ADAUSDT Short x3 (MTC)` `-$17.47` (`13.69 h`, `17.08%`), `STRKUSDT Short x3` `-$7.51`, `ENAUSDT Short x1` `-$1.89`, `UNIUSDT Long x3` `-$0.30`, `PENDLEUSDT Short x2` `-$0.07`, más `2` bebés inmunes (`ENAUSDT Long x2` `-$1.70`).
   - **Alerta T-1.42h**: `EDENUSDT Short` en `M4_CycleV1` (`dist_liq = 8.19%`) y `RIVERUSDT Short/Long` en `M1_CycleV1` (`11.69% / 13.15%`) son el riesgo inmediato de liquidación antes de abrir `24.00 h`; en `M1_CycleV1 Micro64`, cualquier liquidación antes de `24.00 h` empujaría `G` (`+$0.65`) por debajo de `0`, dejando el Tier `Micro64` en déficit (`G < G_min`) hasta recuperarlo.

---

## 5. Evidencia Cruda de Integridad y SCAR-LOCK

### 5.1 Micro-Ajuste Autorizado en `lab_integrated_v41_master.py` y Salidas `--self-test`

El único archivo previo modificado bajo autorización explícita es [`scripts/research/lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) (exclusivamente infraestructura: `MK60_IN_FLIGHT_WINDOW_NS = 65_000_000_000`, `validate_markout_parity` fail-closed para `>65s` con conteo `in_flight_mk60_count` para `<=65s`, exclusión sin imputación en Capa 1/L3 manteniendo PnL/E8 intactos, `_norm_non_qa_events_text` en `events_eq`, y Suite 9 en `--self-test`). Verificado con `0` regresión numérica sobre `data_local/audit_v4_18h` (`exit 0`, valores bit-idénticos a [`LAB_INTEGRATED_V41_MASTER_18H.md`](./LAB_INTEGRATED_V41_MASTER_18H.md)).

```text
$ python scripts/research/lab_integrated_v41_master.py --self-test
[PASS] 1. g_sweet Analytical Exactness & Zero Rebound (sigma >= 25)
[PASS] 2. Bachelier-Levy Overflow-Safe Physics & Guards
[PASS] 3. Strict Causal Invariance & Zero Symbol Blacklist
[PASS] 4. ELASTIC_POST_LIQ_LOCK (Storm, Asym Release, Dead-Cat, Recidivism, NaN)
[PASS] 5. Integer CycleFlush Curves (V1/V2/Cvx18/Cvx24) & Monotonicity
[PASS] 6. Exact Integer E8 Conservation (drift_e8 == 0) & Debt Amortization
[PASS] 7. Baby Immunity Rules (<30m/-250bp vs Fast Crash vs 0 Mature)
[PASS] 8. Zero Double-Count Ladder L0->L4 & Synthetic Determinism (seed=42)
[PASS] 9. Markout Parity (>65s Fail-Closed, <=65s In-Flight) & Non-QA Events Eq
ALL 9 SELF-TEST SUITES PASSED (drift_e8 == 0)

$ python scripts/research/audit_v4_22h_delta.py --self-test
[PASS] 1. Exact ratio_bps_ceil
[PASS] 2. Baby Immunity exact boundaries (<30m & uPnL > -250 bps)
[PASS] 3. Causal seal mirror filtering (close_ts_ns <= latest_state.ts_ns)
ALL 3 AUDIT_V4_22H_DELTA SELF-TESTS PASSED
```

### 5.2 Ejecución Limpia de los Bancos de Investigación (`0` Tracebacks) y Verificación SCAR-LOCK

- `test_liq_predictor_offline.py --self-test`: `4/4 PASS` (`exit 0`) | `--snapshot-dir <sealed_p1355>`: `exit 0`, `0 Traceback` (`raw audit_v4_22h` también `exit 0`, `0 Traceback`).
- `lab_18h_v1_v2_v3_convex.py --self-test`: `6/6 PASS` (`exit 0`) | `--snapshot-dir <sealed_p1355>`: `exit 0`, `0 Traceback`.
- `lab_integrated_v41_master.py --self-test`: `9/9 PASS` (`exit 0`) | `--snapshot-dir <sealed_p1355>`: `exit 0`, `0 Traceback` | `--snapshot-dir data_local/audit_v4_18h`: `exit 0`, `0` regresión.
- `audit_v4_22h_delta.py --self-test`: `3/3 PASS` (`exit 0`) | `--snapshot-dir data_local/audit_v4_22h`: `exit 0`, `0 Traceback`.

```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/AUDIT_V4_22H_PRE_UNLOCK.md
?? DOCS/LAB_18H_V1_V2_V3_CONVEX_18H.md
?? DOCS/LAB_INTEGRATED_V41_MASTER_18H.md
?? DOCS/LAB_V2_CONVEX12_FIRST_PASS_15H.md
?? DOCS/LIQ_PREDICTOR_BENCHMARK_15H.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/

$ git diff --stat -- src Cargo.toml deploy scripts/web_observatory scripts/vortex_alfa4_telegram.py scripts/research/test_liq_predictor_offline.py scripts/research/lab_v2_convex12_first_pass.py scripts/research/lab_18h_v1_v2_v3_convex.py
(empty — 0 bytes modificados en producción ni en los 3 scripts congelados previos)
```
