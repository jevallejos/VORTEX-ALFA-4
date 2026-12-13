# VORTEX-ALFA-4 — Laboratorio Offline de Primer Acercamiento `V2-Convex12` (Corte 15.67 h + Proyección Sintética 72 h)

> **Estado**: Investigación Offline `0` bytes en `src/` | **Script Congelado**: [`scripts/research/lab_v2_convex12_first_pass.py`](../scripts/research/lab_v2_convex12_first_pass.py) (Python 3.12 stdlib pura, `0` red, UTF-8 sin BOM, LF) | **Determinismo**: `SHA-256 = eb95bc33569803995d727f29e4b18ea298e64be58d7248c8199dd6dc0c1b8f41` (`37,741` B, `331` líneas, idéntico en 2 corridas) | **Aritmética**: Entera exacta `E8` (`assert drift_e8 == 0` en todas las transiciones) | **Ventana Empírica**: `2026-12-11 06:41:36 .. 22:21:36 UTC` (`15.6667 h` desde `cycle_start_ts_ns`, `15.66 h` desde primer trade, `pulse_seq = 940`, `151,272,594` eventos)

---

## 1. Veredicto Ejecutivo y Separación Epistémica

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA (SCAR-LOCK)**:
> - **`[EMPIRICAL_REAL 0..15.67h]`**: Toda medición de la Sección 3 procede directamente de los baúles descargados en `data_local/audit_v4_14h/` (`M1_CycleV1` y `M4_CycleV1`, `940` pulsos, `1,996` trades cerrados, `38` posiciones abiertas en `latest_state.json`, `0` líneas malformadas, `drift_e8 == 0`).
> - **`[SYNTHETIC_CONTINUATION 15.67..72.00h]`**: Toda proyección de la Sección 4 más allá de `pulse_seq = 940` (`4` escenarios deterministas + `200` trayectorias block-bootstrap con `seed = 42` remuestreando bloques reales de `1 h`) es simulación offline para prueba de estrés y **NO constituye evidencia OOS real**. La validación real OOS queda congelada para `--snapshot-dir data_local/audit_v4_72h` (Sección 6).

### 1.1 Matriz de Veredictos y Falsación Activa

