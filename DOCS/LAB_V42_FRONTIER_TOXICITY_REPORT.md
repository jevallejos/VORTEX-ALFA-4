# VORTEX-ALFA-4.2 — Laboratorio Frontera de Predicción & Cuarentena Adaptativa Anti-Isolated-Liquidation (`LAB_V42_FRONTIER_TOXICITY`)

> **Veredicto Global**: **`FALSADO` PARA LAS `32` ARQUITECTURAS FRONTERA Y COMBOS (`0/32` APRUEBAN LAS 5 RESTRICCIONES DURAS SIMULTÁNEAS EN `A38H` Y `B18H`)** | **Control Sobreviviente Único**: **`F5.0_AntiStub(350bp)_SOLO`** (`+$15.91` en `A38H` [`0.09%` `TP_Sac`], `+$19.27` en `B18H` [`0.00%` `TP_Sac`], `+$35.18` combinado, `95% CI = [+$4.29, +$79.14]`) | **Mejor Candidato Frontera (Cerca del Corte)**: `F4.1_VR_Ballistic(rs3,VR>=2.0)` (`+$7.47` en `A38H`, `+$201.90` en `B18H`, `p_placebo = 0.0140` combinado, falla `Ex-ED/RV dMTM = -$1.59 < -$1.00` por `$0.59` y `95% CI` cruza cero) | **Motor**: [`scripts/research/lab_v42_frontier_toxicity.py`](../scripts/research/lab_v42_frontier_toxicity.py) (`12/12 --self-test`, `SHA-256 = 8DCB7EB42B1D5D953425A4710A1907A6E769C44C6B344B8481706C93C58DBC7D` idéntico en doble corrida) | **Presupuesto Multiple Testing**: `M_cum_live = 327` (`t_crit = 4.1691` intacto; `M_frontier = 33 <= 36`, `t_crit(360) = 4.1910`) | **SCAR-LOCK**: `0` bytes modificados en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` ni scripts previos de `scripts/research/`.

---

## 1. Marco Epistémico, Sello Causal y Línea Base Dinámica `B18H` (`~56.7 h` Combinadas)

### 1.1 Separación Epistémica, Reglas Anti-Overfitting y Sello `ts <= latest_state.ts_ns`

- **`[EMPIRICAL_BASELINE_B1]`**: Lectura directa de ambos snapshots sellados sin alterar registros, filtrando toda serie (`trades.jsonl`, `events.jsonl`, `regime_1m.jsonl`) a `ts <= latest_state.ts_ns` y garantizando evaluación causal estricta **`ts_obs < eval_ts_ns`** (`bisect_left - 1`):
  - **Dataset A (`A38H`, V4.0 sin `VolCap` nativo)**: [`data_local/audit_v4_38h/vault_v4_168h/`](../data_local/audit_v4_38h/vault_v4_168h/latest_state.json) (`run_id = v4_run_1796971295642423523`, `pulse_seq = 2274`, `seal_ts = 1797107737781973052`, `2026-12-12 20:35:37 UTC`, `elapsed_h = 37.9006 h`, `Micro64 / Tier500 / Control2000`; `partial_tail = 0, corrupt = 0, gt_seal = 174` registros post-sello descartados). Paridad al centavo verificada contra `LAB_V42`.
  - **Dataset B (`B18H`, V4.1 con `VolCap <= 120` nativo)**: [`data_local/audit_v41_18h/vault_v4_168h/`](../data_local/audit_v41_18h/vault_v4_168h/latest_state.json) (`run_id = v4_run_1797120496409377881`, `pulse_seq = 1129`, `seal_ts = 1797188237659640471`, `2026-12-13 18:57:17 UTC`, `elapsed_h = 18.8170 h`, `Tier100 / Tier200 / Tier1000 / Tier2000`; `partial_tail = 0, corrupt = 0, gt_seal = 0`). Duración combinada total: **`56.7176 h` (`~56.7 h`)**.
- **`[FRONTIER_A38H]`** y **`[FRONTIER_B18H]`**: Grilla estructural compacta de **`33` configuraciones (`<= 36` máximo)** diseñadas a priori desde primeros principios en `5` familias ortogonales (`F1: 6`, `F2: 6`, `F3: 8`, `F4: 8`, `F5: 5`), sin listas negras de símbolos ni barrido exhaustivo. En `F5`, los `Top 1` de `F1..F4` se seleccionan **exclusivamente sobre `A38H`** (cero fuga de etiquetas de `B18H`).
- **`[PLACEBO_PERMUTATION_500]`**: Permutación aleatoria de los `23` símbolos operables (`B = 500`, semilla fija `20261213`) evaluando tanto conservación exacta de tasa `K_obs = len(obs_blk)` (`p_matched`) como transferencia cruda (`p_raw`).
- **`[PRE_REGISTERED_72H_OOS]`**: Protocolo congelado para el corte ciego `72 h` (`martes 15-dic 21:08 CLT`).

### 1.2 Línea Base Empírica `A38H` (`B0 -> B1`) vs `B18H` (`18.82 h`) y Delta `14.28 h -> 18.82 h`

| Corte / Universo `[EMPIRICAL_BASELINE_B1]` | `TP_n` (`TP$`) | `Cat_n` (`Cat$`) | `CritOpen` (`dlq <= 10%`) | `Real$` | `Open$` | `MTM$` |
|---|---:|---:|---:|---:|---:|---:|
| **`A38H Cycle B0` (raw sin `VolCap`)** | `3,819` (`+$636.31`) | `25` (`-$211.45`) | `0` (`+$0.00`) | `+$423.68` | `-$255.22` | `+$168.46` |
| **`A38H Cycle B1` (`sigma_60s <= 120`)** | `3,179` (`+$533.26`) | **`11` (`-$46.07`)** | `0` (`+$0.00`) | `+$486.02` | `-$255.22` | **`+$230.80`** |
| `A38H Ref B1` (`sigma_60s <= 120`) | `4,196` (`+$647.68`) | `57` (`-$405.59`) | `0` (`+$0.00`) | `+$240.97` | `-$135.79` | `+$105.18` |
| `A38H M3_Ref B1` (`STANDARD_12`) | `262` (`+$58.32`) | `0` (`+$0.00`) | `0` (`+$0.00`) | `+$57.87` | `-$8.86` | `+$49.01` |
| **`B18H Cycle B1` (nativo `VolCap <= 120`)** | `1,860` (`+$298.60`) | **`14` (`-$228.78`)** | **`2` (`-$12.04`)** | `+$69.09` | `-$211.79` | **`-$142.70`** |
| `B18H Ref B0` (raw sin `VolCap`) | `2,808` (`+$418.09`) | `39` (`-$393.03`) | `0` (`+$0.00`) | `+$24.38` | `-$186.86` | `-$162.47` |
| `B18H Ref B1` (`sigma_60s <= 120`) | `2,227` (`+$349.31`) | `31` (`-$375.98`) | `0` (`+$0.00`) | `-$27.35` | `-$186.86` | `-$214.20` |
| `B18H M3_CycleV1 B1` (nativo `VolCap <= 120`) | `126` (`+$24.99`) | `0` (`+$0.00`) | `0` (`+$0.00`) | `+$24.78` | `-$24.35` | `+$0.43` |

- **Evolución `B14H` (`14.2836 h`, `p=857`) -> `B18H` (`18.8170 h`, `p=1129`, `+4.5334 h`)**:
  - **Las `2` `CritOpen` de `14.28 h` liquidaron**: `M4_CycleV1 Tier1000` (`tid=725`, `FR=0.248`) y `M4_CycleV1 Tier2000` (`tid=726`, `FR=0.124`) en `EDENUSDT Short` (entradas `13:04:17 UTC`, `-$8.75` c/u al corte de `14.28 h`) cerraron como **`IsolatedLiquidation` el `2026-12-13 17:25:59 UTC`** con `net = -$16.25` c/u (`-$32.50` totales, elevando `Liq_n` de `12 -> 14`, `8` en `M4_CycleV1` y `6` en `M1_CycleV1`, todas `EDENUSDT Short`). Crucialmente, `Tier2000` (`FR=0.124 < 0.15`) es stub elegible para `AntiStub(350bp)`.
  - **`20` posiciones previamente abiertas se cerraron** (`-$28.19` realizados netos): `15` `TakeProfitSv` (`8` en `M1_CycleV1`: `ALGOUSDT Short`, `RIVERUSDT Long`; `7` en `M4_CycleV1`: `ALGOUSDT`, `AAVEUSDT`, `PENDLEUSDT`), `3` `PruneAntiStub` (`PENDLEUSDT`, `DOTUSDT`, `ALGOUSDT`, `-$0.03`), y las `2` liquidaciones `EDENUSDT` (`-$32.50`).
  - **`2` nuevas `CritOpen` al sello `18.82 h`**: `M4_CycleV1 Tier100` (`uPnL = -$4.01`) y `Tier200` (`uPnL = -$8.03`) en **`EDENUSDT Short`** (`entry = 15:35:07 UTC`, `hold = 202.2m`, `FR = 0.999`, `dist_liq = 7.27%`, total `-$12.04`).
  - **Cisne calmo `STRKUSDT Short`**: sigue abierta en `M1_CycleV1` y `M4_CycleV1` (`hold = 787.1m`, `dlq = 15.96%`, `uPnL = -$1.17/-$2.33/-$11.65/-$23.30` por brazo). En conjunto (`+357` TPs `+$52.65` vs `-$32.50`), `Real$` subió de `+$48.98 -> +$69.09` y `MTM$` pasó de `-$151.71 -> -$142.70`.

---

## 2. Bloque 0 — Separabilidad Intrínseca (`ROC-AUC` / `PR-AUC`) de las `10` Señales Frontera `[EMPIRICAL_BASELINE_B1]`

Medición en frío de discriminación causal (`ts_obs < eval_ts_ns`) sobre `IsolatedLiquidation` vs `TakeProfitSv` post-`B1` (`11` vs `3,179` en `A38H`, `pi = 0.0035`; `14` vs `1,860` en `B18H`, `pi = 0.0076`):

| Feature Causal Crudo | `A38H`: `Cov%` (`Pos/TP`) | `A38H`: `Med_TP` vs `Med_Liq` | `A38H`: `ROC-AUC` | `A38H`: `PR-AUC` (`Lift`) | `B18H`: `Cov%` (`Pos/TP`) | `B18H`: `Med_TP` vs `Med_Liq` | `B18H`: `ROC-AUC` | `B18H`: `PR-AUC` (`Lift`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`sigma_60s_bps`** *(pulso previo)* | `100.0 / 99.9%` | `32.32` vs `88.05` | **`0.7713`** | `0.0134` (`3.89x`) | `100.0 / 98.7%` | `41.84` vs `123.45`* | **`0.8158`** | **`0.1262` (`16.67x`)** |
| **`spread_byb_bps`** | `100.0 / 99.9%` | `2.98` vs `5.08` | `0.7072` | `0.0080` (`2.33x`) | `100.0 / 98.7%` | `3.18` vs `3.58` | `0.6557` | `0.0144` (`1.90x`) |
| `spread_bin_bps` | `100.0 / 99.9%` | `1.80` vs `1.96` | `0.4214` | `0.0035` (`1.00x`) | `100.0 / 98.7%` | `1.20` vs `2.03` | `0.6895` | `0.0188` (`2.48x`) |
| **`rho_sigma`** (`sig60 / med_j`) | `100.0 / 99.9%` | `3.56` vs `6.71` | `0.7137` | `0.0123` (`3.56x`) | `100.0 / 98.7%` | `5.47` vs `15.32` | `0.7774` | `0.0639` (`8.44x`) |
| **`rho_spread`** (`sp_byb / sp_bin`) | `100.0 / 99.9%` | `1.50` vs `2.50` | `0.7061` | `0.0132` (`3.82x`) | `100.0 / 98.7%` | `1.66` vs `1.50` | `0.5551` | `0.0104` (`1.37x`) |
| **`Psi_book`** | `100.0 / 99.9%` | `0.87` vs `2.74` | `0.7248` | `0.0096` (`2.79x`) | `100.0 / 98.7%` | `1.16` vs `2.00` | `0.7068` | `0.0205` (`2.71x`) |
| **`SR_score`** (`Psi_book` minimax) | `100.0 / 99.9%` | `1.76` vs `595,080` | `0.6910` | `0.0058` (`1.69x`) | `100.0 / 98.7%` | **`48,527`** vs `1,000,000` | `0.8034` | `0.0190` (`2.51x`) |
| **`Hawkes_lambda`** (`60m` endog.) | `100.0 / 100.0%` | `0.94` vs `3.60` | **`0.7595`** | `0.0091` (`2.63x`) | `100.0 / 100.0%` | `1.03` vs `4.15` | **`0.8423`** | `0.0243` (`3.25x`) |
| **`VR_15m`** (`Lo-MacKinlay`) | `81.8 / 66.3%` | `0.79` vs `1.45` | `0.7511` | `0.0133` (`3.12x`) | `100.0 / 94.8%` | `0.59` vs `1.27` | `0.6594` | `0.0264` (`3.36x`) |
| **`VR_30m`** (`Lo-MacKinlay`) | `90.9 / 70.5%` | `0.63` vs `0.73` | `0.6246` | `0.0103` (`2.32x`) | `100.0 / 91.9%` | `0.63` vs `2.40` | **`0.7857`** | `0.0540` (`6.65x`) |

> [!NOTE]
> **Diagnóstico de Bloque 0**:
> 1. *Nota sobre `Med_Liq(sigma_60s_bps) = 123.45` en `B18H`*: En `trades.jsonl`, las `14` liquidaciones cumplieron estrictamente `VolCap <= 120` (`100.26` y `113.66 bps` al segundo exacto de `signal_ts_ns`), pero `regime_1m.jsonl` (pulso 1m estrictamente anterior `< eval_ts_ns`) marcaba `123.45` y `154.58 bps` segundos antes de cruzar hacia abajo el umbral `120.0`.
> 2. **Por qué falla el separador en `A38H`**: Ninguna señal supera `PR-AUC = 0.0134` en `A38H` ni `0.1262` en `B18H`. La razón algebraica es la tasa base extrema (`0.35%` en `A38H`): con `PR_Lift = 2.3x..3.9x`, casi toda la cola superior está poblada por TPs rentables de alta volatilidad.
> 3. **Descalibración de `SR_score` (`mu_0 = 0.5`) y divergencia `rho_spread` / `VR`**: En `B18H`, `Psi_book` mediano en TPs es `1.155` (superando con frecuencia la frontera `0.5*(0.5+2.5) = 1.5`), saturando la mediana de `SR_score` en `48,527` ya en régimen normal. `rho_spread` colapsa entre datasets (`0.7061` en `A38H` vs `0.5551` en `B18H`, `Med_Liq < Med_TP`), mientras `VR_30m` es ruido casi plano en `A38H` (`0.6246`, cobertura `70.5%` TPs / `90.9%` Liqs por `mid_e8` ausente) pero fuerte en `B18H` (`0.7857`, `6.65x` lift, `Med_Liq = 2.40` vs `Med_TP = 0.63`). `Hawkes_lambda` logra el mayor `ROC-AUC` en `B18H` (`0.8423`, `0.8532` incluyendo `2` `CritOpen`), pero su `PR-AUC` es solo `0.0243` (`3.25x`) por concentración de toxicidad repetida tras haber entrado ya en pérdidas.

---

## 3. Resultados Completos de las `33` Configuraciones Frontera (`F1–F5`) `[FRONTIER_A38H]` / `[FRONTIER_B18H]`

Todas las reglas se evalúan sobre `B1 (sigma_60s <= 120)` con contabilidad limpia de `CrOp` (`blocked / total_crit_open` exactamente consistente con `dMTM$ - dReal$ = open_saved`):

| Config (`33 <= 36` total) | `A: Lq` | `A: TP_Sac%` | `A: ExEDRV$ (TP%)` | `A: M3%` | `A: dReal$` | `A: dMTM$` | `A: LR_$` | `B: Lq (CrOp)` | `B: TP_Sac%` | `B: ExEDRV$ (TP%)` | `B: M3%` | `B: dReal$` | `B: dMTM$` | `B: LR_$` | Estado 5 Restricciones |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`F1.1_PsiBook>=2.5`** | `7/11` | `31.68%` | `-$4.98 (1.67%)` | `2.29%` | `-$143.88` | `-$102.58` | `0.21x` | `6/14 (2/2)` | `31.99%` | `-$0.20 (0.53%)` | `0.00%` | `-$72.15` | `-$56.00` | `0.43x` | `FAIL: LR,TP,Ex,dMTM` |
| `F1.2_PsiBook>=3.2` | `4/11` | `22.40%` | `-$1.77 (0.54%)` | `1.15%` | `-$99.90` | `-$58.60` | `0.26x` | `2/14 (2/2)` | `21.18%` | `-$0.20 (0.53%)` | `0.00%` | `-$25.39` | `-$9.23` | `0.77x` | `FAIL: LR,TP,Ex,dMTM` |
| `F1.3_PsiBook>=4.0` | `3/11` | `13.65%` | `-$0.44 (0.24%)` | `0.00%` | `-$43.00` | `-$43.00` | `0.41x` | `2/14 (2/2)` | `9.57%` | `+$0.00 (0.00%)` | `0.00%` | `+$7.94` | `+$19.98` | `1.81x` | `FAIL: LR,TP,dMTM` |
| `F1.4_Disloc_Mod(rs3.5,sp4.5\|rsp3)` | `8/11` | `31.52%` | `-$6.81 (2.26%)` | `1.15%` | `-$139.07` | `-$96.98` | `0.23x` | `6/14 (2/2)` | `33.82%` | `-$1.41 (1.05%)` | `0.00%` | `-$72.71` | `-$56.56` | `0.42x` | `FAIL: LR,TP,Ex,dMTM` |
| `F1.5_Disloc_Str(rs4.5,sp5.0\|rsp4)` | `5/11` | `25.67%` | `-$3.74 (1.13%)` | `1.15%` | `-$114.91` | `-$73.61` | `0.24x` | `6/14 (2/2)` | `25.43%` | `+$0.00 (0.00%)` | `0.00%` | `-$39.15` | `-$27.11` | `0.62x` | `FAIL: LR,TP,Ex,dMTM` |
| `F1.6_MultCoup(sig*sp_ex>=220)` | `7/11` | `22.77%` | `-$1.77 (0.54%)` | `1.15%` | `-$92.51` | `-$51.22` | `0.31x` | `2/14 (2/2)` | `18.60%` | `-$0.20 (0.53%)` | `0.00%` | `-$20.74` | `-$4.59` | `0.84x` | `FAIL: LR,TP,Ex,dMTM` |
| `F2.1_SR_PRE(A=25)` | `11/11` | `50.02%` | `+$132.54 (8.58%)` | `6.87%` | `-$226.96` | `-$24.29` | `0.17x` | `14/14 (2/2)` | `57.58%` | `+$9.97 (5.27%)` | `3.17%` | `+$70.93` | `+$111.59` | `1.52x` | `FAIL: LR,TP,Ex,dMTM` |
| `F2.2_SR_PRE(A=100)` | `11/11` | `48.38%` | `-$18.49 (7.03%)` | `6.87%` | `-$213.24` | `-$169.32` | `0.18x` | `14/14 (2/2)` | `55.11%` | `+$12.41 (3.16%)` | `3.17%` | `+$75.10` | `+$115.76` | `1.57x` | `FAIL: LR,TP,Ex,dMTM` |
| `F2.3_SR_PRE(A=500)` | `11/11` | `47.66%` | `-$17.11 (6.37%)` | `5.73%` | `-$211.29` | `-$167.37` | `0.18x` | `14/14 (2/2)` | `55.00%` | `+$12.45 (2.90%)` | `1.59%` | `+$75.14` | `+$115.80` | `1.57x` | `FAIL: LR,TP,Ex,dMTM` |
| `F2.4_SR_DUAL(A=25+PL)` | `11/11` | `50.02%` | `+$132.54 (8.58%)` | `6.87%` | `-$226.96` | `-$24.29` | `0.17x` | `14/14 (2/2)` | `57.58%` | `+$9.97 (5.27%)` | `3.17%` | `+$70.93` | `+$111.59` | `1.52x` | `FAIL: LR,TP,Ex,dMTM` |
| `F2.5_SR_DUAL(A=100+PL)` | `11/11` | `48.38%` | `-$18.49 (7.03%)` | `6.87%` | `-$213.24` | `-$169.32` | `0.18x` | `14/14 (2/2)` | `55.11%` | `+$12.41 (3.16%)` | `3.17%` | `+$75.10` | `+$115.76` | `1.57x` | `FAIL: LR,TP,Ex,dMTM` |
| `F2.6_SR_DUAL(A=500+PL)` | `11/11` | `47.66%` | `-$17.11 (6.37%)` | `5.73%` | `-$211.29` | `-$167.37` | `0.18x` | `14/14 (2/2)` | `55.00%` | `+$12.45 (2.90%)` | `1.59%` | `+$75.14` | `+$115.80` | `1.57x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.1_Hwk_BOTH(60m,1.8)` | `6/11` | `29.98%` | `-$6.29 (7.15%)` | `0.00%` | `-$136.38` | `-$88.37` | `0.20x` | `13/14 (2/2)` | `35.43%` | `+$0.00 (0.00%)` | `0.00%` | `+$68.67` | `+$91.38` | `1.85x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.2_Hwk_BOTH(60m,2.8)` | `5/11` | `19.91%` | `-$4.29 (0.89%)` | `0.00%` | `-$85.79` | `-$44.49` | `0.27x` | `14/14 (2/2)` | `25.97%` | `+$0.00 (0.00%)` | `0.00%` | `+$164.43` | `+$176.47` | `3.74x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.3_Hwk_BOTH(120m,1.8)` | `7/11` | `41.93%` | `-$46.86 (18.58%)` | `0.00%` | `-$186.72` | `-$173.57` | `0.16x` | `14/14 (2/2)` | `41.45%` | `+$0.00 (0.00%)` | `0.00%` | `+$118.16` | `+$142.92` | `2.17x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.4_Hwk_BOTH(120m,2.8)` | `8/11` | `33.72%` | `-$19.62 (11.44%)` | `0.00%` | `-$148.66` | `-$126.10` | `0.21x` | `14/14 (2/2)` | `28.60%` | `+$0.00 (0.00%)` | `0.00%` | `+$158.16` | `+$182.92` | `3.40x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.5_Hwk_ASYM(60m,1.5)` | `6/11` | `22.65%` | `-$3.02 (4.71%)` | `0.00%` | `-$81.65` | `-$44.15` | `0.29x` | `6/14 (2/2)` | `24.52%` | `+$0.00 (0.00%)` | `0.00%` | `-$60.08` | `-$39.43` | `0.25x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.6_Hwk_ASYM(60m,2.5)` | `5/11` | `12.11%` | `-$0.95 (0.77%)` | `0.00%` | `-$47.33` | `-$47.33` | `0.15x` | `6/14 (2/2)` | `13.66%` | `+$0.00 (0.00%)` | `0.00%` | `+$119.80` | `+$138.20` | `4.99x` | `FAIL: LR,TP,dMTM` |
| `F3.7_Hwk_ASYM(120m,1.5)` | `8/11` | `34.73%` | `-$28.77 (14.18%)` | `0.00%` | `-$144.17` | `-$139.70` | `0.21x` | `12/14 (0/2)` | `27.96%` | `+$0.00 (0.00%)` | `0.00%` | `+$124.96` | `+$137.68` | `2.74x` | `FAIL: LR,TP,Ex,dMTM` |
| `F3.8_Hwk_ASYM(120m,2.5)` | `5/11` | `22.81%` | `+$1.34 (2.50%)` | `0.00%` | `-$100.61` | `-$52.59` | `0.08x` | `6/14 (2/2)` | `19.78%` | `+$0.00 (0.00%)` | `0.00%` | `+$100.83` | `+$121.30` | `3.17x` | `FAIL: LR,TP,Ex,dMTM` |
| **`F4.1_VR_Ballistic(rs3,VR>=2.0)`** | **`4/11`** | **`6.76%`** | `-$1.59 (1.25%)` | `0.00%` | **`+$7.47`** | **`+$7.47`** | **`1.31x`** | **`8/14 (0/2)`** | **`4.52%`** | `+$13.08 (1.58%)` | `0.00%` | **`+$186.00`** | **`+$201.90`** | **`19.47x`** | **`FAIL: ExEDRV/M3`** |
| `F4.2_VR_Ballistic(rs3,VR>=3.0)` | `0/11` | `2.64%` | `-$1.27 (0.89%)` | `0.00%` | `-$10.78` | `-$10.78` | `0.00x` | `0/14 (0/2)` | `0.81%` | `-$2.83 (1.58%)` | `0.00%` | `-$4.91` | `-$4.91` | `0.00x` | `FAIL: LR,Ex,dMTM` |
| `F4.3_VR_Ballistic(rs3,VR>=4.5)` | `0/11` | `0.94%` | `+$0.00 (0.00%)` | `0.00%` | `-$5.01` | `-$5.01` | `0.00x` | `0/14 (0/2)` | `0.00%` | `+$0.00 (0.00%)` | `0.00%` | `+$0.00` | `+$0.00` | `0.00x` | `FAIL: LR,dMTM` |
| `F4.4_Conf2of3_Cons_ASYM` | `4/11` | `16.73%` | `-$0.97 (0.71%)` | `0.00%` | `-$52.82` | `-$52.82` | `0.38x` | `6/14 (2/2)` | `13.82%` | `-$2.83 (1.58%)` | `0.00%` | `-$10.56` | `+$1.48` | `1.03x` | `FAIL: LR,TP,Ex,dMTM` |
| `F4.5_Conf2of3_Bal_BOTH` | `7/11` | `27.78%` | `-$5.84 (1.37%)` | `1.15%` | `-$122.27` | `-$79.66` | `0.25x` | `6/14 (2/2)` | `34.73%` | `-$3.03 (2.11%)` | `0.00%` | `-$56.16` | `-$40.00` | `0.52x` | `FAIL: LR,TP,Ex,dMTM` |
| `F4.6_Conf2of3_Aggr_ASYM` | `10/11` | `34.19%` | `+$1.11 (2.68%)` | `2.29%` | `-$148.23` | `-$96.24` | `0.23x` | `8/14 (2/2)` | `39.52%` | `-$3.03 (2.11%)` | `0.00%` | `-$82.14` | `-$65.99` | `0.41x` | `FAIL: LR,TP,Ex,dMTM` |
| `F4.7_TwoStage_Bal_BOTH` | `10/11` | `43.35%` | `-$12.00 (8.76%)` | `8.02%` | `-$188.86` | `-$136.87` | `0.19x` | `14/14 (2/2)` | `47.58%` | `+$12.45 (2.90%)` | `1.59%` | `+$88.92` | `+$120.98` | `1.72x` | `FAIL: LR,TP,Ex,dMTM` |
| `F4.8_TwoStage_Bal_ASYM` | `10/11` | `42.53%` | `-$11.55 (7.21%)` | `8.02%` | `-$187.92` | `-$135.93` | `0.19x` | `14/14 (2/2)` | `48.12%` | `+$12.45 (2.90%)` | `1.59%` | `+$88.71` | `+$120.77` | `1.72x` | `FAIL: LR,TP,Ex,dMTM` |
| **`F5.0_AntiStub(350bp)_SOLO`** *(ctrl)* | **`3/11`** | **`0.09%`** | `-$0.63 (0.18%)` | `0.00%` | **`+$11.06`** | **`+$15.91`** | **`28.62x`** | **`1/14 (0/2)`** | **`0.00%`** | `+$3.19 (0.00%)` | `0.00%` | **`+$13.51`** | **`+$19.27`** | **`>999(0TP)`** | **`PASS_5`** |
| `F5.1_F1.3_PsiBook>=4.0+AS350` | `5/11` | `13.75%` | `-$1.07 (0.42%)` | `0.00%` | `-$43.25` | `-$38.40` | `0.46x` | `2/14 (2/2)` | `9.57%` | `+$3.19 (0.00%)` | `0.00%` | `+$5.88` | `+$23.68` | `1.81x` | `FAIL: LR,TP,Ex,dMTM,<=AS` |
| `F5.2_F2.1_SR_PRE(A=25)+AS350` | `11/11` | `50.11%` | `+$131.91 (8.76%)` | `6.87%` | `-$229.33` | `-$24.43` | `0.17x` | `14/14 (2/2)` | `57.58%` | `+$13.16 (5.27%)` | `3.17%` | `+$70.41` | `+$114.78` | `1.52x` | `FAIL: LR,TP,Ex,dMTM,<=AS` |
| `F5.3_F3.5_Hwk_ASYM(60m,1.5)+AS350` | `8/11` | `22.52%` | `-$3.65 (4.88%)` | `0.00%` | `-$81.45` | `-$39.11` | `0.32x` | `7/14 (2/2)` | `24.41%` | `+$3.19 (0.00%)` | `0.00%` | `-$46.37` | `-$24.26` | `0.50x` | `FAIL: LR,TP,Ex,dMTM,<=AS` |
| **`F5.4_F4.1_VR_Ballistic(rs3,VR>=2)+AS350`** | **`6/11`** | **`6.86%`** | `-$2.21 (1.43%)` | `0.00%` | **`+$7.22`** | **`+$12.07`** | **`1.42x`** | **`9/14 (0/2)`** | **`4.52%`** | `+$16.27 (1.58%)` | `0.00%` | **`+$199.51`** | **`+$221.18`** | **`21.02x`** | **`FAIL: ExEDRV/M3, <=AS350`** |

### 3.1 Cobertura `VR_30m` y Sub-Métrica de Clip Throttling `0.50x` en `SOFT_PROBATION`

- **Cobertura `VR_30m` (`>= 5` actualizaciones en 60m)**: `A38H: All = 70.64% | Liq = 90.91%`; `B18H: All = 92.37% | Liq = 100.00%`.
- **Honestidad algebraica sobre Clip Throttling `0.50x` en `SOFT_PROBATION` (`F4.7` y `F4.8`)**:

| Variante `TwoStage` + `DS` | `Soft 0.50x` (`n`: `TP / Lq`) | `SoftSlice 1x MTM$` -> `Delta 0.50x` | Total `dReal$` / `dMTM$` | `MaxDD$` (`Base -> Thr`, `d%`) | `WorstEv$` (`Base -> Thr`) | `Calmar` (`Base -> Thr`) | `Control2000/Tier2000` `dMTM$` (`MaxDD`) |
|---|---|---:|---:|---:|---:|---:|---|
| `F4.7_Bal_BOTH [A38H]` | `800` (`774 TP / 6 Lq`) | `+$98.99` -> **`-$49.50`** | `-$158.52` / **`-$111.87`** | `$255.22 -> $208.58` (`+18.3%`) | `-$13.10 -> -$1.82` | `0.90 -> 0.57` | `-$98.56` (`$178.62 -> $147.29`) |
| `F4.7_Bal_BOTH [B18H]` | `647` (`625 TP / 12 Lq`) | `-$117.39` -> **`+$58.70`** | `+$22.53` / **`+$46.64`** | `$373.97 -> $246.34` (`+34.1%`) | `-$86.94 -> -$43.47` | `-0.38 -> -0.39` | `+$8.04` (`$177.84 -> $126.92`) |
| `F4.8_Bal_ASYM [A38H]` | `762` (`739 TP / 6 Lq`) | `+$105.32` -> **`-$52.66`** | `-$156.07` / **`-$105.39`** | `$255.22 -> $204.54` (`+19.9%`) | `-$13.10 -> -$1.82` | `0.90 -> 0.61` | `-$95.74` (`$178.62 -> $145.38`) |
| `F4.8_Bal_ASYM [B18H]` | `657` (`635 TP / 12 Lq`) | `-$117.18` -> **`+$58.59`** | `+$22.42` / **`+$46.53`** | `$373.97 -> $246.34` (`+34.1%`) | `-$86.94 -> -$43.47` | `-0.38 -> -0.39` | `+$7.99` (`$177.84 -> $126.92`) |

> [!CAUTION]
> **Por qué la reducción de tamaño `0.50x` NO rescata una mala regla de corte**: Aunque `0.50x` recorta el `MaxDD$` en `+18.3%..+34.1%` y reduce el peor evento en `B18H` (`-$86.94 -> -$43.47`), el subconjunto `SOFT_PROBATION` tiene **EV positivo en `A38H` (`+$98.99..+$105.32`)**, por lo que reducirlo a `0.50x` destruye `-$49.50` a `-$52.66` de EV lineal y **empeora el Calmar en `A38H` (`0.90 -> 0.57`)** y sigue destruyendo `-$105.39..-$111.87` totales.

---

## 4. Veredicto de Falsación, Fronteras de Pareto, Test Placebo `500x` y Bootstrap `1h`

### 4.1 Veredicto Duro y Fronteras de Pareto

- **Conteo duro (`M_frontier = 33`)**: `Pass_A = 1`, `Pass_B = 5`, **`Pass_ALL_5 = 1` (`F5.0_AntiStub(350bp)_SOLO` únicamente)**, **`Frontier_NonControl = 0/32` -> VEREDICTO: `FALSADO`**.
- **Frontera de Pareto `A38H` (`1` punto no dominado)**: `TP_Sac = 0.09%`, `Lq = 3/11 (27.3%)`, `dMTM = +$15.91`, `Ex-ED/RV = -$0.63` -> **`F5.0_AntiStub(350bp)_SOLO`**.
- **Frontera de Pareto `B18H` (`2` puntos no dominados)**:
  1. `TP_Sac = 0.00%`, `Lq = 1/14 (7.1%)`, `CrOp = 0/2`, `dMTM = +$19.27`, `Ex-ED/RV = +$3.19` -> **`F5.0_AntiStub(350bp)_SOLO`**
  2. `TP_Sac = 4.52%`, `Lq = 9/14 (64.3%)`, `CrOp = 0/2`, `dMTM = +$221.18`, `Ex-ED/RV = +$16.27` -> `F5.4_F4.1_VR_Ballistic(rs3,VR>=2.0)+AS350` *(falsado en `A38H` por `ExEDRV = -$2.21` y por quedar `+$12.07 < +$15.91` de `AS350` solo)*.

### 4.2 Top 5 Candidatos (`[PLACEBO_PERMUTATION_500]`, `LOSO`, Tiers y Bootstrap `1,000x` vs `t_crit = 4.1691`)

| Rank | Candidato | `A38H` (`Lq`, `TP%`, `ExED%`, `M3%`, `dR$`, `dM$`, `LR`) | `B18H` (`Lq`, `CrOp`, `TP%`, `ExED%`, `M3%`, `dR$`, `dM$`, `LR`) | `C2000` / `T2000` `dM$` | `LOSO Ex-ED` (`A`/`B`) | `p_placebo` `Matched` (`A` / `B` / `Comb`) | `Boot COMB (57x1h)` `95% CI` / `t_boot` / `t_nw` |
|---:|---|---|---|---|---|---|---|
| **`1`** | **`F5.0_AntiStub(350bp)_SOLO`** *(PASS_5)* | `3/11`, `0.09%`, `0.18%`, `0.00%`, `+$11.06`, **`+$15.91`**, `28.62x` | `1/14`, `0/2`, `0.00%`, `0.00%`, `0.00%`, `+$13.51`, **`+$19.27`**, `>999` | `+$13.20` / `+$19.02` | `-$0.63` / `+$3.19` | `N/A (0 blk)` | **`+$35.18`, `[+$4.29, +$79.14]`**, `+1.79` / `+2.03` |
| `2` | `F4.1_VR_Ballistic(rs3,VR>=2.0)` *(FAIL)* | `4/11`, `6.76%`, `1.25%`, `0.00%`, `+$7.47`, `+$7.47`, `1.31x` | `8/14`, `0/2`, `4.52%`, `1.58%`, `0.00%`, `+$186.00`, `+$201.90`, `19.47x` | `-$3.29` / `+$89.02` | `-$14.02` / `+$10.68` | `0.1377` / `0.0120` / **`0.0140`** | `+$209.37`, `[-$28.85, +$631.10]`, `+1.06` / `+1.13` |
| `3` | `F3.2_Hwk_BOTH(60m,2.8)` *(FAIL)* | `5/11`, `19.91%`, `0.89%`, `0.00%`, `-$85.79`, `-$44.49`, `0.27x` | `14/14`, `2/2`, `25.97%`, `0.00%`, `0.00%`, `+$164.43`, `+$176.47`, `3.74x` | `-$49.46` / `+$76.71` | `-$18.50` / `-$20.77` | `0.4012` / `0.1018` / `0.0918` | `+$131.98`, `[-$152.37, +$603.52]`, `+0.66` / `+0.65` |
| `4` | `F3.6_Hwk_ASYM(60m,2.5)` *(FAIL)* | `5/11`, `12.11%`, `0.77%`, `0.00%`, `-$47.33`, `-$47.33`, `0.15x` | `6/14`, `2/2`, `13.66%`, `0.00%`, `0.00%`, `+$119.80`, `+$138.20`, `4.99x` | `-$36.92` / `+$74.36` | `-$27.87` / `-$7.70` | `0.6228` / `0.1617` / `0.1557` | `+$90.87`, `[-$94.18, +$427.94]`, `+0.58` / `+0.62` |
| `5` | `F2.1_SR_PRE(A=25)` *(FAIL)* | `11/11`, `50.02%`, `8.58%`, `6.87%`, `-$226.96`, `-$24.29`, `0.17x` | `14/14`, `2/2`, `57.58%`, `5.27%`, `3.17%`, `+$70.93`, `+$111.59`, `1.52x` | `-$38.41` / `+$34.15` | `+$60.01` / `-$46.32` | `0.0379` / `0.4331` / `0.1118` | `+$87.30`, `[-$312.20, +$624.00]`, `+0.36` / `+0.38` |
| *(Ref)* | `F5.4_F4.1_VR_Ballistic+AS350` *(FAIL)* | `6/11`, `6.86%`, `1.43%`, `0.00%`, `+$7.22`, `+$12.07`, `1.42x` | `9/14`, `0/2`, `4.52%`, `1.58%`, `0.00%`, `+$199.51`, `+$221.18`, `21.02x` | `-$1.40` / `+$108.03` | `-$14.64` / `+$13.87` | `0.1577` / `0.0120` / **`0.0140`** | `+$233.24`, `[-$12.74, +$667.45]`, `+1.18` / `+1.19` |

- **Diagnóstico de falsación de cada familia nueva**:
  1. **F1 (`Psi_book` / Dislocación)**: Su umbral más estricto (`Psi_book >= 4.0`) ya sacrifica `13.65%` de TPs en `A38H` (`-$43.00`, `LR = 0.41x`) capturando solo `3/11` Liqs; reducir `K_psi` mejora captura en `B18H` pero destruye aún más TPs en `A38H`.
  2. **F2 (`Shiryaev–Roberts`)**: La calibración fija `mu_0 = 0.5` subestima la mediana real de `Psi_book` (`0.871` en `A38H`, `1.155` en `B18H`), manteniendo el detector armado `47.7%–57.6%` del tiempo y enmascarando el módulo `POST_LIQ_ASYM` (`SR_DUAL == SR_PRE`), con `p_placebo_comb = 0.1118` indistinguible de bloqueo aleatorio con tasa pareada.
  3. **F3 (`Hawkes` endógeno)**: Pese a lograr `ROC-AUC = 0.8423` en `B18H`, reacciona principalmente *después* de sufrir daño; en `A38H` pierde `-$44.49` (`BOTH`) / `-$47.33` (`ASYM`), con `Control2000` negativo (`-$49.46` / `-$36.92`) y `p_placebo_comb = 0.0918–0.1557` (no rechaza azar).
  4. **F4 (`VR_Ballistic` & Confluencia / `TwoStage`)**: `Confluence 2-of-3` y `TwoStage` heredan el ruido de `SR` y `Hawkes` (`A38H <= -$52.82`). En cambio **`F4.1_VR_Ballistic(rs3, VR>=2.0)`** fue el único mecanismo genuinamente prometedor: distingue tendencia balística (`VR >= 2.0`) de oscilación rentable, gana dinero en ambos datasets (`+$7.47` en `A38H` y `+$201.90` en `B18H`) con **`p_placebo_comb = 0.0140`** (`500` permutaciones), **pero** falla Constraint 3 en `A38H` (`Ex-ED/RV = -$1.59 < -$1.00`, `Control2000 = -$3.29`), en combo `F5.4` es dominado en `A38H` por `AntiStub(350bp)` solo (`+$12.07 < +$15.91` por el solapamiento en `EDENUSDT Control2000 -$13.10`), y su `95% CI` bootstrap (`[-$28.85, +$631.10]`, `t_boot = +1.06`) sigue muy lejos de `t_crit = 4.1691`.

---

## 5. Evidencia Cruda Verbatim, `--self-test` (`12/12`) y Determinismo `SHA-256`

```text
[PASS] 1. Strict look-ahead immunity (ts_obs < eval_ts_ns) across cross-section, SR, VR & Hawkes
[PASS] 2. Closed-form rho_sigma, rho_spread & Psi_book floors/zeros
[PASS] 3. Shiryaev-Roberts convergence, R_cap, 15m floor auto-release (R_t <= 2.0)
[PASS] 4. Hawkes half-life (0.5x@60m), M_mk/M_fund causal marks, M_liq ASYM & 0.35*lambda_crit release
[PASS] 5. Lo-MacKinlay VR(q) on linear trend (VR=q), bounce (VR~0), flat (1.0) & white noise (~1.0)
[PASS] 6. Two-Stage 0.50x clip-throttling linear EV & MaxDD conservation
[PASS] 7. Exact CrOp (entry-blocked + pruned), dMTM - dReal == open_saved & LR_$ conservation
[PASS] 8. Tie-aware exact ROC-AUC & PR-AUC checks
[PASS] 9. Deterministic Placebo symbol-permutation & K_obs rate matching
[PASS] 10. t_crit(327)=4.1691, strict LR>1.20 gate & F5>AS350 dominance enforcement
[PASS] 11. Compact structural grid budget (28 F1-F4 + 5 F5 = 33 <= 36 max)
[PASS] 12. AST zero-network imports & zero-symbol-blacklist compliance
SELF-TEST RESULT: 12/12 PASS
SHA256_RUN1=8DCB7EB42B1D5D953425A4710A1907A6E769C44C6B344B8481706C93C58DBC7D
SHA256_RUN2=8DCB7EB42B1D5D953425A4710A1907A6E769C44C6B344B8481706C93C58DBC7D
DETERMINISM_OK=1
```

Extracto crudo verbatim de salida estándar (`lab_v42_frontier_toxicity.py`):

```text
[EMPIRICAL_BASELINE_B1] A38H (V4.0 37.90h) | run_id=v4_run_1796971295642423523 | pulse_seq=2274 | seal_ts=1797107737781973052 (2026-12-12 20:35:37 UTC) | elapsed_h=37.9006h | bad_lines: partial=0 corrupt=0 gt_seal=174
[EMPIRICAL_BASELINE_B1] B18H (V4.1 18.82h) | run_id=v4_run_1797120496409377881 | pulse_seq=1129 | seal_ts=1797188237659640471 (2026-12-13 18:57:17 UTC) | elapsed_h=18.8170h | bad_lines: partial=0 corrupt=0 gt_seal=0
  A38H Cycle B0 (raw)                    | TP=3819 (+$636.31) | Cat=25 (-$211.45) | CritOp=0 (+$0.00) | Real=+$423.68 | Open=-$255.22 | MTM=+$168.46
  A38H Cycle B1 (sig60<=120)             | TP=3179 (+$533.26) | Cat=11 (-$46.07) | CritOp=0 (+$0.00) | Real=+$486.02 | Open=-$255.22 | MTM=+$230.80
  B18H Cycle B1 (native VolCap<=120)     | TP=1860 (+$298.60) | Cat=14 (-$228.78) | CritOp=2 (-$12.04) | Real=+$69.09 | Open=-$211.79 | MTM=-$142.70
  [B14H -> B18H DELTA] 14.28h(p=857) -> 18.82h(p=1129): new_liqs=2 | prev_open_closed=20 | crit_open_now=2
  Hard-Filter Counts: Total=33 | Pass_A=1 | Pass_B=5 | Pass_ALL_5=1 | Frontier_NonControl=0 | VERDICT: FALSADO (0/32 frontier/combo pass all 5 constraints; only F5.0_AntiStub(350bp)_SOLO control passes)
    F4.1_VR_Ballistic(rs3,VR>=2.0)             | A: Lq= 4/11 TP= 6.76% Ex=1.25%(-$1.59) M3=0.00% dR=  +$7.47 dM=  +$7.47 LR=   1.31x | B: Lq= 8/14 Cr=0/2 TP= 4.52% Ex=1.58%(+$13.08) M3=0.00% dR=+$186.00 dM=+$201.90 LR=  19.47x | FAIL:ExEDRV/M3
    F5.0_AntiStub(350bp)_SOLO                  | A: Lq= 3/11 TP= 0.09% Ex=0.18%(-$0.63) M3=0.00% dR= +$11.06 dM= +$15.91 LR=  28.62x | B: Lq= 1/14 Cr=0/2 TP= 0.00% Ex=0.00%(+$3.19) M3=0.00% dR= +$13.51 dM= +$19.27 LR=>999(0TP) | PASS_5
    F5.4_F4.1_VR_Ballistic(rs3,VR>=2.0)+AS350  | A: Lq= 6/11 TP= 6.86% Ex=1.43%(-$2.21) M3=0.00% dR=  +$7.22 dM= +$12.07 LR=   1.42x | B: Lq= 9/14 Cr=0/2 TP= 4.52% Ex=1.58%(+$16.27) M3=0.00% dR=+$199.51 dM=+$221.18 LR=  21.02x | FAIL:ExEDRV/M3,<=AS350
