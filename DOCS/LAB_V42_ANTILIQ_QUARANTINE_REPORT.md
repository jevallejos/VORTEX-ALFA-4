# VORTEX-ALFA-4.2 — Laboratorio Matemático Anti-Isolated-Liquidation & Cuarentena Dual (`LAB_V42_ANTILIQ_QUARANTINE`)

> **Veredicto Global**: **`NO-GO` PARA `PRE_STORM` (`M_tau`, `sigma_1h_RMS`, `EWMA`, `Hyst`, `DUAL_TRIGGER`, `range_60m`, `Bachelier-Lévy`) Y `Q_CalmHyst` SOBRE `B1 (sigma_60s <= 120)`** | **`GO CONDICIONAL EN GATE 72h` SOLO PARA `AntiStub` INVARIANTE DE ESCALA (`c_stub = 250..350 bps` o `350 bps` candidato primario)** | **Motor**: [`scripts/research/lab_v42_antiliq_quarantine.py`](../scripts/research/lab_v42_antiliq_quarantine.py) (`10/10 --self-test`, `SHA-256 = 4D33AE81BDA9F30CAB12959FF2944ABEFE8A8077276A21EF7BE30D11D74E5815` idéntico en doble corrida) | **Presupuesto Multiple Testing**: `M_cum_live = 327` (`t_crit = 4.1691` intacto; `M_lab = 391` explorados offline, `t_crit(718) = 4.3450`) | **SCAR-LOCK**: `0` bytes modificados en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` ni scripts previos de `scripts/research/`.

---

## 1. Marco Matemático, Separación Epistémica, Breakeven `169.7x` y Normalización `B0 -> B1`

### 1.1 Reglas Epistémicas y Sello Causal Estricto (`ts_obs < entry_ts_ns`)

- **`[EMPIRICAL_BASELINE]`**: Mediciones directas sobre los dos snapshots sellados sin alterar registros, filtrando toda lectura a `ts <= latest_state.ts_ns`:
  - **Dataset A (`A38H`, V4.0 sin `VolCap` nativo)**: `data_local/audit_v4_38h/vault_v4_168h/` (`run_id = v4_run_1796971295642423523`, `pulse_seq = 2274`, `seal_ts = 1797107737781973052`, `2026-12-12 20:35:37 UTC`, `elapsed_h = 37.9006 h`, `Micro64 / Tier500 / Control2000`; `174` registros post-sello `EndOfStreamMtm` descartados limpiamente para evitar doble conteo con `open_positions`; `bad_lines: partial = 0, corrupt = 0`).
  - **Dataset B (`B14H`, V4.1 con `VolCap <= 120` activo)**: `data_local/audit_v41_14h/vault_v4_168h/` (`run_id = v4_run_1797120496409377881`, `pulse_seq = 857`, `seal_ts = 1797171917379698727`, `2026-12-13 14:25:17 UTC`, `elapsed_h = 14.2836 h`, `Tier100 / Tier200 / Tier1000 / Tier2000`; `discarded_gt_seal = 0`, `partial = 0`, `corrupt = 0`, `100.00%` `mid_e8` en `regime_1m.jsonl`).
- **`[COUNTERFACTUAL_IN_SAMPLE_A38H]`**: Selección y ranking estricto sobre Dataset A (`37.90 h`, normalizado sobre `B1: sigma_60s <= 120`) usando únicamente sus restricciones 1–3.
- **`[COUNTERFACTUAL_OOS_B14H]`**: Evaluación congelada sobre Dataset B (`14.28 h`, `VolCap <= 120` nativo) de las reglas seleccionadas en A, sin re-calibrar umbrales ni usar listas negras de símbolos.
- **`[REVERSE_OOS_B14H_TO_A38H]`**: Selección y ranking estricto sobre Dataset B y evaluación congelada inversa sobre Dataset A (`B1`).
- **Inmunidad 0 Look-Ahead**: Toda evaluación en una entrada con `eval_ts_ns` (`signal_ts_ns` en trades cerrados, `entry_ts_ns` en posiciones abiertas) indexa `regime_1m.jsonl` mediante `bisect_left(ts_keys, eval_ts_ns) - 1`, garantizando estrictamente **`ts_obs < eval_ts_ns`**. En `A38H`, los precios 1m dispersos solo consumen fills/cierres/funding/liquidaciones con `obs_ts <= ts_pulse < eval_ts_ns`. En todos los casos las posiciones abiertas críticas (`2` `EDENUSDT Short` abiertas `-$8.75` c/u = `-$17.50` en `B14H`) se reportan separando **(a) solo cierres realizados (`dReal$`)** de **(b) MTM completo al sello (`dMTM$`)** sin inventar cierres futuros.

### 1.2 Breakeven Asimétrico `169.7x` y Normalización `B0 -> B1 (sigma_60s <= 120)`

En aislado `5x` bajo comisión VIP-0 (`2.0 bps` Maker × 2 por `TakeProfitSv` vs `-1945.0 bps` margen perdido + comisiones de entrada/liquidación ≈ `-2002.5 bps` teóricos por `IsolatedLiquidation`, con `mean_net_tp = +11.80 bps` en B14H), la razón teórica de breakeven es:
$$\text{BE}_{\text{VIP0-5x}} = \frac{2002.5\text{ bps}}{11.80\text{ bps/WIN}} = 169.70\times$$
Empíricamente en `M1_CycleV1 + M4_CycleV1`: `A38H` registró `TP = +11.94 bps` vs `Liq = -1851.13 bps` (`155.01x`, por `3` liquidaciones parciales); `B14H` registró `TP = +11.72 bps` vs `Liq = -2001.90 bps` (`170.83x`).

| Corte / Universo `[EMPIRICAL_BASELINE]` | `TP_n` (`TP$`) | `Cat_n` (`Cat$`) | `CritOpen` | `Real$` | `Open$` | `MTM$` |
|---|---:|---:|---:|---:|---:|---:|
| **`A38H Cycle B0` (raw sin `VolCap`)** | `3,819` (`+$636.31`) | `25` (`-$211.45`) | `0` | `+$423.68` | `-$255.22` | `+$168.46` |
| **`A38H Cycle B1` (`sigma_60s <= 120`)** | `3,179` (`+$533.26`) | **`11` (`-$46.07`)** | `0` | `+$486.02` | `-$255.22` | **`+$230.80`** |
| `A38H Ref B0` (raw) -> `B1` (`sig60<=120`) | `4,926 -> 4,196` | `75 -> 57` (`-$654.75 -> -$405.59`) | `0` | `+$96.13 -> +$240.97` | `-$135.79` | `-$39.66 -> +$105.18` |
| `A38H M3_Ref B1` (`STANDARD_12`) | `262` (`+$58.32`) | `0` (`+$0.00`) | `0` | `+$57.87` | `-$8.86` | `+$49.01` |
| **`B14H Cycle B1` (nativo `VolCap<=120`)** | `1,503` (`+$245.95`) | **`12` (`-$196.28`)** | **`2` (`-$17.50`)** | `+$48.98` | `-$200.70` | **`-$151.71`** |
| `B14H Ref B0` (raw) -> `B1` (`sig60<=120`) | `2,334 -> 1,786` | `36 -> 28` (`-$372.97 -> -$355.92`) | `0` | `-$30.11 -> -$77.28` | `-$174.88` | `-$204.99 -> -$252.16` |
| `B14H M3_CycleV1 B1` (nativo `VolCap<=120`) | `117` (`+$24.11`) | `0` (`+$0.00`) | `0` | `+$23.94` | `-$18.05` | `+$5.88` |

> [!IMPORTANT]
> **Asimetría estructural crítica descubierta tras `B0 -> B1`**: En `A38H` (`37.90 h`), aplicar `B1 (sigma_60s <= 120)` ya elimina `14/25` liquidaciones (`-$165.38`, elevando `MTM` de `+$168.46` a `+$230.80`) y deja **solo `$46.07` en `11` liquidaciones residuales frente a `$533.26` en `3,179` TPs (`8.64%` del ingreso de TPs)**. Por tanto, en `A38H` cualquier filtro pre-entrada que sacrifique `> 8.6%` de TPs sin capturar grandes posiciones abiertas rojas destruye más PnL en TPs que lo que queda disponible en liquidaciones. En `B14H` (`14.28 h`), en cambio, `EDENUSDT` filtró `-$196.28` en `12` liquidaciones + `-$17.50` abiertas frente a `$245.95` en TPs (`86.9%`), generando una ilusión in-sample en `B14H` que colapsa en validación cruzada inversa sobre `A38H`.

---

## 2. Familia 0 — Anatomía Unificada de las `25` Fugas Post-`B1` (`52.2 h` Combinadas) `[EMPIRICAL_BASELINE]`

Todos los `25` episodios (`11` `IsolatedLiquidation` en `A38H` + `12` `IsolatedLiquidation` cerradas en `B14H` + `2` `EDENUSDT` abiertas críticas en `B14H`, con `sig60_entry <= 120` en `latest_state.json`; nota: para las `2` abiertas de `B14H`, el pulso 1m previo `13:03:17` marcaba `154.6`, cayendo `<= 120` [`113.7` confirmado en `M1_Ref`] al segundo del fill `13:04:17`):

| `DS` | `Arm` | `Tier` | `Symbol` | `Side` | `Entry UTC` | `Hold_m` | `FR` | `Not$` | `Net$` | `sig60` | `M60` | `M120` | `RMS` | `Z_RMS` | `SpByb` | `\|r15\|` | `rng30` | `rng60` | `sig1h` | `JR1h` | `SER30` | `PLiq` | `PrevLq` | `Gap150` |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A38H` | `M4_CycV1` | `Control2000` | `EDENUSDT` | `Long` | `2026-12-11 11:09:20` | `590.9` | `0.100` | `65.41` | `-13.10` | `85.5` | `118.2` | `132.2` | `637.0` | `0.62` | `2.8` | `234` | `1191` | `1191` | `626` | `0.36` | `-0.695` | `0.705` | `None` | `17.7m` |
| `A38H` | `M4_CycV1` | `Micro64` | `EDENUSDT` | `Long` | `2026-12-11 11:09:20` | `590.9` | `1.000` | `20.91` | `-4.19` | `85.5` | `118.2` | `132.2` | `637.0` | `0.62` | `2.8` | `234` | `1191` | `1191` | `626` | `0.36` | `-0.695` | `0.705` | `None` | `17.7m` |
| `A38H` | `M4_CycV1` | `Tier500` | `EDENUSDT` | `Long` | `2026-12-11 11:09:20` | `590.9` | `0.399` | `65.41` | `-13.10` | `85.5` | `118.2` | `132.2` | `637.0` | `0.62` | `2.8` | `234` | `1191` | `1191` | `626` | `0.36` | `-0.695` | `0.705` | `None` | `17.7m` |
| `A38H` | `M1_CycV1` | `Control2000` | `EDENUSDT` | `Long` | `2026-12-11 14:43:30` | `763.6` | `0.016` | `10.40` | `-2.08` | `78.1` | `88.0` | `106.2` | `691.6` | `0.57` | `7.1` | `368` | `630` | `777` | `486` | `0.21` | `+0.492` | `0.392` | `None` | `79.9m` |
| `A38H` | `M1_CycV1` | `Micro64` | `EDENUSDT` | `Long` | `2026-12-11 14:43:30` | `763.6` | `0.498` | `10.40` | `-2.08` | `78.1` | `88.0` | `106.2` | `691.6` | `0.57` | `7.1` | `368` | `630` | `777` | `486` | `0.21` | `+0.492` | `0.392` | `None` | `79.9m` |
| `A38H` | `M1_CycV1` | `Tier500` | `EDENUSDT` | `Long` | `2026-12-11 14:43:30` | `763.6` | `0.063` | `10.40` | `-2.08` | `78.1` | `88.0` | `106.2` | `691.6` | `0.57` | `7.1` | `368` | `630` | `777` | `486` | `0.21` | `+0.492` | `0.392` | `None` | `79.9m` |
| `A38H` | `M1_CycV1` | `Tier500` | `EDENUSDT` | `Short` | `2026-12-12 03:58:12` | `41.8` | `0.850` | `139.46` | `-1.82` | `43.0` | `100.6` | `117.5` | `347.8` | `1.14` | `1.3` | `0` | `0` | `0` | `0` | `0.00` | `+0.000` | `0.254` | `31.1m` | `787.6m` |
| `A38H` | `M1_CycV1` | `Micro64` | `EDENUSDT` | `Short` | `2026-12-12 04:03:28` | `38.4` | `0.241` | `5.06` | `-1.01` | `57.2` | `141.1` | `144.5` | `397.4` | `1.00` | `2.5` | `482` | `0` | `855` | `729` | `0.01` | `+0.000` | `0.318` | `36.4m` | `792.9m` |
| `A38H` | `M1_CycV1` | `Micro64` | `RIVERUSDT` | `Short` | `2026-12-12 06:38:22` | `130.9` | `1.000` | `20.94` | `-4.19` | `39.6` | `210.7` | `370.5` | `503.7` | `0.79` | `7.6` | `39` | `300` | `652` | `538` | `0.00` | `+0.431` | `0.455` | `68.7m` | `67.8m` |
| `A38H` | `M1_CycV1` | `Control2000` | `RIVERUSDT` | `Short` | `2026-12-12 08:24:58` | `46.7` | `0.009` | `6.01` | `-1.20` | `60.9` | `240.3` | `275.3` | `662.0` | `0.60` | `2.9` | `163` | `418` | `474` | `485` | `0.00` | `-0.095` | `0.413` | `1064.4m` | `16.3m` |
| `A38H` | `M1_CycV1` | `Tier500` | `RIVERUSDT` | `Short` | `2026-12-12 08:24:58` | `46.7` | `0.037` | `6.01` | `-1.20` | `60.9` | `240.3` | `275.3` | `662.0` | `0.60` | `2.9` | `163` | `418` | `474` | `485` | `0.00` | `-0.095` | `0.413` | `175.3m` | `16.3m` |
| `B14H` | `M4_CycV1` | `Tier1000` | `EDENUSDT` | `Short` | `2026-12-13 05:28:54` | `84.3` | `0.031` | `10.27` | `-2.06` | `68.7` | `136.2` | `266.6` | `797.9` | `0.50` | `4.8` | `97` | `953` | `1673` | `830` | `0.00` | `+0.271` | `0.660` | `None` | `15.6m` |
| `B14H` | `M4_CycV1` | `Tier2000` | `EDENUSDT` | `Short` | `2026-12-13 05:28:54` | `84.3` | `0.016` | `10.27` | `-2.06` | `68.7` | `136.2` | `266.6` | `797.9` | `0.50` | `4.8` | `97` | `953` | `1673` | `830` | `0.00` | `+0.271` | `0.660` | `None` | `15.6m` |
| `B14H` | `M1_CycV1` | `Tier100` | `EDENUSDT` | `Short` | `2026-12-13 05:53:50` | `125.5` | `0.008` | `0.26` | `-0.05` | `52.0` | `103.7` | `216.6` | `757.5` | `0.52` | `3.4` | `81` | `469` | `1470` | `789` | `0.01` | `+0.114` | `0.625` | `None` | `40.5m` |
| `B14H` | `M1_CycV1` | `Tier200` | `EDENUSDT` | `Short` | `2026-12-13 05:53:50` | `125.5` | `0.004` | `0.26` | `-0.05` | `52.0` | `103.7` | `216.6` | `757.5` | `0.52` | `3.4` | `81` | `469` | `1470` | `789` | `0.01` | `+0.114` | `0.625` | `None` | `40.5m` |
| `B14H` | `M4_CycV1` | `Tier100` | `EDENUSDT` | `Short` | `2026-12-13 05:53:50` | `125.5` | `0.008` | `0.26` | `-0.05` | `52.0` | `103.7` | `216.6` | `757.5` | `0.52` | `3.4` | `81` | `469` | `1470` | `789` | `0.01` | `+0.114` | `0.625` | `None` | `40.5m` |
| `B14H` | `M4_CycV1` | `Tier200` | `EDENUSDT` | `Short` | `2026-12-13 05:53:50` | `125.5` | `0.004` | `0.26` | `-0.05` | `52.0` | `103.7` | `216.6` | `757.5` | `0.52` | `3.4` | `81` | `469` | `1470` | `789` | `0.01` | `+0.114` | `0.625` | `None` | `40.5m` |
| `B14H` | `M1_CycV1` | `Tier100` | `EDENUSDT` | `Short` | `2026-12-13 11:36:49` | `148.8` | `1.000` | `32.73` | `-6.55` | `100.3` | `124.7` | `129.5` | `636.2` | `0.62` | `6.1` | `516` | `976` | `1173` | `590` | `0.00` | `-0.103` | `0.499` | `217.5m` | `91.5m` |
| `B14H` | `M1_CycV1` | `Tier1000` | `EDENUSDT` | `Short` | `2026-12-13 11:36:49` | `148.8` | `1.000` | `328.03` | `-65.66` | `100.3` | `124.7` | `129.5` | `636.2` | `0.62` | `6.1` | `516` | `976` | `1173` | `590` | `0.00` | `-0.103` | `0.499` | `None` | `91.5m` |
| `B14H` | `M1_CycV1` | `Tier200` | `EDENUSDT` | `Short` | `2026-12-13 11:36:49` | `148.8` | `1.000` | `65.57` | `-13.12` | `100.3` | `124.7` | `129.5` | `636.2` | `0.62` | `6.1` | `516` | `976` | `1173` | `590` | `0.00` | `-0.103` | `0.499` | `217.5m` | `91.5m` |
| `B14H` | `M1_CycV1` | `Tier2000` | `EDENUSDT` | `Short` | `2026-12-13 11:36:49` | `148.8` | `0.662` | `434.29` | `-86.94` | `100.3` | `124.7` | `129.5` | `636.2` | `0.62` | `6.1` | `516` | `976` | `1173` | `590` | `0.00` | `-0.103` | `0.499` | `None` | `91.5m` |
| `B14H` | `M4_CycV1` | `Tier100` | `EDENUSDT` | `Short` | `2026-12-13 11:36:49` | `148.8` | `1.000` | `32.73` | `-6.55` | `100.3` | `124.7` | `129.5` | `636.2` | `0.62` | `6.1` | `516` | `976` | `1173` | `590` | `0.00` | `-0.103` | `0.499` | `217.5m` | `91.5m` |
| `B14H` | `M4_CycV1` | `Tier200` | `EDENUSDT` | `Short` | `2026-12-13 11:36:49` | `148.8` | `1.000` | `65.57` | `-13.12` | `100.3` | `124.7` | `129.5` | `636.2` | `0.62` | `6.1` | `516` | `976` | `1173` | `590` | `0.00` | `-0.103` | `0.499` | `217.5m` | `91.5m` |
| `B14H` *(Open)* | `M4_CycV1` | `Tier1000` | `EDENUSDT` | `Short` | `2026-12-13 13:04:17` | `81.0` | `0.247` | `81.20` | `-8.75` | `<=120*` | `156.9` | `159.5` | `877.8` | `0.45` | `6.4` | `467` | `1281` | `1281` | `968` | `0.01` | `+0.100` | `0.687` | `371.0m` | `1.0m` |
| `B14H` *(Open)* | `M4_CycV1` | `Tier2000` | `EDENUSDT` | `Short` | `2026-12-13 13:04:17` | `81.0` | `0.124` | `81.20` | `-8.75` | `<=120*` | `156.9` | `159.5` | `877.8` | `0.45` | `6.4` | `467` | `1281` | `1281` | `968` | `0.01` | `+0.100` | `0.687` | `371.0m` | `1.0m` |

