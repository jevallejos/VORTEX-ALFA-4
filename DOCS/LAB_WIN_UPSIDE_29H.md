# VORTEX-ALFA-4 — Laboratorio Matemático Profundo de Upside por WIN (`$/WIN` y `net_bps/WIN`, `29.50 h` Reales, `Train -> OOS` & `LOSO`)

> **Estado**: Laboratorio Matemático Offline SCAR-LOCK (`0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `7` scripts congelados previos) | **Snapshot Fuente**: [`data_local/audit_v4_29h/`](../data_local/audit_v4_29h) (`run_id = v4_run_1796971295642423523`, `pulse_seq = 1770`, `2026-12-12 12:11:37 UTC`, `obs_h = 29.5003 h`, `global_max_abs_drift_e8 = 0`) | **Script Nuevo**: [`scripts/research/lab_win_upside_29h.py`](../scripts/research/lab_win_upside_29h.py) (`7/7 --self-test`, `exit 0`, `0 Traceback`, `14.66 s`)

---

## 1. Resumen Ejecutivo y Veredicto Frío por Familia

> [!IMPORTANT]
> **SEPARACIÓN EPISTÉMICA ESTRICTA, CERO DATA PEEKING Y PRESUPUESTO DE MÚLTIPLES HIPÓTESIS**:
> - **`[EMPIRICAL_REAL 0..29.50h]`**: Todas las distribuciones de `$/WIN`, saturación de TP, `fill_ratio`, `clip_ratio`, re-escalado entero `i128 E8` (`drift_e8 == 0`) y análisis de partial fills se miden sobre el espejo sellado en memoria (`close_ts_ns <= ls_ts`, `ts_ns <= ls_ts`, sin mutar disco): `14,828 / 14,828` trades en `9` brazos (`9` trailing excluidos), `14,826 / 14,826` (`100.0%`) markouts maduros `>65s` (`2` `in_flight_mk60 <= 65s` en `M1_Ref` excluidos sin imputación), `7,868` trades en los `5` brazos canónicos (`7,718` `TakeProfitSv`, `7,716` con `mk60`; `7,487` / `7,485` en los `4` brazos `Eval`; `0` discrepancias en `net_e8 == gross - fee_in - fee_out - funding`).
> - **`[TRAIN 0..18.05h]` vs `[OOS 18.05..29.50h]`**: Corte temporal estricto en `pulse_seq = 1083` (`18.0501 h`, `ts_ns = 1797036276524583531`) con **`0` TPs en la ventana de solape `(t_train - 60s, t_train]`** (`0` fuga de markouts). Toda selección de bolsillos se congeló usando únicamente `[TRAIN]` y se validó intacta en `[OOS]`.
> - **`[BOUNDED_EV_MODEL]`**: Evaluaciones de Familia 1 (Techo Estático) y Familia 2 (Corredor Protegido Post-TP `[-a, +b]`) acotadas en `[Pess / Base / Opt]` sobre la trayectoria discreta de `4` puntos (`+1s/+5s/+15s/+60s`).
> - **Cero listas negras por símbolo**: `EDENUSDT` y `RIVERUSDT` aparecen únicamente como cortes diagnósticos (`Ex-ED/RV` y `LOSO: Ex-EDEN, Ex-RIVER, Ex-Top1Sym`) verificados por `inspect.getsource` en `--self-test` #5.
> - **Presupuesto Estadístico**: Referencia `M_cum = 321` (`t_crit = 4.1649`); este laboratorio exploró `K_lab = 266` celdas/reglas (`Sec2=91, F1=10, F2=87, F3=6, F4=72`), elevando el umbral local a `t_crit_local(266) = 4.1218` y el acumulado a `t_crit_cum(587) = 4.3006`. Para inmunizar contra pseudorreplicación multi-brazo/multi-tier, se reporta siempre el estadístico `t_u` sobre **eventos de mercado únicos de-duplicados** por `(symbol, side, close_sec)`.

### 1.1 Veredicto Frío por Familia

| Familia | Mejor Candidato / Regla | Evidencia `[TRAIN]` -> `[OOS]` -> `[FULL]` (`EVAL_4`) | `LOSO` & `Ex-ED/RV` (`Pess / Base / Opt`) | Veredicto Frío |
|---|---|---|---|---|
| **F1 — Techo Estático Maker (`g_static`)** | **`S2_ENT_SP_+8`**: `sig60<25 & \|s_3f\|<0.60 & sp_byb<2.5`, $+8 \text{ bp} \cdot \phi_{\text{sp}}$ *(vs `S1_d8` sin filtro de spread; `S3_NEG` control negativo)* | **TRAIN**: `+$27.95 / +$41.05 / +$49.92` (`+5.43%`)<br>**OOS**: **`+$2.06 / +$3.65 / +$4.64`** (`+0.90%`)<br>**FULL**: **`+$30.01 / +$44.70 / +$54.56`** (`+3.85%`, `798` bmp) | **5/5 folds `Pess > 0`**: `Ex-ED/RV` & `Ex-EDEN` **`+$28.85 / +$43.51 / +$53.37`** (`+8.60%` Ex-ED/RV); `Ex-RIVER` `+$30.01 / +$44.70 / +$54.56`; `REF_2` `+$13.70/+$21.52`, `CYCLE_2` `+$16.31/+$23.19` | **`CONDICIONADO_POST_CLOSE`** *(en `M3_Ref` `Pess=-$2.82`; requiere `post_close_update` para confirmar tasa de llenado Maker real del techo `+8 bp`)* |
| **F1 — Control Negativo (`S3_NEG`)** | `clamp(k*sig60, 12..18 / 12..20 / 14..22)` sin compuerta de deriva | **FULL (`S3_NEG_14_22`)**: **`-$645.24 / -$166.92 / +$271.42`** (`-14.37%`) | Colapsa en `ALL`, `Ex-EDEN` (`-$25.29` Base), `Ex-RIVER` (`-$142.84`) y `Ex-ED/RV` (`-$117.14` Pess) | **`FALSADO`** *(subir TP en `sig60 >= 25` destruye `$/WIN`)* |
| **F2 — Corredor Protegido Post-TP (`[-a, +b]`, `ZZ_GATE=ON`)** | **`ZZ_CMP_M10_[-5,+15]`**: `sig60<25 & \|s_3f\|<0.60 & mae<10bp` con guarda `g_cur - 5 >= 4.0 + 0.5*sp` (`0` zombis nuevos) | **TRAIN** (`325` act): **`+$2.09 / +$24.65 / +$31.40`** (`+46.67%` sub-`$/WIN`)<br>**OOS** (`62` act): **`+$3.22 / +$5.45 / +$7.27`** (`+49.78%`)<br>**FULL** (`387` act): **`+$5.31 / +$30.10 / +$38.67`** (`+47.21%`, `$0.1315 -> $0.1935`) | **5/5 folds `Pess > 0`**: `Ex-ED/RV` & `Ex-EDEN` **`+$4.06 / +$28.84 / +$37.42`** (`+45.86%`); `REF_2` `+$3.05/+$16.06`, `CYCLE_2` `+$2.26/+$14.04`; `MaxDD = $0.20`, `ZZ_fail = 0` (`M3_Ref` `-$3.59` Base) | **`CONDICIONADO_POST_CLOSE`** *(en `ZZ_SWEET` sin `mae<10` sube a `+$57.32` Base pero `Pess=-$8.33`; requiere `post_close_update` / shadow V4.1 para resolver orden de ruta intrasegundo `1s..60s`)* |
| **F2 — Control Negativo (`ALL TPs`)** | Runner `[-a, +b]` sin compuerta (`S1_ALL_TPs`) | **FULL (`[-5, +15]`)**: **`-$375.80 / +$124.02 / +$409.13`** | `Pess` masivamente negativo (`-$335.54` a `-$696.79` en toda la grilla) por $\mu \le 0$ en `sig>=25` y `443..7,485` fallos Zero-Zombie | **`FALSADO`** |
| **F3 — Descompresión / Curva `s_clip`** | `C0_PROD (1.00x real)` vs `C_REF_{20,25,30,35}` vs `C5_BITRAMO` (`i128 E8`, `drift_e8 == 0`) | **Vs `REF20` FULL**: `C_REF_35` suma `+$84.05` (`+$105.60` TP vs `-$21.38` Cat), pero **en OOS cae `-$2.09`** (`+$18.30` TP vs `-$20.36` Cat)<br>**Vs `PROD` (`+$458.66`)**: `C_REF_20..30` pierden hasta `-$66.01`; **`C5_BITRAMO`** (`+$468.93`) gana `+$10.27` FULL y `+$116.05` en `REF_2`, **pero pierde `-$50.24` en OOS y `-$105.77` en `CYCLE_2`** | En `Ex-ED/RV` todo `s_clip < 1.0` pierde `-$22.56` a `-$94.74` vs `PROD`. En `CYCLE_2`, `C5_BITRAMO` sacrifica `-$105.77` (`-$200.17` TP vs `+$94.24` ahorro Cat) | **`FALSADO`** *(ampliar `sigma_ref` sin filtro pierde en OOS; reducir `s_clip` bajo `1.00x` destruye `$/WIN` neto en `Cycle` y `Ex-ED/RV`)* |
| **F4 — `fill_ratio` Parcial vs Completo** | Diagnóstico `fill < 0.50` vs `0.50..0.99` vs `==1.00` y contrafactual Taker Sweep | Naive `fill -> 1.0` suma **`+$1,454.13`** TP (`Control2000` `+$1,257.92`), pero **Taker Sweep (`+3.50 bp` + `0.5*sp` + `CatScale -$1,555.80`) destruye `-$994.39` netos** | En `Tier500` `sig>=25`, `fill<0.50` tiene `Cat%=2.17%` y `mk60=-6.20` (`Wt60=-2.69`) vs `fill==1.00` (`Cat%=1.22%`, `mk60=+8.98`): proxy de libros delgados (`EDEN/RIVER`) | **`FALSADO (Taker Sweep)` / `DIAGNÓSTICO`** *(no perseguir cola con Taker; solo estudiar cola Maker pasiva dividida o sizing por profundidad L1 en `V4.2+`)* |

---

## 2. Radiografía de Compresión Actual de `$/WIN` `[EMPIRICAL_REAL 0..29.50h]`

### 2.1 Cuantiles Empíricos (`7,718` TPs Canónicos / `7,487` Eval)

| Cohorte (`n_TP`, `Sum_TP_Net`) | Métrica | `Mean` | `p10` | `p25` | `p50` | `p75` | `p90` | `p95` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`CANON_5`** (`7,718`, `+$1,212.37`) | **`$/WIN`** | `$0.1571` | `$0.0096` | `$0.0191` | **`$0.0305`** | `$0.1830` | `$0.4321` | `$0.8019` |
| **`CANON_5`** | `gross_bps` | `16.09` | `11.19` | `14.77` | `16.35` | `16.81` | `18.16` | `20.92` |
| **`CANON_5`** | `net_bps` | `11.94` | `7.17` | `10.66` | `12.34` | `12.81` | `14.11` | `16.79` |
| **`CANON_5`** | `fee_tax%` | **`26.1%`** | `22.0%` | `23.8%` | `24.5%` | `27.1%` | `35.8%` | `38.2%` |
| **`CANON_5`** | `fill_ratio` | **`0.627`** | `0.035` | `0.165` | `0.917` | `1.000` | `1.000` | `1.000` |
| **`CANON_5`** | `clip_ratio` | **`0.990`** | `0.948` | `0.967` | `0.992` | `1.010` | `1.033` | `1.048` |
| **`CANON_5`** | `hold_s` | `628.3` | `1.2` | `5.2` | `28.4` | `150.9` | `788.4` | `2,111.3` |
| **`CANON_5`** | `mae_bps` | `56.67` | `0.86` | `4.71` | `16.43` | `48.90` | `141.34` | `252.97` |
| **`CANON_5`** | `mfe_bps` | `17.16` | `11.82` | `15.29` | `16.44` | `17.04` | `21.56` | `25.79` |
| **`EVAL_4`** (`7,487`, `+$1,161.53`) | **`$/WIN`** | `$0.1551` | `$0.0096` | `$0.0194` | **`$0.0300`** | `$0.1814` | `$0.4193` | `$0.8013` |

<details>
<summary>Desglose completo por Brazo x Tier (Table 1A: 5 Brazos Canónicos x Micro64 / Tier500 / Control2000)</summary>

| Brazo | Tier | `n_TP` | `$/WIN (mean / p50 / p90)` | `gross (p50/p95)` | `net (mean/p50)` | `feeTax%` | `fill (mean/p25)` | `clipR` | `hold_s (p50/p90)` | `mae_bps (p50/p90)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_Ref` | `Micro64` | `886` | `$0.0217 / $0.0255 / $0.0274` | `16.38 / 17.88` | `11.81 / 12.38` | `25.8%` | `0.877 / 1.000` | `1.032` | `22.0 / 573` | `16.99 / 146.5` |
| `M1_Ref` | `Tier500` | `751` | `$0.1208 / $0.1048 / $0.2268` | `16.47 / 22.11` | `12.60 / 12.47` | `25.0%` | `0.574 / 0.162` | `0.996` | `22.3 / 498` | `17.32 / 148.8` |
| `M1_Ref` | `Control2000` | `723` | `$0.3283 / $0.1206 / $0.8985` | `16.54 / 25.95` | `13.46 / 12.54` | `24.2%` | `0.331 / 0.038` | `1.005` | `22.1 / 506` | `18.63 / 144.3` |
| `M1_CycleV1` | `Micro64` | `590` | `$0.0211 / $0.0254 / $0.0272` | `16.36 / 17.73` | `11.48 / 12.36` | `26.4%` | `0.878 / 1.000` | `0.987` | `25.7 / 873` | `16.13 / 148.6` |
| `M1_CycleV1` | `Tier500` | `624` | `$0.1214 / $0.1094 / $0.2211` | `16.40 / 21.91` | `12.22 / 12.40` | `25.5%` | `0.592 / 0.155` | `0.970` | `26.5 / 772` | `16.76 / 145.6` |
| `M1_CycleV1` | `Control2000` | `741` | `$0.3371 / $0.1251 / $0.8909` | `16.49 / 26.79` | `13.27 / 12.48` | `24.5%` | `0.347 / 0.038` | `0.946` | `21.9 / 583` | `17.06 / 157.4` |
| `M4_Ref` | `Micro64` | `591` | `$0.0203 / $0.0240 / $0.0269` | `16.22 / 17.20` | `11.07 / 12.22` | `27.4%` | `0.882 / 1.000` | `1.013` | `25.1 / 654` | `15.46 / 124.8` |
| `M4_Ref` | `Tier500` | `569` | `$0.1146 / $0.1115 / $0.2126` | `16.26 / 19.41` | `11.45 / 12.26` | `26.7%` | `0.616 / 0.159` | `0.986` | `27.8 / 681` | `16.64 / 132.3` |
| `M4_Ref` | `Control2000` | `542` | `$0.3185 / $0.1419 / $0.8416` | `16.32 / 21.73` | `12.03 / 12.32` | `26.2%` | `0.395 / 0.040` | `1.015` | `36.2 / 785` | `17.13 / 119.9` |
| `M4_CycleV1` | `Micro64` | `510` | `$0.0200 / $0.0224 / $0.0268` | `16.16 / 17.09` | `10.86 / 12.16` | `27.8%` | `0.889 / 1.000` | `0.972` | `35.9 / 1002` | `15.33 / 124.8` |
| `M4_CycleV1` | `Tier500` | `486` | `$0.1152 / $0.1131 / $0.2110` | `16.21 / 18.36` | `11.19 / 12.21` | `27.2%` | `0.639 / 0.185` | `0.965` | `38.5 / 879` | `16.76 / 127.1` |
| `M4_CycleV1` | `Control2000` | `474` | `$0.3380 / $0.1618 / $0.8466` | `16.28 / 21.27` | `11.78 / 12.27` | `26.6%` | `0.427 / 0.047` | `0.966` | `40.6 / 978` | `16.52 / 123.6` |
| `M3_Ref` | `Micro64` | `78` | `$0.0168 / $0.0150 / $0.0257` | `11.41 / 16.98` | `8.58 / 7.38` | `33.3%` | `0.951 / 1.000` | `0.990` | `112.6 / 5113` | `7.98 / 122.7` |
| `M3_Ref` | `Tier500` | `77` | `$0.1301 / $0.1215 / $0.2077` | `12.39 / 16.98` | `9.15 / 8.39` | `31.5%` | `0.855 / 1.000` | `0.990` | `107.8 / 5122` | `8.34 / 127.4` |
| `M3_Ref` | `Control2000` | `76` | `$0.5199 / $0.5192 / $0.9047` | `13.45 / 20.15` | `10.01 / 9.44` | `29.8%` | `0.769 / 0.521` | `0.990` | `139.5 / 4805` | `9.36 / 95.2` |

</details>

### 2.2 Saturación de Techos y Atribución de los 4 Frenos de `$/WIN`

| Brazo | `n_TP` | Piso (`<=10.5`) | Tramo Medio (`10.5..15.5`) | Techo Duro (`>=15.5 bp`) | `BD_TP` | `UncappedGap$` *(naive)* | `Clip<1Loss$` | `Fill<1Loss$` *(naive)* | `FeeTax$` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M1_Ref` | `2,360` | `213` (`9.0%`) | `306` (`13.0%`) | **`1,841` (`78.0%`)** | `5` | `$694.54` | `$1.04` | `$468.32` | `$97.55` |
| `M1_CycleV1` | `1,955` | `217` (`11.1%`) | `302` (`15.4%`) | **`1,436` (`73.5%`)** | `7` | `$722.30` | `$17.09` | `$446.26` | `$96.00` |
| `M4_Ref` | `1,702` | `295` (`17.3%`) | `332` (`19.5%`) | **`1,075` (`63.2%`)** | `4` | `$410.02` | `$1.27` | `$298.81` | `$83.60` |
| `M4_CycleV1` | `1,470` | `281` (`19.1%`) | `333` (`22.7%`) | **`856` (`58.2%`)** | `4` | `$358.56` | `$7.81` | `$240.75` | `$77.26` |
| `M3_Ref` | `231` | **`130` (`56.3%`)** | `68` (`29.4%`) | `33` (`14.3%`) | `1` | `$4.53` | `$0.50` | `$11.90` | `$20.24` |
| **`EVAL_4`** | `7,487` | `1,006` (`13.4%`) | `1,273` (`17.0%`) | **`5,208` (`69.6%`)** | `20` | `$2,185.43` | `$27.21` | `$1,454.13` | `$354.41` |
| **`CANON_5`** | `7,718` | `1,136` (`14.7%`) | `1,341` (`17.4%`) | **`5,241` (`67.9%`)** | `21` | `$2,189.95` | `$27.71` | `$1,466.04` | `$374.66` |

**Diagnóstico cuantitativo de los 4 frenos actuales:**
1. **Techo duro de `16.0 bps` (`69.6%` en `EVAL_4`, `78.0%` en `M1_Ref`)**: aunque la brecha nominal sin tope (`0.60 * sig60 - 16.0`) suma `$2,185.43`, es **ilusoria en alta volatilidad** (`sig60 >= 25` tiene deriva post-TP `<= 0`). El techo sí comprime el cuadrante sano (`sig60 < 25 & |s_3f| < 0.60`), donde `tp_cur` está anclado en `10.0..15.0 bps`.
2. **Compresión por `fill_ratio < 1.0` (`$1,454.13` teóricos en `EVAL_4`)**: `fill_ratio` cae de `0.88` (`Micro64`) -> `0.57–0.64` (`Tier500`) -> **`0.33–0.43` (`Control2000`)**, impidiendo que el capital `31.25x` (`$2,000 / $64`) escale el `$/WIN` (`$0.33` real vs `~$0.68` potencial). Sin embargo, Familia 4 demuestra que llenarlo con Taker destruye `-$994.39` por selección adversa en libros delgados.
3. **Peaje fijo VIP-0 Maker (`26.1%` / `$374.66` en `CANON_5`, `31.6%` en `M3_Ref`)**: consume `4.00 bps` fijos de cada tiro (hasta `38.2%` en `p95` cuando el TP está en el piso `10 bp`).
4. **Recorte `s_clip < 1.0` (`$27.71` totales)**: verificación directa en [`ablation_ledger.rs:105`](../src/application/ablation_ledger.rs#L105) y [`treasury.rs:133`](../src/domain/treasury.rs#L133) confirma que V4 productivo **NO aplica** ningún reductor `clamp(20/sig60, 0.50, 1.00)` (`s_clip_prod == 1.00` plano). La mínima pérdida observada (`$27.71`, casi toda en `M1_CycleV1` `$17.09` y `M4_CycleV1` `$7.81`) proviene de `w_op` pre-desbloqueo (`$2,000` fijo durante `LOCKED_24H` mientras `wallet` crecía a `$2,228` -> `clipR = 0.946`) y cuantización de `qty_step`.

---

## 3. Mapa Causal Completo de Deriva Post-TP (`[TRAIN 0..18.05h]` vs `[OOS 18.05..29.50h]`)

Baseline global `EVAL_4`:
- **`[TRAIN 0..18.05h]`**: `ALL` `n = 4,694 (u = 1,157)` `mk60 = +1.85 (tr5 = +1.87)` | `Ex-ED/RV` `n = 2,661 (u = 548)` `mk60 = +1.49 (tr5 = +0.91)`.
- **`[OOS 18.05..29.50h]`**: `ALL` `n = 2,791 (u = 635)` `mk60 = -0.24 (tr5 = -0.60)` | `Ex-ED/RV` `n = 522 (u = 141)` `mk60 = +0.36 (tr5 = +1.14)` (`81.3%` de los TPs OOS ocurrieron en `EDEN/RIVER`).

### 3.1 Cinemática en Vuelo (`hold_s`, `mae_bps`, Cruce 2D `hold_s x mae_bps`)

| Dimensión / Bin | Split | `ALL (n / u)` | `mk1 / mk5 / mk15` | `mk60 (tr5)` | `lam` \| `Wt60 / t_u` | `Ex-ED/RV (n \| mk60 / tr5 / t_u)` | `P(+10 / +15 / +20)` \| `P(-10 / -20)` (`ALL`) |
|---|---|---:|---:|---:|---:|---:|---|
| **`hold [0, 10s)`** | `TRAIN` \| `OOS` | `1226/319` \| `1365/286` | `+2.65/+1.71/-3.12` \| `+6.96/+4.58/-1.52` | `-3.58 (-3.67)` \| `-2.65 (-3.64)` | `-0.0011` \| `-2.97 / -0.64` \| `-0.93 / +1.07` | `329 \| -0.13/-0.76/+0.50` \| `30 \| -6.72/-6.03/-0.63` | `63.9/58.1/48.7` \| `62.2/51.6` *(OOS: `74.9/70.2/68.3` \| `71.1/60.6`)* |
| **`hold [10, 30s)`** | `TRAIN` \| `OOS` | `834/221` \| `460/112` | `+3.95/+0.86/+4.52` \| `+4.77/+6.94/+11.05` | `+6.83 (+5.68)` \| `-1.24 (-0.46)` | `+0.0042` \| `+2.73 / +3.00` \| `-0.23 / +1.01` | `443 \| +1.41/+1.35/+0.38` \| **`53 \| +6.77/+7.14/+1.76`** | `60.6/44.7/37.1` \| `53.7/34.1` |
| **`hold [30, 120s)`** | `TRAIN` \| `OOS` | `1110/275` \| `458/116` | `+4.99/+2.49/+3.61` \| `+0.44/+1.59/+0.54` | `+3.09 (+1.59)` \| `-8.76 (-8.02)` | `+0.0021` \| `+0.83 / +0.72` \| `-1.68 / +0.38` | `735 \| +0.48/-0.08/-0.07` \| **`188 \| +4.55/+4.73/+1.45`** | `46.2/35.6/29.5` \| `48.9/30.8` |
| **`hold [120, 600s)`** | `TRAIN` \| `OOS` | `887/203` \| `349/85` | `+3.21/+0.91/+2.38` \| `+6.48/+2.12/-6.36` | `+3.69 (+3.93)` \| `+17.43 (+14.22)` | `+0.0029` \| `+1.14 / +0.56` \| `+3.71 / +1.63` | `673 \| +2.06/+1.54/+1.81` \| `161 \| -0.73/-1.29/+1.05` | `55.1/39.9/28.4` \| `39.6/26.9` |
| **`hold [600s, inf)`** | `TRAIN` \| `OOS` | `637/150` \| `159/44` | `+6.17/+5.62/+9.05` \| `-1.72/+10.74/+13.07` | `+1.06 (+2.63)` \| `+9.06 (+0.49)` | `+0.0006` \| `-0.36 / +1.67` \| `+1.34 / +0.56` | `481 \| +3.39/+2.44/+2.87` \| `90 \| -7.83/-6.72/-1.18` | `60.3/45.8/35.8` \| `40.7/22.8` |
| **`mae [0, 2bp)`** | `TRAIN` \| `OOS` | `720/174` \| `470/99` | `+2.94/+5.76/+3.28` \| `+4.19/+7.93/+13.77` | **`+1.49 (+2.22)` \| `+8.31 (+9.36)`** | `+0.0012` \| `-0.20 / +0.11` \| `+1.81 / +0.77` | **`438 \| +5.01/+4.70/+1.56` \| `80 \| +2.05/+2.00/+1.57`** | `57.8/46.5/34.3` \| `45.1/33.6` |
| **`mae [2, 10bp)`** | `TRAIN` \| `OOS` | `1074/284` \| `593/141` | `+4.56/+2.79/+1.16` \| `+5.02/+2.98/-3.02` | `-0.02 (+0.55)` \| `-8.34 (-9.36)` | `-0.0000` \| `-1.22 / +0.30` \| `-1.65 / +0.91` | **`649 \| +2.65/+2.36/+1.01` \| `146 \| +5.05/+6.36/+1.20`** | `56.9/44.5/36.2` \| `45.6/31.2` |
| **`mae [10, 30bp)`** | `TRAIN` \| `OOS` | `1130/293` \| `814/179` | `+2.69/-0.31/-1.70` \| `+6.39/-0.70/-8.36` | `+2.88 (+2.54)` \| `-8.61 (-10.22)` | `+0.0013` \| `+0.61 / +1.35` \| `-1.96 / +0.17` | `616 \| -2.13/-2.88/-0.52` \| `137 \| -1.19/-1.80/+0.54` | `52.4/41.4/36.0` \| `52.9/35.7` |
| **`mae [100bp, inf)`** | `TRAIN` \| `OOS` | `590/153` \| `389/91` | `+6.51/+1.19/+7.59` \| `+1.87/+1.38/-3.32` | `+1.04 (+3.55)` \| `+13.52 (+9.82)` | `+0.0003` \| `-0.25 / +0.36` \| `+2.40 / +1.46` | `278 \| +0.59/-0.75/+1.33` \| **`56 \| -16.17/-15.94/-1.66`** | `67.8/52.4/44.7` \| `57.5/37.3` |
| **2D `FastClean(h<30,m<10)`** | `TRAIN` \| `OOS` | `1309/340` \| `911/197` | `+3.27/+4.14/+1.35` \| `+4.90/+5.50/+4.82` | `-1.10 (-0.52)` \| `-2.30 (-2.68)` | `-0.0006` \| `-2.07 / +0.03` \| `-0.57 / +1.02` | `659 \| +2.24/+2.03/+1.26` \| `82 \| +1.81/+3.77/+0.58` | `61.2/49.8/39.1` \| `51.2/36.6` |
| **2D `FastUltra(h<10,m<2)`** | `TRAIN` \| `OOS` | `443/105` \| `385/78` | `+1.74/+5.94/+0.87` \| `+3.78/+8.34/+14.54` | `+0.95 (+1.96)` \| `+7.10 (+8.09)` | `+0.0006` \| `-0.34 / +0.02` \| `+1.30 / +0.49` | `189 \| +7.70/+7.27/+1.65` \| `11 \| +7.90/+7.90/+0.53` | `64.6/56.0/41.8` \| `55.3/41.5` |
| **2D `MidClean(30..120,m<10)`** | `TRAIN` \| `OOS` | `416/100` \| `127/35` | `+5.67/+3.40/+2.94` \| `+3.90/+3.82/+2.16` | **`+2.00 (+1.57)` \| `+8.29 (+7.59)`** | `+0.0050` \| `+0.10 / -0.16` \| **`+2.87 / +2.48`** | **`368 \| +3.86/+3.48/+0.31` \| `119 \| +6.33/+6.61/+2.04`** | `40.4/29.8/22.6` \| `34.9/23.6` |
| **2D `SlowClean(h>=120,m<10)`** | `TRAIN` \| `OOS` | `69/17` \| `25/7` | `+5.48/+4.57/+8.84` \| `-0.45/+0.04/+0.47` | **`+23.89 (+21.93)` \| `-0.01 (+0.06)`** | `+0.0880` \| `+7.57 / +4.00` \| `+0.09 / -0.40` | `60 \| +17.03/+16.73/+4.19` \| **`25 \| -0.01/+0.06/-0.40`** | `84.1/53.6/43.5` \| `0.0/0.0` *(FALSADO_OOS)* |
| **2D `SlowRecov(h>=120,m>=10)`** | `TRAIN` \| `OOS` | `1455/337` \| `483/121` | `+4.40/+2.80/+4.99` \| `+4.14/+5.06/-0.32` | `+1.58 (+2.46)` \| `+15.58 (+10.88)` | `+0.0010` \| `-0.21 / +1.24` \| `+3.83 / +1.60` | `1094 \| +1.82/+1.03/+2.79` \| `226 \| -3.64/-3.13/-0.05` | `56.0/41.9/30.9` \| `41.9/26.4` |

### 3.2 Microestructura y Estado de Entrada / Macro (`TRAIN` vs `OOS`)

| Dimensión | Hallazgo Clave `[TRAIN]` vs `[OOS]` (`ALL` y `Ex-ED/RV`) | Estado de Supervivencia |
|---|---|---|
| **`sigma_60s_bps`** | `[12, 16)`: TRAIN `tr5 = +1.87` (`Ex +2.16`) -> **OOS `tr5 = +3.38` (`Ex +3.37`, `Wt60 = +2.74`)**. `[16, 20)` & `[20, 25)` fueron fuertes en TRAIN (`+5.01 / +4.15`) pero giraron en OOS (`-3.76 / -5.11` ALL, `-4.07 / -0.75` Ex). `[25, 35)` y `[60, inf)` fueron **negativos tanto en TRAIN como en OOS** (`-2.91 -> -2.07`, `-3.03 -> -0.73`). | **SOBREVIVE `<25` solo si se filtra (`sp<2.5` o `mae<10`), o `[12,16)` directo** |
| **`\|score_3f\|`** | `[0.48, 0.54)`: positivo en `Ex-ED/RV` TRAIN (`+1.07`) y OOS (`+3.47`, `Wt60=+2.06`), pero negativo en `ALL` OOS (`-6.87`) por alta vol. `[0.54, 0.60)`: positivo en los 4 cortes (`+1.18 -> +1.60` ALL; `+1.89 -> +0.93` Ex). `[0.60, 0.70)` & `[0.70, inf)`: negativos en `Ex-ED/RV` OOS (`-1.02`, `-0.55`). | **`\|s_3f\| < 0.60` conserva separación en `Ex-ED/RV`** |
| **`u_bin_dir`** | `1..3 bp` estable en `Ex-ED/RV` (`+0.89 -> +0.50`). **`>=6 bp` (`6..12` y `>=12 bp`) colapsa en OOS `ALL` (`mk60 = -28.02` y `-60.64 bp`, `Wt60 = -3.40 / -4.11`)** por reversión inmediata tras *spikes*. | **`u_bin_dir >= 6` es señal tóxica de reversión** |
| **`spread_byb_bps`** | `<1.5 bp` y `1.5..2.5 bp`: positivos en OOS (`+15.24 / +50.12` ALL; `+2.23 / +0.45` Ex-ED/RV). **`>=4.0 bp` negativo en ambos (`-0.53 -> -3.41` ALL; `-12.12` Ex-ED/RV OOS)** y `2.5..4.0 bp` cae a `-30.24 bp` en OOS `ALL`. | **SOBREVIVE: `spread_byb < 2.5 bp`** |
| **`tick_bps`** | `<1.5 bp` positivo en 3/4 cortes (`+2.63 -> -0.59` ALL; **`+1.95 -> +3.04` Ex-ED/RV**); `1.5..3.0 bp` negativo en ambos `tr5` (`-0.83 -> -1.64`). | **Compuesto con `sig<25` `FALSADO_OOS` (`mk60=-0.29`)** |
| **`fill_ratio` & `pf`** | `pf >= 2` supera a `pf == 1` en `Ex-ED/RV` tanto en TRAIN (`+2.09` vs `-0.55`, `Wt60 = +2.37`) como en OOS (`+3.78` vs `-1.01`, `Wt60 = +2.51`). En `ALL` OOS `pf >= 2` cae a `-1.38` por `EDEN/RIVER`. | **`pf == 1` en pocket `sig<25 & \|s\|<.6` `FALSADO_OOS`** |
| **`btc_u_close_dir` (causal)** | Inversión de signo severa: `>= +2.0 bp` pasa de `+3.90` (TRAIN ALL) / `+3.22` (Ex) a **`-35.90` (OOS ALL, `Wt60=-6.19`) / `-0.99` (OOS Ex)**; `<-2.0 bp` pasa de `-0.08` a `+19.54` OOS ALL. | **`FALSADO_OOS`** |
| **`ER_30m` & `imbalance_nl_ns`** | `imb_dir >= +2` invierte de `+8.79` (TRAIN ALL) a `-11.69` (OOS ALL) y `-2.04` (Ex OOS). `ER_dir >= 0.15` invierte en `Ex-ED/RV` (`+1.42 -> -4.04`). | **`FALSADO_OOS` (inestable)** |
| **`session_utc`** | `London(08-16)`: positivo en ALL (`+2.93 -> +0.72`), invierte en `Ex-ED/RV` (`+2.07 -> -0.34`); `Asia(00-08)`: positivo en `Ex-ED/RV` (`+0.27 -> +2.23`); `NY(16-24)`: sin muestra OOS (`0`, el snapshot termina `12:11 UTC`). | **Descriptivo (OOS solo cubre Asia/London)** |

### 3.3 Descubrimiento Automático en `[TRAIN]` (`n>=40`, `trim5_60 > +3.0` en `ALL` & `Ex-ED/RV`) y Supervivencia `[OOS]`

De `30` bolsillos pre-registrados (`Table 2Z`), `20` aprobaron `[TRAIN]`; al evaluarlos sin reajuste en `[OOS]`, **`8` sobrevivieron (`SURVIVED_OOS`), `5` degradaron (`WEAK_SURVIVAL_OOS`) y `7` quedaron `FALSADO_OOS`**:

| Bolsillo Causal (`Table 2Z`) | Tipo | `TRAIN ALL (n / mk60 / tr5 / t_u)` | `TRAIN Ex-ED/RV (n / tr5)` | `OOS ALL (n / mk60 / tr5 / t_u)` | `OOS Ex-ED/RV (n / tr5)` | Veredicto OOS |
|---|---|---:|---:|---:|---:|---|
| **`CMP: sig<25 & \|s\|<0.60 & m<10`** | Composite | `422 / +11.23 / +9.55 / +3.85` | `412 / +8.71` | **`63 / +10.18 / +10.59 / +2.49`** | **`63 / +10.59`** | **`SURVIVED_OOS`** *(0% decaimiento)* |
| **`CMP: sig<25 & \|s\|<0.60 & h<30 & m<10`** | Composite | `245 / +10.62 / +10.01 / +2.85` | `244 / +9.88` | `27 / +8.39 / +9.41 / +0.31` | `27 / +9.41` | **`SURVIVED_OOS`** *(OOS `n=27` chico)* |
| **`ENT: sig<25 & \|s\|<0.60 & sp<2.5`** | Entry | `696 / +8.64 / +7.57 / +4.41*` | `677 / +7.15` | **`102 / +4.35 / +4.71 / +1.22`** | **`100 / +4.68`** | **`SURVIVED_OOS`** *(`t_u > 4.3006` en TRAIN)* |
| **`CMP: sig<25 & sp<2.5 & m<10`** | Composite | `527 / +6.30 / +5.70 / +3.06` | `507 / +4.94` | `87 / +4.87 / +4.73 / +1.49` | `85 / +5.09` | **`SURVIVED_OOS`** |
| **`KIN: MidOrSlowClean(h>=30 & m<10)`** | Kinematic | `485 / +5.11 / +4.55 / +1.22` | `428 / +5.54` | **`152 / +6.92 / +6.28 / +2.40`** | **`144 / +5.46`** | **`SURVIVED_OOS`** |
| **`ENT: sig<35 & sp<2.5 & \|s\|<0.60`** | Entry | `911 / +4.52 / +3.79 / +2.34` | `858 / +4.04` | `143 / +3.14 / +3.93 / +1.02` | `139 / +3.43` | **`SURVIVED_OOS`** |
| `ENT: sig<25 & \|s\|<0.60` | Entry | `954 / +8.82 / +7.53 / +4.70*` | `933 / +7.25` | `188 / +0.42 / +0.64 / +0.93` | `177 / +1.55` | `WEAK_SURVIVAL_OOS` |
| `ENT: sig<25 & \|s\|<0.60 & u<6` | Entry | `935 / +8.92 / +7.64 / +4.74*` | `914 / +7.35` | `188 / +0.42 / +0.64 / +0.93` | `177 / +1.55` | `WEAK_SURVIVAL_OOS` |
| **`KIN: SlowClean(h>=120 & m<10)`** | Kinematic | `69 / +23.89 / +21.93 / +4.00` | `60 / +16.73` | **`25 / -0.01 / +0.06 / -0.40`** | `25 / +0.06` | **`FALSADO_OOS`** |
| `ENT: sig<25 & \|s\|<0.60 & btc_u_dir>=0` | Entry | `552 / +9.13 / +7.43 / +3.38` | `531 / +6.84` | `133 / -2.28 / -2.33 / +0.07` | `122 / -1.29` | **`FALSADO_OOS`** |
| `CMP: sig<25 & \|s\|<0.60 & pf==1` | Composite | `399 / +9.83 / +8.40 / +3.88` | `384 / +7.70` | `125 / -2.07 / -2.33 / +0.30` | `125 / -2.33` | **`FALSADO_OOS`** |
| `ENT: sig<25 & u<6` / `tick<3.0` / `btc>=0` | Entry | `1053..1750 / +3.32..+3.73` | `+3.34..+3.73` | `-0.24..-3.17 / -3.56..+0.20` | `-3.12..+0.91` | **`FALSADO_OOS`** |

*(Nota: `KIN: FastClean(h<30 & m<10)` y `FastUltra(h<10 & m<2)` fueron `REJECTED_TRAIN` por el gate `ALL > +3.0 bp`, ya que `FastClean` tuvo `tr5 = -0.52` en `ALL` pese a `+2.03 -> +3.77` en `Ex-ED/RV`.)*

---

## 4. Resultados Familia 1 (Techo Estático Maker) y Familia 2 (Corredor Protegido Post-TP) `[BOUNDED_EV_MODEL]`

### 4.1 Familia 1 — Techo Estático Maker (`S1` corregido `[0.52, 0.60]`, `S2` Train-Pocket, `S3` Control Negativo)

| Regla | Cohorte / Split | `n / Bmp` | `cur -> cand` | `Hit4%` | `ZmbRisk` | `EV_bps (P / B / O)` | `Agg_EV$ (P / B / O)` | `$/WIN Lift (B)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`S1_d3_[.52,.60]`** | `EVAL_4 FULL` *(TR/OOS)* | `7485 / 1142` | `14.68 -> 14.94` | `82.0%` | `115 (10.1%)` | `-0.21 / -0.00 / +0.16` | `-$16.95 / +$2.44 / +$16.78` *(OOS `-$5.42/-$1.50`)* | `+0.21%` |
| **`S1_d4_[.52,.60]`** | `EVAL_4 FULL` *(TR/OOS)* | `7485 / 1142` | `14.68 -> 15.03` | `81.4%` | `117 (10.2%)` | `-0.15 / +0.06 / +0.23` | `-$10.08 / +$9.46 / +$23.88` *(OOS `-$4.61/-$0.69`)* | `+0.81%` |
| **`S1_d6_[.52,.60]`** | `EVAL_4 FULL` *(TR/OOS)* | `7485 / 1142` | `14.68 -> 15.20` | `77.1%` | `120 (10.5%)` | `-0.08 / +0.15 / +0.33` | `-$1.40 / +$19.25 / +$34.15` *(OOS `-$3.34/+$0.66`)* | `+1.66%` |
| **`S1_d8_[.52,.60]`** | `EVAL_4 FULL` | `7485 / 1142` | `14.68 -> 15.38` | `71.5%` | `125 (10.9%)` | `-0.04 / +0.21 / +0.39` | `+$4.97 / +$26.38 / +$41.84` | `+2.27%` |
| `S1_d8_[.52,.60]` | `TRAIN` \| `OOS` | `4694/954` \| `2791/188` | `->15.24` \| `->15.61` | `73.4%` \| `61.7%` | `93` \| `32` | `+0.06/+0.34` \| `-0.20/-0.02` | `+$7.57/+$24.94` \| `-$2.61/+$1.45/+$4.44` | `+3.30%` \| `+0.36%` |
| **`S2_TR_POCKET_+4`** | `EVAL_4 FULL` (`u<6`) | `7485 / 1123` | `14.68 -> 15.25` | `75.6%` | `123 (11.0%)` | `-0.02 / +0.20 / +0.37` | `+$2.84 / +$23.67 / +$38.76` *(OOS `-$2.79/+$1.13`)* | `+2.04%` |
| **`S2_ENT_SP_+4`** | `EVAL_4 FULL` (`sp<2.5`) | `7485 / 798` | `14.68 -> 15.10` | `73.9%` | `74 (9.3%)` | `+0.02 / +0.17 / +0.27` | `+$9.97 / +$22.27 / +$30.89` *(OOS `-$0.40/+$1.19`)* | `+1.92%` |
| **`S2_ENT_SP_+8`** | **`EVAL_4 TRAIN`** | `4694 / 696` | `14.31 -> 15.47` | `62.4%` | `65 (9.3%)` | `+0.26 / +0.50 / +0.65` | **`+$27.95 / +$41.05 / +$49.92`** | **`+5.43%`** |
| **`S2_ENT_SP_+8`** | **`EVAL_4 OOS`** | `2791 / 102` | `15.31 -> 15.60` | `50.0%` | `13 (12.7%)` | **`+0.02 / +0.08 / +0.13`** | **`+$2.06 / +$3.65 / +$4.64`** | **`+0.90%`** |
| **`S2_ENT_SP_+8`** | **`EVAL_4 FULL`** | `7485 / 798` | `14.68 -> 15.52` | `60.8%` | `78 (9.8%)` | **`+0.17 / +0.34 / +0.46`** | **`+$30.01 / +$44.70 / +$54.56`** | **`+3.85%`** |
| `S2_ENT_SP_+8` | `REF_2` \| `CYCLE_2` | `4060/410` \| `3425/388` | `->15.57` \| `->15.47` | `60.0%` \| `61.6%` | `40` \| `38` | `+0.15/+0.31` \| `+0.20/+0.38` | `+$13.70/+$21.52/+$26.74` \| `+$16.31/+$23.19/+$27.82` | `+3.60%` \| `+4.11%` |
| `S2_ENT_SP_+8` | `M3_Ref FULL` *(Ctrl)* | `231 / 87` | `11.50 -> 14.51` | `35.6%` | `15 (17.2%)` | `-0.90 / +0.09 / +0.82` | `-$2.82 / +$0.97 / +$3.54` | `+1.90%` |
| **`S3_NEG_12_18`** | `EVAL_4 FULL` | `7485 / 6562` | `14.68 -> 16.33` | `79.9%` | `970 (14.8%)` | `-9.41 / -4.05 / +0.98` | `-$573.07 / -$229.47 / +$87.12` | **`-19.76%`** |
| **`S3_NEG_14_22`** | `EVAL_4 FULL` | `7485 / 7485` | `14.68 -> 19.69` | `73.7%` | `1320 (17.6%)` | `-10.36 / -3.34 / +3.23` | `-$645.24 / -$166.92 / +$271.42` | **`-14.37%`** |

- **Por qué `d=+8` supera a `d=+3` incluso en `Pess`**: cada tiro que no alcanza el nuevo techo tiene pérdida acotada (`min(0, mk60)` independiente de `delta`), mientras los `~61%–71%` que sí lo tocan cobran `+6..+8 bp` en lugar de `+2..+3 bp`. En `S2_ENT_SP_+8`, los `4` brazos `Eval` (`M1_Ref +$5.06/+$6.82`, `M1_CycleV1 +$5.78/+$7.37`, `M4_Ref +$8.64/+$14.69`, `M4_CycleV1 +$10.53/+$15.82`) y los `5` cortes `LOSO` (`Ex-ED/RV` & `Ex-EDEN` `+$28.85 / +$43.51 / +$53.37`, `Ex-RIVER` `+$30.01 / +$44.70 / +$54.56`) tienen **`Pess > 0` en todos los ejes**, aunque `S1_d8` sin filtro de spread cayó ligeramente en OOS (`Pess = -$2.61`).

### 4.2 Familia 2 — Corredor Protegido Post-TP (`Zero-Zombie Runner [-a, +b]`)

**Ecuación teórica exacta (verificada en `--self-test` #1):**
$$p_{\text{up}}(a, b; \lambda) = \frac{1 - e^{-\lambda a}}{1 - e^{-\lambda (a+b)}}, \quad \lambda = \frac{2\mu}{\sigma^2}, \quad c_{\text{sw}} = 3.5 + 0.5\,S_{\text{BYB}}, \quad p^* = \frac{a + c_{\text{sw}}}{a + b + c_{\text{sw}}}$$
- Control negativo **`S1_ALL_TPs`**: sobre todos los `7,485` TPs, `[-5, +15]` obtiene `Agg_EV$(P/B/O) = (-$375.80 / +$124.02 / +$409.13)` (`HitB=38.3% < p_BE=40.7%`, `EV_Base = +0.58 bp`, `Pess = -5.02 bp`) y `443..7,485` violaciones Zero-Zombie -> **`FALSADO`** sin compuerta.
- Sin compuerta Zero-Zombie (`Table 4B`), `S2_SWEET [-5, +25]` suma `+$61.34` Base (`+$98.05` Opt) pero `Pess = -$74.20` y `227` fallos Zero-Zombie (`tp_cur - 5 < 4.0 + 0.5*sp`).
- **Con Compuerta Estricta `ZZ_GATE=ON` (`g_cur - a >= 4.0 + 0.5*S_BYB`, `0` zombis nuevos garantizados, `Table 4C`):**

| Candidato (`ZZ_GATE=ON`, `ZZ=0`) | Cohorte / Split | `n (act) / Total` | `Agg_EV$ (P / B / O)` | `Sub $/WIN (Old -> New)` | `SubLift` \| `ArmLift` | `MaxDD (Old -> New)` |
|---|---|---:|---:|---:|---:|---:|
| **`ZZ_SWEET_[-5,+15]`** | `EVAL_4 FULL` | `1142 (915) / 7485` | `-$8.33 / +$57.32 / +$75.74` | `$0.1329 -> $0.1831` | `+37.78%` \| `+4.94%` | `0.00 -> $0.39` |
| `ZZ_SWEET_[-5,+15]` | `TRAIN` \| `OOS` | `954(762)` \| `188(153)` | `-$4.91/+$48.86` \| `-$3.43/+$8.46` | `->0.1875` \| `->0.1606` | `+37.58%` \| `+38.93%` | `0.39` \| `0.10` |
| **`ZZ_SWEET_[-5,+20]`** | `EVAL_4 FULL` | `1142 (915) / 7485` | `-$23.31 / +$64.51 / +$87.99` | `$0.1329 -> $0.1894` | `+42.51%` \| `+5.55%` | `0.00 -> $0.39` |
| **`ZZ_ENT_SP_[-5,+15]`** | `EVAL_4 FULL` | `798 (734) / 7485` | `-$13.71 / +$45.25 / +$62.04` | `$0.1337 -> $0.1905` | `+42.40%` \| `+3.90%` | `0.00 -> $0.39` |
| **`ZZ_KIN_SURV_[-5,+15]`** (`h>=30&m<10`) | `EVAL_4 FULL` *(OOS)* | `637 (530) / 7485` | `-$33.55 / +$4.76 / +$21.58` *(OOS `-$11.90/-$0.77`)* | `$0.1762 -> $0.1836` | `+4.24%` \| `+0.41%` | `0.00 -> $0.18` |
| **`ZZ_CMP_M10_[-5,+15]`** | **`EVAL_4 TRAIN`** | `422 (325) / 4694` | **`+$2.09 / +$24.65 / +$31.40`** | `$0.1251 -> $0.1835` | **`+46.67%`** \| `+3.26%` | `0.00 -> $0.20` |
| **`ZZ_CMP_M10_[-5,+15]`** | **`EVAL_4 OOS`** | `63 (62) / 2791` | **`+$3.22 / +$5.45 / +$7.27`** | `$0.1738 -> $0.2603` | **`+49.78%`** \| `+1.34%` | `0.00 -> $0.10` |
| **`ZZ_CMP_M10_[-5,+15]`** | **`EVAL_4 FULL`** | `485 (387) / 7485` | **`+$5.31 / +$30.10 / +$38.67`** | `$0.1315 -> $0.1935` | **`+47.21%`** \| `+2.59%` | `0.00 -> $0.20` |
| `ZZ_CMP_M10_[-5,+15]` | `Ex-ED/RV` & `Ex-EDEN` | `475 (377)` | **`+$4.06 / +$28.84 / +$37.42`** | `$0.1324 -> $0.1931` | `+45.86%` \| `+5.70%` | `0.00 -> $0.20` |
| `ZZ_CMP_M10_[-5,+15]` | `Ex-RIVER` | `485 (387) / 6340` | **`+$5.31 / +$30.10 / +$38.67`** | `$0.1315 -> $0.1935` | `+47.21%` \| `+3.32%` | `0.00 -> $0.20` |
| `ZZ_CMP_M10_[-5,+15]` | `REF_2` \| `CYCLE_2` | `247(197)` \| `238(190)` | `+$3.05/+$16.06/+$20.31` \| `+$2.26/+$14.04/+$18.36` | `->0.1934` \| `->0.1937` | `+50.66%` \| `+43.79%` | `0.20` \| `0.20` |
| `ZZ_CMP_M10_[-5,+15]` | `M3_Ref` *(Ctrl)* | `63 (53) / 231` | `-$6.36 / -$3.59 / -$1.74` | `$0.1372 -> $0.0801` | `-41.59%` \| `-7.07%` | `0.00 -> $0.25` |
| **`ZZ_CMP_M10_[-5,+20]`** | `EVAL_4 FULL` *(OOS)* | `485 (387) / 7485` | `-$0.04 / +$38.02 / +$49.02` *(OOS `+$2.01/+$7.15`)* | `$0.1315 -> $0.2099` | **`+59.64%`** \| `+3.27%` | `0.00 -> $0.20` |
| **`ZZ_CMP_HM_[-5,+15]`** | `EVAL_4 FULL` *(OOS)* | `272 (219) / 7485` | **`+$4.40 / +$18.56 / +$22.19`** *(OOS `+$4.39/+$4.63`)* | `$0.1169 -> $0.1852` | **`+58.36%`** \| `+1.60%` | `0.00 -> $0.20` |

- **Veredicto comparativo F1 vs F2**: **`ZZ_CMP_M10_[-5,+15]`** (`sig60<25 & |s_3f|<0.60 & mae<10bp` con `ZZ_GATE=ON`) y **`S2_ENT_SP_+8`** (`sig60<25 & |s_3f|<0.60 & sp_byb<2.5`) son los **únicos** diseños que mantienen **`Pess > 0` simultáneamente en `TRAIN`, `OOS`, `FULL`, `REF_2`, `CYCLE_2`, `Ex-ED/RV`, `Ex-EDEN` (`Top1Sym`) y `Ex-RIVER`**, con `+$30.10` Base (`+47.21% $/WIN` en el bolsillo, `0` zombis, `MaxDD = $0.20`) y `+$44.70` Base (`+3.85%` total), respectivamente. Si se busca máximo techo sin filtrar `mae` ni `spread`, `ZZ_SWEET_[-5,+20]` alcanza `+$64.51` Base / `+$87.99` Opt, pero cede `-$23.31` en `Pess`. Ambos ganadores permanecen `CONDICIONADO_POST_CLOSE` hasta medir la trayectoria continua intrasegundo / llenado Maker en V4.1.

---

## 5. Resultados Familia 3 (`s_clip` vs `84` Catástrofes) y Familia 4 (Paradoja de `fill_ratio`)

### 5.1 Familia 3 — Curvas `s_clip` en Aritmética Exacta `i128 E8` (`drift_e8 == 0`, `Micro64 >= $5.00`) `[EMPIRICAL_REAL]`

| Cohorte / Split | Curva `s_clip` | `$/WIN` | `TP_Net$` | `Cat_Net$` | `Tot_Net$` | `d_vs_REF20` | `d_vs_PROD` | `FlrClamp` \| `Drift` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`EVAL_4 TRAIN`** (`4,694` TP, `40` Cat) | `C0_PROD (1.00x)` | `$0.16` | `+$755.65` | `-$424.24` | `+$330.01` | `+$26.62` | `+$0.00` | `0` \| `0` |
| `EVAL_4 TRAIN` | `C_REF_20 -> C_REF_35` | `$0.11 -> $0.13` | `+$517.69 -> +$604.98` | `-$213.28 -> -$214.30` | `+$303.39 -> +$389.53` | **`+$86.14`** | `+$59.52` | `325 -> 261` \| `0` |
| `EVAL_4 TRAIN` | `C5_BITRAMO` | `$0.12` | `+$541.60` | `-$150.01` | **`+$390.53`** | `+$87.14` | `+$60.52` | `373` \| `0` |
| **`EVAL_4 OOS`** (`2,793` TP, `44` Cat) | `C0_PROD (1.00x)` | `$0.15` | `+$405.88` | `-$276.81` | **`+$128.65`** | `+$39.39` | `+$0.00` | `0` \| `0` |
| `EVAL_4 OOS` | `C_REF_20` | `$0.08` | `+$233.38` | `-$143.77` | `+$89.25` | `+$0.00` | `-$39.39` | `207` \| `0` |
| `EVAL_4 OOS` | `C_REF_25` | `$0.09` | `+$240.62` | `-$144.79` | `+$95.46` | `+$6.21` | `-$33.18` | `200` \| `0` |
| `EVAL_4 OOS` | `C_REF_30` | `$0.09` | `+$246.27` | `-$154.32` | `+$91.57` | `+$2.32` | `-$37.07` | `199` \| `0` |
| `EVAL_4 OOS` | **`C_REF_35`** | `$0.09` | `+$251.68` | `-$164.13` | `+$87.16` | **`-$2.09`** | **`-$41.48`** | `197` \| `0` |
| `EVAL_4 OOS` | **`C5_BITRAMO`** | `$0.07` | `+$200.29` | `-$121.51` | `+$78.40` | **`-$10.85`** | **`-$50.24`** | `384` \| `0` |
| **`EVAL_4 FULL`** (`7,487` TP, `84` Cat) | `C0_PROD (1.00x)` | **`$0.16`** | `+$1,161.53` | `-$701.04` | `+$458.66` | `+$66.01` | `+$0.00` | `0` \| `0` |
| `EVAL_4 FULL` | `C_REF_20` \| `25` \| `30` \| `35` | `$0.10..$0.11` | `+$751.07..+$856.67` | `-$357.05..-$378.43` | `+$392.65..+$476.69` | `+$0..+$84.05` | `-$66.01..+$18.03` | `532..458` \| `0` |
| `EVAL_4 FULL` | `C5_BITRAMO` | `$0.10` | `+$741.88` | **`-$271.52`** | `+$468.93` | `+$76.29` | `+$10.27` | `757` \| `0` |
| **`REF_2 FULL`** (`65` Cat) | `C0_PROD` \| `REF20` \| **`BITRAMO`** | `$0.15 / $0.09 / $0.09` | `+$597.1 / +$383.1 / +$377.7` | `-$548.5 / -$279.5 / -$213.2` | `+$47.87 / +$103.09 /` **`+$163.92`** | `+$60.82` | **`+$116.05`** | `429` \| `0` |
| **`CYCLE_2 FULL`** (`19` Cat) | **`C0_PROD`** \| `REF20` \| `BITRAMO` | **`$0.16`** `/ $0.11 / $0.11` | `+$564.4 / +$368.0 / +$364.2` | `-$152.6 / -$77.6 / -$58.3` | **`+$410.79`** `/ +$289.55 / +$305.02` | `+$15.46` | **`-$105.77`** | `328` \| `0` |
| **`Ex-ED/RV FULL`** (`1` Cat) | **`C0_PROD`** \| `REF20` \| `BITRAMO` | **`$0.16`** `/ $0.13 / $0.15` | `+$506.2 / +$411.2 / +$466.2` | `-$5.46 / -$5.46 / -$5.46` | **`+$499.54`** `/ +$404.81 / +$459.70` | `+$54.90` | **`-$39.84`** | `19` \| `0` |
| **`M3_Ref FULL`** (`0` Cat) | **`C0_PROD`** \| `REF20` \| `BITRAMO` | **`$0.22`** `/ $0.20 / $0.21` | `+$50.85 / +$46.07 / +$49.19` | `$0.00` | **`+$50.43`** `/ +$45.70 / +$48.77` | `+$3.07` | `-$1.66` | `0` \| `0` |

**Conclusión inequívoca Familia 3**: (1) Frente a `C_REF_20`, subir `sigma_ref` (`20 -> 35`) **sí falla en OOS** (`+$18.30` TP vs `-$20.36` en las `44` catástrofes OOS = `-$2.09` neto). (2) Frente al **V4 real en producción (`C0_PROD = 1.00x`)**, toda reducción de clip `< 1.00x` destruye `$/WIN` (`$0.16 -> $0.10`) y pierde en `Ex-ED/RV` (`-$39.84` a `-$94.74`) y `CYCLE_2` (`-$72.63` a `-$121.24`). `C5_BITRAMO` solo ayudó en `REF_2` (`+$116.05`), donde `PruneEmergency` causó `65` catástrofes, pero falló en `[OOS]` (`-$50.24`). Veredicto: **`FALSADO`** — mantener `s_clip = 1.00x` y bloquear las catástrofes mediante compuerta de entrada en lugar de mutilar el tamaño en todas las operaciones rentables de alta volatilidad.

### 5.2 Familia 4 — Paradoja de `fill_ratio` Parcial vs Completo `[EMPIRICAL_REAL]`

| Tier / Filtro (`EVAL_4`) | `fill < 0.50` (`n_TP`, `Cat%`, `$/WIN`, `mk60 [tr5]`, `Upside$`) | `0.50..0.99` (`n_TP`, `Cat%`, `$/WIN`, `mk60 [tr5]`, `Upside$`) | `fill == 1.00` (`n_TP`, `Cat%`, `$/WIN`, `mk60 [tr5]`) |
|---|---|---|---|
| **`Tier500 ALL_VOL`** | `1,060 TP`, `1.82%`, `$0.0344`, **`-3.72 [-2.25]`** (`Wt60=-2.69`), `+$171.09` | `326 TP`, `0.31%`, `$0.1436`, `+0.11 [+3.47]`, `+$17.67` | `1,044 TP`, `0.85%`, `$0.1958`, **`+7.05 [+3.74]`** |
| `Tier500 sig<25` \| `sig>=25` | `219` (`0.45%`) `+5.80` \| `841` (**`2.17%`**) **`-6.20`** (`Wt=-2.69`) | `93` (`0.00%`) `+2.53` \| `233` (`0.43%`) `-0.85` | `397` (`0.25%`) `+3.90` \| `647` (`1.22%`) **`+8.98`** |
| `Tier500 Ex-ED/RV` | `337 TP`, `0.00%`, `$0.0297`, `+3.52 [+3.03]`, `+$46.15` | `133 TP`, `0.00%`, `$0.1252`, `+0.44 [+0.22]`, `+$6.74` | `581 TP`, `0.17%`, `$0.1690`, `+0.77 [+0.13]` |
| **`Control2000 ALL_VOL`** | `1,699 TP`, `1.02%`, `$0.1005`, **`-0.42 [-0.75]`** (`Wt60=-1.84`), `+$1,196.63` | `259 TP`, `1.15%`, `$0.6353`, **`+9.22 [+5.61]`**, `+$61.28` | `522 TP`, `0.95%`, **`$0.9283`**, **`+7.26 [+7.90]`** |
| `Control2000 Ex-ED/RV` | `515 TP`, `0.00%`, `$0.0920`, `+1.67 [+1.19]`, `+$300.73` | `122 TP`, `0.00%`, `$0.5374`, **`+6.58 [+5.74]`** (`Wt=+2.11`), `+$22.87` | `333 TP`, `0.00%`, `$0.7395`, `+0.90 [+1.09]` |
| **`Micro64 ALL_VOL`** | `332 TP`, `2.06%`, `$0.0069`, `+7.98 [+4.42]`, `+$5.78` | `255 TP`, `1.54%`, `$0.0181`, `-8.56 [-5.23]`, `+$1.68` | `1,990 TP`, `0.85%`, `$0.0236`, `-0.69 [-0.15]` |

**Contrafactual Taker-Sweep a `fill_ratio = 1.00` (`4,044` parciales en `EVAL_4`, `Table 6B`)**:
- `NaiveTP_Up$ = +$1,454.13` (`Micro64 +$7.46` / `Tier500 +$188.76` / `Control2000 +$1,257.92`).
- Restando el escalado de pérdidas `PruneAntiStub` (**`-$112.01`**), la prima Taker de entrada (`+3.50 bp`: **`-$549.97`**), el cruce de medio spread (`-$230.75`) y el escalado proporcional de las catástrofes parciales (**`-$1,555.80`**), el resultado neto es **`-$994.39`** (`Micro -$11.84`, `Tier500 -$237.55`, `Control2000 -$745.01`). Llenar la cola agresivamente destruye el borde; el único mecanismo sin coste de Taker es la **reposición pasiva Maker** o el **dimensionamiento consciente de profundidad L1** (solo aplicable tras resolver los libros finos en `V4.2+`).

---

## 6. Recomendación Concreta para V4.1 y Evidencia Cruda (`SCAR-LOCK`)

### 6.1 Hoja de Ruta V4.1 (Sin Tocar Producción Hoy)

1. **Instrumentación obligatoria en V4.1 (`src/application/ablation_post_close.rs`, `96 B/slot`)**: implementar el anillo *zero-alloc* `post_close_update` (`+15s / +30s / +60s / +180s / +300s`, `post_mfe_bps`, `post_mae_bps`, `hit_first_bps`) especificado en [`V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md`](./V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md#L182-L214), añadiendo barreras continuas exactas `[-5, +15]` y `+8 bp` para eliminar la ambigüedad discreta entre `[Pess, Base, Opt]` antes de promover a dinero real.
2. **Dos candidatos exactos dignos de medición sombra / brazo V4.1 (`72 h`)**:
   - **Candidato A (Techo Estático Maker `S2_ENT_SP_+8`)**: sobre el núcleo base `cur_tp(sig60)`, sumar `+8.0 * phi_sp(sp)` en compuerta escalonada cuando `sig60 < 25.0 & |s_3f| < 0.60 & sp_byb < 2.5` y `+0.0` fuera del bolsillo (evidencia: `+$30.01 / +$44.70 / +$54.56` FULL, `+3.85% $/WIN`, `5/5` LOSO `Pess > 0`, `OOS Pess > 0`; la variante suave sin compuerta de spread `S1_d8_[.52,.60]` rinde `+$4.97 / +$26.38 / +$41.84` FULL con `OOS Pess = -$2.61`).
   - **Candidato B (Corredor Protegido Post-TP `ZZ_CMP_M10_[-5,+15]`)**: tras tocar `g_cur` en trades con `sig60 < 25 & |s_3f| < 0.60 & mae_bps < 10.0` y solo si `g_cur - 5.0 >= 4.0 + 0.5 * spread_byb` (`0` zombis garantizados), re-colocar Maker TP en `g_cur + 15 bp` con stop Taker protegido en `g_cur - 5 bp` (evidencia: `+$5.31 / +$30.10 / +$38.67` FULL, `+47.21% $/WIN` en el bolsillo, `5/5` LOSO `Pess > 0`, `OOS +$3.22 / +$5.45 / +$7.27`).
3. **Descartados / Congelados**: NO reducir `s_clip < 1.00x` globalmente, NO perseguir `fill_ratio < 1.0` con órdenes Taker, NO subir el techo de `TP` para `sig60 >= 25` (`S3_NEG` / `BELL`), y mantener `M3_Ref` congelado.
4. **Protocolo de re-ejecución a `72 h`**: correr `python scripts/research/lab_win_upside_29h.py --snapshot-dir <DIR_72H> --train-pulse 1083` para obtener OOS limpio de `54 h` (`18.05h..72.00h`).

### 6.2 Evidencia Cruda de Verificación y SCAR-LOCK

```text
$ python scripts/research/lab_win_upside_29h.py --self-test
[PASS] 1. Analytical p_up(a,b;lam) limit, symmetry & 3 exact EV cases (-0.64/+2.25/+3.63 bp)
[PASS] 2. Protected Runner path bounds Pess <= Base <= Opt across all trajectory branches
[PASS] 3. Zero-Zombie boundary conditions (4.0+0.5*S_BYB and strict VIP-0 7.5+0.5*S_BYB)
[PASS] 4. Exact i128 E8 s_clip rescaling (drift_e8 == 0), <= 1.0x SCAR-LOCK & $5 Micro64 floor
[PASS] 5. Zero symbol names in rules/filters & strict Train/OOS boundary isolation
[PASS] 6. In-memory causal sealing (ts <= ls_ts, 0 disk mutation, in_flight<=65s excluded)
[PASS] 7. t_crit_holm SSOT parity (170->4.0175, 321->4.1649) & unique-event deduplication
ALL 7 LAB_WIN_UPSIDE_29H SELF-TESTS PASSED
```

- `python scripts/research/lab_win_upside_29h.py --snapshot-dir data_local/audit_v4_29h`: **`exit 0`**, `0 Traceback`, `14.66 s`, `K_lab = 266`, `t_crit_local = 4.1218`, `t_crit_cum = 4.3006`.
- **Integridad SCAR-LOCK (`git diff --stat`)**: `0` bytes modificados en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`, `data_local/` ni en ninguno de los `7` scripts congelados de `scripts/research/`; únicamente agregados `scripts/research/lab_win_upside_29h.py`, `DOCS/LAB_WIN_UPSIDE_29H.md` y `+1` fila en `DOCS/INDEX.md`, todos en UTF-8 sin BOM y terminaciones LF (`\n`).