```

---

## 6. Recomendación Binaria Honesta y Protocolo `[PRE_REGISTERED_72H_OOS]` (`martes 15-dic 21:08 CLT`)

1. **Veredicto binario sobre la corrida viva V4.1**: **`NO INTERVENIR EN CALIENTE`**. Ninguna de las `32` arquitecturas frontera/combo (`F1..F4` ni `F5.1..F5.4`) supera simultáneamente las `5` restricciones duras ni domina a `AntiStub(350bp)` solo en `A38H` y `B18H` (`0/32 -> FALSADO`).
2. **Candidato primario único que mantiene validez para el Gate ciego `72 h`**: **`AntiStub(c_stub = 350 bps)`** (`F5.0_AntiStub(350bp)_SOLO`), cuya ventaja además **aumentó y pasó a ser realizada en efectivo** al añadir `4.53 h` en `B18H` (`dReal$: -$1.30 -> +$13.51`, `dMTM$: +$11.33 -> +$19.27`, `95% CI` combinado `[+$4.29, +$79.14]`).
3. **Observación secundaria congelada (`0` intervención, hipótesis secundaria exploratoria únicamente si `B72H` lo justifica)**: **`F4.1_VR_Ballistic(rho_sigma >= 3.0 AND VR_30m >= 2.0)`** merece registro observacional pasivo en `72 h` (con `M_cum = 327` intacto, contabilizado aparte si algún día se promoviera) por haber ganado dinero en `A38H` (`+$7.47`) y `B18H` (`+$201.90`) con `p_placebo_comb = 0.0140`. **Sin embargo, hoy NO califica para producción ni supera a `B1 + AntiStub(350bp)`** debido a `Ex-ED/RV = -$1.59` en `A38H` y `t_boot = +1.06 < 4.1691`.
4. **Protocolo OOS ciego a las `72 h` (`martes 15-dic 21:08 CLT`)**:
   - Congelar este script sin editar y ejecutar contra `data_local/audit_v41_72h/` evaluando como única hipótesis primaria **`AntiStub(350bp)`** (`TP_Sac <= 1.0%`, `dMTM > 0`, `Ex-ED/RV >= -$1.00`, estabilidad en `Tier1000/2000` y `M3`, `95% CI > 0`).
   - Registrar de manera puramente diagnóstica la evaluación congelada de `F4.1_VR_Ballistic(rs3, VR>=2.0)` sobre el tramo inédito `18.82 h -> 72.00 h` para verificar si `p_placebo < 0.05` persiste fuera de muestra.

---

### Conformidad SCAR-LOCK
- **Únicos 3 archivos tocados**: `scripts/research/lab_v42_frontier_toxicity.py`, `DOCS/LAB_V42_FRONTIER_TOXICITY_REPORT.md` y `DOCS/INDEX.md` (`+1` fila).
- **`0` bytes modificados** en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` ni scripts previos de `scripts/research/`.