- **Techo físico teórico**: **`24/25` (`96.0%`)** tuvieron precursor de tormenta observable antes de entrar (`M_tau(120m) >= 120` en **`21/25` [`84.0%`]**, `sigma_1h_RMS >= 500` en **`23/25` [`92.0%`]**, o `Gap150 <= 120m` / `M120` / `RMS` combinados en **`24/25` [`96.0%`]**). Solo `1/25` (`A38H M1_CycleV1 Tier500 EDENUSDT Short`, `-$1.82`) entró con precursor bajo (`M120 = 117.5`, `RMS = 347.8`), aunque venía precedida `31.1m` antes por una liquidación previa en la misma moneda/tier.
- **Cisnes calmos (`44` posiciones abiertas rojas no críticas `< -$1.00`, `M120 < 60 & RMS < 250`)**: ejemplificados por `STRKUSDT Short` en `B14H` (`sig60 = 9.4`, `uPnL = -$30.59` en `Tier2000`, `515.1m`) y `ALGOUSDT Long` en `A38H` (`uPnL = -$49.72` en `Control2000`, `1,198.6m`), imposibles de capturar mediante filtros de choque sin bloquear el régimen normal.

---

## 3. Resultados Completos de las Familias 1, 2 y 3 (Sobre `B1: sigma_60s <= 120`) `[COUNTERFACTUAL]`

