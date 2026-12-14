# VORTEX-ALFA-4.1 — Auditoría Forense Completa (`14.28 h` / `pulse_seq = 857`, `36` Portafolios, `5,667` `post_close_update`)

> **Snapshot Sellado**: `data_local/audit_v41_14h/vault_v4_168h/` (`run_id = v4_run_1797120496409377881`, `pulse_seq = 857`, `seal_ts_ns = 1797171917379698727`, `2026-12-13 14:25:17 UTC` / `11:25:17 CLT`) | **Duración Exacta**: `14.2836 h` (`cycle_elapsed_h = 14.2835 h`, `T - 9.72 h` al desbloqueo `24.00 h` a las `21:08:16 CLT` / `2026-12-14 00:08:16 UTC`) | **Motor de Auditoría**: [`audit_v41_14h_forensic.py`](../scripts/research/audit_v41_14h_forensic.py) (`8/8 --self-test`, `SHA-256 = F4236251E51E9BDBCED334F9C9AE86E466B2BA4E245663F87E6F091BB493A9E8` en doble corrida) | **Múltiple Testing**: `M_cum_ref = 327` (`t_crit = 4.1691`) | **SCAR-LOCK**: `0` bytes modificados en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` ni scripts previos de `scripts/research/`.

---

## 1. Separación Epistémica, Metadatos del Snapshot Sellado y Resumen Ejecutivo

### 1.1 Reglas Epistémicas y Sello Anti-Sesgo de Copia en Vivo

- **`[EMPIRICAL_REAL_V41_14H]`**: Mediciones directas sobre el snapshot sellado en caliente filtrando todo registro a `ts <= latest_state.ts_ns` (`close_ts_ns` en `trades.jsonl`, `ts_ns` en `events.jsonl` y `regime_1m.jsonl`). Incluye los `5,667` eventos `post_close_update` continuos tick-a-tick, `markout_update`, `feeder_status`, `prune_action`, `liquidation`, `trades.jsonl`, `regime_1m.jsonl` y `latest_state.json`.
- **`[COUNTERFACTUAL_MODEL]`**: Simulaciones offline sobre trayectorias o entradas observadas (reglas de barrera `hit_maker_p8`, `hit_corr_m5_p15`, `hit_corr_m8_p15`, barridos `sigma_60s`, sensores causales multi-minuto sobre `mid_e8`, cuarentenas post-liquidación e higiene de stubs `AntiStub`). **Cero listas negras manuales por nombre de símbolo**; los cortes `Ex-EDEN`, `Ex-RIVER` y `Ex-ED/RV` son exclusivamente análisis diagnósticos *Leave-One-Symbol-Out* (LOSO).
- **Nota de reloj (`14.28 h` vs `14.22 h` del resumen previo)**: El arranque registrado en `run_id` ocurrió el `2026-12-13 00:08:16.409378 UTC` (`21:08:16 CLT` del `2026-12-12`). El snapshot se selló a `14:25:17.379699 UTC` (`11:25:17 CLT`), totalizando exactamente **`14.2836 h`** (`51,420.6 s` de ciclo, **`T - 9.72 h`** para las `24.00 h`), es decir, ~3.8 minutos posteriores a la lectura de tablero de `14.22 h` (`T - 9.78 h`).
- **Sello anti-copia en caliente**: En los `27` archivos JSONL (`9` brazos × `3` streams) se verificaron **`0` líneas parciales sin `\n`**, **`0` líneas corruptas** y **`0` registros posteriores a `latest_state.ts_ns` (`discarded_gt_seal = 0`)**.

### 1.2 Resumen Ejecutivo de los 4 Módulos Forenses

| Eje / Módulo | Clase Epistémica | Hallazgo Cuantitativo Central | Veredicto Binario |
|---|---|---|---|
| **Módulo 1: Integridad V4.1-A/B** | `[EMPIRICAL_REAL_V41_14H]` | `drift_e8 = 0` (`36/36`), reconciliación E8 viva exacta `residual_e8 = 0` (`36/36`), `echo_zero = 0`, `legacy_tokens = 0`, `mid_e8 = 100.00%`, `VWAP_PARTIAL_EXIT_ARTIFACT = 0.00%`, `TakeProfitSv <-> post_close_update = 100.00%`, `V1 == V2` exacto, `24/24` `Carve-Out`, `4` reconexiones feeder inocuas (`>= 26.76 min` de toda Liq/Emg). | **CHASSIS V4.1 ÍNTEGRO (`PASS`)** |
| **Módulo 2: Techos WIN (`5,667` PCU)** | `[EMPIRICAL_REAL_V41_14H]` + `[COUNTERFACTUAL_MODEL]` | `post_mfe` media `+120.70 bp` vs mediana `+44.58 bp` colapsa a `+31.50 bp` / `+21.88 bp` en `Ex-ED/RV` (`-73.9%`). En tick-a-tick, `[-5,+15]` barre `50.54%` (vs `64.5%–70.2%` Puente Browniano), pero bajo `slip = 2.0 bp` TODAS las reglas se vuelven negativas en `Ex-ED/RV` (`-0.73` a `-1.17 bp`) y el máximo `t_nw` global (`+2.37` con `slip=0`, `+0.55` con `slip=2`) queda muy por debajo de `t_crit = 4.1691`. | **`MANTENER TP_ESTANDAR`** |
| **Módulo 3: Autopsia `EDENUSDT` + `VolCap <= 120`** | `[EMPIRICAL_REAL_V41_14H]` + `[COUNTERFACTUAL_MODEL]` | `EDENUSDT` entró con `sigma_60s` instantánea `< 120` (`52.0 / 68.7 / 100.3 bp`) durante tendencias multi-minuto (`sigma_1h = 595..833 bp`); `AntiStub` (`15% * avg_win`) perdonó al stub `$0.26` de `Tier100/200` y el `2.º` salto ocurrió `217.5 m` después (`>> 30 m`). En contrafactual sin listas negras, `sigma_1h > 500` (`Z_liq_1h < 3.89`) o `range_60m > 1000` capturan `12/12` Liqs + `2` abiertas (`+$148.39..+$173.72` `dMTM`, neutros `$0.00` en `Ex-ED/RV`, bloqueando `23.9%–29.5%` TPs). | **V4.2 CANDIDATE SENSOR (`sigma_1h` / `range_60m`), NO PARCHEAR EN CALIENTE** |
| **Módulo 4: Pre-Desbloqueo `24.00 h`** | `[EMPIRICAL_REAL_V41_14H]` + `[COUNTERFACTUAL_MODEL]` | `24/24` portafolios `Cycle` proyectan `G_c >= 1.0% W_op` a las `24.00 h`; `16/24` llevan `liq_debt_e8 > 0` (`$2.05..$86.86`) que amortizarán antes de enviar a Bóveda; `0/24` proyectan flush inmediato a las `24.00 h` (`r_c_proj24 = 30.1%..63.3% > 15% / 10%`), entrando limpio en `WATCHING`. | **`DEJAR CORRER SIN TOCAR HASTA 24 h / 72 h`** |

---

## 2. Módulo 1 — Integridad Chasis V4.1-A/B, Parche `last_exit_px_e8`, Reconexiones y Matriz `9 × 4 = 36` `[EMPIRICAL_REAL_V41_14H]`

### 2.1 Auditoría de Cero Corrupción, Reconciliación Exacta `i128 E8` y Parche `last_exit_px_e8`

1. **Integridad de Streams y Cero Deriva Contable**:
   - `bad_lines`: `partial_tail = 0`, `corrupt = 0`, `discarded_gt_seal = 0` en los `27` archivos JSONL (`9` brazos × `3` streams).
   - `global_max_abs_drift_e8 = 0`, `max_trade_drift_e8 = 0` (`5,834` trades cerrados totales en los `9` brazos), `max_regime_drift_e8 = 0` (`857` pulsos × `9` brazos × `4` tiers).
   - Higiene V4.1: **`echo_zero = 0`** (sobre todos los `queue_abort`), **`bad_legacy_tokens = 0`** (cero ocurrencias de `M1CycleV3`, `M4CycleV3`, `CycleFlushV3`, `ARMED`, `DISARMED`, `entry_freeze`, `Micro64`, `Tier500`, `Control2000`, `r_min_pct`), **`mid_e8 = 107,982 / 107,982 (100.00%)`** en `regime_1m.jsonl`.
   - `trade_eq_bad = 0`: `100%` de los trades cumplen `gross_e8 - fee_in_e8 - fee_out_e8 - funding_e8 == net_e8`.

2. **Reconciliación Exacta `36/36` sobre Snapshot en Vivo (`165` Posiciones Abiertas)**:
   - **Nota contable crítica (`src/application/ablation_ledger.rs`)**: Al ser un snapshot *en vivo* (`165` posiciones abiertas, no EOF), `PortfolioLedger` descuenta de `wallet_e8` y `realized_net_e8` las comisiones de entrada abiertas (`open_fee_e8`), el funding ya liquidado sobre posiciones abiertas (`open_fund_e8`) y el PnL bruto ya realizado por salidas parciales de posiciones aún abiertas (`gross_diff_partial_e8`), mientras `trades.jsonl` registra cada trade solo al cierre completo.
   - Identidades verificadas **`36/36` con error exactamente `0` E8**:
     * `wallet_e8 + vault_locked_e8 - W0 == realized_net_e8`: **`36/36`** (`drift == 0`).
     * `wallet_e8 + vault_locked_e8 + unrealized_pnl_e8 == equity_mtm_e8`: **`36/36`** y `unrealized_pnl_e8 == sum(open_positions.upnl_e8)`: **`36/36`**.
     * `trades_closed == len(trades.jsonl)`: **`36/36`**.
     * `open_fund_e8 == sum(funding_settlement para open_positions)`: **`36/36`** exacto (`0` E8).
     * Reconciliación viva exacta `realized_net_e8 - sum(closed.net_e8) == gross_diff_partial_e8 - open_fee_e8 - open_fund_e8`: **`residual_e8 == 0` en `36/36` portafolios**.
   - Exactamente **`6` portafolios** tienen una posición aún abierta con cierre parcial previo contabilizado en `gross_diff_partial_e8`: `M3_Ref Tier2000` (`+$0.430300`), `M1_Ref Tier200/1000/2000` (`+$0.094320` c/u), `M4_Ref Tier2000` (`+$1.648200`), `M4_CycleV1 Tier2000` (`+$1.648200`) y `M4_CycleV2 Tier2000` (`+$1.648200`, clon idéntico de `V1`). En todos ellos, `residual_e8 == 0`.

3. **Verificación del Parche `last_exit_px_e8` (Eliminación del Artefacto VWAP)**:
   - Se detectaron **`1,430` trades cerrados** con múltiples fills de salida donde `exit_px_e8 != last_exit_px_e8`.
   - Paridad de referencia: **`0` discrepancias** (`mo_ref_mismatch = 0`, `pcu_ref_mismatch = 0`), confirmando que `100%` de `markout_update` y `post_close_update` anclaron `ref_px_e8 == last_exit_px_e8`.
   - Auditoría de artefactos extremos `|markout_1s_bps| > 2000`: **`0` ocurrencias** en todo el snapshot (`0.00%`). Máximo `|markout_1s_bps|` observado: **`93.82 bps`** en salidas parciales, **`35.01 bps`** en `IsolatedLiquidation`, y **`40.04 bps`** en `PruneEmergency`. **`VWAP_PARTIAL_EXIT_ARTIFACT = 0.00%`**.

4. **Paridad `TakeProfitSv <-> markout_update <-> post_close_update` y `V1 == V2`**:
   - Total `TakeProfitSv` cerrados: **`5,691`**.
   - Emparejados con `markout_update`: **`5,667`** (**`100.00%`** excluyendo los `24` en vuelo `<= 305 s`).
   - Emparejados con `post_close_update`: **`5,667`** (`completed = True`: `5,667`, `completed = False`: `0`, en vuelo `<= 305 s`: `24`, faltantes `> 305 s`: `0`, no-TP en `post_close_update`: `0`) -> **cobertura = `100.00%`** y **`0%` corrupción**.
   - **Paridad `V1 == V2` durante `LOCKED_24H`**: **`True`** bit-a-bit en `M3`, `M1` y `M4` (`trades_eq = True`, `events_eq = True`, `snaps_eq = True` exceptuando la etiqueta de brazo/variante).

### 2.2 Autopsia de las `4` Reconexiones del Feeder (`feeder_status`)

Los eventos `feeder_status` son idénticos en los `9` brazos (`all_9_arms_identical = True`). Todos los backoffs fueron de `1.0 s–2.0 s` y **la distancia mínima absoluta desde cualquiera de las 4 reconexiones hasta cualquier entrada o salida por `IsolatedLiquidation` o `PruneEmergency` fue de `26.76 min`** (`0` eventos catastróficos dentro de `±15 min`):

| # | Timestamp UTC (`CLT`) | Feed Afectado & Detalle | Ventana `HEALTH` Inmediata (`dt = 60 s`) vs Minuto Previo | Gap Estimado & Colisión (`±15 min`) |
|---:|---|---|---|---|
| `1` | `2026-12-13 00:16:14` (`21:16:14`) | `bybit_linear reconnect=1 backoff=1.0s` | `bybit_book = 24,675` (`411.2/s` vs `366.5/s` previo); `binance_bbo = 61,703` | `~1.0–2.4 s`. **`0` colisiones** (`n=0`). |
| `2` | `2026-12-13 05:00:58` (`02:00:58`) | `binance_bbo reconnects_bbo=1 reconnects_trade=0 backoff=1.0s` | Pico de mercado: `binance_bbo` saltó de `65,851` (`1,097.5/s`) a `279,971` (`4,666.1/s`, `4.25x`) y `binance_trade` de `6,560` a `53,425` (`8.1x`) | Seguida a los `6.40 s` por `#3`. **`0` Liqs/Emg** (`n=8` corresponden a entradas `EDENUSDT` de `M1/M4_Ref` a `+9.83 min` que cerraron en `TakeProfitSv` tras `MAE >= 300`). |
| `3` | `2026-12-13 05:01:04` (`02:01:04`) | `binance_bbo reconnects_bbo=2 reconnects_trade=0 backoff=2.0s` | Misma ventana `HEALTH @ 05:01:16` (`binance_bbo = 279,971`, luego `327,169` @ `05:02:16`; `binance_trade = 0` reconexiones) | Duración acumulada `#2+#3 ~9.4 s`. **`0` Liqs/Emg**. |
| `4` | `2026-12-13 13:38:51` (`10:38:51`) | `binance_bbo reconnects_bbo=3 reconnects_trade=0 backoff=1.0s` | `binance_bbo = 123,629` (`2,060.5/s` vs `1,755.6/s` previo); `bybit_book = 34,744` (`579.1/s`) | `~1.0–2.0 s`. **`0` colisiones** (`n=0`). |