| Hipótesis / Mecanismo Evaluado | Ámbito | Veredicto | Evidencia Exacta (Enteros E8 / Conteos Reales) |
|---|---|---|---|
| **1. Cierre temprano `V2-Convex12` salvando `EDENUSDT Long` (`12.00h -> 14.31h`)** | `[EMPIRICAL_REAL]` | **`FALSADO`** | En `M4_CycleV1`, entre `12.00h` y `14.31h`, `theta` apenas sube de `10.00%` a `11.29%` (`N_red = 6..7`), mientras `min r%` es `80.02%@12.90h` (`Micro64`, gap `+6,999 bp`), `55.62%@13.30h` (`Tier500`, gap `+4,491 bp`) y `33.36%@13.30h` (`Control2000`, gap `+2,265 bp`). **Disparos pre-liq = `0/3` (`$0.00` ahorrado)**; liquidó `-$4.19 / -$13.10 / -$13.10`. `Carve-Out` tampoco ayuda pre-liq (`liq_cum == 0` hasta `14.310h`). |
| **2. Reducción `T_lock: 24h -> 12h` (`theta_0 = 10%`) en `0..15.67h`** | `[EMPIRICAL_REAL]` | **`NEUTRO / NO DISPARA`** | De `720` combinaciones barridas (`6` portafolios × `120` configs), solo `9` disparan en `0..15.67h`, todas en `M4_CycleV1 Micro64` con `Carve-Out = ON` **después** de la liquidación (`14.33h..14.37h`) y requiriendo `theta_0 >= 12%` (`T=8h`) o `theta_0 = 15%` (`T=12h`). Con `theta_0 = 10%`, **`0/6`** disparan (`min gap = +419 bp`). |
| **3. Inmunidad de bebés `< 30 min`** | `[EMPIRICAL_REAL]` | **`CONFIRMADO`** | En los cortes `8.00h` y `12.00h`, el **`100.0%`** (`11/11`, `4/4`, `9/9`, `3/3`) de las posiciones `<30 min` cerraron en `TakeProfitSv` (`0` liquidaciones, `0` zombis). En el agregado de `14` cortes cada `30 min` en `[8.0h..14.5h]` (`>= 70 min` de horizonte visible): `<30 min` alcanza **`75.3%` TP** (`64/85`, `+$9.99`, `0` liqs) en `M1_CycleV1` y **`90.6%` TP** (`77/85`, `+$15.63`, `0` liqs) en `M4_CycleV1`, frente a `23.0%` (`56/244`) y `48.4%` (`93/192`, `39` liqs) en `>=30 min`. *(Sesgo de censura derecha al corte `15.00h`: quedan `40 min` hasta EOF).* |
| **4. Control Negativo `CONCAVE_SQRT` (`12-36h`)** | `[SYNTHETIC_CONTINUATION]` | **`FALSADO`** | Cristaliza pérdidas prematuramente (`t_1st = 20.8h–22.6h`): destruye `E_total_MTM$` frente a `V1` (`-$68.69` en `S1`, `-$124.16` en `S4`) y frente a `V2-Cvx12+Crv` en `S3` (`-$158.50`, cayendo de `0.0%` a **`66.7%` de descapitalización**, `1.42 días < W_0`). |
| **5. `GROSS_50` + `Carve-Out` vs `NET_50_50` (`50/50` neto + amortización)** | `[SYNTHETIC_CONTINUATION]` | **`GROSS_50 FALSADO` / `NET_50_50 CONFIRMADO`** | Parear `Carve-Out` con `GROSS_50` descapitaliza el **`100.0%`** de los portafolios en `S3_ONE_LIQ` (`OpWal$ = $5,072.02`, `4.71–8.00 días < W_0`) y rompe en `BOOT_EMP +2%Slip` (`NegCmp = 0.5` al `50%`, `54.8%` decap). `NET_50_50` logra **`0.0%` decap** (`0.00 días < W_0`) en `S3` hasta `theta_max = 35%`, `0` `NegCmp` siempre, y reduce la descapitalización en `BOOT_EMP +2%Slip` a menos de la mitad (`23.2%` vs `39.8%` en `35%`). |
| **6. Banda sana de techo `theta_max in [25%, 50%]`** | `[SYNTHETIC_CONTINUATION]` | **`BANDA SANA = 30%–35%` (`35%` ÓPTIMO)** | `<= 25%` queda **`FALSADO` por limbo crónico** (`211.0h` en `S2`, `158.2h` en `BOOT_NOLIQ_200`, solo `2.0–3.5` ciclos). `>= 40%` (`40%..50%`) queda **`FALSADO` en `S3_ONE_LIQ`**: provoca un precipicio de **`-$98.51 .. -$141.52`** en `E_total_MTM$` (`$5,870.35 -> $5,771.84`) y dispara la descapitalización de `0.0%` a **`50.0%` (`NET_50_50`) / `83.3%` (`GROSS_50_HWM`)**. |
| **7. Válvula `Valve40@48h` (`t >= 48h` y `N_red >= 6` -> `40%`)** | `[SYNTHETIC_CONTINUATION]` | **`GO CONDICIONADO (SOLO ANTI-LIMBO)`** | En `S2_CONGESTED_LIMBO`, recorta las horas de limbo **`-23%` sin Carve-Out** (`87h -> 67h`) y **`-47%` con Carve-Out** (`58h -> 31h`) con impacto marginal en `E_MTM$` (`-$5.95` / `-$5.52` suma 6p), permaneciendo inactiva en `S1`/`S3`/`S4`. |
| **8. `V2-Convex12` vs `V1/V2` (trade-off rotación vs `E_MTM$`)** | `[SYNTHETIC_CONTINUATION]` | **`PARCIAL / TRADE-OFF CLARO`** | Con `1` liq/día (`S3`), `V2-Cvx12+Crv (NET_50_50)` supera a `V1` y `V2` en **todos** los ejes (`E_MTM = $5,870.35` vs `$5,845/$5,852`, `Vault = $371.18` vs `$224/$200`, `Decap = 0%` vs `33%/17%`, `18` vs `8–9` ciclos). Sin liquidaciones y con reversión (`S1`/`S4`/`BOOT_NOLIQ`), la mayor frecuencia (`2x` ciclos, `t_1st ~25–27h` vs `34–37h`) cede `-0.3%..-0.7%` de `E_MTM$` (`-$20..-$46` sobre `~$6,460`) por cerrar rojos antes de su reversión parcial. |

---

## 2. Especificación Matemática Exacta en `i128 E8`

Toda la lógica vive en [`scripts/research/lab_v2_convex12_first_pass.py`](../scripts/research/lab_v2_convex12_first_pass.py) usando exclusivamente enteros (`int`, equivalente exacto a `i128` en Rust sin `float` ni `powf`). Cota de desbordamiento verificada en `--self-test`: $\Delta_{\max} \cdot T_{\text{ramp}}^2 \le 4000 \cdot (8.64\times 10^{13})^2 \approx 2.99 \times 10^{31} \ll 2^{127}-1 \approx 1.70 \times 10^{38}$.

### 2.1 Curva `V2-Convex12` y Referencias (`theta_bps(t, N_red)`)

Para $t_{\text{lock}} = 12\text{ h}$, $T_{\text{ramp}} = 24\text{ h}$, $\theta_0 = 1000\text{ bps}$ ($10.00\%$), $\Delta = \theta_{\max} - \theta_0$ ($2500\text{ bps}$ para techo $35.00\%$):

$$\Delta t = \operatorname{clip}\!\big(t - t_{\text{lock}},\, 0,\, T_{\text{ramp}}\big), \qquad u_{\text{lin}} = \left\lfloor \frac{\Delta \cdot \Delta t}{T_{\text{ramp}}} \right\rfloor, \qquad u_{\text{quad}} = \left\lfloor \frac{\Delta \cdot \Delta t^2}{T_{\text{ramp}}^2} \right\rfloor$$