### 3.1 Familia 1 — Memoria de Choque (`M_tau`, `sigma_1h_RMS`, `EWMA`, Histéresis `sigma_60s`)

Barrido completo de `20` configuraciones `F1a_Mtau`, `5` `F1b_RMS`, `12` `F1b_EWMA` y `48` `F1c_Hyst` (`85` configuraciones en Familia 1, `100%` cobertura en A y B):

| Subfamilia & Regla | `A: Liq` | `A: TP_Sac%` | `A: dReal$` | `A: dMTM$` | `A: LR_$` | `A: ExEDRV$ (TP%)` | `A: M3%` | `B: Liq (CrOp)` | `B: TP_Sac%` | `B: dReal$` | `B: dMTM$` | `B: LR_$` | `B: ExEDRV$ (TP%)` | `B: M3%` | Estado 5 Restricciones |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `Mtau(30m)<=90` | `6/11` | `26.27%` | `-$106.32` | `-$65.02` | `0.24x` | `-$2.30 (0.83%)` | `0.00%` | `12/12 (0/2)` | `27.48%` | `+$132.01` | `+$160.59` | `3.32x` | `+$10.57 (1.25%)` | `0.00%` | `FAIL: LR, TP>10%, Ex, dMTM<=0` |
| `Mtau(30m)<=105` | `6/11` | `20.95%` | `-$82.86` | `-$41.56` | `0.29x` | `-$0.29 (0.36%)` | `0.00%` | `6/12 (0/2)` | `21.49%` | `+$140.49` | `+$169.07` | `4.07x` | `+$10.57 (1.25%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Mtau(30m)<=120` | `3/11` | `17.43%` | `-$93.36` | `-$52.06` | `0.04x` | `+$0.00 (0.00%)` | `0.00%` | `6/12 (0/2)` | `16.30%` | `+$151.36` | **`+$179.94`** | `5.16x` | `+$10.88 (0.63%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Mtau(30m)<=140` | `2/11` | `14.60%` | `-$77.82` | `-$77.82` | `0.03x` | `+$0.00 (0.00%)` | `0.00%` | `0/12 (0/2)` | `11.31%` | `-$27.17` | `+$1.42` | `0.64x` | `+$10.88 (0.63%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Mtau(30m)<=160` | `2/11` | `12.52%` | `-$69.51` | `-$69.51` | `0.03x` | `+$0.00 (0.00%)` | `0.00%` | `0/12 (0/2)` | `6.52%` | `-$16.24` | `-$16.24` | `0.00x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Mtau(60m)<=120` | `4/11` | `26.93%` | `-$130.66` | `-$89.36` | `0.05x` | `-$0.37 (0.48%)` | `0.00%` | `8/12 (0/2)` | `23.09%` | `+$137.18` | `+$165.76` | `3.63x` | `+$10.57 (1.25%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Mtau(120m)<=105` | `11/11` | `35.48%` | `-$131.52` | `-$90.22` | `0.26x` | `-$6.79 (2.32%)` | `0.00%` | `12/12 (0/2)` | `38.19%` | `+$114.90` | `+$143.48` | `2.62x` | `+$7.74 (3.13%)` | `0.00%` | `FAIL: LR, TP>10%, Ex, dMTM<=0` |
| `Mtau(180m)<=120` | `11/11` | `35.04%` | `-$134.44` | `-$93.14` | `0.25x` | `-$6.22 (2.03%)` | `0.00%` | `12/12 (0/2)` | `37.26%` | `+$116.80` | `+$145.38` | `2.69x` | `+$7.74 (3.13%)` | `0.00%` | `FAIL: LR, TP>10%, Ex, dMTM<=0` |
| `RMS_1h<=400` | `9/11` | `35.26%` | `-$143.45` | `-$102.15` | `0.23x` | `-$4.15 (0.95%)` | `0.00%` | `12/12 (0/2)` | `36.53%` | `+$111.80` | `+$148.73` | `2.53x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, Ex, dMTM<=0` |
| `RMS_1h<=500` | `9/11` | `32.81%` | `-$122.14` | `-$80.84` | `0.26x` | `+$0.00 (0.00%)` | `0.00%` | `12/12 (0/2)` | `32.00%` | `+$128.36` | `+$145.86` | `3.14x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `RMS_1h<=600` | `8/11` | `29.98%` | `-$110.99` | `-$69.70` | `0.26x` | `+$0.00 (0.00%)` | `0.00%` | `12/12 (0/2)` | `24.68%` | `+$147.38` | `+$164.88` | `4.37x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `RMS_1h<=700` / `<=800` | `0/11` | `18.97 / 16.70%` | `-$103.83 / -$88.63` | `-$103.83 / -$88.63` | `0.00x` | `+$0.00 (0.00%)` | `0.00%` | `6/12` / `0/12` | `21.89 / 14.04%` | `-$41.52 / -$26.45` | `-$24.02 / -$8.95` | `0.48 / 0.66x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `EWMA(15m)<=75` | `8/11` | `28.50%` | `-$106.46` | `-$65.16` | `0.27x` | `+$0.00 (0.00%)` | `0.00%` | `12/12 (0/2)` | `25.08%` | `+$147.63` | `+$165.13` | `4.39x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `EWMA(15m)<=90` | `0/11` | `14.16%` | `-$81.82` | `-$81.82` | `0.00x` | `+$0.00 (0.00%)` | `0.00%` | `8/12 (0/2)` | `17.37%` | `+$158.88` | **`+$176.38`** | `5.74x` | `+$0.00 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Hyst(120/90/15m)` | `9/11` | `26.27%` | `-$112.02` | `-$70.73` | `0.26x` | `-$0.37 (0.48%)` | `0.00%` | `8/12 (0/2)` | `25.22%` | `+$137.40` | `+$165.98` | `3.64x` | `+$10.57 (1.25%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |
| `Hyst(180/90/30m)` | `9/11` | `31.36%` | `-$115.42` | `-$74.12` | `0.27x` | `+$0.00 (0.00%)` | `0.00%` | `12/12 (0/2)` | `31.47%` | `+$130.76` | `+$159.34` | `3.26x` | `+$11.08 (0.00%)` | `0.00%` | `FAIL: LR, TP>10%, dMTM<=0` |

- **Resultado F1 (`0/85` aprueban)**: Toda la Familia 1 sufre un colapso de generalización entre `B14H` (`+$145..+$180`) y `A38H` (`-$41.56` a `-$118.31`, `LR = 0.00x..0.37x`, `TP_Sac = 10.88%..39.01%`). Incluso la mejor envolvente (`Mtau(30m)<=120`, `+$179.94` en `B14H`) pierde `-$52.06` (`LR = 0.04x`, `TP_Sac = 17.43%`) en `A38H`.

### 3.2 Familia 2 — Cuarentena Proactiva & Post-Evento (`POST_LIQ`, `DUAL_TRIGGER`, `PROACTIVE_MID_STORM`)

Barrido de `54` configuraciones `F2a` (`6` fijas + `48` `Q_CalmHyst`), `96` `F2b` (`6` `NearLiq` + `18` `DualS` + `18` `DualRMS` + `54` `DualFull`) y `29` `F2c` (`13` `Mid` + `16` `Bachelier-Lévy`):

| Regla / Ablación | `A: Liq` | `A: TP_Sac%` | `A: dReal$` | `A: dMTM$` | `A: LR_$` | `A: ExEDRV$ (TP%)` | `B: Liq (CrOp)` | `B: TP_Sac%` | `B: dReal$` | `B: dMTM$` | `B: LR_$` | `B: ExEDRV$ (TP%)` | Estado |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `Q_Fix1h_BOTH` vs `Q_Fix1h_ASYM` | `2/11` vs `0/11` | `1.35%` vs `0.66%` | `-$11.93` vs `-$6.51` | `-$11.93` vs `-$6.51` | `0.19x` vs `0.00x` | `$0.00` | `0/12` vs `0/12` | `2.26%` vs `0.53%` | `-$4.97` vs `-$0.48` | `-$4.97` vs `-$0.48` | `0.00x` | `$0.00` | `FAIL: LR, dMTM<=0` |
| `Q_Fix2h_BOTH` vs `Q_Fix2h_ASYM` | `2/11` vs `0/11` | `3.08%` vs `1.64%` | `-$20.41` vs `-$12.96` | `-$20.41` vs `-$12.96` | `0.12x` vs `0.00x` | `$0.00` | `0/12` vs `0/12` | `3.06%` vs `0.93%` | `-$8.31` vs `-$1.85` | `-$8.31` vs `-$1.85` | `0.00x` | `$0.00` | `FAIL: LR, dMTM<=0` |
| `Q_Fix4h_BOTH` vs `Q_Fix4h_ASYM` | `2/11` vs `0/11` | `8.62%` vs `5.98%` | `-$56.46` vs `-$28.97` | `-$56.46` vs `-$28.97` | `0.05x` vs `0.00x` | `$0.00` | `4/12` vs `4/12` | `10.11%` vs `5.99%` | `+$26.20` vs **`+$33.98`** | `+$26.20` vs **`+$33.98`** | `2.99x` vs `7.32x` | `$0.00` | `FAIL: LR, dMTM<=0` |
| `PL_ASYM_AllLq_sr75_t60` | `2/11` | `13.72%` | `-$76.56` | `-$33.95` | `0.04x` | `$0.00 (0.00%)` | `4/12 (0/2)` | `12.51%` | `+$14.45` | `+$31.95` | `2.28x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `PL_BOTH_AllLq_sr60_t60` | `2/11` | `14.75%` | `-$82.42` | `-$39.81` | `0.03x` | `$0.00 (0.00%)` | `4/12 (0/2)` | `12.51%` | `+$14.45` | `+$31.95` | `2.28x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `PL+NL_BOTH_sr60_t60` | `4/11` | `22.77%` | `-$108.38` | `-$64.46` | `0.06x` | `$0.00 (0.00%)` | `4/12 (0/2)` | `18.10%` | `-$6.62` | `+$30.31` | `1.23x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `PL+NL_ASYM_sr60_t60` | `4/11` | `22.59%` | `-$108.03` | `-$64.11` | `0.06x` | `$0.00 (0.00%)` | `4/12 (0/2)` | `18.10%` | `-$6.62` | `+$30.31` | `1.23x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `DUAL_S180+NL+PL_sr75_t60` | `9/11` | `36.49%` | `-$148.27` | `-$104.35` | `0.23x` | `$0.00 (0.00%)` | `12/12 (0/2)` | `41.18%` | `+$102.82` | `+$150.84` | `2.29x` | `+$11.08 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `DUAL_RMS650+NL+PL_sr75_t60` | `9/11` | `36.90%` | `-$149.83` | `-$105.91` | `0.22x` | `$0.00 (0.00%)` | `12/12 (0/2)` | `35.20%` | `+$118.98` | `+$155.91` | `2.76x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `DUAL_S180_R550_sr75_t60` | `9/11` | `37.15%` | `-$150.31` | `-$106.38` | `0.22x` | `$0.00 (0.00%)` | `12/12 (0/2)` | `41.18%` | `+$102.82` | `+$150.84` | `2.29x` | `+$11.08 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `F2c: rng60m<=1000` | `3/11` | `20.29%` | `-$66.40` | `-$66.40` | `0.31x` | `$0.00 (0.00%)` | `12/12 (0/2)` | `23.89%` | `+$156.22` | **`+$173.72`** | `5.33x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `F2c: sig1h_bar<=500` | `4/11` | `25.70%` | `-$101.61` | `-$101.61` | `0.25x` | `$0.00 (0.00%)` | `12/12 (0/2)` | `29.21%` | `+$130.91` | `+$148.41` | `3.27x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `F2c: JR>0.30&sig1h>400` | `3/11` | `5.88%` | `-$3.06` | `-$3.06` | `0.91x` | `$0.00 (0.00%)` | `0/12 (0/2)` | `1.33%` | `-$2.25` | `-$2.25` | `0.00x` | `$0.00 (0.00%)` | `FAIL: LR, dMTM<=0` |
| `F2c: SER_DIR(0.35)` vs `SER_SYM(0.35)` | `3/11` vs `6/11` | `6.79%` vs `12.02%` | `-$3.64` vs `-$25.61` | `-$3.64` vs `-$17.55` | `0.89x` vs `0.59x` | `-$0.30` vs `+$7.51` | `0/12` vs `0/12` | `5.79%` vs `11.58%` | `-$5.83` vs `-$18.70` | `-$5.83` vs `+$0.73` | `0.00x` | `-$0.31` vs `-$3.34` | `FAIL: LR, dMTM<=0` |
| `F2c: BL_SYM(P>=0.50,h=0m)` | `6/11` | `30.39%` | `-$114.84` | `-$106.77` | `0.24x` | `+$7.63 (0.71%)` | `12/12 (0/2)` | `26.68%` | `+$140.85` | `+$158.35` | `3.85x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |
| `F2c: BL_DIR(P>=0.65,h=30m)` vs `BL_SYM(P>=0.65,h=30m)` | `9/11` vs `9/11` | `39.16%` vs `40.52%` | `-$159.37` vs `-$172.04` | `-$115.45` vs `-$120.05` | `0.21x` vs `0.20x` | `-$1.00` vs `+$6.40` | `12/12` vs `12/12` | `34.13%` vs `35.20%` | `+$123.92` vs `+$118.98` | `+$160.85` vs `+$155.91` | `2.95x` vs `2.76x` | `$0.00 (0.00%)` | `FAIL: LR, TP>10%, dMTM<=0` |

- **Bidireccional (`BOTH`) vs Asimétrica (`ASYM`)**: En cuarentena post-liquidación pura, `ASYM` (lado liquidado estricto + lado opuesto libera tras `20m` calmos) **domina uniformemente** a `BOTH` en preservación de TPs (`TP_Sac`: `0.53%–5.99%` vs `2.26%–10.11%` en `B14H`; `0.66%–5.98%` vs `1.35%–8.62%` en `A38H` en ventanas fijas, y menor pérdida de MTM en todas las combinaciones `Q_CalmHyst`). Sin embargo, cuando el mercado de la moneda liquidada continúa en régimen de `range_30m > 300`, la regla `Q_CalmHyst` (`streak >= 30m`) mantiene la cuarentena cerrada durante horas (`TP_Sac = 12.51%–14.94%`), empeorando frente a `Q_Fix4h_ASYM`.
- **Proactiva (`PRE_STORM` / `DUAL_TRIGGER` / `PROACTIVE_MID_STORM`) vs Reactiva (`POST_LIQ`)**: Los sensores proactivos capturan `8/11`–`11/11` Liqs en `A38H` y `12/12` en `B14H`, mientras `POST_LIQ` pura captura solo `0..4/12` y `0..2/11`. No obstante, sobre `B1`, la tasa de falsas alarmas sobre TPs rentables es demasiado alta (`20%–49%` `TP_Sac` en ambos datasets), por lo que **ninguna variante proactiva ni reactiva de Familia 2 pasa las restricciones en Dataset A (`A38H`)**.
- **Vetos direccionales vs simétricos (`F2c`)**: `SER_DIR` y `Bachelier-Lévy DIR` reducen `TP_Sac` en `~1.4–5.3 pp` frente a `SYM`, pero con `M_cum` y cobertura parcial de barras 1m en `A38H`, ambos quedan muy lejos del filtro duro (`A38H dMTM <= -$3.64` en `SER_DIR` y `<= -$115.45` en `BL_DIR`).

### 3.3 Familia 3 — Higiene Invariante de Escala `AntiStub` (`c_stub in {150, 250, 350}` bps) + Acoplamiento `POST_LIQ`

Cohortes de verdaderos stubs (`fill_ratio < 0.15`, `age >= 30m`, `closed_qty == 0`, excluyendo los ya podados por Rust `0.15 * avg_win`): **`19`** elegibles en `A38H` (`exact_30m_cov = 11`, incluyendo `3` `TakeProfitSv` stubs: `ALGOUSDT` `Tier500/Control2000` y `NMRUSDT` `Tier500`) y **`11`** elegibles en `B14H` (`exact_30m_cov = 11`, `0` `TakeProfitSv` stubs, `6` stubs liquidados `EDENUSDT` con `cost >= 601.4 bps` y `5` stubs abiertos incl. `EDENUSDT Tier2000 -$8.75` con `cost_30m = 78.2 bps`):

| Regla `AntiStub` (`traj [t30, close]`) | `DS` | `Pruned` (`Liq / CrOp / TP_sac`) | `dReal$` | `dMTM$` | `Ex-ED/RV dMTM$` | `M3%` | Desglose por Tier (`dMTM$`) | Efecto Secundario Acoplado en `Q_CalmHyst(BOTH,60,90)` |
|---|---|---:|---:|---:|---:|---:|---|---|
| **`AntiStub(150bp)`** | `A38H` | `7` (`1/11 Liq, 0 CrOp, 3 TP`) | **`+$11.81`** | **`+$12.01`** | `-$0.48` (`0.18%`) | `0.00%` | `M64:+$0.00 T500:-$0.22 C2000:+$12.23` | `PL_arms 9->8`, `dMTM -40.91 -> -23.84` (`Liq 2->3`) |
| **`AntiStub(150bp)`** | `B14H` | `5` (`0/12 Liq, 1/2 CrOp, 0 TP`) | **`-$1.30`** | **`+$11.33`** | **`+$3.26`** (`0.00%`) | `0.00%` | `T100:+$0.00 T200:+$0.03 T1000:+$0.00 T2000:+$11.30` | `PL_arms 6->6`, `dMTM +31.95 -> +35.22` (`Liq 4->4`) |
| **`AntiStub(250bp)`** | `A38H` | `14` (`1/11 Liq, 0 CrOp, 3 TP`) | **`+$9.24`** | **`+$13.03`** | `-$0.47` (`0.18%`) | `0.00%` | `M64:+$0.01 T500:+$1.45 C2000:+$11.57` | `PL_arms 9->8`, `dMTM -40.91 -> -23.65` (`Liq 2->3`) |
| **`AntiStub(250bp)`** | `B14H` | `5` (`0/12 Liq, 1/2 CrOp, 0 TP`) | **`-$1.30`** | **`+$11.33`** | **`+$3.26`** (`0.00%`) | `0.00%` | `T100:+$0.00 T200:+$0.03 T1000:+$0.00 T2000:+$11.30` | `PL_arms 6->6`, `dMTM +31.95 -> +35.22` (`Liq 4->4`) |
| **`AntiStub(350bp)`** | `A38H` | `17` (`3/11 Liq, 0 CrOp, 3 TP`) | **`+$11.06`** | **`+$15.91`** | `-$0.63` (`0.18%`) | `0.00%` | `M64:-$0.05 T500:+$2.75 C2000:+$13.20` | `PL_arms 9->7`, `dMTM -40.91 -> +4.55` (`Liq 2->4`) |
| **`AntiStub(350bp)`** | `B14H` | `5` (`0/12 Liq, 1/2 CrOp, 0 TP`) | **`-$1.30`** | **`+$11.33`** | **`+$3.26`** (`0.00%`) | `0.00%` | `T100:+$0.00 T200:+$0.03 T1000:+$0.00 T2000:+$11.30` | `PL_arms 6->6`, `dMTM +31.95 -> +35.22` (`Liq 4->4`) |
| `AntiStub(Uncond)` *(ref)* | `A38H` | `19` (`5/11 Liq, 0 CrOp, 3 TP`) | `+$9.75` | `+$14.60` | `-$0.63` (`0.18%`) | `0.00%` | `M64:-$0.05 T500:+$2.68 C2000:+$11.96` | `PL_arms 9->5`, `dMTM -40.91 -> +3.43` (`Liq 2->6`) |
| `AntiStub(Uncond)` *(ref)* | `B14H` | `11` (`6/12 Liq, 1/2 CrOp, 0 TP`) | `+$1.50` | `+$14.13` | `+$3.26` (`0.00%`) | `0.00%` | `T100:+$0.07 T200:+$0.11 T1000:+$1.33 T2000:+$12.63` | **`PL_arms 6->0`**, `dMTM +31.95 -> +14.13` (`Liq 4->6`: pierde aviso polvo `$0.26`) |

> [!NOTE]
> **Hallazgo clave sobre `AntiStub` (`c_stub` vs polvo `$0.26`)**:
> 1. **En `B14H`**, los `6` stubs liquidados (`EDENUSDT 05:28 & 05:53`, incluidos los polvos de `$0.26`) ya acumulaban excursión adversa `>= 601.4 bps` a los `30 m` (y nunca regresaron por debajo de `601.4 bps`), por lo que `c_stub in {150, 250, 350}` bps poda **`0/6` stubs liquidados**, **pero SÍ poda `1/2` posición abierta crítica (`EDENUSDT Tier2000 -$8.75`, `not=$81.20`, `cost_30m = 78.2 bps`) y `4` stubs abiertos en `Ex-ED/RV` (`+$3.26`)**, sumando **`dReal = -$1.30`** y **`dMTM = +$11.33`** con **`0` TPs sacrificados (`0.00%`)**.
> 2. **En `A38H`**, `c_stub = 150..350 bps` SÍ sacrifica `3` TPs reales sobre `3,179` (`0.09%`: `ALGOUSDT` Tier500/Control2000 y `NMRUSDT` Tier500, `-$0.48` a `-$0.63` en `Ex-ED/RV`), muy por debajo del tope duro (`2.0%` y `-$1.00`), mientras rescata `1/11`–`3/11` liquidaciones (`+$12.01` a `+$15.91` `dMTM$`, `LR = 22.21x–28.62x`).
> 3. **Efecto secundario acoplado en `POST_LIQ`**: Si se usara `AntiStub(Uncond)` (eliminando todo tope de costo) en `B14H`, al podar el polvo `$0.26` de `05:53` desaparecen las `6` liquidaciones de stubs — pero con ello también se apagan las **`6->0` activaciones `POST_LIQ`**, impidiendo que `POST_LIQ` detenga las `4` liquidaciones de clip completo (`$6.55`/`$13.12`) de `11:36` (`PL_only +$31.95 -> PL+AS +$14.13`). En cambio, con `c_stub = 150..350 bps` esa falsa interacción negativa no ocurre (`PL_arms 6->6`).

---

## 4. Familia 4 — Frontera de Pareto, Filtro Duro, Validación Cruzada `A <-> B`, `LOSO`, Tiers y Bootstrap `1h`

De **`M_lab = 391`** configuraciones totales evaluadas (`268` en F1/F2/F3 + `123` combinaciones ortogonales en F4):
- **`Pass_A (restricciones 1–3 + dMTM>0 en A38H)`**: `7 / 391`
- **`Pass_B (restricciones 1–3 + dMTM>0 en B14H)`**: `12 / 391`
- **`Pass_ALL_5_CONSTRAINTS` (cumplen simultáneamente las 5 restricciones duras con parámetros congelados)**: **`7 / 391`** (todas de nivel oro `TP_Sac <= 5.0%`!).

### 4.1 Validación Cruzada Congelada Bidireccional (`A -> B` y `B -> A`)

| Dirección Cross-Validation | Candidato Seleccionado en Train (Top 5) | Train (`Liq`, `TP_Sac%`, `dMTM$`, `LR_$`) | OOS Congelado (`Liq`, `CrOp`, `TP_Sac%`, `dMTM$`, `LR_$`, `ExEDRV$`) | Cumple 5 Restricciones? |
|---|---|---|---|---|
| `A38H -> B14H` (`#1`) | **`AntiStub(350bp)`** | `3/11`, `0.09%`, `+$15.91`, `28.62x` | `0/12`, `1/2`, `0.00%`, **`+$11.33`**, `>999(0TP)`, `+$3.26` | **`PASS_ALL_5 [GOLD]`** |
| `A38H -> B14H` (`#2`) | `AntiStub(Uncond)` *(ref)* | `5/11`, `0.09%`, `+$14.60`, `26.08x` | `6/12`, `1/2`, `0.00%`, **`+$14.13`**, `>999(0TP)`, `+$3.26` | **`PASS_ALL_5 [GOLD]`** |
| `A38H -> B14H` (`#3`) | **`AntiStub(250bp)`** | `1/11`, `0.09%`, `+$13.03`, `22.21x` | `0/12`, `1/2`, `0.00%`, **`+$11.33`**, `>999(0TP)`, `+$3.26` | **`PASS_ALL_5 [GOLD]`** |
| `A38H -> B14H` (`#4`) | `Q_Fix1h_ASYM + AS(350)` | `3/11`, `0.44%`, `+$12.27`, `3.55x` | `0/12`, `1/2`, `0.53%`, `+$10.85`, `16.76x`, `+$3.26` | **`PASS_ALL_5 [GOLD]`** |
| `A38H -> B14H` (`#5`) | **`AntiStub(150bp)`** | `1/11`, `0.09%`, `+$12.01`, `24.24x` | `0/12`, `1/2`, `0.00%`, **`+$11.33`**, `>999(0TP)`, `+$3.26` | **`PASS_ALL_5 [GOLD]`** |
| `B14H -> A38H` (`#1`) | `Q_Fix4h_ASYM + AS(150)` | `4/12`, `1/2`, `5.99%`, `+$45.32`, `8.83x` | `1/11`, `0/0`, `5.73%`, **`-$14.06`**, `0.47x`, `-$0.48` | **`FAIL: LR<=1, dMTM<=0`** |
| `B14H -> A38H` (`#2`) | `Q_Fix4h_ASYM + AS(250)` | `4/12`, `1/2`, `5.99%`, `+$45.32`, `8.83x` | `1/11`, `0/0`, `5.73%`, **`-$13.04`**, `0.43x`, `-$0.47` | **`FAIL: LR<=1, dMTM<=0`** |
| `B14H -> A38H` (`#3`) | `Q_Fix4h_ASYM + AS(350)` | `4/12`, `1/2`, `5.99%`, `+$45.32`, `8.83x` | `3/11`, `0/0`, `4.37%`, **`-$1.19`**, `0.84x`, `-$0.63` | **`FAIL: LR<=1, dMTM<=0`** |
| `B14H -> A38H` (`#4`) | `JR>0.50&sig1h>400 + Q_Fix4h_ASYM + AS(150)` | `4/12`, `1/2`, `5.99%`, `+$45.32`, `8.83x` | `1/11`, `0/0`, `6.32%`, **`-$15.36`**, `0.45x`, `-$0.48` | **`FAIL: LR<=1, dMTM<=0`** |
| `B14H -> A38H` (`#5`) | `Q_Fix4h_ASYM` | `4/12`, `0/2`, `5.99%`, `+$33.98`, `7.32x` | `0/11`, `0/0`, `5.98%`, **`-$28.97`**, `0.00x`, `+$0.00` | **`FAIL: LR<=1, dMTM<=0`** |

