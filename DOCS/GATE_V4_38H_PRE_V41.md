# VORTEX-ALFA-4 — Gate Final Offline Pre-V4.1 (`37.90 h` / EOF `37.91 h`) y Spec Congelada V4.1

> **Estado**: **GATE FINAL OFFLINE CERRADO (`SCAR-LOCK`)** (`0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `10` scripts congelados de `scripts/research/`) | **Snapshot Fuente**: [`data_local/audit_v4_38h/`](../data_local/audit_v4_38h) (`run_id = v4_run_1796971295642423523`, pulso operativo final `pulse_seq = 2274`, `obs_h = 37.9005 h` [`13.9005 h` post-desbloqueo `24.00 h`], cierre limpio EOF `37.9129 h`, `global_max_abs_drift_e8 = 0`, `max_eof_resid_e8 = 0`) | **Script Verificador**: [`scripts/research/gate_v4_38h_final.py`](../scripts/research/gate_v4_38h_final.py) (`7/7 --self-test`, doble corrida determinista `SHA-256 = DD7AAB09AFD524567CB679A53EC841BB844ECCA34F85A55F476F9A56DD12BE23`, `exit 0`, `0 Traceback`)

---

## 0. Separación Epistémica y Resumen Ejecutivo

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA INVIOLABLE (SCAR-LOCK)**:
> - **`[EMPIRICAL_REAL_38H]`**: Integridad EOF (`run_id`, `pulse_seq = 2274`, `0` drift `i128 E8`), separación estricta entre trades operativos (`exit_reason != "EndOfStreamMtm"`) y liquidación sintética de apagado (`EndOfStreamMtm`), paridad `100.0%` de `markout_update` en `TakeProfitSv`, tabla de cierre `9 × 3`, auditoría de *deadlock* post-`24.00 h` (`835` min), telemetría real `V1 == V2 == V3` en `24.00 h -> EOF`, ocupación de slots `M4` y verificación final de `Baby Immunity` (`[8.0h..36.5h]`).
> - **`[COUNTERFACTUAL_MODEL]`**: Replicación `0..37.90 h` `NET_50_50 + Carve-Out + Baby Immunity` (`Table 1B`), simulación exacta `i128 E8` de `M3_Cycle` sobre `M3_Ref` real (`Table 1D`), barrido pre-entrada `sigma_60s <= X` (`{60..180}` bps, `Table 2A`), cuarentena bidireccional `Q_FIX_{1,2,4}h` (`Table 2B`) y tope de slots `E6_cap {3,4,5}` (`Table 2C.2`), evaluados directamente sobre los portafolios `Cycle` reales (`Train 0..18.05 h -> OOS 18.05 h..EOF` + `LOSO`).
> - **`[SYNTHETIC_CONTINUATION_38H_72H]`**: Proyecciones offline `37.90 h -> 72.00 h` (`S1..S4`, `BOOT_EMP_200`, `BOOT_NOLIQ_200`, `seed = 42`, Bloque B + Guardias 1 y 2) para resolver el desempate estructural `V1` vs `V2` vs `V3` (`Table 1C`). No equivalen a evidencia OOS de mercado en vivo.
> - **`[BOUNDED_EV_MODEL]`**: Evaluación F1 (`Pess_Zombie`, calibrado al costo real no truncado de zombis/liquidaciones de V4 `Cycle`) y F2 (`Pess_BB` continuo por Puente Browniano, `n_eff` desduplicado, `LOSO`) sobre `TakeProfitSv` (`Table 3A` y `Table 3B`).
> - **Cero listas negras por nombre de símbolo** en reglas de trading/filtrado (`LOSO Ex-EDEN`, `Ex-RIVER`, `Ex-ED/RV` se usan únicamente como cortes diagnósticos fuera de muestra).

### Resumen Ejecutivo de las 4 Decisiones Cerradas

1. **Integridad EOF (`37.9005 h` op / `37.9129 h` EOF)**: `bad_lines = 0`, `global_max_abs_drift_e8 = 0`, `max_trade_drift_e8 = 0`, `max_reg_drift_e8 = 0`, `max_eof_resid_e8 = 0` (`27/27` portafolios), paridad `markout_update` = **`100.0%`** con **`0` corruptos (`0.00%`)**. Total canónico de liquidaciones en `Cycle`: **`25` `IsolatedLiquidation`** (`16` `M1_Cycle` + `9` `M4_Cycle`, `75` en los 6 brazos `Cycle`) frente a **`75` `PruneEmergency`** en `Ref` (`48` `M1_Ref` + `27` `M4_Ref`), y **`0` `CycleFlush`**. El *deadlock* real post-`24 h` sin Carve-Out bloqueó `835/835` min (`100%`) a `M1_Cycle Micro64` (`G = -$7.37`), `M4_Cycle Micro64` (`r > 100%`, `418/835` min `G <= 0`) y `M1_Cycle Tier500` (`r = 367.41%`), más `456/835` min en `M4_Cycle Tier500`; con **`Liq-Debt Carve-Out`**, los minutos en `rc > 100%` caen a **`0 / 835 min` en `6/6` portafolios**.
2. **Decisión #1 (`V1` vs `V2` vs `V3` + `M3_Cycle`)**: **SE ELIMINA `V3`**. Sobreviven **`V1` y `V2`** (operando con `NET_50_50 + Liq-Debt Carve-Out + Baby Immunity` en `M3`, `M1` y `M4`). Aunque en las `13.90 h` post-desbloqueo reales `V1 == V2 == V3` fueron idénticos (`0` flushes) y en el replay `0..37.90 h` `V3@24h` disparó un único micro-flush (`M4_CycleV1 Micro64 @ 34.03 h`, `Vault = $0.00`, `+$0.46`), en la continuación `37.90..72.00 h` `V3@24h` **pierde estrictamente contra `V1` y `V2` en las `6/6` suites de estrés —incluso con `Maker = 100%`—** con mayor limbo (`+13.7 h..+21.6 h`), mayor decapitación y destrucción por `entry_freeze` (`$4.85..$5.56` > máximo rebate Maker `$1.84..$2.06`). `M3_Cycle` confirmado con exactitud `E8`: `V1` dispara en `Tier500` (`$4.67`) y `Control2000` (`$18.33`), mientras `V2` desbloquea también `Micro64` (`$0.56`, `$4.25`, `$16.77`).
3. **Decisión #2 (Anti-Liq `sig60`, `Q_FIX` y `E6_cap` sobre V4 `Cycle`)**:
   - **`sig60 <= 120 bps` -> `GO_V41` (CONGELADO PRIMARIO)**: gana neto en `6 Cycle FULL` (`+$62.34`), **`6 Cycle OOS` (`+$73.20`)**, ambos brazos (`M1_Cycle +$26.81`, `M4_Cycle +$35.52`) y los tres folds LOSO (`Ex-EDEN +$42.47`, `Ex-RIVER +$19.86`, `Ex-ED/RV +$0.00`; OOS LOSO `+$25.48` / `+$47.72`), evitando **`14/25` (`56.0%`) liquidaciones** con `TP_Sac = 16.76%` y ganancia fuerte también en `6 Ref` (`+$144.84`). (`sig60 <= 180` también cumple `GO_V41` con `3/3` tiers positivos incluyendo `Ctrl2000 +$3.88`, pero solo evita `5/25` liquidaciones y gana menos en `FULL +$50.46` / `OOS +$53.69` / `Ref +$5.96`; se documenta como alternativa conservadora). `sig60 <= {60, 80, 100, 150}` quedan en **`NO_GO`**.
   - **`Q_FIX_{1,2,4}h` sin condición de spread -> `NO_GO`** (`12/12` combinaciones pierden en `6 Cycle FULL` y `6 Cycle OOS`, desde `-$11.93` hasta `-$166.38`; mantener únicamente `30m` existente).
   - **`E6_cap {3,4,5}` en `M4_Cycle` -> `NO_GO`** (`cap=3 E6_MTM -$30.46` [`OOS -$9.48`], `cap=4 -$16.73`, `cap=5 -$1.36`; el spillover máximo empírico de `S12` es `-$26.10`, insuficiente incluso al 100%; el resultado positivo de `M4_Ref cap=3 +$22.40` se prueba `[NON_TRANSFERABLE_TO_CYCLE]`).
4. **Decisión #3 (Techo de WIN Blindado + `Baby Immunity`)**: Falsados todos los candidatos activos bajo `Pess_Zombie` calibrado (`L_zmb_pocket = -426.54 bps`, `L_zmb_global = -582.23 bps`) y `Pess_BB` continuo (`emp_var_sec = 9.00 bps^2/s`) con sesión NY incluida (`487` TPs NY en `EVAL_4_OOS`): `S2_ENT_SP_+8` (`-$470.26` pocket), `g_sweet d=3/4` (`-$958.07` / `-$952.28`), `ZZ_CMP_M10_[-5,+15]` (`-$7.54` `PessBB`, `OOS -$6.92`, `CYCLE_2_OOS -$4.04`) y `ZZ_CMP_M10_[-8,+15]` (`n_eff = 24`, `t_u = +0.41`, **`CYCLE_2_OOS = -$0.43`**, `M3_Ref = -$0.48`). Veredicto binario: **`TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE`** (`M3` siempre en TP estándar). **`Baby Immunity (<30m & uPnL > -250bp)`** queda **confirmada `GO_V41`** (`81.4%` TP en `M1_CycleV1` [`5` vs `13` Liqs], `86.6%` en `M4_CycleV1` [`0` vs `6` Liqs], `82.4%` en `M3_Ref` [`0` Liqs]).

---

## 1. Integridad EOF, Tabla Final V4.0 (`9 × 3`) y Deadlock Post-24h `[EMPIRICAL_REAL_38H]`

### 1.1 Metadatos de Cierre, Brecha `+44.53 s` y Separación `OpTr` vs `EndOfStreamMtm`

- **Snapshot fuente**: `data_local/audit_v4_38h` (`vault_v4_168h`), `run_id = v4_run_1796971295642423523`, inicio `t0 = 2026-12-11 06:41:36 UTC` (`1796971296038968486`), corte de entrenamiento `Train p = 1083` (`18.0501 h`).
- **Último pulso operativo (`latest_state.json`)**: `pulse_seq = 2274`, `ts = 2026-12-12 20:35:37 UTC`, `obs_h = 37.9005 h` (`13.9005 h` post-desbloqueo `24.00 h`), `events_processed = 291,184,089`, `open_positions = 159`.
- **Cierre limpio EOF (`summary_all.json`)**: `ts = 2026-12-12 20:36:22 UTC` (`+44.53 s` tras `p=2274`, `obs_h = 37.9129 h`), `events_processed = 291,233,826`, `open_positions_eof = 0`.
- **Contabilidad de la brecha `+44.53 s`**: Durante los `44.53 s` posteriores al último pulso `p=2274` ocurrieron **`0` cierres operativos** y **`+12` aperturas nuevas** (`+3` posiciones `AAVEUSDT` en cada uno de los `4` brazos `M4_*`, correspondientes a los `3` tiers `Micro64`, `Tier500`, `Control2000`), elevando los cierres sintéticos `EndOfStreamMtm` de `159` posiciones vivas en `p=2274` a **`171` registros `EndOfStreamMtm`** al apagado.
- **Chequeos globales `i128 E8` y telemetría**:
  - `bad_lines = 0` en los `27` archivos JSONL (`9` baúles).
  - `global_max_abs_drift_e8 = 0`, `max_trade_drift_e8 = 0`, `max_reg_drift_e8 = 0`, `max_eof_resid_e8 = 0` (`equity_mtm == wallet + vault_locked` y `sum(trades net_e8) == realized_net_e8` al nanodólar en `27/27` portafolios).
  - `ZmbMism = 0 / 6,822` por brazo (`L_red == sum(-open_red_upnl_e8)` exacto); cadencia de pulsos `min/med/max = 60.00 / 60.00 / 60.01 s` (`0` huecos).
  - Paridad `trades <-> markout_update` en **`TakeProfitSv`**: **`100.0%` no-nulo (`0` corruptos = `0.00%`)** en los 9 brazos (`M3_Ref 262/262`, `M1_Ref 2855/2855`, `M1_CycleV1..V3 2166/2166`, `M4_Ref 2071/2071`, `M4_CycleV1..V3 1653/1653`); los `171` cierres sintéticos `EndOfStreamMtm` quedan separados limpiamente (`completed = False`, markouts `None`).

| Brazo | OpTr | EOF (`EndOfStreamMtm`) | PostLsOpen | TP / Stub / Emg / Liq / CF | `TakeProfitSv` MkPar | TP_Corrupt | EOF MkPar | ZmbMism | `PulseDt (s)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | `269` | `6` | `0` | `262 / 7 / 0 / 0 / 0` | `262 / 262` | `0` | `6 / 6` | `0` | `60.00 / 60.00 / 60.01` |
| `M1_Ref` | `2,922` | `19` | `0` | `2855 / 19 / 48 / 0 / 0` | `2855 / 2855` | `0` | `19 / 19` | `0` | `60.00 / 60.00 / 60.01` |
| `M1_CycleV1` | `2,203` | `22` | `0` | `2166 / 21 / 0 / 16 / 0` | `2166 / 2166` | `0` | `22 / 22` | `0` | `60.00 / 60.00 / 60.01` |
| `M1_CycleV2` | `2,203` | `22` | `0` | `2166 / 21 / 0 / 16 / 0` | `2166 / 2166` | `0` | `22 / 22` | `0` | `60.00 / 60.00 / 60.01` |
| `M1_CycleV3` | `2,203` | `22` | `0` | `2166 / 21 / 0 / 16 / 0` | `2166 / 2166` | `0` | `22 / 22` | `0` | `60.00 / 60.00 / 60.01` |
| `M4_Ref` | `2,112` | `20` | `3` | `2071 / 14 / 27 / 0 / 0` | `2071 / 2071` | `0` | `20 / 20` | `0` | `60.00 / 60.00 / 60.01` |
| `M4_CycleV1` | `1,683` | `20` | `3` | `1653 / 21 / 0 / 9 / 0` | `1653 / 1653` | `0` | `20 / 20` | `0` | `60.00 / 60.00 / 60.01` |
| `M4_CycleV2` | `1,683` | `20` | `3` | `1653 / 21 / 0 / 9 / 0` | `1653 / 1653` | `0` | `20 / 20` | `0` | `60.00 / 60.00 / 60.01` |
| `M4_CycleV3` | `1,683` | `20` | `3` | `1653 / 21 / 0 / 9 / 0` | `1653 / 1653` | `0` | `20 / 20` | `0` | `60.00 / 60.00 / 60.01` |

### 1.2 Tabla Completa de Cierre V4.0 (`9` Brazos × `3` Tiers = `27` Portafolios)

| Brazo | Tier | `Wallet$` | `VaultLocked$` | `EqMTM_EOF$` | `dMTM%` | `TP / Stub / Emg / Liq / CF / EOF` | `uPnL@p2274` | `Drift_E8` |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `M3_Ref` | `Micro64` | `$65.14` | `$0.00` | `$65.14` | `+1.77%` | `88 / 0 / 0 / 0 / 0 / 3` | `-$0.32` | `0` |
| `M3_Ref` | `Tier500` | `$509.44` | `$0.00` | `$509.44` | `+1.89%` | `87 / 2 / 0 / 0 / 0 / 2` | `-$1.79` | `0` |
| `M3_Ref` | `Control2000` | `$2,037.41` | `$0.00` | `$2,037.41` | `+1.87%` | `87 / 5 / 0 / 0 / 0 / 1` | `-$6.74` | `0` |
| `M1_Ref` | `Micro64` | `$54.66` | `$0.00` | `$54.66` | `-14.59%` | `1007 / 0 / 15 / 0 / 0 / 7` | `-$3.68` | `0` |
| `M1_Ref` | `Tier500` | `$488.70` | `$0.00` | `$488.70` | `-2.26%` | `918 / 7 / 17 / 0 / 0 / 6` | `-$16.26` | `0` |
| `M1_Ref` | `Control2000` | `$1,979.63` | `$0.00` | `$1,979.63` | `-1.02%` | `930 / 12 / 16 / 0 / 0 / 6` | `-$27.35` | `0` |
| `M1_CycleV1` | `Micro64` | `$51.34` | `$0.00` | `$51.34` | `-19.79%` | `650 / 0 / 0 / 6 / 0 / 7` | `-$5.31` | `0` |
| `M1_CycleV1` | `Tier500` | `$467.39` | `$0.00` | `$467.39` | `-6.52%` | `684 / 8 / 0 / 6 / 0 / 8` | `-$45.05` | `0` |
| `M1_CycleV1` | `Control2000` | `$2,129.77` | `$0.00` | `$2,129.77` | `+6.49%` | `832 / 13 / 0 / 4 / 0 / 7` | `-$114.36` | `0` |
| `M1_CycleV2` | `Micro64` | `$51.34` | `$0.00` | `$51.34` | `-19.79%` | `650 / 0 / 0 / 6 / 0 / 7` | `-$5.31` | `0` |
| `M1_CycleV2` | `Tier500` | `$467.39` | `$0.00` | `$467.39` | `-6.52%` | `684 / 8 / 0 / 6 / 0 / 8` | `-$45.05` | `0` |
| `M1_CycleV2` | `Control2000` | `$2,129.77` | `$0.00` | `$2,129.77` | `+6.49%` | `832 / 13 / 0 / 4 / 0 / 7` | `-$114.36` | `0` |
| `M1_CycleV3` | `Micro64` | `$51.34` | `$0.00` | `$51.34` | `-19.79%` | `650 / 0 / 0 / 6 / 0 / 7` | `-$5.31` | `0` |
| `M1_CycleV3` | `Tier500` | `$467.39` | `$0.00` | `$467.39` | `-6.52%` | `684 / 8 / 0 / 6 / 0 / 8` | `-$45.05` | `0` |
| `M1_CycleV3` | `Control2000` | `$2,129.77` | `$0.00` | `$2,129.77` | `+6.49%` | `832 / 13 / 0 / 4 / 0 / 7` | `-$114.36` | `0` |
| `M4_Ref` | `Micro64` | `$62.26` | `$0.00` | `$62.26` | `-2.71%` | `700 / 0 / 9 / 0 / 0 / 7` | `-$2.92` | `0` |
| `M4_Ref` | `Tier500` | `$507.78` | `$10.53` | `$518.31` | `+3.66%` | `674 / 2 / 9 / 0 / 0 / 7` | `-$21.32` | `0` |
| `M4_Ref` | `Control2000` | `$1,982.04` | `$0.00` | `$1,982.04` | `-0.90%` | `697 / 12 / 9 / 0 / 0 / 6` | `-$64.27` | `0` |
| `M4_CycleV1` | `Micro64` | `$59.64` | `$0.00` | `$59.64` | `-6.81%` | `575 / 1 / 0 / 3 / 0 / 7` | `-$3.19` | `0` |
| `M4_CycleV1` | `Tier500` | `$496.59` | `$0.00` | `$496.59` | `-0.68%` | `530 / 7 / 0 / 3 / 0 / 7` | `-$23.05` | `0` |
| `M4_CycleV1` | `Control2000` | `$2,069.00` | `$0.00` | `$2,069.00` | `+3.45%` | `548 / 13 / 0 / 3 / 0 / 6` | `-$64.27` | `0` |
| `M4_CycleV2` | `Micro64` | `$59.64` | `$0.00` | `$59.64` | `-6.81%` | `575 / 1 / 0 / 3 / 0 / 7` | `-$3.19` | `0` |
| `M4_CycleV2` | `Tier500` | `$496.59` | `$0.00` | `$496.59` | `-0.68%` | `530 / 7 / 0 / 3 / 0 / 7` | `-$23.05` | `0` |
| `M4_CycleV2` | `Control2000` | `$2,069.00` | `$0.00` | `$2,069.00` | `+3.45%` | `548 / 13 / 0 / 3 / 0 / 6` | `-$64.27` | `0` |
| `M4_CycleV3` | `Micro64` | `$59.64` | `$0.00` | `$59.64` | `-6.81%` | `575 / 1 / 0 / 3 / 0 / 7` | `-$3.19` | `0` |
| `M4_CycleV3` | `Tier500` | `$496.59` | `$0.00` | `$496.59` | `-0.68%` | `530 / 7 / 0 / 3 / 0 / 6` | `-$23.05` | `0` |
| `M4_CycleV3` | `Control2000` | `$2,069.00` | `$0.00` | `$2,069.00` | `+3.45%` | `548 / 13 / 0 / 3 / 0 / 6` | `-$64.27` | `0` |

> **Totales de cierre**: `Canonical Cycle IsolatedLiquidation = 25` (`16` en `M1_Cycle` + `9` en `M4_Cycle`; `75` en los `6` brazos `Cycle`), `Ref PruneEmergency = 75` (`48` en `M1_Ref` + `27` en `M4_Ref`), `CycleFlush = 0`. La suma de `EqMTM_EOF` canónico (`M1_Cycle + M4_Cycle`, `6` portafolios) es `$2,648.50 + $2,625.23 = $5,273.73` (frente a `$5,275.18` en el pulso operativo `p=2274` previo al cierre de `+44.53 s`).

### 1.3 Deadlock Real Post-Desbloqueo `24.00 h -> EOF` (`p = 1440..2274`, `835` min)

| Brazo | Tier | `G@p2274` | `Debt$` | `Gc@p2274` | `L@p2274` | `r%` (V4.0) | `rc%` (Carve-Out) | `G<=0 \| G<1% \| G<1.5% \| r>100% \| rc>100%` | `min_rc% [>=24h]` |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| `M1_CycleV1` | `Micro64` | `-$7.37` | `$19.87` | `+$12.50` | `$5.31` | `DEAD (<=0)` | **`42.46%`** | `835m \| 835m \| 835m \| 835m \| 0m` | `22.53% @ 27.87h` |
| `M1_CycleV1` | `Tier500` | `+$12.26` | `$60.55` | `+$72.81` | `$45.05` | `367.41%` | **`61.88%`** | `0m \| 30m \| 59m \| 835m \| 0m` | `34.64% @ 27.95h` |
| `M1_CycleV1` | `Control2000` | `+$243.97` | `$25.89` | `+$269.86` | `$114.36` | `46.88%` | `42.38%` | `0m \| 0m \| 0m \| 0m \| 0m` | `25.05% @ 28.73h` |
| `M4_CycleV1` | `Micro64` | `-$1.11` | `$12.59` | `+$11.48` | `$3.19` | `DEAD (<=0)` | **`27.79%`** | `418m \| 471m \| 505m \| 835m \| 0m` | `23.32% @ 35.28h` |
| `M4_CycleV1` | `Tier500` | `+$19.90` | `$40.63` | `+$60.53` | `$23.05` | `115.83%` | **`38.08%`** | `0m \| 0m \| 0m \| 456m \| 0m` | `30.09% @ 34.40h` |
| `M4_CycleV1` | `Control2000` | `+$134.74` | `$51.92` | `+$186.66` | `$64.27` | `47.70%` | `34.43%` | `0m \| 0m \| 0m \| 0m \| 0m` | `30.85% @ 35.32h` |

Con `Liq-Debt Carve-Out`, la condición de *deadlock* (`rc > 100%`) pasa de `835/835` min (`M1 Micro64`, `M1 Tier500`, `M4 Micro64`) y `456/835` min (`M4 Tier500`) a **`0 / 835` min en los `6/6` portafolios**, demostrando empíricamente por qué la deuda realizada de liquidación (`Debt$`) no puede descontarse del denominador operativo `G` sin causar captura estructural.

---

## 2. Decisión #1 — Duelo Definitivo `V1` vs `V2` vs `V3` y `M3_Cycle`

### 2.1 Auditoría Real `24.00 h -> EOF` (`13.90 h`, `835` pulsos) `[EMPIRICAL_REAL_38H]`

| Brazo | `Flush` | `LOCKED` (tot) | `WATCHING` (tot) | `ARMED / Freeze / TP_Sac` | `Theta_p2274 (M / T / C)` bps | `Vault$` | `EqMTM_EOF_Tot$` | `TrSigEqV1` |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `M1_CycleV1` | `0` | `4,317` | `2,505` | `0 / 0 / 0` | `1600 / 1600 / 1600` | `$0.00` | `$2,648.50` | `True` |
| `M1_CycleV2` | `0` | `4,317` | `2,505` | `0 / 0 / 0` | `2300 / 2300 / 2300` | `$0.00` | `$2,648.50` | `True` |
| `M1_CycleV3` | `0` | `4,317` | `2,505` | `0 / 0 / 0` | `3156 / 3092 / 3005` | `$0.00` | `$2,648.50` | `True` |
| `M4_CycleV1` | `0` | `4,317` | `2,505` | `0 / 0 / 0` | `1600 / 1600 / 1600` | `$0.00` | `$2,625.23` | `True` |
| `M4_CycleV2` | `0` | `4,317` | `2,505` | `0 / 0 / 0` | `2300 / 2300 / 2300` | `$0.00` | `$2,625.23` | `True` |
| `M4_CycleV3` | `0` | `4,317` | `2,505` | `0 / 0 / 0` | `2967 / 2943 / 2617` | `$0.00` | `$2,625.23` | `True` |

En operación real sin Carve-Out, `V1`, `V2` y `V3` acumularon **`0` flushes reales**, **`0` minutos en `ARMED` / `entry_freeze`**, **`0` TPs sacrificados** y `$0.00` en `VaultLocked`, manteniendo paridad de firmas de trades `100%` idéntica.

### 2.2 Replicación `NET_50_50 + Carve-Out + Baby Immunity` en `0..37.90 h` Real `[COUNTERFACTUAL_MODEL]`

> [!NOTE]
> El script congelado [`lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py) falla en la línea `1216` sobre un snapshot EOF (`AssertionError: Open reconstruction mismatch: 44 vs 22`) porque `EndOfStreamMtm` ya cerró las posiciones en `trades.jsonl` mientras `latest_state.json` reportaba la foto operativa; sin tocar el script congelado, [`gate_v4_38h_final.py`](../scripts/research/gate_v4_38h_final.py) replica su lógica exacta en `i128 E8` (`drift_e8 == 0`) separando los cierres `EndOfStreamMtm`.

| Estrategia (`0..37.90 h`, `6` port.) | Blk | Baby | `Cyc` | `t1st_M1C/M4C` | `Vault$` | `OpWal$` | `EqMTM@37.9h` | `dHold$` | `BbySv` | `Arm/Dis/FrzM` | `FrgTP (n/$)` | `MkrReb$` |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---|---|---:|
| `Hold [Real p2274]` | `B` | `ON` | `0` | `NONE` | `$0.00` | `$5,530.40` | `$5,275.18` | `+$0.00` | `0` | `-` | `-` | `-` |
| `V1@24h` | `B` | `ON` | `0` | `NONE` | `$0.00` | `$5,530.40` | `$5,275.18` | `+$0.00` | `0` | `-` | `-` | `-` |
| `V2@24h` | `B` | `ON` | `0` | `NONE` | `$0.00` | `$5,530.40` | `$5,275.18` | `+$0.00` | `0` | `-` | `-` | `-` |
| `V3@24h (Mkr=50%)` | `B` | `ON` | `1` | `34.0-34.0h` | `$0.00` | `$5,527.84` | `$5,275.63` | `+$0.46` | `1` | `1/ 0/ 1` | `0 / $0.00` | `$0.02` |
| `V3@24h (Mkr=100%)` | `B` | `ON` | `1` | `34.0-34.0h` | `$0.00` | `$5,527.86` | `$5,275.65` | `+$0.48` | `1` | `1/ 0/ 1` | `0 / $0.00` | `$0.04` |
| `V2-Convex24` | `B` | `ON` | `0` | `NONE` | `$0.00` | `$5,530.40` | `$5,275.18` | `+$0.00` | `0` | `-` | `-` | `-` |
| `V1@18h` | `B` | `ON` | `0` | `NONE` | `$0.00` | `$5,530.40` | `$5,275.18` | `+$0.00` | `0` | `-` | `-` | `-` |
| `V2@18h` | `B` | `ON` | `1` | `32.4-32.4h` | `$0.00` | `$5,527.94` | `$5,275.73` | `+$0.56` | `1` | `-` | `-` | `-` |
| `V3@18h (Mkr=50%)` | `B` | `ON` | `4` | `27.8-37.4h` | `$116.84` | `$5,281.80` | `$5,315.46` | `+$40.28` | `3` | `5/ 1/ 18` | `3 / $0.02` | `$0.81` |
| `V2-Convex18` | `B` | `ON` | `1` | `32.4-32.4h` | `$0.00` | `$5,528.09` | `$5,275.88` | `+$0.70` | `1` | `-` | `-` | `-` |
| `V1/V2/V3@24h [BlkA GROSS]` | `A` | `OFF` | `0` | `NONE` | `$0.00` | `$5,530.40` | `$5,275.18` | `+$0.00` | `0` | `-` | `-` | `-` |

- En `@24h` (`Blk B`), únicamente `V3@24h` alcanza el disparo una sola vez en `M4_CycleV1:Micro64 @ 34.03 h` (`Vault = $0.00`, `+$0.46` sobre `Hold`), insuficientemente informativo por sí solo (`n = 1` micro-tier), obligando al desempate estructural en la continuación `37.90..72.00 h`.

### 2.3 Duelo Estructural `37.90 h -> 72.00 h` (`6` Suites, Bloque B + Guardias 1&2) `[SYNTHETIC_CONTINUATION_38H_72H]`

| Suite | Estrategia | `Cyc` | `t1st` | `Limbo (h)` | `Vault$` | `E_MTM$` | `Decap%` | `FrzM` | `FrgTP$` | `MkrRb$` | `vs V1@24h` | `vs V2@24h` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S1_STEADY_REVERT` | `V1@24h` | `11.0` | `45.5h` | `0.0` | `$332.90` | **`$5,864.29`** | `33.3%` | `0` | `$0.00` | `$0.00` | `+$0.00` | `+$19.79` |
| `S1_STEADY_REVERT` | `V2@24h` | `11.0` | `42.7h` | `0.0` | `$309.77` | `$5,844.50` | `33.3%` | `0` | `$0.00` | `$0.00` | `-$19.79` | `+$0.00` |
| `S1_STEADY_REVERT` | `V3@24h (Mkr=50%)` | `12.0` | `41.3h` | `4.2` | `$301.52` | `$5,802.46` | `50.0%` | `170` | `$5.56` | `$1.03` | **`-$61.83`** | **`-$42.04`** |
| `S1_STEADY_REVERT` | `V3@24h (Mkr=100%)` | `12.0` | `41.3h` | `4.2` | `$302.03` | `$5,803.49` | `50.0%` | `170` | `$5.56` | `$2.06` | **`-$60.80`** | **`-$41.01`** |
| `S2_CONGESTED_LIMBO` | `V1@24h` | `5.0` | `51.5h` | `16.0` | `$172.42` | **`$5,614.70`** | `33.3%` | `0` | `$0.00` | `$0.00` | `+$0.00` | `+$8.60` |
| `S2_CONGESTED_LIMBO` | `V2@24h` | `5.0` | `46.1h` | `23.3` | `$148.86` | `$5,606.10` | `33.3%` | `0` | `$0.00` | `$0.00` | `-$8.60` | `+$0.00` |
| `S2_CONGESTED_LIMBO` | `V3@24h (Mkr=50%)` | `5.0` | `43.3h` | `45.2` | `$125.45` | `$5,577.71` | `50.0%` | `80` | `$1.55` | `$1.33` | **`-$36.99`** | **`-$28.39`** |
| `S2_CONGESTED_LIMBO` | `V3@24h (Mkr=100%)` | `5.0` | `43.3h` | `45.2` | `$126.07` | `$5,579.04` | `33.3%` | `80` | `$1.55` | `$2.67` | **`-$35.66`** | **`-$27.06`** |
| `S3_ONE_LIQ_PER_DAY` | `V1@24h` | `7.0` | `46.8h` | `0.0` | `$143.83` | **`$5,547.91`** | `83.3%` | `0` | `$0.00` | `$0.00` | `+$0.00` | `+$64.99` |
| `S3_ONE_LIQ_PER_DAY` | `V2@24h` | `8.0` | `43.9h` | `0.0` | `$154.42` | `$5,482.92` | `100.0%` | `0` | `$0.00` | `$0.00` | `-$64.99` | `+$0.00` |
| `S3_ONE_LIQ_PER_DAY` | `V3@24h (Mkr=50%/100%)` | `11.0` | `42.0h` | `7.8` | `$142.84 / $143.49` | `$5,447.50 / $5,449.43` | `100.0%` | `170` | `$5.02` | `$1.93 / $3.86` | **`-$100.41 / -$98.48`** | **`-$35.42 / -$33.49`** |
| `S4_STRESS_REVERT_TRAP` | `V1@24h` | `11.0` | `49.1h` | `0.0` | `$235.35` | **`$5,606.37`** | `66.7%` | `0` | `$0.00` | `$0.00` | `+$0.00` | `+$57.33` |
| `S4_STRESS_REVERT_TRAP` | `V2@24h` | `11.0` | `46.5h` | `0.0` | `$203.63` | `$5,549.04` | `83.3%` | `0` | `$0.00` | `$0.00` | `-$57.33` | `+$0.00` |
| `S4_STRESS_REVERT_TRAP` | `V3@24h (Mkr=50%/100%)` | `9.0` | `45.5h` | `22.6` | `$88.25 / $88.77` | `$5,511.40 / $5,512.77` | `83.3%` | `170` | `$3.13` | `$1.36 / $2.73` | **`-$94.96 / -$93.60`** | **`-$37.64 / -$36.27`** |
| `BOOT_EMP_200` | `V1@24h` | `4.8` | `47.4h` | `33.5` | `$138.34` | **`$5,379.70`** | `50.8%` | `0` | `$0.00` | `$0.00` | `+$0.00` | `+$8.95` |
| `BOOT_EMP_200` | `V2@24h` | `5.4` | `44.9h` | `41.4` | `$137.63` | `$5,370.75` | `53.1%` | `0` | `$0.00` | `$0.00` | `-$8.95` | `+$0.00` |
| `BOOT_EMP_200` | `V3@24h (Mkr=50%)` | `5.6` | `43.4h` | **`55.1`** | `$133.64` | `$5,360.25` | `54.3%` | `124` | `$5.26` | `$1.02` | **`-$19.45`** | **`-$10.49`** |
| `BOOT_EMP_200` | `V3@24h (Mkr=100%)` | `5.6` | `43.4h` | **`55.1`** | `$134.09` | `$5,361.27` | `54.3%` | `124` | `$5.26` | `$2.04` | **`-$18.43`** | **`-$9.48`** |
| `BOOT_EMP_200` | `V2-Convex24` | `5.3` | `45.1h` | `44.4` | `$137.69` | `$5,371.72` | `53.1%` | `0` | `$0.00` | `$0.00` | `-$7.98` | `+$0.97` |
| `BOOT_NOLIQ_200` | `V1@24h` | `3.1` | `47.5h` | `52.0` | `$143.24` | **`$5,525.87`** | `33.4%` | `0` | `$0.00` | `$0.00` | `+$0.00` | `+$8.35` |
| `BOOT_NOLIQ_200` | `V2@24h` | `3.7` | `44.6h` | `63.9` | `$139.84` | `$5,517.52` | `34.2%` | `0` | `$0.00` | `$0.00` | `-$8.35` | `+$0.00` |
| `BOOT_NOLIQ_200` | `V3@24h (Mkr=50%/100%)` | `4.1` | `42.6h` | **`76.6`** | `$137.43 / $137.87` | `$5,508.88 / $5,509.80` | `35.6%` | `96` | `$4.85` | `$0.92 / $1.84` | **`-$16.99 / -$16.07`** | **`-$8.64 / -$7.72`** |

### 2.4 Simulación Exacta `i128 E8` de `M3_Cycle` sobre `M3_Ref` Real (`0..37.90 h`) `[COUNTERFACTUAL_MODEL]`

| Tier | Política | Baby | `Cyc` | `t_1st` | `Vault$` | `OpWal$` | `EqMTM$` | `dHold$` | `BbySv` | `Drift_E8` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Micro64` | `Hold` | `OFF` | `0` | `NONE` | `$0.00` | `$65.48` | `$65.16` | `+$0.00` | `0` | `0` |
| `Micro64` | `V1@24h` | `ON` | `0` | `NONE` | `$0.00` | `$65.48` | `$65.16` | `+$0.00` | `0` | `0` |
| `Micro64` | `V2@24h` | `ON` | **`1`** | `37.23h` | **`$0.56`** | `$64.56` | `$65.12` | `-$0.04` | `0` | `0` |
| `Micro64` | `Theta0_Cong@24h` | `ON` | `1` | `35.15h` | `$0.55` | `$64.60` | `$64.96` | `-$0.19` | `0` | `0` |
| `Tier500` | `Hold` | `OFF` | `0` | `NONE` | `$0.00` | `$511.40` | `$509.61` | `+$0.00` | `0` | `0` |
| `Tier500` | `V1@24h` | `ON` | **`1`** | `34.95h` | **`$4.67`** | `$505.09` | `$508.08` | `-$1.53` | `0` | `0` |
| `Tier500` | `V2@24h` | `ON` | **`1`** | `34.15h` | **`$4.25`** | `$505.03` | `$507.59` | `-$2.02` | `0` | `0` |
| `Control2000` | `Hold` | `OFF` | `0` | `NONE` | `$0.00` | `$2,044.82` | `$2,038.08` | `+$0.00` | `0` | `0` |
| `Control2000` | `V1@24h` | `ON` | **`1`** | `34.85h` | **`$18.33`** | `$2,019.89` | `$2,031.48` | `-$6.60` | `0` | `0` |
| `Control2000` | `V2@24h` | `ON` | **`1`** | `33.83h` | **`$16.77`** | `$2,019.86` | `$2,029.89` | `-$8.19` | `0` | `0` |

- **VEREDICTO BINARIO DECISIÓN #1**: **SE ELIMINA `V3`** (`6/6` derrotas estrictas vs `V1` y `V2` en Bloque B incluso con `Maker = 100%`, `+13.7 h..+21.6 h` más limbo en bootstrap, mayor decapitación, `FrgTP$ > MkrReb$`, y mayor complejidad de FSM/freeze). **Sobreviven `V1` y `V2`** (que en `M3_Cycle` son complementarias: `V1` protege mejor bóveda en `Tier500`/`Control2000`, `V2` logra disparar también en `Micro64` a `37.23 h` con `G_min = 1.0%` + Carve-Out).

---

## 3. Decisión #2 — Anti-Liquidación Pre-Entrada, Cuarentena Bidireccional y `E6_cap` sobre V4 `Cycle` `[COUNTERFACTUAL_MODEL]`

### 3.1 Barrido `sigma_60s <= X` (`60..180` bps) sobre `6 Cycle` (y Control `6 Ref`)

Criterio **SCAR-LOCK**: `GO_V41` únicamente si gana neto en `6 Cycle FULL > 0`, **`6 Cycle OOS > 0`** y sobrevive **LOSO (`Ex-EDEN > 0`, `Ex-RIVER > 0`, `Ex-ED/RV >= 0`)**.

| Filtro | `CatAv (6 Cycle)` | `TP_Sac%` | `6Cycle_FULL$` | `6Cycle_TRAIN$` | `6Cycle_OOS$` | `Micro64 / Tier500 / Ctrl2000` | `M1_Cyc / M4_Cyc` | `Ex-EDEN / Ex-RIVER / Ex-EDRV` | `OOS ExED / ExRV` | `6Ref_FULL / OOS` | Veredicto |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| `sig60 <= 60` | `22/25` | `41.90%` | **`-$66.12`** | `-$46.66` | `-$19.46` | `+$16.44 / +$40.40 / -$122.96` | `-$89.50 / +$23.39` | `-$35.21 / -$37.35 / -$6.45` | `-$12.54 / -$3.68` | `+$107.00 / -$129.55` | **`NO_GO`** |
| `sig60 <= 80` | `17/25` | `32.63%` | **`-$10.19`** | `-$28.89` | `+$18.70` | `+$16.78 / +$49.96 / -$76.93` | `-$48.06 / +$37.87` | `+$1.22 / -$10.41 / +$1.00` | `+$5.22 / +$18.50` | `+$73.38 / -$71.68` | **`NO_GO`** |
| `sig60 <= 100` | `14/25` | `23.83%` | `+$17.19` | `-$32.57` | `+$49.76` | `+$14.91 / +$46.36 / -$44.07` | `-$6.88 / +$24.07` | `+$23.92 / -$10.75 / -$4.02` | `+$12.93 / +$36.83` | `+$117.18 / -$37.69` | **`NO_GO`** |
| **`sig60 <= 120`** | **`14/25`** | **`16.76%`** | **`+$62.34`** | `-$10.86` | **`+$73.20`** | `+$16.72 / +$57.19 / -$11.58` | **`+$26.81 / +$35.52`** | **`+$42.47 / +$19.86 / +$0.00`** | **`+$25.48 / +$47.72`** | `+$144.84 / -$7.75` | **`GO_V41` (CONGELADO)** |
| `sig60 <= 150` | `8/25` | `9.90%` | `+$37.31` | `+$4.06` | `+$33.26` | `+$9.90 / +$40.93 / -$13.51` | `+$16.72 / +$20.60` | `+$49.97 / -$12.66 / +$0.00` | `+$29.43 / +$3.83` | `+$167.88 / -$6.62` | **`NO_GO`** (falla ExRV) |
| **`sig60 <= 180`** | `5/25` | `5.13%` | `+$50.46` | `-$3.22` | `+$53.69` | **`+$6.99 / +$39.59 / +$3.88`** | `+$13.48 / +$36.99` | `+$30.07 / +$20.40 / +$0.00` | `+$32.22 / +$21.47` | `+$5.96 / +$8.09` | **`GO_V41` (Alt. Cons.)** |

- **Criterio de selección final entre los dos `GO_V41` (`120` vs `180` bps)**: Se congela **`sigma_60s <= 120 bps`** porque: (a) maximiza el rescate total en `6 Cycle FULL` (`+$62.34` vs `+$50.46`), **`6 Cycle OOS` (`+$73.20` vs `+$53.69`)** y ambos cortes OOS LOSO (`Ex-ED +$25.48`, `Ex-RV +$47.72`), además de capturar `+$144.84` vs `+$5.96` en `6 Ref`; (b) previene **`14/25` (`56.0%`) liquidaciones** frente a solo `5/25` (`20.0%`) con `180 bps` (`2.8×` mayor reducción de deuda de *deadlock*); y (c) el `TP_Sac` de `16.76%` es neto positivo en ambos brazos `Cycle` (`M1_Cycle +$26.81`, `M4_Cycle +$35.52`) y con impacto `0.00%` sobre el resto del universo (`6Cycle_ExEDRV = +$0.00`). **Cautela documentada**: con `sig60 <= 120 bps`, `6Cycle_Ctrl2000` arroja `-$11.58` y `6Cycle_TRAIN` arroja `-$10.86`; `180 bps` queda documentado como circuito conservador alternativo (único que mantiene `3/3` tiers positivos incluyendo `Ctrl2000 +$3.88`), pero sacrifica `9` liquidaciones evitables adicionales.

### 3.2 Cuarentena Bidireccional Simple `Q_FIX_{1,2,4}h` (Sin Condición `sp <= 4`)

| Base L1 | `Q_Mode` | `Trig` | `CatM (6 Cycle)` | `TPSacM%` | `6Cycle_FULL MTM$` | `6Cycle_TRAIN$` | `6Cycle_OOS$` | `Ex-EDEN / Ex-RIVER` | `M1_Cyc / M4_Cyc` | `TotMTM$ (L1+Q)` | Veredicto |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| `NONE` | `Q_FIX_1h` | `23` | `+2/25` | `+5.92%` | **`-$32.27`** | `-$6.98` | **`-$25.30`** | `-$14.94 / -$17.33` | `-$16.77 / -$15.50` | `-$32.27` | **`NO_GO`** |
| `NONE` | `Q_FIX_2h` | `22` | `+3/25` | `+13.20%` | **`-$73.51`** | `-$24.20` | **`-$49.31`** | `-$33.57 / -$39.95` | `-$40.93 / -$32.58` | `-$73.51` | **`NO_GO`** |
| `NONE` | `Q_FIX_4h` | `21` | `+4/25` | `+27.83%` | **`-$166.38`** | `-$35.59` | **`-$130.79`** | `-$57.32 / -$109.06` | `-$102.46 / -$63.92` | `-$166.38` | **`NO_GO`** |
| `s<=120` | `Q_FIX_1h` | `9` | `+2/25` | `+1.13%` | **`-$11.93`** | `-$2.47` | **`-$9.46`** | `-$9.33 / -$2.60` | `-$9.46 / -$2.47` | `+$50.41` | **`NO_GO`** |
| `s<=120` | `Q_FIX_2h` | `9` | `+2/25` | `+2.57%` | **`-$20.41`** | `-$6.04` | **`-$14.37`** | `-$13.85 / -$6.56` | `-$14.37 / -$6.04` | `+$41.93` | **`NO_GO`** |
| `s<=120` | `Q_FIX_4h` | `9` | `+2/25` | `+7.17%` | **`-$56.46`** | `-$9.23` | **`-$47.23`** | `-$33.87 / -$22.58` | `-$46.06 / -$10.40` | `+$5.88` | **`NO_GO`** |
| `s<=150` | `Q_FIX_{1,2,4}h` | `15` | `+2/25` | `+3.0..+14.3%` | `-$14.92 / -$28.44 / -$85.74` | `-$2.47..-9.23` | `-$12.45..-76.50` | todas `< 0` | todas `< 0` | `-$48.42..+$22.40` | **`NO_GO`** |
| `s<=180` | `Q_FIX_{1,2,4}h` | `18` | `+2/25` | `+3.6..+17.9%` | `-$19.42 / -$45.76 / -$117.26` | `-$6.98..-33.43` | `-$12.45..-83.82` | todas `< 0` | todas `< 0` | `-$66.79..+$31.04` | **`NO_GO`** |

**12/12 combinaciones de `Q_FIX_{1,2,4}h` destruyen expectativa neta tanto en `6 Cycle FULL` como en `6 Cycle OOS`** (`-$11.93` a `-$166.38`). Se descartan por completo; V4.1 conserva exclusivamente el `EMERGENCY_SYMBOL_COOLDOWN_NS = 30m` existente en el core.

### 3.3 Contrafactual `E6_cap {3, 4, 5}` sobre `M4_CycleV1` vs `M4_Ref` (`10` Slots Totales)

En **`[EMPIRICAL_REAL_38H]`** (`Table 2C.1`), la ocupación en `M4_CycleV1` muestra `tot=10` alcanzado en `12/2274` pulsos en `Micro64` y `Tier500` (`0` en `Control2000`), `E6>=4` en `33.6%..56.8%`, `SS>=5` en `869/907/363` pulsos (`2,139` totales), y una cota superior empírica de *spillover* `M4_S12_Eq - M3_S12_Eq` de apenas **`-$0.77` (`Micro64`), `-$4.30` (`Tier500`) y `-$21.03` (`Control2000`) = `-$26.10` total**.

| Brazo | `E6_cap` | `E6Blk%` | `TPSac%` | `LiqAv` | `EOFAv` | `E6_Real_d$` | `E6_EOF_d$` | `E6_MTM_d$` | `AGG_TRAIN / AGG_OOS` | `SlotH_Freed` | `SS>=5 (B -> C)` | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| `M4_CycleV1` | **`3`** | `19.3%` | `19.2%` | `2/9` | `4/13` | `-$39.76` | `+$9.30` | **`-$30.46`** | `-$20.97 / -$9.48` | `94.2 h` | `2139 -> 479 (-77.6%)` | **`NO_GO`** |
| `M4_CycleV1` (`M/T/C`) | `3` | - | - | `1/3, 1/3, 0/3` | - | - | - | `+$3.25 / +$9.00 / -$42.71` | - | `33.3 / 34.0 / 26.8h` | - | - |
| `M4_CycleV1` | **`4`** | `5.9%` | `6.0%` | `0/9` | `1/13` | `-$16.87` | `+$0.14` | **`-$16.73`** | `-$11.82 / -$4.91` | `10.6 h` | `2139 -> 2007 (-6.2%)` | **`NO_GO`** |
| `M4_CycleV1` | **`5`** | `0.6%` | `0.6%` | `0/9` | `0/13` | `-$1.36` | `+$0.00` | **`-$1.36`** | `-$0.73 / -$0.63` | `2.7 h` | `2139 -> 2019 (-5.6%)` | **`NO_GO`** |
| `M4_Ref` (Control) | `3` | `16.7%` | `16.4%` | `5/27` | `5/12` | `+$1.43` | `+$20.97` | **`+$22.40`** | `+$19.67 / +$2.74` | `126.0 h` | `2154 -> 491 (-77.2%)` | `[NON_TRANSFERABLE_TO_CYCLE]` |
| `M4_Ref` (Control) | `4 / 5` | `5.4 / 0.6%` | `5.4 / 0.6%` | `0/27` | `2/12, 0/12` | `-$19.53 / -$1.48` | `+$8.59 / +$0.00` | `-$10.94 / -$1.48` | `OOS +$0.78 / -$0.76` | `42.8 / 2.8 h` | `-59.8% / -4.9%` | Control |

- En **`M4_CycleV1`**, el bloque `EXTRA_6` fue neto ganador (`0` *emergencies*, solo `9` liquidaciones), por lo que topar `E6` a `3`, `4` o `5` **destruye `-$30.46`, `-$16.73` y `-$1.36`** (negativo tanto en `TRAIN` como en `OOS`). Incluso si las `94.2 h` de slots devueltas bajo `cap=3` recuperasen el `100%` del *spillover* total empírico de `S12` (`+$26.10` cota superior, concentrado además `+$21.03` en `Control2000` donde `E6` pierde `-$42.71`), el neto seguiría negativo (`-$4.36`). La ganancia de `cap=3` en `M4_Ref` (`+$22.40`) obedece únicamente a los `27` `PruneEmergency` de `M4_Ref` y queda probada como **`[NON_TRANSFERABLE_TO_CYCLE]`**. Resultado final: **`E6_cap` `NO_GO`** (conservar `10` slots compartidos sin tope artificial).

---

## 4. Decisión #3 — Techo de WIN Blindado (`Pess_Zombie` + `Pess_BB`) e Inmunidad Bebé

### 4.1 Sesiones OOS y Calibración Empírica Real de Zombis/Liquidaciones V4 `Cycle` `[EMPIRICAL_REAL_38H]`

- **Cobertura OOS completa con sesión NY**: En `EVAL_4`, `TRAIN (0..18.05 h)` suma `4,694` TPs (`Asia 1,003`, `London 2,408`, `NY 1,283`) y **`OOS (18.05 h..EOF)` suma `4,051` TPs incluyendo sesión NY completa (`Asia 1,759`, `London 1,805`, `NY 487`)**.
- **Calibración `Pess_Zombie` sobre V4 `Cycle` (`M1_Cycle + M4_Cycle`, sin truncar a `60 s`)**:
  - Zombis EOF con `sig60 < 25`: `n = 28`, media `-355.55 bps`, ponderado por nocional `-463.59 bps`, total `-$203.44`.
  - Todos los no-TP con `sig60 < 25`: `n = 42`, media `-251.96 bps`, ponderado por nocional **`L_zmb_pocket = -426.54 bps`** (`-$203.82`).
  - Todas las liquidaciones reales de `Cycle` (`-19.45%` agregado micro-arm): `n = 25`, media `-1,851.13 bps`, ponderado por nocional `-1,548.41 bps` (`-$211.45`).
  - Todos los cierres no-TP en `Cycle`: `n = 109`, media **`L_zmb_global = -582.23 bps`**, ponderado por nocional `-537.21 bps` (`-$490.58`).
- **Varianza empírica continua por segundo** en `TRAIN` (`sig60 < 25 & |s| < 0.60`): **`emp_var_sec = 9.00 bps^2/s`**.

### 4.2 Evaluación F1 (`Pess_Zombie`) y F2 (`Pess_BB` Puente Browniano Continuo) `[BOUNDED_EV_MODEL]`

| Regla | Modelo | Corte | `n (act)` / `Bmp` | `n_eff` | `t_u` (`Pz`/`BB`) | `Hit4%` / `Swp%` | `Zmb` | `PessGlb$` / `PessBB_vE$` | `PessPkt$` / `PessBB$` | `Pess60s$` | `Base$` | `Opt$` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S2_ENT_SP_+8` | F1 `Pz` | `EVAL_4_TRAIN` | `4694 / 696` | `148` | `-3.83` | `62.4%` | `65` | `-$373.88` | **`-$264.27`** | `+$27.95` | `+$41.05` | `+$49.92` |
| `S2_ENT_SP_+8` | F1 `Pz` | `EVAL_4_OOS` | `4051 / 159` | `48` | `-3.12` | `49.1%` | `24` | `-$281.16` | **`-$205.99`** | **`-$2.13`** | `+$3.29` | `+$6.55` |
| `S2_ENT_SP_+8` | F1 `Pz` | `EVAL_4_FULL` | `8745 / 855` | `196` | `-4.92` | `59.9%` | `89` | `-$655.03` | **`-$470.26`** | `+$25.82` | `+$44.34` | `+$56.48` |
| `S2_ENT_SP_+8` | F1 `Pz` | `CYCLE_2_OOS` | `1702 / 77` | `41` | `-2.95` | `48.1%` | `12` | `-$147.65` | **`-$108.23`** | **`-$1.25`** | `+$1.51` | `+$3.18` |
| `S2_ENT_SP_+8` | F1 `Pz` | `EVAL_ExEDRV` | `3369 / 800` | `178` | `-4.87` | `59.2%` | `87` | `-$654.44` | **`-$470.56`** | `+$23.11` | `+$41.55` | `+$53.64` |
| `S2_ENT_SP_+8` | F1 `Pz` | `M3_Ref_FULL` | `262 / 90` | `44` | `-2.76` | `37.8%` | `15` | `-$113.46` | `-$82.97` | `-$2.15` | `+$1.64` | `+$4.21` |
| `g_sweet_d3` | F1 `Pz` | `EVAL_4_OOS / FULL` | `299 / 1253` | `84 / 291` | `-4.01 / -6.06` | `71.6 / 80.4%` | `59 / 142` | `-$564.80 / -$1,304.69` | **`-$416.16 / -$958.07`** | `-$14.85 / -$26.38` | `-$5.23 / -$1.29` | `+$1.68 / +$17.03` |
| `g_sweet_d4` | F1 `Pz` | `EVAL_4_OOS / FULL` | `299 / 1253` | `84 / 291` | `-4.00 / -6.11` | `68.9 / 79.3%` | `59 / 144` | `-$563.34 / -$1,299.55` | **`-$414.71 / -$952.28`** | `-$13.40 / -$18.87` | `-$3.78 / +$6.38` | `+$3.14 / +$24.77` |
| `ZZ_CMP_M10_[-5,+15]` | F2 `Pbb` | `EVAL_4_OOS` | `110 (92)` | `30` | `-1.55` | `66.0%` | `0` | `-$8.40` | **`-$6.92`** | `-$3.00` | `+$1.95` | `+$4.41` |
| `ZZ_CMP_M10_[-5,+15]` | F2 `Pbb` | `EVAL_4_FULL` | `532 (417)` | `99` | `-2.82` | `64.5%` | `0` | `-$13.12` | **`-$7.54`** | `-$0.92` | `+$26.59` | `+$35.80` |
| `ZZ_CMP_M10_[-5,+15]` | F2 `Pbb` | `CYCLE_2_OOS` | `50 (43)` | `23` | `-0.91` | `70.2%` | `0` | `-$4.78` | **`-$4.04`** | `-$2.24` | `+$0.09` | `+$1.47` |
| `ZZ_CMP_M10_[-5,+15]` | F2 `Pbb` | `EVAL_ExEDRV` | `499 (388)` | `89` | `-3.20` | `65.4%` | `0` | `-$12.33` | **`-$6.84`** | `-$1.12` | `+$25.92` | `+$35.13` |
| `ZZ_CMP_M10_[-5,+15]` | F2 `Pbb` | `M3_Ref_FULL` | `69 (56)` | `24` | `-8.73` | `94.6%` | `0` | `-$7.31` | **`-$7.21`** | `-$7.21` | `-$3.16` | `-$0.95` |
| `ZZ_CMP_M10_[-8,+15]` | F2 `Pbb` | `EVAL_4_OOS` | `110 (41)` | `12` | `-0.29` | `52.0%` | `0` | `+$0.64` | `+$0.64` | `+$2.88` | `+$4.12` | `+$4.51` |
| `ZZ_CMP_M10_[-8,+15]` | F2 `Pbb` | `EVAL_4_FULL` | `532 (109)` | **`24`** | **`+0.41`** | `43.5%` | `0` | `+$1.49` | `+$1.49` | `+$3.75` | `+$8.73` | `+$9.80` |
| `ZZ_CMP_M10_[-8,+15]` | F2 `Pbb` | `CYCLE_2_OOS` | `50 (19)` | `8` | **`-0.97`** | `60.0%` | `0` | **`-$0.43`** | **`-$0.43`** | `+$0.57` | `+$1.26` | `+$1.49` |
| `ZZ_CMP_M10_[-8,+15]` | F2 `Pbb` | `M3_Ref_FULL` | `69 (6)` | `3` | `-16.23` | `100.0%` | `0` | **`-$0.48`** | **`-$0.48`** | `-$0.48` | `-$0.43` | `-$0.43` |
| `UNGATED_[-8,+15]` | F2 `Pbb` | `EVAL_4_FULL` | `532 (532)` | `127` | `-3.85` | `60.9%` | `423` | `-$25.03` | **`-$20.41`** | `-$13.52` | `+$28.92` | `+$41.70` |

- **Causa exacta del colapso de F1 (`S2_ENT_SP_+8`, `g_sweet`)**: Incluso antes de `Pess_Zombie`, `S2_ENT_SP_+8` se vuelve negativo bajo `Pess_60s` en OOS (`-$2.13` `EVAL_4_OOS`, `-$1.25` `CYCLE_2_OOS`) y `g_sweet` se vuelve negativo ya en `Base` OOS (`-$5.23` / `-$3.78`); bajo `Pess_Zombie` (`-426.54 bps` en los `89..144` no-TP que fallan el hurdle `+4 bp`), la pérdida acumulada alcanza **`-$470.26` a `-$958.07`**.
- **Causa exacta del rechazo de F2 (`ZZ_CMP_M10`)**: Con `[-5,+15]` el Puente Browniano continuo dispara probabilidad promedio de barrido `64.5%..70.2%`, hundiendo `PessBB$` a **`-$7.54` (`-$13.12` con `emp_var_sec`)**, `OOS -$6.92`, `CYCLE_2_OOS -$4.04` (`t_u = -2.82`); con `[-8,+15]`, sobreviven apenas `109` disparos (`n_eff = 24` desduplicados), `t_u = +0.41` (indistinguible de cero frente a `t_crit`), falla **`CYCLE_2_OOS = -$0.43`** y **`M3_Ref = -$0.48`**, y su versión sin gate colapsa a `-$20.41`.
- **VEREDICTO BINARIO DECISIÓN #3**: **`TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE`** (`S2_ENT_SP_+8_PessZombie_PASS=False`, `g_sweet_d3_PASS=False`, `g_sweet_d4_PASS=False`, `ZZ_CMP_M10_[-5,+15]_PessBB_PASS=False`, `ZZ_CMP_M10_[-8,+15]_PessBB_PASS=False`). **`M3` permanece SIEMPRE en TP estándar** y V4.1 instrumenta únicamente un ring buffer `post_close_update` zero-alloc (`96 B/slot`, `+15s/+30s/+60s/+180s/+300s` y barreras continuas en sombra) sin alterar el TP en vivo.

### 4.3 Verificación Final de `Baby Immunity (<30m & uPnL > -250bp)` `[EMPIRICAL_REAL_38H]`

Medición sobre `58` cortes cada `30 m` en `[8.0 h .. 36.5 h]` (`obs_h - 1.0 h`, horizonte futuro `>= 84.0 m`; `EndOfStreamMtm` clasificado estrictamente como `Open`):

| Brazo | Cohorte | Regla | `n_baby` | `TP%` | `TP_Net$` | `Stub` | `Liq` | `Open` | `n_mat` | `MatTP%` | `MatLiq` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_CycleV1` | `ALL_OPEN` | **`<30m & >-250bp`** | `188` | **`81.4%`** | `+$24.01` | `12` | **`5`** | `18` | `1,136` | `25.4%` | `102` |
| `M1_CycleV1` | `ALL_OPEN` | `<30m & >NO_CAP` | `202` | `78.7%` | `+$24.34` | `12` | **`13`** | `18` | `1,122` | `25.1%` | `94` |
| `M1_CycleV1` | `RED_ONLY` | `<30m & >-250bp` | `39` | **`82.1%`** | `+$7.15` | `5` | `1` | `1` | `1,051` | `23.2%` | `101` |
| `M4_CycleV1` | `ALL_OPEN` | **`<30m & >-250bp`** | `216` | **`86.6%`** | `+$35.42` | `13` | **`0`** | `16` | `912` | `47.3%` | `60` |
| `M4_CycleV1` | `ALL_OPEN` | `<30m & >NO_CAP` | `222` | `84.2%` | `+$35.42` | `13` | **`6`** | `16` | `906` | `47.6%` | `54` |
| `M4_CycleV1` | `RED_ONLY` | `<30m & >-250bp` | `41` | **`87.8%`** | `+$8.02` | `4` | **`0`** | `1` | `778` | `42.2%` | `60` |
| `M3_Ref` | `ALL_OPEN` | **`<30m & >-250bp`** | `74` | **`82.4%`** | `+$17.24` | `7` | **`0`** | `6` | `411` | `73.5%` | `0` |
| `M3_Ref` | `RED_ONLY` | `<30m & >-250bp` | `4` | `100.0%` | `+$0.48` | `0` | `0` | `0` | `317` | `69.7%` | `0` |

El umbral `-250 bps` elimina **`8/13` liquidaciones bebé en `M1_Cycle`** y **`6/6` en `M4_Cycle` (`100%` evitadas)** conservando intacto prácticamente todo el TP neto (`+$24.01` vs `+$24.34` y `+$35.42` vs `+$35.42`). **`GO_V41` CONFIRMADO**.

---

## 5. SPEC CONGELADA V4.1 (Lista para Implementación en `src/`)

| # | Parámetro / Capa V4.1 | Valor Congelado en V4.1 | Dictamen Gate V4.0 (`37.90 h`) | Nota de Implementación Hexagonal |
|---:|---|---|---|---|
| `1` | **Brazos y Universos (`9` brazos)** | `M3` (`STANDARD_12`), `M1` (`HIVOL_12`), `M4` (`UNIVERSE_18` = `S12+E6`) × `{Ref, CycleV1, CycleV2}` | Activo en V4.1 (**0 listas negras por símbolo**) | Universos ex-ante en [`src/domain/arms/universes.rs`](../src/domain/arms/universes.rs); agregar `M3CycleV1`, `M3CycleV2` y retirar `CycleV3`. |
| `2` | **Tiers y Aislamiento (`27` portafolios)** | `Micro64` (`$64`), `Tier500` (`$500`), `Control2000` (`$2,000`), `9 × 3 = 27` portafolios aislados | Verificado `max_eof_resid_e8 == 0` (`27/27`) | Sin cambios en capital base ni aislamiento por `(arm, tier)`. |
| `3` | **Variantes `CycleFlush`** | **`V1` (`CycleV1`) + `V2` (`CycleV2`)** sobrevivientes; unlock inicial **`24.00 h`** (`V1` meseta `1500 bps`, `V2` rampa `1000 bps` desc.) | **Decisión #1: `V3` ELIMINADA** (`0/6` suites, `-$18..-$100` vs `V1/V2` incluso con `Mkr=100%`) | Eliminar `CycleV3` (`ARMED`/`entry_freeze`/rampa `600_000`) de los brazos V4.1; mantener FSM `V1` y `V2`. |
| `4` | **Liquidación y Denominador de Ciclo** | **`NET_50_50` + `Liq-Debt Carve-Out`** (`Gc = W_op + uPnL - W0 + Debt_Liq`) | **GO_V41** (`rc > 100%` baja de `835/835m` a `0/835m` en `6/6` portafolios `Cycle`) | Liquidar `50% / rc / (50%-rc)` contra `G_c` con `G_min = 1.0%` sin descontar `Debt_Liq`. |
| `5` | **Inmunidad Bebé (`Baby Immunity`)** | **`age_ns < 30m` Y `uPnL_bps > -250 bps`** excluidas del corte de *clip* de ciclo | **GO_V41 CONFIRMADO** (`81.4% / 86.6% / 82.4%` TP; elimina `8` liqs `M1` y `6/6` `M4`) | Proteger posiciones jóvenes sanas al seleccionar y podar candidatos del `CycleFlush`. |
| `6` | **Guardia Anti-Liq Pre-Entrada** | **`sigma_60s <= 120 bps`** (universal en entradas, `0` excepciones por símbolo) | **GO_V41 CONGELADO** (`+$62.34` FULL, `+$73.20` OOS, `14/25` liqs evitadas, `3/3` LOSO `+`; `180 bps` Alt. Cons.) | Bloquear pre-entrada cuando `sigma_60s_bps > 120.0` (antes de abrir slot/cola). |
| `7` | **Cuarentena Post-Liquidación** | **`Q_FIX` DESACTIVADA**; conservar solo `EMERGENCY_SYMBOL_COOLDOWN_NS = 30m` | **Decisión #2: `Q_FIX_{1,2,4}h` `NO_GO`** (`12/12` combinaciones negativas `-$11.93..-166.38`) | No añadir bloqueo bidireccional `1h/2h/4h` post-liquidación. |
| `8` | **Gestión de Slots `M4` (`EXTRA_6`)** | **`E6_cap` DESACTIVADO** (`10` slots compartidos sin tope artificial para `EXTRA_6`) | **Decisión #2: `E6_cap {3,4,5}` `NO_GO`** (`cap=3 -$30.46`, `cap=4 -$16.73`, `cap=5 -$1.36`) | No limitar `EXTRA_6` a `3`, `4` o `5` slots; mantener `V13_MAX_SAME_SIDE_SLOTS = 5`. |
| `9` | **Política de TP y Telemetría Post-Close** | **`TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE`** (`96 B/slot` zero-alloc: `+15/30/60/180/300s` + barreras `[-5,+15]`, `[-8,+15]`, `+8`) | **Decisión #3: `F1/F2` FALSADOS** (`Pess_Zombie` `-$470..-$958`; `Pess_BB` `OOS <= 0` / `n_eff=24`); **`M3` siempre TP estándar** | `0` alteraciones de TP en vivo; registrar trayectoria continua post-cierre para calibración futura V4.2. |
| `10` | **Contabilidad `E8`, `M_cum` y 4 Leyes D** | `i128 E8` (`drift_e8 == 0`), `M_cum = 327` (`t_crit = 4.170` sobre base `M_cum_ref = 321`), **4 Leyes D** | `drift_e8 = 0`, `resid_e8 = 0` en `27/27`; `M_cum_ref = 321` verificado | `<= 350` líneas/archivo (`src/`), `3` deps (`Cargo.toml`), `0` `unsafe/unwrap/expect/panic!`, UTF-8 sin BOM + LF. |

---

## 6. Evidencia de Verificación y Conformidad SCAR-LOCK

- **Pruebas unitarias del verificador (`--self-test`)**: `python scripts/research/gate_v4_38h_final.py --self-test` -> **`7/7` pruebas deterministas aprobadas (`exit 0`, `0 Traceback`)**:
  1. Separación `EOF` operativa vs `EndOfStreamMtm` sin doble conteo.
  2. Conservación exacta `CycleLedgerE8` `NET_50_50 + Carve-Out` y Guardias 1 & 2 de `V3`.
  3. Causalidad estricto-temporal de `sig60` y `Q_FIX` (sin disparos fantasma).
  4. Ordenamiento estricto de cotas `PessGlb <= PessPkt <= Pess60s <= Base <= Opt`.
  5. Exactitud cerrada del Puente Browniano `Pess_BB` y monotonicidad.
  6. Fronteras exactas de `Baby Immunity` (`<30m & uPnL > -250 bps`).
  7. Cero llamadas de red, cero listas negras por símbolo en reglas, paridad SSOT de `t_crit_holm`.
- **Determinismo bit a bit**: Dos corridas consecutivas completas sobre [`data_local/audit_v4_38h/`](../data_local/audit_v4_38h) retornaron `exit1 = 0`, `exit2 = 0`, `0 Traceback` e idéntico hash **`SHA-256 = DD7AAB09AFD524567CB679A53EC841BB844ECCA34F85A55F476F9A56DD12BE23`**.
- **Auditoría SCAR-LOCK**: `0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `10` scripts congelados de `scripts/research/`; `100%` UTF-8 sin BOM + LF-only (`\n`) en los `3` archivos del Gate.