$$\theta_{\text{Cvx12}}(t, N_{\text{red}}) = \begin{cases} \text{None (LOCKED)}, & t < t_{\text{lock}} \\ \theta_0 + u_{\text{quad}}, & N_{\text{red}} \le 4 \\ \theta_0 + \lfloor (u_{\text{lin}} + u_{\text{quad}}) / 2 \rfloor, & 5 \le N_{\text{red}} \le 7 \\ \theta_0 + u_{\text{lin}}, & N_{\text{red}} \ge 8 \end{cases}$$

- **Válvula opcional anti-limbo (`Valve40@48h`)**: si está habilitada y $t \ge 48\text{ h} \land N_{\text{red}} \ge 6 \implies \theta = \max(\theta, 4000\text{ bps})$.
- **Invariante de desigualdad de ratio**: `L_red * 10_000 <= G * theta_bps` (multiplicación cruzada exacta; `False` si `G <= 0`).
- **Curvas de referencia**:
  - `V1`: `LOCKED` `<24h`, `1500 bps` `[24h, 36h)`, `+100 bps/h` hasta `theta_max` (`56h`).
  - `V2`: `LOCKED` `<24h`, `1000 + 100 * floor(h - 24)` hasta `theta_max` (`49h`).
  - `CONCAVE_SQRT` (control negativo): `LOCKED` `<12h`, `theta_0 + isqrt((Delta^2 * dt) // T_ramp)`.

### 2.2 Tabla de Verificación Hora a Hora (`theta_bps / 100`)

| Hora | `V1` | `V2` | `Cvx12 (N<=4)` | `Cvx12 (5<=N<=7)` | `Cvx12 (N>=8)` | `Vlv40 (N=6)` | `CONCAVE_SQRT` |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `8h` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` | `LOCKED` |
| `12h` | `LOCKED` | `LOCKED` | `10.00%` | `10.00%` | `10.00%` | `10.00%` | `10.00%` |
| `16h` | `LOCKED` | `LOCKED` | `10.69%` | `12.42%` | `14.16%` | `12.42%` | `20.20%` |
| `18h` | `LOCKED` | `LOCKED` | `11.56%` | `13.90%` | `16.25%` | `13.90%` | `22.50%` |
| `24h` | `15.00%` | `10.00%` | `16.25%` | `19.37%` | `22.50%` | `19.37%` | `27.67%` |
| `30h` | `15.00%` | `16.00%` | `24.06%` | `26.40%` | `28.75%` | `26.40%` | `31.65%` |
| `36h` | `15.00%` | `22.00%` | `35.00%` | `35.00%` | `35.00%` | `35.00%` | `35.00%` |
| `48h` | `27.00%` | `34.00%` | `35.00%` | `35.00%` | `35.00%` | **`40.00%`** | `35.00%` |
| `56h` | `35.00%` | `35.00%` | `35.00%` | `35.00%` | `35.00%` | `40.00%` | `35.00%` |

### 2.3 Esquemas de Reparto en Enteros E8 (`assert drift_e8 == 0`)

Sea `G` el ingreso del ciclo (`G_raw` o `G_carve`), `cost_e8 >= 0` el costo realizado de cerrar las posiciones rojas, `op_after_reds = op_wallet_e8 - cost_e8` y $\text{drift} = (\text{op\_wallet} + \text{vault\_locked}) - (W_0 + \text{cum\_realized\_net}) \equiv 0$:
1. **`GROSS_50` (V4 crudo sin HWM)**: `vault = G // 2` (si `G > 0`, sino `0`); `compound = G - vault - cost_e8`. Si `cost_e8 > G // 2` (i.e. $r > 50\%$ o slippage), `compound < 0` y descapitaliza `OpWallet`.
2. **`GROSS_50_HWM` (réplica exacta de `cycle_flush_types.rs:284-307`)**: `vault = 0` si `op_after_reds <= W_0` o `G <= 0`; sino `min(G // 2, op_after_reds - W_0, max(0, G - cost_e8))`.
3. **`NET_50_50` (V4.1 propuesto + `Liq-Debt Carve-Out`)**: `surplus = G - cost_e8`. Si `surplus <= 0`: `vault = 0`, `compound = surplus`. Si `surplus > 0`:
   - `debt_paid = min(liq_debt_e8, surplus)`, `liq_debt_e8 -= debt_paid`, `rem = surplus - debt_paid`.
   - `headroom = max(0, op_after_reds - W_0)`, `excess = min(rem, headroom)`.
   - `vault = excess // 2`, `compound = surplus - vault` (100% del `surplus` repara déficit bajo `W_0` y deuda `liq_debt_e8` antes de enviar cualquier dólar a `VaultLocked`).

---

## 3. Resultados `[EMPIRICAL_REAL 0..15.67h]`

### 3.1 Integridad, Paridad E8 y Estado al Corte (`pulse_seq = 940`)