*(Nota: En `B14H -> A38H`, `AntiStub(Uncond)` fue el `#6` en `B14H` y el primer candidato en pasar OOS inverso `A38H`, seguido por `AntiStub(350/250/150bp)`.)*

### 4.2 Frontera de Pareto (`Liq_Avoided%` / `dMTM$` vs `TP_Sac%`)

- **Frontera de Pareto `A38H` (`1` punto no dominado)**:
  1. `TP_Sac = 0.09%`, `Liq = 3/11 (27.3%)`, `dMTM = +$15.91`, `Ex-ED/RV = -$0.63` -> **`AntiStub(350bp)`** *(domina a cualquier regla de F1/F2 en `A38H`!)*.
- **Frontera de Pareto `B14H` (`3` puntos no dominados)**:
  1. `TP_Sac = 0.00%`, `Liq = 6/12 (50.0%)`, `dMTM = +$14.13`, `Ex-ED/RV = +$3.26` -> `AntiStub(Uncond)`
  2. `TP_Sac = 5.99%`, `Liq = 4/12 (33.3%)`, `dMTM = +$45.32`, `Ex-ED/RV = +$3.26` -> `Q_Fix4h_ASYM + AS(150)` *(falsado en A38H)*
  3. `TP_Sac = 16.30%`, `Liq = 6/12 (50.0%)`, `dMTM = +$179.94`, `Ex-ED/RV = +$10.88` -> `Mtau(30m)<=120` *(falsado en A38H)*

