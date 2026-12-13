# VORTEX-ALFA-4 — Laboratorio Offline Comparativo de Piso 18 h (`V1@18h`, `V2@18h`, `V3@18h`, `V2-Convex18`) vs Controles (`24h` y `12h`)

> **Estado**: Investigación Offline `0` bytes en `src/` | **Script Congelado**: [`scripts/research/lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py) (`89,719` B, Python 3.12 stdlib pura, `0` red, UTF-8 sin BOM, LF) | **Determinismo**: `SHA-256 = c518643d80b7d4dbbdbd7ee8e1390c4c7a272184b5fd289029adbd40dac0ae9b` (`53,852` B, `430` líneas, idéntico en 2 corridas) | **Aritmética**: Entera exacta `E8` (`assert drift_e8 == 0` en todas las transiciones) | **Ventana Empírica**: `2026-12-11 06:41:36 .. 2026-12-12 00:44:36 UTC` (`18.0501 h`, `pulse_seq = 1083`, `164,831,136` eventos)

---

## 1. Veredicto Ejecutivo y Separación Epistémica

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA (SCAR-LOCK)**:
> - **`[EMPIRICAL_REAL 0..18.05h]`**: Toda medición de la Sección 3 procede directamente de los baúles descargados en `data_local/audit_v4_18h/vault_v4_168h/` (`M1_CycleV1..V3` y `M4_CycleV1..V3`, `1,083` pulsos por brazo, `2,148` trades cerrados en `V1`, `0` líneas malformadas, `global_max_abs_drift_e8 = 0`, paridad `100%` en `latest_state.json`).
> - **`[SYNTHETIC_CONTINUATION 18.05..72.00h]`**: Toda proyección de la Sección 4 posterior a `pulse_seq = 1083` (`4` suites deterministas + `2` suites block-bootstrap de `200` trayectorias con `seed = 42` en sub-pasos exactos de `10 min`) es una proyección de modelo offline y **NO constituye evidencia OOS real**. La validación real OOS queda congelada para `--snapshot-dir data_local/audit_v4_72h` (Sección 6).

### 1.1 Matriz de Veredictos y Falsación Activa

| Hipótesis / Comparación Evaluada | Ámbito | Veredicto | Evidencia Exacta (`E8` / Conteos / Deltas) |
|---|---|---|---|
| **1. Actividad en ventana viva real `>= 18.00h` (`18.0001..18.0501h`)** | `[EMPIRICAL_REAL]` | **`0` DISPAROS / `0` NUEVAS LIQS** | Entre `15.67h` (`p=940`) y `18.05h` (`p=1083`) hay `+143` pulsos, `+50` trades en `M1` (`50` `TakeProfitSv`) y `+102` en `M4` (`101` `TakeProfitSv`, `1` `PruneAntiStub`), **`0` nuevas liquidaciones**. En los `4` pulsos vivos `>= 18.00h` (`p=1080..1083`), **`0/6`** portafolios disparan bajo `@18h` (`min gap = +2,942 bp` en Bloque A; `+1,560 bp` [`V1@18h`] / `+2,060 bp` [`V2/V3/Cvx18`] en `M4 Micro64` Bloque B). |
| **2. Disparo `@12h` vs `@18h` en `0..18.05h` (`V2-Convex12` vs `V1/V2/V3/Cvx18@18h`)** | `[EMPIRICAL_REAL]` | **`V2-Convex12` DISPARA `1/6` EN BLOQUE B** | `V2-Convex12` (`G_min = 2.5%`) dispara **`1/6`** en Bloque B (`M4_CycleV1 Micro64 @ 16.3668h, p=982`, `N=3`, `G=$5.69`, `L=$0.59`, `r=10.38% <= th=10.82%`), amortiza toda la deuda `$4.19` de `EDENUSDT`, envía `$0.46` a vault y deja `MTM@flush = $64.91` vs `Hold@18.05h = $63.99` (`+$0.92`). En Bloque A (`GROSS_50_HWM`) dispara `0/6`. |
| **3. Compuerta temprana `<18h` de `V3` (`G >= 10% W_op && L/G <= 8%`)** | `[EMPIRICAL_REAL]` | **`0/6` DISPAROS / GUARDA 2 VALIDADA** | Ningún portafolio alcanza `G_raw >= 10% W_op` (`max = 8.05%` en `M4 Micro64`). Con `Carve-Out`, `M1 Micro64` llega a `G_carve/W_op = 11.67%`, pero **con `liq_debt > 0` (`$4.19` de `RIVERUSDT`), quedando bloqueado por Guarda 2** (y además `rc >= 63.84% >> 8%`). |
| **4. Inmunidad de bebés `< 30 min` extendida a `17.00h`** | `[EMPIRICAL_REAL]` | **`CONFIRMADO`** | En `19` cortes de `30 min` `[8.0h..17.0h]` (`>= 63 min` de horizonte visible): `<30 min` logra **`78.9%` TP** (`75/95`, `+$10.35`, `0` liqs) en `M1` y **`90.1%` TP** (`100/111`, `+$19.96`, `0` liqs) en `M4`, frente a `19.6%` (`67/341`) y `42.2%` (`97/230`, `39` liqs, `-$395.21`) en `>=30 min`. |
| **5. Piso `18h` vs `24h` (`V1@18h`, `V2@18h`, `V3@18h`, `V2-Convex18` vs `@24h`)** | `[SYNTHETIC_CONTINUATION]` | **`FALSADO EN E_MTM$ & LIMBO (EXCEPTO S3)`** | En `BOOT_EMP_200`, `18h` pierde `E_MTM$` y aumenta limbo y descapitalización frente a `24h` en **todas** las familias: Bloque A (`-$3.61..-5.55`, `+16.5h..+21.4h` limbo, `+0.3%..+0.6%` decap), Bloque B (`-$3.33..-7.90`, `+12.0h..+18.7h` limbo, `+0.8%..+1.5%` decap). También pierde en `S1`, `S2`, `S4` y `BOOT_NOLIQ_200`. **Solo** supera ligeramente en `S3_ONE_LIQ_PER_DAY` (`+$1.77..+$4.61` en Blk B; `+$3.71..+$14.68` en Blk A) al rotar `-0.8h..-3.9h` antes. |
| **6. Piso `18h` vs `12h` (`V2-Convex18` vs `V2-Convex12`)** | `[SYNTHETIC_CONTINUATION]` | **`18h` SUPERA A `12h`** | `V2-Convex18` vence a `V2-Convex12` en `E_MTM$`, limbo y supervivencia: Bloque B `S1 +$17.20`, `S3 +$73.18` (`Decap 33.3% vs 83.3%`), `S4 +$45.03` (`Decap 0.0% vs 50.0%`), `BOOT_EMP_200 +$9.42` (`-17.5h` limbo, `-1.7%` decap). Solo cede `-$2.11` (`-$4.29` Blk A) en `S2`. |
| **7. `V3@18h` vs `V2-Convex18` y `V2@18h` (Navaja de Ockham + costos reales)** | `[SYNTHETIC_CONTINUATION]` | **`V3@18h FALSADO`** | Tras `entry_freeze` (`80%` TP perdido en `ARMED`) y `maker_fill_frac = 0.5` (e **incluso con `1.0`**), `V3@18h` pierde en `E_MTM$` contra **ambos** (`V2-Convex18` y `V2@18h`) en **las 5 suites y en ambos bloques**: Bloque B (`Mkr=50%`) `-$32.50` (`S1`), `-$40.96` (`S2`, `+17.8h` limbo), `-$3.28` (`S3`), `-$49.86` (`S4`), `-$11.50` (`BOOT_EMP_200`, `+37.0h` limbo, `+1.5%` decap). |
| **8. Bloque B (`NET_50_50 + Carve-Out`) vs Bloque A (`GROSS_50_HWM`)** | `[SYNTHETIC_CONTINUATION]` | **`CONFIRMADO PARA CONGESTIÓN & LIQ`** | En `S3_ONE_LIQ_PER_DAY`, Bloque B sube `E_MTM$` en todas las variantes `@18h/@24h` (`$5,697.92` vs `$5,681.39` en `Cvx18`), baja `Decap%` de `50%–83.3%` a `33.3%` (`16.7%` `V3`), y `Days<W0` de `0.20–0.74` a `0.03`. En `S2`, recorta limbo a menos de la mitad (`69.5h -> 30.3h` en `Cvx18`). |

---

## 2. Paridad Rust `V3` (`file:line`), Guardas `Carve-Out` y Tabla Hora a Hora

### 2.1 Mapeo Exacto `file:line` de `V3` desde `src/`

Toda constante, desigualdad exacta sin punto flotante y transición de la máquina de estados `CycleFlushV3Fsm` en [`scripts/research/lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py) replica línea por línea la implementación productiva de Rust:

| Componente / Constante `V3` | Valor Productivo | Origen Exacto en Rust (`file:line`) |
|---|---|---|
| Escala temporal (`NS_PER_SEC`, `NS_PER_MIN`, `NS_PER_HOUR`) | `1e9`, `60s`, `3600s` | [`src/domain/cycle_flush_types.rs#L5-L7`](../src/domain/cycle_flush_types.rs#L5-L7) |
| Techo universal `THETA_CAP_BPS` y arranque `V3` (`THETA_V3_START_BPS`, `THETA_V3_EARLY_BPS`) | `3_500`, `1_000`, `800` bps | [`src/domain/cycle_flush_types.rs#L9-L13`](../src/domain/cycle_flush_types.rs#L9-L13) |
| Acumulador sub-bps exacto `THETA_V3_UNIT_PER_BPS` (divisible por `60` y `10_000`) | `600_000` (`6e9` denom) | [`src/domain/cycle_flush_types.rs#L14-L15`](../src/domain/cycle_flush_types.rs#L14-L15) |
| Libro limpio `V3_CLEAN_BOOK_BPS`, rebote `V3_REBOUND_BPS`, mejora `V3_IMPROVE_BPS`, buffer desarme `V3_DISARM_BUFFER_BPS` | `300`, `150`, `10`, `500` bps | [`src/domain/cycle_flush_types.rs#L16-L19`](../src/domain/cycle_flush_types.rs#L16-L19) |
| Timeouts `V3_ARMED_TIMEOUT_NS` (`30 min`) y `V3_MAKER_WINDOW_NS` (`30 s`) | `30 * 60s`, `30s` | [`src/domain/cycle_flush_types.rs#L20-L21`](../src/domain/cycle_flush_types.rs#L20-L21) |
| Piso `G_min` (`V1/V2 = 100 bps`, `V3 = 150 bps`, `V3_early = 1_000 bps`) | `1.0%`, `1.5%`, `10.0%` `W_op` | [`src/domain/cycle_flush_types.rs#L149-L168`](../src/domain/cycle_flush_types.rs#L149-L168) |
| Ratio techo `ratio_bps_ceil` y comparaciones exactas `ratio_within_theta_bps` / `ratio_within_theta_e6` | `ceil(L*10_000/G)`, `L*6e9 <= G*theta_e6` | [`src/domain/cycle_flush_types.rs#L172-L280`](../src/domain/cycle_flush_types.rs#L172-L280) |
| Peso por `N_red` (`v3_ramp_step_e6`) | `(40 + 15 * min(N_red, 10)) * 10_000` e6/min | [`src/domain/cycle_flush_types.rs#L243-L246`](../src/domain/cycle_flush_types.rs#L243-L246) |
| Reparto HWM `compute_cycle_settlement` (`GROSS_50_HWM`) | `min(G/2, op-W0, max(0, G-cost))` | [`src/domain/cycle_flush_types.rs#L284-L307`](../src/domain/cycle_flush_types.rs#L284-L307) |
| FSM `CycleFlushState` (`evaluate`, `advance_v3_ramp`, `accumulate_limbo`, `arm_v3`, `eval_v3_armed`, `complete_cycle`) | `LOCKED -> WATCHING -> ARMED -> EXECUTING_MAKER` | [`src/domain/cycle_flush.rs#L5-L334`](../src/domain/cycle_flush.rs#L5-L334) |
| Cancelación inmediata de entradas al entrar a `ARMED` y ventana `30s` Maker -> Taker fallback | `cancel_all_entries`, `step_executing` | [`src/application/ablation_cycle_flush.rs#L34-L198`](../src/application/ablation_cycle_flush.rs#L34-L198) |
| Bloqueo de nuevas entradas en señales durante `entry_freeze` | `is_entry_frozen()` en `try_entry_signal` | [`src/application/ablation_policy.rs#L305-L316`](../src/application/ablation_policy.rs#L305-L316) |
| Diferencial de comisión VIP-0 (`Taker 5.50 bps - Maker 2.00 bps`) y tamaño de clip (`21/64` a `5x`) | `3.50 bps` (`350 ppm`), `CLIP = 21/64` | [`src/domain/fees.rs#L24-L31`](../src/domain/fees.rs#L24-L31), [`src/domain/signals/ablation_types.rs#L28-L30`](../src/domain/signals/ablation_types.rs#L28-L30) |

### 2.2 Guardas de Borde de `V3` bajo `Carve-Out` (Bloque B) y Calibración de Costos

1. **Guarda 1 (`on_liquidation_while_armed`)**: Si ocurre `IsolatedLiquidation` mientras `V3` está en `ARMED`:
   - Si `N_red_post == 0`, `L_post <= 0`, `G_post <= 0`, `G_post < G_min`, o `r_post > theta_active + 500 bps`: desarma limpiamente a `WATCHING`/`LOCKED` liberando `entry_freeze`.
   - De lo contrario, recalcula de inmediato `r_min_bps <- r_post_liq`, `r_stall_ref_bps <- r_post_liq`, `last_r_min_ts_ns <- ts_ns`, impidiendo un falso disparo de rebote `+150 bps` si otra posición roja cae o el costo `L(t)` se reduce bruscamente tras la liquidación mientras `G_carve` permanece intacto.
2. **Guarda 2 (`guard2_debt_zero`)**: Exige `liq_debt_e8 == 0` para habilitar la compuerta temprana `< T_lock` (`G >= 10% W_op && L/G <= 8%`). Si estando `early_armed` ocurriese una liquidación que genere `liq_debt_e8 > 0`, desarma limpiamente a `LOCKED`.
3. **Sensibilidad Maker y Costo de `entry_freeze`**:
   - Ahorro Maker por ejecución: `maker_rebate_e8 = min(L_eff, (red_notional_e8 * 350 * maker_fill_frac_bps) / (1e6 * 10_000))` evaluado en `maker_fill_frac in {0.0, 0.5, 1.0}`, con `red_notional_e8` calibrado desde el fill medio empírico real en `latest_state.json`.
   - Costo de oportunidad `entry_freeze`: dado que la duración mediana empírica de los `TakeProfitSv` es `0.6–1.3 min` (`21.2–24.8` TPs/h en `M1`, `15.8–17.6` TPs/h en `M4`), durante cada sub-paso de `10 min` en `ARMED` (`entry_freeze == True`), el `80%` (`8_000 bps`) del flujo positivo `dg_sub` se contabiliza como TP perdido (`forgone_tp_e8`), conservando `20%` por posiciones abiertas previas.

### 2.3 Tabla Analítica Hora a Hora (`theta_bps / 100`, Enteros Exactos)

Cap-hits exactos de `V3` a `N_red` constante: `N=3` necesita `1,765 min` (`29h 25m` -> `47h 25m` en `V3@18h`, `53h 25m` en `V3@24h`), `N=6` necesita `1,154 min` (`19h 14m` -> `37h 14m` / `43h 14m`), `N=9` necesita `858 min` (`14h 18m` -> `32h 18m` / `38h 18m`).

| Hora | `V1@18h` | `V1@24h` | `V2@18h` | `V2@24h` | `V3@18h (N=3/6/9)` | `V3@24h (N=3/6/9)` | `Cvx18 (N=3/6/9 \| Vlv40@54h)` | `Cvx12 (N=3/6/9 \| Vlv40@48h)` |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `12h` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `10.00% / 10.00% / 10.00% \| 10.00%` |
| `18h` | `15.00%` | `LOCKED` | `10.00%` | `LOCKED` | `10.00% / 10.00% / 10.00%` | `LOCKED` | `10.00% / 10.00% / 10.00% \| 10.00%` | `11.56% / 13.90% / 16.25% \| 13.90%` |
| `24h` | `15.00%` | `15.00%` | `16.00%` | `10.00%` | `15.10% / 17.80% / 20.50%` | `10.00% / 10.00% / 10.00%` | `11.56% / 13.90% / 16.25% \| 13.90%` | `16.25% / 19.37% / 22.50% \| 19.37%` |
| `30h` | `15.00%` | `15.00%` | `22.00%` | `16.00%` | `20.20% / 25.60% / 31.00%` | `15.10% / 17.80% / 20.50%` | `16.25% / 19.37% / 22.50% \| 19.37%` | `24.06% / 26.40% / 28.75% \| 26.40%` |
| `36h` | `21.00%` | `15.00%` | `28.00%` | `22.00%` | `25.30% / 33.40% / 35.00%` | `20.20% / 25.60% / 31.00%` | `24.06% / 26.40% / 28.75% \| 26.40%` | `35.00% / 35.00% / 35.00% \| 35.00%` |
| `42h` | `27.00%` | `21.00%` | `34.00%` | `28.00%` | `30.40% / 35.00% / 35.00%` | `25.30% / 33.40% / 35.00%` | `35.00% / 35.00% / 35.00% \| 35.00%` | `35.00% / 35.00% / 35.00% \| 35.00%` |
| `43h` | `28.00%` | `22.00%` | `35.00%` | `29.00%` | `31.25% / 35.00% / 35.00%` | `26.15% / 34.70% / 35.00%` | `35.00% / 35.00% / 35.00% \| 35.00%` | `35.00% / 35.00% / 35.00% \| 35.00%` |
| `48h` | `33.00%` | `27.00%` | `35.00%` | `34.00%` | `35.00% / 35.00% / 35.00%` | `30.40% / 35.00% / 35.00%` | `35.00% / 35.00% / 35.00% \| 35.00%` | `35.00% / 35.00% / 35.00% \|` **`40.00%`** |
| `50h` | `35.00%` | `29.00%` | `35.00%` | `35.00%` | `35.00% / 35.00% / 35.00%` | `32.10% / 35.00% / 35.00%` | `35.00% / 35.00% / 35.00% \| 35.00%` | `35.00% / 35.00% / 35.00% \| 40.00%` |
| `54h` | `35.00%` | `33.00%` | `35.00%` | `35.00%` | `35.00% / 35.00% / 35.00%` | `35.00% / 35.00% / 35.00%` | `35.00% / 35.00% / 35.00% \|` **`40.00%`** | `35.00% / 35.00% / 35.00% \| 40.00%` |
| `56h` | `35.00%` | `35.00%` | `35.00%` | `35.00%` | `35.00% / 35.00% / 35.00%` | `35.00% / 35.00% / 35.00%` | `35.00% / 35.00% / 35.00% \| 40.00%` | `35.00% / 35.00% / 35.00% \| 40.00%` |

---

## 3. Resultados `[EMPIRICAL_REAL 0..18.05h]`

### 3.1 Integridad, Equivalencia `V1==V2==V3` y Evolución desde el Corte `15.67h`

- **Integridad verificada al 100%**: `bad_lines = 0` en los 6 brazos (`M1_CycleV1..V3`, `M4_CycleV1..V3`), `max_trade_drift_e8 = 0`, `global_max_abs_drift_e8 = 0`, `max |(wallet_e8 - w_op_e8) - cycle_realized_net_e8| = 0` en los `1,083 × 6 = 6,498` estados, y `sum(-upnl_e8) == red_close_cost_e8` exacto contra `latest_state.json`.
- **Equivalencia `V1 == V2 == V3` en `LOCKED_24H`**: `reg_mism = 0` y `tr_mism = 0` para `M1` y `M4`.
- **Delta `15.67h (p=940) -> 18.05h (p=1083)`**:
  - `M1_CycleV1`: `+143` pulsos, `+50` trades (`50` `TakeProfitSv`), **`0` nuevas liquidaciones** (`3` totales: `RIVERUSDT Short @ 7.983h`, `-$4.19 / -$9.98 / -$9.98`).
  - `M4_CycleV1`: `+143` pulsos, `+102` trades (`101` `TakeProfitSv`, `1` `PruneAntiStub`), **`0` nuevas liquidaciones** (`3` totales: `EDENUSDT Long @ 14.310h`, `-$4.19 / -$13.10 / -$13.10`).

| Brazo | Tier | `15.67h G` / `r%` | `18.00h G` / `G_c` | `18.00h L_red` (`N`) | `18.00h r%` / `rc%` | `End (18.05h) G` / `G_c` | `End L_red` | `End r%` / `rc%` | `G/W` / `G_c/W` | `min rc% [12..end]` | `min rc% [18..end]` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_CycleV1` | `Micro64` | `+$3.16` / `197.85%` | `+$3.28` / `+$7.47` | `$5.80` (`8`) | `177.00%` / `77.71%` | `+$3.28` / `+$7.47` | `$5.73` | `174.71%` / `76.71%` | `5.12%` / `11.66%` | `63.84%@12.02h` | `76.71%@18.05h` |
| `M1_CycleV1` | `Tier500` | `+$32.75` / `92.06%` | `+$32.83` / `+$42.82` | `$28.55` (`8`) | `86.96%` / `66.68%` | `+$32.83` / `+$42.82` | `$28.72` | `87.49%` / `67.09%` | `6.56%` / `8.56%` | `64.69%@15.68h` | `66.68%@18.00h` |
| `M1_CycleV1` | `Control2000` | `+$137.42` / `32.32%` | `+$141.98` / `+$151.97` | `$67.60` (`9`) | `47.62%` / `44.49%` | `+$141.98` / `+$151.97` | `$71.82` | `50.59%` / `47.27%` | `7.09%` / `7.59%` | `28.27%@15.68h` | `44.49%@18.00h` |
| `M4_CycleV1` | `Micro64` | `+$1.27` / `87.51%` | `+$1.91` / `+$6.10` | `$1.87` (`8`) | `97.69%` / `30.60%` | `+$1.91` / `+$6.10` | `$1.92` | `100.44%` / `31.47%` | `2.98%` / `9.52%` | `10.03%@16.38h` | `30.60%@18.00h` |
| `M4_CycleV1` | `Tier500` | `+$19.32` / `40.67%` | `+$22.08` / `+$35.19` | `$13.56` (`8`) | `61.41%` / `38.54%` | `+$22.08` / `+$35.19` | `$13.99` | `63.36%` / `39.76%` | `4.41%` / `7.03%` | `12.55%@16.38h` | `38.54%@18.00h` |
| `M4_CycleV1` | `Control2000` | `+$88.41` / `27.14%` | `+$95.19` / `+$108.30` | `$42.28` (`7`) | `44.42%` / `39.05%` | `+$95.19` / `+$108.30` | `$43.82` | `46.03%` / `40.46%` | `4.75%` / `5.41%` | `12.35%@16.38h` | `39.05%@18.00h` |

### 3.2 Auditoría Ventana Viva `>= 18.00h`, Disparos Reales `@18h` vs `@12h` y Compuerta Temprana `V3`

En los `4` pulsos vivos `>= 18.00h` (`p=1080..1083`, `18.0001h..18.0501h`), ninguna estrategia `@18h` (`V1@18h`, `V2@18h`, `V3@18h`, `V2-Convex18`) ni `V2-Convex12` dispara. Abarcando toda la ventana `0..18.05h`, únicamente `V2-Convex12` en **Bloque B** (`M4_CycleV1 Micro64`) cruza su umbral real:

| Brazo / Tier | Blk | `V1@18h` (Gap) | `V2@18h` (Gap) | `V3@18h` (Gap) | `V2-Cvx18` (Gap) | `V2-Cvx12` `[0..18.05h]` | `V2-Cvx12` `[>=18.00h]` |
|---|---|---:|---:|---:|---:|---:|---:|
| `M1 Micro64` | `A / B` | `+15971 / +6171bp` | `+16471 / +6671bp` | `+16466 / +6666bp` | `+16466 / +6666bp` | `+14330 / +5383bp` | `+15841 / +6041bp` |
| `M1 Tier500` | `A / B` | `+7196 / +5168bp` | `+7696 / +5668bp` | `+7696 / +5668bp` | `+7696 / +5668bp` | `+7058 / +5043bp` | `+7071 / +5043bp` |
| `M1 Control2000` | `A / B` | `+3262 / +2949bp` | `+3762 / +3449bp` | `+3762 / +3449bp` | `+3762 / +3449bp` | `+1812 / +1607bp` | `+3137 / +2824bp` |
| `M4 Micro64` | `A / B` | `+8269 / +1560bp` | `+8769 / +2060bp` | `+8769 / +2060bp` | `+8769 / +2060bp` | `+5140bp` / **`HIT@16.37h`** | `+8144 / +1435bp` |
| `M4 Tier500` | `A / B` | `+4641 / +2354bp` | `+5141 / +2854bp` | `+5141 / +2854bp` | `+5141 / +2854bp` | `+987 / +172bp` | `+4516 / +2229bp` |
| `M4 Control2000` | `A / B` | `+2942 / +2405bp` | `+3442 / +2905bp` | `+3442 / +2905bp` | `+3442 / +2905bp` | `+332 / +152bp` | `+3052 / +2515bp` |

- **Detalle exacto del único disparo empírico (`[REAL_HIT]`)**: `M4_CycleV1 Micro64` Bloque B (`NET_50_50 + Carve-Out`) con `V2-Convex12` en `p=982` (`t = 16.3668h`, `23:03:36 UTC`): `N=3`, `G_carve = $5.69`, `L_red = $0.59`, `r = 10.38% <= theta = 10.82%` -> liquida deuda `$4.19` (`DebtRem = $0.00`), bloquea `$0.46` en `VaultLocked`, deja `OpAfter = $64.46` -> **`MTM@flush = $64.91` vs `Hold@18.05h = $63.99` (`+$0.92`)**, `drift_e8 = 0`.
- **Compuerta temprana `V3` (`< 18h`, `G >= 10% W_op && L/G <= 8%`)**: `0 / 6` disparos en Bloque A y `0 / 6` en Bloque B (`Pulses G>=10% (A/B) = 0 / 0` en los `6` portafolios); aunque `M1 Micro64` alcanza `max G_carve/W_op = 11.67%`, ocurre con `liq_debt_e8 > 0` (`$4.19`) donde **Guarda 2** impide activar la compuerta temprana.

### 3.3 Inmunidad de Bebés `< 30 min` Extendida hasta `17.00h` (`>= 63 min` de Horizonte)

| Brazo | Ventana / Corte | `<30m (n / TP / Stb / Liq / Op)` | `<30m TP%` | `<30m TP Net$` | `>=30m (n / TP / Stb / Liq / Op)` | `>=30m TP%` | `>=30m TP Net$ / LiqNet$` |
|---|---|---|---:|---:|---|---:|---|
| `M1_CycleV1` | `17.00h` (corte fijo) | `1 / 0 / 0 / 0 / 1` | `0.0%` | `+$0.00` | `19 / 2 / 0 / 0 / 17` | `10.5%` | `+$0.14 / —` |
| `M1_CycleV1` | `19` cortes `[8.0..17.0h]` | `95 / 75 / 5 / 0 / 15` | **`78.9%`** | `+$10.35` | `341 / 67 / 9 / 0 / 265` | `19.6%` | `+$10.57 / -$0.31` |
| `M4_CycleV1` | `16.37h` (hit `Cvx12`) | `6 / 3 / 1 / 0 / 2` | `50.0%` | `+$0.01` | `6 / 0 / 0 / 0 / 6` | `0.0%` | `+$0.00 / —` |
| `M4_CycleV1` | `17.00h` (corte fijo) | `6 / 6 / 0 / 0 / 0` | **`100.0%`** | `+$0.80` | `8 / 0 / 0 / 0 / 8` | `0.0%` | `+$0.00 / —` |
| `M4_CycleV1` | `19` cortes `[8.0..17.0h]` | `111 / 100 / 3 / 0 / 8` | **`90.1%`** | `+$19.96` | `230 / 97 / 3 / 39 / 91` | `42.2%` | `+$19.83 / -$395.21` |

---

## 4. Resultados `[SYNTHETIC_CONTINUATION 18.05..72.00h]`

> [!WARNING]
> Todos los valores de esta sección son proyecciones sintéticas (`18.05h -> 72.00h`, sub-pasos de `10 min`, `seed = 42`, suma de los `6` portafolios, `drift_e8 == 0` verificado en todas las trayectorias) y **NO constituyen evidencia OOS real**.

### 4.1 Bloque A: Aislamiento Puro de Curva y Piso (`GROSS_50_HWM`, sin Carve-Out, Guardas V3 OFF)

| Suite | Estrategia | `Cyc` | `t1st` | `LmbH` | `avgR%` | `Vault$` | `OpWal$` | `E_MTM$` | `Days<W0` | `Decap%` | `V3(Arm/Dis/FrzM)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S1_STEADY_REVERT` | `V1@18h` / `V1@24h [ctrl]` | `16.0 / 12.0` | `35.1 / 38.2h` | `0.0 / 0.0` | `14.92 / 13.82%` | `$628.11 / $568.95` | `$5,665.86 / $5,757.16` | `$6,278.48` / **`$6,293.03`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S1_STEADY_REVERT` | `V2@18h` / `V2@24h [ctrl]` | `15.0 / 12.0` | `31.9 / 34.7h` | `0.0 / 0.0` | `16.18 / 15.38%` | `$630.92 / $543.36` | `$5,649.66 / $5,772.70` | `$6,266.67 / $6,277.41` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S1_STEADY_REVERT` | `V3@18h` / `V3@24h (M50%)` | `12.0 / 12.0` | `32.8 / 35.5h` | `0.0 / 0.0` | `18.41 / 16.29%` | `$479.26 / $546.00` | `$5,817.06 / $5,754.07` | `$6,247.18 / $6,262.58` | `0.00 / 0.00` | `0.0 / 0.0%` | `12/0/190` / `12/0/130` |
| `S1_STEADY_REVERT` | `V2-Cvx18` / `V2-Cvx12 [ctrl]` | `12.0 / 17.0` | `34.1 / 30.9h` | `0.0 / 0.0` | `15.74 / 16.41%` | `$519.43 / $629.75` | `$5,801.94 / $5,645.31` | `$6,278.09 / $6,258.79` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S2_CONGESTED_LIMBO` | `V1@18h` / `V1@24h [ctrl]` | `5.0 / 5.0` | `52.7 / 55.5h` | `40.5 / 23.3` | `33.27 / 32.56%` | `$375.85 / $402.85` | `$5,598.44 / $5,561.32` | `$5,857.85` / **`$5,864.35`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S2_CONGESTED_LIMBO` | `V2@18h` / `V2@24h [ctrl]` | `5.0 / 5.0` | `49.9 / 52.3h` | `65.5 / 43.5` | `34.03 / 33.38%` | `$343.37 / $371.95` | `$5,643.59 / $5,603.80` | `$5,851.45 / $5,856.95` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S2_CONGESTED_LIMBO` | `V3@18h` / `V3@24h (M50%)` | `7.0 / 5.0` | `47.7 / 49.1h` | `108.2 / 79.4` | `37.13 / 38.26%` | `$480.26 / $329.30` | `$5,380.04 / $5,635.08` | `$5,814.36 / $5,821.68` | `0.00 / 0.00` | `0.0 / 0.0%` | `7/0/70` / `5/0/60` |
| `S2_CONGESTED_LIMBO` | `V2-Cvx18` (+`Vlv54`) / `Cvx12` (+`Vlv48`) | `5.0 (6.0) / 7.0 (8.0)` | `49.5 (51.0) / 47.9 (48.1)h` | `69.5 (55.8) / 95.7 (73.2)` | `34.14 (36.30) / 33.24 (35.20)%` | `$337.95 / $490.68` | `$5,651.20 / $5,403.76` | `$5,850.57 ($5,847.44) / $5,854.86 ($5,850.89)` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S3_ONE_LIQ_PER_DAY` | `V1@18h` / `V1@24h [ctrl]` | `9.0 / 7.0` | `36.5 / 39.7h` | `0.0 / 0.0` | `18.75 / 15.59%` | `$171.92 / $169.80` | `$5,581.45 / $5,589.73` | `$5,675.92 / $5,672.21` | `0.49 / 0.74` | `83.3 / 66.7%` | `—` |
| `S3_ONE_LIQ_PER_DAY` | `V2@18h` / `V2@24h [ctrl]` | `11.0 / 9.0` | `32.8 / 36.7h` | `0.0 / 0.0` | `19.41 / 20.43%` | `$186.10 / $205.53` | `$5,555.27 / $5,528.06` | `$5,681.20 / $5,666.52` | `0.21 / 0.41` | `50.0 / 66.7%` | `—` |
| `S3_ONE_LIQ_PER_DAY` | `V3@18h` / `V3@24h (M50%)` | `12.0 / 11.0` | `31.7 / 34.7h` | `5.1 / 0.2` | `19.93 / 22.59%` | `$164.11 / $226.74` | `$5,574.06 / $5,479.53` | `$5,671.01 / $5,662.86` | `0.20 / 0.35` | `50.0 / 66.7%` | `10/0/160` / `11/0/160` |
| `S3_ONE_LIQ_PER_DAY` | `V2-Cvx18` / `V2-Cvx12 [ctrl]` | `11.0 / 13.0` | `33.5 / 32.2h` | `0.2 / 6.2` | `20.07 / 21.01%` | `$209.04 / $243.93` | `$5,523.93 / $5,464.21` | **`$5,681.39`** / `$5,647.00` | `0.24 / 0.40` | `50.0 / 66.7%` | `—` |
| `S4_STRESS_REVERT_TRAP` | `V1@18h` / `V1@24h [ctrl]` | `12.0 / 12.0` | `33.3 / 34.0h` | `0.0 / 0.0` | `15.88 / 14.31%` | `$372.95 / $380.92` | `$5,643.81 / $5,650.29` | `$6,009.97` / **`$6,024.56`** | `0.03 / 0.02` | `16.7 / 16.7%` | `—` |
| `S4_STRESS_REVERT_TRAP` | `V2@18h` / `V2@24h [ctrl]` | `12.0 / 12.0` | `31.8 / 33.0h` | `0.0 / 0.0` | `20.51 / 15.61%` | `$349.06 / $377.36` | `$5,632.22 / $5,636.07` | `$5,974.08 / $6,006.73` | `0.04 / 0.05` | `16.7 / 16.7%` | `—` |
| `S4_STRESS_REVERT_TRAP` | `V3@18h` / `V3@24h (M50%)` | `13.0 / 12.0` | `31.7 / 33.5h` | `0.0 / 0.0` | `20.40 / 15.06%` | `$345.79 / $379.31` | `$5,611.30 / $5,621.76` | `$5,950.04 / $5,994.57` | `0.09 / 0.06` | `16.7 / 16.7%` | `12/0/240` / `12/0/300` |
| `S4_STRESS_REVERT_TRAP` | `V2-Cvx18` / `V2-Cvx12 [ctrl]` | `12.0 / 17.0` | `32.7 / 31.3h` | `0.0 / 0.0` | `16.12 / 15.61%` | `$372.00 / $439.71` | `$5,635.68 / $5,535.79` | `$6,000.89 / $5,968.94` | `0.03 / 0.62` | `16.7 / 33.3%` | `—` |
| `BOOT_EMP_200` | `V1@18h` / `V1@24h [ctrl]` | `3.6 / 2.8` | `33.2 / 38.6h` | `76.2 / 59.8` | `14.49 / 14.62%` | `$200.62 / $183.56` | `$6,037.85 / $6,062.76` | `$5,630.38` / **`$5,633.98`** | `0.65 / 0.62` | `16.9 / 16.5%` | `—` |
| `BOOT_EMP_200` | `V2@18h` / `V2@24h [ctrl]` | `3.8 / 3.0` | `32.6 / 38.1h` | `103.9 / 84.6` | `15.77 / 15.98%` | `$211.46 / $194.66` | `$6,017.70 / $6,043.20` | `$5,627.37 / $5,631.56` | `0.66 / 0.63` | `17.2 / 16.8%` | `—` |
| `BOOT_EMP_200` | `V3@18h` / `V3@24h (M50%)` | `3.9 / 3.1` | `31.4 / 37.1h` | `152.4 / 131.1` | `18.12 / 18.38%` | `$217.99 / $209.20` | `$5,995.84 / $6,011.33` | `$5,618.72 / $5,624.27` | `0.66 / 0.62` | `17.6 / 17.0%` | `4.0/0.6/73` / `3.0/0.4/57` |
| `BOOT_EMP_200` | `V2-Cvx18` (+`Vlv54`) / `Cvx12` (+`Vlv48`) | `3.6 (3.8) / 4.3 (4.5)` | `33.1 (34.3) / 31.2 (32.2)h` | `111.0 (109.6) / 135.6 (133.1)` | `16.29 (17.41) / 17.81 (18.96)%` | `$210.93 / $222.11` | `$6,018.97 / $5,998.07` | `$5,627.73 ($5,626.12) / $5,620.80 ($5,618.39)` | `0.65 / 0.67` | `17.1 / 18.0%` | `—` |
| `BOOT_NOLIQ_200` | `V1@18h` / `V1@24h [ctrl]` | `2.7 / 2.0` | `33.3 / 38.6h` | `87.5 / 68.6` | `16.56 / 17.43%` | `$204.70 / $193.51` | `$6,210.13 / $6,227.49` | `$5,698.62` / **`$5,702.99`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `BOOT_NOLIQ_200` | `V2@18h` / `V2@24h [ctrl]` | `2.9 / 2.2` | `32.3 / 37.9h` | `115.8 / 96.6` | `18.18 / 18.74%` | `$218.15 / $202.30` | `$6,185.56 / $6,211.32` | `$5,695.78 / $5,700.19` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `BOOT_NOLIQ_200` | `V3@18h` / `V3@24h (M50%)` | `3.2 / 2.4` | `31.4 / 36.7h` | `167.7 / 146.3` | `20.54 / 21.22%` | `$237.13 / $218.48` | `$6,143.39 / $6,176.16` | `$5,686.97 / $5,693.67` | `0.00 / 0.00` | `0.0 / 0.0%` | `3.2/0.3/62` / `2.5/0.3/50` |
| `BOOT_NOLIQ_200` | `V2-Cvx18` (+`Vlv54`) / `Cvx12` (+`Vlv48`) | `2.9 (3.0) / 3.7 (3.8)` | `32.2 (33.6) / 30.5 (31.6)h` | `120.6 (118.8) / 144.3 (142.3)` | `18.23 (19.29) / 19.44 (20.24)%` | `$218.49 / $245.85` | `$6,184.79 / $6,139.79` | `$5,696.00 ($5,694.44) / $5,689.69 ($5,687.64)` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |

### 4.2 Bloque B: Arquitectura Candidata V4.1 (`NET_50_50 + Carve-Out` + Guardas 1 y 2 en `V3`)

| Suite | Estrategia | `Cyc` | `t1st` | `LmbH` | `avgR%` | `Vault$` | `OpWal$` | `E_MTM$` | `Days<W0` | `Decap%` | `V3(Arm/Dis/FrzM)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S1_STEADY_REVERT` | `V1@18h` / `V1@24h [ctrl]` | `17.0 / 12.0` | `33.2 / 35.3h` | `0.0 / 0.0` | `14.21 / 13.13%` | `$544.05 / $478.53` | `$5,737.43 / $5,848.57` | `$6,269.79` / **`$6,291.01`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S1_STEADY_REVERT` | `V2@18h` / `V2@24h [ctrl]` | `16.0 / 12.0` | `29.6 / 32.6h` | `0.0 / 0.0` | `15.05 / 14.20%` | `$521.81 / $451.88` | `$5,758.00 / $5,867.28` | `$6,262.88 / $6,278.38` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S1_STEADY_REVERT` | `V3@18h` / `V3@24h (M50%)` | `15.0 / 12.0` | `30.8 / 33.5h` | `0.0 / 0.0` | `16.21 / 15.25%` | `$457.26 / $450.99` | `$5,811.64 / $5,845.85` | `$6,239.70 / $6,258.06` | `0.00 / 0.00` | `0.0 / 0.0%` | `15/0/300` / `12/0/150` |
| `S1_STEADY_REVERT` | `V2-Cvx18` / `V2-Cvx12 [ctrl]` | `12.0 / 18.0` | `32.2 / 28.8h` | `0.0 / 0.0` | `14.72 / 15.15%` | `$430.02 / $517.79` | `$5,886.78 / $5,756.41` | `$6,272.20 / $6,255.00` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S2_CONGESTED_LIMBO` | `V1@18h` / `V1@24h [ctrl]` | `6.0 / 6.0` | `49.2 / 53.0h` | `14.3 / 4.3` | `31.06 / 30.38%` | `$243.61 / $270.69` | `$5,729.91 / $5,690.35` | `$5,852.32` / **`$5,860.20`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S2_CONGESTED_LIMBO` | `V2@18h` / `V2@24h [ctrl]` | `6.0 / 6.0` | `45.2 / 48.5h` | `28.3 / 16.3` | `31.79 / 31.18%` | `$213.44 / $238.55` | `$5,775.13 / $5,737.41` | `$5,845.62 / $5,851.05` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S2_CONGESTED_LIMBO` | `V3@18h` / `V3@24h (M50%)` | `10.0 / 6.0` | `40.7 / 44.2h` | `48.1 / 35.4` | `35.19 / 35.69%` | `$296.52 / $191.03` | `$5,554.22 / $5,775.15` | `$5,803.74 / $5,817.00` | `0.00 / 0.00` | `0.0 / 0.0%` | `10/0/100` / `6/0/60` |
| `S2_CONGESTED_LIMBO` | `V2-Cvx18` (+`Vlv54`) / `Cvx12` (+`Vlv48`) | `6.0 (6.0) / 10.0 (10.0)` | `44.5 (43.4) / 41.2 (38.1)h` | `30.3 (24.2) / 42.5 (24.7)` | `31.91 (33.16) / 31.46 (32.33)%` | `$208.46 / $327.28` | `$5,782.71 / $5,556.21` | `$5,844.70 ($5,840.22) / $5,846.81 ($5,842.75)` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S3_ONE_LIQ_PER_DAY` | `V1@18h` / `V1@24h [ctrl]` | `12.0 / 12.0` | `27.3 / 28.6h` | `0.0 / 0.0` | `4.22 / 5.05%` | `$96.16 / $107.04` | `$5,687.47 / $5,670.41` | `$5,697.31 / $5,695.54` | `0.03 / 0.03` | `33.3 / 33.3%` | `—` |
| `S3_ONE_LIQ_PER_DAY` | `V2@18h` / `V2@24h [ctrl]` | `12.0 / 12.0` | `25.7 / 27.1h` | `0.0 / 0.0` | `4.14 / 4.88%` | `$94.54 / $102.18` | `$5,690.75 / $5,677.54` | **`$5,698.32`** / `$5,695.75` | `0.03 / 0.03` | `33.3 / 33.3%` | `—` |
| `S3_ONE_LIQ_PER_DAY` | `V3@18h` / `V3@24h (M50%)` | `12.0 / 12.0` | `25.2 / 26.6h` | `0.0 / 0.0` | `4.24 / 5.17%` | `$92.40 / $99.76` | `$5,689.30 / $5,674.23` | `$5,694.64 / $5,690.02` | `0.03 / 0.03` | **`16.7 / 16.7%`** | `3/0/60` / `5/0/110` |
| `S3_ONE_LIQ_PER_DAY` | `V2-Cvx18` / `V2-Cvx12 [ctrl]` | `12.0 / 18.0` | `26.2 / 24.9h` | `0.0 / 0.0` | `4.06 / 12.98%` | `$94.55 / $232.05` | `$5,690.28 / $5,410.17` | `$5,697.92 / $5,624.74` | `0.03 / 0.97` | `33.3 / 83.3%` | `—` |
| `S4_STRESS_REVERT_TRAP` | `V1@18h` / `V1@24h [ctrl]` | `18.0 / 12.0` | `32.3 / 32.8h` | `0.0 / 0.0` | `9.90 / 12.88%` | `$385.54 / $259.76` | `$5,605.96 / $5,737.80` | `$5,987.90` / **`$5,989.85`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S4_STRESS_REVERT_TRAP` | `V2@18h` / `V2@24h [ctrl]` | `18.0 / 12.0` | `30.8 / 32.0h` | `0.0 / 0.0` | `10.90 / 13.71%` | `$356.65 / $247.93` | `$5,611.62 / $5,735.10` | `$5,963.76 / $5,975.31` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `S4_STRESS_REVERT_TRAP` | `V3@18h` / `V3@24h (M50%)` | `18.0 / 13.0` | `30.8 / 32.4h` | `0.0 / 0.0` | `11.80 / 12.82%` | `$350.11 / $252.37` | `$5,587.10 / $5,714.67` | `$5,933.13 / $5,959.61` | `0.00 / 0.00` | `0.0 / 0.0%` | `18/0/450` / `12/0/300` |
| `S4_STRESS_REVERT_TRAP` | `V2-Cvx18` / `V2-Cvx12 [ctrl]` | `16.0 / 22.0` | `31.9 / 30.3h` | `0.0 / 0.0` | `10.98 / 11.33%` | `$358.49 / $384.85` | `$5,629.00 / $5,554.13` | `$5,983.00 / $5,937.96` | `0.00 / 0.49` | `0.0 / 50.0%` | `—` |
| `BOOT_EMP_200` | `V1@18h` / `V1@24h [ctrl]` | `5.3 / 4.2` | `32.7 / 38.0h` | `56.8 / 44.8` | `14.90 / 15.34%` | `$166.97 / $157.65` | `$6,044.69 / $6,058.22` | `$5,622.01` / **`$5,625.34`** | `0.78 / 0.76` | `19.9 / 19.2%` | `—` |
| `BOOT_EMP_200` | `V2@18h` / `V2@24h [ctrl]` | `5.6 / 4.5` | `31.8 / 37.2h` | `78.0 / 62.9` | `15.96 / 16.45%` | `$172.11 / $160.23` | `$6,029.17 / $6,049.73` | `$5,618.08 / $5,623.81` | `0.81 / 0.77` | `20.6 / 19.8%` | `—` |
| `BOOT_EMP_200` | `V3@18h` / `V3@24h (M50%)` | `5.9 / 4.8` | `30.8 / 36.1h` | `118.8 / 100.1` | `18.19 / 18.59%` | `$175.24 / $167.18` | `$6,004.87 / $6,024.54` | `$5,606.43 / $5,614.33` | `0.87 / 0.81` | `22.0 / 20.5%` | `5.6/0.5/115` / `4.6/0.5/96` |
| `BOOT_EMP_200` | `V2-Cvx18` (+`Vlv54`) / `Cvx12` (+`Vlv48`) | `5.6 (5.8) / 6.9 (7.2)` | `31.7 (33.6) / 29.4 (31.3)h` | `81.8 (79.1) / 99.3 (95.6)` | `16.08 (17.24) / 16.53 (17.69)%` | `$171.71 / $178.82` | `$6,029.30 / $6,009.99` | `$5,617.93 ($5,615.53) / $5,608.51 ($5,605.37)` | `0.81 / 0.88` | `20.5 / 22.2%` | `—` |
| `BOOT_NOLIQ_200` | `V1@18h` / `V1@24h [ctrl]` | `3.0 / 2.2` | `32.5 / 38.2h` | `82.3 / 65.3` | `16.91 / 17.52%` | `$161.33 / $152.99` | `$6,246.94 / $6,261.76` | `$5,696.73` / **`$5,700.47`** | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `BOOT_NOLIQ_200` | `V2@18h` / `V2@24h [ctrl]` | `3.2 / 2.4` | `32.1 / 37.2h` | `108.7 / 92.4` | `18.21 / 18.65%` | `$171.20 / $157.48` | `$6,224.74 / $6,251.02` | `$5,693.90 / $5,698.98` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |
| `BOOT_NOLIQ_200` | `V3@18h` / `V3@24h (M50%)` | `3.6 / 2.8` | `30.6 / 35.6h` | `157.3 / 137.0` | `20.91 / 21.17%` | `$179.84 / $170.79` | `$6,190.93 / $6,214.96` | `$5,683.61 / $5,692.14` | `0.00 / 0.00` | `0.0 / 0.0%` | `3.9/0.5/75` / `2.9/0.3/59` |
| `BOOT_NOLIQ_200` | `V2-Cvx18` (+`Vlv54`) / `Cvx12` (+`Vlv48`) | `3.3 (3.4) / 4.3 (4.4)` | `31.9 (33.2) / 29.2 (30.0)h` | `113.3 (111.7) / 132.0 (130.3)` | `18.40 (19.30) / 19.62 (20.24)%` | `$171.29 / $188.58` | `$6,224.10 / $6,187.94` | `$5,693.79 ($5,692.30) / $5,687.16 ($5,685.27)` | `0.00 / 0.00` | `0.0 / 0.0%` | `—` |

### 4.3 Contraste Directo de Piso (`12h vs 18h vs 24h`) y Deltas Navaja de Ockham

| Blk | Suite | Contraste | `dCyc` | `dt1st` | `dLmbH` | `dVault$` | `dOpWal$` | `dE_MTM$` | `dDecap%` |
|:---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| `A` | `S1_STEADY_REVERT` | `V1@18h - V1@24h` / `V2@18h - V2@24h` | `+4.0 / +3.0` | `-3.1h / -2.8h` | `+0.0 / +0.0` | `+$59.17 / +$87.56` | `-$91.30 / -$123.04` | `-$14.55 / -$10.74` | `+0.0% / +0.0%` |
| `A` | `S1_STEADY_REVERT` | `Cvx18 - Cvx12` / `V3@18h(50%) - Cvx18` | `-5.0 / +0.0` | `+3.2h / -1.2h` | `+0.0 / +0.0` | `-$110.33 / -$40.17` | `+$156.63 / +$15.13` | `+$19.30 / -$30.90` | `+0.0% / +0.0%` |
| `A` | `S2_CONGESTED_LIMBO` | `V2@18h - V2@24h` / `Cvx18 - Cvx12` | `+0.0 / -2.0` | `-2.4h / +1.6h` | `+22.0 / -26.2` | `-$28.58 / -$152.73` | `+$39.79 / +$247.44` | `-$5.50 / -$4.29` | `+0.0% / +0.0%` |
| `A` | `S3_ONE_LIQ_PER_DAY` | `V2@18h - V2@24h` / `Cvx18 - Cvx12` | `+2.0 / -2.0` | `-3.9h / +1.2h` | `+0.0 / -6.0` | `-$19.42 / -$34.89` | `+$27.20 / +$59.73` | `+$14.68 / +$34.39` | `-16.7% / -16.7%` |
| `A` | `S4_STRESS_REVERT_TRAP` | `V2@18h - V2@24h` / `Cvx18 - Cvx12` | `+0.0 / -5.0` | `-1.2h / +1.4h` | `+0.0 / +0.0` | `-$28.29 / -$67.71` | `-$3.85 / +$99.89` | `-$32.65 / +$31.96` | `+0.0% / -16.7%` |
| `A` | `BOOT_EMP_200` | `V1@18h - V1@24h` / `V2@18h - V2@24h` | `+0.8 / +0.8` | `-5.4h / -5.5h` | `+16.5 / +19.3` | `+$17.06 / +$16.80` | `-$24.91 / -$25.50` | `-$3.61 / -$4.19` | `+0.4% / +0.3%` |
| `A` | `BOOT_EMP_200` | `Cvx18 - Cvx12` / `V3@18h(50%) - Cvx18` | `-0.7 / +0.3` | `+1.9h / -1.7h` | `-24.5 / +41.4` | `-$11.17 / +$7.05` | `+$20.89 / -$23.12` | `+$6.94 / -$9.01` | `-0.9% / +0.5%` |
| `B` | `S1_STEADY_REVERT` | `V1@18h - V1@24h` / `V2@18h - V2@24h` | `+5.0 / +4.0` | `-2.1h / -3.0h` | `+0.0 / +0.0` | `+$65.52 / +$69.92` | `-$111.13 / -$109.29` | `-$21.22 / -$15.50` | `+0.0% / +0.0%` |
| `B` | `S1_STEADY_REVERT` | `Cvx18 - Cvx12` / `V3@18h(50%) - Cvx18` | `-6.0 / +3.0` | `+3.5h / -1.4h` | `+0.0 / +0.0` | `-$87.77 / +$27.24` | `+$130.37 / -$75.14` | `+$17.20 / -$32.50` | `+0.0% / +0.0%` |
| `B` | `S2_CONGESTED_LIMBO` | `V2@18h - V2@24h` / `Cvx18 - Cvx12` | `+0.0 / -4.0` | `-3.3h / +3.3h` | `+12.0 / -12.2` | `-$25.11 / -$118.82` | `+$37.72 / +$226.50` | `-$5.44 / -$2.11` | `+0.0% / +0.0%` |
| `B` | `S3_ONE_LIQ_PER_DAY` | `V2@18h - V2@24h` / `Cvx18 - Cvx12` | `+0.0 / -6.0` | `-1.4h / +1.3h` | `+0.0 / +0.0` | `-$7.64 / -$137.50` | `+$13.21 / +$280.11` | `+$2.57 / +$73.18` | `+0.0% / -50.0%` |
| `B` | `S4_STRESS_REVERT_TRAP` | `V2@18h - V2@24h` / `Cvx18 - Cvx12` | `+6.0 / -6.0` | `-1.2h / +1.6h` | `+0.0 / +0.0` | `+$108.72 / -$26.37` | `-$123.48 / +$74.86` | `-$11.55 / +$45.03` | `+0.0% / -50.0%` |
| `B` | `BOOT_EMP_200` | `V1@18h - V1@24h` / `V2@18h - V2@24h` | `+1.1 / +1.1` | `-5.4h / -5.4h` | `+12.0 / +15.1` | `+$9.32 / +$11.88` | `-$13.53 / -$20.56` | `-$3.33 / -$5.73` | `+0.8% / +0.8%` |
| `B` | `BOOT_EMP_200` | `V3@18h - V3@24h` / `Cvx18 - Cvx12` | `+1.2 / -1.3` | `-5.4h / +2.3h` | `+18.7 / -17.5` | `+$8.06 / -$7.11` | `-$19.68 / +$19.30` | `-$7.90 / +$9.42` | `+1.5% / -1.7%` |
| `B` | `BOOT_EMP_200` | `V3@18h(50%) - Cvx18` / `V3@18h(50%) - V2@18h` | `+0.4 / +0.4` | `-0.9h / -1.0h` | `+37.0 / +40.8` | `+$3.53 / +$3.12` | `-$24.43 / -$24.30` | `-$11.50 / -$11.66` | `+1.5% / +1.4%` |

### 4.4 Sensibilidad Maker (`0% / 50% / 100%`) y Costo de Oportunidad `entry_freeze` de `V3`

| Blk | Suite | Variante `V3` | `Cyc` | `E_MTM$ (0% / 50% / 100%)` | `Arm/Dis` | `FrzM` | `FrgTP$` | `MkrReb$ (50% / 100%)` | `dMTM vs Cvx18 (0% / 50% / 100%)` | `dMTM vs V2@18 (0% / 50% / 100%)` |
|:---:|---|---|---:|---|---:|---:|---:|---:|---|---|
| `A` | `S1_STEADY_REVERT` | `V3@18h` / `V3@24h` | `12.0 / 12.0` | `$6,245.88 / $6,247.18 / $6,248.49` vs `$6,261.27..$6,263.89` | `12/0` vs `12/0` | `190 / 130` | `$8.62 / $5.53` | `$1.31 / $2.61` vs `$1.31 / $2.62` | `-$32.21 / -$30.90 / -$29.60` | `-$20.79 / -$19.49 / -$18.18` |
| `A` | `S2_CONGESTED_LIMBO` | `V3@18h` / `V3@24h` | `7.0 / 5.0` | `$5,810.98 / $5,814.36 / $5,817.74` vs `$5,819.78..$5,823.58` | `7/0` vs `5/0` | `70 / 60` | `$3.36 / $2.51` | `$3.38 / $6.75` vs `$1.90 / $3.80` | `-$39.58 / -$36.21 / -$32.83` | `-$40.47 / -$37.09 / -$33.71` |
| `A` | `S3_ONE_LIQ_PER_DAY` | `V3@18h` / `V3@24h` | `12.0 / 11.0` | `$5,668.47 / $5,671.01 / $5,673.06` vs `$5,660.29..$5,665.43` | `10/0` vs `11/0` | `160 / 160` | `$8.04 / $7.77` | `$2.54 / $4.59` vs `$2.57 / $5.14` | `-$12.91 / -$10.38 / -$8.33` | `-$12.73 / -$10.19 / -$8.14` |
| `A` | `S4_STRESS_REVERT_TRAP` | `V3@18h` / `V3@24h` | `13.0 / 12.0` | `$5,949.17 / $5,950.04 / $5,950.92` vs `$5,993.69..$5,995.44` | `12/0` vs `12/0` | `240 / 300` | `$12.75 / $15.05` | `$0.88 / $1.75` vs `$0.87 / $1.75` | `-$51.72 / -$50.85 / -$49.97` | `-$24.91 / -$24.04 / -$23.16` |
| `A` | `BOOT_EMP_200` | `V3@18h` / `V3@24h` | `3.9 / 3.1` | `$5,617.03 / $5,618.72 / $5,620.41` vs `$5,622.80..$5,625.72` | `4.0/0.6` vs `3.0/0.4` | `73 / 57` | `$5.47 / $4.21` | `$1.69 / $3.38` vs `$1.46 / $2.92` | `-$10.71 / -$9.01 / -$7.33` | `-$10.34 / -$8.65 / -$6.96` |
| `B` | `S1_STEADY_REVERT` | `V3@18h` / `V3@24h` | `15.0 / 12.0` | `$6,238.00 / $6,239.70 / $6,241.40` vs `$6,256.74..$6,259.38` | `15/0` vs `12/0` | `300 / 150` | `$12.64 / $7.40` | `$1.70 / $3.39` vs `$1.32 / $2.63` | `-$34.20 / -$32.50 / -$30.80` | `-$24.88 / -$23.18 / -$21.48` |
| `B` | `S2_CONGESTED_LIMBO` | `V3@18h` / `V3@24h` | `10.0 / 6.0` | `$5,800.07 / $5,803.74 / $5,807.42` vs `$5,815.07..$5,818.93` | `10/0` vs `6/0` | `100 / 60` | `$3.63 / $1.95` | `$3.68 / $7.35` vs `$1.93 / $3.86` | `-$44.64 / -$40.96 / -$37.29` | `-$45.55 / -$41.87 / -$38.20` |
| `B` | `S3_ONE_LIQ_PER_DAY` | `V3@18h` / `V3@24h` | `12.0 / 12.0` | `$5,692.87 / $5,694.64 / $5,695.22` vs `$5,688.17..$5,691.16` | `3/0` vs `5/0` | `60 / 110` | `$3.80 / $4.87` | `$1.77 / $2.35` vs `$1.85 / $2.99` | `-$5.05 / -$3.28 / -$2.70` | `-$5.45 / -$3.68 / -$3.10` |
| `B` | `S4_STRESS_REVERT_TRAP` | `V3@18h` / `V3@24h` | `18.0 / 13.0` | `$5,930.71 / $5,933.13 / $5,935.56` vs `$5,958.73..$5,960.49` | `18/0` vs `12/0` | `450 / 300` | `$21.52 / $16.47` | `$2.42 / $4.85` vs `$0.88 / $1.77` | `-$52.29 / -$49.86 / -$47.44` | `-$33.05 / -$30.63 / -$28.20` |
| `B` | `BOOT_EMP_200` | `V3@18h` / `V3@24h` | `5.9 / 4.8` | `$5,604.40 / $5,606.43 / $5,608.45` vs `$5,612.61..$5,616.04` | `5.6/0.5` vs `4.6/0.5` | `115 / 96` | `$6.59 / $5.21` | `$2.03 / $4.05` vs `$1.71 / $3.42` | `-$13.53 / -$11.50 / -$9.48` | `-$13.68 / -$11.66 / -$9.64` |

*(Lectura Navaja de Ockham: incluso otorgándole `100%` de fills Maker gratis, el ahorro máximo de comisión VIP-0 `3.50 bps` [`$1.75..$7.35`] no compensa el TP perdido por `entry_freeze` [`$3.36..$21.52`] ni la aceleración de rampa por minuto de `V3`, dejando a `V3@18h` por debajo de `V2-Convex18` y `V2@18h` en todas las suites).*

---

## 5. Evidencia Cruda de Verificación (`--self-test`, Doble Corrida `SHA-256`, `git status`)

### 5.1 Salida Cruda `--self-test`

```text
$ python scripts/research/lab_18h_v1_v2_v3_convex.py --self-test
[PASS] 1. Analytical Closed-Form Curves (V1/V2/V3/Cvx @18h/24h/12h)
[PASS] 2. Rust-Parity CycleFlushV3Fsm Transitions & Timers
[PASS] 3. Adversarial V3 Guard 1 (ARMED Liq Re-anchor & N_red==0)
[PASS] 4. Adversarial V3 Guard 2 (Early Gate Blocked if liq_debt > 0)
[PASS] 5. Exact E8 Accounting Conservation & Strict Monotonicity
[PASS] 6. Synthetic Engine Determinism (seed=42) & Maker Monotonicity
ALL 6 SELF-TEST SUITES PASSED (drift_e8 == 0)
```

### 5.2 Doble Ejecución Determinista (`SHA-256` Idéntico) y Codificación

```text
ENCODING_CHECK: {'bom': False, 'crlf': False, 'bytes': 89719}
RUN1 exit=0 sha256=c518643d80b7d4dbbdbd7ee8e1390c4c7a272184b5fd289029adbd40dac0ae9b bytes=53852
RUN2 exit=0 sha256=c518643d80b7d4dbbdbd7ee8e1390c4c7a272184b5fd289029adbd40dac0ae9b bytes=53852
SAME_SHA: True | Lines: 430 | Traceback: False
```

### 5.3 Integridad del Árbol (`0` Bytes en `src/` y Producción)

```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/LAB_18H_V1_V2_V3_CONVEX_18H.md
?? DOCS/LAB_V2_CONVEX12_FIRST_PASS_15H.md
?? DOCS/LIQ_PREDICTOR_BENCHMARK_15H.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/
```

---

## 6. Protocolo Congelado de Re-Ejecución OOS a las 72 h

La interfaz CLI de [`scripts/research/lab_18h_v1_v2_v3_convex.py`](../scripts/research/lab_18h_v1_v2_v3_convex.py) queda congelada para evaluar sin editar una sola línea el corte real OOS a las `72 h`:

```powershell
# 1. Verificar suite entera E8 + guardas adversariales antes del análisis OOS
python scripts/research/lab_18h_v1_v2_v3_convex.py --self-test

# 2. Ejecutar auditoría determinista directa sobre el snapshot OOS de 72 h
python scripts/research/lab_18h_v1_v2_v3_convex.py --snapshot-dir data_local/audit_v4_72h
```

Al superar `72.00 h` empíricas en `data_local/audit_v4_72h`, la Parte A (`[EMPIRICAL_REAL 0..obs_h]`) evaluará el historial real de disparos de `V1/V2/V3/V2-Convex` (`@18h`, `@24h`, `@12h`) y las divergencias reales post-`24h` entre `CycleV1`, `CycleV2` y `CycleV3`, mientras la Parte B detectará `obs_h >= 72.0` y omitirá automáticamente toda proyección sintética.