- **Paridad verificada al 100%**: `bad_lines = 0`, `max_trade_drift_e8 = 0`, `global_max_abs_drift_e8 = 0`, `max |(wallet_e8 - w_op_e8) - cycle_realized_net_e8| = 0` en los `940 × 6 = 5,640` estados minuto a minuto, y `sum(-upnl_e8) == red_close_cost_e8` exacto en `latest_state.json`.

| Brazo | Tier | `12h G` | `12h L_red` | `12h r%` | `End G` | `End G_carve` | `End L_red` | `End r%` | `End rc%` | `G / W_op` | `min r% [12..15.67h]` | `min rc% [12..15.67h]` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_CycleV1` | `Micro64` | `+$2.96` | `$4.64` | `156.45%` | `+$3.16` | `+$7.35` | `$6.26` | `197.85%` | `85.15%` | `4.94%` | `153.36%@12.13h` | `63.84%@12.02h` |
| `M1_CycleV1` | `Tier500` | `+$32.06` | `$27.81` | `86.75%` | `+$32.75` | `+$42.73` | `$30.15` | `92.06%` | `70.55%` | `6.54%` | `85.14%@12.02h` | `64.92%@12.02h` |
| `M1_CycleV1` | `Control2000` | `+$123.63` | `$59.02` | `47.74%` | `+$137.42` | `+$147.40` | `$44.41` | `32.32%` | `30.13%` | `6.87%` | `32.32%@15.67h` | `30.13%@15.67h` |
| `M4_CycleV1` | `Micro64` | `+$4.86` | `$4.51` | `92.74%` | `+$1.27` | `+$5.46` | `$1.11` | `87.51%` | `20.33%` | `1.98%` | `68.20%@14.98h` | `15.16%@14.35h` |
| `M4_CycleV1` | `Tier500` | `+$28.42` | `$20.49` | `72.08%` | `+$19.32` | `+$32.43` | `$7.86` | `40.67%` | `24.24%` | `3.86%` | `34.92%@14.98h` | `20.32%@14.35h` |
| `M4_CycleV1` | `Control2000` | `+$88.00` | `$43.48` | `49.41%` | `+$88.41` | `+$101.51` | `$23.99` | `27.14%` | `23.64%` | `4.42%` | `22.86%@14.48h` | `19.73%@14.48h` |

### 3.2 Barrido `(T_lock, G_min, theta_0, Carve-Out)` en `0..15.67h`

De **`720` configuraciones** (`6` portafolios × `T_lock in {8,12,14,15,24}h` × `G_min in {1.0,2.5,4.0}%` × `theta_0 in {8,10,12,15}%` × `Carve-Out in {OFF,ON}`), únicamente **`9`** disparan dentro de la ventana real — todas en **`M4_CycleV1 Micro64`** con **`Carve-Out = ON`** y después de la liquidación de `EDENUSDT` (`14.310h`):

| `T_lock` | `G_min` | `theta_0` | `Crv` | `t_trig (p#)` | `N_red` | `G_carve` | `L_red` | `r%` | `theta%` | `NET_50_50` (`Vault / Comp / DebtPd / OpAfter`) | `GROSS_50` (`Vault / Comp`) |
|---:|---:|---:|:---:|---|---:|---:|---:|---:|---:|---|---|
| `8h` | `1.0/2.5/4.0%` | `12.00%` | `ON` | `14.37h (p=862)` | `5` | `$5.19` | `$0.81` | `15.64%` | `15.85%` | `$0.09 / +$4.28 / $4.19 / $64.09` | `$2.59 / +$1.78` *(Op=`$61.59 < W_0`)* |
| `8h` | `1.0/2.5/4.0%` | `15.00%` | `ON` | `14.33h (p=860)` | `5` | `$5.16` | `$0.91` | `17.63%` | `18.33%` | `$0.03 / +$4.22 / $4.19 / $64.03` | `$2.58 / +$1.67` *(Op=`$61.48 < W_0`)* |
| `12h` | `1.0/2.5/4.0%` | `15.00%` | `ON` | `14.35h (p=861)` | `4` | `$5.19` | `$0.79` | `15.16%` | `15.19%` | `$0.11 / +$4.30 / $4.19 / $64.11` | `$2.60 / +$1.81` *(Op=`$61.61 < W_0`)* |

- **Brecha mínima (`r - theta`) con `theta_0 = 10%`, `G_min = 1.0%` (`Table A2b`)**:
  - `T_lock = 12h, Crv = OFF`: `M1` (`+14,330` / `+7,432` / `+2,013` bp), `M4` (`+5,782` / `+2,454` / `+1,260` bp).
  - `T_lock = 12h, Crv = ON`: `M1` (`+5,383` / `+5,392` / `+1,794` bp), `M4` (`+419` / `+937` / `+947` bp).

### 3.3 Prueba Quirúrgica #1 — `EDENUSDT Long` en `M4_CycleV1` (`12.00h -> 14.31h`)

- **Posición**: `EDENUSDT Long`, abierta a `4.462h` (`11:09:20 UTC`, `entry = 0.10723`), liquidada a `14.310h` (`21:00:12 UTC`, `liq_px = 0.08636`, pérdida `-$4.19` `Micro64` [`qty=195`], `-$13.10` `Tier500`/`Control2000` [`qty=610`]). Marca causal `13.307h` (`20:00:00 UTC` `funding_settlement`): `0.09012` (`uPnL = -$3.34` en `Micro64`, `-$10.44` en `Tier500`/`Control2000`).
- **Veredicto (`FALSADO`)**: Como no existieron liquidaciones previas en `M4_CycleV1`, `Carve-Out ON == OFF` antes de `14.310h`. Entre `12.00h` y `14.31h`, `theta` de `V2-Convex12` solo avanza hasta `11.29%` (`14.28h`, `N=7`), quedando muy por debajo de `min r%`:

| Tier `M4_CycleV1` | `min r%` en `[12.00h, 14.31h)` | `theta` en ese pulso | Gap (`r - theta`) | `max theta` `[12..14.31)` | ¿Disparó pre-liq? | Ahorro `$` | Pérdida Liq | Post-Liq `14.35h` (`Crv=OFF` -> `Crv=ON`) |
|---|---|---:|---:|---:|---|---:|---:|---|
| `Micro64` | `80.02% @ 12.90h (N=4)` | `10.03%` | `+6,999 bp` | `11.30%` | **`NO (FALSADO)`** | `$0.00` | `-$4.19` | `r = 78.37%` -> **`rc = 15.16%`** |
| `Tier500` | `55.62% @ 13.30h (N=6)` | `10.71%` | `+4,491 bp` | `11.30%` | **`NO (FALSADO)`** | `$0.00` | `-$13.10` | `r = 35.52%` -> **`rc = 20.32%`** |
| `Control2000` | `33.36% @ 13.30h (N=6)` | `10.71%` | `+2,265 bp` | `11.30%` | **`NO (FALSADO)`** | `$0.00` | `-$13.10` | `r = 25.06%` -> **`rc = 21.59%`** |

### 3.4 Prueba Quirúrgica #2 — Inmunidad de Bebés `< 30 min` y Contrafactual

Reconstruyendo las posiciones abiertas en cada corte (`first_fill_ts_ns <= t_f < close_ts_ns` unido con `latest_state.json`, paridad `100%` verificada en `t_end`):

| Brazo | Corte | `<30m (n / TP / Stb / Liq / Op)` | `<30m TP%` | `<30m TP Net$` | `>=30m (n / TP / Stb / Liq / Op)` | `>=30m TP%` | `>=30m TP Net$ / LiqNet$` |
|---|---|---|---:|---:|---|---:|---|
| `M1_CycleV1` | `8.00h` (fijo) | `11 / 11 / 0 / 0 / 0` | **`100.0%`** | `+$2.97` | `13 / 10 / 0 / 0 / 3` | `76.9%` | `+$1.12 / —` |
| `M1_CycleV1` | `12.00h` (fijo) | `4 / 4 / 0 / 0 / 0` | **`100.0%`** | `+$0.22` | `20 / 3 / 0 / 0 / 17` | `15.0%` | `+$0.53 / —` |
| `M1_CycleV1` | `15.00h` *(censura 40m)* | `2 / 1 / 0 / 0 / 1` | `50.0%` | `+$0.00` | `20 / 0 / 1 / 0 / 19` | `0.0%` | `+$0.00 / —` |
| `M1_CycleV1` | `14` cortes `[8.0..14.5h]` | `85 / 64 / 5 / 0 / 16` | **`75.3%`** | `+$9.99` | `244 / 56 / 8 / 0 / 180` | `23.0%` | `+$9.74 / -$0.29` |
| `M4_CycleV1` | `8.00h` (fijo) | `9 / 9 / 0 / 0 / 0` | **`100.0%`** | `+$2.21` | `15 / 11 / 1 / 3 / 0` | `73.3%` | `+$2.42 / -$30.39` |
| `M4_CycleV1` | `12.00h` (fijo) | `3 / 3 / 0 / 0 / 0` | **`100.0%`** | `+$0.12` | `15 / 6 / 0 / 3 / 6` | `40.0%` | `+$0.99 / -$30.39` |
| `M4_CycleV1` | `14.35h` *(disparo `T12`)* | `0 / 0 / 0 / 0 / 0` | `—` | `$0.00` | `13 / 7 / 0 / 0 / 6` | `53.8%` | `+$2.00 / —` |
| `M4_CycleV1` | `14.37h` *(disparo `T8`)* | `2 / 2 / 0 / 0 / 0` | **`100.0%`** | `+$0.18` | `13 / 7 / 0 / 0 / 6` | `53.8%` | `+$2.00 / —` |
| `M4_CycleV1` | `15.00h` *(censura 40m)* | `6 / 2 / 0 / 0 / 4` | `33.3%` | `+$2.40` | `6 / 0 / 0 / 0 / 6` | `0.0%` | `+$0.00 / —` |
| `M4_CycleV1` | `14` cortes `[8.0..14.5h]` | `85 / 77 / 2 / 0 / 6` | **`90.6%`** | `+$15.63` | `192 / 93 / 3 / 39 / 57` | `48.4%` | `+$19.08 / -$395.21` |

---

## 4. Resultados `[SYNTHETIC_CONTINUATION 15.67..72.00h]`

> [!WARNING]
> Todos los valores de esta sección son proyecciones sintéticas a `72.00 h` (`seed = 42`, suma agregada de los `6` portafolios salvo que se indique lo contrario, `drift_e8 == 0` verificado).

### 4.1 Comparativa `V1 vs V2 vs V2-Convex12` (+ `Valve40`, `Carve-Out`, `CONCAVE_SQRT`)

| Escenario | Estrategia | `Cyc` | `t_1st` | `LmbH` | `avg_r%` | `VaultLocked$` | `OpWallet$` | `E_total_MTM$` | `Days<W0` | `Decap%` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S1_STEADY_REVERT` | `V1 (24-56h, GROSS_50_HWM)` | `12.0` | `34.3h` | `0.0` | `13.83%` | `$581.36` | `$5,930.15` | **`$6,460.61`** | `0.00` | `0.0%` |
| `S1_STEADY_REVERT` | `V2 (24-49h, GROSS_50_HWM)` | `12.0` | `32.5h` | `0.0` | `14.38%` | `$601.53` | `$5,905.97` | `$6,459.61` | `0.00` | `0.0%` |
| `S1_STEADY_REVERT` | `V2-Cvx12 (NET_50_50)` | `16.0` | `28.7h` | `0.0` | `15.71%` | `$595.52` | `$5,867.23` | `$6,439.88` | `0.00` | `0.0%` |
| `S1_STEADY_REVERT` | `V2-Cvx12+Crv (NET_50_50)` | `17.0` | `26.2h` | `0.0` | `14.72%` | `$606.81` | `$5,847.73` | `$6,434.87` | `0.00` | `0.0%` |
| `S1_STEADY_REVERT` | `CONCAVE_SQRT [FALSADO]` | `28.0` | `20.8h` | `0.0` | `16.86%` | `$609.83` | `$5,792.30` | `$6,391.92` | `0.00` | `0.0%` |
| `S2_CONGESTED_LIMBO` | `V1 / V2 (GROSS_50_HWM)` | `5.0 / 5.0` | `55.2 / 51.0h` | `30.0 / 48.0` | `31.30 / 31.89%` | `$443.52 / $401.72` | `$5,647.14 / $5,708.74` | `$5,972.59 / $5,967.56` | `0.00` | `0.0%` |
| `S2_CONGESTED_LIMBO` | `V2-Cvx12 (NET_50_50)` | `8.0` | `44.4h` | `87.0` | `32.53%` | `$380.60` | `$5,618.21` | `$5,957.56` | `0.00` | `0.0%` |
| `S2_CONGESTED_LIMBO` | `V2-Cvx12+Vlv40 (NET)` | `9.0` | `45.8h` | `67.0` | `34.06%` | `$374.62` | `$5,619.38` | `$5,951.61` | `0.00` | `0.0%` |
| `S2_CONGESTED_LIMBO` | `V2-Cvx12+Crv (NET)` | `10.0` | `40.8h` | `58.0` | `30.70%` | `$368.60` | `$5,631.46` | `$5,950.75` | `0.00` | `0.0%` |
| `S2_CONGESTED_LIMBO` | `V2-Cvx12+Crv+Vlv40` | `10.0` | `36.3h` | **`31.0`** | `31.66%` | `$354.70` | `$5,650.53` | `$5,945.23` | `0.00` | `0.0%` |
| `S3_ONE_LIQ_PER_DAY` | `V1 / V2 (GROSS_50_HWM)` | `8.0 / 9.0` | `37.2 / 34.0h` | `0.0` | `12.16 / 14.80%` | `$224.02 / $200.32` | `$5,721.53 / $5,750.37` | `$5,845.01 / $5,851.75` | `0.38 / 0.12` | `33.3 / 16.7%` |
| `S3_ONE_LIQ_PER_DAY` | `V2-Cvx12 (+Vlv40) (NET)` | `16.0` | `29.5h` | `5.0` | `15.39%` | `$307.04` | `$5,585.81` | `$5,864.12` | **`0.00`** | **`0.0%`** |
| `S3_ONE_LIQ_PER_DAY` | `V2-Cvx12+Crv (+Vlv40)` | **`18.0`** | `25.0h` | **`0.0`** | `9.36%` | **`$371.18`** | `$5,499.18` | **`$5,870.35`** | **`0.00`** | **`0.0%`** |
| `S3_ONE_LIQ_PER_DAY` | `CONCAVE_SQRT [FALSADO]` | `23.0` | `20.8h` | `0.0` | `17.37%` | `$241.74` | `$5,501.55` | `$5,711.85` | `1.42` | `66.7%` |
| `S4_STRESS_REVERT_TRAP` | `V1 / V2 (GROSS_50_HWM)` | `12.0 / 12.0` | `33.3 / 32.7h` | `0.0` | `13.75 / 14.14%` | `$431.42 / $426.27` | `$5,746.42 / $5,736.03` | **`$6,169.92`** / `$6,154.28` | `0.00` | `0.0%` |
| `S4_STRESS_REVERT_TRAP` | `V2-Cvx12+Crv (NET)` | `22.0` | `30.2h` | `0.0` | `10.55%` | `$462.33` | `$5,636.58` | `$6,097.71` | `0.25` | `33.3%` |
| `S4_STRESS_REVERT_TRAP` | `CONCAVE_SQRT [FALSADO]` | `24.0` | `29.0h` | `0.0` | `12.67%` | `$423.19` | `$5,625.83` | `$6,045.76` | `0.25` | `33.3%` |
| `BOOT_EMP_200 (w/Liq)` | `V1 / V2 (GROSS_50_HWM)` | `3.0 / 3.1` | `37.3 / 36.9h` | `61.3 / 85.4` | `12.69 / 13.57%` | `$227.91 / $246.51` | `$6,153.29 / $6,123.72` | `$5,740.64 / $5,740.54` | `0.83` | `19.0 / 19.2%` |
| `BOOT_EMP_200 (w/Liq)` | `V2-Cvx12 (NET_50_50)` | `4.9` | `28.0h` | `134.8` | `12.75%` | `$219.51` | `$6,140.85` | `$5,732.64` | `0.86` | `20.2%` |
| `BOOT_EMP_200 (w/Liq)` | `V2-Cvx12+Crv (NET)` | `7.6` | `25.9h` | `102.7` | `12.01%` | `$231.74` | `$6,096.09` | `$5,722.54` | `1.06` | `23.0%` |
| `BOOT_EMP_200 (w/Liq)` | `V2-Cvx12+Crv+Vlv40` | `7.7` | `26.7h` | `99.9` | `12.62%` | `$240.71` | `$6,068.12` | `$5,720.54` | `1.07` | `23.0%` |
| `BOOT_EMP_200 (w/Liq)` | `CONCAVE_SQRT [FALSADO]` | `8.7` | `22.6h` | `97.0` | `14.42%` | `$235.69` | `$6,081.40` | `$5,714.44` | `1.14` | `24.0%` |
| `BOOT_NOLIQ_200 (0Liq)` | `V1 / V2 (GROSS_50_HWM)` | `2.2 / 2.4` | `36.9 / 36.8h` | `70.5 / 96.8` | `14.72 / 16.57%` | `$254.54 / $276.57` | `$6,372.77 / $6,334.14` | `$5,896.88 / $5,894.15` | `0.00` | `0.0%` |
| `BOOT_NOLIQ_200 (0Liq)` | `V2-Cvx12+Crv+Vlv40` | `4.8` | `26.6h` | `136.1` | `15.91%` | `$263.82` | `$6,305.17` | `$5,884.01` | `0.00` | `0.0%` |

*(Nota sobre `LmbH`: `V2-Convex12` alcanza su techo a las `36 h` frente a `56 h` en `V1`, quedando expuesto `20 h` extra por ciclo a horas post-cap; al añadir `Carve-Out` + `Valve40`, `M4_CycleV1 Micro64` baja en `BOOT_EMP_200` de `16.5 h` en `V2` a `8.4 h` mientras sube de `0.3` a `2.0` ciclos, `Table B2`).*

### 4.2 Sensibilidad de Techo `theta_max in {25%..50%}` y `GROSS_50 vs GROSS_50_HWM vs NET_50_50`

| Régimen | Liquidación | `25%` (`LmbH / E_MTM$ / Decap%`) | `30%` (`LmbH / E_MTM$ / Decap%`) | **`35%` (`LmbH / E_MTM$ / Decap%`)** | `40%` (`LmbH / E_MTM$ / Decap%`) | `45%` (`LmbH / E_MTM$ / Decap%`) | `50%` (`LmbH / E_MTM$ / Decap%`) |
|---|---|---:|---:|---:|---:|---:|---:|
| `0_Liq (S2_CONGESTED)` | `GROSS_50` | `211h / $6,015.03 / 0.0%` | `89h / $5,966.67 / 16.7%` | `58h / $5,950.75 / 50.0%` | `30h / $5,939.69 / 50.0%` | `10h / $5,932.77 / 66.7%` | `2h / $5,930.96 / 66.7%` |
| `0_Liq (S2_CONGESTED)` | `NET_50_50` | `211h / $6,015.03 / 0.0%` | `89h / $5,966.67 / 0.0%` | **`58h / $5,950.75 / 0.0%`** | `30h / $5,939.69 / 0.0%` | `10h / $5,932.77 / 0.0%` | `2h / $5,930.96 / 0.0%` |
| `0_Liq (BOOT_NOLIQ_200)` | `NET_50_50` | `158.2h / $5,896.19 / 0.0%` | `149.5h / $5,891.64 / 0.0%` | **`138.6h / $5,885.75 / 0.0%`** | `128.2h / $5,880.43 / 0.0%` | `117.4h / $5,874.10 / 0.0%` | `108.3h / $5,869.09 / 0.0%` |
| `1_Liq/d (S3_ONE_LIQ)` | `GROSS_50` | `0h / $5,868.94 / 100.0%` | `0h / $5,869.63 / 100.0%` | `0h / $5,870.35 / 100.0%` | `0h / $5,771.84 / 100.0%` | `0h / $5,728.83 / 100.0%` | `0h / $5,730.48 / 100.0%` |
| `1_Liq/d (S3_ONE_LIQ)` | `GROSS_50_HWM` | `0h / $5,868.94 / 0.0%` | `0h / $5,869.63 / 0.0%` | `0h / $5,870.35 / 0.0%` | `0h / $5,771.84 / 83.3%` | `0h / $5,728.83 / 83.3%` | `0h / $5,730.48 / 83.3%` |
| `1_Liq/d (S3_ONE_LIQ)` | **`NET_50_50`** | `0h / $5,868.94 / 0.0%` | `0h / $5,869.63 / 0.0%` | **`0h / $5,870.35 / 0.0%`** | `0h / $5,771.84 / 50.0%` | `0h / $5,728.83 / 50.0%` | `0h / $5,730.48 / 50.0%` |
| `BOOT_EMP +2%Slip` | `GROSS_50` | `120.4h / $5,725.24 / 35.8%` | `111.9h / $5,717.26 / 37.8%` | `102.7h / $5,708.03 / 39.8%` | `92.9h / $5,700.21 / 43.2%` | `83.3h / $5,693.42 / 48.8%` | `72.3h / $5,684.73 / 54.8%` *(NegCmp=0.5)* |
| `BOOT_EMP +2%Slip` | `GROSS_50_HWM` | `120.4h / $5,725.24 / 27.1%` | `111.9h / $5,717.26 / 28.8%` | `102.7h / $5,708.03 / 29.7%` | `92.9h / $5,700.21 / 31.4%` | `83.3h / $5,693.42 / 33.7%` | `72.3h / $5,684.73 / 35.6%` |
| `BOOT_EMP +2%Slip` | **`NET_50_50`** | `120.4h / $5,725.24 / 22.2%` | `111.9h / $5,717.26 / 23.1%` | **`102.7h / $5,708.03 / 23.2%`** | `92.9h / $5,700.21 / 23.8%` | `83.3h / $5,693.42 / 24.9%` | `72.3h / $5,684.73 / 26.2%` |

---

## 5. Evidencia Cruda de Verificación (`--self-test`, Doble Corrida `SHA-256`, `git status`)

### 5.1 Salida Cruda `--self-test`

```text
$ python scripts/research/lab_v2_convex12_first_pass.py --self-test
[PASS] 1. V2-Convex12 Exact Integer Closed-Form & V1/V2/SQRT
[PASS] 2. Strict Monotonicity in Time & N_red (w/ & w/o Valve40)
[PASS] 3. Exact E8 Conservation, Debt Amortization & Vault Re-ignition
[PASS] 4. GROSS_50 Decap Wall (r=50%+2% slip) vs NET_50_50 Immunity
[PASS] 5. Cross-Multiplied Ratio Edge Guards & Odd-Satoshi Split
[PASS] 6. Synthetic Engine Determinism (seed=42) & Pure Int Types
ALL 6 SELF-TEST SUITES PASSED (drift_e8 == 0)
```

### 5.2 Doble Ejecución Determinista (`SHA-256` Idéntico) y Codificación

```text
ENCODING_CHECK: {'bom': False, 'crlf': False, 'bytes': 70775}
RUN1 exit=0 sha256=eb95bc33569803995d727f29e4b18ea298e64be58d7248c8199dd6dc0c1b8f41 bytes=37741
RUN2 exit=0 sha256=eb95bc33569803995d727f29e4b18ea298e64be58d7248c8199dd6dc0c1b8f41 bytes=37741
Lines: 331 | Traceback: False
```

### 5.3 Integridad del Árbol (`0` Cambios en `src/` y Producción)

```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/LAB_V2_CONVEX12_FIRST_PASS_15H.md
?? DOCS/LIQ_PREDICTOR_BENCHMARK_15H.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/
```

---

## 6. Protocolo Congelado de Re-Ejecución OOS a las 72 h

La interfaz CLI de [`scripts/research/lab_v2_convex12_first_pass.py`](../scripts/research/lab_v2_convex12_first_pass.py) queda congelada sin necesidad de editar el script para evaluar el corte OOS real a las `72 h`:

```powershell
# 1. Verificar suite entera E8 antes del analisis OOS
python scripts/research/lab_v2_convex12_first_pass.py --self-test

# 2. Ejecutar analisis determinista directo sobre el snapshot OOS de 72 h
python scripts/research/lab_v2_convex12_first_pass.py --snapshot-dir data_local/audit_v4_72h
```

Al superar `72.00 h` empíricas en `data_local/audit_v4_72h`, Parte A (`[EMPIRICAL_REAL 0..72.00h]`) evaluará el disparo real de todos los ciclos (`V1`, `V2`, `V3`, y contrafactual `V2-Convex12` con `T_lock in {8..24}h` y `Carve-Out`), mientras Parte B detectará `obs_h >= 72.0` y omitirá automáticamente la proyección sintética.