### 4.3 Top 5 Candidatos Globales (`Pass_ALL_5`), Estabilidad por Tier, `LOSO` y Bootstrap `1h` (`B = 1,000`)

Todos los `7` candidatos sobrevivientes son variantes de **`AntiStub`** (`4` puras + `3` combinadas con `Q_Fix1h_ASYM`, donde `Q_Fix1h_ASYM` es estrictamente dominado porque resta `-$3.64` a `-$6.51` en `A38H` y `-$0.48` en `B14H`):

| Rank | Candidato (`[GOLD <= 5%]`) | `A38H` (`Lq`, `TP%`, `ExED%`, `M3%`, `dR$`, `dM$`, `LR`) | `B14H` (`Lq`, `CrOp`, `TP%`, `ExED%`, `M3%`, `dR$`, `dM$`, `LR`) | `Control2000` / `Tier2000` `dMTM$` | `LOSO Ex-EDEN` (`A` / `B`) | `Boot COMBINED (53x1h)` `95% CI` / `t_boot` / `t_nw` |
|---:|---|---|---|---|---|---|
| `1` | `AntiStub(Uncond)` *(ref)* | `5/11`, `0.09%`, `0.18%`, `0.00%`, `+$9.75`, `+$14.60`, `26.08x` | `6/12`, `1/2`, `0.00%`, `0.00%`, `0.00%`, `+$1.50`, `+$14.13`, `>999(0TP)` | `+$11.96` / `+$12.63` | `+$0.69` / `+$3.26` | `+$28.73`, `[+$7.13, +$55.82]`, `+2.21`, `+2.51` |
| **`2`** | **`AntiStub(350bp)`** | `3/11`, `0.09%`, `0.18%`, `0.00%`, `+$11.06`, **`+$15.91`**, `28.62x` | `0/12`, `1/2`, `0.00%`, `0.00%`, `0.00%`, `-$1.30`, **`+$11.33`**, `>999(0TP)` | **`+$13.20` / `+$11.30`** | `-$0.63` / `+$3.26` | `+$27.24`, `[+$3.63, +$57.30]`, `+1.94`, `+2.19` |
| **`3`** | **`AntiStub(250bp)`** | `1/11`, `0.09%`, `0.18%`, `0.00%`, `+$9.24`, `+$13.03`, `22.21x` | `0/12`, `1/2`, `0.00%`, `0.00%`, `0.00%`, `-$1.30`, `+$11.33`, `>999(0TP)` | `+$11.57` / `+$11.30` | `-$0.47` / `+$3.26` | `+$24.37`, `[+$2.16, +$54.39]`, `+1.76`, `+1.94` |
| **`4`** | **`AntiStub(150bp)`** | `1/11`, `0.09%`, `0.18%`, `0.00%`, `+$11.81`, `+$12.01`, `24.24x` | `0/12`, `1/2`, `0.00%`, `0.00%`, `0.00%`, `-$1.30`, `+$11.33`, `>999(0TP)` | `+$12.23` / `+$11.30` | `-$0.48` / `+$3.26` | `+$23.34`, `[+$0.84, +$55.33]`, `+1.60`, `+1.73` |
| `5` | `Q_Fix1h_ASYM + AS(350)` | `3/11`, `0.44%`, `0.18%`, `0.00%`, `+$7.42`, `+$12.27`, `3.55x` | `0/12`, `1/2`, `0.53%`, `0.00%`, `0.00%`, `-$1.79`, `+$10.85`, `16.76x` | `+$10.19` / `+$11.30` | `-$4.18` / `+$3.26` | `+$23.12`, `[-$2.28, +$53.64]`, `+1.58`, `+1.71` |