### 2.3 Tabla Completa `9 × 4 = 36` Portafolios y Verificación `Liq-Debt Carve-Out`

En los `24` portafolios `Cycle`, **`G_c - Debt == G_raw` se cumple en `24/24` (`100%`)** (`carve_out_bad = 0`):

| Brazo | Tier | Wallet | Vault | uPnL | EqMTM | RealNet | Eq - W0 | Tr | WR% | Lq | Em | St | VolCap | ResE8 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M3_Ref` | `Tier100` | `$100.91` | `$0.00` | `-$0.53` | `$100.38` | `+$0.91` | `+$0.38` | `30` | `100.0` | `0` | `0` | `0` | `0` | `0` |
| `M3_Ref` | `Tier200` | `$201.80` | `$0.00` | `-$0.93` | `$200.86` | `+$1.80` | `+$0.86` | `30` | `100.0` | `0` | `0` | `0` | `0` | `0` |
| `M3_Ref` | `Tier1000` | `$1,007.87` | `$0.00` | `-$3.99` | `$1,003.88` | `+$7.87` | `+$3.88` | `32` | `93.8` | `0` | `0` | `2` | `0` | `0` |
| `M3_Ref` | `Tier2000` | `$2,013.37` | `$0.00` | `-$12.60` | `$2,000.77` | `+$13.37` | `+$0.77` | `29` | `93.1` | `0` | `0` | `2` | `0` | `0` |
| `M3_CycleV1` | `Tier100` | `$100.91` | `$0.00` | `-$0.53` | `$100.38` | `+$0.91` | `+$0.38` | `30` | `100.0` | `0` | `0` | `0` | `0` | `0` |
| `M3_CycleV1` | `Tier200` | `$201.80` | `$0.00` | `-$0.93` | `$200.86` | `+$1.80` | `+$0.86` | `30` | `100.0` | `0` | `0` | `0` | `0` | `0` |
| `M3_CycleV1` | `Tier1000` | `$1,007.87` | `$0.00` | `-$3.99` | `$1,003.88` | `+$7.87` | `+$3.88` | `32` | `93.8` | `0` | `0` | `2` | `0` | `0` |
| `M3_CycleV1` | `Tier2000` | `$2,013.37` | `$0.00` | `-$12.60` | `$2,000.77` | `+$13.37` | `+$0.77` | `29` | `93.1` | `0` | `0` | `2` | `0` | `0` |
| `M3_CycleV2` | `Tier100..2000` | *(idéntico V1)* | `$0.00` | *(= V1)* | *(= V1)* | *(= V1)* | *(= V1)* | *(=V1)* | *(=V1)* | `0` | `0` | *(=V1)* | `0` | `0` |
| `M1_Ref` | `Tier100` | `$95.61` | `$1.00` | `-$4.41` | `$92.21` | `-$3.39` | `-$7.79` | `343` | `98.0` | `0` | `6` | `1` | `0` | `0` |
| `M1_Ref` | `Tier200` | `$191.17` | `$2.02` | `-$8.55` | `$184.64` | `-$6.81` | `-$15.36` | `340` | `97.4` | `0` | `6` | `3` | `0` | `0` |
| `M1_Ref` | `Tier1000` | `$982.81` | `$0.00` | `-$29.59` | `$953.22` | `-$17.19` | `-$46.78` | `341` | `97.1` | `0` | `5` | `5` | `0` | `0` |
| `M1_Ref` | `Tier2000` | `$1,977.80` | `$0.00` | `-$52.57` | `$1,925.24` | `-$22.20` | `-$74.76` | `345` | `97.1` | `0` | `5` | `6` | `0` | `0` |
| `M1_CycleV1` | `Tier100` | `$100.24` | `$0.00` | `-$5.45` | `$94.79` | `+$0.24` | `-$5.21` | `218` | `98.6` | `2` | `0` | `2` | `44,318` | `0` |
| `M1_CycleV1` | `Tier200` | `$199.40` | `$0.00` | `-$10.59` | `$188.81` | `-$0.60` | `-$11.19` | `218` | `97.7` | `2` | `0` | `4` | `44,318` | `0` |
| `M1_CycleV1` | `Tier1000` | `$980.58` | `$0.00` | `-$32.27` | `$948.31` | `-$19.42` | `-$51.69` | `226` | `96.9` | `1` | `0` | `6` | `55,384` | `0` |
| `M1_CycleV1` | `Tier2000` | `$1,994.68` | `$0.00` | `-$55.23` | `$1,939.46` | `-$5.32` | `-$60.54` | `238` | `97.1` | `1` | `0` | `6` | `56,104` | `0` |
| `M1_CycleV2` | `Tier100..2000` | *(idéntico V1)* | `$0.00` | *(= V1)* | *(= V1)* | *(= V1)* | *(= V1)* | *(=V1)* | *(=V1)* | *(=V1)* | `0` | *(=V1)* | *(=V1)* | `0` |
| `M4_Ref` | `Tier100` | `$97.87` | `$1.01` | `-$2.52` | `$96.36` | `-$1.12` | `-$3.64` | `252` | `98.4` | `0` | `4` | `0` | `0` | `0` |
| `M4_Ref` | `Tier200` | `$196.53` | `$2.00` | `-$4.75` | `$193.78` | `-$1.47` | `-$6.22` | `252` | `97.6` | `0` | `4` | `2` | `0` | `0` |
| `M4_Ref` | `Tier1000` | `$994.45` | `$10.03` | `-$24.04` | `$980.44` | `+$4.48` | `-$19.56` | `264` | `96.6` | `0` | `3` | `6` | `0` | `0` |
| `M4_Ref` | `Tier2000` | `$2,018.41` | `$0.00` | `-$48.44` | `$1,969.96` | `+$18.41` | `-$30.04` | `262` | `96.6` | `0` | `3` | `6` | `0` | `0` |
| `M4_CycleV1` | `Tier100` | `$97.85` | `$0.00` | `-$2.52` | `$95.33` | `-$2.15` | `-$4.67` | `167` | `98.8` | `2` | `0` | `0` | `40,252` | `0` |
| `M4_CycleV1` | `Tier200` | `$194.91` | `$0.00` | `-$4.75` | `$190.17` | `-$5.09` | `-$9.83` | `167` | `97.6` | `2` | `0` | `2` | `40,252` | `0` |
| `M4_CycleV1` | `Tier1000` | `$1,030.37` | `$0.00` | `-$32.77` | `$997.59` | `+$30.37` | `-$2.41` | `157` | `96.2` | `1` | `0` | `5` | `51,554` | `0` |
| `M4_CycleV1` | `Tier2000` | `$2,051.63` | `$0.00` | `-$57.13` | `$1,994.50` | `+$51.63` | `-$5.50` | `154` | `96.1` | `1` | `0` | `5` | `51,554` | `0` |
| `M4_CycleV2` | `Tier100..2000` | *(idéntico V1)* | `$0.00` | *(= V1)* | *(= V1)* | *(= V1)* | *(= V1)* | *(=V1)* | *(=V1)* | *(=V1)* | `0` | *(=V1)* | *(=V1)* | `0` |

*(Los `12` portafolios `CycleV2` (`M3/M1/M4`) son bit-a-bit idénticos a `CycleV1` durante `LOCKED_24H`, completando los `36/36` portafolios verificados en `audit_v41_14h_forensic.py`.)*

---

## 3. Módulo 2 — Auditoría Real Tick-a-Tick de Techos de WIN (`post_close_update`, `5,667` Trayectorias) `[EMPIRICAL_REAL_V41_14H]` + `[COUNTERFACTUAL_MODEL]`

### 3.1 Radiografía de Distribuciones Continuas, Sesgo `EDEN`/`RIVER`, Saturación `16.0 bp` e Impuesto VIP-0

- **Saturación del techo `16.0 bps` y costo Maker VIP-0**: Sobre los `5,667` `TakeProfitSv` auditados, el **`67.35%` (`3,817/5,667`)** entró saturado en el techo (`tp_cur >= 15.95 bps`), con `mean_tp_cur = 14.39 bps`. En ejecución real, el ingreso bruto promedio fue **`+15.79 bps`**, el impuesto Maker VIP-0 (`2.0 bps` × `2`) fue exactamente **`4.00 bps`**, dejando **`+11.80 bps` netos** por WIN.
- **Desenmascarando `+120.70 bps`**: La media agregada de `post_mfe_bps = +120.70 bps` (`+131.80 bps` desduplicada) es casi **3× su mediana (`+44.58 bps`)** y colapsa **`-73.9%` hasta `+31.50 bps` (`p50 = +21.88 bps`)** en `Ex-ED/RV` (`2,283` eventos, `n_eff = 206`), igualando a `M3 (STANDARD_12)` (`+33.11 bps` media, `+25.74 bps` mediana). Aún más revelador: la **mediana de `mo_60s`** es **`-0.54 bps`** en `ALL_9` y **`0.00 bps`** en `Ex-ED/RV` (`+2.85 bps` de media), demostrando que NO existe una deriva positiva amplia post-TP en el resto del universo, sino colas explosivas concentradas en `EDENUSDT` y `RIVERUSDT`:

| Corte / Universo | `n` | `n_eff` | Métrica | Media | Trim 5% | `p10` | `p25` | Mediana (`p50`) | `p75` | `p90` |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **`ALL_9`** | `5,667` | `635` | `post_mfe_bps` | **`+120.70`** | `+86.56` | `+6.78` | `+20.51` | **`+44.58`** | `+124.24` | `+298.92` |
| `ALL_9` | `5,667` | `635` | `post_mae_bps` | `-96.42` | `-72.82` | `-272.28` | `-108.13` | `-37.56` | `-9.94` | `-1.66` |
| `ALL_9` | `5,667` | `635` | `mo_15s / 30s / 60s` | `+4.81 / +7.75 / +10.22` | `+1.68 / +3.84 / +2.99` | `-43.6 / -57.6 / -76.8` | `-13.0 / -15.2 / -21.6` | `+0.54 / +1.09 / -0.54` | `+15.0 / +18.7 / +22.9` | `+57.6 / +72.4 / +100.4` |
| `ALL_9` | `5,667` | `635` | `mo_180s / 300s` | `+13.90 / +5.79` | `+5.94 / +1.34` | `-110.3 / -167.2` | `-29.8 / -33.7` | `+0.00 / +1.08` | `+39.3 / +41.6` | `+154.3 / +174.8` |
| **`Ex-EDEN`** | `3,121` | `370` | `post_mfe / post_mae` | `+46.86 / -39.31` | `+37.37 / -28.91` | `+3.90 / -99.56` | `+11.47 / -40.32` | **`+25.52 / -20.28`** | `+54.72 / -6.53` | `+117.30 / +0.00` |
| `Ex-EDEN` | `3,121` | `370` | `mo_60s / mo_300s` | `+0.16 / +0.76` | `+0.19 / +1.83` | `-32.56 / -48.22` | `-12.23 / -19.54` | `-0.54 / +1.07` | `+12.57 / +21.88` | `+35.51 / +61.24` |
| **`Ex-RIVER`** | `4,829` | `471` | `post_mfe / post_mae` | `+126.25 / -96.53` | `+89.52 / -72.12` | `+6.69 / -285.11` | `+19.61 / -102.83` | `+41.93 / -35.06` | `+120.96 / -9.25` | `+329.51 / -1.59` |
| **`Ex-ED/RV`** | `2,283` | `206` | `post_mfe / post_mae` | **`+31.50 / -18.57`** | `+25.28 / -17.15` | `+3.21 / -39.40` | `+9.56 / -29.60` | **`+21.88 / -13.92`** | `+35.96 / -4.49` | `+64.94 / +0.00` |
| `Ex-ED/RV` | `2,283` | `206` | `mo_15s / 60s / 300s` | `+3.43 / +2.85 / +1.85` | `+0.89 / +0.97 / +1.47` | `-10.3 / -16.9 / -28.1` | `-4.5 / -9.3 / -17.6` | `+1.25 / 0.00 / +1.36` | `+5.9 / +10.5 / +17.8` | `+13.8 / +20.1 / +31.6` |
| **`M3 (STANDARD_12)`** | `351` | `51` | `post_mfe / mo_60s` | `+33.11 / +3.66` | `+30.97 / +3.13` | `+3.75 / -16.88` | `+12.52 / -8.37` | `+25.74 / +5.01` | `+54.72 / +13.83` | `+68.87 / +24.36` |
| **`M1 (HIVOL_12)`** | `3,072` | `520` | `post_mfe / mo_60s` | `+125.54 / +9.38` | `+94.30 / +3.30` | `+7.48 / -79.82` | `+22.28 / -27.91` | `+52.77 / -1.89` | `+151.84 / +29.24` | `+295.09 / +109.87` |
| **`M4 (UNIVERSE_18)`** | `2,244` | `392` | `post_mfe / mo_60s` | `+127.77 / +12.40` | `+89.52 / +2.85` | `+7.10 / -80.27` | `+18.80 / -18.42` | `+40.67 / -0.50` | `+117.49 / +20.54` | `+354.01 / +103.89` |

### 3.2 Evaluación Exacta EV Tick-a-Tick de las 3 Barreras (`hit_maker_p8`, `hit_corr_m5_p15`, `hit_corr_m8_p15`) `[COUNTERFACTUAL_MODEL]`

- **Timing de `hit_maker_p8` (`hit_p8_ts_ms`)**: Mediana global **`1,510 ms`**, `p90 = 59,609 ms` (`Up`: mediana `982 ms`, `p90 = 54,080 ms`; `Down`: mediana `3,287 ms`, `p90 = 67,214 ms`).
- **Verdad física vs Puente Browniano (Gate `38 h`)**:
  - En `hit_corr_m5_p15` (`[-5, +15]` `<= 60 s`), el Puente Browniano había predicho barrido `Down` de **`64.5%–70.2%`**. La trayectoria física tick-a-tick muestra **`Down = 50.54%`** (`2,864/5,667`), **`Up = 38.89%`** (`2,204`) y **`None = 10.57%`** (`599`) — el Puente Browniano sobreestimó la tasa de barrido en `~14–20 pp`.
  - En `hit_corr_m8_p15` (`[-8, +15]` `<= 60 s`), la tasa real fue **`Up = 44.75%`** (`2,536`), **`Dn = 42.09%`** (`2,385`), **`None = 13.16%`** (`746`).
  - Sin embargo, aun con menor tasa de barrido físico, **el costo Taker (`-3.5 bps - slip`) en el `50.5%` / `42.1%` / `33.5%` de stops + timeouts aniquila la significancia estadística y colapsa `Ex-ED/RV` por debajo de cero**:

| Regla (`ALL_9`, `n=5,667`, `n_eff=635`) | `Up% / Dn% / To%` | Escenario / `slip` | `EV (bps)` | `EV ($ ALL_9)` | `EV ($ CAN_6)` | `dedup_mu` | `t_nw (HAC)` vs `4.1691` | `t_cluster` |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **Regla A1: `p8_stop` (`+8/-10`, Stop Taker)** | `66.17 / 33.51 / 0.32` | `slip = 0.0 bp` | `+0.76 bp` | `+$80.35` | `+$65.87` | `+0.92 bp` | `+2.15` | `+1.52` |
| `p8_stop` | `66.17 / 33.51 / 0.32` | `slip = 1.0 bp` | `+0.42 bp` | `+$56.35` | `+$49.49` | `+0.59 bp` | `+1.32` | `+0.80` |
| `p8_stop` | `66.17 / 33.51 / 0.32` | **`slip = 2.0 bp`** | **`+0.08 bp`** | `+$32.35` | `+$33.11` | `+0.26 bp` | **`+0.55`** | `+0.15` |
| `p8_stop` | `66.17 / 33.51 / 0.32` | `slip = 4.0 bp` | **`-0.60 bp`** | `-$15.65` | `+$0.35` | `-0.40 bp` | `-0.79` | `-1.01` |
| **Regla A2: `p8_nostop` (`S2_ENT_SP_+8`)** | `66.17 / 33.83 (Dn+To)` | `Base (mo_300s)` | `+1.40 bp` | `+$355.79` | — | `+4.62 bp` | `+0.77` | `+0.29` |
| `p8_nostop` (`L_zmb = -1579.55 bp` emp.) | `66.17 / 33.83` | `10% Zombie` / `25% Zombie` | `-51.64 / -131.21` | `-$3,430.7 / -$9,110.4` | — | `-47.8 / -126.4` | `-7.22 / -13.07` | `-8.53 / -12.69` |
| `p8_nostop` (`L_zmb = -1579.55 bp` emp.) | `66.17 / 33.83` | **`100% Pess_Zombie`** | **`-529.03 bp`** | **`-$37,508.81`** | — | `-519.35 bp` | **`-16.16`** | `-14.35` |
| **Regla B: `m5_p15` (`[-5,+15] <= 60s`)** | `38.89 / 50.54 / 10.57` | `slip = 0.0 bp` | `+1.57 bp` | `+$132.01` | `+$99.79` | `+1.10 bp` | **`+2.37`** | `+2.88` |
| `m5_p15` | `38.89 / 50.54 / 10.57` | `slip = 1.0 bp` | `+0.96 bp` | `+$85.85` | `+$67.84` | `+0.47 bp` | `+0.98` | `+1.69` |
| `m5_p15` | `38.89 / 50.54 / 10.57` | **`slip = 2.0 bp`** | **`+0.35 bp`** | `+$39.69` | `+$35.89` | `-0.15 bp` | **`-0.30`** | `+0.59` |
| `m5_p15` | `38.89 / 50.54 / 10.57` | `slip = 4.0 bp` | **`-0.88 bp`** | `-$52.63` | `-$28.01` | `-1.40 bp` | `-2.58` | `-1.38` |
| **Regla C: `m8_p15` (`[-8,+15] <= 60s`)** | `44.75 / 42.09 / 13.16` | `slip = 0.0 bp` | `+1.72 bp` | `+$160.97` | `+$121.27` | `+1.35 bp` | **`+2.37`** | `+2.81` |
| `m8_p15` | `44.75 / 42.09 / 13.16` | `slip = 1.0 bp` | `+1.17 bp` | `+$119.45` | `+$92.61` | `+0.79 bp` | `+1.34` | `+1.84` |
| `m8_p15` | `44.75 / 42.09 / 13.16` | **`slip = 2.0 bp`** | **`+0.62 bp`** | `+$77.94` | `+$63.95` | `+0.23 bp` | **`+0.38`** | `+0.94` |
| `m8_p15` | `44.75 / 42.09 / 13.16` | `slip = 4.0 bp` | **`-0.49 bp`** | `-$5.09` | `+$6.63` | `-0.89 bp` | `-1.35` | `-0.69` |

*(Calibración `L_zmb` en `M3/M1/M4 CycleV1`: `46` cierres no-TP promedian `-578.71 bp` eq-wt / **`-1,579.55 bp` not-wt** [`-$197.14`]; sumando `56` posiciones rojas abiertas `-$218.75` [`-226.73 bp`], `102` posiciones totales promedian `-381.68 bp` not-wt.)*

### 3.3 Segmentaciones Causales y LOSO de las 3 Barreras (`[COUNTERFACTUAL_MODEL]`)

| Segmento | `n` (`n_eff`) | `p8_stop`: `s0 / s2 bp` (`s2 $`, `t_nw s2`) | `m5_p15`: `s0 / s2 bp` (`s2 $`, `t_nw s2`) | `m8_p15`: `s0 / s2 bp` (`s2 $`, `t_nw s2`) |
|---|---:|---|---|---|
| `M3_Ref` = `M3_CycleV1` | `117` (`51`) | `+2.03 / +1.45` (`+$3.45`, `+0.84`) | `+2.45 / +1.13` (`+$4.92`, `+0.09`) | `+3.32 / +2.14` (`+$4.59`, `+0.40`) |
| `M1_Ref` | `1,328` (`463`) | `+1.18 / +0.55` (`+$17.44`, `+1.25`) | `+1.63 / +0.46` (`+$18.11`, `+0.58`) | `+1.93 / +0.89` (`+$31.36`, `+1.28`) |
| `M1_CycleV1` | `872` (`358`) | `-0.28 / -1.06` (`+$0.13`, `-1.14`) | `+0.90 / -0.34` (`+$9.10`, `-0.34`) | `+1.00 / -0.12` (`+$18.45`, `-0.03`) |
| `M4_Ref` | `998` (`341`) | `+1.82 / +1.24` (`+$12.98`, `+1.45`) | `+2.61 / +1.48` (`+$9.06`, `+1.05`) | `+2.71 / +1.67` (`+$14.02`, `+1.15`) |
| `M4_CycleV1` | `623` (`266`) | `+0.55 / -0.15` (`-$4.34`, `-0.13`) | `+1.35 / +0.06` (`-$10.22`, `-0.48`) | `+1.29 / +0.09` (`-$9.05`, `-0.52`) |
| `Tier100 / Tier200` | `1,426 / 1,411` (`424/421`) | `+0.73..+0.67 / +0.05..-0.02` (`+$0.70 / +$0.74`) | `+1.34..+1.50 / +0.09..+0.28` (`+$0.47 / +$2.39`) | `+1.70..+1.72 / +0.57..+0.62` (`+$3.08 / +$6.64`) |
| `Tier1000 / Tier2000` | `1,410 / 1,420` (`442/440`) | `+0.97..+0.66 / +0.32..-0.03` (`+$18.31 / +$12.60`) | `+1.48..+1.95 / +0.26..+0.77` (`-$1.09 / +$37.91`) | `+1.54..+1.93 / +0.43..+0.85` (`+$13.51 / +$54.70`) |
| `sigma_60s < 25` | `1,794` (`163`) | **`-0.56 / -1.37`** (`-$31.88`, `-1.01`) | `+0.03 / -1.46` (`-$33.83`, `-1.22`) | `-0.45 / -1.88` (`-$31.60`, `-1.42`) |
| `sigma_60s 25..60` | `1,716` (`211`) | `+1.90 / +1.33` (`+$44.45`, `+1.46`) | `+2.19 / +1.06` (`+$30.45`, `-0.23`) | `+3.03 / +2.07` (`+$50.36`, `+0.90`) |
| `sigma_60s 60..120` | `1,609` (`183`) | `+0.20 / -0.53` (`+$10.79`, `-0.87`) | `+2.17 / +1.07` (`+$33.04`, `+0.16`) | `+2.24 / +1.28` (`+$48.34`, `+0.19`) |
| `sigma_60s > 120` (`Ref`) | `548` (`81`) | `+3.14 / +2.68` (`+$8.98`, `+1.78`) | `+2.91 / +1.88` (`+$10.03`, `+1.02`) | `+3.20 / +2.31` (`+$10.84`, `+1.19`) |
| `\|score_3f\| < 0.60` vs `>= 0.60` | `3,828` (`418`) / `1,839` (`222`) | `+1.24/+0.60` vs **`-0.24/-1.01`** | `+2.36/+1.22` vs **`-0.09/-1.47`** | `+2.33/+1.29` vs **`+0.46/-0.77`** |
| `Asia / London / NY` | `3,689 / 1,722 / 256` | `+0.11 / -0.42 / +3.04` (`s2`) | `+0.77 / -1.02 / +3.43` (`s2`) | `+1.34 / -1.41 / +3.84` (`s2`) |
| **`LOSO: Ex-EDEN`** | `3,121` (`370`) | `+0.19 /` **`-0.54`** (`-$11.09`, `+0.14`) | `+0.12 /` **`-1.29`** (`-$31.97`, `-1.89`) | `+0.56 /` **`-0.71`** (`-$3.60`, `-0.66`) |
| **`LOSO: Ex-RIVER`** | `4,829` (`471`) | `+0.77 / +0.10` (`+$26.31`, `-0.12`) | `+1.89 / +0.69` (`+$28.59`, `+0.13`) | `+1.93 / +0.83` (`+$62.66`, `+0.26`) |
| **`LOSO: Ex-ED/RV`** | `2,283` (`206`) | **`+0.02 / -0.73`** (**`-$17.13`**, **`-0.90`**) | **`+0.28 / -1.17`** (**`-$43.07`**, **`-1.68`**) | **`+0.58 / -0.76`** (**`-$18.87`**, **`-1.12`**) |

- **VEREDICTO BINARIO MÓDULO 2**: **`MANTENER TP_ESTANDAR`**. Ninguna regla alcanza `t_crit = 4.1691` ni en global (`t_nw_max = +2.37` con `slip = 0.0 bp`, `+0.55` con `slip = 2.0 bp`) ni en subgrupos, y en `Ex-ED/RV` todas las reglas son **estrictamente negativas** con slippage realista (`slip >= 1.0 bp`) y en los brazos `Cycle` activos (`M1_CycleV1` y `M4_CycleV1` dan `t_nw = -1.14..-0.03` bajo `slip=2`). El `TP estándar` sigue siendo el óptimo robusto.

---

## 4. Módulo 3 — Autopsia Forense `ISOLATED LIQUIDATION` (`EDENUSDT` ×2 por `V`) y Auditoría `VolCap <= 120`

### 4.1 Reconstrucción Completa de Liquidaciones en `Cycle` (`24` = `12` Canónicas) y Top Posiciones Abiertas `[EMPIRICAL_REAL_V41_14H]`

Todas las liquidaciones reales de `V4.1` ocurrieron exclusivamente en **`EDENUSDT Short`** (`V1 == V2` en todos los brazos; `0` liquidaciones en `M3`):

| Brazo (`V1 == V2`) | Tier | `tid` | Entrada UTC -> Cierre UTC | Hold | `Entry -> Exit` | `FR` | Nocional | `Net$` | `sig60` | `spByb` | `sc3f` | `btcU` | `Slots` | `Gap` | `|r30m|` / `|r60m|` / `sig1h` / `ER30` |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `M1_CycleV1` | `Tier100` | `609` | `05:53:50 -> 07:59:19` | `125.5m` | `0.08729->0.10427` | `0.008` | `$0.26` | `-$0.05` | `52.0` | `3.4` | `-0.54` | `+0.6` | `5` | `-` | `237 / 1238 / 783 / 0.115` |
| `M1_CycleV1` | `Tier200` | `610` | `05:53:50 -> 07:59:19` | `125.5m` | `0.08729->0.10427` | `0.004` | `$0.26` | `-$0.05` | `52.0` | `3.4` | `-0.54` | `+0.6` | `5` | `-` | `237 / 1238 / 783 / 0.115` |
| `M1_CycleV1` | `Tier100` | `877` | `11:36:49 -> 14:05:36` | `148.8m` | `0.09830->0.11755` | `1.000` | `$32.73` | **`-$6.55`** | `100.3` | `6.1` | `-0.50` | `-5.2` | `7` | **`217.5m`** | `247 / 307 / 595 / 0.106` |
| `M1_CycleV1` | `Tier200` | `878` | `11:36:49 -> 14:05:36` | `148.8m` | `0.09830->0.11755` | `1.000` | `$65.57` | **`-$13.12`** | `100.3` | `6.1` | `-0.50` | `-5.2` | `7` | **`217.5m`** | `247 / 307 / 595 / 0.106` |
| `M1_CycleV1` | `Tier1000` | `879` | `11:36:49 -> 14:05:36` | `148.8m` | `0.09830->0.11755` | `1.000` | `$328.03` | **`-$65.66`** | `100.3` | `6.1` | `-0.50` | `-5.2` | `7` | `-` | `247 / 307 / 595 / 0.106` |
| `M1_CycleV1` | `Tier2000` | `880` | `11:36:49 -> 14:05:36` | `148.8m` | `0.09830->0.11755` | `0.662` | `$434.29` | **`-$86.94`** | `100.3` | `6.1` | `-0.50` | `-5.2` | `7` | `-` | `247 / 307 / 595 / 0.106` |
| `M4_CycleV1` | `Tier1000` | `366` | `05:28:54 -> 06:53:14` | `84.3m` | `0.08415->0.10052` | `0.031` | `$10.27` | **`-$2.06`** | `68.7` | `4.8` | `-0.49` | `+2.3` | `4` | `-` | `757 / 733 / 833 / 0.265` |
| `M4_CycleV1` | `Tier2000` | `367` | `05:28:54 -> 06:53:14` | `84.3m` | `0.08415->0.10052` | `0.016` | `$10.27` | **`-$2.06`** | `68.7` | `4.8` | `-0.49` | `+2.3` | `4` | `-` | `757 / 733 / 833 / 0.265` |
| `M4_CycleV1` | `Tier100` | `402` | `05:53:50 -> 07:59:19` | `125.5m` | `0.08729->0.10427` | `0.008` | `$0.26` | `-$0.05` | `52.0` | `3.4` | `-0.54` | `+0.6` | `6` | `-` | `237 / 1238 / 783 / 0.115` |
| `M4_CycleV1` | `Tier200` | `403` | `05:53:50 -> 07:59:19` | `125.5m` | `0.08729->0.10427` | `0.004` | `$0.26` | `-$0.05` | `52.0` | `3.4` | `-0.54` | `+0.6` | `6` | `-` | `237 / 1238 / 783 / 0.115` |
| `M4_CycleV1` | `Tier100` | `636` | `11:36:49 -> 14:05:36` | `148.8m` | `0.09830->0.11755` | `1.000` | `$32.73` | **`-$6.55`** | `100.3` | `6.1` | `-0.50` | `-5.2` | `4` | **`217.5m`** | `247 / 307 / 595 / 0.106` |
| `M4_CycleV1` | `Tier200` | `637` | `11:36:49 -> 14:05:36` | `148.8m` | `0.09830->0.11755` | `1.000` | `$65.57` | **`-$13.12`** | `100.3` | `6.1` | `-0.50` | `-5.2` | `4` | **`217.5m`** | `247 / 307 / 595 / 0.106` |

- **Las `2` posiciones abiertas más peligrosas al sello (`14:25:17 UTC`)**:
  1. **`EDENUSDT Short` (`M4_CycleV1/V2 Tier1000 & Tier2000`)**: Abierta a `13:04:17 UTC` (`hold = 81.0 m`, `entry = 0.10929`, `mark = 0.12100`, `liq = 0.13054`, `$81.20` nocional, `FR = 0.247` en `Tier1000` y **`0.124` stub en `Tier2000`**). `uPnL = -$8.75` (**`-1,077.6 bps`**, `dist_liq = 7.89%`). Aunque su pulso previo de `regime_1m` (`13:03:17`) marcaba `sigma_60s = 154.6`, al segundo exacto de entrada (`13:04:17`, confirmado en `M1_Ref`/`M4_Ref`) su `sigma_60s` cayó brevemente a **`113.7 bps` (`<= 120`)**, filtrándose junto con `ret_60m = +932 bps` y `sigma_1h = 969 bps`.
  2. **`STRKUSDT Short` (`M1` y `M4`, `Ref/V1/V2`, `Tier100..2000`)**: Abierta desde `05:50:13 UTC` (`hold = 515.1 m`, `FR = 1.000`, `entry = 0.03692`, `mark = 0.03862`, `liq = 0.04410`, `uPnL = -$1.53 / -$3.06 / -$15.30 / -$30.59`, **`-466.2 bps`**, `dist_liq = 14.19%`). Entró en régimen ultra-calmo (`sigma_60s = 9.4 bps`, `sigma_1h = 103 bps`, `ER_30m = 0.010`) y derivó gradualmente durante `8.6 h` (es elegible para `BreakevenDecay` al cruzar `age > 8 h` y `MAE > 120 bps`, bajando su TP a `+4.0 bps`).

### 4.2 Respuestas Exactas a las 3 Preguntas Críticas

- **(a) ¿Por qué `EDENUSDT` pasó `sigma_60s <= 120 bps`?**
  Por **deriva lenta y ruidosa de baja volatilidad de 60 segundos intercalada en un rally alcista multi-hora**. En los `4` episodios (`05:28:54`, `05:53:50`, `11:36:49`, `13:04:17`), la ventana ultracorta `sigma_60s` en el instante del fill cayó a **`68.7`**, **`52.0`**, **`100.3`** y **`113.7 bps`**, respectivamente (`<= 120.0 bps`), pero los sensores `mid_e8` de `15–60 min` ya gritaban tormenta direccional: `|ret_60m| = +733 / +1,238 / -307 / +932 bps`, `range_60m = 1,673 / 1,470 / 1,173 / 1,281 bps`, y **`sigma_1h = 833 / 783 / 595 / 969 bps`** (Z-score vs liquidación `-1945 bp` de solo `2.0x–3.3x`, muy lejos de la seguridad `>= 4.0x`).
- **(b) ¿Por qué `EDENUSDT` saltó `2` veces en `Tier100/200` (`$6.60` / `$13.17` = ~1 clip) vs `1` vez en `Tier1000/2000` (`$65.61 / $86.86` en `M1` y `$2.05` en `M4`)?**
  1. **Mecanismo `AntiStub` (`cost_e8 <= 15% * avg_win`, `src/application/ablation_pruning.rs:171,243`) en el stub de `05:53:50` (`$0.26`, `FR = 0.000..0.008`)**: A los `30 m` (`06:23:50`), su pérdida flotante era `-$0.02`. En `M1_CycleV1`:
     - `Tier1000` (`avg_win = $0.2100`, tope `15% = $0.0315`) y `Tier2000` (`avg_win = $0.3523`, tope `15% = $0.0528`) **aprobaron el corte** y podaron el stub (`-$0.02` cada uno) sin liquidarse.
     - `Tier100` (`avg_win = $0.0303`, tope `15% = $0.0045`) y `Tier200` (`avg_win = $0.0558`, tope `15% = $0.0084`) **bloquearon `PruneAntiStub`** porque `$0.02 > $0.0045/$0.0084`, dejando vivo el stub de `$0.26` hasta liquidarse a `07:59:19` (`-$0.05` c/u).
  2. **Cooldown `30m` vs gap real `217.5m`**: Tras cerrar la 1.ª liquidación a `07:59:19`, el cooldown por símbolo de `30 m` expiró a `08:29:19` — **`187.5 min` antes** de la 2.ª entrada catastrófica de `11:36:49` (`gap_min = 217.5 m`), donde `Tier100/200` tomaron el clip completo (`$32.73 / $65.57` -> `-$6.55 / -$13.12`), sumando `Debt = $0.05 + $6.55 = $6.60` (`Tier100`) y `$0.05 + $13.12 = $13.17` (`Tier200`), casi idéntico a un solo clip.
  3. **Dependencia de ruta FIFO en `M4_CycleV1 Tier1000/2000`**: A las `05:28:54` (con solo `4` slots ocupados vs `5–6` en otros tiers), `M4 Tier1000/2000` entraron en un stub de `EDENUSDT Short` (`$10.27`, `FR = 0.031/0.016`) que se hundió rápido antes de los `30 m` (bloqueando `AntiStub`) y se liquidó a `06:53:14` (`-$2.06`, `Debt = $2.05`). Luego, a las `08:05:16`, abrieron un **`EDENUSDT Long`** que duró hasta `12:10:18` — ocupando el símbolo (`busy = true`) exactamente durante el crash Short de `11:36:49`! Quedaron libres para reentrar a las `13:04:17` (`$81.20` aún abierta en `-$8.75`).
- **(c) Efecto Causal Real en Vivo de `VolCap <= 120` y `PruneEmergency` en `M1_Ref` (`22`) vs `M4_Ref` (`14`)**:
  - `M1_Ref` sufrió **`22` `PruneEmergency`** (`4` en `RIVERUSDT 05:41:01` [`-$3.15..-$62.63`], `4` en `ZETAUSDT 02:10:02` [`-$3.16..-$11.89`], y `14` en `EDENUSDT` [incluyendo `4` de `EDENUSDT Long 09:57:09` con `sig60 = 152.3 bps` por `-$2.13` c/u]). `M4_Ref` sufrió **`14` `PruneEmergency`** (todos en `EDENUSDT`, incluyendo `4` en `09:57:09` con `sig60 = 152.3 bps`).
  - **Medición de `VolCap <= 120` (`Cycle` vs `Ref`)**: `VolCap` emitió **`44,318–56,104` vetos** en `M1_Cycle` y **`40,252–51,554` vetos** en `M4_Cycle` (`0` en `M3`). En `M1_Ref + M4_Ref`, hubo **`556` trades** con `sig60 > 120` (`552` `EDENUSDT` + `4` `RIVERUSDT`): `548` fueron `TakeProfitSv` (`+$64.22`) y **`8` fueron `PruneEmergency` (`09:57:09`, `-$17.05` porque Nivel 2A los cortó a `-10%`)**, dando neto `+$47.17` en `Ref`.
  - **Confounder Nivel 2A vs `VolCap`**: Sin Nivel 2A en `Cycle`, esa entrada de `EDENUSDT Long 09:57:09` evitada por `VolCap` habría costado `-20%` (Liq), mientras el efecto neto `dE_MTM` vivo (`CycleV1 - Ref`) fue **`+$2.58` (`M1 T100`), `+$4.17` (`M1 T200`), `-$4.90` (`M1 T1000`), `+$14.22` (`M1 T2000`)** y **`-$1.03`, `-$3.61`, `+$17.15`, `+$24.53`** en `M4` — dominado además por el rescate de `RIVERUSDT Short 05:41:01` (`PruneEmergency -$103.41` en `M1_Ref` vs `TakeProfitSv +$1.45` en `M1_CycleV1`).

### 4.3 Evaluación Contrafactual de Protecciones Complementarias Anti-Liq (`[COUNTERFACTUAL_MODEL]`, `0` Listas Negras)

Evaluado sobre `M1_CycleV1 + M4_CycleV1` (`12` Liqs canónicas, `2` `EDENUSDT` abiertas en `M4 T1000/2000`, `1,503` TPs canónicos) y control `M1_Ref + M4_Ref`, con corte diagnóstico **`Ex-ED/RV`**:

| Familia | Regla Universal (`0` Símbolos) | `Liqs` (`Cyc /12`) | `OpRed` | `TP Blk` (`%`) | `TP$ Perd.` | `dCls$` (`Cyc`) | `dMTM$` (`Cyc ALL`) | `dMTM$` (`Ex-ED/RV`) | `Ref ALL dMTM$` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`sigma_60s`** | `sigma_60s <= 60` | `8/12` | `2` | `504` (`33.53%`) | `$80.31` | — | `+$133.33` | **`-$9.02`** | `+$186.90` |
| `sigma_60s` | `sigma_60s <= 80` | `6/12` | `2` | `300` (`19.96%`) | `$42.29` | — | `+$167.24` | `-$2.83` | `+$128.37` |
| `sigma_60s` | **`sigma_60s <= 100`** | `6/12` | `2` | `112` (`7.45%`) | `$11.71` | — | **`+$197.74`** | `-$0.36` | `+$159.44` |
| `sigma_60s` | `sigma_60s <= 120` (viva) | `0/12` | `2` | `0` (`0.00%`) | `$0.00` | — | `+$17.50` | `+$0.00` | `-$47.17` |
| **Sensores `mid_e8`** | `\|ret_15m\| <= 350` | `6/12` | `2` | `203` (`13.51%`) | `$34.66` | `+$157.37` | `+$174.87` | `-$0.20` | `+$247.96` |
| Sensores `mid_e8` | `\|ret_60m\| <= 600` | `6/12` | `2` | `217` (`14.44%`) | `$28.18` | `-$23.83` | `-$6.33` | `+$0.00` | `-$25.85` |
| Sensores `mid_e8` | `adv_ret_60m <= 600` | `6/12` | `2` | `141` (`9.38%`) | `$16.38` | `-$12.03` | `+$5.47` | `+$0.00` | `+$8.47` |
| Sensores `mid_e8` | `range_30m <= 800` | `8/12` | `2` | `221` (`14.70%`) | `$26.82` | `+$169.25` | `+$186.75` | `+$0.00` | `+$155.42` |
| Sensores `mid_e8` | **`range_60m <= 1000`** | **`12/12`** | **`2`** | `359` (`23.89%`) | `$40.09` | `+$156.22` | **`+$173.72`** | **`+$0.00`** | `+$128.78` |
| Sensores `mid_e8` | `sigma_15m <= 350` | `8/12` | `0` | `253` (`16.83%`) | `$33.33` | `+$162.73` | `+$162.73` | `+$0.00` | `+$209.61` |
| Sensores `mid_e8` | **`sigma_1h <= 500` (`Z >= 3.89`)** | **`12/12`** | **`2`** | `443` (`29.47%`) | `$65.42` | `+$130.89` | **`+$148.39`** | **`+$0.00`** | `+$215.65` |
| Sensores `mid_e8` | **`sigma_1h <= 500 \| rng30 <= 450`** *(ambas)* | **`12/12`** | **`2`** | `365` (`24.28%`) | `$50.60` | `+$145.71` | **`+$163.21`** | **`+$0.00`** | `+$230.26` |
| Sensores `mid_e8` | `ER_30m >= 0.20 & \|r30\| >= 300` | `2/12` | `4` | `321` (`21.36%`) | `$42.61` | `-$38.43` | `-$19.00` | `-$3.34` | `+$45.47` |
| **Cuarentena** | `Q_1h` / `Q_2h` | `0/12` / `0/12` | `0` | `34 / 46` (`2.3 / 3.1%`) | `$4.97 / $8.31` | `-$4.97 / -$8.31` | `-$4.97 / -$8.31` | `+$0.00 / +$0.00` | `+$26.6 / +$134.4` |
| Cuarentena | `Q_4h` | `4/12` | `0` | `152` (`10.11%`) | `$13.15` | `+$26.20` | `+$26.20` | `+$0.00` | `+$160.61` |
| Cuarentena | **`Q_CalmHyst` (`30m + r15<150 & rng30<300`)** | `4/12` | `0` | `124` (`8.25%`) | `$12.00` | `+$27.35` | **`+$27.35`** | **`+$0.00`** | `+$165.26` |
| **`AntiStub` L0** | Podar `11` stubs rojos no cortados @ `30m` | `6/6` stubs | `5` op | **`0`** (`0` TP recov.) | `$0.00` | — | **`+$14.75`** | **`+$3.30`** | — |

- **Conclusión Anti-Liq (`[COUNTERFACTUAL_MODEL]`)**:
  1. `sigma_1h > 500 bps` (`Z_liq_1h < 3.89`), `range_60m > 1000 bps`, y el compuesto `sigma_1h > 500 & range_30m > 450` capturan **el `100%` (`12/12`) de las liquidaciones + las `2` abiertas críticas de `EDENUSDT`** con **`$0.00` de daño en `Ex-ED/RV`** (en `Ex-ED/RV` ningún par sano cruzó esos extremos de tormenta de 60 min!), a diferencia de `sigma_60s <= 60..100` que daña a `Ex-ED/RV` (`-$0.36` a `-$9.02`).
  2. La cuarentena `Q_1h/Q_2h` falla porque el `2.º` salto ocurrió a **`217.5 m` (`3.62 h`)**; `Q_CalmHyst` lo captura (`+$27.35`) sacrificando `8.25%` TPs sin afectar `Ex-ED/RV`.
  3. En `PruneAntiStub`, de `41` stubs verdaderos (`FR < 0.15, age > 30m`) en `M1/M4_CycleV1`, **`0` recuperaron a `TakeProfitSv`**: `30` fueron podados por `AntiStub`, `6` terminaron en `IsolatedLiquidation`, y `5` siguen abiertos (incluyendo el stub `12.4%` de `EDENUSDT` en `M4 Tier2000` en `-$8.75`, que a los `30 m` perdía solo `-$0.02`). Relajar el tope `15% * avg_win` aporta `+$14.75` (`+$3.30` `Ex-ED/RV`). *(Todo guardado como hipótesis offline V4.2; cero cambios en caliente.)*

---

## 5. Módulo 4 — Preparación Pre-Desbloqueo `24.00 h` (`T - 9.72 h`) y Veredicto Operativo `[EMPIRICAL_REAL_V41_14H]` + `[COUNTERFACTUAL_MODEL]`

Desbloqueo programado: **`2026-12-14 00:08:16 UTC` (`2026-12-13 21:08:16 CLT`)**. Durante `LOCKED_24H`, `theta` es `None`, y al cruzar `24.00 h` pasará a `WATCHING` con **`theta_V1 = 15.0%`** (`24..36 h`) y **`theta_V2 = 10.0%`** (`24..25 h`, `+1%/h`). Si un portafolio lleva `liq_debt_e8 > 0`, en el primer flush amortizará **`debt_paid = min(net_post, liq_debt)`** (`0%` a Bóveda hasta saldar la deuda):

| Brazo (`V1 / V2` idénticos ahora) | Tier | `G_raw` | `G_c` | `Debt` | `G_min` (`1%`) | `G_c Proj 24h` (`>= G_min`?) | `Reds (Spared)` | `L_red` | `r_c` Actual | `r_c Proj 24h` | Estado Esperado `@ 24.00 h` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `M3_CycleV1 / V2` | `Tier100` | `+$0.91` | `+$0.91` | `$0.00` | `$1.00` | `+$1.53` (`YES`) | `3` (`0`) | `$0.53` | `58.5%` | `34.8%` | `WATCHING` (`> 15% / 10%`) |
| `M3_CycleV1 / V2` | `Tier200` | `+$1.80` | `+$1.80` | `$0.00` | `$2.00` | `+$3.02` (`YES`) | `3` (`0`) | `$0.93` | `52.0%` | `30.9%` | `WATCHING` (`> 15% / 10%`) |
| `M3_CycleV1 / V2` | `Tier1000` | `+$7.87` | `+$7.87` | `$0.00` | `$10.00` | `+$13.22` (`YES`) | `1` (`0`) | `$3.99` | `50.7%` | `30.1%` | `WATCHING` (`> 15% / 10%`) |
| `M3_CycleV1 / V2` | `Tier2000` | `+$13.37` | `+$13.37` | `$0.00` | `$20.00` | `+$22.46` (`YES`) | `2` (`0`) | `$12.60` | `94.3%` | `56.1%` | `WATCHING` (`> 15% / 10%`) |
| `M1_CycleV1 / V2` | `Tier100` | `+$0.24` | `+$6.84` | **`$6.60`** | `$1.00` | `+$11.49` (`YES`) | `5` (`1`) | `$4.86` | `71.1%` | `42.3%` | `WATCHING` + amortiza deuda `$6.60` |
| `M1_CycleV1 / V2` | `Tier200` | `-$0.60` | `+$12.57` | **`$13.17`** | `$2.00` | `+$21.12` (`YES`) | `5` (`1`) | `$9.42` | `74.9%` | `44.6%` | `WATCHING` + amortiza deuda `$13.17` |
| `M1_CycleV1 / V2` | `Tier1000` | `-$19.42` | `+$46.19` | **`$65.61`** | `$10.00` | `+$77.60` (`YES`) | `5` (`1`) | `$26.38` | `57.1%` | `34.0%` | `WATCHING` + amortiza deuda `$65.61` |
| `M1_CycleV1 / V2` | `Tier2000` | `-$5.32` | `+$81.54` | **`$86.86`** | `$20.00` | `+$137.01` (`YES`) | `5` (`1`) | `$43.45` | `53.3%` | `31.7%` | `WATCHING` + amortiza deuda `$86.86` |
| `M4_CycleV1 / V2` | `Tier100` | `-$2.15` | `+$4.45` | **`$6.60`** | `$1.00` | `+$7.47` (`YES`) | `5` (`1`) | `$2.35` | `52.9%` | `31.5%` | `WATCHING` + amortiza deuda `$6.60` |
| `M4_CycleV1 / V2` | `Tier200` | `-$5.09` | `+$8.08` | **`$13.17`** | `$2.00` | `+$13.57` (`YES`) | `5` (`1`) | `$4.58` | `56.7%` | `33.8%` | `WATCHING` + amortiza deuda `$13.17` |
| `M4_CycleV1 / V2` | `Tier1000` | `+$30.37` | `+$32.42` | **`$2.05`** | `$10.00` | `+$54.47` (`YES`) | `5` (`0`) | `$32.77` | `101.1%` | `60.2%` | `WATCHING` + amortiza deuda `$2.05` |
| `M4_CycleV1 / V2` | `Tier2000` | `+$51.63` | `+$53.68` | **`$2.05`** | `$20.00` | `+$90.20` (`YES`) | `6` (`0`) | `$57.13` | `106.4%` | `63.3%` | `WATCHING` + amortiza deuda `$2.05` |

- **VEREDICTO OPERATIVO BINARIO**: **`DEJAR CORRER SIN TOCAR HASTA 24 h / 72 h`**. El chasis V4.1 opera con `0` deriva (`drift_e8 == 0`), `0` corrupción, `100%` cobertura `post_close_update`, `100%` `mid_e8`, `Carve-Out` exacto (`24/24`), e inmunidad bebé activa (`1` posición protegida en los `M1/M4 Tier100/200` y `M1 Tier1000/2000`). Intervenir ahora invalidaría el experimento controlado de `168 h` (`V1` vs `V2` tras `24.00 h`) y el laboratorio vivo `post_close_update`.

---

## 6. Evidencia Cruda Verbatim y Conformidad SCAR-LOCK

### 6.1 `--self-test`, Doble Corrida `SHA-256` y Extracto Crudo de Ejecución

```text
[PASS] 1. t_crit_holm (170->4.0175, 327->4.1691) & Newey-West Bartlett parity
[PASS] 2. Live-snapshot E8 reconciliation (partial exit + open fees/fund + vault_locked, residual=0)
[PASS] 3. Anti-hot-copy seal (ts<=seal_ts) & trailing partial vs corrupt separation
[PASS] 4. Exact PCU barrier EV math (Rule A stop/nostop, Rule B/C, slip & n_eff dedup)
[PASS] 5. Strictly causal mid_e8 multi-minute sensors (ER_30m=1.0, future-leak immune)
[PASS] 6. Post-liquidation quarantine (1h miss vs 2h/calm-hyst capture)
[PASS] 7. AntiStub 15% * avg_win cap mechanics across tiers
[PASS] 8. AST zero-network & zero-symbol-blacklist compliance
SELF-TEST RESULT: 8/8 PASS
SHA256_RUN1=F4236251E51E9BDBCED334F9C9AE86E466B2BA4E245663F87E6F091BB493A9E8
SHA256_RUN2=F4236251E51E9BDBCED334F9C9AE86E466B2BA4E245663F87E6F091BB493A9E8
DETERMINISM_OK=1
```

```text
[EMPIRICAL_REAL_V41_14H] run_id=v4_run_1797120496409377881 | pulse_seq=857 | seal_ts=1797171917379698727
  start_utc=2026-12-13 00:08:16 | seal_utc=2026-12-13 14:25:17 (2026-12-13 11:25:17 CLT)
  elapsed_h=14.2836h | remaining_to_24h=9.7164h (T-9.72h)
  bad_lines: partial_tail=0 corrupt=0 discarded_gt_seal=0
  drift: global_max_abs_drift_e8=0 max_trade_drift_e8=0 max_regime_drift_e8=0
  reconciliation_36: wallet_eq=36/36 mtm_eq=36/36 upnl_eq=36/36 trades_cnt=36/36 open_fund_eq=36/36 live_residual_e8_0=36/36 trade_eq_bad=0
  hygiene: echo_zero=0 legacy_purged_tokens=0 mid_e8=107982/107982 (100.00%)
  patch_last_exit_px_e8: partial_exit_diffs=1430 mo_ref_mismatch=0 pcu_ref_mismatch=0 |mo1s|>2000=0
    max|mo1s|: partial_exit=93.82bp IsolatedLiq=35.01bp PruneEmg=40.04bp
  parity TakeProfitSv(5691): markout_update=5667 (100.00% ex-inflight) | post_close_update=5667 (completed=5667, inflight<=305s=24, missing>305s=0, non_tp=0, cov=100.00%)
  V1==V2 parity: {'M3': {'trades_eq': True, 'events_eq': True, 'snaps_eq': True}, 'M1': {'trades_eq': True, 'events_eq': True, 'snaps_eq': True}, 'M4': {'trades_eq': True, 'events_eq': True, 'snaps_eq': True}} | carve_out(Gc-Debt==Graw)=24/24
  MODULE 2 BINARY VERDICT vs t_crit=4.1691: MANTENER TP_ESTANDAR
  OPERATIONAL VERDICT: DEJAR CORRER SIN TOCAR HASTA 24 h / 72 h (integrity_clean=True)
```

### 6.2 Conformidad SCAR-LOCK

- **Archivos tocados estrictamente limitados a `3`**:
  1. [`scripts/research/audit_v41_14h_forensic.py`](../scripts/research/audit_v41_14h_forensic.py) (nuevo, pure Python 3 stdlib, `0` red, UTF-8 sin BOM, LF-only `\n`)
  2. [`DOCS/AUDIT_V41_14H_FORENSIC_REPORT.md`](./AUDIT_V41_14H_FORENSIC_REPORT.md) (nuevo, UTF-8 sin BOM, LF-only `\n`)
  3. [`DOCS/INDEX.md`](./INDEX.md) (`+1` fila en el registro documental, UTF-8 sin BOM, LF-only `\n`)
- **`0` bytes modificados** en `src/`, `Cargo.toml`, `tests/`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `scripts/tools/`, `data_local/` ni en ningún script preexistente de `scripts/research/`.
