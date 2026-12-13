# VORTEX-ALFA-4 — Auditoría Forense Post-Desbloqueo 24H (`29.50 h`) y Autopsia de Sequía desde `08:23 CLT` (`11:23 UTC`)

> **Estado**: Auditoría Forense Offline SCAR-LOCK (`0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `6` scripts congelados previos) | **Snapshot Fuente**: [`data_local/audit_v4_29h/`](../data_local/audit_v4_29h) (`run_id = v4_run_1796971295642423523`, `pulse_seq = 1770`, `2026-12-12 12:11:37 UTC` = `09:11:37 CLT`, `obs_h = 29.5003 h`, `events_processed = 238,348,227`, `global_max_abs_drift_e8 = 0`, LITE `QA = 0`) | **Scripts Ejecutados (Sin Editar)**: [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py), [`lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py), [`lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py) (`exit 0`, `0 Traceback`), y nuevo auditor [`audit_v4_29h_post_unlock.py`](../scripts/research/audit_v4_29h_post_unlock.py) (`5/5 --self-test`, `exit 0`)

---

## 1. Resumen Ejecutivo, Integridad del Snapshot `29.50 h` y Conciliación Exacta de `L0` vs `latest_state.json`

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA Y CERO DATA PEEKING**:
> - **`[EMPIRICAL_REAL 0..29.50h]`**: Toda medición de integridad, autopsia de sequía `08:23 CLT` (`11:23 UTC`), delta `22.58 h -> 29.50 h`, rescates `BreakevenDecay`, transición post-desbloqueo `24.00 h -> 29.50 h`, deadlock `G <= 0`, y evaluación de Capas 2, 3 y 4 empíricas procede directamente de [`data_local/audit_v4_29h/`](../data_local/audit_v4_29h) sellado causalmente al instante exacto de `latest_state.json` (`pulse_seq = 1770`, `ts_ns = 1797077497269032873`).
> - **`[BOUNDED_EV_MODEL]`**: Las cotas `[Pess / Base / Opt]` de `g_sweet` (`L1/L3`) y `M3_Ref` usan exclusivamente los 4 puntos discretos de `markout_update` (`+1s/+5s/+15s/+60s`, excluyendo `2` TPs in-flight `<=65s` sin imputar).
> - **`[SYNTHETIC_CONTINUATION 29.50..72.00h]`**: Las proyecciones `S1..S4`, `BOOT_EMP_200` y `BOOT_NOLIQ_200` (`seed = 42`, `drift_e8 == 0`) posteriores a `pulse_seq = 1770` son continuaciones de modelo offline y **NO constituyen evidencia OOS real**.
> - **Cero re-ajuste sobre `22.58h..29.50h`**: No se modificó ni re-calibró ningún umbral, regla ni script congelado sobre el bloque OOS `+6.92 h`.

### 1.1 Resumen Ejecutivo (Hallazgos Clave a `29.50 h`)

1. **Integridad perfecta y sellado causal (`+7.39s..+18.70s`)**: `bad_lines = 0`, `global_max_abs_drift_e8 = 0`, `max_trade_drift_e8 = 0`, `max_reg_drift_e8 = 0`, `QA = 0` (LITE). El corte en vivo capturó `+9` trades y `+1` evento `markout_update` posteriores a `latest_state.ts_ns` (`M1_Ref` `+4` trades / `+1` evento, `M4_Ref` `+5` trades). Sellando un espejo causal en scratch (`close_ts_ns <= ls_ts` y `ts_ns <= ls_ts`) sin mutar `data_local/audit_v4_29h/`, se obtiene paridad exacta `14,828 / 14,828` trades, `14,826 / 14,826` (`100.0%`) markouts maduros `>65s` (`2` in-flight `<=65s` en `M1_Ref`), y `18/18` portafolios `Cycle` con `L_red` exacto.
2. **Conciliación contable exacta `E8` (`residual_e8 == 0`)**: El delta detectado en `22.58 h` (`-$26.95`, exacto `-$26.945414`) y `29.50 h` (`-$33.28`, exacto `-$33.281314`) entre `Sum(EqMTM - W0)` de `latest_state.json` y `L0 Base EqMTM` de `lab_integrated_v41_master.py` queda explicado al **nanodólar (`EXACT_E8_RESIDUAL = 0`)**: `93.5%–97.5%` es **funding acumulado en posiciones aún abiertas** (`-$26.2622` @22h, `-$31.1225` @29h, concentrado en `M1`), neto de **comisiones de entrada/parciales abiertas** (`-$4.1023` @22h, `-$2.8445` @29h) y **PnL bruto de salidas parciales ya acreditadas en posiciones aún abiertas** (`+$3.4191` @22h, `+$0.6856` @29h). El `vault_sweep` de `M4_Ref Tier500` (`$5.2869` @`11:23:37 UTC`) no genera discrepancia alguna en `EqMTM - W0`.
3. **Causa raíz dual de la sequía desde `08:23 CLT` (`11:23 UTC`)**:
   - **No hubo caída de feed, freeze V3 ni falta de margen**: `1,770/1,770` pulsos continuos (`60.00–60.01s`, `0` huecos), `entry_freeze == False` (`0` min `ARMED`), `skipped_min_notional_count == 0`, `FreeW >= $27.70` en los `27` portafolios, y `M1_Ref`/`M4_Ref` siguieron ejecutando `149` tiros (`100` `M1_Ref` + `49` `M4_Ref`) hasta `12:11:12 UTC`.
   - **Sequía operacional real en `Cycle` y `M3_Ref` (Compuesta H(d) × H(b))**: Colapso de volatilidad de sábado debajo de `MIN_SIGMA_60S_BPS = 12.0` (`12/12` `STANDARD_12` y `15/18` `UNIVERSE_18` muertos en `11:23..12:11 UTC`), dejando activas solo `EDENUSDT` (`91.5 bp`), `RIVERUSDT` (`84.0 bp`) y `STRKUSDT` (`17.7 bp`). Los brazos `Cycle` (carentes de poda L2A/L2B, `uses_emergency_pruning_2a_2b() == false`) quedaron bloqueados por `positions.contains_key(sym)` + tope `V13_MAX_SAME_SIDE_SLOTS = 5` al atrapar zombis en `STRKUSDT Long` (`10:15 UTC`), `EDENUSDT Long` (`10:42:52 UTC`), `RIVERUSDT Short` (`11:33:23`/`11:55:48 UTC`) y `NMRUSDT Short` (`11:41:00 UTC`), llevando `M4_Cycle` a `0` tiros desde `11:20:31 UTC` y `M1_Cycle Micro64` a `0` cierres tras `11:22:30 UTC` (`08:22:30 CLT`), mientras el último evento crítico no-TP fue `M4_Ref Tier500 vault_sweep ($5.29)` a `11:23:37 UTC` (`08:23:37 CLT`).
4. **Primera ventana real post-desbloqueo (`24.00 h -> 29.50 h`, `331` pulsos)**: Los `18/18` portafolios `Cycle` transicionaron `LOCKED_24H -> WATCHING` en `p = 1440` (`24.0003 h`). `theta_bps` divergió en `regime_1m.jsonl` (`V1/V2 = 1500` bps vs `V3 = 1623..1846` bps), pero hubo **`0` flushes reales y `0` minutos `ARMED`/`entry_freeze`** (`trades` y `events` `V1==V2==V3` idénticos). En vivo, `M1_Cycle Micro64` quedó en **deadlock permanente (`G <= 0`, `331/331` min, `G = -$4.20`)**, `M4_Cycle Micro64` bloqueado `82` min (`G < G_min1`, `29` min `G <= 0`), y `M1_Cycle Tier500` bloqueado `331/331` min con `r > 100%` (`165.23%`); con **`Liq-Debt Carve-Out + Baby Immunity`** los minutos en `rc > 100%` bajan a **`0 / 331` en los `6/6` portafolios** (`rc = 28.19%..48.77%`).
5. **Estabilidad OOS `+6.92 h`**: `L0 Base EqMTM` saltó `+$354.21` (`-$217.53 -> +$136.68`). En Capa 2 (`56 -> 84` catástrofes), **`P1` (`68/84 = 81.0%`, `+$103.96`) vuelve a superar a `P3d` (`76/84 = 90.5%`, `+$102.00`)**, y **`P3d` pasa a `FALSADO` en AMBOS folds LOSO** (`Ex-EDEN` y `Ex-RIVER`); sobre los `6` `Cycle` solos, tanto `P1` (`-$87.83`) como `P3d` (`-$86.64`) son **neto negativos** por sacrificio de TPs `RIVERUSDT`/`EDENUSDT` en `M1_CycleV1 Control2000`. `g_sweet(d=3/4)` conserva signo positivo en `sig<25 & |s|<0.60` (`d=3 Base = +$1.09`, `d=4 Base = +$8.68`) mientras `BELL_NEG_CTRL` colapsa a `-$176.97`.

### 1.2 Integridad del Snapshot LITE y Sesgo de Copia en Vivo

- **Conteos de fuente**: `bad_lines = 0` en los `27` archivos JSONL (`9` baúles), `max_trade_drift_e8 = 0`, `max_reg_drift_e8 = 0`, `global_max_abs_drift_e8 = 0`, `queue_abort_lines = 0` (pre-filtrado LITE esperado), y todas las `9` series `regime_1m.jsonl` cierran exactamente en `pulse_seq = 1770` (`+0.00s` respecto a `latest_state.json`).
- **Sesgo de copia en vivo (`+7.39s..+18.70s`)**:
  - `latest_state.json` reporta `14,828` trades cerrados y `183` posiciones abiertas; el snapshot crudo contiene `14,837` líneas en `trades.jsonl` (`+9` trades trailing) y `+1` `markout_update` trailing:
    - `M1_Ref` (`+4` trades, `+1` evento): `tid=2411 Tier500` (`close=+7.39s`, `+$0.36`), `tid=2412 Control2000` (`+7.39s`, `+$1.67`), `tid=2413 Tier500` (`+12.64s`, `+$0.16`), `tid=2414 Control2000` (`+12.64s`, `+$0.16`) — todos `EDENUSDT Short TakeProfitSv` — y evento `markout_update` `tid=2409 Micro64 EDENUSDT` (`dt=+18.70s`).
    - `M4_Ref` (`+5` trades, `0` eventos): `tid=1742..1746 EDENUSDT Short TakeProfitSv` (`close=+7.39s..+12.64s`, `+$0.03..+$1.67`).
  - Espejo sellado causal en scratch (`sealed_v4_29h`, sin mutar `data_local/audit_v4_29h/`): `ls_trades == vault_trades = 14,828`, paridad `markout_update` = **`14,826 / 14,828`** (`mature>65s = 14,826 / 14,826 [100.0%]`, `in_flight_mk60<=65s = 2` en `M1_Ref`), y `L_red == sum(-open_red_upnl_e8)` exacto en los `18/18` portafolios `Cycle`.

### 1.3 Conciliación Contable Exacta `L0 Base EqMTM` vs `latest_state.json` (`residual_e8 == 0`)

En [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs#L92-L98), `latest_state.json` cumple con `drift_e8 == 0`:
$$\text{EqMTM} - W_0 = (\text{wallet} + \text{vault\_locked} - W_0) + \text{uPnL} = \text{realized\_net} + \text{uPnL}$$
mientras que [`lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py#L3458-L3460) define `L0 Base EqMTM = sum(closed.net) + sum(open.upnl)`. Por tanto, la diferencia algebraica exacta en `i128 E8` entre ambas magnitudes en los `4` brazos `Eval` (`12` portafolios) es:
$$\text{diff} = (\text{EqMTM} - W_0) - L_0 = \underbrace{\bigl(\text{cum\_gross} - \textstyle\sum \text{closed.gross}\bigr)}_{\text{gross\_diff (parciales abiertas)}} - \underbrace{\bigl(\text{fees\_snap} - \textstyle\sum (\text{fee\_in}+\text{fee\_out})_{\text{closed}}\bigr)}_{\text{open\_fee (entradas/parciales abiertas)}} - \underbrace{\bigl(\text{fund\_snap} - \textstyle\sum \text{closed.funding}\bigr)}_{\text{open\_fund (funding posiciones abiertas)}}$$

| Corte | `Sum(EqMTM - W0)` | `L0 Base EqMTM` | `diff` Exacto | `gross_diff` | `-open_fee` | `-open_fund` | `VaultLocked$` | `max_ledger_drift` / `res_e8` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`22.58 h` (`p=1355`)** | `-$244.4746` | `-$217.5292` | **`-$26.9454`** | `+$3.4191` | `-$4.1023` | **`-$26.2622`** (`97.5%`) | `$0.0000` | **`0` / `0`** |
| **`29.50 h` (`p=1770`)** | `+$103.4008` | `+$136.6821` | **`-$33.2813`** | `+$0.6856` | `-$2.8445` | **`-$31.1225`** (`93.5%`) | `$5.2869` | **`0` / `0`** |

<details>
<summary>Desglose E8 por los 12 portafolios Eval (22.58 h y 29.50 h, residual_e8 = 0 en 24/24 filas)</summary>

| Corte | Brazo | Tier | `EqMTM-W0` | `L0_Base` | `diff` | `gross_diff` | `-open_fee` | `-open_fund` | `Vault$` | `res_e8` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `22.58h` | `M1_Ref` | `Micro64` | `-$6.4923` | `-$5.7357` | `-$0.7566` | `+$0.0096` | `-$0.0269` | `-$0.7393` | `$0.0000` | `0` |
| `22.58h` | `M1_Ref` | `Tier500` | `-$41.1049` | `-$35.1791` | `-$5.9257` | `+$0.1926` | `-$0.2317` | `-$5.8867` | `$0.0000` | `0` |
| `22.58h` | `M1_Ref` | `Control2000` | `-$121.8400` | `-$115.7817` | `-$6.0583` | `+$0.5933` | `-$0.5713` | `-$6.0803` | `$0.0000` | `0` |
| `22.58h` | `M1_CycleV1` | `Micro64` | `-$4.8908` | `-$4.1121` | `-$0.7787` | `+$0.0096` | `-$0.0353` | `-$0.7530` | `$0.0000` | `0` |
| `22.58h` | `M1_CycleV1` | `Tier500` | `-$15.6352` | `-$9.5957` | `-$6.0396` | `+$0.1926` | `-$0.2934` | `-$5.9388` | `$0.0000` | `0` |
| `22.58h` | `M1_CycleV1` | `Control2000` | `+$14.4810` | `+$20.8077` | `-$6.3267` | `+$0.5933` | `-$0.8754` | `-$6.0446` | `$0.0000` | `0` |
| `22.58h` | `M4_Ref` | `Micro64` | `-$4.8747` | `-$4.8315` | `-$0.0432` | `+$0.0000` | `-$0.0287` | `-$0.0145` | `$0.0000` | `0` |
| `22.58h` | `M4_Ref` | `Tier500` | `-$3.8089` | `-$3.5204` | `-$0.2885` | `+$0.0000` | `-$0.1727` | `-$0.1157` | `$0.0000` | `0` |
| `22.58h` | `M4_Ref` | `Control2000` | `-$91.2058` | `-$90.8283` | `-$0.3776` | `+$0.7481` | `-$0.8462` | `-$0.2795` | `$0.0000` | `0` |
| `22.58h` | `M4_CycleV1` | `Micro64` | `-$1.5353` | `-$1.4919` | `-$0.0433` | `+$0.0000` | `-$0.0288` | `-$0.0145` | `$0.0000` | `0` |
| `22.58h` | `M4_CycleV1` | `Tier500` | `+$3.0841` | `+$3.2491` | `-$0.1650` | `+$0.1658` | `-$0.2151` | `-$0.1157` | `$0.0000` | `0` |
| `22.58h` | `M4_CycleV1` | `Control2000` | `+$29.3481` | `+$29.4905` | `-$0.1423` | `+$0.9140` | `-$0.7768` | `-$0.2795` | `$0.0000` | `0` |
| `29.50h` | `M1_Ref` | `Micro64` | `-$6.2157` | `-$5.2380` | `-$0.9777` | `+$0.0173` | `-$0.0346` | `-$0.9604` | `$0.0000` | `0` |
| `29.50h` | `M1_Ref` | `Tier500` | `-$13.2560` | `-$5.7173` | `-$7.5387` | `+$0.1428` | `-$0.2069` | `-$7.4745` | `$0.0000` | `0` |
| `29.50h` | `M1_Ref` | `Control2000` | `-$37.5643` | `-$29.8311` | `-$7.7332` | `+$0.1540` | `-$0.5076` | `-$7.3796` | `$0.0000` | `0` |
| `29.50h` | `M1_CycleV1` | `Micro64` | `-$8.4168` | `-$7.4382` | `-$0.9786` | `+$0.0173` | `-$0.0387` | `-$0.9571` | `$0.0000` | `0` |
| `29.50h` | `M1_CycleV1` | `Tier500` | `-$11.4368` | `-$3.7412` | `-$7.6956` | `+$0.0190` | `-$0.2121` | `-$7.5025` | `$0.0000` | `0` |
| `29.50h` | `M1_CycleV1` | `Control2000` | `+$156.9351` | `+$164.7855` | `-$7.8505` | `+$0.0190` | `-$0.5023` | `-$7.3671` | `$0.0000` | `0` |
| `29.50h` | `M4_Ref` | `Micro64` | `-$3.5883` | `-$3.5819` | `-$0.0064` | `+$0.0077` | `-$0.0268` | `+$0.0127` | `$0.0000` | `0` |
| `29.50h` | `M4_Ref` | `Tier500` | `+$10.0614` | `+$10.0339` | `+$0.0275` | `+$0.1428` | `-$0.1894` | `+$0.0741` | `$5.2869` | `0` |
| `29.50h` | `M4_Ref` | `Control2000` | `-$55.4053` | `-$55.1859` | `-$0.2194` | `+$0.1428` | `-$0.5424` | `+$0.1802` | `$0.0000` | `0` |
| `29.50h` | `M4_CycleV1` | `Micro64` | `-$1.3855` | `-$1.3751` | `-$0.0103` | `+$0.0077` | `-$0.0270` | `+$0.0089` | `$0.0000` | `0` |
| `29.50h` | `M4_CycleV1` | `Tier500` | `+$7.4721` | `+$7.5456` | `-$0.0735` | `+$0.0077` | `-$0.1467` | `+$0.0655` | `$0.0000` | `0` |
| `29.50h` | `M4_CycleV1` | `Control2000` | `+$66.2009` | `+$66.4258` | `-$0.2248` | `+$0.0077` | `-$0.4098` | `+$0.1773` | `$0.0000` | `0` |

</details>

---

## 2. Autopsia Forense de la Sequía de Tiros desde `08:23 CLT` (`11:23 UTC`) `[EMPIRICAL_REAL 0..29.50h]`

### 2.1 Veredicto de Causa Raíz

> [!NOTE]
> **VEREDICTO**: La sequía desde `08:23 CLT` (`11:23 UTC`) **NO es un fallo de infraestructura, feed ni margen**; es un fenómeno **dual**:
> 1. **Sequía operacional real y selectiva en `M3_Ref`, `M4_CycleV1..V3` y `M1_CycleV1..V3 Micro64` (`0` cierres post-`11:23 UTC`)**, causada por la interacción de **Hipótesis (d) — colapso de volatilidad de sábado debajo de `MIN_SIGMA_60S_BPS = 12.0` (`15/18` pares muertos)** con **Hipótesis (b) — bloqueo por posición abierta única por símbolo (`positions.contains_key(sym)`), ausencia de poda L2A/L2B en `Cycle` (`uses_emergency_pruning_2a_2b() == false`) y saturación `V13_MAX_SAME_SIDE_SLOTS = 5` en Longs**.
> 2. **Silencio parcial de alertas Telegram tras `08:23:37 CLT` (`11:23:37 UTC`)**: el último evento crítico no-TP fue `M4_Ref Tier500 vault_sweep ($5.29)` a `11:23:37 UTC`; en `11:23:38..12:11:37 UTC` hubo **`0` eventos críticos** (`0` `PruneEmergency`, `0` `IsolatedLiquidation`, `0` `VaultSweep`, `0` `CycleFlush`, `0` `V3 ARMED`). Además, [`vortex-alfa4-tg.service`](../deploy/v4/vortex-alfa4-tg.service#L14) filtra TPs a `--tp-tier Micro64`, silenciando los `26` cierres de `M1_Cycle Tier500/Control2000`, mientras `M1_Ref Micro64` (`36` TPs) y `M4_Ref Micro64` (`15` TPs) sí cerraron únicamente en `EDENUSDT`/`RIVERUSDT`/`NMRUSDT`.

### 2.2 Evidencia de Cadencia por Tramo de 15 Minutos (`10:30..12:11:37 UTC`) y por `Arm x Tier`

| Brazo | `10:30` (Op/Cl) | `10:45` (Op/Cl) | `11:00` (Op/Cl) | `11:15` (Op/Cl) | `11:30` (Op/Cl) | `11:45` (Op/Cl) | `12:00..12:11` (Op/Cl) | `LastOpen` | `LastClose` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | `0 / 0` | `0 / 0` | `0 / 0` | `0 / 0` | `0 / 0` | `0 / 0` | `0 / 0` | `09:13:31` | `09:44:31` |
| `M1_Ref` | `21 / 20` | `17 / 16` | `56 / 52` | `21 / 23` | `37 / 33` | `32 / 34` | `30 / 27` | `12:11:12` | `12:11:12` |
| `M1_CycleV1..V3` | `33 / 30` | `7 / 7` | `35 / 33` | `17 / 17` | `14 / 12` | `8 / 7` | **`0 / 0`** | `11:55:48` | `11:55:11` |
| `M4_Ref` | `5 / 4` | `18 / 16` | `24 / 25` | `7 / 7` | `20 / 21` | `12 / 13` | `15 / 13` | `12:08:43` | `12:08:43` |
| `M4_CycleV1..V3` | `21 / 18` | `0 / 0` | `2 / 2` | `1 / 1` | **`0 / 0`** | **`0 / 0`** | **`0 / 0`** | `11:20:31` | `11:22:08` |

Desglose por `Arm x Tier` para aperturas y cierres `>= 11:23:00 UTC` (`08:23:00 CLT`):
- **`M3_Ref` (`Micro64/Tier500/Control2000`)**: `0 / 0 / 0` opens, `0 / 0 / 0` closes (`last_op = 09:13:31`, `last_cl = 09:15:26` / `09:44:31`).
- **`M1_Ref`**: `Micro64` `38 op / 36 cl` (`EDEN:34, RIVER:3, NMR:1`), `Tier500` `31 op / 28 cl` (`EDEN:22, RIVER:7, NMR:1, ZETA:1`), `Control2000` `41 op / 39 cl` (`RIVER:18, EDEN:22, NMR:1`).
- **`M1_CycleV1..V3`**:
  - `Micro64`: `2` opens (`NMR:1 @11:41:00`, `RIVER:1 @11:33:23`, ambos quedaron atrapados) y **`0` cierres** desde `11:22:30 UTC` (`tid=1959 NMRUSDT Short`, **`08:22:30 CLT`**).
  - `Tier500`: `7 op / 7 cl` (`RIVERUSDT` únicamente, se atascó a las `11:33:23 UTC`).
  - `Control2000`: `21 op / 19 cl` (`RIVERUSDT:20, NMRUSDT:1`, se atascó en `RIVERUSDT Short` a las `11:55:48 UTC`).
- **`M4_Ref`**: `Micro64` `15 op / 15 cl`, `Tier500` `14 op / 13 cl`, `Control2000` `22 op / 21 cl` — **100% en `EDENUSDT` (`51/51`)**.
- **`M4_CycleV1..V3`**: `0 / 0 / 0` opens, `0 / 0 / 0` closes (`Micro64/Tier500` pararon a `10:42:52 UTC`; `Control2000` paró a `11:20:31 UTC`).

### 2.3 Test Cuantitativo de las 4 Hipótesis y Referencias `src/` (`file:line`)

| Hipótesis | Veredicto | Evidencia Empírica & Referencia Exacta en Código |
|---|---|---|
| **(a) Stall de feed / pulsos / reconexiones** | **FALSADA** | `1,770/1,770` pulsos en los `9` baúles con `dt(min/med/max) = 60.00s / 60.00s / 60.01s`, **`0` huecos (`>65s` o `<55s`)**, `238,348,227` eventos (`+46.06M` desde `p=1355`). `M1_Ref` y `M4_Ref` operaron hasta `12:11:12 UTC` (`+7.39s..+12.64s` post-corte). |
| **(b) Saturación de slots, bloqueo por símbolo y margen libre** | **PARCIALMENTE CONFIRMADA (Símbolo + `L=5`, NO Margen)** | **Margen libre NO es cuello de botella**: `skipped_min_notional_count == 0` en los `27/27` portafolios (`ablation_policy.rs:330`), `passes_min_entry_clip` (`ablation_hooks.rs:129-133`, `V13_MIN_ENTRY_CLIP_RATIO = 0.50` en `m2_steroids_core.rs:16`) pasa `27/27` (`min FreeW = $27.70` en `M1_Cycle Micro64` vs `MinReq / 5x = $2.10`). **El bloqueo real es estructural**: `ablation_policy.rs:312` (`self.ledger.positions.contains_key(sym)`) prohíbe abrir nuevas órdenes en un símbolo con posición abierta, `m2_steroids_core.rs:210` + `common_layers.rs:12,32` (`V13_MAX_SAME_SIDE_SLOTS = 5`) bloquean cualquier `Long` adicional cuando `L=5` (`M1_Cycle Micro64` `9(5/4)`, `M4_Cycle Micro64/Tier500` `7(5/2)`), y `ablation_pruning.rs:174,289` (`uses_emergency_pruning_2a_2b() == false` en `mod.rs:198-200`) impide a `Cycle` desalojar zombis (`EDENUSDT Long` @`10:42:52 UTC`, `STRKUSDT Long` @`10:15 UTC`, `RIVERUSDT Short` @`11:33/11:55 UTC`). Así `M4_Cycle` no pudo tocar `EDENUSDT` tras `10:42:52`, mientras `M4_Ref` desalojó `EDENUSDT` vía L2A (`11:06:40 UTC` en `Control2000`) y mantuvo `EDENUSDT` libre en `Micro64/Tier500` para `51` tiros. |
| **(c) `V3 ARMED` `entry_freeze` o cooldowns post-liq/L2A** | **FALSADA** | `V3 ARMED = 0` min y `entry_freeze = False` siempre (`ablation_policy.rs:305-311`). El cooldown de `30 min` por símbolo tras liquidación (`EMERGENCY_SYMBOL_COOLDOWN_NS = 1_800_000_000_000` en `ablation_pruning_state.rs:20,108-123`, armado por `ablation_runner.rs:253-255` en `Cycle`) venció a las `09:41:38 UTC` (última liq `Cycle` `09:11:38 UTC`), `101 min` antes de `11:23 UTC`. En `Ref`, el último L2A (`11:06:40 UTC`) venció a `11:36:40 UTC` y `M1_Ref`/`M4_Ref` siguieron operando. |
| **(d) Caída de volatilidad de sábado (`sigma_60s < 12 bps`)** | **CONFIRMADA (Causa Primaria)** | Gate `MIN_SIGMA_60S_BPS = 12.0` (`ablation_signals.rs:13`, `m2_steroids_core.rs:190`, `common_layers.rs:96`). En `11:23..12:11 UTC` (`49` min), **`12/12` `STANDARD_12` y `15/18` `UNIVERSE_18` colapsaron**: `7` pares (`DOGE, DOT, LINK, SUI, UNI, XRP, AVAX`) marcaron `0.0%` de minutos `>=12 bps`, otros `3` (`NEAR, PENDLE, SOL`) solo `2.0%`, `1000PEPE` cayó de `16.4% -> 2.0%`, `ENA` `18.3% -> 6.1%`, `AAVE` `6.1%`, `ADA` `8.2%` (ya abierto + `sp=8.00`), `XLM` `10.2%` (`sp=8.11`). Solo `EDENUSDT` (`91.49 bp`, `100%`), `RIVERUSDT` (`84.02 bp`, `100%`), `ZETAUSDT` (`26.91 bp`, `100%` — ya abierto Long), `STRKUSDT` (`17.74 bp`, `81.6%` — ya abierto Long), `IOTXUSDT` (`17.81 bp`, `65.3%` — ya abierto Short) y `NMRUSDT` (`13.69 bp`, `57.1%`) superaron `12 bps`. `|score_3f|` no cayó (`0.527 -> 0.519` en `M1_Ref`, `0.523 -> 0.526` en `M4_Ref`, sobre `GREEN_OPT_MIN_SCORE_3F = 0.48` en `m2_steroids_core.rs:11`). |

---

## 3. Delta Real `22.58 h -> 29.50 h` (`+6.92 h`, `+415` Pulsos) `[EMPIRICAL_REAL]`

### 3.1 Tabla Comparativa 9 Brazos x 3 Tiers (`p = 1355 -> p = 1770`)

| Brazo | `Tr@22h` | `Tr@29h` | `+Delta` | `Delta Exits (TP / Stub / Emg / Liq / CF)` | `All Exits @29h (TP/Stub/Emg/Liq/CF)` | `Events (QA/MK/FD/PR/LQ/VS)` |
|---|---:|---:|---:|---|---|---|
| `M3_Ref` | `210` | `237` | `+27` | `25 / 2 / 0 / 0 / 0` | `231 / 6 / 0 / 0 / 0` | `0 / 237 / 26 / 13 / 0 / 0` |
| `M1_Ref` | `1,675` | `2,410` | `+735` | `722 / 0 / 13 / 0 / 0` | `2,360 / 12 / 38 / 0 / 0` | `0 / 2,408 / 273 / 67 / 0 / 0` |
| `M1_CycleV1..V3` *(c/u)* | `1,333` | `1,986` | `+653` | `645 / 3 / 0 / 5 / 0` | `1,955 / 18 / 0 / 13 / 0` | `0 / 1,986 / 276 / 42 / 13 / 0` |
| `M4_Ref` | `1,267` | `1,741` | `+474` | `464 / 3 / 7 / 0 / 0` | `1,702 / 12 / 27 / 0 / 0` | `0 / 1,741 / 88 / 57 / 0 / 1` |
| `M4_CycleV1..V3` *(c/u)* | `1,071` | `1,494` | `+423` | `414 / 6 / 0 / 3 / 0` | `1,470 / 18 / 0 / 6 / 0` | `0 / 1,494 / 92 / 35 / 6 / 0` |

| Brazo | Tier | `Wal@22h` | `Wal@29h` | `dWal` | `Eq@22h` | `Eq@29h` | `dEq` | `uPnL@22h -> @29h` | `Vault$` | `Zmb` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | `Micro64` | `$65.18` | `$65.31` | `+$0.13` | `$64.60` | `$64.86` | `+$0.26` | `-$0.57 -> -$0.45` | `$0.00` | `4->3` |
| `M3_Ref` | `Tier500` | `$509.01` | `$509.98` | `+$0.98` | `$505.47` | `$507.72` | `+$2.25` | `-$3.54 -> -$2.26` | `$0.00` | `3->3` |
| `M3_Ref` | `Control2000` | `$2,035.51` | `$2,039.09` | `+$3.58` | `$2,021.64` | `$2,030.76` | `+$9.12` | `-$13.87 -> -$8.32` | `$0.00` | `3->1` |
| `M1_Ref` | `Micro64` | `$60.76` | `$61.14` | `+$0.39` | `$57.51` | `$57.78` | `+$0.28` | `-$3.25 -> -$3.36` | `$0.00` | `6->8` |
| `M1_Ref` | `Tier500` | `$490.27` | `$504.65` | `+$14.38` | `$458.90` | `$486.74` | `+$27.85` | `-$31.38 -> -$17.90` | `$0.00` | `7->8` |
| `M1_Ref` | `Control2000` | `$1,947.39` | `$2,004.38` | `+$56.99` | `$1,878.16` | `$1,962.44` | `+$84.28` | `-$69.23 -> -$41.95` | `$0.00` | `7->8` |
| `M1_CycleV1..V3` | `Micro64` | `$64.65` | `$59.80` | `-$4.85` | `$59.11` | `$55.58` | `-$3.53` | `-$5.54 -> -$4.22` | `$0.00` | `8->9` |
| `M1_CycleV1..V3` | `Tier500` | `$528.42` | `$520.07` | `-$8.36` | `$484.36` | `$488.56` | `+$4.20` | `-$44.06 -> -$31.50` | `$0.00` | `8->8` |
| `M1_CycleV1..V3` | `Control2000` | `$2,149.53` | `$2,228.19` | `+$78.66` | `$2,014.48` | `$2,156.94` | `+$142.45` | `-$135.05 -> -$71.25` | `$0.00` | `9->8` |
| `M4_Ref` | `Micro64` | `$61.54` | `$62.96` | `+$1.42` | `$59.13` | `$60.41` | `+$1.29` | `-$2.41 -> -$2.55` | `$0.00` | `8->7` |
| `M4_Ref` | `Tier500` | `$512.36` | `$521.98` | `+$9.62` | `$496.19` | `$510.06` | `+$13.87` | `-$16.17 -> -$17.21` | **`$5.29`** | `8->8` |
| `M4_Ref` | `Control2000` | `$1,972.99` | `$1,999.02` | `+$26.03` | `$1,908.79` | `$1,944.59` | `+$35.80` | `-$64.19 -> -$54.43` | `$0.00` | `7->5` |
| `M4_CycleV1..V3` | `Micro64` | `$67.05` | `$65.81` | `-$1.24` | `$62.46` | `$62.61` | `+$0.15` | `-$4.59 -> -$3.20` | `$0.00` | `8->7` |
| `M4_CycleV1..V3` | `Tier500` | `$528.52` | `$527.84` | `-$0.68` | `$503.08` | `$507.47` | `+$4.39` | `-$25.44 -> -$20.37` | `$0.00` | `8->7` |
| `M4_CycleV1..V3` | `Control2000` | `$2,107.05` | `$2,120.25` | `+$13.19` | `$2,029.35` | `$2,066.20` | `+$36.85` | `-$77.70 -> -$54.04` | `$0.00` | `7->5` |

### 3.2 Desenlace de Amenazas Pre-24h y `+28` Nuevas Catástrofes (`22.58 h -> 29.50 h`)

El total catastrófico acumulado en los `4` brazos `Eval` sube de `56` (`22.58 h`) a **`84`** (`+28`: `38` `PruneEmergency` en `M1_Ref`, `27` `PruneEmergency` en `M4_Ref`, `13` `IsolatedLiquidation` en `M1_CycleV1`, `6` `IsolatedLiquidation` en `M4_CycleV1`). Desenlace exacto de las amenazas pre-24h y nuevos eventos:
- **`M1_CycleV1..V3 RIVERUSDT Long` (Micro64/Tier500, abierta `22.309h`)**: **LIQUIDADA** antes del desbloqueo a las `22.801 h` (`05:29:38 UTC`, hold `0.49h`, `sig60 = 199.18`, `Net = -$4.20 / -$32.84`; `Control2000` había cerrado o no abrió esa pata).
- **`M4_CycleV1..V3 EDENUSDT Short` (x3 M/T/C, `DLiq = 8.19%` a `22.58 h`, `open = 22.302h`)**: **LIQUIDADA** antes del desbloqueo a las `22.940 h` (`05:38:01 UTC`, hold `0.64h`, `sig60 = 190.23..198.44`, `Net = -$4.20 / -$14.91 / -$26.20`, total **`-$45.31`**), elevando la deuda de liquidaciones de `M4_Cycle` de `$30.39` a `$75.70` antes de las `24.00 h`.
- **Nuevas catástrofes post-`24.00 h` (`+23` eventos)**: `M1_Ref` sufrió `1` `ZETAUSDT Long` (`open=0.140h -> 25.461h`, `sig60=13.87`, `-$5.46`), `1` `RIVERUSDT Short` (`24.140h`, `sig60=39.65`, `-$2.02`), `3` `RIVERUSDT Short` (`26.427h`, `sig60=60.94`, `-$0.58` c/u), `3` `EDENUSDT Long` (`25.746h`, `sig60=68.26..88.68`, `-$9.40` tot), `3` `EDENUSDT Short` (`27.459h`, `sig60=53.02`, `-$3.93` tot), `2` `EDENUSDT Long` (`28.418h`, `sig60=137.06`, `-$12.06` tot); `M4_Ref` sufrió las mismas `7` `EDENUSDT` `PruneEmergency`; y `M1_CycleV1..V3` sufrió `3` nuevas `IsolatedLiquidation` en `RIVERUSDT Short`: `Micro64` (`open=23.946h -> 26.128h`, `sig60=39.65`, **`-$4.19`** que hundió `G` de `Micro64` a negativo) y `Tier500`/`Control2000` (`open=25.723h -> 26.501h`, `sig60=60.94`, `-$1.20` c/u).
- **Captura `P1` vs `P3d` en las `28` nuevas catástrofes**: `P1` captura `19/28` (`sig60 > 60`) y deja escapar **`9/28`** (`sig60 <= 60`); **`P3d` captura `27/28`**, rescatando `8/9` de las que escapan a `P1` (las `6` `EDENUSDT Short` @`53.02` y las `2` `RIVERUSDT Short` @`39.65`) y dejando escapar únicamente **`M1_Ref Tier500 ZETAUSDT Long`** (`open=0.140h`, `sig60=13.87`, `P_liq=0.0207`, `has_1m=False`).

<details>
<summary>Tabla completa de las 28 nuevas catástrofes (22.58 h -> 29.50 h)</summary>

| Brazo | Tier | Símbolo / Lado | Razón | `Open -> Close (UTC)` | `sig60` / `sp` | `Net$` | `P1` \| `P3d` |
|---|---|---|---|---|---|---:|---|
| `M1_CycleV1` | `Micro64 / Tier500` (`x2`) | `RIVERUSDT Long` | `IsolatedLiquidation` | `22.309h -> 22.801h (05:29:38)` | `199.18` / `9.34` | `-$4.20 / -$32.84` | `CAPTURED` \| `CAPTURED` |
| `M4_CycleV1` | `Micro64 / Tier500 / Control2000` (`x3`) | `EDENUSDT Short` | `IsolatedLiquidation` | `22.302h -> 22.940h (05:38:01)` | `190.2..198.4` / `1.97..6.89` | `-$4.20 / -$14.91 / -$26.20` | `CAPTURED` \| `CAPTURED` |
| `M1_Ref` | `Micro64` (`x1`) | `RIVERUSDT Short` | `PruneEmergency` | `23.946h -> 24.140h (06:50:00)` | `39.65` / `7.56` | `-$2.02` | `ESCAPED` \| `CAPTURED` |
| `M1_Ref` | `Tier500` (`x1`) | `ZETAUSDT Long` | `PruneEmergency` | `0.140h -> 25.461h (08:09:15)` | `13.87` / `7.04` | `-$5.46` | `ESCAPED` \| `ESCAPED` |
| `M1_Ref` & `M4_Ref` | `M / T / C` (`x6`) | `EDENUSDT Long` | `PruneEmergency` | `25.06..25.10h -> 25.746h (08:26:20)` | `68.26..88.68` / `1.70..5.08` | `-$0.98 / -$0.98 / -$7.44` c/b | `CAPTURED` \| `CAPTURED` |
| `M1_CycleV1` | `Micro64` (`x1`) | `RIVERUSDT Short` | `IsolatedLiquidation` | `23.946h -> 26.128h (08:49:17)` | `39.65` / `7.56` | `-$4.19` | `ESCAPED` \| `CAPTURED` |
| `M1_Ref` | `M / T / C` (`x3`) | `RIVERUSDT Short` | `PruneEmergency` | `25.723h -> 26.427h (09:07:12)` | `60.94` / `2.95` | `-$0.58` c/u (`-$1.74`) | `CAPTURED` \| `CAPTURED` |
| `M1_CycleV1` | `Tier500 / Control2000` (`x2`) | `RIVERUSDT Short` | `IsolatedLiquidation` | `25.723h -> 26.501h (09:11:38)` | `60.94` / `2.95` | `-$1.20` c/u (`-$2.40`) | `CAPTURED` \| `CAPTURED` |
| `M1_Ref` & `M4_Ref` | `M / T / C` (`x6`) | `EDENUSDT Short` | `PruneEmergency` | `26.915h -> 27.459h (10:09:09)` | `53.02` / `5.98` | `-$1.31` c/u (`-$7.86`) | `ESCAPED` \| `CAPTURED` |
| `M1_Ref` & `M4_Ref` | `T/C` (`M1 x2`) & `C` (`M4 x1`) | `EDENUSDT Long` | `PruneEmergency` | `28.021h -> 28.418h (11:06:40)` | `137.06` / `4.12` | `-$6.03` c/u (`-$18.09`) | `CAPTURED` \| `CAPTURED` |

</details>

### 3.3 `BreakevenDecay (@ 8h)` y Estado Actualizado `M3_Ref`

- **`BreakevenDecay (@ 8h)` (`0..29.50 h`)**: `73` ejecuciones totales (`47 <= 22.58h`, `26` nuevas `> 22.58h`):
  - **`FREE_RESCUE_TP`: `21 / 73` (`28.8%`)**, rescatando **`+$1.65` netos** (mejora fuerte vs `2/47` a `22.58h` porque las `10` patas de `STRKUSDT Short` y `5` de `NMRUSDT Long` más `3` `PENDLEUSDT Short` cerraron por TP al revertir el mercado).
  - **`PruneEmergency`: `1 / 73` (`1.4%`)** (`M1_Ref Tier500 ZETAUSDT Long` `-$5.46` @ `25.46h`) + **`IsolatedLiquidation`: `6 / 73` (`8.2%`)** (las `6` pre-24h de `EDENUSDT Long`).
  - **`STILL_OPEN` a `29.50 h`: `45 / 73` (`61.6%`)**, arrastrando **`-$266.99`** de `uPnL` acumulado (`ALGOUSDT Long`, `1000PEPEUSDT Short`, `ZETAUSDT Long`, `AVAXUSDT Short`, `ADAUSDT Short`).
- **`M3_Ref (STANDARD_12)` a `29.50 h` -> `NO-GO (CONGELAR)`**:
  - `n = 237 (231 TP)`: `Net = +$50.43` (`+$4.43` vs `22.58h`: `Micro +$1.31 / Tier +$10.00 / Ctrl +$39.12`); `Zombies = 7 (-$11.04)` (`-3` y `+$6.94`); `fill_ratio = 0.839` (`Control2000 = 0.724`); `hold(med/p95) = 132.9s / 14423s`; `mk1/5/15/60 = +3.04 / +3.51 / +2.99 / +1.03 (trim5 = +0.28)` (`Control2000 trim5_60 = -0.31 bps`).
  - `M3_Ref g_sweet(d=3)` (`122/231` bumped): `Agg_EV$(P/B/O) = (-$1.89 / +$1.01 / +$3.13)` (`Pess < 0`, `Welch t60 = -1.24`). Sigue **`NO-GO (CONGELAR)`**.

---

## 4. Primera Auditoría Empírica Post-Desbloqueo (`24.00 h -> 29.50 h`) `[EMPIRICAL_REAL]`

### 4.1 Transición `LOCKED_24H -> WATCHING` y Divergencia Real `V1 vs V2 vs V3`

1. **Transición sincrónica en `p = 1440` (`24.0003 h`)**: Los `18/18` portafolios `Cycle` (`M1/M4 x V1/V2/V3 x 3 tiers`) pasaron simultáneamente de `LOCKED_24H` (`12,951` muestras) a `WATCHING` (`2,979` muestras = `331` pulsos post-24h x `9` portafolios/familia) sin disparos previos (`0/6` en gate temprano `<24h` de `V3`, ver [`cycle_flush.rs:100-107`](../src/domain/cycle_flush.rs#L100-L107)).
2. **Divergencia real `theta_bps` en `regime_1m.jsonl`, pero `0` flushes y `0` `ARMED` reales**:
   - `V1` y `V2` permanecieron en `theta_bps = 1500` (`15.00%`) vs `1000..1500` (`10.00%->15.00%` al cierre `29.50h` = `+5h` de `+100 bps/h`), cerrando ambos en `1500` bps en `p = 1770`.
   - `V3` acumuló la rampa sub-bps `v3_ramp_step_e6(n_red)` (`40 + 15*min(n_red,10)` bps/h), cerrando en `p = 1770` con **`theta_bps = 1846 / 1775 / 1766` bps** (`M1_CycleV3 M/T/C`) y **`1773 / 1763 / 1623` bps** (`M4_CycleV3 M/T/C`).
   - Pese a ello, **ningún portafolio cumplió simultáneamente `G >= G_min` y `L/G <= theta`**: `real_flushes = 0`, `armed_tier_mins = 0`, `entry_freeze_mins = 0`, por lo que `trades.jsonl` y `events.jsonl` (no-QA) siguen **100% idénticos entre `V1 == V2 == V3`** en ambas familias (`trades_raw_eq = [('V2', True), ('V3', True)]`, `events_non_qa_eq = [('V2', True), ('V3', True)]`). *(No se requiere auditoría de conservación sobre flushes reales al haberse ejecutado `0`; la fórmula `50%/r/(50%-r)` queda verificada con `drift_e8 == 0` en `--self-test` #5.)*

### 4.2 Auditoría Viva del Deadlock `G <= 0` / `G < G_min` sin Carve-Out (`331` Minutos Post-24h)

| Brazo | Tier | `G@29h` | `G_min` (`V1/2` \| `V3`) | `Gc@29h` (`Debt$`) | `L@29h` | `r%@29h` | `rc%@29h` (`rmGc%`) | Post-24h `G<=0 \| G<Gm1 \| G<Gm3 \| r>100% \| rc>100%` | `min rc% [>=24h]` |
|---|---|---:|---|---:|---:|---:|---:|---|---:|
| `M1_Cycle` | `Micro64` | **`-$4.20`** | `$0.64 \| $0.96` | `+$11.47` (`$15.67`) | `$4.43` | **`DEAD (G<=0)`** | `38.63%` (`38.63%`) | **`331m \| 331m \| 331m \| 331m`** \| **`0m`** | `22.53%@27.87h` |
| `M1_Cycle` | `Tier500` | `+$20.07` | `$5.00 \| $7.50` | `+$68.00` (`$47.93`) | `$33.16` | `165.23%` | `48.77%` (`48.77%`) | `0m \| 30m \| 59m \| 331m` \| **`0m`** | `34.64%@27.95h` |
| `M1_Cycle` | `Control2000` | `+$228.19` | `$20.00 \| $30.00` | `+$241.46` (`$13.27`) | `$72.92` | `31.96%` | `30.20%` (`28.19%`) | `0m \| 0m \| 0m \| 0m` \| **`0m`** | `25.05%@28.73h` |
| `M4_Cycle` | `Micro64` | `+$1.81` | `$0.64 \| $0.96` | `+$10.21` (`$8.39`) | `$3.20` | `176.35%` | `31.36%` (`31.36%`) | **`29m \| 82m \| 116m \| 331m`** \| **`0m`** | `23.34%@27.80h` |
| `M4_Cycle` | `Tier500` | `+$27.84` | `$5.00 \| $7.50` | `+$55.85` (`$28.01`) | `$20.37` | `73.17%` | `36.47%` (`36.47%`) | `0m \| 0m \| 0m \| 39m` \| **`0m`** | `30.42%@27.80h` |
| `M4_Cycle` | `Control2000` | `+$120.25` | `$20.00 \| $30.00` | `+$159.55` (`$39.30`) | `$54.04` | `44.95%` | `33.88%` (`33.88%`) | `0m \| 0m \| 0m \| 0m` \| **`0m`** | `31.88%@27.93h` |

- **Diagnóstico empírico del deadlock sin Carve-Out**: Sin `Liq-Debt Carve-Out`, la liquidación `M1_Cycle Micro64 RIVERUSDT Short` (`-$4.19` @ `26.13 h`) sumada a las previas dejó a `M1_Cycle Micro64` con **`G <= 0` durante `331 / 331` minutos (`5.52 h` continuas)** tras abrir `24.00 h`, y a `M4_Cycle Micro64` con `29` min en `G <= 0` (`82` min bajo `G_min1` y `116` min bajo `G_min3`) y `331/331` min con `r > 100%`. Con **Carve-Out**, `rc` nunca superó `100%` (`0 / 331` min en los `6/6` portafolios) y `M1_Cycle Control2000` cayó hasta `rc = 25.05%` (`28.73 h`), quedándose a apenas `+18 bps` de `V3@18h` en Bloque A y **disparando en Bloque B** (ver §5.5).
- **Riesgo rojo abierto a `29.50 h` (`Table 3C`)**: `M1_CycleV1` (`22` rojas, `-$110.52` tot): `ALGOUSDT Long` (`-$39.29`), `1000PEPEUSDT Short` (`-$30.24`), `ZETAUSDT Long` (`-$17.10`), `RIVERUSDT Short` (`-$14.57`, `baby=True`, `min_dist_liq = 13.55%`), `NMRUSDT Short` (`-$4.33`), `EDENUSDT Long` (`-$4.05`); `M4_CycleV1` (`19` rojas, `-$77.62` tot): `ALGOUSDT Long` (`-$39.57`), `AVAXUSDT Short` (`-$16.73`), `ADAUSDT Short` (`-$10.67`), `ENAUSDT Long` (`-$6.13`), `EDENUSDT Long` (`-$4.05`).

---

## 5. Estabilidad OOS (`+6.92 h` extra) de las 5 Capas V4.1 (`L0 -> L4`) en los 3 Bancos Congelados

*(Nota sobre salida cruda de [`lab_integrated_v41_master.py`](../scripts/research/lab_integrated_v41_master.py#L3579): la línea informativa de `L4` en `Table 5A` imprime el literal congelado `(<24h)` aunque `obs_h = 29.50h`; preservada sin tocar por SCAR-LOCK.)*

### 5.1 Capa 1 — `g_sweet` (`d=3/4`) vs `BELL_NEG_CTRL` & `Welch t60` (`t_crit = 4.1649`) `[EMPIRICAL_REAL]` / `[BOUNDED_EV_MODEL]`

| Métrica | `22.58 h` (`p=1355`) | `29.50 h` (`p=1770`) | Delta OOS | Veredicto |
|---|---:|---:|---:|---|
| `g_sweet(d=3)` (`4` Eval `ALL`, bumped) | `+$0.59` (`P=-$23.09 / O=+$18.50`, `1,155`) | **`+$1.09`** (`P=-$22.95 / O=+$19.30`, `1,245`) | `+$0.50` (`+90` bmp) | **`CONDICIONADO A post_close_update`** (`Pess < 0`) |
| `g_sweet(d=4)` (`4` Eval `ALL`) | `+$7.90` (`P=-$16.36 / O=+$26.21`) | **`+$8.68`** (`P=-$15.94 / O=+$27.29`) | `+$0.78` | **`CONDICIONADO A post_close_update`** (`Pess < 0`) |
| `sig<25 & |s|<0.60` Base (`d=3`: `M1R/M1C/M4R/M4C`) | `+$12.18` (`d=4`: `3.31/3.60/2.32/2.95`) | **`d=3: +1.88/+2.20/+0.04/+1.21 = +$5.33`** (`d=4: +$12.88`) | `+$0.70` (`d=4`) | **`4/4` brazos positivos** (fuga `|s|>=0.60` resta `-$4.25` en `d=3`) |
| `BELL_NEG_CTRL` (`4` Eval `ALL`) | `-$33.07` (`4,693` bmp) | **`-$176.97`** (`P=-$628.29 / O=+$240.55`, `6,896` bmp) | **`-$143.90`** | **`FALSADO`** (`0.00 bp` rebote en `g_sweet`) |
| `Welch t60 [Ex-ED/RV]` (`M1R/M1C/M4R/M4C`) | `+3.26 / +4.02 / +4.13 / +3.91` | **`+3.16 / +3.87 / +3.93 / +3.46`** | `-0.10..-0.45` | Signo `+` en `4/4`, debajo de `t_crit = 4.1649` (`M_cum_ref = 321`) |

### 5.2 Capa 2 — Anti-Liquidación (`P1` vs `P2` vs `P3d`), LOSO y Signo Neto en `6 Cycle` Solos `[EMPIRICAL_REAL]`

| Cohorte | Regla | `22.58 h` (`CatAv, LiqAv, TP_Sac%, MTM_d$`) | `29.50 h` (`CatAv, LiqAv, TP_Sac%, MTM_d$`) | Delta `MTM_d$` |
|---|---|---|---|---:|
| **All 4 Eval (`12` port.)** | **`P1: sig60<=60`** | `49/56 (87.5%), 9/11, 32.9%, +$251.33` | **`68/84 (81.0%), 16/19, 46.6%, +$103.96`** | **`-$147.37`** |
| All 4 Eval (`12` port.) | `P2: M2_0m(0.30,0.50,0.40)` | `47/56 (83.9%), 9/11, 32.5%, +$255.67` | `72/84 (85.7%), 15/19, 49.0%, +$82.92` *(missed 12)* | `-$172.75` |
| All 4 Eval (`12` port.) | **`P3d: sig>60&(Pl>=.2\|P0>=.25)\|P2`** | `49/56 (87.5%), 9/11, 34.1%, +$253.12` | **`76/84 (90.5%), 17/19, 50.2%, +$102.00`** | **`-$151.12`** |
| **6 `Cycle` Solos (`M1C+M4C`)** | **`P1: sig60<=60`** | `9/11 (81.8%), 9/11, 28.6%, -$18.93` | **`16/19 (84.2%), 16/19, 44.0%, -$87.83`** | **`-$68.90`** |
| 6 `Cycle` Solos (`M1C+M4C`) | `P2: M2_0m(0.30,0.50,0.40)` | `9/11 (81.8%), 9/11, 27.1%, -$17.94` | `15/19 (78.9%), 15/19, 45.7%, -$114.19` | `-$96.25` |
| 6 `Cycle` Solos (`M1C+M4C`) | **`P3d: sig>60&(Pl>=.2\|P0>=.25)\|P2`** | `9/11 (81.8%), 9/11, 28.5%, -$12.97` | **`17/19 (89.5%), 17/19, 46.8%, -$86.64`** | **`-$73.66`** |

- **Desglose por brazo `MTM_d$` (`M1_Ref / M1_CycleV1 / M4_Ref / M4_CycleV1`) a `29.50 h`**:
  - `P1`: `+$72.2 / -$89.2 / +$119.6 / +$1.3` (`+$103.96`)
  - `P3d`: `+$66.4 / -$88.1 / +$122.3 / +$1.5` (`+$102.00`)
- **Inversión crítica OOS en `Cycle` y `LOSO`**:
  - En los `6` portafolios `Cycle` solos, **Capa 2 es fuertemente negativa (`-$87.83` `P1` / `-$86.64` `P3d`)** porque `M1_CycleV1 Control2000` (`L0 = +$164.79` / `+$156.94` snap) sufre `-$112.34` (`P1`) / `-$114.02` (`P3d`) al vetar `90–100` TPs de `RIVERUSDT Long` (`-$43.16 / -$45.06`) y `EDENUSDT` (`-$62.48 / -$63.61`).
  - **Validación LOSO (`Table 2E`)**: En `29.50 h`, **`P3d` y `LOSO_P3` quedan `FALSADO` en AMBOS folds**:
    - `Ex-EDEN -> EDEN`: `P1 = +$114.67` (`51/61`, `86.8%`) vs `P3d = +$101.29` (`57/61`, `94.1%`) | `LOSO_P3 = +$98.20` -> **`FALSADO`**.
    - `Ex-RIVER -> RIVER`: `P1 = +$8.25` (`17/22`, `57.7%`) vs `P3d = +$5.48` (`19/22`, `65.7%`) | `LOSO_P3 = +$6.66` -> **cambió de `PASS` (`22.58 h`) a `FALSADO` (`29.50 h`)**.
  - En [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py) (`full_sample = 7,631`, `CAT=84`): `P_liq(k=0.30)` vs `sigma_60s` da `CAT ROC/PR-AUC = 0.680/0.038 vs 0.693/0.020`, `T500 = 0.630/0.084 vs 0.657/0.055`, y `M2 (hyst 30m) = -$10.53` vs `M1a = +$103.96` -> **`FALSADO_VS_M1_SYMMETRIC`**.

### 5.3 Capa 3 — `ELASTIC_POST_LIQ_LOCK (Q0..Q3)` y Efecto Látigo Bidireccional `[EMPIRICAL_REAL]`

- **`Q3 == Q2` sigue colapsando idénticamente (`True` en `4/4` brazos)**:
  - `M1_Ref`: `Q3: 31/38 Cat, 764/699 blk, 153.1h, MTM = +$31.81` (vs `Q1a(6h) = -$12.26`, `Q1b(12h) = -$50.98`).
  - `M4_Ref`: `Q3: 24/27 Cat, 437/371 blk, 83.5h, MTM = +$40.95` (vs `Q1a = +$31.40`, `Q1b = +$34.51`).
  - `M1_CycleV1`: `Q3: 7/13 Cat, 378/412 blk, 90.8h, MTM = -$86.63`; `M4_CycleV1`: `3/6 Cat, 273/231 blk, 45.6h, MTM = -$12.67`.
- **Aporte marginal sobre `L1` (`Table 5A`)**: En `29.50 h`, acoplar `Q3` encima de `P1` pasa de `$0.00` (`22.58 h`) a **`-$3.58` (`Blk = (48, 61)`)** en `4` Eval (`-$0.67` en `6` `Cycle`), y encima de `P3d` a **`-$0.09` (`Blk = (7, 8)`)** (`+$0.00` en `6` `Cycle`), porque las catástrofes que escapan a `L1` (`RIVERUSDT`/`ZETAUSDT`/`EDENUSDT`) disparan bloqueos tardíos que sacrifican TPs rentables. En `L2_Stress` (`1-Liq` escapa a `L1`), destruye `-$53.83` (`P1`) / `-$37.04` (`P3d`).
- **Hallazgo descriptivo del efecto látigo bidireccional (sin ajuste)**: Del total de **`50`** catástrofes ocurridas después de `14.30 h` en los `4` brazos `Eval`, **`43 / 50` (`86.0%`)** ocurrieron en un `(arm, tier, symbol)` que **ya había sufrido una catástrofe previa**, y **`40 / 50` (`80.0%`)** en el **lado opuesto** al evento anterior (látigo bidireccional `Long <-> Short` concentrado en `EDENUSDT` y `RIVERUSDT`).

### 5.4 Capa 4 — Inmunidad de Bebés `<30m & uPnL > -250bp` (`[8.0h..28.5h]`) `[EMPIRICAL_REAL]`

- **`M1_CycleV1` (`42` cortes cada `30m`, horizonte visible `>= 60m`)**: `<30m & > -250bp` logra **`81.8%` TP (`126/154`, `+$19.71`, `9` Stub, `5` Liqs, `14` Open)** vs **`34.1%` TP (`274/804`, `84` Liqs)** en `>=30m`. Las `5` Liqs corresponden a `RIVERUSDT Long` (`22.50h` x2) y `RIVERUSDT Short` (`24.00h` x1, `26.00h` x2) cuyo `uPnL` aún era `> -250bp` antes de `30m` y liquidaron después; sin el tope `-250bp` (`NO_CAP`), suben a `10` Liqs (`78.6%` TP).
- **`M4_CycleV1`**: **`86.3%` TP (`164/190`, `+$29.34`, `10` Stub, **`0` Liqs**, `16` Open)** vs **`42.2%` TP (`268/635`, `42` Liqs)** en `>=30m`; sin `-250bp` (`NO_CAP`), entran `3` Liqs (`83.7%` TP).
- **`Fast-Crash Audit (<30m)`**: `22` emergencias en `M1_Ref` (`max_mae = 1041.5 bps`), `16` en `M4_Ref` (`1041.5 bps`), `2` en `M1_CycleV1` (`RIVERUSDT Long @ 22.801h`, `29.5m`, `1946.7 bps`), `0` en `M4_CycleV1`.

### 5.5 Ventana Viva Extendida `[18.00h .. 29.50h]` (`@18h` vs `@24h` vs `V3`) y Escalera `L0 -> L4`

- **Disparos empíricos reales en `lab_18h_v1_v2_v3_convex.py` (`[0 .. 29.50 h]`, `691` pulsos `>=18h`)**:
  - **Producción `@24h` (`V1..V3`), Bloque A `@18h`, y `V3 Early Gate (<18h)`**: **`0 / 6` disparos** en todos los portafolios.
  - **Bloque B (`NET_50_50 + Carve-Out`)**: **`5` flushes reales** (`1` pre-18h y **`4` en `[18.00h..29.50h]`**):
    - `M4_CycleV1 Micro64 V2-Cvx12 @ 16.37h`: `MTM@flush = $64.91 vs Hold@29.50h = $62.61` (`+$2.30`).
    - `M1_CycleV1 Micro64 V2-Cvx12 @ 27.77h`: `G = $11.08, L = $2.56, r = 23.07% <= 23.60%` -> `MTM = $56.86 vs Hold = $55.37` (`+$1.49`).
    - `M1_CycleV1 Micro64 V3@18h @ 27.85h`: `G = $11.15, L = $2.91, r = 26.09% <= 25.49%` (armado previo) -> `MTM = $56.57 vs Hold = $55.37` (`+$1.20`).
    - `M4_CycleV1 Micro64 V3@18h @ 27.85h`: `G = $10.13, L = $2.74, r = 27.10% <= 24.98%` -> `MTM = $62.99 vs Hold = $62.61` (`+$0.38`).
    - `M1_CycleV1 Control2000 V3@18h @ 28.77h`: `G = $235.69, L = $63.31, r = 26.86% <= 26.40%` (`Vault = $79.56`) -> **`MTM = $2,159.12 vs Hold = $2,155.27` (`+$3.85`)**.
- **Comparativa sintética `@18h` vs `@24h` vs `V3` (`[SYNTHETIC_CONTINUATION 29.50..72.00h]`, `BOOT_EMP_200`, `lab_18h`)**:
  - `@18h` sigue **`FALSADO` vs `@24h`** en ambos bloques: Bloque A (`V1 -$4.62`, `V2 -$7.35`, `V3 -$10.08`); Bloque B (`V1 -$7.99`, `V2 -$10.98`, `V3 -$15.34`, `+1.6%..+3.9%` decap).
  - **`V3@18h (Maker 50%)` sigue `FALSADO`** en las `5/5` suites (`S1 -$48.51`, `S2 -$37.39`, `S3 -$23.55`, `S4 -$56.07`, `BOOT_EMP -$21.59` en Bloque B vs `Cvx18`; incluso con `Maker=100%` pierde `-$20.07` en `BOOT_EMP`).
- **Escalera Integrada `L0 -> L4` (`Table 5A` empírica & `Table 5B` sintética en `lab_integrated_v41_master.py`)**:
  - **Empírico `0..29.50 h` (`12` portafolios `Eval`)**: `L0 = +$136.68` -> `L1(+P1 / +P3d) = +$240.64 / +$238.69` (`+$103.96 / +$102.00`) -> `L2(+Q3) = +$237.06 / +$238.59` (`-$3.58 / -$0.09`) -> `L3(+g_sweet d=3 Base) = +$238.09 / +$239.61` (`+$1.04 / +$1.01`, `Pess +$214.06 / +$215.57`).
  - **Empírico `0..29.50 h` (`6` `Cycle` solos)**: `L0 = +$226.20` -> `L1(+P1 / +P3d) = +$138.38 / +$139.56` (`-$87.83 / -$86.64`) -> `L2(+Q3) = +$137.71 / +$139.56` (`-$0.67 / +$0.00`) -> `L3(+g_sweet d=3 Base) = +$139.21 / +$141.06` (`+$1.50 / +$1.50`).
  - **Sintético `29.50..72.00 h` (`BOOT_EMP_200`, `seed=42`)**: `L0b (V2@24h GROSS, Baby=OFF) = $5,559.29` (`Decap = 37.5%`, `Limbo = 81.5 h`) -> `L1(P3d) + V2@24h = $5,505.89` (`-$53.39 vs L0b`, `Decap = 1.6%`) -> `L3(+g_sweet d=3 Base) = $5,506.42` (`+$0.53`) -> **`L4(V1@24h NET+Crv+Bby+P3d+swB) = $5,510.56` (`+$4.14 vs L3`, `Limbo = 46.7h`, `Decap = 0.0%`)** y **`L4(Cvx24 NET+Crv+Bby+P3d+swB) = $5,508.70` (`+$2.28 vs L3`, `Limbo = 68.1h`, `Decap = 0.1%`)**, mientras `L4(Cvx18)` cede a `$5,503.63` (`-$2.79 vs L3`, `Limbo = 83.8h`).

---

## 6. Evidencia Cruda de Verificación y SCAR-LOCK

### 6.1 `--self-test` y Ejecución Limpia de los 4 Scripts (`exit 0`, `0 Traceback`)

```text
$ python scripts/research/audit_v4_29h_post_unlock.py --self-test
[PASS] 1. Exact ratio_bps_ceil & g_min_e8 (V1/V2=1%, V3=1.5%)
[PASS] 2. Baby Immunity exact boundaries (<30m & uPnL > -250 bps)
[PASS] 3. Causal seal mirror filtering (trades close_ts_ns <= ls_ts AND events ts_ns <= ls_ts)
[PASS] 4. Exact L0 <-> latest_state.json E8 reconciliation (partial exit + open fees + funding + vault_locked, residual_e8 == 0)
[PASS] 5. Exact E8 CycleFlush settlement conservation (50%/r/(50%-r), drift_e8 == 0)
ALL 5 AUDIT_V4_29H_POST_UNLOCK SELF-TESTS PASSED
```

- `audit_v4_29h_post_unlock.py --snapshot-dir data_local/audit_v4_29h --reconcile-22h data_local/audit_v4_22h --seal-out <scratch>/sealed_v4_29h`: **`exit 0`**, `0 Traceback`, `residual_e8 = 0` (`22.58h` y `29.50h`).
- `test_liq_predictor_offline.py --snapshot-dir <scratch>/sealed_v4_29h`: **`exit 0`**, `0 Traceback` (`FINAL_LIQ_HAZARD_DIR_STATUS=FALSADO_VS_M1_SYMMETRIC`).
- `lab_18h_v1_v2_v3_convex.py --snapshot-dir <scratch>/sealed_v4_29h`: **`exit 0`**, `0 Traceback` (`5` flushes reales totales, `0` bajo `@24h`).
- `lab_integrated_v41_master.py --snapshot-dir <scratch>/sealed_v4_29h`: **`exit 0`**, `0 Traceback` (`Base EqMTM = +$136.68`, exacto contra `L0 = +$136.6821`).

### 6.2 Verificación `git status --short`, `git diff --stat` y Codificación UTF-8 sin BOM / LF

```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/AUDIT_V4_22H_PRE_UNLOCK.md
?? DOCS/AUDIT_V4_29H_POST_UNLOCK.md
?? DOCS/LAB_18H_V1_V2_V3_CONVEX_18H.md
?? DOCS/LAB_INTEGRATED_V41_MASTER_18H.md
?? DOCS/LAB_V2_CONVEX12_FIRST_PASS_15H.md
?? DOCS/LIQ_PREDICTOR_BENCHMARK_15H.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/

$ git diff --stat -- src Cargo.toml deploy scripts/web_observatory scripts/vortex_alfa4_telegram.py scripts/research/audit_v4_14h_v41_feasibility.py scripts/research/test_liq_predictor_offline.py scripts/research/lab_v2_convex12_first_pass.py scripts/research/lab_18h_v1_v2_v3_convex.py scripts/research/lab_integrated_v41_master.py scripts/research/audit_v4_22h_delta.py
(empty — 0 bytes modificados en producción, data_local ni en los 6 scripts congelados previos)
```