- **Control `M1_Ref + M4_Ref` (`B1`)**: `AntiStub(350bp)` también es positivo en `Ref_B1` en ambos datasets (`+$5.60`, `6/57` Emg en `A38H`; `+$17.42`, `2/28` Emg en `B14H`).
- **Bootstrap y Significancia Estadística vs `t_crit = 4.1691`**: Aunque los cuatro candidatos `AntiStub` tienen intervalo de confianza `95%` combinado **estrictamente positivo** (`[+$3.63, +$57.30]` en `AntiStub(350bp)`), sus estadísticos `t_boot = +1.60..+2.21` y `t_nw = +1.73..+2.51` quedan por debajo de `t_crit = 4.1691` (`M_cum = 327`, y `4.3450` ajustado a `327 + 391 = 718`) en `52.2 h` combinadas por el tamaño de muestra reducido de eventos stub (`17 + 5 = 22` episodios).

---

## 5. Evidencia Cruda Verbatim, `--self-test` y Determinismo `SHA-256`

```text
[PASS] 1. Strict look-ahead immunity (ts_obs < entry_ts_ns, bisect_left - 1)
[PASS] 2. erfcx(1e6/1e100) & Bachelier-Levy extreme overflow/NaN stability
[PASS] 3. M_tau exponential decay, sigma_1h_RMS->Z_liq_RMS, EWMA half-life=0.5
[PASS] 4. Closed-form RV/BV/JR/SER (linear SER=+1.0, single jump JR>0.99)
[PASS] 5. POST_LIQ Q_CalmHyst FSM (30m floor, tau_eff pause, ASYM 20m, 48h 2x, drain-only)
[PASS] 6. DUAL_TRIGGER causal near_liq_ts detection (dist_liq <= 10.0%)
[PASS] 7. Scale-invariant AntiStub cap max(0.15*avg_win, c_stub*notional) scaling
[PASS] 8. LR_$ conservation, dMTM = dReal + open_saved & non-double-counting
[PASS] 9. t_crit_holm (170->4.0175, 327->4.1691) & deterministic bootstrap seed
[PASS] 10. AST zero-network imports & zero-symbol-blacklist compliance
SELF-TEST RESULT: 10/10 PASS
SHA256_RUN1=4D33AE81BDA9F30CAB12959FF2944ABEFE8A8077276A21EF7BE30D11D74E5815
SHA256_RUN2=4D33AE81BDA9F30CAB12959FF2944ABEFE8A8077276A21EF7BE30D11D74E5815
DETERMINISM_OK=1
```

