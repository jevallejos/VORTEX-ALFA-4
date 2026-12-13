# VORTEX-ALFA-3 (`51.07 h`) — Auditoría de Transferencia en Solo Lectura hacia VORTEX-ALFA-4.1

> **Estado**: Auditoría SCAR-LOCK en Solo Lectura (`0` bytes modificados en `D:\Desarrollo\VORTEX-ALFA-3\` y `0` bytes en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en los `9` scripts congelados de `D:\Desarrollo\VORTEX-ALFA-4\`) | **Snapshot Auditado**: [`D:\Desarrollo\VORTEX-ALFA-3\data_local\audit_v3_50h\vault_168h`](file:///D:/Desarrollo/VORTEX-ALFA-3/data_local/audit_v3_50h/vault_168h) (`run_id = v13_run_1796912143260267503`, `pulse_seq = 3064`, `obs_h = 51.0674 h`, `global_max_abs_drift_e8 = 0`) | **Script Nuevo**: [`audit_v3_51h_transfer_to_v41.py`](file:///D:/Desarrollo/VORTEX-ALFA-4/scripts/research/audit_v3_51h_transfer_to_v41.py) (`7/7 --self-test`, `exit 0`, stdlib pura, `O(1)` RAM, `i128 E8` `drift_e8 == 0`, 0 listas negras por símbolo) | **Destino**: Decisiones de diseño **VORTEX-ALFA-4.1** previas al corte oficial V4.0 de `56.00 h` (domingo `2026-12-13 11:42 CLT`).

---

## 1. Resumen Ejecutivo, Integridad V3 (`51.07 h`) y Separación Temporal `[PRE_V4_IND_16.4H]` vs `[OVERLAP_V4_34.6H]`

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA Y TEMPORAL ESTRICTA**:
> - **`[EMPIRICAL_REAL_V3]`**: Mediciones directas sobre el baúl V3 sellado en memoria (`close_ts_ns <= latest_state.ts_ns`, `ts_ns <= latest_state.ts_ns`).
> - **`[COUNTERFACTUAL_MODEL]`**: Simulaciones deterministas fuera de línea (`M3_Cycle`, `sig60`, cuarentena sin spread, `E6_cap`) ejecutadas con aritmética exacta `E8` (`assert drift_e8 == 0`) o bloqueo cronológico causal.
> - **`[NON_TRANSFERABLE_TO_CYCLE]`**: Frontera explícita de transferibilidad donde las catástrofes observadas en V3 son `PruneEmergency` (`-10%/-6%` L2A/L2B) y no `IsolatedLiquidation` (`-19.45%` de los brazos `Cycle` en V4).
> - **CERO DOBLE CONTEO V3 + V4**: El arranque exacto de V4.0 (`V4_T0_NS = 1796971296038968486`, `2026-12-11 06:41:36 UTC`) divide V3 en:
>   * **`[PRE_V4_IND_16.4H]`**: `2026-12-10 14:15:43 .. 2026-12-11 06:41:36 UTC` (`16.4313 h`, `pulse_seq = 1..985`) — **100% independiente de V4.0**.
>   * **`[OVERLAP_V4_34.6H]`**: `2026-12-11 06:41:36 .. 2026-12-12 17:19:46 UTC` (`34.6361 h`, `pulse_seq = 986..3064`) — **ventana solapada con V4.0 (PROHIBIDO sumar `N` o `t-stats` con V4.0)**.
>   * **`[FULL_V3_51.1H]`**: Consolidado total V3 (`51.0674 h`).

### 1.1 Veredicto Ejecutivo de las 4 Decisiones para V4.1

1. **Módulo 1 — Tiers `Tier200` y `Tier1000` (e Interpolación `Tier100`)** `[EMPIRICAL_REAL_V3]`:
   - En `STANDARD_12` (`M3_M2Steroids12`), el escalamiento de `$64 -> $2,000` conserva retorno limpio positivo (`EqMTM - W0`: `+1.90%` en `Micro64`, **`+2.56%`** en `Tier200`, `+2.71%` en `Tier500`, **`+2.68%`** en `Tier1000`, `+2.70%` en `Control2000`) con `fill_ratio` medio aun saludable (`0.949 -> 0.902 -> 0.846 -> 0.802 -> 0.745`, mediana `1.000` en todos).
   - En `HIVOL_12` (`M1_HiVol`) y `UNIVERSE_18` (`M4_18Coins`), el `fill_ratio` colapsa de forma fuertemente no-lineal desde `Micro64` (`0.866`/`0.862`) hacia **`Tier200` (`0.719`/`0.706`)** y **`Tier1000` (`0.448`/`0.476`, mediana `0.284`/`0.324`, `p25 = 0.067`/`0.060`)**, comprimiendo el `$/WIN por $100 W0` a la mitad (`$0.04/$0.03 -> $0.02`).
   - **Calibración `Tier100` (`$100`, `clip = $32.81`)**: Interpolado entre `Micro64` y `Tier200` (lineal/log): `fill_ratio` medio `0.937/0.931` (`M3`) y `0.827/0.809` (`M1`), `FeeTax% = 30.50%` (`M3`) / `25.20%` (`M1`). `Tier100` operará muy cerca de `Micro64`, mientras `Tier1000` se comporta ya como escala institucional ilíquida tipo `Control2000` en pares HiVol.
2. **Módulo 2 — `M3_Cycle` y `G_min = 1.5%` + Inmunidad de Zombis Bebés** `[COUNTERFACTUAL_MODEL]` + `[EMPIRICAL_REAL_V3]`:
   - `M3_Cycle` **sí dispara ciclos sanos** entre `28.17 h` y `51.07 h` en `Tier200`, `Tier500`, `Tier1000` y `Control2000` (`1` ciclo completo cada uno, bloqueando en bóveda `$2.04..$2.64`, `$5.46..$6.25`, `$10.94..$12.57` y `$19.91..$21.12` con `drift_e8 == 0`), pero **NO dispara en `Micro64`** (`0` ciclos bajo `L2B_off` porque su micro-posición `XRPUSDT` sin L2B mantiene `r >= 46% > theta = 35%`, mientras que con `TapeL2B` sí cierra en `24.42 h`).
   - **`G_min = 1.5%` NO traba a `M3`**: tanto en `L2B_off` como en `TapeL2B`, la ablación `V3 (G_min = 1.0%)` vs `V3 (G_min = 1.5%)` es **100% idéntica** en los `5` tiers (`t_1st`, `n_cycles`, `Vault$`, `MTM@51h` idénticos al centavo). En Ciclo 1 `M3` pasa de `1.0%` a `1.5%` antes de `24 h` (`14.7..20.2 h`), y en Ciclo 2 todos los tiers terminan en `G` entre `0.6%` y `1.2%` tras el primer flush (`G < 1.0%` y `G < 1.5%` duran exactamente las mismas horas post-flush `16.7..22.9 h` por falta de tiempo restante hasta `51.07 h`).
   - **Inmunidad de Zombis Bebés (`< 30m & > -250bp`) en `STANDARD_12` (`M3`)**: Empíricamente verificada (`[8.0h..50.0h]`, `85` cortes): tasa TP **`90.6%` (`135/149`, `+$25.64`, `0` `PruneEmergency`)** en la cohorte total de bebés y **`88.9%..93.5%`** en el subconjunto estricto de bebés rojos frente a **`37.5%..56.4%`** en rojos maduros `>= 30m`. Alivia la presión en `Tier500/Tier1000` salvando `3..4` bebés en el flush (`+$1.17` a `+$1.98` MTM vs `Baby=OFF` en `V1`, aunque reduce el peso `L_baby/L_red` solo `0.74%..1.10%` cuando `M3` tiene pocos zombis maduros).
3. **Módulo 3 — Barrido `sig60 {60..150}` y Cuarentena Sin Spread** `[COUNTERFACTUAL_MODEL]` + `[NON_TRANSFERABLE_TO_CYCLE]`:
   - **Falla en `PRE_V4_IND` (`M1`) y en `LOSO Ex-EDEN / Ex-ED/RV`**:
     * `sig60 <= 60` y `<= 80` destruyen valor en `[PRE_V4_IND_16.4H]` de `M1` (`-$46.36` y `-$19.81`, sacrificando `27.9%` y `17.8%` de TPs). En `sig60 >= 100`, `[PRE_V4_IND]` pasa a positivo (`+$5.90` `s<=100`, `+$33.95` `s<=150` en `M1`; `+$127.27..+$146.67` en `M4`), pero **todo el beneficio >`80` bps desaparece al excluir `EDENUSDT`**: en `FULL_Ex-EDEN` `sig60 <= 100/120/150` ahorra apenas `1/72` catástrofes en `M1` (`-$53.93..-12.27`) y `0/12` en `M4` (`$0.00`); en `FULL_Ex-ED/RV` salva **`0/41` (`M1`) y `0/12` (`M4`)** en todo el rango `60..150`.
     * **Escala-dependencia**: En `M1 FULL`, `Micro64`/`Tier200` prefieren `s<=60..100` (`+$10.63`/`+$22.80`), mientras `Control2000` prefiere `s<=150` (`+$65.95`) porque los tiers grandes tienen `fill_ratio` bajo en TPs de alta volatilidad.
   - **Cuarentena Sin Spread (`Q_FIX_2h` / `Q_VOL_CALM`)**:
     * Aunque en `[FULL_V3]` `Q_VOL_CALM` captura `85/136` (`+$304.38`, `p50` desbloqueo `110 min`) en `M1` y `54/76` (`+$288.70`) en `M4`, al analizar **`[PRE_V4_IND]` y `LOSO Ex-ED/RV`** solo **`Q_FIX_2h` en `M1`** logra aporte marginal positivo en todas las cohortes (`PRE`: `+$6.70` atop `s<=60`; `FULL_Ex-ED/RV`: `+7/41`, `+$5.73` atop `s<=60`), mientras en **`M4 Ex-EDEN`** y **`M4 Ex-ED/RV`** **todas las cuarentenas** son negativas (`-$17.99` a `-$68.89`, `0/12` catástrofes extra). Además, **no existe base empírica para bloqueo asimétrico/latigo**: `65.6%` (`M1`) y `68.9%` (`M4`) de las repeticiones ocurren en el **mismo lado**, no en el opuesto.
   - **Frontera `[NON_TRANSFERABLE_TO_CYCLE]`**: `Q_FIX_2h` y `sig60 <= {80,100,150}` deben **re-calibrarse mañana contra `IsolatedLiquidation (-19.45%)` en V4 `56.00 h`**.
4. **Módulo 4 — Spillover `EXTRA_6 -> STANDARD_12` y Contrafactual `E6_cap {3,4,5}`** `[EMPIRICAL_REAL_V3 + COUNTERFACTUAL_MODEL]`:
   - En `M4` (`MAX_TOTAL_SLOTS = 10`), `EXTRA_6` ocupa **`>= 4` slots en `79.2%..89.8%`** de los `3,064` minutos (`>= 5` en `52.2%..55.3%`, `6` en `10.6%..14.3%`, `>= 7` es `0%` por `|EXTRA_6| = 6`), y empuja al límite direccional `same_side >= 5` en **`56.1%..79.1%`** de los minutos (`97%..100%` con `>= 2` slots `E6` en el lado saturado).
   - Como consecuencia, `M4` multiplica los vetos `slot_cap` por **`18.39x`** (`1,987,756` vs `108,098` en `M3`), amputando **`-47.95%`** de los trades de `STANDARD_12` (`330` vs `634`) y **`-$55.44`** en `EqAdj$` acumulado (`+$45.34` vs `+$100.78`).
   - **`E6_cap = 3` (y `4`) sí alivia fuertemente el spillover**: devuelve **`477.5` slot-horas (`14,333` min-tier)** a `STANDARD_12`, colapsa la saturación `same_side >= 5` en **-95.8%** (`10,237 -> 430` min-tier acumulados) y simultáneamente mejora `E6 MTM` en `+$269.62` (`28/76` catástrofes evitadas), con coste de `26.5%..43.2%` TPs de `E6` bloqueados (`E6_cap = 4` ofrece un compromiso más suave: `272.9` slot-horas devueltas, `same_side >= 5` `-64.8%`, `+$182.69` `E6 MTM`).

### 1.2 Integridad del Snapshot V3 (`51.07 h`, `pulse_seq = 3064`) y Hallazgo Honesto sobre `M3`

- **Sellado Causal**: `latest_state.ts_ns = 1797095986071936490` (`2026-12-12 17:19:46 UTC`), `v3_t0_ns = 1796912143260267503` (`2026-12-10 14:15:43 UTC`), `obs_h = 51.067448 h`, `global_max_abs_drift_e8 = 0`. Se recortaron exactamente `4` trades trailing (`2` en `M1`, `2` en `M4`, `0` en `M3`/`M2`/`M0`).
- **Corrupción `markout_update` (`|mo*| > 2,000 bps`)**: `125` eventos detectados (`88` en `M1`, `32` en `M4`, `5` en `M3`), **`115` en `PruneEmergency` y `10` en `PruneAntiStub`** — y **`0 / 12,801` (`0.00%`) en `TakeProfitSv`**.
- **Corrección / Revelación Explícita sobre `M3_M2Steroids12` (`STANDARD_12`)**: `M3` tuvo efectivamente **`0` `IsolatedLiquidation`**, pero **NO `0` `PruneEmergency`**: registró `6` `PruneAntiStub` y **`4` `PruneEmergency`** (`tid = 347..350` en `Micro64`, `Tier200`, `Tier500`, `Tier1000`; `0` en `Control2000`). Todos pertenecen al mismo micro-fill parcial `XRPUSDT Long` abierto en `h = 0.27` (`qty = 7.2 XRP`, `filled_notional = $5.84`, `entry = 0.8110`, `exit = 0.7623`, `mae = 600.5 bps`, `net = -$0.3548` en cada uno de los `4` tiers) cerrado por regla **L2B** (`hold >= 24h & mae >= 600 bps`) en `h = 24.37`. Tras `h = 24.37`, `XRPUSDT` osciló en `[0.7615, 0.7863]` (cierre `0.7823`, lejos de `liq_px = 0.6533`), por lo que bajo `M3_Cycle` (donde L2A/L2B están desactivados) esa posición sobrevive hasta ser barrida por `CycleFlush` o valorada MTM sin liquidarse.

| Brazo V3 | Enum JSON | Trades Sellados | Trailing Trim | `TP / Stub / Emg / Liq` | `MaxDrift` | `MkUpd` | `Mk > 2000bp` | `TP Corrupt` |
|---|---|---:|---:|---|---:|---:|---:|---:|
| `M3_M2Steroids12` | `M3M2Steroids12` | `634` | `0` | `624 / 6 / 4 / 0` | `0` | `634` | `5` (`4` Emg, `1` Stub) | **`0`** |
| `M1_HiVol` | `M1M2SteroidsHiVol` | `6,417` | `2` | `6,231 / 50 / 136 / 0` | `0` | `6,414` | `88` (`82` Emg, `6` Stub) | **`0`** |
| `M4_18Coins` | `M4M2Steroids18` | `4,157` | `2` | `4,036 / 45 / 76 / 0` | `0` | `4,154` | `32` (`29` Emg, `3` Stub) | **`0`** |
| `M2_GreenOptSv` | `M2GreenOptSv` | `524` | `0` | `524 / 0 / 0 / 0` | `0` | `524` | `0` | **`0`** |
| `M0_Gen2Sv` | `M0Gen2Sv` | `1,386` | `0` | `1,386 / 0 / 0 / 0` | `0` | `1,386` | `0` | **`0`** |

*(Nota metodológica de Módulo 1: `LedgReal$`, `uPnL$`, `Eq-W0$` y `Vault$` en `[PRE_V4_IND_16.4H]` se anclan al pulso `985` `ts = 1796971244082015606`; solo `1` trade de todo V3 cerró en los `52s` entre el pulso `985` y `V4_T0_NS` (`M1 Tier1000 tid=2749 EDENUSDT TakeProfitSv +$0.09`), por lo que en `[OVERLAP]` `LedgReal$`, `uPnL$`, `Eq-W0$` y `Vault$` reportan el delta exacto `pulse 3064 - pulse 985` garantizando `PRE + OVL == FULL` al nanodólar. `slot_cap` solo existe acumulado en `latest_state.json` -> `N/A` en `PRE`/`OVL`.)*

---

## 2. Módulo 1: Radiografía Empírica de `Tier200` y `Tier1000` (vs `Micro64` y `Control2000`) `[EMPIRICAL_REAL_V3]`

### 2.1 `M3_M2Steroids12` (`STANDARD_12`) en `[PRE_V4_IND]`, `[OVERLAP]` y `[FULL_51.1H]`

| Corte | Tier | `Tr` | `TP/St/Em/Lq` | `WR%` | `FR mean/p25/p50` | `$/WIN` (`$/100W0`) | `FeeTax%` | `ClosNet$` | `LedgReal$` | `uPnL$` | `Eq-W0$` (`%W0`) | `Vault$` | `SlotCap` |
|---|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| `PRE_16.4H` | `Micro64` | `60` | `60/0/0/0` | `100.00%` | `0.947/1.000/1.000` | `$0.02` (`$0.03`) | `30.67%` | `+$1.03` | `+$1.02` | `-$0.35` | `+$0.67` (`+1.05%`) | `$0.00` | `N/A` |
| `PRE_16.4H` | **`Tier200`** | `56` | `55/1/0/0` | `98.21%` | `0.874/1.000/1.000` | `$0.06` (`$0.03`) | `29.54%` | `+$3.02` | `+$3.03` | `-$1.42` | `+$1.62` (`+0.81%`) | `$0.00` | `N/A` |
| `PRE_16.4H` | `Tier500` | `56` | `55/1/0/0` | `98.21%` | `0.789/0.521/1.000` | `$0.13` (`$0.03`) | `28.94%` | `+$7.05` | `+$7.02` | `-$5.63` | `+$1.38` (`+0.28%`) | `$0.00` | `N/A` |
| `PRE_16.4H` | **`Tier1000`** | `55` | `54/1/0/0` | `98.18%` | `0.724/0.258/1.000` | `$0.24` (`$0.02`) | `28.35%` | `+$13.13` | `+$13.02` | `-$12.66` | `+$0.36` (`+0.04%`) | `$0.00` | `N/A` |
| `PRE_16.4H` | `Control2000` | `60` | `57/3/0/0` | `95.00%` | `0.648/0.099/1.000` | `$0.46` (`$0.02`) | `28.08%` | `+$25.91` | `+$25.65` | `-$26.52` | `-$0.86` (`-0.04%`) | `$0.00` | `N/A` |
| `OVL_34.6H` | `Micro64` | `74` | `73/0/1/0` | `98.65%` | `0.951/1.000/1.000` | `$0.02` (`$0.03`) | `30.81%` | `+$0.91` | `+$0.92` | `-$0.37` | `+$0.55` (`+0.85%`) | `$0.00` | `N/A` |
| `OVL_34.6H` | **`Tier200`** | `68` | `67/0/1/0` | `98.53%` | `0.925/1.000/1.000` | `$0.06` (`$0.03`) | `30.06%` | `+$3.45` | `+$3.44` | `+$0.07` | `+$3.51` (`+1.75%`) | `$0.00` | `N/A` |
| `OVL_34.6H` | `Tier500` | `68` | `67/0/1/0` | `98.53%` | `0.893/1.000/1.000` | `$0.14` (`$0.03`) | `29.50%` | `+$9.16` | `+$9.18` | `+$3.00` | `+$12.18` (`+2.44%`) | `$0.00` | `N/A` |
| `OVL_34.6H` | **`Tier1000`** | `69` | `68/0/1/0` | `98.55%` | `0.864/1.000/1.000` | `$0.28` (`$0.03`) | `29.32%` | `+$18.51` | `+$18.59` | `+$7.88` | `+$26.47` (`+2.65%`) | `$0.00` | `N/A` |
| `OVL_34.6H` | `Control2000` | `68` | `68/0/0/0` | `100.00%` | `0.831/1.000/1.000` | `$0.55` (`$0.03`) | `28.48%` | `+$37.26` | `+$37.46` | `+$17.45` | `+$54.91` (`+2.75%`) | `$0.00` | `N/A` |
| `FULL_51.1H` | `Micro64` | `134` | `133/0/1/0` | `99.25%` | `0.949/1.000/1.000` | `$0.02` (`$0.03`) | `30.74%` | `+$1.94` | `+$1.94` | `-$0.72` | `+$1.22` (`+1.90%`) | `$0.00` | `22,778` |
| `FULL_51.1H` | **`Tier200`** | `124` | `122/1/1/0` | `98.39%` | `0.902/1.000/1.000` | `$0.06` (`$0.03`) | `29.83%` | `+$6.48` | `+$6.47` | `-$1.35` | `+$5.13` (**`+2.56%`**) | `$0.00` | `21,127` |
| `FULL_51.1H` | `Tier500` | `124` | `122/1/1/0` | `98.39%` | `0.846/1.000/1.000` | `$0.14` (`$0.03`) | `29.26%` | `+$16.21` | `+$16.20` | `-$2.64` | `+$13.56` (`+2.71%`) | `$0.00` | `21,290` |
| `FULL_51.1H` | **`Tier1000`** | `124` | `122/1/1/0` | `98.39%` | `0.802/0.859/1.000` | `$0.26` (`$0.03`) | `28.93%` | `+$31.64` | `+$31.61` | `-$4.78` | `+$26.83` (**`+2.68%`**) | `$0.00` | `22,355` |
| `FULL_51.1H` | `Control2000` | `128` | `125/3/0/0` | `97.66%` | `0.745/0.322/1.000` | `$0.51` (`$0.03`) | `28.32%` | `+$63.17` | `+$63.11` | `-$9.07` | `+$54.04` (`+2.70%`) | `$0.00` | `20,548` |

### 2.2 `M1_HiVol` (`HIVOL_12`) y `M4_18Coins` (`UNIVERSE_18`) en `[PRE_V4_IND]`, `[OVERLAP]` y `[FULL_51.1H]`

| Brazo / Corte | Tier | `Tr` | `TP/St/Em/Lq` | `WR%` | `FR mean/p25/p50` | `$/WIN` (`$/100W0`) | `FeeTax%` | `ClosNet$` | `LedgReal$` | `uPnL$` | `Eq-W0$` (`%W0`) | `Vault$` | `SlotCap` |
|---|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| `M1 PRE_16.4H` | `Micro64` | `617` | `609/2/6/0` | `98.70%` | `0.863/0.948/1.000` | `$0.02` (`$0.03`) | `25.31%` | `+$6.41` | `+$6.37` | `-$4.83` | `+$1.54` (`+2.41%`) | `$3.25` | `N/A` |
| `M1 PRE_16.4H` | **`Tier200`** | `583` | `575/2/6/0` | `98.63%` | `0.704/0.304/1.000` | `$0.06` (`$0.03`) | `24.89%` | `+$16.46` | `+$16.39` | `-$14.87` | `+$1.52` (`+0.76%`) | `$8.09` | `N/A` |
| `M1 PRE_16.4H` | `Tier500` | `545` | `536/3/6/0` | `98.35%` | `0.569/0.121/0.571` | `$0.12` (`$0.02`) | `23.99%` | `+$37.85` | `+$37.47` | `-$20.66` | `+$16.82` (`+3.36%`) | `$20.37` | `N/A` |
| `M1 PRE_16.4H` | **`Tier1000`** | `517` | `504/6/7/0` | `97.68%` | `0.451/0.061/0.281` | `$0.20` (`$0.02`) | `23.35%` | `+$29.19` | `+$28.68` | `-$25.97` | `+$2.70` (`+0.27%`) | `$10.47` | `N/A` |
| `M1 PRE_16.4H` | `Control2000` | `487` | `471/9/7/0` | `96.92%` | `0.349/0.031/0.152` | `$0.32` (`$0.02`) | `22.45%` | `+$23.76` | `+$23.25` | `-$35.31` | `-$12.05` (`-0.60%`) | `$0.00` | `N/A` |
| `M1 OVL_34.6H` | `Micro64` | `785` | `762/3/20/0` | `97.07%` | `0.869/1.000/1.000` | `$0.02` (`$0.04`) | `25.34%` | `-$14.97` | `-$15.06` | `+$3.45` | `-$11.60` (`-18.13%`) | `$0.00` | `N/A` |
| `M1 OVL_34.6H` | **`Tier200`** | `764` | `739/5/20/0` | `96.73%` | `0.731/0.375/1.000` | `$0.06` (`$0.03`) | `24.78%` | `-$28.80` | `-$28.92` | `+$10.37` | `-$18.55` (`-9.28%`) | `$0.00` | `N/A` |
| `M1 OVL_34.6H` | `Tier500` | `626` | `598/6/22/0` | `95.69%` | `0.554/0.136/0.518` | `$0.14` (`$0.03`) | `23.37%` | `-$56.58` | `-$57.63` | `-$7.00` | `-$64.63` (`-12.93%`) | `$0.00` | `N/A` |
| `M1 OVL_34.6H` | **`Tier1000`** | `737` | `712/4/21/0` | `96.61%` | `0.446/0.079/0.302` | `$0.21` (`$0.02`) | `21.57%` | `-$77.09` | `-$85.51` | `-$8.50` | `-$94.01` (`-9.40%`) | `$0.00` | `N/A` |
| `M1 OVL_34.6H` | `Control2000` | `756` | `725/10/21/0` | `96.16%` | `0.323/0.036/0.130` | `$0.33` (`$0.02`) | `20.50%` | `-$46.89` | `-$46.52` | `-$12.50` | `-$59.02` (`-2.95%`) | `$0.00` | `N/A` |
| **`M1 FULL_51.1H`** | `Micro64` | `1,402` | `1371/5/26/0` | `97.79%` | `0.866/1.000/1.000` | `$0.02` (`$0.04`) | `25.33%` | `-$8.56` | `-$8.68` | `-$1.38` | `-$10.06` (`-15.71%`) | `$3.25` | `280,484` |
| **`M1 FULL_51.1H`** | **`Tier200`** | `1,347` | `1314/7/26/0` | `97.55%` | **`0.719/0.324/1.000`** | `$0.06` (`$0.03`) | `24.83%` | `-$12.33` | `-$12.53` | `-$4.51` | `-$17.03` (**`-8.52%`**) | `$8.09` | `270,943` |
| **`M1 FULL_51.1H`** | `Tier500` | `1,171` | `1134/9/28/0` | `96.93%` | `0.561/0.125/0.542` | `$0.13` (`$0.03`) | `23.66%` | `-$18.73` | `-$20.16` | `-$27.66` | `-$47.82` (`-9.56%`) | `$20.37` | `309,293` |
| **`M1 FULL_51.1H`** | **`Tier1000`** | `1,254` | `1216/10/28/0` | `97.05%` | **`0.448/0.067/0.284`** | `$0.21` (`$0.02`) | `22.28%` | `-$47.90` | `-$56.83` | `-$34.47` | `-$91.30` (**`-9.13%`**) | `$10.47` | `301,730` |
| **`M1 FULL_51.1H`** | `Control2000` | `1,243` | `1196/19/28/0` | `96.46%` | `0.333/0.033/0.134` | `$0.33` (`$0.02`) | `21.26%` | `-$23.13` | `-$23.27` | `-$47.81` | `-$71.07` (`-3.55%`) | `$0.00` | `273,291` |
| `M4 PRE_16.4H` | `Micro64` | `410` | `406/0/4/0` | `99.02%` | `0.875/0.954/1.000` | `$0.02` (`$0.03`) | `26.62%` | `+$1.75` | `+$1.71` | `-$3.30` | `-$1.59` (`-2.49%`) | `$2.60` | `N/A` |
| `M4 PRE_16.4H` | **`Tier200`** | `364` | `358/3/3/0` | `98.35%` | `0.731/0.340/1.000` | `$0.05` (`$0.03`) | `26.19%` | `+$3.37` | `+$3.31` | `-$9.48` | `-$6.17` (`-3.08%`) | `$4.02` | `N/A` |
| `M4 PRE_16.4H` | `Tier500` | `404` | `396/5/3/0` | `98.02%` | `0.600/0.136/0.709` | `$0.12` (`$0.02`) | `25.58%` | `+$5.55` | `+$5.37` | `-$21.19` | `-$15.82` (`-3.16%`) | `$10.11` | `N/A` |
| `M4 PRE_16.4H` | **`Tier1000`** | `438` | `426/8/4/0` | `97.26%` | `0.501/0.065/0.404` | `$0.20` (`$0.02`) | `24.73%` | `+$28.36` | `+$28.16` | `-$23.09` | `+$5.07` (`+0.51%`) | `$20.19` | `N/A` |
| `M4 PRE_16.4H` | `Control2000` | `437` | `425/8/4/0` | `97.25%` | `0.409/0.034/0.221` | `$0.35` (`$0.02`) | `23.80%` | `+$26.93` | `+$26.56` | `-$41.90` | `-$15.34` (`-0.77%`) | `$20.05` | `N/A` |
| `M4 OVL_34.6H` | `Micro64` | `444` | `433/0/11/0` | `97.52%` | `0.851/0.798/1.000` | `$0.02` (`$0.03`) | `25.90%` | `-$9.23` | `-$9.19` | `-$0.33` | `-$9.51` (`-14.87%`) | `$0.00` | `N/A` |
| `M4 OVL_34.6H` | **`Tier200`** | `401` | `389/2/10/0` | `97.01%` | `0.683/0.243/1.000` | `$0.05` (`$0.03`) | `25.27%` | `-$16.91` | `-$16.84` | `+$1.21` | `-$15.63` (`-7.81%`) | `$0.00` | `N/A` |
| `M4 OVL_34.6H` | `Tier500` | `384` | `371/3/10/0` | `96.61%` | `0.554/0.099/0.610` | `$0.11` (`$0.02`) | `24.62%` | `-$35.72` | `-$35.53` | `+$4.81` | `-$30.73` (`-6.15%`) | `$0.00` | `N/A` |
| `M4 OVL_34.6H` | **`Tier1000`** | `441` | `421/7/13/0` | `95.69%` | `0.450/0.052/0.305` | `$0.19` (`$0.02`) | `24.11%` | `-$87.72` | `-$87.28` | `+$15.57` | `-$71.71` (`-7.17%`) | `$0.00` | `N/A` |
| `M4 OVL_34.6H` | `Control2000` | `434` | `411/9/14/0` | `94.93%` | `0.337/0.026/0.152` | `$0.30` (`$0.01`) | `23.30%` | `-$132.01` | `-$131.44` | `+$25.81` | `-$105.63` (`-5.28%`) | `$0.00` | `N/A` |
| **`M4 FULL_51.1H`** | `Micro64` | `854` | `839/0/15/0` | `98.24%` | `0.862/0.875/1.000` | `$0.02` (`$0.03`) | `26.25%` | `-$7.48` | `-$7.48` | `-$3.63` | `-$11.11` (`-17.35%`) | `$2.60` | `376,019` |
| **`M4 FULL_51.1H`** | **`Tier200`** | `765` | `747/5/13/0` | `97.65%` | **`0.706/0.285/1.000`** | `$0.05` (`$0.03`) | `25.72%` | `-$13.54` | `-$13.53` | `-$8.27` | `-$21.80` (**`-10.90%`**) | `$4.02` | `437,447` |
| **`M4 FULL_51.1H`** | `Tier500` | `788` | `767/8/13/0` | `97.34%` | `0.578/0.119/0.637` | `$0.11` (`$0.02`) | `25.13%` | `-$30.17` | `-$30.16` | `-$16.39` | `-$46.55` (`-9.31%`) | `$10.11` | `420,791` |
| **`M4 FULL_51.1H`** | **`Tier1000`** | `879` | `847/15/17/0` | `96.47%` | **`0.476/0.060/0.324`** | `$0.20` (`$0.02`) | `24.44%` | `-$59.37` | `-$59.11` | `-$7.52` | `-$66.64` (**`-6.66%`**) | `$20.19` | `369,296` |
| **`M4 FULL_51.1H`** | `Control2000` | `871` | `836/17/18/0` | `96.10%` | `0.373/0.030/0.167` | `$0.32` (`$0.02`) | `23.58%` | `-$105.08` | `-$104.89` | `-$16.08` | `-$120.97` (`-6.05%`) | `$20.05` | `384,203` |

### 2.3 Diagnóstico de No-Linealidad (`Tier200` & `Tier1000`) e Interpolación `Tier100` (`$100`)

1. **Degradación no-lineal de `fill_ratio`**:
   - En `M3` (`STANDARD_12`), la caída de `fill_ratio` medio es suave (`0.949 -> 0.902` en `Tier200`, `-4.7 pp`; `0.802` en `Tier1000`, `-14.7 pp`; mediana `1.000` en los `5` tiers) y el retorno porcentual `EqMTM-W0%` **mejora** con la escala (`+1.90%` -> **`+2.56%`** en `Tier200`, **`+2.68%`** en `Tier1000`) por menor fricción relativa de `PruneAntiStub` y leve caída de `FeeTax%` (`30.74% -> 28.93%`).
   - En `M1` y `M4` (universos HiVol), el `fill_ratio` cae de forma abrupta: de `Micro64` (`0.866`/`0.862`) a **`Tier200` (`0.719`/`0.706`, `p25` colapsa de `1.00`/`0.88` a `0.32`/`0.28`)**, y en **`Tier1000` (`0.448`/`0.476`, mediana `0.284`/`0.324`, `p25 = 0.067`/`0.060`)**. Esto genera una **paradoja de escala**: los TPs se truncan al `28%–32%` del clip objetivo mientras los zombis más lentos siguen acumulando rellenos parciales (o caen a `Control2000` con pérdidas porcentuales menores solo porque se llenan menos en entradas tóxicas de `1` segundo).
2. **Interpolación Calibrada para `Tier100` (`W0 = $100`, `clip = $32.81` vs `minNotional = $5.00`)** `[COUNTERFACTUAL_MODEL]`:
   - `M3`: `FR_mean = 0.937` (lineal) / `0.931` (log), `FR_p50 = 1.000`, `$/WIN = $0.03`, `FeeTax% = 30.50%` (lin) / `30.38%` (log), `Eq-W0% = +2.08%` / `+2.16%`.
   - `M1`: `FR_mean = 0.827` (lin) / `0.809` (log), `FR_p50 = 1.000`, `$/WIN = $0.03`, `FeeTax% = 25.20%` / `25.13%`, `Eq-W0% = -13.81%` / `-12.89%`.
   - `M4`: `FR_mean = 0.821` (lin) / `0.801` (log), `FR_p50 = 1.000`, `$/WIN = $0.03`, `FeeTax% = 26.11%` / `26.04%`, `Eq-W0% = -15.64%` / `-14.83%`.
   - **Implicación V4.1**: `Tier100` captura casi la totalidad de la liquidez L1 de `Micro64` (`> 80%` fill medio y mediana `100%`) superando cómodamente el umbral `minNotional = $5.00` (`clip/min = 6.56x`), mientras `Tier1000` ya sufre restricción de profundidad de libro (`~45–48%` fill medio) idéntica a `Control2000`.

---

## 3. Módulo 2: Simulación Exacta `i128 E8` de `M3_Cycle` (`51.07 h`) e Inmunidad de Zombis Bebés

### 3.1 Reconstrucción Exacta `E8` y Resultados de `CycleFlush` (`NET_50_50 + Carve-Out`) `[COUNTERFACTUAL_MODEL]`

La reconstrucción cronológica verificó **`active_pos == zombies_open` en `15,320 / 15,320` pulsos (`3,064 x 5` tiers)** y **`diff_e8 == 0` nanodólares** en `Hold (TapeL2B)` contra `latest_state.json` en los `5` tiers (`max_abs_drift_e8 == 0` en todas las corridas). En modo primario **`L2B_OFF_CYCLE_EXACT`** (los `4` micro-fills `XRPUSDT` `tid=347..350` no se cierran a `24.37 h` porque `M3_Cycle` desactiva L2A/L2B):

| Tier | Política (`L2B_off`) | `Baby` | `t_1st` | `Cyc` | `Vault$` | `OpWal$` | `MTM@1st$` | `MTM@51h$` | `dHold$` | `h<1.0%` | `h<1.5%` | `Cyc2<1.5` | `BbySv` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Micro64` | `Hold` / `V1..V3` / `T0C` | `OFF/ON` | `NONE` | **`0`** | `$0.00` | `$66.29` | `N/A` | `$65.36` | `+$0.00` | `8.45` | `15.00` | `0.00` | `0` |
| **`Tier200`** | `Hold` | `OFF` | `NONE` | `0` | `$0.00` | `$206.83` | `N/A` | `$205.27` | `+$0.00` | `8.47` | `16.97` | `0.00` | `0` |
| `Tier200` | `V1@24h` | `OFF/ON` | `51.07h` | `1` | `$2.64` | `$202.64` | `$205.27` | `$205.27` | `+$0.00` | `8.47` | `16.97` | `0.00` | `0` |
| `Tier200` | `V2@24h` | `OFF/ON` | `38.50h` | `1` | `$2.48` | `$202.86` | `$204.97` | `$205.34` | `+$0.07` | `21.03` | `29.53` | `12.57` | `0` |
| `Tier200` | `V3@24h` | `OFF / ON` | `47.50h / 48.70h` | `1` | `$2.20 / $2.25` | `$202.47 / $202.42` | `$204.40 / $204.51` | `$204.67` | `-$0.60` | `12.03 / 10.83` | `20.53 / 19.33` | `3.57 / 2.37` | `0` |
| `Tier200` | `Theta0_Cong@24h` | `OFF / ON` | `33.87h / 35.00h` | `1` | `$2.17 / $2.04` | `$202.67 / $202.54` | `$204.35 / $204.09` | `$203.99 / $204.59` | `-$1.28 / -$0.69` | `25.67 / 24.53` | `34.17 / 33.03` | `17.20 / 16.07` | `0` |
| **`Tier500`** | `Hold` | `OFF` | `NONE` | `0` | `$0.00` | `$516.55` | `N/A` | `$513.70` | `+$0.00` | `8.47` | `17.57` | `0.00` | `0` |
| `Tier500` | `V1@24h` | `OFF / ON` | `33.85h / 33.85h` | `1` | `$6.12 / $6.25` | `$507.32 / $508.36` | `$512.24` | `$511.30 / $512.47` | `-$2.40 / -$1.24` | `25.68` | `34.78` | `17.22` | `0 / 3` |
| `Tier500` | `V2@24h` | `OFF / ON` | `33.83h / 33.83h` | `1` | `$5.56 / $5.70` | `$507.73 / $508.55` | `$511.13` | `$511.15 / $512.11` | `-$2.56 / -$1.60` | `25.70` | `34.80` | `17.23` | `0 / 3` |
| `Tier500` | `V3@24h` | `OFF / ON` | `33.98h / 34.33h` | `1` | `$5.78 / $6.25` | `$506.99 / $508.37` | `$511.56` | `$512.77 / $512.48` | `-$0.93 / -$1.22` | `25.55 / 25.20` | `34.65 / 34.30` | `17.08 / 16.73` | `0 / 4` |
| `Tier500` | `Theta0_Cong@24h` | `OFF/ON` | `33.75h` | `1` | `$5.46` | `$508.32` | `$510.92` | `$511.64` | `-$2.07` | `25.78` | `34.88` | `17.32` | `0` |
| **`Tier1000`** | `Hold` | `OFF` | `NONE` | `0` | `$0.00` | `$1,031.96` | `N/A` | `$1,026.97` | `+$0.00` | `8.53` | `20.20` | `0.00` | `0` |
| `Tier1000` | `V1@24h` | `OFF / ON` | `33.83h / 33.83h` | `1` | `$11.15 / $11.42` | `$1,015.49 / $1,017.20` | `$1,022.29` | `$1,022.35 / $1,024.33` | `-$4.62 / -$2.64` | `25.77` | `37.43` | `17.23` | `0 / 3` |
| `Tier1000` | `V2@24h` | `OFF/ON` | `33.75h` | `1` | `$10.94` | `$1,016.74` | `$1,021.87` | `$1,023.39` | `-$3.59` | `25.85` | `37.52` | `17.32` | `0` |
| `Tier1000` | `V3@24h` | `OFF / ON` | `33.98h / 34.25h` | `1` | `$11.72 / $12.57` | `$1,014.59 / $1,016.78` | `$1,023.44` | `$1,026.31 / $1,025.07` | `-$0.67 / -$1.91` | `25.62 / 25.35` | `37.28 / 37.02` | `17.08 / 16.82` | `0 / 3` |
| `Tier1000` | `Theta0_Cong@24h` | `OFF/ON` | `33.75h` | `1` | `$10.94` | `$1,016.74` | `$1,021.87` | `$1,023.39` | `-$3.59` | `25.85` | `37.52` | `17.32` | `0` |
| **`Control2000`** | `Hold` | `OFF` | `NONE` | `0` | `$0.00` | `$2,063.11` | `N/A` | `$2,054.04` | `+$0.00` | `8.73` | `20.22` | `0.00` | `0` |
| `Control2000` | `V1@24h` | `OFF / ON` | `28.18h / 28.17h` | `1` | `$20.94 / $20.22` | `$2,034.84 / $2,035.79` | `$2,041.89 / $2,039.81` | `$2,047.21 / $2,047.44` | `-$6.83 / -$6.61` | `31.62 / 31.63` | `43.10 / 43.12` | `22.88 / 22.90` | `0 / 2` |
| `Control2000` | `V2@24h` | `OFF / ON` | `28.18h / 28.18h` | `1` | `$20.94 / $21.12` | `$2,034.84 / $2,036.05` | `$2,041.89` | `$2,047.21 / $2,048.60` | `-$6.83 / -$5.45` | `31.62` | `43.10` | `22.88` | `0 / 1` |
| `Control2000` | `V3@24h` | `OFF/ON` | `28.20h` | `1` | `$20.29` | `$2,035.21` | `$2,040.58` | `$2,046.93` | `-$7.11` | `31.60` | `43.08` | `22.87` | `0` |
| `Control2000` | `Theta0_Cong@24h` | `OFF / ON` | `28.17h / 28.17h` | `1` | `$19.91 / $20.22` | `$2,033.80 / $2,035.79` | `$2,039.81` | `$2,045.13 / $2,047.44` | `-$8.91 / -$6.61` | `31.63` | `43.12` | `22.90` | `0 / 2` |

### 3.2 Ablación `G_min = 1.5%` de `V3` vs `1.0%` y Sensibilidad `Tape-L2B Carve-Out`

| Variante | `Micro64` (`t_1st` / `Vlt$`) | `Tier200` (`t_1st` / `Vlt$`) | `Tier500` (`t_1st` / `Vlt$`) | `Tier1000` (`t_1st` / `Vlt$`) | `Control2000` (`t_1st` / `Vlt$`) |
|---|---|---|---|---|---|
| `V3@24h (Gmin=1.0%, L2Boff)` | `NONE` / `$0.00` | `48.70h` / `$2.25` | `34.33h` / `$6.25` | `34.25h` / `$12.57` | `28.20h` / `$20.29` |
| `V3@24h (Gmin=1.5%, L2Boff)` | `NONE` / `$0.00` | `48.70h` / `$2.25` | `34.33h` / `$6.25` | `34.25h` / `$12.57` | `28.20h` / `$20.29` |
| `V3@24h (Gmin=1.0%, TapeL2B)` | `24.42h` / `$0.43` | `32.05h` / `$2.12` | `32.27h` / `$5.35` | `28.60h` / `$10.20` | `28.20h` / `$20.29` |
| `V3@24h (Gmin=1.5%, TapeL2B)` | `24.42h` / `$0.43` | `32.05h` / `$2.12` | `32.27h` / `$5.35` | `28.60h` / `$10.20` | `28.20h` / `$20.29` |

- **Diagnóstico claro de `G_min = 1.5%` en `M3`**: **NO bloquea ni retrasa ningún ciclo en `M3` (`0.00 h` de diferencia entre `1.0%` y `1.5%`)**. En `h = 24.00 h`, los `5` tiers ya presentan `G` entre `1.58%` (`Control2000`) y `1.89%` (`Micro64`), de modo que todos superan `1.5%` antes de desbloquear el candado de `24 h`. La ausencia de un segundo ciclo antes de `51.07 h` se debe al propio candado `LOCKED_24H` (solo `16.7..22.9 h` restantes tras el primer flush, durante las cuales `G_ciclo2` apenas alcanza `0.6%..1.2%`, por lo que `h < 1.0%` y `h < 1.5%` coinciden al minuto en Ciclo 2).
- **Por qué `Micro64` quedó en `0` ciclos bajo `L2B_off`**: el micro-fill fijo `XRPUSDT` (`-$0.3548` de cierre real) representa `19.4%` de `G` en `Micro64` vs solo `1.8%` en `Tier1000`. Al mantenerse vivo bajo `L2B_off`, `Micro64` elevó `r` por encima de `37%` hasta `51.07 h`, impidiendo el flush; en cuanto `XRPUSDT` cierra por `L2B` (`TapeL2B`), `r` cae a `20.38%` y `V3` dispara en `24.42 h`.

### 3.3 Auditoría Empírica de Inmunidad de Zombis Bebés en `STANDARD_12` (`M3`, `[8.0h..50.0h]`, `85` cortes) `[EMPIRICAL_REAL_V3]`

| Corte (`Age <` y `Cap >`) | `n_baby` | `TP` | `TP%` | `TP_Net$` | `Stub` | `Emg` | `Open` | `n_mature` | `Mat_TP%` | `Mat_Emg` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `15m` / `-250bp` (insensible a `-150..-400/NO_CAP`) | `123` | `109` | `88.6%` | `+$22.63` | `4` | `0` | `10` | `1,108` | `49.7%` | `132` |
| `20m` / `-250bp` | `124` | `110` | `88.7%` | `+$22.64` | `4` | `0` | `10` | `1,107` | `49.7%` | `132` |
| **`30m` / `-250bp` (Regla Canónica)** | **`149`** | **`135`** | **`90.6%`** | **`+$25.64`** | `4` | **`0`** | `10` | `1,082` | `48.5%` | `132` |
| `40m` / `-250bp` | `184` | `165` | `89.7%` | `+$33.06` | `4` | `0` | `15` | `1,047` | `47.3%` | `132` |
| `45m` / `-250bp` | `201` | `174` | `86.6%` | `+$34.36` | `7` | `0` | `20` | `1,030` | `47.2%` | `132` |

Subconjunto estricto **solo bebés rojos** (`uPnL < 0 & age < 30m & uPnL > -250bp`) vs rojos maduros (`24..51 h`):

| Tier | `RedBaby N` | `RedBaby TP%` | `MatRed N` | `MatRed TP%` | `L_baby / L_red` | `r_all -> r_mat` (`24..51h`) |
|---|---:|---:|---:|---:|---:|---|
| `Micro64` | `31` | **`93.5%`** | `184` | `37.5%` | `1.10%` | `60.84% -> 59.85%` (`-0.99 pp`) |
| `Tier200` | `28` | **`89.3%`** | `240` | `49.2%` | `1.01%` | `37.18% -> 36.69%` (`-0.50 pp`) |
| `Tier500` | `28` | **`89.3%`** | `240` | `49.2%` | `0.91%` | `36.46% -> 35.97%` (`-0.49 pp`) |
| `Tier1000` | `27` | **`88.9%`** | `228` | `49.1%` | `0.86%` | `35.71% -> 35.23%` (`-0.48 pp`) |
| `Control2000` | `28` | **`89.3%`** | `188` | `56.4%` | `0.74%` | `34.75% -> 34.38%` (`-0.37 pp`) |

**Conclusión Módulo 2**: La regla `< 30m & > -250bp` está doblemente justificada en `STANDARD_12` (`90.6%` TP global y `88.9%–93.5%` TP en bebés rojos vs `37.5%–56.4%` en maduros, con `0` emergencias). Sin embargo, en `M3` la reducción promedio de `r` es pequeña (`-0.37` a `-0.99 pp`) porque `M3` apenas acumula zombis maduros; su beneficio real es **preservar los `3..4` TPs recién abiertos al instante del flush (`+$1.17` a `+$1.98` MTM en `Tier500/Tier1000` bajo `V1`/`V2`)**.

---

## 4. Módulo 3: Barrido Pre-Entrada `sigma_60s <= {60..150}` + Cuarentena Sin Spread `[COUNTERFACTUAL_MODEL]`

> [!WARNING]
> **`[NON_TRANSFERABLE_TO_CYCLE]`**: Todas las cifras de este módulo miden ahorro sobre `PruneEmergency` de V3 (`-10%/-6%` por L2A/L2B). En los brazos `Cycle` de V4.0/V4.1, L2A/L2B están desactivados y las catástrofes ocurren como `IsolatedLiquidation` (`-19.45%` de nocional). El techo `sigma_60s` y la cuarentena candidatos **deben re-calibrarse obligatoriamente mañana contra `IsolatedLiquidation` en el corte V4.0 de `56.00 h`**.

*(Nota de corte causal: para evitar fuga entre ventanas en trades largos, las tablas 3A–3D asignan cada ítem a `[PRE_V4_IND]` o `[OVERLAP]` por su timestamp de entrada `signal_ts_ns`/`entry_ts_ns < V4_T0_NS`. En `M1`, `13` `PruneEmergency` con `sig60 <= 49.6 bps` entraron antes de `V4_T0_NS` y cerraron después, por lo que `[PRE_V4_IND]` suma `45` catástrofes de cohorte de entrada vs `32` por fecha de cierre; en `M4`, `30` vs `18`.)*

### 4.1 Barrido `sigma_60s <= X` (`{60, 80, 100, 120, 150}` bps) en `[PRE_V4_IND]`, `[OVERLAP]`, `[FULL]` y `LOSO`

| Brazo | Corte | `Cap` | `CatAv / Tot` | `TP_Sac%` | `ZmbAv` | `Real_d$` | `MTM_d$` |
|---|---|---:|---:|---:|---:|---:|---:|
| `M1_HiVol` | **`PRE_V4_IND_ALL`** | `60` | `9 / 45` | `27.87%` | `0/0` | `-$46.36` | **`-$46.36`** |
| `M1_HiVol` | **`PRE_V4_IND_ALL`** | `80` | `6 / 45` | `17.83%` | `0/0` | `-$19.81` | **`-$19.81`** |
| `M1_HiVol` | **`PRE_V4_IND_ALL`** | `100` | `6 / 45` | `11.69%` | `0/0` | `+$5.90` | **`+$5.90`** |
| `M1_HiVol` | **`PRE_V4_IND_ALL`** | `120` | `5 / 45` | `7.98%` | `0/0` | `+$21.42` | **`+$21.42`** |
| `M1_HiVol` | **`PRE_V4_IND_ALL`** | `150` | `5 / 45` | `4.56%` | `0/0` | `+$33.95` | **`+$33.95`** |
| `M1_HiVol` | `OVERLAP_ALL` | `60 / 80 / 100 / 120 / 150` | `56 / 38 / 30 / 20 / 8` de `91` | `47.85% .. 7.63%` | `0/32` | `+$190.17 / +$109.13 / +$149.79 / +$120.98 / +$109.74` | `= Real_d$` |
| `M1_HiVol` | `FULL_51.1H_ALL` | `60 / 80 / 100 / 120 / 150` | `65 / 44 / 36 / 25 / 13` de `136` | `39.13% .. 6.29%` | `0/32` | `+$143.81 / +$89.32 / +$155.69 / +$142.40 / +$143.69` | `= Real_d$` |
| `M1_HiVol` | **`FULL_Ex-EDEN`** | `60 / 80 / 100 / 120 / 150` | `11 / 3 / 1 / 1 / 1` de `72` | `22.48% .. 1.98%` | `0/30` | **`-$67.31 / -$86.14 / -$53.93 / -$27.25 / -$12.27`** | `= Real_d$` |
| `M1_HiVol` | `FULL_Ex-RIVER` | `60 / 80 / 100 / 120 / 150` | `54 / 41 / 35 / 24 / 12` de `105` | `34.38% .. 6.28%` | `0/28` | `+$182.69 / +$161.72 / +$200.24 / +$166.26 / +$155.96` | `= Real_d$` |
| `M1_HiVol` | **`FULL_Ex-ED/RV`** | `60 / 80 / 100 / 120 / 150` | **`0 / 0 / 0 / 0 / 0`** de `41` | `5.59% .. 0.00%` | `0/26` | **`-$28.44 / -$13.74 / -$9.38 / -$3.38 / +$0.00`** | `= Real_d$` |
| `M4_18Coins` | **`PRE_V4_IND_ALL`** | `60 / 80 / 100 / 120 / 150` | `12 / 12 / 12 / 11 / 11` de `30` | `27.14% .. 5.12%` | `0/10` | `+$85.54 / +$107.74 / +$127.27 / +$136.53 / +$146.67` | `= Real_d$` |
| `M4_18Coins` | `OVERLAP_ALL` | `60 / 80 / 100 / 120 / 150` | `33 / 24 / 23 / 16 / 10` de `46` | `51.00% .. 9.97%` | `0/26` | `+$182.98 / +$132.65 / +$151.92 / +$137.10 / +$140.90` | `= Real_d$` |
| `M4_18Coins` | `FULL_51.1H_ALL` | `60 / 80 / 100 / 120 / 150` | `45 / 36 / 35 / 27 / 21` de `76` | `39.00% .. 7.53%` | `0/36` | `+$268.52 / +$240.39 / +$279.19 / +$273.63 / +$287.57` | `= Real_d$` |
| `M4_18Coins` | **`FULL_Ex-EDEN`** (`=Ex-ED/RV`) | `60 / 80 / 100 / 120 / 150` | **`0 / 0 / 0 / 0 / 0`** de `12` | `2.10% .. 0.00%` | `0/34` | **`-$6.62 / -$1.14 / -$0.02 / +$0.00 / +$0.00`** | `= Real_d$` |

### 4.2 Dependencia de Escala por Tier (`MTM_d$` y `%W0` en `[FULL]` vs `[PRE]`) `[COUNTERFACTUAL_MODEL]`

| Brazo | Corte | Tier | `s <= 60` | `s <= 80` | `s <= 100` | `s <= 120` | `s <= 150` |
|---|---|---|---:|---:|---:|---:|---:|
| `M1_HiVol` | `PRE` | `Micro64 / Tier200 / Tier500 / Tier1000 / C2000` | `-$1.47 / -$5.18 / -$4.35 / -$10.75 / -$24.61` | `+$0.17 / -$1.57 / +$0.23 / -$4.14 / -$14.49` | `+$0.84 / +$0.03 / +$4.70 / +$3.49 / -$3.16` | `+$1.02 / +$1.31 / +$7.84 / +$8.06 / +$3.18` | **`+$1.40 / +$2.26 / +$10.22 / +$11.59 / +$8.47`** |
| `M1_HiVol` | `FULL` | `Micro64` (`%W0`) | **`+$10.63 (+16.6%)`** | `+$10.46 (+16.3%)` | `+$9.85 (+15.4%)` | `+$7.17 (+11.2%)` | `+$2.66 (+4.2%)` |
| `M1_HiVol` | `FULL` | **`Tier200`** (`%W0`) | `+$19.32 (+9.7%)` | `+$19.01 (+9.5%)` | **`+$22.80 (+11.4%)`** | `+$14.91 (+7.5%)` | `+$6.67 (+3.3%)` |
| `M1_HiVol` | `FULL` | `Tier500` (`%W0`) | **`+$33.64 (+6.7%)`** | `+$18.32 (+3.7%)` | `+$31.11 (+6.2%)` | `+$22.37 (+4.5%)` | `+$23.43 (+4.7%)` |
| `M1_HiVol` | `FULL` | **`Tier1000`** (`%W0`) | **`+$47.25 (+4.7%)`** | `+$25.07 (+2.5%)` | `+$46.83 (+4.7%)` | `+$41.05 (+4.1%)` | `+$44.97 (+4.5%)` |
| `M1_HiVol` | `FULL` | `Control2000` (`%W0`) | `+$32.98 (+1.6%)` | `+$16.46 (+0.8%)` | `+$45.09 (+2.3%)` | `+$56.89 (+2.8%)` | **`+$65.95 (+3.3%)`** |
| `M4_18Coins` | `FULL` | `Micro64 / Tier200 / Tier500 / Tier1000 / C2000` | `+$9.59 / +$22.60 / +$38.66 / +$84.26 / +$113.41` | `+$7.74 / +$15.25 / +$25.33 / +$66.63 / +$125.43` | `+$9.43 / +$19.26 / +$33.88 / +$78.94 / +$137.68` | `+$9.80 / +$21.59 / +$39.68 / +$69.40 / +$133.15` | `+$9.08 / +$22.27 / +$43.26 / +$76.66 / +$136.30` |

- **Hallazgo clave de escala**: El óptimo de `sig60` **sí depende del tamaño del tier en `M1`**: los tiers pequeños (`Micro64`/`Tier200`) se llenan casi por completo en TPs volátiles (`fill_ratio = 0.72..0.87`) pero absorben pérdidas completas en emergencias, prefiriendo `sig60 <= 60..100` en `FULL`; en cambio, `Control2000` sufre `fill_ratio = 0.333` en TPs mientras los crashes de `EDENUSDT` siguen acumulando tamaño -> en `PRE` y `Control2000` solo `sig60 <= 120..150` es robusto. **Crucial**: `65/65` (`M1`) y `45/45` (`M4`) de las catástrofes filtradas con `sig60 > 60` pertenecen exclusivamente a `EDENUSDT` (`54` `M1`, `45` `M4`) y `RIVERUSDT` (`11` `M1`).

### 4.3 Cuarentena Post-Choque Sin Spread (`Q_FIX_1h/2h/4h` y `Q_VOL_CALM`) y Repetición / Látigo

**Diagnóstico de Repetición y Látigo Opuesto (`[EMPIRICAL_REAL_V3]`)**:
- `M1_HiVol`: `PRE` = `17` repeticiones en `45` catástrofes (`37.8%`; `<=1h: 2`, `<=2h: 13`, `<=4h: 16`; `8` látigo opuesto vs `9` mismo lado). `OVL` = `73/91` (`80.2%`; `<=2h: 52`, `<=4h: 58`; `24` opuesto vs `49` mismo lado). `FULL` = `99/136` (`72.8%`; `34` opuesto / `65` mismo lado -> **`65.7%` mismo lado**).
- `M4_18Coins`: `PRE` = `18/30` (`60.0%`; `<=2h: 16`; `7` opuesto / `11` mismo lado). `OVL` = `38/46` (`82.6%`; `12` opuesto / `26` mismo lado). `FULL` = `61/76` (`80.3%`; `19` opuesto / `42` mismo lado -> **`68.9%` mismo lado**).

**Aporte Marginal Real de la Cuarentena (Standalone y Acoplada sobre `L1: sig60 <= X`) `[COUNTERFACTUAL_MODEL]`**:

| Brazo | Base `L1` | `Cuarentena` | `p50 Unl` | `PRE_V4_IND`: `Cat_M` / `TPSac_M` / `MTM_M$` | `FULL_51.1H`: `Cat_M` / `TPSac_M` / `MTM_M$` | `FULL_Ex-EDEN`: `Cat_M` / `MTM_M$` | `FULL_Ex-ED/RV`: `Cat_M` / `MTM_M$` | `TotMTM$ (FULL)` |
|---|---|---|---:|---|---|---|---|---:|
| `M1_HiVol` | `NONE` | `Q_FIX_1h` | `60m` | `+2/45` / `+9.41%` / `-$28.52` | `+17/136` / `+12.50%` / `-$61.92` | — | `+2/41` / `-$11.13` | `-$61.92` |
| `M1_HiVol` | `NONE` | **`Q_FIX_2h`** | `120m` | **`+11/45` / `+10.44%` / `+$42.07`** | **`+44/136` / `+18.54%` / `+$149.62`** | `+15/72` / `+$6.41` | **`+7/41` / `+$3.58`** | `+$149.62` |
| `M1_HiVol` | `NONE` | `Q_FIX_4h` | `240m` | `+16/45` / `+16.62%` / `+$8.71` | `+65/136` / `+27.06%` / `+$156.71` | — | `+10/41` / `-$17.79` | `+$156.71` |
| `M1_HiVol` | `NONE` | `Q_VOL_CALM` | `110m` | `+11/45` / `+19.04%` / `+$7.26` | `+85/136` / `+40.80%` / `+$304.38` | `+31/72` / `+$82.39` | `+5/41` / `+$4.42` | `+$304.38` |
| `M1_HiVol` | `sig<=60` | **`Q_FIX_2h`** | `121m` | **`+6/45` / `+4.49%` / `+$6.70`** | **`+12/136` / `+4.09%` / `+$44.63`** | `+12/72` / `+$45.11` | **`+7/41` / `+$5.73`** | `+$188.44` |
| `M1_HiVol` | `sig<=60` | `Q_VOL_CALM` | `110m` | `+4/45` / `+6.32%` / `+$0.53` | `+23/136` / `+9.18%` / `+$119.50` | `+20/72` / `+$123.98` | `+5/41` / `+$9.92` | `+$263.31` |
| `M1_HiVol` | `sig<=80` | **`Q_FIX_2h`** | `121m` | `+6/45` / `+5.15%` / `+$2.74` | `+19/136` / `+6.45%` / `+$35.02` | `+12/72` / `+$24.87` | `+7/41` / `+$3.68` | `+$124.34` |
| `M1_HiVol` | `sig<=80` | `Q_VOL_CALM` | `110m` | `+6/45` / `+8.75%` / `-$8.32` | `+43/136` / `+17.30%` / `+$185.11` | `+28/72` / `+$156.02` | `+5/41` / `+$6.09` | `+$274.43` |
| `M1_HiVol` | `sig<=100` | `Q_FIX_2h` | `121m` | `+6/45` / `+5.81%` / `+$1.74` | `+24/136` / `+9.00%` / `+$29.02` | `+14/72` / `+$18.98` | `+7/41` / `+$3.58` | `+$184.71` |
| `M1_HiVol` | `sig<=100` | `Q_VOL_CALM` | `110m` | `+6/45` / `+10.48%` / `-$14.07` | `+49/136` / `+25.20%` / `+$131.77` | `+30/72` / `+$128.43` | `+5/41` / `+$5.94` | `+$287.46` |
| `M4_18Coins` | `NONE` | `Q_FIX_2h` | `120m` | `+11/30` / `+11.53%` / `+$10.32` | `+32/76` / `+16.08%` / `+$48.53` | `0/12` / `-$31.87` | `0/12` / `-$31.87` | `+$48.53` |
| `M4_18Coins` | `NONE` | `Q_VOL_CALM` | `110m` | `+16/30` / `+14.04%` / `+$119.72` | `+54/76` / `+37.24%` / `+$288.70` | `0/12` / `-$30.90` | `0/12` / `-$30.90` | `+$288.70` |
| `M4_18Coins` | `sig<=60` | `Q_FIX_2h` | `120m` | `+0/30` / `+2.07%` / `-$16.61` | `+0/76` / `+3.47%` / `-$31.60` | `0/12` / `-$29.98` | `0/12` / `-$29.98` | `+$236.92` |
| `M4_18Coins` | `sig<=80` | `Q_VOL_CALM` | `110m` | `+4/30` / `+4.73%` / `-$17.31` | `+18/76` / `+14.27%` / `+$19.00` | `0/12` / `-$32.04` | `0/12` / `-$32.04` | `+$259.39` |
| `M4_18Coins` | `sig<=100` | `Q_VOL_CALM` | `110m` | `+4/30` / `+6.11%` / `-$20.96` | `+19/76` / `+21.09%` / `-$3.92` | `0/12` / `-$30.92` | `0/12` / `-$30.92` | `+$275.27` |

*(Veredicto Cuarentena Sin Spread: eliminar `sp <= 4` sí permite desbloquear `Q_VOL_CALM` con `p50 = 110 min` en lugar de quedar secuestrado >`24h`, pero su costo de oportunidad en `TP_Sac` es alto (`19%–41%` standalone, `5%–25%` marginal) y resulta **negativo en `M4` fuera de `EDENUSDT` (`-$30.90`) y en `M1 PRE_Ex-EDEN` (`-$4.65`)**. El único candidato con signo positivo en `PRE_V4_IND`, `PRE_Ex-EDEN` y `FULL_Ex-ED/RV` dentro de `M1` es **`Q_FIX_2h` (`+$6.80` `PRE_ExED`, `+$5.73` `FULL_ExEDRV` atop `L1`)**, aunque también es negativo en `M4 Ex-EDEN` (`-$31.87`).)*

---

## 5. Módulo 4: Ocupación `(n_S12, n_E6)`, Spillover y Contrafactual `E6_cap {3, 4, 5}` en `M4`

### 5.1 Ocupación Minuto a Minuto en `M4` (`PRE = 985m`, `FULL = 3,064m`) `[EMPIRICAL_REAL_V3]`

Verificado `n_S12 + n_E6 == zombies_open` en **`15,320 / 15,320` pulsos** (`100%`). Nota estructural: `n_E6 >= 7` es **`0`** en todos los tiers porque `|EXTRA_6| = 6` y el motor admite como máximo `1` posición abierta por símbolo.

| Tier | `PRE` (`985m`): `E6>=4` / `>=5` / `=6` / `SS>=5` | `FULL` (`3064m`): `tot=10` | `FULL`: `E6>=4` | `FULL`: `E6>=5` | `FULL`: `E6=6` | `FULL`: `SS>=5 (E6>=2)` | `FULL`: `|L-S|>=4` |
|---|---|---:|---:|---:|---:|---:|---:|
| `Micro64` | `70.3% / 38.5% / 10.2% / 34.9%` | `7` | `2,594` (**`84.7%`**) | `1,598` (`52.2%`) | `370` (`12.1%`) | `1,997` (`65.2%` / `1,997`) | `219` |
| `Tier200` | `72.1% / 37.5% / 3.7% / 54.7%` | `111` | `2,750` (**`89.8%`**) | `1,615` (`52.7%`) | `325` (`10.6%`) | `2,423` (**`79.1%`** / `2,423`) | `94` |
| `Tier500` | `71.1% / 32.6% / 4.3% / 46.9%` | `122` | `2,744` (**`89.6%`**) | `1,690` (`55.2%`) | `391` (`12.8%`) | `2,347` (`76.6%` / `2,347`) | `73` |
| `Tier1000` | `56.1% / 34.8% / 8.7% / 40.9%` | `69` | `2,426` (`79.2%`) | `1,695` (`55.3%`) | `439` (`14.3%`) | `1,751` (`57.1%` / `1,703`) | `86` |
| `Control2000` | `55.6% / 34.9% / 9.2% / 34.5%` | `120` | `2,431` (`79.3%`) | `1,652` (`53.9%`) | `391` (`12.8%`) | `1,719` (`56.1%` / `1,688`) | `34` |

### 5.2 Spillover `M4(STANDARD_12)` vs `M3(STANDARD_12)` en los `5` Tiers `[EMPIRICAL_REAL_V3]`

| Tier | `SlotCap M4/M3` (`Ratio`) | `PRE`: `M3 -> M4_S12 Tr` (`dTr%`) | `FULL`: `M3 -> M4_S12 Tr` (`dTr%`) | `M3 Clos$` | `M4_S12 Clos$` | `M4_S12 EqAdj$` | `dEqAdj$ vs M3` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Micro64` | `376,019 / 22,778` (`16.51x`) | `60 -> 45` (`-25.00%`) | `134 -> 73` (`-45.52%`) | `+$1.94` | `+$1.20` | `+$0.27` | `-$0.94` |
| `Tier200` | `437,447 / 21,127` (`20.71x`) | `56 -> 36` (`-35.71%`) | `124 -> 61` (`-50.81%`) | `+$6.48` | `+$3.29` | `+$1.74` | `-$3.39` |
| `Tier500` | `420,791 / 21,290` (`19.76x`) | `56 -> 36` (`-35.71%`) | `124 -> 61` (`-50.81%`) | `+$16.21` | `+$7.86` | `+$5.04` | `-$8.52` |
| `Tier1000` | `369,296 / 22,355` (`16.52x`) | `55 -> 40` (`-27.27%`) | `124 -> 70` (`-43.55%`) | `+$31.64` | `+$16.98` | `+$16.28` | `-$10.55` |
| `Control2000` | `384,203 / 20,548` (`18.70x`) | `60 -> 38` (`-36.67%`) | `128 -> 65` (`-49.22%`) | `+$63.17` | `+$31.19` | `+$22.00` | `-$32.04` |
| **`AGG (5 Tiers)`** | **`1,987,756 / 108,098` (`18.39x`)** | **`287 -> 195` (`-32.06%`)** | **`634 -> 330` (`-47.95%`)** | **`+$119.44`** | **`+$60.51`** | **`+$45.34`** | **`-$55.44`** |

### 5.3 Contrafactual `E6_cap in {3, 4, 5}` dentro de `M4` (`10` Slots Totales) `[COUNTERFACTUAL_MODEL]`

*(Criterio estricto: se miden los trades/catástrofes bloqueados en `EXTRA_6` y los minutos / `slot-horas` devueltos a `STANDARD_12`, sin fabricar trades contrafactuales para `S12` — cota superior recuperable = `+$55.44` de `dEqAdj$` en Table 5.2.)*

| `E6_cap` | Tier | `E6_Blk` (`%`) | `E6_TPSac%` | `E6_CatAv` | `E6_ZmbAv` | `E6_Real_d$` | `E6_MTM_d$` | `FreedMin` | `SlotH` Devueltas | `SS>=5` (`Base->Cap`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`cap = 3`** | `Micro64 / Tier200 / Tier500` | `336 / 269 / 229` (`31–43%`) | `43.2% / 38.4% / 31.4%` | `5/15, 5/13, 4/13` | `3/12` | `+$2.38 / +$2.45 / -$0.91` | `+$2.91 / +$4.12 / +$2.85` | `2,944 / 2,943 / 2,913` | `95.3 / 94.9 / 101.5` | `6,767 -> 274` |
| **`cap = 3`** | `Tier1000 / Control2000` | `231 / 217` (`29% / 27%`) | `28.1% / 26.5%` | `7/17, 7/18` | `4/10` | `+$79.13 / +$173.06` | `+$82.90 / +$176.84` | `2,763 / 2,770` | `93.4 / 92.5` | `3,470 -> 156` |
| **`cap = 3`** | **`AGG (5 Tiers FULL)`** | **`1,282 (33.5%)`** | `—` | **`28 / 76`** | **`7 / 22`** | **`+$256.11`** | **`+$269.62`** | **`14,333`** | **`477.5 h`** | **`10,237 -> 430`** (`-95.8%`) |
| `cap = 3` | `AGG (5T PRE_V4_IND)` | `482 / 1,883 (25.6%)` | `—` | `14 / 30` | `—` | `—` | `+$106.66` | `3,938` | `117.9 h` | `—` |
| **`cap = 4`** | **`AGG (5 Tiers FULL)`** | **`774 (20.2%)`** | `—` | **`20 / 76`** | **`3 / 22`** | **`+$174.63`** | **`+$182.69`** | **`12,553`** | **`272.9 h`** | **`10,237 -> 3,604`** (`-64.8%`) |
| `cap = 4` | `AGG (5T PRE_V4_IND)` | `304 / 1,883 (16.1%)` | `—` | `10 / 30` | `—` | `—` | `+$12.08` | `2,771` | `54.7 h` | `—` |
| **`cap = 5`** | **`AGG (5 Tiers FULL)`** | **`389 (10.2%)`** | `—` | **`13 / 76`** | **`3 / 22`** | **`+$163.68`** | **`+$171.74`** | **`6,368`** | **`106.1 h`** | **`10,237 -> 8,861`** (`-13.4%`) |
| `cap = 5` | `AGG (5T PRE_V4_IND)` | `106 / 1,883 (5.6%)` | `—` | `5 / 30` | `—` | `—` | `-$9.96` | `698` | `11.6 h` | `—` |

---

## 6. Conclusiones Transferibles para el Corte V4.0 de Mañana (`56.00 h`) y Evidencia Cruda

### 6.1 Matriz de Transferibilidad V3 (`51.07 h`) -> V4.1 (Checklist para Mañana `2026-12-13 11:42 CLT`)

1. **Arquitectura de Tiers V4.1 (`Tier100 / Tier200 / Tier1000 / Tier2000`)**:
   - Activar `Tier100` (`clip = $32.81`) y `Tier200` (`clip = $65.63`) con expectativas realistas diferenciadas: en `M3` (`STANDARD_12`), todos los tiers escalan positivamente (`+2.56%..+2.68%` en `Tier200/Tier1000`); en `M1`/`M4` (`HiVol`), `Tier1000` ya sufre la compresión de liquidez L1 de `Control2000` (`fill_ratio = 0.45..0.48`, `$/WIN/100W0` mitad de `Micro64`).
2. **Motor `M3_Cycle` (`V2/V3/Theta0_Congestion` + Inmunidad Bebés `<30m & >-250bp`)**:
   - **VALIDADO en `51.07 h`**: `M3_Cycle` dispara `1` ciclo limpio entre `28.2 h` y `51.1 h` en `Tier200..Control2000`; **`G_min = 1.5%` de `V3` NO frena a `M3` (`0.00 h` de retraso vs `1.0%`)**, y la Inmunidad de Zombis Bebés (`90.6%` TP global, `88.9%–93.5%` en bebés rojos) se confirma segura en `STANDARD_12`. Evaluar en el corte V4.0 de mañana el estado exacto de `M3_Ref` y si el brazo `M3_Cycle` adopta `V2`/`V3` o `Theta0_Congestion` con `Baby Immunity ON`.
3. **Protección Anti-Catástrofes (`sig60` + Cuarentena Sin Spread) `[NON_TRANSFERABLE_TO_CYCLE]`**:
   - V3 falsifica el optimismo ingenuo sobre `sig60` aislado y sobre `Q_VOL_CALM`: en `[PRE_V4_IND_16.4H]` (`M1`) `sig60 <= 60/80` pierde `-$46.36 / -$19.81`, y en `LOSO Ex-ED/RV` `sig60 <= {60..150}` evita **`0/41` (`M1`) y `0/12` (`M4`)** catástrofes. Solo `Q_FIX_2h` en `M1` mantiene aporte marginal positivo en `PRE` y `Ex-ED/RV` (`+$6.70` / `+$5.73`), pero falla en `M4 Ex-ED/RV`. **Regla obligatoria mañana**: re-calibrar `sig60` + `Q_FIX_2h` + `P_liq` directamente sobre las `IsolatedLiquidation (-19.45%)` reales del corte V4.0 (`56.00 h`) antes de fijar parámetros en V4.1.
4. **Aislamiento de Slots en `M4` (`UNIVERSE_18 = STANDARD_12 + EXTRA_6`)**:
   - `E6_cap = 3` (y `4` como compromiso conservador) elimina prácticamente toda la congestión direccional `same_side >= 5` causada por `EXTRA_6` (`-95.8%` con `cap=3`, `-64.8%` con `cap=4`), devolviendo `273–478` slot-horas a `STANDARD_12` y sumando `+$183..+$270` de MTM evitado en `E6`. Candidato prioritario para V4.1 tras contrastar mañana en V4 `56.00 h` cómo interactúa con `CycleFlush`.

### 6.2 Evidencia Cruda de Ejecución, `--self-test` y SCAR-LOCK

- **Suite determinista `--self-test`**: `python scripts/research/audit_v3_51h_transfer_to_v41.py --self-test` -> **`7/7 PASSED` (`exit 0`, `0 Traceback`)**.
- **Auditoría completa `51.07 h`**: `python scripts/research/audit_v3_51h_transfer_to_v41.py` -> **`exit 0`, `0 Traceback`, `global_drift_e8 == 0`, `15,320/15,320` paridad de posiciones `M3` y `M4`, `0` corrupción `TakeProfitSv`**.
- **Inmutabilidad SCAR-LOCK**: `0` bytes modificados en `D:\Desarrollo\VORTEX-ALFA-3\`, y en `D:\Desarrollo\VORTEX-ALFA-4\` únicamente los `3` archivos permitidos (`scripts/research/audit_v3_51h_transfer_to_v41.py`, `DOCS/AUDIT_V3_51H_TRANSFER_TO_V41.md`, y `+1` fila en `DOCS/INDEX.md`), todos UTF-8 sin BOM + LF-only.
