# VORTEX-ALFA-4 — Auditoría Matemática y Banco de Pruebas Offline de `LIQ_HAZARD_DIR` (Snapshot 15.66 h)

> **Veredicto Global**: **`FALSADO (NO-GO PARA M2 CON HISTÉRESIS 30m Y NO-GO PARA M3)` + `ESPERAR-72H` PARA ABLACIÓN `M2_0m` / BARRAS 1m DENSAS** | **Rama**: `main` | **Diff en `src/`, `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `scripts/vortex_alfa4_telegram.py`**: **`0 bytes`** | **Ventana Auditada**: `data_local/audit_v4_14h/` (`pulse_seq = 940`, `2026-12-11 22:21:36 UTC`, `4,432` trades cerrados + `74` abiertos = `4,506` en 4 brazos canónicos) | **Script Congelado**: [`scripts/research/test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py)

> [!IMPORTANT]
> **Rigor SCAR-LOCK, Cero Look-Ahead y Cero Listas Negras**: Ningún archivo productivo fue modificado. Ningún nombre de símbolo aparece en reglas, umbrales, FSM ni estimadores (solo en el desglose de asimetría y en los pliegues Leave-One-Symbol-Out). Toda serie se reconstruye estrictamente con eventos `ts_ns <= t` (los `18` trades previos a `pulse_seq = 1` usan fallback causal estricto sin mirar `pulse_seq = 1`). Todos los números proceden de la doble ejecución determinista de [`test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py) (`SHA-256 = cbb907f2354f934ed53111633f19f8ce81ece6f12a14991034e0ae87998c98d1`).

---

## 1. Veredicto Ejecutivo (`GO / NO-GO / ESPERAR-72H` y Falsación Activa)

### 1.1 Declaración Explícita de Falsación (`LIQ_HAZARD_DIR` vs Baseline Simétrico `M1`)

Bajo las reglas de falsación activa de esta auditoría, el predictor direccional **`LIQ_HAZARD_DIR` (`M2`: Bachelier-Lévy + `SER_30m` + histéresis `30 min` con salida `P_liq <= 0.5 * P_enter` y `|SER_30m| < 0.35`) queda FALSADO frente al baseline simétrico `M1a (sigma_60s <= 60)`** en la muestra de 15.66 h:

| Criterio de Falsación | Baseline Simétrico (`M1a: sig60<=60` / `M1b: Z_rv1s>=1.00`) | Mejor `M2` (`k=0.30, Pe=0.50, Ps=0.40`, Hist. 30m) | `M3` (`M2 + spread_byb <= 4.0` si `P_liq >= 0.10`) | Diagnóstico `M2_0m` (`k=0.30, Pe=0.50, Ps=0.40`, Sin Hist. 30m) | Veredicto |
|---|---|---|---|---|---|
| **Frontera de Pareto (4 brazos pooled)** | `M1a`: `38/38` Cat, `TP_Sac=33.5%`, **`MTM_d=+$193.47`** \| `M1b`: `38/38`, `36.6%`, `+$172.57` | `38/38` Cat, `TP_Sac=37.2%`, `MTM_d=+$187.40` (pierde `-$6.07` y `+3.7 pp` sac. vs `M1a`) | `38/38` Cat, `TP_Sac=44.0%`, `MTM_d=+$139.62` (peor en todo) | `38/38` Cat, **`TP_Sac=32.8%`**, **`MTM_d=+$218.71`** (`+$25.24` vs `M1a`) | **`M2` FALSADO** \| **`M3` NO-GO** |
| **Asimetría `M1_CycleV1 Control2000` (`RIVERUSDT`)** | `M1a`: `29/70` Long TPs, `1/1` Short Liq, `MTM_d=-$49.88` \| `M1b`: `19/70`, `1/1`, `-$57.39` | `25/70` Long TPs, `1/1` Short Liq, `MTM_d=-$48.98` (en `Pe=0.25..0.35` cae a `3..25/70`, `-$58.55..-$69.00`) | `17/70` Long TPs, `1/1` Short Liq, `MTM_d=-$65.61` | **`35/70` Long TPs**, `1/1` Short Liq, **`MTM_d=-$38.83`** (`+$18.56` vs `M1b`) | **`M2` FALSADO** (no elimina caída `-$57`) |
| **Discriminación `TAIL_300` / `TAIL_500` (Full)** | `sigma_60s`: `T300` `ROC=0.670 / PR=0.126`; `T500` `ROC=0.786 / PR=0.089` | `P_liq(k=0.30)`: `T300` `ROC=0.670 / PR=0.120`; `T500` `ROC=0.758 / PR=0.099`; **`CAT` `PR=0.131` (`3.4x` `sig60`)** | N/A (score idéntico con guarda de liquidez) | N/A (mismo score continuo `P_liq(d, t)`) | **`P_liq` FALSADO en `T300`** \| **Superior en `CAT PR-AUC`** |
| **LOSO `Ex-EDEN -> EDENUSDT`** | `M1a`: `28/28` Cat, `TP_Sac=90.3%`, **`MTM_d=+$180.57`** \| `M1b`: `+$171.11` | `28/28` Cat, `TP_Sac=98.0%`, `MTM_d=+$167.65` (`-$12.92` vs `M1a`) | Dominado | `16/28` Cat (`P_sym=0.55` elegido en `Ex-EDEN`), `MTM_d=-$9.20` | **`M2` y `M2_0m` FALSADOS** |
| **LOSO `Ex-RIVER -> RIVERUSDT`** | `M1a`: `10/10` Cat, `TP_Sac=46.9%`, `MTM_d=+$30.79` \| `M1b`: `+$9.95` | `10/10` Cat, `TP_Sac=60.5%`, `MTM_d=+$25.64` (`-$5.15` vs `M1a`) | Dominado | `10/10` Cat, `TP_Sac=42.7%`, **`MTM_d=+$50.69`** (`+$19.90` vs `M1a`) | **`M2` FALSADO** \| **`M2_0m` PASS** |

### 1.2 Diagnóstico Estructural del Porqué (Física vs Histéresis) y Decisión de Despliegue

1. **Veredicto inmediato**: **`NO-GO` para `M2` (histéresis `30 min` con `<= 0.5 * P_enter` y `|SER_30m| < 0.35`)** y **`NO-GO` para `M3` (guarda `spread_byb <= 4.0` cuando `P_liq >= 0.10`)**. La guarda de spread sacrifica TPs rentables de alta captura en libros anchos (`MTM_d` cae `-$47.78`, de `+$187.40` a `+$139.62`).
2. **La física continua de Bachelier-Lévy SÍ tiene señal direccional genuina en colas catastróficas**, pero la **histéresis de 30 min destruye el alfa**:
   - En eventos `CATASTROPHIC`, `P_liq(d, kappa=0.30)` logra **`PR-AUC = 0.156`** en cobertura de barras 1m (`0.131` muestra completa), multiplicando por **`3.6x` (`3.4x`)** a `sigma_60s` (`0.043 / 0.038`), por **`5.4x` (`7.3x`)** a `-Z_liq_rv1s` (`0.029 / 0.018`) y por **`6.2x`** al modelo sin deriva $P_0$ (`0.025 / 0.021`).
   - En `RIVERUSDT` (13:34:10 UTC Short liquidado), en el instante de entrada la física direccional separa limpiamente los lados (`P_liq(Short) = 0.91` vs `P_liq(Long) = 0.01`). Sin embargo, la cola de salida de `30 min` exigiendo `|SER_30m| < 0.35` y `P_liq <= 0.5 * P_enter` mantiene la cuarentena cerrada durante horas de tendencia limpia alcista (`12:30–16:15` en `RIVERUSDT`) y durante el rebote tras el crash, bloqueando TPs Long sanos (`25/70` retenidos en `M2` vs `35/70` en `M2_0m`).
   - Al retirar la histéresis de `30 min` (`M2_0m(k=0.30, Pe=0.50, Ps=0.40)`), el modelo pasa a **`+$218.71` MTM global** (`+$25.24` sobre `M1a` y `+$46.14` sobre `M1b`), con **menor sacrificio de TPs (`32.8%`)** que ambos baselines simétricos y `100%` de evitación catastrófica (`38/38`).
3. **Por qué `ESPERAR-72H` antes de cualquier cambio en `src/`**:
   - Incluso `M2_0m` falló el pliegue LOSO `Ex-EDEN -> EDEN` cuando el entrenamiento seleccionó `P_sym = 0.55` (`16/28` catastróficos, `-$9.20` MTM porque la tormenta inicial de `EDENUSDT` ocurre con $\sigma_{\text{eff}} \approx 510\text{–}630\text{ bps/h} \implies P_0 \in [0.44, 0.53]$).
   - En la reconstrucción offline sin cinta continua de mid-price, las barras causales de 1 min solo cubren el **`56.9%` de los trades (`2,520 / 4,432`)** con una mediana de **`16` actualizaciones/hora** (frente a `60/60` en el motor Rust en vivo).
   - Re-evaluar el script congelado sobre `data_local/audit_v4_72h/` permitirá verificar estabilidad fuera de muestra tras la apertura de los ciclos `CycleFlush` (`> 24 h`).

---

## 2. Derivación Matemática y Estabilidad Numérica (`Bachelier-Lévy`)

### 2.1 Fórmula Exacta de Primer Paso y Factorización Overflow-Safe de $T_2$

Modelando la excursión adversa logarítmica en bps sobre el horizonte $H = 24.0\text{ h}$ como movimiento browniano aritmético con deriva adversa $\mu_{\text{adv}} \in \mathbb{R}$ ($\text{bps}/\text{h}$) y difusión $\sigma_{1\text{h}} > 0$ ($\text{bps}/\sqrt{\text{h}}$) hacia la barrera de liquidación $B = 1944.5\text{ bps}$:
$$X_t = \mu_{\text{adv}}\, t + \sigma_{1\text{h}}\, W_t, \qquad P_{\text{liq}}(\mu_{\text{adv}}, \sigma_{1\text{h}}; H, B) = \mathbb{P}\!\left(\sup_{0 \le t \le H} X_t \ge B\right)$$

Por el principio de reflexión y la transformada de Girsanov, la solución cerrada es:
$$P_{\text{liq}} = \underbrace{\Phi\!\left(\frac{\mu_{\text{adv}}H - B}{\sigma_{1\text{h}}\sqrt{H}}\right)}_{T_1} + \underbrace{\exp\!\left(\frac{2\mu_{\text{adv}}B}{\sigma_{1\text{h}}^2}\right)\Phi\!\left(-\frac{\mu_{\text{adv}}H + B}{\sigma_{1\text{h}}\sqrt{H}}\right)}_{T_2}$$

La evaluación ingenua de $T_2$ falla catastróficamente en IEEE-754 cuando $\mu_{\text{adv}} \gg 0$ y $\sigma_{1\text{h}}$ es pequeña porque $\exp(2\mu_{\text{adv}}B/\sigma_{1\text{h}}^2) \to +\infty$ y $\Phi(\cdot) \to 0$, produciendo `Inf * 0.0 = NaN` (por ejemplo, $\mu_{\text{adv}} = +5000$, $\sigma_{1\text{h}} = 50 \implies 2\mu_{\text{adv}}B/\sigma^2 = 7778 > 709.78$).

Sea $z = \dfrac{\mu_{\text{adv}}H + B}{\sigma_{1\text{h}}\sqrt{2H}}$ y $\Phi(-x) = \frac{1}{2}\operatorname{erfc}(x/\sqrt{2})$. Usando $\operatorname{erfcx}(z) = e^{z^2}\operatorname{erfc}(z)$:
$$z^2 = \frac{(\mu_{\text{adv}}H + B)^2}{2\sigma_{1\text{h}}^2 H} \implies \frac{2\mu_{\text{adv}}B}{\sigma_{1\text{h}}^2} - z^2 = \frac{4\mu_{\text{adv}}BH - (\mu_{\text{adv}}H + B)^2}{2\sigma_{1\text{h}}^2 H} = -\frac{(\mu_{\text{adv}}H - B)^2}{2\sigma_{1\text{h}}^2 H} \le 0$$

Por tanto, implementamos dos ramas exactas libres de overflow:
1. **Rama $z \ge 0$**:
   $$T_2 = \frac{1}{2}\exp\!\left(-\frac{(\mu_{\text{adv}}H - B)^2}{2\sigma_{1\text{h}}^2 H}\right)\operatorname{erfcx}(z)$$
   donde el exponente es **estrictamente no-positivo ($\le 0$)** y $\operatorname{erfcx}(z) \in (0, 1]$ decrece monótonamente. Para $z \ge 10.0$, $\operatorname{erfcx}(z)$ se evalúa mediante la fracción continua de Laplace de $25$ términos (error relativo $< 10^{-12}$ incluso en $z = 10^{100}$); para $-26.0 \le z < 10.0$ mediante $\exp(z^2)\operatorname{erfc}(z)$.
2. **Rama $z < 0$** (implica $\mu_{\text{adv}} < -B/H < 0$, luego $2\mu_{\text{adv}}B/\sigma_{1\text{h}}^2 < 0$ estrictamente):
   $$T_2 = \exp\!\left(\frac{2\mu_{\text{adv}}B}{\sigma_{1\text{h}}^2}\right)\cdot \frac{1}{2}\operatorname{erfc}(z)$$
   evitando el crecimiento cuadrático $\exp(z^2)$ de $\operatorname{erfcx}(z<0)$, manteniendo continuidad $C^\infty$ en $z=0$ y convergiendo exactamente al límite asintótico de deriva protectora infinita $\exp(-2|\mu_{\text{adv}}|B/\sigma_{1\text{h}}^2)$.
3. **Guardas explícitas**:
   - `NaN` en cualquier entrada $\to 1.0$ (fail-closed seguro, cero `NaN` propagados).
   - $B \le 0 \to 1.0$; $H \le 0 \to 0.0$.
   - $\sigma_{1\text{h}} \le 0 \to 1.0\text{ si }\mu_{\text{adv}}H \ge B\text{ si no }0.0$ (límite determinista exacto).
   - $\mu_{\text{adv}} = +\infty \to 1.0$; $\mu_{\text{adv}} = -\infty \to 0.0$; $H = +\infty \to 1.0\text{ si }\mu_{\text{adv}} \ge 0\text{ si no }\exp(2\mu_{\text{adv}}B/\sigma_{1\text{h}}^2)$.
   - Saturación final a $[0.0, 1.0]$.

### 2.2 Estimadores Causales (`ts_ns <= t`) y Máquina de Estados con Histéresis

- **Barras causales de 1 min (`build_causal_symbol_series`)**: Para cada pulso de `regime_1m.jsonl` (`ts_ns`), el cursor consume únicamente observaciones `(obs_ts, px)` de fills, cierres, `funding_settlement` y `liquidation` con `obs_ts <= ts_ns` (`carry-forward` estricto desde el pasado; `0` interpolación hacia adelante).
- **Varianza realizable y variación bipotencial BNS (`60 min`)**: Con al menos `5` barras actualizadas en los últimos `60 min` (y `30 min` para `SER_30m`), se calcula:
  - $\text{SER}_{30\text{m}} = \frac{\ln(P_t / P_{t-30})}{\sum_{i=1}^{30}|\ln(P_{t-i+1}/P_{t-i})|} \in [-1, +1]$, $\text{ret}_{60\text{m}} = 10^4\ln(P_t/P_{t-60})$.
  - $\text{RV}_{1\text{h}} = \sum_{i=1}^{60} r_i^2$, $\sigma_{1\text{h,bar}} = \sqrt{\text{RV}_{1\text{h}}}$.
  - $\text{BV}_{1\text{h}}$ **insesgado en malla irregular** sobre los intervalos entre actualizaciones reales $\Delta t_k$:
    $$\text{BV}_{1\text{h}} = \frac{\pi}{2}\cdot\frac{\sum_k \Delta t_k}{\sum_{k\ge 2}\sqrt{\Delta t_k \Delta t_{k-1}}}\sum_{k\ge 2}|r^{\text{ir}}_k|\,|r^{\text{ir}}_{k-1}|$$
    que coincide exactamente con $(\pi/2)(60/59)\sum |r_i||r_{i-1}|$ en barras densas (`60/60`) y elimina la inflación artificial de saltos (`med=0.82 -> 0.025`) causada por ceros de `carry-forward` en snapshots offline.
  - $\text{jump\_ratio} = \max(0, \text{RV}_{1\text{h}} - \text{BV}_{1\text{h}})/\text{RV}_{1\text{h}}$, $\sigma_{\text{eff}} = \sigma_{1\text{h,bar}}\sqrt{1 + \text{jump\_ratio}}$ (con fallback limpio a $\sigma_{1\text{h,rv1s}}$ cuando faltan barras 1m, fijando $\text{SER}_{30\text{m}} = 0$, $\text{ret}_{60\text{m}} = 0$).
- **Deriva adversa encogida y FSM (`drain-only`)**:
  $$\mu_{\text{adv}}(d) = \kappa_\mu\, (\text{SER}_{30\text{m}})^2\, (-d \cdot \text{ret}_{60\text{m}}), \qquad d \in \{+1\ (\text{Long}),\, -1\ (\text{Short})\}$$
  Estados `{OPEN, BLOCK_LONG, BLOCK_SHORT, BLOCK_BOTH}`: entra en `BLOCK_d` si $(\mu_{\text{adv}}(d) > 0 \land P_{\text{liq}}(d) \ge P_{\text{enter}})$ o en `BLOCK_BOTH` si $P_0 \ge P_{\text{sym}}$; nunca cierra posiciones abiertas (`drain-only`); y solo libera el lado $d$ tras **`30 min` consecutivos** con $\neg(P_0 \ge P_{\text{sym}}) \land P_{\text{liq}}(d) \le 0.5 P_{\text{enter}} \land |\text{SER}_{30\text{m}}| < 0.35$.

---

## 3. Tablas Crudas Completas (`data_local/audit_v4_14h/`)

### 3.1 Cobertura Causal, Inventario y Microestructura

- **Ventana**: `run_id = v4_run_1796971295642423523`, `pulse_seq = 940` (`2026-12-11 22:21:36 UTC`), `bad_lines = 0`, `global_max_abs_drift_e8 = 0`, `Cycle V1==V2==V3 = True` (`M1_Cycle` y `M4_Cycle`).
- **Muestra de evaluación (4 brazos)**: `4,432` trades cerrados (`2,520/4,432 = 56.9%` con cobertura causal 1m) + `74` posiciones abiertas (`38/74` cubiertas) = **`4,506` entradas**, con `18` trades previos a `pulse_seq = 1` tratados sin look-ahead.
- **Microestructura (`2,577` puntos 1m válidos)**: `upd_60m med = 16` (`p90 = 30`), `sigma_1h_rv1s / sigma_1h_bar med = 1.07x` (`mean = 1.15x`), `jump_ratio` BNS irregular `med = 0.025` (`p90 = 0.477`), `|SER_30m| med = 0.373` (`p90 = 0.765`).

### 3.2 Benchmarks Comparativos `M0` vs `M1` vs `M2` vs `M2_0m` vs `M3` (por Brazo y por Tier)

#### Tabla 3.2A — Frontera de Pareto Global por Brazo (3 Tiers Sumados, Muestra Completa)

| Regla | `M1_Ref` (`19` Emg) | `M1_CycleV1` (`3` Liq) | `M4_Ref` (`13` Emg) | `M4_CycleV1` (`3` Liq) |
|---|---|---|---|---|
| `M0: Baseline (No Filter)` | `0/19` \| `s=0.0%` \| `R=$0.0` \| `M=$0.0` | `0/3` \| `s=0.0%` \| `R=$0.0` \| `M=$0.0` | `0/13` \| `s=0.0%` \| `R=$0.0` \| `M=$0.0` | `0/3` \| `s=0.0%` \| `R=$0.0` \| `M=$0.0` |
| **`M1a: sigma_60s <= 60`** | **`19/19`** \| `s=41.1%` \| `R=+$101.8` \| **`M=+$101.8`** | `3/3` \| `s=34.1%` \| `R=-$55.0` \| `M=-$42.4` | `13/13` \| `s=32.9%` \| `R=+$131.9` \| `M=+$131.9` | `3/3` \| `s=20.6%` \| `R=+$2.3` \| `M=+$2.3` |
| `M1b: Z_liq_rv1s >= 1.00` | `19/19` \| `s=48.3%` \| `R=+$83.5` \| `M=+$84.2` | `3/3` \| `s=37.0%` \| `R=-$63.7` \| `M=-$50.9` | `13/13` \| `s=34.1%` \| `R=+$132.6` \| `M=+$132.6` | `3/3` \| `s=19.1%` \| `R=+$6.6` \| `M=+$6.6` |
| `M1c: sig60<=60 & Z>=1.00` | `19/19` \| `s=50.9%` \| `R=+$77.3` \| `M=+$78.0` | `3/3` \| `s=39.5%` \| `R=-$71.1` \| `M=-$58.2` | `13/13` \| `s=35.7%` \| `R=+$127.9` \| `M=+$127.9` | `3/3` \| `s=21.2%` \| `R=+$1.9` \| `M=+$1.9` |
| `M2(k=0.30,Pe=0.15,Ps=0.40/0.55)` | `19/19` \| `s=63.4%` \| `R=+$51.8` \| `M=+$72.2` | `3/3` \| `s=57.0%` \| `R=-$102.2` \| `M=-$72.1` | `13/13` \| `s=50.0%` \| `R=+$107.7` \| `M=+$128.1` | `3/3` \| `s=39.8%` \| `R=-$22.9` \| `M=-$4.2` |
| `M2(k=0.30,Pe=0.25,Ps=0.40/0.55)` | `19/19` \| `s=61.8%` \| `R=+$56.0` \| `M=+$76.4` | `3/3` \| `s=56.5%` \| `R=-$97.8` \| `M=-$67.7` | `13/13` \| `s=48.8%` \| `R=+$111.0` \| `M=+$131.4` | `3/3` \| `s=38.3%` \| `R=-$19.6` \| `M=-$0.9` |
| `M2(k=0.30,Pe=0.35,Ps=0.40/0.55)` | `19/19` \| `s=52.6%` \| `R=+$84.8` \| `M=+$87.9` | `3/3` \| `s=44.2%` \| `R=-$67.2` \| `M=-$54.6` | `13/13` \| `s=45.1%` \| `R=+$119.8` \| `M=+$123.0` | `3/3` \| `s=33.7%` \| `R=-$10.8` \| `M=-$9.3` |
| **`M2(k=0.30,Pe=0.50,Ps=0.40/0.55)`** | `19/19` \| `s=48.0%` \| `R=+$90.7` \| `M=+$92.2` | `3/3` \| `s=34.4%` \| `R=-$52.4` \| `M=-$39.8` | `13/13` \| `s=36.9%` \| `R=+$130.5` \| `M=+$133.7` | `3/3` \| `s=23.4%` \| `R=-$0.1` \| `M=+$1.4` |
| `M2(k=0.50,Pe=0.15,Ps=0.40/0.55)` | `19/19` \| `s=63.4%` \| `R=+$51.8` \| `M=+$72.2` | `3/3` \| `s=57.0%` \| `R=-$102.2` \| `M=-$72.1` | `13/13` \| `s=50.6%` \| `R=+$107.3` \| `M=+$127.7` | `3/3` \| `s=40.5%` \| `R=-$23.3` \| `M=-$4.6` |
| `M2(k=0.50,Pe=0.25,Ps=0.40/0.55)` | `19/19` \| `s=62.1%` \| `R=+$55.5` \| `M=+$76.0` | `3/3` \| `s=56.8%` \| `R=-$99.0` \| `M=-$68.9` | `13/13` \| `s=50.0%` \| `R=+$108.8` \| `M=+$129.2` | `3/3` \| `s=39.8%` \| `R=-$21.8` \| `M=-$3.1` |
| `M2(k=0.50,Pe=0.35,Ps=0.40/0.55)` | `19/19` \| `s=60.5%` \| `R=+$60.5` \| `M=+$63.6` | `3/3` \| `s=53.8%` \| `R=-$91.9` \| `M=-$79.4` | `13/13` \| `s=46.3%` \| `R=+$118.3` \| `M=+$121.4` | `3/3` \| `s=35.2%` \| `R=-$12.3` \| `M=-$10.9` |
| `M2(k=0.50,Pe=0.50,Ps=0.40/0.55)` | `19/19` \| `s=53.3%` \| `R=+$83.0` \| `M=+$84.5` | `3/3` \| `s=43.7%` \| `R=-$67.3` \| `M=-$54.7` | `13/13` \| `s=42.1%` \| `R=+$121.8` \| `M=+$124.9` | `3/3` \| `s=29.8%` \| `R=-$8.8` \| `M=-$7.3` |
| `M2_0m(k=0.30,Pe=0.35,Ps=0.40)` | `19/19` \| `s=43.6%` \| `R=+$104.8` \| `M=+$104.8` | `3/3` \| `s=33.5%` \| `R=-$44.6` \| `M=-$32.0` | `13/13` \| `s=34.6%` \| `R=+$132.8` \| `M=+$132.8` | `3/3` \| `s=20.4%` \| `R=+$4.3` \| `M=+$4.3` |
| **`M2_0m(k=0.30,Pe=0.50,Ps=0.40)`** | **`19/19`** \| `s=41.0%` \| **`R=+$109.1`** \| **`M=+$109.1`** | **`3/3`** \| `s=31.5%` \| `R=-$42.1` \| **`M=-$29.5`** | **`13/13`** \| `s=33.6%` \| **`R=+$134.5`** \| **`M=+$134.5`** | **`3/3`** \| `s=19.9%` \| `R=+$4.6` \| `M=+$4.6` |
| `M3(k=0.30,Pe=0.15,Ps=0.40)` | `19/19` \| `s=66.6%` \| `R=+$44.9` \| `M=+$65.3` | `3/3` \| `s=60.8%` \| `R=-$109.4` \| `M=-$79.3` | `13/13` \| `s=50.4%` \| `R=+$106.6` \| `M=+$127.0` | `3/3` \| `s=40.2%` \| `R=-$24.0` \| `M=-$5.2` |
| `M3(k=0.30,Pe=0.25,Ps=0.40)` | `19/19` \| `s=65.4%` \| `R=+$45.8` \| `M=+$66.2` | `3/3` \| `s=60.5%` \| `R=-$107.9` \| `M=-$77.8` | `13/13` \| `s=49.2%` \| `R=+$109.9` \| `M=+$130.3` | `3/3` \| `s=38.8%` \| `R=-$20.7` \| `M=-$1.9` |
| `M3(k=0.30,Pe=0.35,Ps=0.40)` | `19/19` \| `s=58.1%` \| `R=+$62.9` \| `M=+$66.0` | `3/3` \| `s=50.7%` \| `R=-$88.3` \| `M=-$75.7` | `13/13` \| `s=45.8%` \| `R=+$117.7` \| `M=+$120.9` | `3/3` \| `s=34.5%` \| `R=-$12.8` \| `M=-$11.4` |
| `M3(k=0.30,Pe=0.50,Ps=0.40)` | `19/19` \| `s=53.9%` \| `R=+$68.7` \| `M=+$70.2` | `3/3` \| `s=41.3%` \| `R=-$73.7` \| `M=-$61.1` | `13/13` \| `s=37.8%` \| `R=+$128.3` \| `M=+$131.4` | `3/3` \| `s=24.5%` \| `R=-$2.3` \| `M=-$0.8` |
| `M3(k=0.50,Pe=0.50,Ps=0.40)` | `19/19` \| `s=58.8%` \| `R=+$61.0` \| `M=+$62.5` | `3/3` \| `s=50.3%` \| `R=-$87.9` \| `M=-$75.3` | `13/13` \| `s=42.7%` \| `R=+$120.2` \| `M=+$123.3` | `3/3` \| `s=30.6%` \| `R=-$10.4` \| `M=-$8.9` |

#### Tabla 3.2B — Desglose Exacto por Tier (`Micro64`, `Tier500`, `Control2000`)

| Brazo | Tier | Regla | `CatAv` | `LiqAv` | `TP_Sac%` | `ZmbAv` | `Real_d$` | `Open_d$` | `MTM_d$` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `M1_Ref` | `Micro64` | `M1a: sigma_60s <= 60` | `6/6` | `0/0` | `39.9%` | `0/7` | `+$7.46` | `$0.00` | `+$7.46` |
| `M1_Ref` | `Micro64` | `M1b: Z_liq_rv1s >= 1.00` | `6/6` | `0/0` | `46.1%` | `1/7` | `+$6.81` | `+$0.17` | `+$6.98` |
| `M1_Ref` | `Micro64` | `M2(k=0.30,Pe=0.35,Ps=0.40)` | `6/6` | `0/0` | `54.7%` | `1/7` | `+$6.05` | `+$0.14` | `+$6.19` |
| `M1_Ref` | `Micro64` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `6/6` | `0/0` | `46.6%` | `1/7` | `+$6.83` | `+$0.14` | `+$6.96` |
| `M1_Ref` | `Micro64` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `6/6` | `0/0` | `40.5%` | `0/7` | `+$7.59` | `$0.00` | `+$7.59` |
| `M1_Ref` | `Micro64` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `6/6` | `0/0` | `51.3%` | `1/7` | `+$6.24` | `+$0.14` | `+$6.38` |
| `M1_Ref` | `Tier500` | `M1a: sigma_60s <= 60` | `7/7` | `0/0` | `41.9%` | `0/7` | `+$19.23` | `$0.00` | `+$19.23` |
| `M1_Ref` | `Tier500` | `M1b: Z_liq_rv1s >= 1.00` | `7/7` | `0/0` | `49.7%` | `1/7` | `+$14.08` | `+$0.28` | `+$14.35` |
| `M1_Ref` | `Tier500` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `7/7` | `0/0` | `49.0%` | `1/7` | `+$15.58` | `+$0.67` | `+$16.25` |
| `M1_Ref` | `Tier500` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `7/7` | `0/0` | `41.4%` | `0/7` | `+$19.89` | `$0.00` | `+$19.89` |
| `M1_Ref` | `Tier500` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `7/7` | `0/0` | `55.4%` | `1/7` | `+$11.51` | `+$0.67` | `+$12.18` |
| `M1_Ref` | `Control2000` | `M1a: sigma_60s <= 60` | `6/6` | `0/0` | `41.7%` | `0/7` | `+$75.08` | `$0.00` | `+$75.08` |
| `M1_Ref` | `Control2000` | `M1b: Z_liq_rv1s >= 1.00` | `6/6` | `0/0` | `49.8%` | `1/7` | `+$62.59` | `+$0.28` | `+$62.86` |
| `M1_Ref` | `Control2000` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `6/6` | `0/0` | `48.8%` | `1/7` | `+$68.26` | `+$0.67` | `+$68.94` |
| `M1_Ref` | `Control2000` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `6/6` | `0/0` | `41.2%` | `0/7` | `+$81.60` | `$0.00` | `+$81.60` |
| `M1_Ref` | `Control2000` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `6/6` | `0/0` | `55.7%` | `1/7` | `+$50.92` | `+$0.67` | `+$51.59` |
| `M1_CycleV1` | `Micro64` | `M1a: sigma_60s <= 60` | `1/1` | `1/1` | `32.0%` | `2/8` | `+$1.56` | `+$3.52` | `+$5.08` |
| `M1_CycleV1` | `Micro64` | `M1b: Z_liq_rv1s >= 1.00` | `1/1` | `1/1` | `32.0%` | `2/8` | `+$1.60` | `+$3.52` | `+$5.12` |
| `M1_CycleV1` | `Micro64` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `30.1%` | `2/8` | `+$1.78` | `+$3.52` | `+$5.29` |
| `M1_CycleV1` | `Micro64` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `29.3%` | `2/8` | `+$1.82` | `+$3.52` | `+$5.34` |
| `M1_CycleV1` | `Micro64` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `36.9%` | `2/8` | `+$1.17` | `+$3.52` | `+$4.69` |
| `M1_CycleV1` | `Tier500` | `M1a: sigma_60s <= 60` | `1/1` | `1/1` | `31.4%` | `2/8` | `-$5.40` | `+$7.76` | `+$2.37` |
| `M1_CycleV1` | `Tier500` | `M1b: Z_liq_rv1s >= 1.00` | `1/1` | `1/1` | `32.8%` | `2/8` | `-$6.38` | `+$7.76` | `+$1.38` |
| `M1_CycleV1` | `Tier500` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `29.5%` | `2/8` | `-$3.91` | `+$7.76` | `+$3.85` |
| `M1_CycleV1` | `Tier500` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `28.7%` | `2/8` | `-$3.79` | `+$7.76` | `+$3.97` |
| `M1_CycleV1` | `Tier500` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `36.9%` | `2/8` | `-$7.95` | `+$7.76` | `-$0.19` |
| `M1_CycleV1` | `Control2000` | `M1a: sigma_60s <= 60` | `1/1` | `1/1` | `38.3%` | `1/7` | `-$51.17` | `+$1.29` | `-$49.88` |
| `M1_CycleV1` | `Control2000` | `M1b: Z_liq_rv1s >= 1.00` | `1/1` | `1/1` | `45.2%` | `2/7` | `-$58.95` | `+$1.57` | `-$57.39` |
| `M1_CycleV1` | `Control2000` | `M2(k=0.30,Pe=0.25,Ps=0.40)` | `1/1` | `1/1` | `61.0%` | `3/7` | `-$82.54` | `+$13.54` | `-$69.00` |
| `M1_CycleV1` | `Control2000` | `M2(k=0.30,Pe=0.35,Ps=0.40)` | `1/1` | `1/1` | `49.6%` | `1/7` | `-$59.84` | `+$1.29` | `-$58.55` |
| `M1_CycleV1` | `Control2000` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `42.3%` | `1/7` | `-$50.27` | `+$1.29` | `-$48.98` |
| `M1_CycleV1` | `Control2000` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `35.9%` | `1/7` | `-$40.12` | `+$1.29` | `-$38.83` |
| `M1_CycleV1` | `Control2000` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `1/1` | `1/1` | `49.2%` | `1/7` | `-$66.90` | `+$1.29` | `-$65.61` |
| `M4_Ref` | `Micro64` | `M1a / M1b / M2(Pe=0.50) / M2_0m / M3` | `4/4` | `0/0` | `33.4 / 34.8 / 37.4 / 34.0 / 38.2%` | `0..1/5` | `+$3.94 / +3.90 / +3.76 / +3.97 / +3.69` | `$0..+$1.23` | `+$3.94 / +3.90 / +4.98 / +3.97 / +4.91` |
| `M4_Ref` | `Tier500` | `M1a / M1b / M2(Pe=0.50) / M2_0m / M3` | `4/4` | `0/0` | `32.9 / 34.4 / 37.0 / 33.5 / 37.9%` | `0..1/5` | `+$13.23 / +13.30 / +12.77 / +13.87 / +12.21` | `$0..+$1.23` | `+$13.23 / +13.30 / +14.00 / +13.87 / +13.44` |
| `M4_Ref` | `Control2000` | `M1a / M1b / M2(Pe=0.50) / M2_0m / M3` | `5/5` | `0/0` | `32.2 / 32.8 / 36.3 / 33.1 / 37.3%` | `0..1/5` | `+$114.70 / +115.43 / +114.01 / +116.69 / +112.39` | `$0..+$0.67` | `+$114.70 / +115.43 / +114.68 / +116.69 / +113.06` |
| `M4_CycleV1` | `Micro64` | `M1a / M1b / M2(Pe=0.50) / M2_0m / M3` | `1/1` | `1/1` | `19.8 / 18.4 / 23.3 / 19.8 / 24.4%` | `0..1/5` | `+$2.97 / +3.09 / +2.88 / +3.05 / +2.81` | `$0..+$0.14` | `+$2.97 / +3.09 / +3.02 / +3.05 / +2.95` |
| `M4_CycleV1` | `Tier500` | `M1a / M1b / M2(Pe=0.50) / M2_0m / M3` | `1/1` | `1/1` | `20.9 / 19.4 / 23.5 / 20.1 / 24.6%` | `0..1/5` | `+$5.82 / +6.55 / +5.75 / +6.36 / +5.19` | `$0..+$0.67` | `+$5.82 / +6.55 / +6.42 / +6.36 / +5.86` |
| `M4_CycleV1` | `Control2000` | `M1a / M1b / M2(Pe=0.50) / M2_0m / M3` | `1/1` | `1/1` | `21.3 / 19.7 / 23.2 / 19.7 / 24.4%` | `0..1/5` | `-$6.53 / -3.01 / -8.70 / -4.82 / -10.31` | `$0..+$0.67` | `-$6.53 / -3.01 / -8.03 / -4.82 / -9.64` |

*(Nota: las filas completas línea-por-línea de `M4_Ref` y `M4_CycleV1` aparecen íntegras en la Sección 4.)*

#### Tabla 3.2C — Separación Explícita: Subconjunto `(a)` Cobertura Causal 1m (`N = 2,558`) vs `(b)` Muestra Completa (`N = 4,506`)

| Subconjunto | Regla | `M1_Ref` | `M1_CycleV1` | `M4_Ref` | `M4_CycleV1` |
|---|---|---|---|---|---|
| **`(a) 1m_bar_cov`** (`n=2,558`) | `M1a: sigma_60s <= 60` | `16/16` \| `s=49.1%` \| `M=+$34.7` | `3/3` \| `s=40.8%` \| `M=-$25.1` | `10/10` \| `s=49.1%` \| `M=+$52.2` | `3/3` \| `s=24.2%` \| `M=+$12.8` |
| `(a) 1m_bar_cov` | `M1b: Z_liq_rv1s >= 1.00` | `16/16` \| `s=60.6%` \| `M=+$17.5` | `3/3` \| `s=45.9%` \| `M=-$33.0` | `10/10` \| `s=51.1%` \| `M=+$53.1` | `3/3` \| `s=20.9%` \| `M=+$17.2` |
| `(a) 1m_bar_cov` | `M2(k=0.30,Pe=0.35,Ps=0.40)` | `16/16` \| `s=67.5%` \| `M=+$15.0` | `3/3` \| `s=56.9%` \| `M=-$39.9` | `10/10` \| `s=68.5%` \| `M=+$43.0` | `3/3` \| `s=51.5%` \| `M=+$3.2` |
| `(a) 1m_bar_cov` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `16/16` \| `s=61.7%` \| `M=+$18.1` | `3/3` \| `s=43.1%` \| `M=-$27.3` | `10/10` \| `s=55.5%` \| `M=+$51.3` | `3/3` \| `s=30.4%` \| `M=+$11.6` |
| `(a) 1m_bar_cov` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `16/16` \| `s=51.5%` \| `M=+$33.7` | `3/3` \| `s=38.5%` \| `M=-$18.0` | `10/10` \| `s=50.8%` \| `M=+$54.5` | `3/3` \| `s=23.6%` \| `M=+$14.6` |
| `(a) 1m_bar_cov` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `16/16` \| `s=65.6%` \| `M=+$9.1` | `3/3` \| `s=48.3%` \| `M=-$36.7` | `10/10` \| `s=56.0%` \| `M=+$50.7` | `3/3` \| `s=31.3%` \| `M=+$10.9` |
| **`(b) Full_sample`** (`n=4,506`) | `M1a: sigma_60s <= 60` | `19/19` \| `s=41.1%` \| `M=+$101.8` | `3/3` \| `s=34.1%` \| `M=-$42.4` | `13/13` \| `s=32.9%` \| `M=+$131.9` | `3/3` \| `s=20.6%` \| `M=+$2.3` |
| `(b) Full_sample` | `M1b: Z_liq_rv1s >= 1.00` | `19/19` \| `s=48.3%` \| `M=+$84.2` | `3/3` \| `s=37.0%` \| `M=-$50.9` | `13/13` \| `s=34.1%` \| `M=+$132.6` | `3/3` \| `s=19.1%` \| `M=+$6.6` |
| `(b) Full_sample` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `19/19` \| `s=48.0%` \| `M=+$92.2` | `3/3` \| `s=34.4%` \| `M=-$39.8` | `13/13` \| `s=36.9%` \| `M=+$133.7` | `3/3` \| `s=23.4%` \| `M=+$1.4` |
| `(b) Full_sample` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `19/19` \| `s=41.0%` \| `M=+$109.1` | `3/3` \| `s=31.5%` \| `M=-$29.5` | `13/13` \| `s=33.6%` \| `M=+$134.5` | `3/3` \| `s=19.9%` \| `M=+$4.6` |

### 3.3 Prueba de Asimetría Crítica (`RIVERUSDT` y `EDENUSDT`) y Spotlight `M1_CycleV1 Control2000`

#### Tabla 3.3A — Descomposición Direccional `Long` vs `Short` en `RIVERUSDT` y `EDENUSDT`

| Brazo | Símbolo | Regla | `L_Blk` | `S_Blk` | `L_CatAv` | `S_CatAv` | `L_MTM_d$` | `S_MTM_d$` |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `M1_Ref` | `RIVERUSDT` | `M1a: sigma_60s <= 60` | `105/204` | `82/188` | `2/2` | `5/5` | `-$16.57` | `+$51.64` |
| `M1_Ref` | `RIVERUSDT` | `M1b: Z_liq_rv1s >= 1.00` | `137/204` | `134/188` | `2/2` | `5/5` | `-$20.95` | `+$43.16` |
| `M1_Ref` | `RIVERUSDT` | `M2(k=0.30,Pe=0.25,Ps=0.40)` | `194/204` | `150/188` | `2/2` | `5/5` | `-$35.22` | `+$42.42` |
| `M1_Ref` | `RIVERUSDT` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `118/204` | `138/188` | `2/2` | `5/5` | `-$11.95` | `+$43.77` |
| `M1_Ref` | `RIVERUSDT` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `85/204` | `86/188` | `2/2` | `5/5` | `-$5.04` | `+$51.60` |
| `M1_CycleV1` | `RIVERUSDT` | `M1a: sigma_60s <= 60` | `86/158` | `48/124` | `0/0` | `3/3` | `-$19.59` | `+$15.31` |
| `M1_CycleV1` | `RIVERUSDT` | `M1b: Z_liq_rv1s >= 1.00` | `94/158` | `71/124` | `0/0` | `3/3` | `-$21.82` | `+$9.56` |
| `M1_CycleV1` | `RIVERUSDT` | `M2(k=0.30,Pe=0.25,Ps=0.40)` | `148/158` | `86/124` | `0/0` | `3/3` | `-$35.96` | `+$8.83` |
| `M1_CycleV1` | `RIVERUSDT` | `M2(k=0.30,Pe=0.35,Ps=0.40)` | `78/158` | `85/124` | `0/0` | `3/3` | `-$15.11` | `+$8.59` |
| `M1_CycleV1` | `RIVERUSDT` | `M2(k=0.30,Pe=0.50,Ps=0.40)` | `78/158` | `78/124` | `0/0` | `3/3` | `-$15.11` | `+$8.93` |
| `M1_CycleV1` | `RIVERUSDT` | `M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `68/158` | `54/124` | `0/0` | `3/3` | `-$10.44` | `+$14.58` |
| `M1_CycleV1` | `RIVERUSDT` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `103/158` | `111/124` | `0/0` | `3/3` | `-$25.12` | `+$3.40` |
| `M1_Ref` | `EDENUSDT` | `M1a / M1b / M2(Pe=0.50) / M2_0m` | `134..153/159` | `249..275/284` | `3/3` | `9/9` | `-$4.86..-10.47` | `+$71.63..+75.05` |
| `M4_Ref` | `EDENUSDT` | `M1a / M1b / M2(Pe=0.50) / M2_0m` | `146..161/161` | `183..198/201` | `7/7` | `6/6` | `+$67.56..+70.91` | `+$65.04..+66.98` |
| `M4_CycleV1` | `EDENUSDT` | `M1a / M1b / M2(Pe=0.50) / M2_0m` | `77..89/89` | `78..81/84` | `3/3` | `0/0` | `+$18.41..+19.46` | `-$12.49..-14.52` |

#### Tabla 3.3B — Spotlight `M1_CycleV1 Control2000` (`RIVERUSDT` Long TPs vs Liquidación Short)

| Regla | `RV Long TP Kept` | `RV Short Liq Av` | `RV_L_d$` | `RV_S_d$` | `C2_All_TP_Sac%` | `C2_Real_d$` | `C2_MTM_d$` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `M0: Baseline (No Filter)` | `70/70` | `0/1` | `$0.00` | `$0.00` | `0.0%` | `$0.00` | `$0.00` |
| `M1a: sigma_60s <= 60` | `29/70` | `1/1` | `-$23.89` | `+$3.18` | `38.3%` | `-$51.17` | `-$49.88` |
| `M1b: Z_liq_rv1s >= 1.00` | `19/70` | `1/1` | `-$25.71` | `-$2.34` | `45.2%` | `-$58.95` | `-$57.39` |
| `M2(k=0.30,Pe=0.25,Ps=0.40)` | `3/70` | `1/1` | `-$36.57` | `-$2.53` | `61.0%` | `-$82.54` | `-$69.00` |
| `M2(k=0.30,Pe=0.35,Ps=0.40)` | `25/70` | `1/1` | `-$20.41` | `-$2.77` | `49.6%` | `-$59.84` | `-$58.55` |
| `M2(k=0.30,Pe=0.50,Ps=0.40)` | `25/70` | `1/1` | `-$20.41` | `-$2.65` | `42.3%` | `-$50.27` | `-$48.98` |
| **`M2_0m(k=0.30,Pe=0.50,Ps=0.40)`** | **`35/70`** | **`1/1`** | **`-$15.74`** | **`+$2.84`** | **`35.9%`** | **`-$40.12`** | **`-$38.83`** |
| `M3(k=0.30,Pe=0.50,Ps=0.40)` | `17/70` | `1/1` | `-$28.44` | `-$6.50` | `49.2%` | `-$66.90` | `-$65.61` |

### 3.4 Benchmark Estadístico sobre Etiquetas Proxy de Cola Severa (`TAIL_300`, `TAIL_500`, `CATASTROPHIC`)

Prevalencias exactas:
- **`(a) 1m_bar_cov`**: `TAIL_300 = 194 / 2,558 (7.58%)`, `TAIL_500 = 89 / 2,520 (3.53%)`, `CATASTROPHIC = 32 / 2,520 (1.27%)`.
- **`(b) Full_sample`**: `TAIL_300 = 271 / 4,506 (6.01%)`, `TAIL_500 = 137 / 4,432 (3.09%)`, `CATASTROPHIC = 38 / 4,432 (0.86%)`.

#### Tabla 3.4A — `ROC-AUC` y `PR-AUC` de Scores Continuos

| Subconjunto | Score | `TAIL_300 ROC` | `TAIL_300 PR` | `TAIL_500 ROC` | `TAIL_500 PR` | `CAT ROC` | `CAT PR` |
|---|---|---:|---:|---:|---:|---:|---:|
| `(a) 1m_bar_cov` | `P_liq(d, k=0.30)` | `0.562` | `0.123` | `0.705` | **`0.114`** | **`0.807`** | **`0.156`** |
| `(a) 1m_bar_cov` | `P_liq(d, k=0.50)` | `0.554` | `0.107` | `0.690` | `0.093` | `0.797` | `0.115` |
| `(a) 1m_bar_cov` | `P_0(mu=0, sig_eff)` | `0.560` | `0.096` | `0.692` | `0.067` | `0.726` | `0.025` |
| `(a) 1m_bar_cov` | `sigma_60s_bps` | **`0.569`** | **`0.127`** | `0.709` | `0.076` | `0.800` | `0.043` |
| `(a) 1m_bar_cov` | `-Z_liq_rv1s` | `0.561` | `0.103` | **`0.712`** | `0.070` | `0.726` | `0.029` |
| `(b) Full_sample` | `P_liq(d, k=0.30)` | `0.670` | `0.120` | `0.758` | **`0.099`** | `0.832` | **`0.131`** |
| `(b) Full_sample` | `P_liq(d, k=0.50)` | `0.661` | `0.108` | `0.750` | `0.086` | `0.829` | `0.098` |
| `(b) Full_sample` | `P_0(mu=0, sig_eff)` | `0.670` | `0.101` | `0.752` | `0.068` | `0.779` | `0.021` |
| `(b) Full_sample` | `sigma_60s_bps` | `0.670` | **`0.126`** | **`0.786`** | `0.089` | **`0.851`** | `0.038` |
| `(b) Full_sample` | `-Z_liq_rv1s` | **`0.676`** | `0.105` | `0.766` | `0.068` | `0.761` | `0.018` |

#### Tabla 3.4B — Puntos de Operación (`Recall / Precision / FPR / F1`)

| Subconjunto | Detector | `TAIL_300` (`Rec/Prec/FPR/F1`) | `TAIL_500` (`Rec/Prec/FPR/F1`) | `CATASTROPHIC` (`Rec/Prec/FPR`) |
|---|---|---|---|---|
| `(a) 1m_bar_cov` | `M1a: sig60 > 60` | `0.55 / 0.10 / 0.43 / 0.16` | `0.80 / 0.06 / 0.43 / 0.12` | `1.00 / 0.03 / 0.43` |
| `(a) 1m_bar_cov` | `M1b: Z_rv1s < 1.00` | `0.56 / 0.09 / 0.49 / 0.15` | `0.91 / 0.06 / 0.48 / 0.12` | `1.00 / 0.03 / 0.49` |
| `(a) 1m_bar_cov` | `Inst P_liq(0.30) >= 0.35` | `0.56 / 0.09 / 0.46 / 0.16` | `0.80 / 0.06 / 0.47 / 0.11` | `1.00 / 0.03 / 0.47` |
| `(a) 1m_bar_cov` | `FSM M2(k=0.30,Pe=0.50,Ps=0.40)` | `0.55 / 0.08 / 0.51 / 0.14` | `0.82 / 0.06 / 0.51 / 0.11` | `1.00 / 0.02 / 0.51` |
| `(a) 1m_bar_cov` | `FSM M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `0.51 / 0.09 / 0.44 / 0.15` | `0.80 / 0.06 / 0.43 / 0.12` | `1.00 / 0.03 / 0.44` |
| `(a) 1m_bar_cov` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `0.58 / 0.08 / 0.54 / 0.14` | `0.89 / 0.06 / 0.53 / 0.11` | `1.00 / 0.02 / 0.54` |
| `(b) Full_sample` | `M1a: sig60 > 60` | `0.61 / 0.11 / 0.32 / 0.18` | `0.82 / 0.07 / 0.33 / 0.14` | `1.00 / 0.03 / 0.34` |
| `(b) Full_sample` | `M1b: Z_rv1s < 1.00` | `0.60 / 0.10 / 0.35 / 0.17` | `0.88 / 0.07 / 0.35 / 0.13` | `1.00 / 0.02 / 0.37` |
| `(b) Full_sample` | `Inst P_liq(0.30) >= 0.35` | `0.60 / 0.10 / 0.34 / 0.18` | `0.80 / 0.07 / 0.34 / 0.13` | `1.00 / 0.02 / 0.35` |
| `(b) Full_sample` | `Inst P_liq(0.30) >= 0.50` | `0.49 / 0.10 / 0.27 / 0.17` | `0.69 / 0.07 / 0.27 / 0.14` | `0.89 / 0.03 / 0.28` |
| `(b) Full_sample` | `FSM M2(k=0.30,Pe=0.50,Ps=0.40)` | `0.61 / 0.10 / 0.36 / 0.17` | `0.84 / 0.07 / 0.36 / 0.13` | `1.00 / 0.02 / 0.37` |
| `(b) Full_sample` | `FSM M2_0m(k=0.30,Pe=0.50,Ps=0.40)` | `0.56 / 0.10 / 0.31 / 0.17` | `0.80 / 0.07 / 0.32 / 0.14` | `1.00 / 0.03 / 0.33` |
| `(b) Full_sample` | `M3(k=0.30,Pe=0.50,Ps=0.40)` | `0.63 / 0.09 / 0.40 / 0.16` | `0.88 / 0.07 / 0.40 / 0.12` | `1.00 / 0.02 / 0.41` |

#### Tabla 3.4C — Lead-Time (Minutos de Anticipación en los 38 Eventos Catastróficos)

| Sensor | Capturados | Lead Contiguo Pre-Entrada (`med / mean / max`) | Lead Total a Cierre Catastrófico (`med / mean`) | Traza `RIVERUSDT Short` (`13:34:10 -> 14:40:35`) | Traza `EDENUSDT Long` (`11:09:20 -> 21:00:12`) |
|---|---:|---:|---:|---|---|
| `M1a: sig60 > 60` | `38/38` | `14.7 / 24.4 / 127.2 m` | `38.0 / 100.5 m` | `+6.6 m` (`+73.0 m` a liq) | `+26.7 m` (`+617.6 m` a liq) |
| `M1b: Z_rv1s < 1.00` | `38/38` | `186.6 / 193.8 / 490.2 m` | `201.4 / 270.0 m` | `+18.6 m` (`+85.0 m` a liq) | `+266.7 m` (`+857.6 m` a liq) |
| `Inst P_liq(k=0.30) >= 0.25` | `38/38` | `98.0 / 111.0 / 186.6 m` | `113.0 / 187.1 m` | `+46.6 m` (`+113.0 m` a liq) | `+181.7 m` (`+772.6 m` a liq) |
| `Inst P_liq(k=0.30) >= 0.35` | `38/38` | `98.0 / 93.4 / 186.6 m` | `98.7 / 169.6 m` | `+10.6 m` (`+77.0 m` a liq) | `+181.7 m` (`+772.6 m` a liq) |
| `Inst P_liq(k=0.30) >= 0.50` | `34/38` | `14.0 / 70.0 / 181.7 m` | `74.0 / 142.8 m` | `+7.6 m` (`+74.0 m` a liq) | `+181.7 m` (`+772.6 m` a liq) |
| `M2(k=0.30,Pe=0.35,Ps=0.40)` | `38/38` | `244.0 / 246.4 / 490.2 m` | `270.0 / 322.5 m` | `+278.6 m` (`+345.0 m` a liq) | `+266.7 m` (`+857.6 m` a liq) |
| `M2(k=0.30,Pe=0.50,Ps=0.40)` | `38/38` | `176.0 / 196.9 / 490.2 m` | `192.0 / 273.0 m` | `+43.6 m` (`+110.0 m` a liq) | `+266.7 m` (`+857.6 m` a liq) |

### 3.5 Validación Cruzada Leave-One-Symbol-Out (`LOSO`)

| Pliegue LOSO | Modelo (Congelado en Train) | `CatAv` | `TP_Sac%` | `Real_d$` | `MTM_d$` | `T300(All) Rec/Pr/FPR/F1` | `T500(All) Rec/Pr/FPR/F1` | `T300/T500 F1 (1m_cov)` | Veredicto Pliegue |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| `Ex-EDEN -> EDENUSDT` | **`M1a: sig60 <= 60`** | **`28/28`** | **`90.3%`** | **`+$176.69`** | **`+$180.57`** | `0.98 / 0.11 / 0.89 / 0.20` | `1.00 / 0.09 / 0.90 / 0.17` | `0.172 / 0.144` | Baseline |
| `Ex-EDEN -> EDENUSDT` | `M1b: Z_rv1s >= 1.00` | `28/28` | `94.8%` | `+$167.23` | `+$171.11` | `0.96 / 0.11 / 0.94 / 0.19` | `0.97 / 0.08 / 0.95 / 0.16` | `0.163 / 0.137` | Baseline |
| `Ex-EDEN -> EDENUSDT` | `M2[Pareto/F1]: (0.30,0.50,0.40)` | `28/28` | `98.0%` | `+$157.69` | `+$167.65` | `1.00 / 0.11 / 0.98 / 0.19` | `1.00 / 0.08 / 0.98 / 0.16` | `0.154 / 0.130` | **`FALSADO`** (`-$12.92` vs `M1a`) |
| `Ex-EDEN -> EDENUSDT` | `M2_0m[Pareto/F1]: (0.30,0.50,0.55)` | `16/28` | `82.2%` | `-$9.20` | `-$9.20` | `0.71 / 0.09 / 0.82 / 0.16` | `0.71 / 0.07 / 0.82 / 0.13` | `0.143 / 0.127` | **`FALSADO`** (`16/28` Cat) |
| `Ex-RIVER -> RIVERUSDT` | `M1a: sig60 <= 60` | `10/10` | `46.9%` | `+$22.09` | `+$30.79` | `0.64 / 0.08 / 0.46 / 0.14` | `0.52 / 0.03 / 0.47 / 0.06` | `0.136 / 0.072` | Baseline |
| `Ex-RIVER -> RIVERUSDT` | `M1b: Z_rv1s >= 1.00` | `10/10` | `64.1%` | `+$0.26` | `+$9.95` | `1.00 / 0.09 / 0.63 / 0.16` | `1.00 / 0.05 / 0.64 / 0.09` | `0.161 / 0.098` | Baseline |
| `Ex-RIVER -> RIVERUSDT` | `M2[Pareto/F1]: (0.30,0.50,0.40)` | `10/10` | `60.5%` | `+$16.95` | `+$25.64` | `0.79 / 0.07 / 0.60 / 0.14` | `0.62 / 0.03 / 0.61 / 0.06` | `0.130 / 0.063` | **`FALSADO`** (`-$5.15` vs `M1a`) |
| `Ex-RIVER -> RIVERUSDT` | **`M2_0m[Pareto/F1]: (0.30,0.50,0.40)`** | **`10/10`** | **`42.7%`** | **`+$42.00`** | **`+$50.69`** | **`0.74 / 0.10 / 0.41 / 0.17`** | `0.52 / 0.04 / 0.43 / 0.07` | **`0.165 / 0.074`** | **`PASS`** (`+$19.90` vs `M1a`) |

---

## 4. Salida Cruda Sin Editar (`--self-test`, Determinismo e Integridad `git`)

### 4.1 Batería Adversarial `--self-test` (Salida Cruda Literal)

```text
$ python scripts/research/test_liq_predictor_offline.py --self-test
[PASS] 1. Bachelier-Levy Accuracy, Erfcx & Edge Guards
[PASS] 2. Strict Causal Invariance (Zero Look-Ahead)
[PASS] 3. Hysteresis Anti-Flicker (Dead-Cat Bounce)
[PASS] 4. Drain-Only Asymmetry & No Symbol Blacklist
ALL 4 SELF-TEST SUITES PASSED
```

### 4.2 Doble Corrida Determinista y Resumen Crudo de Falsación

```text
SHA256_RUN1: cbb907f2354f934ed53111633f19f8ce81ece6f12a14991034e0ae87998c98d1
SHA256_RUN2: cbb907f2354f934ed53111633f19f8ce81ece6f12a14991034e0ae87998c98d1
STDOUT_BYTES: 35596 LINES: 313
TRACEBACK_COUNT: 0 NAN_COUNT: 0 INF_COUNT: 0
```

<details>
<summary>Salida cruda completa sin editar de <code>python scripts/research/test_liq_predictor_offline.py --snapshot-dir data_local/audit_v4_14h</code> (313 líneas)</summary>

```text
============================================================================================================
[SECTION 1] SNAPSHOT INTEGRITY, CAUSAL 1M-BAR COVERAGE & MICROSTRUCTURE
============================================================================================================
Snapshot dir     : data_local/audit_v4_14h | run_id=v4_run_1796971295642423523
latest_state.json: pulse_seq=940 ts=2026-12-11 22:21:36 UTC | bad_lines=0 | drift_e8=0
Cycle V1==V2==V3 : {'M1_Cycle': True, 'M4_Cycle': True}
Eval sample (4a) : closed=4432 (1m_bar_cov=2520/4432 [56.9%]) | open=74 (1m_bar_cov=38/74) | pre_pulse1=18
1m-bar valid pts : n=2577 | upd_60m med=16 p90=30 | sig_rv1s/sig_bar med=1.07x mean=1.15x
BNS jump & SER30 : BV_1h irregular jump_ratio med=0.025 p90=0.477 | |SER_30m| med=0.373 p90=0.765

============================================================================================================
[SECTION 2] BENCHMARKS M0 vs M1 vs M2 (HYST 30m) vs M2_0m (DIAG) vs M3 (+LIQ GUARD)
============================================================================================================
Selected M2 (best Pareto full-sample): M2(k=0.30,Pe=0.50,Ps=0.40) | M2_0m: M2_0m(k=0.30,Pe=0.50,Ps=0.40) | M3: M3(k=0.30,Pe=0.50,Ps=0.40)

-- Table 2A: Arm-Level Pareto Frontier (All 3 Tiers Summed per Arm) --
Rule                        | M1_Ref                       | M1_CycleV1                   | M4_Ref                       | M4_CycleV1                  
M0: Baseline (No Filter)    |  0/19 s= 0.0% R=  -0.0 M=  -0.0 |  0/ 3 s= 0.0% R=  +0.0 M=  +0.0 |  0/13 s= 0.0% R=  -0.0 M=  -0.0 |  0/ 3 s= 0.0% R=  +0.0 M=  +0.0
M1a: sigma_60s <= 60        | 19/19 s=41.1% R=+101.8 M=+101.8 |  3/ 3 s=34.1% R= -55.0 M= -42.4 | 13/13 s=32.9% R=+131.9 M=+131.9 |  3/ 3 s=20.6% R=  +2.3 M=  +2.3
M1b: Z_liq_rv1s >= 1.00     | 19/19 s=48.3% R= +83.5 M= +84.2 |  3/ 3 s=37.0% R= -63.7 M= -50.9 | 13/13 s=34.1% R=+132.6 M=+132.6 |  3/ 3 s=19.1% R=  +6.6 M=  +6.6
M1c: sig60<=60 & Z>=1.00    | 19/19 s=50.9% R= +77.3 M= +78.0 |  3/ 3 s=39.5% R= -71.1 M= -58.2 | 13/13 s=35.7% R=+127.9 M=+127.9 |  3/ 3 s=21.2% R=  +1.9 M=  +1.9
M2(k=0.30,Pe=0.15,Ps=0.40)  | 19/19 s=63.4% R= +51.8 M= +72.2 |  3/ 3 s=57.0% R=-102.2 M= -72.1 | 13/13 s=50.0% R=+107.7 M=+128.1 |  3/ 3 s=39.8% R= -22.9 M=  -4.2
M2(k=0.30,Pe=0.15,Ps=0.55)  | 19/19 s=63.4% R= +51.8 M= +72.2 |  3/ 3 s=57.0% R=-102.2 M= -72.1 | 13/13 s=50.0% R=+107.7 M=+128.1 |  3/ 3 s=39.8% R= -22.9 M=  -4.2
M2(k=0.30,Pe=0.25,Ps=0.40)  | 19/19 s=61.8% R= +56.0 M= +76.4 |  3/ 3 s=56.5% R= -97.8 M= -67.7 | 13/13 s=48.8% R=+111.0 M=+131.4 |  3/ 3 s=38.3% R= -19.6 M=  -0.9
M2(k=0.30,Pe=0.25,Ps=0.55)  | 19/19 s=61.8% R= +56.0 M= +76.4 |  3/ 3 s=56.5% R= -97.8 M= -67.7 | 13/13 s=48.8% R=+111.0 M=+131.4 |  3/ 3 s=38.3% R= -19.6 M=  -0.9
M2(k=0.30,Pe=0.35,Ps=0.40)  | 19/19 s=52.6% R= +84.8 M= +87.9 |  3/ 3 s=44.2% R= -67.2 M= -54.6 | 13/13 s=45.1% R=+119.8 M=+123.0 |  3/ 3 s=33.7% R= -10.8 M=  -9.3
M2(k=0.30,Pe=0.35,Ps=0.55)  | 19/19 s=52.6% R= +84.8 M= +87.9 |  3/ 3 s=44.2% R= -67.2 M= -54.6 | 13/13 s=45.1% R=+119.8 M=+123.0 |  3/ 3 s=33.7% R= -10.8 M=  -9.3
M2(k=0.30,Pe=0.50,Ps=0.40)  | 19/19 s=48.0% R= +90.7 M= +92.2 |  3/ 3 s=34.4% R= -52.4 M= -39.8 | 13/13 s=36.9% R=+130.5 M=+133.7 |  3/ 3 s=23.4% R=  -0.1 M=  +1.4
M2(k=0.30,Pe=0.50,Ps=0.55)  | 19/19 s=48.0% R= +90.7 M= +92.2 |  3/ 3 s=34.4% R= -52.4 M= -39.8 | 13/13 s=36.9% R=+130.5 M=+133.7 |  3/ 3 s=23.4% R=  -0.1 M=  +1.4
M2(k=0.50,Pe=0.15,Ps=0.40)  | 19/19 s=63.4% R= +51.8 M= +72.2 |  3/ 3 s=57.0% R=-102.2 M= -72.1 | 13/13 s=50.6% R=+107.3 M=+127.7 |  3/ 3 s=40.5% R= -23.3 M=  -4.6
M2(k=0.50,Pe=0.15,Ps=0.55)  | 19/19 s=63.4% R= +51.8 M= +72.2 |  3/ 3 s=57.0% R=-102.2 M= -72.1 | 13/13 s=50.6% R=+107.3 M=+127.7 |  3/ 3 s=40.5% R= -23.3 M=  -4.6
M2(k=0.50,Pe=0.25,Ps=0.40)  | 19/19 s=62.1% R= +55.5 M= +76.0 |  3/ 3 s=56.8% R= -99.0 M= -68.9 | 13/13 s=50.0% R=+108.8 M=+129.2 |  3/ 3 s=39.8% R= -21.8 M=  -3.1
M2(k=0.50,Pe=0.25,Ps=0.55)  | 19/19 s=62.1% R= +55.5 M= +76.0 |  3/ 3 s=56.8% R= -99.0 M= -68.9 | 13/13 s=50.0% R=+108.8 M=+129.2 |  3/ 3 s=39.8% R= -21.8 M=  -3.1
M2(k=0.50,Pe=0.35,Ps=0.40)  | 19/19 s=60.5% R= +60.5 M= +63.6 |  3/ 3 s=53.8% R= -91.9 M= -79.4 | 13/13 s=46.3% R=+118.3 M=+121.4 |  3/ 3 s=35.2% R= -12.3 M= -10.9
M2(k=0.50,Pe=0.35,Ps=0.55)  | 19/19 s=60.5% R= +60.5 M= +63.6 |  3/ 3 s=53.8% R= -91.9 M= -79.4 | 13/13 s=46.3% R=+118.3 M=+121.4 |  3/ 3 s=35.2% R= -12.3 M= -10.9
M2(k=0.50,Pe=0.50,Ps=0.40)  | 19/19 s=53.3% R= +83.0 M= +84.5 |  3/ 3 s=43.7% R= -67.3 M= -54.7 | 13/13 s=42.1% R=+121.8 M=+124.9 |  3/ 3 s=29.8% R=  -8.8 M=  -7.3
M2(k=0.50,Pe=0.50,Ps=0.55)  | 19/19 s=53.3% R= +83.0 M= +84.5 |  3/ 3 s=43.7% R= -67.3 M= -54.7 | 13/13 s=42.1% R=+121.8 M=+124.9 |  3/ 3 s=29.8% R=  -8.8 M=  -7.3
M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 19/19 s=41.0% R=+109.1 M=+109.1 |  3/ 3 s=31.5% R= -42.1 M= -29.5 | 13/13 s=33.6% R=+134.5 M=+134.5 |  3/ 3 s=19.9% R=  +4.6 M=  +4.6
M2_0m(k=0.30,Pe=0.35,Ps=0.40) | 19/19 s=43.6% R=+104.8 M=+104.8 |  3/ 3 s=33.5% R= -44.6 M= -32.0 | 13/13 s=34.6% R=+132.8 M=+132.8 |  3/ 3 s=20.4% R=  +4.3 M=  +4.3
M3(k=0.30,Pe=0.15,Ps=0.40)  | 19/19 s=66.6% R= +44.9 M= +65.3 |  3/ 3 s=60.8% R=-109.4 M= -79.3 | 13/13 s=50.4% R=+106.6 M=+127.0 |  3/ 3 s=40.2% R= -24.0 M=  -5.2
M3(k=0.30,Pe=0.25,Ps=0.40)  | 19/19 s=65.4% R= +45.8 M= +66.2 |  3/ 3 s=60.5% R=-107.9 M= -77.8 | 13/13 s=49.2% R=+109.9 M=+130.3 |  3/ 3 s=38.8% R= -20.7 M=  -1.9
M3(k=0.30,Pe=0.35,Ps=0.40)  | 19/19 s=58.1% R= +62.9 M= +66.0 |  3/ 3 s=50.7% R= -88.3 M= -75.7 | 13/13 s=45.8% R=+117.7 M=+120.9 |  3/ 3 s=34.5% R= -12.8 M= -11.4
M3(k=0.30,Pe=0.50,Ps=0.40)  | 19/19 s=53.9% R= +68.7 M= +70.2 |  3/ 3 s=41.3% R= -73.7 M= -61.1 | 13/13 s=37.8% R=+128.3 M=+131.4 |  3/ 3 s=24.5% R=  -2.3 M=  -0.8
M3(k=0.50,Pe=0.15,Ps=0.40)  | 19/19 s=66.6% R= +44.9 M= +65.3 |  3/ 3 s=60.7% R=-109.0 M= -78.8 | 13/13 s=50.9% R=+106.7 M=+127.1 |  3/ 3 s=40.9% R= -23.8 M=  -5.1
M3(k=0.50,Pe=0.25,Ps=0.40)  | 19/19 s=65.6% R= +45.3 M= +65.7 |  3/ 3 s=60.6% R=-108.6 M= -78.5 | 13/13 s=50.3% R=+108.2 M=+128.6 |  3/ 3 s=40.1% R= -22.4 M=  -3.6
M3(k=0.50,Pe=0.35,Ps=0.40)  | 19/19 s=64.3% R= +48.2 M= +51.3 |  3/ 3 s=58.3% R=-102.9 M= -90.3 | 13/13 s=46.9% R=+116.7 M=+119.8 |  3/ 3 s=35.9% R= -13.9 M= -12.4
M3(k=0.50,Pe=0.50,Ps=0.40)  | 19/19 s=58.8% R= +61.0 M= +62.5 |  3/ 3 s=50.3% R= -87.9 M= -75.3 | 13/13 s=42.7% R=+120.2 M=+123.3 |  3/ 3 s=30.6% R= -10.4 M=  -8.9

-- Table 2B: Per-Tier Breakdown (Micro64, Tier500, Control2000) --
Arm        Tier        Rule                        | CatAv LiqAv TP_Sac% ZmbAv  Real_d$  Open_d$   MTM_d$
M1_Ref     Micro64     M0: Baseline (No Filter)    |  0/ 6  0/ 0    0.0%  0/ 7    -0.00    -0.00    -0.00
M1_Ref     Micro64     M1a: sigma_60s <= 60        |  6/ 6  0/ 0   39.9%  0/ 7    +7.46    -0.00    +7.46
M1_Ref     Micro64     M1b: Z_liq_rv1s >= 1.00     |  6/ 6  0/ 0   46.1%  1/ 7    +6.81    +0.17    +6.98
M1_Ref     Micro64     M2(k=0.30,Pe=0.25,Ps=0.40)  |  6/ 6  0/ 0   63.2%  2/ 7    +5.07    +0.31    +5.38
M1_Ref     Micro64     M2(k=0.30,Pe=0.35,Ps=0.40)  |  6/ 6  0/ 0   54.7%  1/ 7    +6.05    +0.14    +6.19
M1_Ref     Micro64     M2(k=0.30,Pe=0.50,Ps=0.40)  |  6/ 6  0/ 0   46.6%  1/ 7    +6.83    +0.14    +6.96
M1_Ref     Micro64     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  6/ 6  0/ 0   40.5%  0/ 7    +7.59    -0.00    +7.59
M1_Ref     Micro64     M3(k=0.30,Pe=0.50,Ps=0.40)  |  6/ 6  0/ 0   51.3%  1/ 7    +6.24    +0.14    +6.38
M1_Ref     Tier500     M0: Baseline (No Filter)    |  0/ 7  0/ 0    0.0%  0/ 7    +0.00    +0.00    +0.00
M1_Ref     Tier500     M1a: sigma_60s <= 60        |  7/ 7  0/ 0   41.9%  0/ 7   +19.23    +0.00   +19.23
M1_Ref     Tier500     M1b: Z_liq_rv1s >= 1.00     |  7/ 7  0/ 0   49.7%  1/ 7   +14.08    +0.28   +14.35
M1_Ref     Tier500     M2(k=0.30,Pe=0.25,Ps=0.40)  |  7/ 7  0/ 0   61.3%  4/ 7    +8.02    +6.42   +14.44
M1_Ref     Tier500     M2(k=0.30,Pe=0.35,Ps=0.40)  |  7/ 7  0/ 0   51.5%  2/ 7   +14.12    +1.46   +15.58
M1_Ref     Tier500     M2(k=0.30,Pe=0.50,Ps=0.40)  |  7/ 7  0/ 0   49.0%  1/ 7   +15.58    +0.67   +16.25
M1_Ref     Tier500     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  7/ 7  0/ 0   41.4%  0/ 7   +19.89    +0.00   +19.89
M1_Ref     Tier500     M3(k=0.30,Pe=0.50,Ps=0.40)  |  7/ 7  0/ 0   55.4%  1/ 7   +11.51    +0.67   +12.18
M1_Ref     Control2000 M0: Baseline (No Filter)    |  0/ 6  0/ 0    0.0%  0/ 7    +0.00    -0.00    -0.00
M1_Ref     Control2000 M1a: sigma_60s <= 60        |  6/ 6  0/ 0   41.7%  0/ 7   +75.08    +0.00   +75.08
M1_Ref     Control2000 M1b: Z_liq_rv1s >= 1.00     |  6/ 6  0/ 0   49.8%  1/ 7   +62.59    +0.28   +62.86
M1_Ref     Control2000 M2(k=0.30,Pe=0.25,Ps=0.40)  |  6/ 6  0/ 0   60.7%  4/ 7   +42.91   +13.71   +56.62
M1_Ref     Control2000 M2(k=0.30,Pe=0.35,Ps=0.40)  |  6/ 6  0/ 0   51.2%  2/ 7   +64.65    +1.46   +66.11
M1_Ref     Control2000 M2(k=0.30,Pe=0.50,Ps=0.40)  |  6/ 6  0/ 0   48.8%  1/ 7   +68.26    +0.67   +68.94
M1_Ref     Control2000 M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  6/ 6  0/ 0   41.2%  0/ 7   +81.60    +0.00   +81.60
M1_Ref     Control2000 M3(k=0.30,Pe=0.50,Ps=0.40)  |  6/ 6  0/ 0   55.7%  1/ 7   +50.92    +0.67   +51.59
M1_CycleV1 Micro64     M0: Baseline (No Filter)    |  0/ 1  0/ 1    0.0%  0/ 8    +0.00    +0.00    +0.00
M1_CycleV1 Micro64     M1a: sigma_60s <= 60        |  1/ 1  1/ 1   32.0%  2/ 8    +1.56    +3.52    +5.08
M1_CycleV1 Micro64     M1b: Z_liq_rv1s >= 1.00     |  1/ 1  1/ 1   32.0%  2/ 8    +1.60    +3.52    +5.12
M1_CycleV1 Micro64     M2(k=0.30,Pe=0.25,Ps=0.40)  |  1/ 1  1/ 1   54.5%  3/ 8    -0.11    +4.12    +4.01
M1_CycleV1 Micro64     M2(k=0.30,Pe=0.35,Ps=0.40)  |  1/ 1  1/ 1   41.5%  2/ 8    +0.98    +3.52    +4.50
M1_CycleV1 Micro64     M2(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   30.1%  2/ 8    +1.78    +3.52    +5.29
M1_CycleV1 Micro64     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  1/ 1  1/ 1   29.3%  2/ 8    +1.82    +3.52    +5.34
M1_CycleV1 Micro64     M3(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   36.9%  2/ 8    +1.17    +3.52    +4.69
M1_CycleV1 Tier500     M0: Baseline (No Filter)    |  0/ 1  0/ 1    0.0%  0/ 8    -0.00    +0.00    -0.00
M1_CycleV1 Tier500     M1a: sigma_60s <= 60        |  1/ 1  1/ 1   31.4%  2/ 8    -5.40    +7.76    +2.37
M1_CycleV1 Tier500     M1b: Z_liq_rv1s >= 1.00     |  1/ 1  1/ 1   32.8%  2/ 8    -6.38    +7.76    +1.38
M1_CycleV1 Tier500     M2(k=0.30,Pe=0.25,Ps=0.40)  |  1/ 1  1/ 1   53.4%  3/ 8   -15.18   +12.45    -2.73
M1_CycleV1 Tier500     M2(k=0.30,Pe=0.35,Ps=0.40)  |  1/ 1  1/ 1   40.7%  2/ 8    -8.36    +7.76    -0.59
M1_CycleV1 Tier500     M2(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   29.5%  2/ 8    -3.91    +7.76    +3.85
M1_CycleV1 Tier500     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  1/ 1  1/ 1   28.7%  2/ 8    -3.79    +7.76    +3.97
M1_CycleV1 Tier500     M3(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   36.9%  2/ 8    -7.95    +7.76    -0.19
M1_CycleV1 Control2000 M0: Baseline (No Filter)    |  0/ 1  0/ 1    0.0%  0/ 7    +0.00    -0.00    -0.00
M1_CycleV1 Control2000 M1a: sigma_60s <= 60        |  1/ 1  1/ 1   38.3%  1/ 7   -51.17    +1.29   -49.88
M1_CycleV1 Control2000 M1b: Z_liq_rv1s >= 1.00     |  1/ 1  1/ 1   45.2%  2/ 7   -58.95    +1.57   -57.39
M1_CycleV1 Control2000 M2(k=0.30,Pe=0.25,Ps=0.40)  |  1/ 1  1/ 1   61.0%  3/ 7   -82.54   +13.54   -69.00
M1_CycleV1 Control2000 M2(k=0.30,Pe=0.35,Ps=0.40)  |  1/ 1  1/ 1   49.6%  1/ 7   -59.84    +1.29   -58.55
M1_CycleV1 Control2000 M2(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   42.3%  1/ 7   -50.27    +1.29   -48.98
M1_CycleV1 Control2000 M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  1/ 1  1/ 1   35.9%  1/ 7   -40.12    +1.29   -38.83
M1_CycleV1 Control2000 M3(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   49.2%  1/ 7   -66.90    +1.29   -65.61
M4_Ref     Micro64     M0: Baseline (No Filter)    |  0/ 4  0/ 0    0.0%  0/ 5    -0.00    +0.00    -0.00
M4_Ref     Micro64     M1a: sigma_60s <= 60        |  4/ 4  0/ 0   33.4%  0/ 5    +3.94    +0.00    +3.94
M4_Ref     Micro64     M1b: Z_liq_rv1s >= 1.00     |  4/ 4  0/ 0   34.8%  0/ 5    +3.90    +0.00    +3.90
M4_Ref     Micro64     M2(k=0.30,Pe=0.25,Ps=0.40)  |  4/ 4  0/ 0   49.3%  2/ 5    +2.87    +1.83    +4.70
M4_Ref     Micro64     M2(k=0.30,Pe=0.35,Ps=0.40)  |  4/ 4  0/ 0   45.6%  1/ 5    +3.21    +1.23    +4.43
M4_Ref     Micro64     M2(k=0.30,Pe=0.50,Ps=0.40)  |  4/ 4  0/ 0   37.4%  1/ 5    +3.76    +1.23    +4.98
M4_Ref     Micro64     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  4/ 4  0/ 0   34.0%  0/ 5    +3.97    +0.00    +3.97
M4_Ref     Micro64     M3(k=0.30,Pe=0.50,Ps=0.40)  |  4/ 4  0/ 0   38.2%  1/ 5    +3.69    +1.23    +4.91
M4_Ref     Tier500     M0: Baseline (No Filter)    |  0/ 4  0/ 0    0.0%  0/ 5    -0.00    +0.00    -0.00
M4_Ref     Tier500     M1a: sigma_60s <= 60        |  4/ 4  0/ 0   32.9%  0/ 5   +13.23    +0.00   +13.23
M4_Ref     Tier500     M1b: Z_liq_rv1s >= 1.00     |  4/ 4  0/ 0   34.4%  0/ 5   +13.30    +0.00   +13.30
M4_Ref     Tier500     M2(k=0.30,Pe=0.25,Ps=0.40)  |  4/ 4  0/ 0   48.6%  2/ 5    +7.53    +5.91   +13.44
M4_Ref     Tier500     M2(k=0.30,Pe=0.35,Ps=0.40)  |  4/ 4  0/ 0   44.8%  1/ 5    +9.72    +1.23   +10.94
M4_Ref     Tier500     M2(k=0.30,Pe=0.50,Ps=0.40)  |  4/ 4  0/ 0   37.0%  1/ 5   +12.77    +1.23   +14.00
M4_Ref     Tier500     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  4/ 4  0/ 0   33.5%  0/ 5   +13.87    +0.00   +13.87
M4_Ref     Tier500     M3(k=0.30,Pe=0.50,Ps=0.40)  |  4/ 4  0/ 0   37.9%  1/ 5   +12.21    +1.23   +13.44
M4_Ref     Control2000 M0: Baseline (No Filter)    |  0/ 5  0/ 0    0.0%  0/ 5    +0.00    -0.00    +0.00
M4_Ref     Control2000 M1a: sigma_60s <= 60        |  5/ 5  0/ 0   32.2%  0/ 5  +114.70    -0.00  +114.70
M4_Ref     Control2000 M1b: Z_liq_rv1s >= 1.00     |  5/ 5  0/ 0   32.8%  0/ 5  +115.43    -0.00  +115.43
M4_Ref     Control2000 M2(k=0.30,Pe=0.25,Ps=0.40)  |  5/ 5  0/ 0   48.6%  2/ 5  +100.57   +12.64  +113.22
M4_Ref     Control2000 M2(k=0.30,Pe=0.35,Ps=0.40)  |  5/ 5  0/ 0   45.0%  1/ 5  +106.91    +0.67  +107.58
M4_Ref     Control2000 M2(k=0.30,Pe=0.50,Ps=0.40)  |  5/ 5  0/ 0   36.3%  1/ 5  +114.01    +0.67  +114.68
M4_Ref     Control2000 M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  5/ 5  0/ 0   33.1%  0/ 5  +116.69    -0.00  +116.69
M4_Ref     Control2000 M3(k=0.30,Pe=0.50,Ps=0.40)  |  5/ 5  0/ 0   37.3%  1/ 5  +112.39    +0.67  +113.06
M4_CycleV1 Micro64     M0: Baseline (No Filter)    |  0/ 1  0/ 1    0.0%  0/ 5    -0.00    +0.00    -0.00
M4_CycleV1 Micro64     M1a: sigma_60s <= 60        |  1/ 1  1/ 1   19.8%  0/ 5    +2.97    +0.00    +2.97
M4_CycleV1 Micro64     M1b: Z_liq_rv1s >= 1.00     |  1/ 1  1/ 1   18.4%  0/ 5    +3.09    +0.00    +3.09
M4_CycleV1 Micro64     M2(k=0.30,Pe=0.25,Ps=0.40)  |  1/ 1  1/ 1   38.2%  2/ 5    +2.00    +0.74    +2.74
M4_CycleV1 Micro64     M2(k=0.30,Pe=0.35,Ps=0.40)  |  1/ 1  1/ 1   33.6%  1/ 5    +2.33    +0.14    +2.47
M4_CycleV1 Micro64     M2(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   23.3%  1/ 5    +2.88    +0.14    +3.02
M4_CycleV1 Micro64     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  1/ 1  1/ 1   19.8%  0/ 5    +3.05    +0.00    +3.05
M4_CycleV1 Micro64     M3(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   24.4%  1/ 5    +2.81    +0.14    +2.95
M4_CycleV1 Tier500     M0: Baseline (No Filter)    |  0/ 1  0/ 1    0.0%  0/ 5    +0.00    +0.00    +0.00
M4_CycleV1 Tier500     M1a: sigma_60s <= 60        |  1/ 1  1/ 1   20.9%  0/ 5    +5.82    +0.00    +5.82
M4_CycleV1 Tier500     M1b: Z_liq_rv1s >= 1.00     |  1/ 1  1/ 1   19.4%  0/ 5    +6.55    +0.00    +6.55
M4_CycleV1 Tier500     M2(k=0.30,Pe=0.25,Ps=0.40)  |  1/ 1  1/ 1   38.4%  2/ 5    +0.51    +5.35    +5.87
M4_CycleV1 Tier500     M2(k=0.30,Pe=0.35,Ps=0.40)  |  1/ 1  1/ 1   33.6%  1/ 5    +2.70    +0.67    +3.37
M4_CycleV1 Tier500     M2(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   23.5%  1/ 5    +5.75    +0.67    +6.42
M4_CycleV1 Tier500     M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  1/ 1  1/ 1   20.1%  0/ 5    +6.36    +0.00    +6.36
M4_CycleV1 Tier500     M3(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   24.6%  1/ 5    +5.19    +0.67    +5.86
M4_CycleV1 Control2000 M0: Baseline (No Filter)    |  0/ 1  0/ 1    0.0%  0/ 5    +0.00    -0.00    -0.00
M4_CycleV1 Control2000 M1a: sigma_60s <= 60        |  1/ 1  1/ 1   21.3%  0/ 5    -6.53    -0.00    -6.53
M4_CycleV1 Control2000 M1b: Z_liq_rv1s >= 1.00     |  1/ 1  1/ 1   19.7%  0/ 5    -3.01    -0.00    -3.01
M4_CycleV1 Control2000 M2(k=0.30,Pe=0.25,Ps=0.40)  |  1/ 1  1/ 1   38.2%  2/ 5   -22.13   +12.64    -9.49
M4_CycleV1 Control2000 M2(k=0.30,Pe=0.35,Ps=0.40)  |  1/ 1  1/ 1   33.9%  1/ 5   -15.80    +0.67   -15.12
M4_CycleV1 Control2000 M2(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   23.2%  1/ 5    -8.70    +0.67    -8.03
M4_CycleV1 Control2000 M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  1/ 1  1/ 1   19.7%  0/ 5    -4.82    -0.00    -4.82
M4_CycleV1 Control2000 M3(k=0.30,Pe=0.50,Ps=0.40)  |  1/ 1  1/ 1   24.4%  1/ 5   -10.31    +0.67    -9.64

-- Table 2C: Subset (a) Causal 1m-Bar Covered vs Subset (b) Full Sample --
  [(a) 1m_bar_covered] total_items=2558
    M0: Baseline (No Filter)    | M1_Ref:0/16 sac= 0.0% M=  +0.0 | M1_CycleV1:0/3 sac= 0.0% M=  -0.0 | M4_Ref:0/10 sac= 0.0% M=  +0.0 | M4_CycleV1:0/3 sac= 0.0% M=  -0.0
    M1a: sigma_60s <= 60        | M1_Ref:16/16 sac=49.1% M= +34.7 | M1_CycleV1:3/3 sac=40.8% M= -25.1 | M4_Ref:10/10 sac=49.1% M= +52.2 | M4_CycleV1:3/3 sac=24.2% M= +12.8
    M1b: Z_liq_rv1s >= 1.00     | M1_Ref:16/16 sac=60.6% M= +17.5 | M1_CycleV1:3/3 sac=45.9% M= -33.0 | M4_Ref:10/10 sac=51.1% M= +53.1 | M4_CycleV1:3/3 sac=20.9% M= +17.2
    M2(k=0.30,Pe=0.25,Ps=0.40)  | M1_Ref:16/16 sac=79.4% M= +10.8 | M1_CycleV1:3/3 sac=73.5% M= -44.2 | M4_Ref:10/10 sac=73.2% M= +54.6 | M4_CycleV1:3/3 sac=59.2% M= +14.8
    M2(k=0.30,Pe=0.35,Ps=0.40)  | M1_Ref:16/16 sac=67.5% M= +15.0 | M1_CycleV1:3/3 sac=56.9% M= -39.9 | M4_Ref:10/10 sac=68.5% M= +43.0 | M4_CycleV1:3/3 sac=51.5% M=  +3.2
    M2(k=0.30,Pe=0.50,Ps=0.40)  | M1_Ref:16/16 sac=61.7% M= +18.1 | M1_CycleV1:3/3 sac=43.1% M= -27.3 | M4_Ref:10/10 sac=55.5% M= +51.3 | M4_CycleV1:3/3 sac=30.4% M= +11.6
    M2_0m(k=0.30,Pe=0.50,Ps=0.40) | M1_Ref:16/16 sac=51.5% M= +33.7 | M1_CycleV1:3/3 sac=38.5% M= -18.0 | M4_Ref:10/10 sac=50.8% M= +54.5 | M4_CycleV1:3/3 sac=23.6% M= +14.6
    M3(k=0.30,Pe=0.50,Ps=0.40)  | M1_Ref:16/16 sac=65.6% M=  +9.1 | M1_CycleV1:3/3 sac=48.3% M= -36.7 | M4_Ref:10/10 sac=56.0% M= +50.7 | M4_CycleV1:3/3 sac=31.3% M= +10.9
  [(b) Full_sample] total_items=4506
    M0: Baseline (No Filter)    | M1_Ref:0/19 sac= 0.0% M=  -0.0 | M1_CycleV1:0/3 sac= 0.0% M=  +0.0 | M4_Ref:0/13 sac= 0.0% M=  -0.0 | M4_CycleV1:0/3 sac= 0.0% M=  +0.0
    M1a: sigma_60s <= 60        | M1_Ref:19/19 sac=41.1% M=+101.8 | M1_CycleV1:3/3 sac=34.1% M= -42.4 | M4_Ref:13/13 sac=32.9% M=+131.9 | M4_CycleV1:3/3 sac=20.6% M=  +2.3
    M1b: Z_liq_rv1s >= 1.00     | M1_Ref:19/19 sac=48.3% M= +84.2 | M1_CycleV1:3/3 sac=37.0% M= -50.9 | M4_Ref:13/13 sac=34.1% M=+132.6 | M4_CycleV1:3/3 sac=19.1% M=  +6.6
    M2(k=0.30,Pe=0.25,Ps=0.40)  | M1_Ref:19/19 sac=61.8% M= +76.4 | M1_CycleV1:3/3 sac=56.5% M= -67.7 | M4_Ref:13/13 sac=48.8% M=+131.4 | M4_CycleV1:3/3 sac=38.3% M=  -0.9
    M2(k=0.30,Pe=0.35,Ps=0.40)  | M1_Ref:19/19 sac=52.6% M= +87.9 | M1_CycleV1:3/3 sac=44.2% M= -54.6 | M4_Ref:13/13 sac=45.1% M=+123.0 | M4_CycleV1:3/3 sac=33.7% M=  -9.3
    M2(k=0.30,Pe=0.50,Ps=0.40)  | M1_Ref:19/19 sac=48.0% M= +92.2 | M1_CycleV1:3/3 sac=34.4% M= -39.8 | M4_Ref:13/13 sac=36.9% M=+133.7 | M4_CycleV1:3/3 sac=23.4% M=  +1.4
    M2_0m(k=0.30,Pe=0.50,Ps=0.40) | M1_Ref:19/19 sac=41.0% M=+109.1 | M1_CycleV1:3/3 sac=31.5% M= -29.5 | M4_Ref:13/13 sac=33.6% M=+134.5 | M4_CycleV1:3/3 sac=19.9% M=  +4.6
    M3(k=0.30,Pe=0.50,Ps=0.40)  | M1_Ref:19/19 sac=53.9% M= +70.2 | M1_CycleV1:3/3 sac=41.3% M= -61.1 | M4_Ref:13/13 sac=37.8% M=+131.4 | M4_CycleV1:3/3 sac=24.5% M=  -0.8

============================================================================================================
[SECTION 3] CRITICAL ASYMMETRY TEST (RIVERUSDT & EDENUSDT) & Control2000 SPOTLIGHT
============================================================================================================
-- Table 3A: Directional Blocking Decomposition on RIVERUSDT & EDENUSDT --
Arm        Symbol    Rule                        |   L_Blk   S_Blk | L_CatAv S_CatAv | L_MTM_d$ S_MTM_d$
M1_Ref     RIVERUSDT M1a: sigma_60s <= 60        | 105/204  82/188 |   2/  2   5/  5 |   -16.57   +51.64
M1_Ref     RIVERUSDT M1b: Z_liq_rv1s >= 1.00     | 137/204 134/188 |   2/  2   5/  5 |   -20.95   +43.16
M1_Ref     RIVERUSDT M2(k=0.30,Pe=0.25,Ps=0.40)  | 194/204 150/188 |   2/  2   5/  5 |   -35.22   +42.42
M1_Ref     RIVERUSDT M2(k=0.30,Pe=0.35,Ps=0.40)  | 118/204 144/188 |   2/  2   5/  5 |   -11.95   +43.48
M1_Ref     RIVERUSDT M2(k=0.30,Pe=0.50,Ps=0.40)  | 118/204 138/188 |   2/  2   5/  5 |   -11.95   +43.77
M1_Ref     RIVERUSDT M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  85/204  86/188 |   2/  2   5/  5 |    -5.04   +51.60
M1_Ref     RIVERUSDT M3(k=0.30,Pe=0.50,Ps=0.40)  | 143/204 171/188 |   2/  2   5/  5 |   -23.95   +38.24
M1_CycleV1 RIVERUSDT M1a: sigma_60s <= 60        |  86/158  48/124 |   0/  0   3/  3 |   -19.59   +15.31
M1_CycleV1 RIVERUSDT M1b: Z_liq_rv1s >= 1.00     |  94/158  71/124 |   0/  0   3/  3 |   -21.82    +9.56
M1_CycleV1 RIVERUSDT M2(k=0.30,Pe=0.25,Ps=0.40)  | 148/158  86/124 |   0/  0   3/  3 |   -35.96    +8.83
M1_CycleV1 RIVERUSDT M2(k=0.30,Pe=0.35,Ps=0.40)  |  78/158  85/124 |   0/  0   3/  3 |   -15.11    +8.59
M1_CycleV1 RIVERUSDT M2(k=0.30,Pe=0.50,Ps=0.40)  |  78/158  78/124 |   0/  0   3/  3 |   -15.11    +8.93
M1_CycleV1 RIVERUSDT M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  68/158  54/124 |   0/  0   3/  3 |   -10.44   +14.58
M1_CycleV1 RIVERUSDT M3(k=0.30,Pe=0.50,Ps=0.40)  | 103/158 111/124 |   0/  0   3/  3 |   -25.12    +3.40
M1_Ref     EDENUSDT  M1a: sigma_60s <= 60        | 134/159 249/284 |   3/  3   9/  9 |    -4.86   +75.05
M1_Ref     EDENUSDT  M1b: Z_liq_rv1s >= 1.00     | 137/159 260/284 |   3/  3   9/  9 |    -8.33   +74.39
M1_Ref     EDENUSDT  M2(k=0.30,Pe=0.25,Ps=0.40)  | 153/159 275/284 |   3/  3   9/  9 |   -10.47   +71.63
M1_Ref     EDENUSDT  M2(k=0.30,Pe=0.35,Ps=0.40)  | 153/159 275/284 |   3/  3   9/  9 |   -10.47   +71.63
M1_Ref     EDENUSDT  M2(k=0.30,Pe=0.50,Ps=0.40)  | 153/159 275/284 |   3/  3   9/  9 |   -10.47   +71.63
M1_Ref     EDENUSDT  M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 150/159 265/284 |   3/  3   9/  9 |    -9.87   +73.23
M1_Ref     EDENUSDT  M3(k=0.30,Pe=0.50,Ps=0.40)  | 153/159 278/284 |   3/  3   9/  9 |   -10.47   +71.07
M1_CycleV1 EDENUSDT  M1a: sigma_60s <= 60        |  96/ 99 153/155 |   0/  0   0/  0 |    -8.03   -25.14
M1_CycleV1 EDENUSDT  M1b: Z_liq_rv1s >= 1.00     |  99/ 99 155/155 |   0/  0   0/  0 |    -8.98   -25.23
M1_CycleV1 EDENUSDT  M2(k=0.30,Pe=0.25,Ps=0.40)  |  99/ 99 152/155 |   0/  0   0/  0 |    -8.98   -24.68
M1_CycleV1 EDENUSDT  M2(k=0.30,Pe=0.35,Ps=0.40)  |  99/ 99 152/155 |   0/  0   0/  0 |    -8.98   -24.68
M1_CycleV1 EDENUSDT  M2(k=0.30,Pe=0.50,Ps=0.40)  |  99/ 99 152/155 |   0/  0   0/  0 |    -8.98   -24.68
M1_CycleV1 EDENUSDT  M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  99/ 99 152/155 |   0/  0   0/  0 |    -8.98   -24.68
M1_CycleV1 EDENUSDT  M3(k=0.30,Pe=0.50,Ps=0.40)  |  99/ 99 155/155 |   0/  0   0/  0 |    -8.98   -25.23
M4_Ref     EDENUSDT  M1a: sigma_60s <= 60        | 146/161 183/201 |   7/  7   6/  6 |   +70.91   +65.68
M4_Ref     EDENUSDT  M1b: Z_liq_rv1s >= 1.00     | 158/161 200/201 |   7/  7   6/  6 |   +67.59   +65.04
M4_Ref     EDENUSDT  M2(k=0.30,Pe=0.25,Ps=0.40)  | 161/161 198/201 |   7/  7   6/  6 |   +70.69   +65.58
M4_Ref     EDENUSDT  M2(k=0.30,Pe=0.35,Ps=0.40)  | 161/161 198/201 |   7/  7   6/  6 |   +70.69   +65.58
M4_Ref     EDENUSDT  M2(k=0.30,Pe=0.50,Ps=0.40)  | 161/161 198/201 |   7/  7   6/  6 |   +70.69   +65.58
M4_Ref     EDENUSDT  M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 161/161 192/201 |   7/  7   6/  6 |   +67.56   +66.98
M4_Ref     EDENUSDT  M3(k=0.30,Pe=0.50,Ps=0.40)  | 161/161 201/201 |   7/  7   6/  6 |   +70.69   +65.03
M4_CycleV1 EDENUSDT  M1a: sigma_60s <= 60        |  77/ 89  78/ 84 |   3/  3   0/  0 |   +19.46   -12.49
M4_CycleV1 EDENUSDT  M1b: Z_liq_rv1s >= 1.00     |  82/ 89  78/ 84 |   3/  3   0/  0 |   +19.13   -12.49
M4_CycleV1 EDENUSDT  M2(k=0.30,Pe=0.25,Ps=0.40)  |  89/ 89  81/ 84 |   3/  3   0/  0 |   +18.41   -14.52
M4_CycleV1 EDENUSDT  M2(k=0.30,Pe=0.35,Ps=0.40)  |  89/ 89  81/ 84 |   3/  3   0/  0 |   +18.41   -14.52
M4_CycleV1 EDENUSDT  M2(k=0.30,Pe=0.50,Ps=0.40)  |  89/ 89  81/ 84 |   3/  3   0/  0 |   +18.41   -14.52
M4_CycleV1 EDENUSDT  M2_0m(k=0.30,Pe=0.50,Ps=0.40) |  86/ 89  80/ 84 |   3/  3   0/  0 |   +19.04   -14.45
M4_CycleV1 EDENUSDT  M3(k=0.30,Pe=0.50,Ps=0.40)  |  89/ 89  84/ 84 |   3/  3   0/  0 |   +18.41   -15.07

-- Table 3B: M1_CycleV1 Control2000 Spotlight (RIVERUSDT Long TPs vs Short Liq) --
Rule                        | RV_L_TP_Kept RV_S_LiqAv  RV_L_d$  RV_S_d$ | C2_All_TP_Sac% C2_Real_d$  C2_MTM_d$
M0: Baseline (No Filter)    |    70/70        0/1        -0.00    -0.00 |           0.0%      +0.00      -0.00
M1a: sigma_60s <= 60        |    29/70        1/1       -23.89    +3.18 |          38.3%     -51.17     -49.88
M1b: Z_liq_rv1s >= 1.00     |    19/70        1/1       -25.71    -2.34 |          45.2%     -58.95     -57.39
M2(k=0.30,Pe=0.25,Ps=0.40)  |     3/70        1/1       -36.57    -2.53 |          61.0%     -82.54     -69.00
M2(k=0.30,Pe=0.35,Ps=0.40)  |    25/70        1/1       -20.41    -2.77 |          49.6%     -59.84     -58.55
M2(k=0.30,Pe=0.50,Ps=0.40)  |    25/70        1/1       -20.41    -2.65 |          42.3%     -50.27     -48.98
M2_0m(k=0.30,Pe=0.50,Ps=0.40) |    35/70        1/1       -15.74    +2.84 |          35.9%     -40.12     -38.83
M3(k=0.30,Pe=0.50,Ps=0.40)  |    17/70        1/1       -28.44    -6.50 |          49.2%     -66.90     -65.61

============================================================================================================
[SECTION 4] TAIL PROXY BENCHMARK (TAIL_300 / TAIL_500 / CATASTROPHIC) & LEAD-TIME
============================================================================================================
-- Table 4A: Continuous Score ROC-AUC & PR-AUC (1m-Bar Coverage vs Full Sample) --
Subset            Score                  | T300_ROC  T300_PR | T500_ROC  T500_PR |  CAT_ROC   CAT_PR
  Prevalence (a) 1m_bar_cov: T300=194/2558 (7.58%), T500=89/2520 (3.53%), CAT=32/2520 (1.27%)
(a) 1m_bar_cov    P_liq(d, k=0.30)       |    0.562    0.123 |    0.705    0.114 |    0.807    0.156
(a) 1m_bar_cov    P_liq(d, k=0.50)       |    0.554    0.107 |    0.690    0.093 |    0.797    0.115
(a) 1m_bar_cov    P_0(mu=0, sig_eff)     |    0.560    0.096 |    0.692    0.067 |    0.726    0.025
(a) 1m_bar_cov    sigma_60s_bps          |    0.569    0.127 |    0.709    0.076 |    0.800    0.043
(a) 1m_bar_cov    -Z_liq_rv1s            |    0.561    0.103 |    0.712    0.070 |    0.726    0.029
  Prevalence (b) Full_sample: T300=271/4506 (6.01%), T500=137/4432 (3.09%), CAT=38/4432 (0.86%)
(b) Full_sample   P_liq(d, k=0.30)       |    0.670    0.120 |    0.758    0.099 |    0.832    0.131
(b) Full_sample   P_liq(d, k=0.50)       |    0.661    0.108 |    0.750    0.086 |    0.829    0.098
(b) Full_sample   P_0(mu=0, sig_eff)     |    0.670    0.101 |    0.752    0.068 |    0.779    0.021
(b) Full_sample   sigma_60s_bps          |    0.670    0.126 |    0.786    0.089 |    0.851    0.038
(b) Full_sample   -Z_liq_rv1s            |    0.676    0.105 |    0.766    0.068 |    0.761    0.018

-- Table 4B: Operating-Point Recall / Precision / FPR / F1 --
Subset          Detector                          | T300 Rec/Prec/FPR/F1    | T500 Rec/Prec/FPR/F1    | CAT Rec/Prec/FPR   
(a) 1m_bar_cov  M1a: sig60 > 60                   | 0.55/0.10/0.43/0.16   | 0.80/0.06/0.43/0.12   | 1.00/0.03/0.43
(a) 1m_bar_cov  M1b: Z_rv1s < 1.00                | 0.56/0.09/0.49/0.15   | 0.91/0.06/0.48/0.12   | 1.00/0.03/0.49
(a) 1m_bar_cov  Inst P_liq(0.30)>=0.25            | 0.59/0.08/0.53/0.15   | 0.87/0.06/0.53/0.11   | 1.00/0.02/0.54
(a) 1m_bar_cov  Inst P_liq(0.30)>=0.35            | 0.56/0.09/0.46/0.16   | 0.80/0.06/0.47/0.11   | 1.00/0.03/0.47
(a) 1m_bar_cov  Inst P_liq(0.30)>=0.50            | 0.42/0.09/0.35/0.15   | 0.66/0.06/0.35/0.12   | 0.88/0.03/0.36
(a) 1m_bar_cov  Inst P_liq(0.50)>=0.35            | 0.55/0.09/0.47/0.15   | 0.76/0.06/0.47/0.11   | 1.00/0.03/0.47
(a) 1m_bar_cov  FSM M2(k=0.30,Pe=0.50,Ps=0.40)    | 0.55/0.08/0.51/0.14   | 0.82/0.06/0.51/0.11   | 1.00/0.02/0.51
(a) 1m_bar_cov  FSM M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 0.51/0.09/0.44/0.15   | 0.80/0.06/0.43/0.12   | 1.00/0.03/0.44
(a) 1m_bar_cov  M3 M3(k=0.30,Pe=0.50,Ps=0.40)     | 0.58/0.08/0.54/0.14   | 0.89/0.06/0.53/0.11   | 1.00/0.02/0.54
(b) Full_sample M1a: sig60 > 60                   | 0.61/0.11/0.32/0.18   | 0.82/0.07/0.33/0.14   | 1.00/0.03/0.34
(b) Full_sample M1b: Z_rv1s < 1.00                | 0.60/0.10/0.35/0.17   | 0.88/0.07/0.35/0.13   | 1.00/0.02/0.37
(b) Full_sample Inst P_liq(0.30)>=0.25            | 0.63/0.09/0.40/0.16   | 0.85/0.06/0.40/0.12   | 1.00/0.02/0.41
(b) Full_sample Inst P_liq(0.30)>=0.35            | 0.60/0.10/0.34/0.18   | 0.80/0.07/0.34/0.13   | 1.00/0.02/0.35
(b) Full_sample Inst P_liq(0.30)>=0.50            | 0.49/0.10/0.27/0.17   | 0.69/0.07/0.27/0.14   | 0.89/0.03/0.28
(b) Full_sample Inst P_liq(0.50)>=0.35            | 0.59/0.10/0.34/0.17   | 0.78/0.07/0.34/0.12   | 1.00/0.02/0.35
(b) Full_sample FSM M2(k=0.30,Pe=0.50,Ps=0.40)    | 0.61/0.10/0.36/0.17   | 0.84/0.07/0.36/0.13   | 1.00/0.02/0.37
(b) Full_sample FSM M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 0.56/0.10/0.31/0.17   | 0.80/0.07/0.32/0.14   | 1.00/0.03/0.33
(b) Full_sample M3 M3(k=0.30,Pe=0.50,Ps=0.40)     | 0.63/0.09/0.40/0.16   | 0.88/0.07/0.40/0.12   | 1.00/0.02/0.41

-- Table 4C: Lead-Time (Minutes of Anticipation Before Catastrophic Entries & Closes) --
Sensor                      |  Caught | EntryLead(med/mean/max)  | CloseLead(med/mean)
M1a: sig60 > 60             | 38/38   |   14.7 /   24.4 /  127.2  |    38.0 /   100.5
M1b: Z_rv1s < 1.00          | 38/38   |  186.6 /  193.8 /  490.2  |   201.4 /   270.0
Inst P_liq(k=0.30)>=0.25    | 38/38   |   98.0 /  111.0 /  186.6  |   113.0 /   187.1
Inst P_liq(k=0.30)>=0.35    | 38/38   |   98.0 /   93.4 /  186.6  |    98.7 /   169.6
Inst P_liq(k=0.30)>=0.50    | 34/38   |   14.0 /   70.0 /  181.7  |    74.0 /   142.8
M2(k=0.30,Pe=0.35,Ps=0.40)  | 38/38   |  244.0 /  246.4 /  490.2  |   270.0 /   322.5
M2(k=0.30,Pe=0.50,Ps=0.40)  | 38/38   |  176.0 /  196.9 /  490.2  |   192.0 /   273.0
  Canonical Liquidations (Single-Event Trace):
    M1_CycleV1 RIVERUSDT Short entry=13:34:10 close=14:40:35: M1a: sig60 > 60:+6.6m(liq:+73.0m) | M1b: Z_rv1s < 1.00:+18.6m(liq:+85.0m) | Inst P_liq(k=0.30)>=0.25:+46.6m(liq:+113.0m) | Inst P_liq(k=0.30)>=0.35:+10.6m(liq:+77.0m) | Inst P_liq(k=0.30)>=0.50:+7.6m(liq:+74.0m) | M2(k=0.30,Pe=0.35,Ps=0.40):+278.6m(liq:+345.0m) | M2(k=0.30,Pe=0.50,Ps=0.40):+43.6m(liq:+110.0m)
    M4_CycleV1 EDENUSDT Long entry=11:09:20 close=21:00:12: M1a: sig60 > 60:+26.7m(liq:+617.6m) | M1b: Z_rv1s < 1.00:+266.7m(liq:+857.6m) | Inst P_liq(k=0.30)>=0.25:+181.7m(liq:+772.6m) | Inst P_liq(k=0.30)>=0.35:+181.7m(liq:+772.6m) | Inst P_liq(k=0.30)>=0.50:+181.7m(liq:+772.6m) | M2(k=0.30,Pe=0.35,Ps=0.40):+266.7m(liq:+857.6m) | M2(k=0.30,Pe=0.50,Ps=0.40):+266.7m(liq:+857.6m)

============================================================================================================
[SECTION 5] LEAVE-ONE-SYMBOL-OUT (LOSO) VALIDATION (Ex-EDEN->EDEN & Ex-RIVER->RIVER)
============================================================================================================

-- LOSO Fold: Train=Ex-EDENUSDT -> Frozen Eval=EDENUSDT --
  Frozen picks: M2_Pareto=M2(k=0.30,Pe=0.50,Ps=0.40) | M2_F1=M2(k=0.30,Pe=0.50,Ps=0.40) | M2_0m_Pareto=M2_0m(k=0.30,Pe=0.50,Ps=0.55) | M2_0m_F1=M2_0m(k=0.30,Pe=0.50,Ps=0.55)
  Model                                      |  CatAv TP_Sac%  Real_d$   MTM_d$ | T300(All) Rec/Pr/FPR/F1 | T500(All) Rec/Pr/FPR/F1 | T300_F1(cov)/T500_F1(cov)
  M1a: sig60 <= 60                           | 28/28   90.3%  +176.69  +180.57 | 0.98/0.11/0.89/0.20   | 1.00/0.09/0.90/0.17   |  0.172 /  0.144
  M1b: Z_rv1s >= 1.00                        | 28/28   94.8%  +167.23  +171.11 | 0.96/0.11/0.94/0.19   | 0.97/0.08/0.95/0.16   |  0.163 /  0.137
  M2[Pareto]: M2(k=0.30,Pe=0.50,Ps=0.40)     | 28/28   98.0%  +157.69  +167.65 | 1.00/0.11/0.98/0.19   | 1.00/0.08/0.98/0.16   |  0.154 /  0.130
  M2[F1_T500]: M2(k=0.30,Pe=0.50,Ps=0.40)    | 28/28   98.0%  +157.69  +167.65 | 1.00/0.11/0.98/0.19   | 1.00/0.08/0.98/0.16   |  0.154 /  0.130
  M2_0m[Pareto]: M2_0m(k=0.30,Pe=0.50,Ps=0.55) | 16/28   82.2%    -9.20    -9.20 | 0.71/0.09/0.82/0.16   | 0.71/0.07/0.82/0.13   |  0.143 /  0.127
  M2_0m[F1_T500]: M2_0m(k=0.30,Pe=0.50,Ps=0.55) | 16/28   82.2%    -9.20    -9.20 | 0.71/0.09/0.82/0.16   | 0.71/0.07/0.82/0.13   |  0.143 /  0.127
  Fold verdict (EDENUSDT): M2_vs_M1a=FALSADO (MTM_d +167.65 vs +180.57) | M2_0m_vs_M1a=FALSADO (MTM_d -9.20 vs +180.57, CatAv 16/28)

-- LOSO Fold: Train=Ex-RIVERUSDT -> Frozen Eval=RIVERUSDT --
  Frozen picks: M2_Pareto=M2(k=0.30,Pe=0.50,Ps=0.40) | M2_F1=M2(k=0.30,Pe=0.50,Ps=0.40) | M2_0m_Pareto=M2_0m(k=0.30,Pe=0.50,Ps=0.40) | M2_0m_F1=M2_0m(k=0.30,Pe=0.50,Ps=0.40)
  Model                                      |  CatAv TP_Sac%  Real_d$   MTM_d$ | T300(All) Rec/Pr/FPR/F1 | T500(All) Rec/Pr/FPR/F1 | T300_F1(cov)/T500_F1(cov)
  M1a: sig60 <= 60                           | 10/10   46.9%   +22.09   +30.79 | 0.64/0.08/0.46/0.14   | 0.52/0.03/0.47/0.06   |  0.136 /  0.072
  M1b: Z_rv1s >= 1.00                        | 10/10   64.1%    +0.26    +9.95 | 1.00/0.09/0.63/0.16   | 1.00/0.05/0.64/0.09   |  0.161 /  0.098
  M2[Pareto]: M2(k=0.30,Pe=0.50,Ps=0.40)     | 10/10   60.5%   +16.95   +25.64 | 0.79/0.07/0.60/0.14   | 0.62/0.03/0.61/0.06   |  0.130 /  0.063
  M2[F1_T500]: M2(k=0.30,Pe=0.50,Ps=0.40)    | 10/10   60.5%   +16.95   +25.64 | 0.79/0.07/0.60/0.14   | 0.62/0.03/0.61/0.06   |  0.130 /  0.063
  M2_0m[Pareto]: M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 10/10   42.7%   +42.00   +50.69 | 0.74/0.10/0.41/0.17   | 0.52/0.04/0.43/0.07   |  0.165 /  0.074
  M2_0m[F1_T500]: M2_0m(k=0.30,Pe=0.50,Ps=0.40) | 10/10   42.7%   +42.00   +50.69 | 0.74/0.10/0.41/0.17   | 0.52/0.04/0.43/0.07   |  0.165 / 0.074
  Fold verdict (RIVERUSDT): M2_vs_M1a=FALSADO (MTM_d +25.64 vs +30.79) | M2_0m_vs_M1a=PASS (MTM_d +50.69 vs +30.79, CatAv 10/10)

============================================================================================================
[SECTION 6] ACTIVE FALSIFICATION SUMMARY (SCAR-LOCK)
============================================================================================================
1. Pooled Pareto (4 arms): M1a MTM=+193.47 (sac=33.5%) | M1b MTM=+172.57 (sac=36.6%) | M2(M2(k=0.30,Pe=0.50,Ps=0.40)) MTM=+187.40 (sac=37.2%) | M3 MTM=+139.62 -> M2_BEATS_M1=False
2. M1_CycleV1 Control2000: M1a MTM_d=-49.88 | M1b MTM_d=-57.39 | M2 MTM_d=-48.98 | Diag M2_0m MTM_d=-38.83
3. Tail PR-AUC (Full): sig60 T300=0.126/T500=0.089 vs P_liq(0.30) 0.120/0.099, P_liq(0.50) 0.108/0.086 -> P_LIQ_BEATS_SIG60=False
4. LOSO MTM_d$: EDEN M1a=+180.57 vs M2=+167.65 | RIVER M1a=+30.79 vs M2=+25.64 -> LOSO_BEATS=False
5. Diagnostic Hysteresis Ablation (0m vs 30m): M2_0m(M2_0m(k=0.30,Pe=0.50,Ps=0.40)) pooled MTM=+218.71 (sac=32.8%) vs M2(30m) MTM=+187.40 (sac=37.2%)
FINAL_LIQ_HAZARD_DIR_STATUS=FALSADO_VS_M1_SYMMETRIC
```

</details>

### 4.3 Integridad del Árbol Productivo (`0` bytes en `src/`)

```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/LIQ_PREDICTOR_BENCHMARK_15H.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/

$ git diff --stat -- src/ Cargo.toml deploy/ scripts/web_observatory/ scripts/vortex_alfa4_telegram.py
(empty: 0 bytes changed)
```

---

## 5. Protocolo Congelado de Re-Ejecución OOS a las 72 h

Al descargar el corte de 72 h del piloto de 168 h en `data_local/audit_v4_72h/`, ejecutar **sin editar ningún parámetro ni umbral** de [`scripts/research/test_liq_predictor_offline.py`](../scripts/research/test_liq_predictor_offline.py):

```powershell
python scripts/research/test_liq_predictor_offline.py --self-test
python scripts/research/test_liq_predictor_offline.py --snapshot-dir data_local/audit_v4_72h
```

**Criterios pre-registrados de aceptación OOS a las 72 h**:
1. **Determinismo y pruebas unitarias**: `--self-test` debe pasar `4/4` (`exit 0`) y dos corridas consecutivas sobre `data_local/audit_v4_72h` deben producir idéntico `SHA-256`.
2. **Evaluación post-`LOCKED_24H`**: Verificar si `M1_CycleV1..V3` y `M4_CycleV1..V3` divergen tras el primer `CycleFlush` y re-medir `M2` (`30 min` histéresis) vs `M2_0m` (sin histéresis, con `P_sym = 0.40` fijado) contra `M1a` (`sigma_60s <= 60`) y `M1b` (`Z_liq_rv1s >= 1.00`).
3. **Puerta de promoción a `M1CycleV4`/`M4CycleV4`**: Cualquier variante direccional solo supera el veredicto `FALSADO` si logra simultáneamente **(i)** `CatAv == 100%` en los 4 brazos, **(ii)** `MTM_d` agregado y `LOSO` estrictamente superior a `M1a`, **(iii)** menor `TP_Sac%` que `M1a`, y **(iv)** `PR-AUC` superior en `TAIL_500` y `CATASTROPHIC` con cobertura 1m causal verificada.