Extracto crudo verbatim de salida estándar (`lab_v42_antiliq_quarantine.py`):

```text
--- [EMPIRICAL_BASELINE] B0 -> B1 (sigma_60s <= 120) NORMALIZATION ---
  A38H Cycle B0 (raw)                 | TP=3819 (+$636.31) | Cat=25 (-$211.45) | CritOp=0 | Real=+$423.68 | Open=-$255.22 | MTM=+$168.46
  A38H Cycle B1 (sig60<=120)          | TP=3179 (+$533.26) | Cat=11 (-$46.07) | CritOp=0 | Real=+$486.02 | Open=-$255.22 | MTM=+$230.80
  B14H Cycle B1 (native VolCap<=120)  | TP=1503 (+$245.95) | Cat=12 (-$196.28) | CritOp=2 | Real=+$48.98 | Open=-$200.70 | MTM=-$151.71
  Breakeven VIP-0 5x: Theo=-2002.5bp/11.80bp=169.70x | A38H_emp: TP=11.94bp Liq=-1851.13bp (155.01x) | B14H_emp: TP=11.72bp Liq=-2001.90bp (170.83x)
  Physical Ceiling: total=25 | M120>=120=21 (84.0%) | RMS>=500=23 (92.0%) | ShockPrecursor(M120|RMS|Gap150<=120m)=24/25 (96.0%) | AnyStorm=24/25 (96.0%) | CalmOpenNonCritRed=44
--- FAMILIA 4: PARETO, HARD CONSTRAINTS & FROZEN CROSS-VALIDATION (M_lab=391, M_cum_live=327) ---
  Hard-Filter Counts: Total=391 | Pass_A(1..3+pos)=7 | Pass_B(1..3+pos)=12 | Pass_ALL_5_CONSTRAINTS=7
  [GLOBAL PASS_ALL_5 TOP CANDIDATES] count=7:
    AntiStub(Uncond)                           [GOLD<=5%] | A: Lq=5/11 TP= 0.09% Ex=0.18%(-$0.63) M3=0.00% dR=+$9.75 dM=+$14.60 LR=26.08x | B: Lq=6/12 Cr=1/2 TP= 0.00% Ex=0.00%(+$3.26) M3=0.00% dR=+$1.50 dM=+$14.13 LR=>999(0TP)
    AntiStub(350bp)                            [GOLD<=5%] | A: Lq=3/11 TP= 0.09% Ex=0.18%(-$0.63) M3=0.00% dR=+$11.06 dM=+$15.91 LR=28.62x | B: Lq=0/12 Cr=1/2 TP= 0.00% Ex=0.00%(+$3.26) M3=0.00% dR=-$1.30 dM=+$11.33 LR=>999(0TP)
    AntiStub(250bp)                            [GOLD<=5%] | A: Lq=1/11 TP= 0.09% Ex=0.18%(-$0.47) M3=0.00% dR=+$9.24 dM=+$13.03 LR=22.21x | B: Lq=0/12 Cr=1/2 TP= 0.00% Ex=0.00%(+$3.26) M3=0.00% dR=-$1.30 dM=+$11.33 LR=>999(0TP)
    AntiStub(150bp)                            [GOLD<=5%] | A: Lq=1/11 TP= 0.09% Ex=0.18%(-$0.48) M3=0.00% dR=+$11.81 dM=+$12.01 LR=24.24x | B: Lq=0/12 Cr=1/2 TP= 0.00% Ex=0.00%(+$3.26) M3=0.00% dR=-$1.30 dM=+$11.33 LR=>999(0TP)
```

---

## 6. Recomendación Binaria Honesta y Protocolo OOS Congelado para el Gate `72 h` (`martes 15-dic 21:08 CLT`)

1. **Veredicto binario inmediato sobre el motor vivo V4.1**: **`NO INTERVENIR EN CALIENTE`**. Ninguna regla de choque/cuarentena (`F1`/`F2`) sobrevive validación cruzada doble `A <-> B` bajo la restricción de no destrucción de WINs (`0/387` reglas no-`AntiStub` pasan las 5 restricciones). Cualquier adición apresurada de `M_tau`, `sigma_1h_RMS`, `range_60m`, `Bachelier-Lévy` o `Q_CalmHyst` destruiría WINs rentables cuando el régimen se normalice como en `A38H`.
2. **Candidato único congelado para evaluación OOS pura en el corte `72 h` (`martes 15-dic 21:08 CLT`)**: **`AntiStub(c_stub = 350 bps)`** (`max(0.15 * avg_win, 0.035 * filled_notional)`, con `250 bps` como respaldo conservador), manteniendo **`M_cum = 327` intacto** durante la corrida viva de `168 h`.
3. **Protocolo OOS congelado pre-registrado (`72 h`, `1` sola hipótesis principal)**:
   - Al sellar `data_local/audit_v41_72h/` el `martes 15-dic 21:08 CLT`, ejecutar el script **congelado sin editar** evaluando exactamente **`AntiStub(350bp)`** (única hipótesis primaria, evitando contaminar `M_cum = 327` con re-búsquedas).
   - **Criterios de promoción a V4.2**: (i) `dMTM_Cycle > 0`, (ii) `TP_Sac_ALL <= 1.0%`, (iii) `TP_Sac_Ex_EDRV <= 1.0%` y `dMTM_Ex_EDRV >= -$1.00`, (iv) estabilidad positiva en `Tier1000/Tier2000` y en `M3`, y (v) `95% CI` de bootstrap por bloques `1h` estrictamente positivo.
   - Si en `72 h` la acumulación de `VolCap <= 120` sigue dejando >15% de pérdidas concentradas en `EDENUSDT`-like sin compensación de ciclos `CycleFlush`, entonces re-evaluar una única hipótesis secundaria congelada (**`Mtau(30m)<=120`** vs **`rng60m<=1000`**) contabilizándola explícitamente en el nuevo presupuesto `M_cum` de V4.2.

---

### Conformidad SCAR-LOCK
- **Únicos 3 archivos tocados**: `scripts/research/lab_v42_antiliq_quarantine.py`, `DOCS/LAB_V42_ANTILIQ_QUARANTINE_REPORT.md` y `DOCS/INDEX.md` (`+1` fila).
- **`0` bytes modificados** en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` y scripts preexistentes de `scripts/research/`.
