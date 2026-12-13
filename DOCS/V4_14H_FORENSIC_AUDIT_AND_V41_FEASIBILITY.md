# VORTEX-ALFA-4 — Auditoría Forense Offline (Snapshot 15.66 h) y Estudio de Factibilidad V4.1

> **Veredicto Global**: **`ESPERAR 24H / 72H PARA PARÁMETROS FINALES + NO-GO INMEDIATO EN `web_observatory` / `BELL_MAKER_TP` ACTUAL`** | **Rama**: `main` | **Diff en `src/` / `Cargo.toml` / `deploy/` / `web_observatory/` / `telegram.py`**: **`0 bytes`** | **Ventana Auditada**: `2026-12-11 06:42:08` -> `2026-12-11 22:21:36 UTC` (`15.66 h`, `pulse_seq = 940`) | **Integridad**: `0` líneas malformadas, `drift_e8 == 0`, `8,587/8,587` markouts emparejados (`100%`) | **Script Reproducible**: [`scripts/research/audit_v4_14h_v41_feasibility.py`](../scripts/research/audit_v4_14h_v41_feasibility.py)

> [!IMPORTANT]
> **Rigor Epistémico (SCAR-LOCK) e Intangibilidad de Producción**: Este informe es 100% investigación offline sobre `data_local/audit_v4_14h/` mientras el piloto de `168 h` sigue corriendo intacto en `sniper-tokio-v4`. Quedan **estrictamente prohibidas** listas negras manuales por nombre de símbolo; toda defensa candidata se formula sobre variables físicas/dimensionales. Todo valor numérico en este documento procede de la ejecución determinista de [`audit_v4_14h_v41_feasibility.py`](../scripts/research/audit_v4_14h_v41_feasibility.py) (`SHA-256` idéntico en 2 corridas consecutivas), separando explícitamente lo **DEMOSTRADO OFFLINE** de lo que **REQUIERE VALIDACIÓN EN VIVO CON `post_close_update` / CINTA L2**.

---

## 1. Veredicto Ejecutivo y Alcance

### 1.1 Matriz de Veredictos por Eje V4.1

| Eje de Factibilidad V4.1 | Veredicto | Hallazgo Empírico y Matemático Decisivo | Acción Recomendada Pre-V4.1 |
|---|---|---|---|
| **1. Techo Elástico `BELL_MAKER_TP` (tal como está formulado)** | **`NO-GO (FALSADO)`** | Error estructural en zona de alta volatilidad: para $\sigma_{60\text{s}} \ge 28\text{ bps}$, $\gamma \to 0.60$ sin tope `16.0` antes de expandir, por lo que $0.60\sigma_{60\text{s}}$ **rebota en forma de N hasta `21.0–22.0 bps`** para $\sigma \in [35, 80]\text{ bps}$ — exactamente donde `markout_60s` se invierte a `-2.26 .. -14.38 bps` (`Ex-ED/RV`). | **Rechazar la fórmula sin tope.** Si se testea en V4.1, corregir a base acotada (`min(0.60*sig60, 16.0) + bump`) o techo específico en `(sig<25, |s|<0.60)` tras validar en vivo con `post_close_update`. |
| **2. Actualización in-place de `M3_Ref` (`TP 11.25 -> 14–16 bps`)** | **`NO-GO (FALSADO)`** | En `M3_Ref` (`n=163`, `Micro64`/`Tier500`/`Control2000`), el markout alcanza pico en `5s` (`+3.26 bps`) y **decae a `+0.71 bps` en `60s`** (`trim5=+0.30 bps`; `Control2000` `+0.34 bps`). Subir TP `+3..+5 bps` (`14.26–16.26 bps`) cae a `78.4% -> 60.5%` de toque discreto 4-pt (`33.3%–45.7%` vivo a `60s`) y deja `18.5%–27.2%` de trades revirtiendo negativo (`-8.92..-14.11 bps`). Además `fill_ratio` en `Control2000` ya es `0.744` y `3` zombis de `ADAUSDT` drenan `-$7.27` uPnL (`-20.4%` del neto). | **Congelar `M3_Ref` intacto** como brazo control `STANDARD_12` y esperar `168 h` + telemetría `post_close_update` (`post_mfe`/`post_mae`). |
| **3. Sensores Físicos Anti-Liquidación (`M1CycleV4`/`M4CycleV4`)** | **`ESPERAR 24H–72H` (`GO CONDICIONADO`)** | En `M1_Ref` (`19/19` emergencias) y `M4_Ref` (`13/13` emergencias), filtrar `sig60 <= 60` o `Z_liq_rv1s >= 1.00` evita el **100%** de eventos catastróficos y eleva el PnL realizado en **`+$83.74..+$132.63`**. **PERO** en `M1_CycleV1` el bloqueo sacrifica TPs extremos de `RIVERUSDT` (`Real_d = -$55..-$63`, `MTM_d = -$42..-$51`). `Z_liq_rv1s >= 2.0..3.0` queda **FALSADO** (sacrifica `65%–91%` de TPs). | Calibrar frontera conjunta tras cortes `24 h / 72 h` (cuando `CycleV1..V3` salgan de `LOCKED_24H`), combinando `sigma_60s <= 60..70` / `Z_liq_rv1s >= 0.85..1.00` + `spread_byb <= 4.0` + reintroducción de **L2A (`dist_liq <= 10%`)** en `CycleV4`. |
| **4. Cuarentena Post-Liq + `Liq-Debt Carve-Out` (`G_ciclo`)** | **`GO PARCIAL / ESPERAR 24H–72H`** | `Liq-Debt Carve-Out` desbloquea de inmediato a `M4_CycleV1` (`Micro64`: ratio `87.5% -> 20.3%`; `Tier500`: `40.7% -> 24.2%`) y reduce >2x el bloqueo en `M1_CycleV1`. La cuarentena post-emergencia (`6 h` / histéresis) aporta **`+$25.91` (`M1_Ref`)** y **`+$42.78..+$56.10` (`M4_Ref`)**, mientras post-liquidación tardía solo protege exposición residual si no se previene la entrada. | Implementar `Liq-Debt Carve-Out` + L2A + cuarentena con histéresis en `M1CycleV4`/`M4CycleV4` tras observar el primer `CycleFlush` real entre `24 h` y `72 h`. |
| **5. Nuevo Evento Zero-Alloc `post_close_update` (`+15..+300s`)** | **`GO ARQUITECTÓNICO`** | Anillo circular fijo por símbolo (`24 x 2048 x 96 B = 4.50 MiB` RAM, `0` allocs en ruta caliente, `O(1)` amortizado con 5 cursores monótonos) + corrección del bug `std::mem::take` en `ablation_markout_queue.rs:145`. Overhead en disco en `168 h` (`55` portafolios): apenas **`69.8 MiB`**. | Diseñado listo para codificar en módulo dedicado `src/application/ablation_post_close.rs` (`<= 350` líneas, Ley 3). |
| **6. Escalamiento V4.1 a `55` Portafolios (`11 x 5`) en `t3.small`** | **`NO-GO SIN REFACTOR DE `web_observatory`** | **Bloqueante Crítico**: `vortex-alfa4-web.service` ya alcanzó **`203 MiB` RSS en `7 h`** superando `MemoryHigh=200M`. Sin refactor, a `168 h` (`27p`) cae en bucle OOM contra `MemoryMax=300M`, y con `55p` consumiría **`~950–1,150 MiB` RSS + picos de `250–500 MiB`** en `_JsonlTail.poll()`. El motor Rust + feeder (`~80–110 MiB`) y el disco (`2.69 GiB` solo bóvedas / `3.88 GiB` con legados, `29.8%` de `13 GiB`) sí son viables. | **Bloqueante Obligatorio pre-V4.1**: aplicar los 6 parches de RAM en `scripts/web_observatory/` (streaming callback, `__slots__` + `intern()`, truncado `micro64_series`, cache `/api/status`) llevando RSS a **`50–75 MiB`**. |

---

### 1.2 Alcance, Inventario del Snapshot e Identidad `V1 == V2 == V3` en `LOCKED_24H`

El snapshot descargado en `data_local/audit_v4_14h/` captura la ejecución continua de `VORTEX-ALFA-4` (`run_id = v4_run_1796971295642423523`, `--rtt-ms 4.0`, `M_cum_ref = 321`) durante **`15.66 horas`** (`2026-12-11 06:42:08 UTC` a `2026-12-11 22:21:36 UTC`, `pulse_seq = 1..940`, **`151,272,594` eventos de mercado procesados** según [`latest_state.json`](../data_local/audit_v4_14h/vault_v4_168h/latest_state.json)).

| Archivo / Bóveda | Líneas / Items | Bytes / Tamaño | `bad_lines` | `max_abs_drift_e8` | Ventana UTC (`DurH`) | Desglose Salidas (`TP / Stub / Emg / Liq`) | Observaciones Forenses |
|---|---:|---:|---:|---:|---|---|---|
| `v4_168h_summary.json` | 27 portafolios | 46,655 B | 0 | 0 | Arranque (`events=6,112`) | `0` trades cerrados | Snapshot inicial: [`cli_paper_live.rs:136-180`](../src/interfaces/cli_paper_live.rs#L136-L180) escribe `summary_json` solo al `EOF` limpio. |
| `v4_168h_trades.jsonl` | 8,587 | 3,114,171 B | 0 | 0 | `06:42:08..22:21:36` | Suma exacta de los 9 baúles | Paridad 1:1 con `latest_state.json` (`8,587` cerrados, `153` abiertos). |
| `vault_v4_168h/latest_state.json` | 27 snaps / 153 pos | 106,470 B | 0 | 0 | `pulse_seq = 940` (`22:21:36`) | Todos `drift_e8 == 0` | Fuente viva autoritativa al corte de 15.66 h. |
| `M3_Ref` (`trades` / `events` / `regime`) | `163` / `74,465` / `940` | `213 KiB` / `10.8 MiB` / `2.28 MiB` | 0 | 0 | `06:42:35..22:21:36` (`15.65h`) | `162 / 1 / 0 / 0` | `STANDARD_12`; `3` zombis abiertos (`ADAUSDT`, `-$7.27`). |
| `M1_Ref` (`trades` / `events` / `regime`) | `1,406` / `111,114` / `940` | `1.75 MiB` / `16.5 MiB` / `2.29 MiB` | 0 | 0 | `06:42:08..22:21:36` (`15.66h`) | `1,376 / 11 / 19 / 0` | `HIVOL_12`; `19` `PruneEmergency` (L2A) evitaron liquidaciones. |
| `M1_CycleV1..V3` (c/u de 3 baúles) | `1,178` / `93,527` / `940` | `1.46 MiB` / `14.3 MiB` / `3.64 MiB` | 0 | 0 | `06:42:08..22:21:36` (`15.66h`) | `1,161 / 14 / 0 / 3` | **`V1==V2==V3` byte-idénticos** en `trades`/`events`; `8,460/8,460` pulsos en `LOCKED_24H`. |
| `M4_Ref` (`trades` / `events` / `regime`) | `1,030` / `106,999` / `940` | `1.28 MiB` / `15.8 MiB` / `2.96 MiB` | 0 | 0 | `06:42:08..22:21:36` (`15.66h`) | `1,010 / 7 / 13 / 0` | `UNIVERSE_18`; `13` `PruneEmergency` (todos en `EDENUSDT`). |
| `M4_CycleV1..V3` (c/u de 3 baúles) | `818` / `98,657` / `940` | `1.02 MiB` / `14.9 MiB` / `4.29 MiB` | 0 | 0 | `06:42:08..22:21:36` (`15.66h`) | `805 / 10 / 0 / 3` | **`V1==V2==V3` byte-idénticos** en `trades`/`events`; `8,460/8,460` pulsos en `LOCKED_24H`. |

**Por qué `M1_CycleV1 == M1_CycleV2 == M1_CycleV3` y `M4_CycleV1 == M4_CycleV2 == M4_CycleV3` (`trades` y `events`)**:
1. Las 6 variantes comparten exactamente [`M2SteroidsConfig`](../src/domain/arms/m2_steroids_core.rs#L78-L145) (`hivol_12_cycle` / `universe_18_cycle`) con `uses_treasury = false` y `uses_emergency_pruning_2a_2b() = false` ([`src/domain/arms/mod.rs:198-200`](../src/domain/arms/mod.rs#L198-L200)).
2. Durante `elapsed_ns < 24h` (`LOCKED_24H_NS`), V1 y V2 permanecen incondicionalmente en `LOCKED_24H` ([`src/domain/cycle_flush.rs:181-184`](../src/domain/cycle_flush.rs#L181-L184)), y V3 solo arma temprano si `G >= 10% * W_op && L/G <= 8%` ([`cycle_flush.rs:105-107`](../src/domain/cycle_flush.rs#L105-L107)), umbral jamás alcanzado en el corte (`8,460/8,460` registros de tiers en `LOCKED_24H`).
3. Sin disparo de `Armed`/`ExecutingMaker`, los flujos de órdenes son 100% deterministas y solo difiere `regime_1m.jsonl` en el bloque metadato `cycle_flush` (`variant`, `g_min_e8`).

Además, la columna `OpenFeeF = SnapNet - TrNet` en la Tabla 1C del script demuestra por qué el `realized_net_e8` vivo de [`PortfolioLedger`](../src/application/ablation_ledger.rs#L95-L98) es ligeramente menor (`-$0.01` a `-$2.93`) que la suma de `trades.jsonl`: `apply_entry_fill` ([`ablation_ledger.rs:214-216`](../src/application/ablation_ledger.rs#L214-L216)) y `apply_funding_settlement` ([`ablation_ledger.rs:292-295`](../src/application/ablation_ledger.rs#L292-L295)) debitan comisiones de entrada y fondeo de posiciones **todavía abiertas** en tiempo real, antes de que cierren a `trades.jsonl`.

---

## 2. Auditoría Matemática y Empírica del Techo Elástico (`BELL_MAKER_TP` vs TP actual en `M1`, `M4` y `M3` in-place)

### 2.1 Verificación Exacta en Código de Markouts, TP Actual y Fondeo

- **Anclaje de `markout_update` (`src/application/ablation_markout_queue.rs`)**: Se verificó directamente en código ([`ablation_markout_queue.rs:28-58, 123-135`](../src/application/ablation_markout_queue.rs#L28-L58)) y empíricamente en las `8,587` filas emparejadas (`100%` en los 9 baúles) que `ref_ts_ns == close_ts_ns`, `ref_px_e8 == exit_px_e8` y `completed == true`:
  $$\text{mk}_h = \text{side}\cdot \frac{\text{mid}_{t_{\text{close}}+h} - P_{\text{exit}}}{P_{\text{exit}}}\cdot 10\,000$$
  Por construcción, un valor **positivo (`> 0`)** tras un `TakeProfitSv` indica continuación favorable después de cerrar (dinero dejado en la mesa), mientras un valor **negativo (`< 0`)** indica reversión inmediata (el maker TP capturó el pico antes del retroceso).
- **TP actual (`src/domain/arms/m2_steroids_core.rs`)**: Todos los 9 brazos activos (incluyendo `M3_Ref`, [`m3_sprt_bounded.rs:111, 143-145`](../src/domain/arms/m3_sprt_bounded.rs#L111)) utilizan idéntica función [`resolve_tp_bps`](../src/domain/arms/m2_steroids_core.rs#L237-L245):
  $$g_{\text{cur}}(\sigma_{60\text{s}}) = \operatorname{clip}_{[10.0, 16.0]}(0.60 \cdot \sigma_{60\text{s}})$$
- **Ajuste por fondeo (`f_acc`)**: No existe literal `f_acc` en `src/`; se implementa en [`funding_tp_shift_e8`](../src/application/ablation_hooks.rs#L27-L32) desplazando el precio objetivo **solo cuando `funding_cost_e8 > 0`** (en [`ablation_ledger.rs:291-295`](../src/application/ablation_ledger.rs#L291-L295), `funding_e8 > 0` es costo debitado y `funding_e8 < 0` es rebate). En la muestra actual, menos del `6.2%` de los TP tuvieron `funding_e8 > 0` (`10/162` en `M3_Ref`, `27/1376` en `M1_Ref`, `20/1010` en `M4_Ref`).

### 2.2 Replicación de Markouts e Inversión de Signo (`9 Brazos × 3 Tiers × Sesión × Símbolo`)

**Hallazgo 1 — Inversión de signo por volatilidad ($\sigma_{60\text{s}}$) altamente significativa en `Ex-EDEN/RIVER` (confirmada)**:

| Brazo (`TakeProfitSv`) | Universo | $\sigma_{60\text{s}} < 25\text{ bps}$ ($n$ / `mk15` / `mk60` / `trim5`) | $\sigma_{60\text{s}} \ge 25\text{ bps}$ ($n$ / `mk15` / `mk60` / `trim5`) | Welch $t_{15}$ / $t_{60}$ | $|s_{3f}| < 0.60$ vs $\ge 0.60$ (`mk60` / Welch $t_{60}$) |
|---|---|---:|---:|---:|---|
| `M3_Ref` | `ALL` (`=Ex-ED/RV`) | `146` / `+2.62` / **`+0.88`** / `+0.91` | `16` / `+6.04` / **`-0.29`** / `-0.29` | `-0.97` / `+0.16` | `+0.79` vs `+0.74` (`t=+0.02`) |
| `M1_Ref` | `Ex-ED/RV` | `350` / `+3.23` / **`+5.44`** / `+4.39` | `215` / `-1.33` / **`-2.26`** / `-2.87` | `+2.68` / **`+3.15`** | `+2.93` vs `+1.85` (`t=+0.45`) |
| `M1_CycleV1` (`=V2=V3`) | `Ex-ED/RV` | `383` / `+4.03` / **`+5.67`** / `+4.65` | `250` / `-2.41` / **`-3.54`** / `-4.30` | `+3.80` / **`+4.07`** | `+5.03` vs `-1.70` (`t=+3.06`) |
| `M4_Ref` | `Ex-ED/RV` | `449` / `+4.14` / **`+3.70`** / `+3.30` | `213` / `-2.53` / **`-6.64`** / `-7.65` | `+4.02` / **`+4.32`** | `-0.28` vs `+1.14` (`t=-0.70`) |
| `M4_CycleV1` (`=V2=V3`) | `Ex-ED/RV` | `433` / `+4.09` / **`+3.46`** / `+3.07` | `205` / `-2.30` / **`-6.11`** / `-7.15` | `+3.74` / **`+3.91`** | `+0.11` vs `+0.74` (`t=-0.30`) |
| `M1_Ref` / `M4_Ref` | `ALL` (incl. `ED/RV`) | `355` (`+5.70`) / `449` (`+3.70`) | `1,021` (`+1.71`) / `561` (`-1.96`) | `+1.40` / `+1.69` | Colas de `RIVERUSDT` (`+13.47`) / `EDENUSDT` (`-6.65` en `M1`, `+0.90` en `M4`) |

**Hallazgo 2 — Paradoja de Simpson en la interacción $2\times 2$ ($\sigma_{60\text{s}} \times |s_{3f}|$)**:
En todos los brazos HiVol/18P (`Ex-ED/RV`), **el único cuadrante con continuación post-TP sostenida y robusta es $(\sigma_{60\text{s}} < 25, |s_{3f}| < 0.60)$**:
- `M1_Ref`: **`+9.08 bps`** (`trim5 = +7.31`, `SE = 1.67`, `n = 203`) vs `+0.41` en $(\sigma<25, |s|\ge 0.60)$, **`-6.10`** (`trim5 = -6.47`) en $(\sigma\ge 25, |s|<0.60)$ y `+4.61` en $(\sigma\ge 25, |s|\ge 0.60)$.
- `M1_CycleV1`: **`+12.51 bps`** (`trim5 = +10.98`, `n = 198`) vs `-1.66` en $(\sigma<25, |s|\ge 0.60)$, **`-4.64`** en $(\sigma\ge 25, |s|<0.60)$ y `-1.79` en $(\sigma\ge 25, |s|\ge 0.60)$.
- `M4_Ref`: **`+7.45 bps`** (`trim5 = +6.87`, `n = 229`) vs `-0.20` en $(\sigma<25, |s|\ge 0.60)$, **`-13.99`** (`trim5 = -14.38`) en $(\sigma\ge 25, |s|<0.60)$ y `+4.66` en $(\sigma\ge 25, |s|\ge 0.60)$.
- `M4_CycleV1`: **`+7.25 bps`** (`trim5 = +6.70`, `n = 229`) vs `-0.80`, **`-12.67`** (`trim5 = -12.92`) y `+4.81`.

**Consistencia por sesión UTC (`Ex-ED/RV`, Tabla 2C)** y **por símbolo (Tabla 2D)**:
- En `M1_Ref`, `M1_CycleV1`, `M4_Ref` y `M4_CycleV1`, el signo de `mk60` es **positivo en las 3 sesiones** cuando $\sigma_{60\text{s}} < 25$ (Asia `06:42–08:00`: `+1.88..+3.11`; London `08–16`: `+4.58..+8.54`; NY `16:00–22:21`: `+0.90..+4.42`) y **negativo en las 3 sesiones** cuando $\sigma_{60\text{s}} \ge 25$ (Asia `-2.29..-4.49`; London `-1.68..-6.25`; NY `-4.98..-8.70`).
- Por símbolo (`Table 2D`), la inversión se replica individualmente en la mayoría de pares con suficiente muestra en ambos regímenes (`1000PEPEUSDT`, `ENAUSDT`, `IOTXUSDT`, `NMRUSDT`, `STRKUSDT`, `UNIUSDT`, `DOTUSDT`, `NEARUSDT`), mientras `RIVERUSDT` (100% $\sigma \ge 25$, `mk60 = +13.47` en `M1_Ref`) y `XLMUSDT` (`mk60 = +12.47..+29.28`, `n=6`, tick grueso `8.09 bps`) actúan como excepciones de cola.

### 2.3 Falsificación Matemática y Empírica de `BELL_MAKER_TP`

La ecuación candidata evaluada es:
$$g_{\text{bell}}(\sigma_{60\text{s}}, s_{3f}, S_{\text{BYB}}) = \operatorname{clip}_{[13.0, 22.0]}\!\left(\gamma(\sigma_{60\text{s}}, s_{3f})\cdot \sigma_{60\text{s}} \cdot \phi_{\text{sp}}(S_{\text{BYB}}) + f_{\text{acc}}\right)$$
con $\gamma = 0.60 + 0.35(1 - S_3(\sigma_{60\text{s}}; 21, 28))(1 - S_3(|s_{3f}|; 0.56, 0.66))$ y $\phi_{\text{sp}} = (1 + 0.15\max(0, S_{\text{BYB}} - 2.0))^{-1}$.

> [!CAUTION]
> **HIPÓTESIS FALSADA (`BELL_MAKER_TP` tal como está escrita)**:
> El término base $\gamma \cdot \sigma_{60\text{s}}$ **NO acota $0.60\sigma_{60\text{s}}$ a `16.0 bps`** antes de multiplicar ni después de apagar la campana ($\sigma \ge 28 \implies \gamma = 0.60$). Por tanto, cuando $\sigma_{60\text{s}} > 26.67\text{ bps}$, $g_{\text{bell}}$ **vuelve a dispararse en forma de "N" hasta `21.00–22.00 bps`** en el preciso régimen donde `mk60` es profundamente negativo (`-4.64` a `-14.38 bps` en `Ex-ED/RV`):
> - $\sigma=24, |s|=0.50, S_{\text{BYB}}=1.0 \implies g_{\text{bell}} = 19.49\text{ bps}$ (campana deseada).
> - $\sigma=28, S_{\text{BYB}}=1.0 \implies g_{\text{bell}} = 16.80\text{ bps}$ (bajada).
> - $\sigma=35, S_{\text{BYB}}=1.0 \implies g_{\text{bell}} = \mathbf{21.00\text{ bps}}$ (rebote no intencionado).
> - $\sigma=50..80, S_{\text{BYB}}=1.0..3.0 \implies g_{\text{bell}} = \mathbf{22.00\text{ bps}}$ (`+6.00 bps` sobre los `16.00 bps` actuales).

Empíricamente en `Table 3B`, dentro del cuadrante peligroso $(\sigma \ge 25, |s| < 0.60)$ (`Ex-ED/RV`), `BELL_MAKER_TP` sube el TP medio de `15.89–15.91 bps` a **`18.84–19.33 bps`** (`20.53–21.09 bps` en `ALL`), haciendo caer la cota inferior discreta de toque 4-pt (`LB_hit_bell = 65.9%–71.9%`) frente al `79.1%–85.5%` de la variante acotada diagnóstica `g_bell_capped` (`min(0.60*sig60, 16.0) + bump`), en un régimen donde el `54.9%–69.0%` de las operaciones revierten negativo a 60 s (`mk60 = -4.64..-13.99 bps`). Incluso en el cuadrante dulce $(\sigma < 25, |s| < 0.60)$ donde el bump (`+4.05..+4.71 bps`, TP `15.43–16.10 bps`) tiene respaldo de markout (`+7.25..+12.51 bps`), el `17.7%–24.9%` de los tiros **no alcanzan el nuevo umbral en los 4 puntos discretos `[1s, 5s, 15s, 60s]`** — tasa real de llenado vs zombificación que exige medición continua con `post_close_update`.

### 2.4 Auditoría Específica Obligatoria de `M3_Ref` (Decisión In-Place V4.1)

| Tier `M3_Ref` | `n` (`TP/Stub`) | Neto (`$/tiro`) | Zombis (`uPnL`) | $\sigma_{60\text{s}}$ (`mean/med/p90`) | `tp_cur` / `gross` (`tick_lift`) | `net_bps` (`mean/med`) | `mfe` / `mae` (`med/p95`) | `hold_s` (`med/p95`) | `fill_ratio` (`<0.99`) | `mk1s` / `mk5s` / `mk15s` / `mk60s` (`trim5`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `Micro64` | `54` (`54/0`) | `+$0.89` (`$0.0165`) | `1` (`-$0.18`) | `17.68 / 16.69 / 23.37` | `11.24 / 12.54` (`+1.31`) | `8.50 / 7.38` | `13.61` / `7.24 / 179.84` | `95.6s / 5,366s` | `0.943` (`5/54`) | `+2.40 / +2.58 / +2.88 / +0.94` (`+0.32`) |
| `Tier500` | `54` (`54/0`) | `+$6.81` (`$0.1262`) | `1` (`-$1.42`) | `17.60 / 16.35 / 23.37` | `11.21 / 13.09` (`+1.88`) | `9.05 / 8.18` | `14.39` / `7.92 / 191.19` | `96.3s / 10,372s` | `0.832` (`11/54`) | `+2.60 / +3.32 / +2.98 / +0.86` (`+0.35`) |
| `Control2000` | `55` (`54/1`) | `+$27.92` (`$0.5076`) | `1` (`-$5.67`) | `17.79 / 16.43 / 24.74` | `11.30 / 13.72` (`+2.42`) | `9.68 / 9.70` | `15.96` / `9.90 / 191.19` | `134.2s / 11,740s` | `0.744` (`20/55`) | `+3.76 / +3.87 / +2.87 / +0.34` (`+0.15`) |
| **`ALL`** | **`163` (`162/1`)** | **`+$35.62` (`$0.2186`)** | **`3` (`-$7.27`)** | **`17.69 / 16.43 / 24.74`** | **`11.25 / 13.12` (`+1.88`)** | **`9.08 / 8.42`** | **`14.66` / `8.34 / 191.19`** | **`107.8s / 11,740s`** | **`0.839` (`36/163`)** | **`+2.92 / +3.26 / +2.91 / +0.71` (`+0.30`)** |

**Sensibilidad incremental en `M3_Ref` (`n=162`, Tabla 4A)**:
- **Por qué `gross_bps = 13.12` ya supera a `tp_cur = 11.25`**: La cuantización por tick discreto y el clamping `post-only` ([`ablation_hooks.rs:36-50`](../src/application/ablation_hooks.rs#L36-L50)) en símbolos de tick ancho (`XLMUSDT` `8.09 bps/tick`) ya regalan `+1.88 bps` de elevación natural (`+2.42 bps` en `Control2000`).
- **Decaimiento rápido del markout y conversión a zombis**: El markout de `M3_Ref` **hace pico a los 5 s (`+3.26 bps`) y se evapora a `+0.71 bps` en 60 s (`trim5 = +0.30 bps`; `Control2000 = +0.15 bps`)**. Al simular desplazamientos a `~14.26–16.26 bps` (`TP_cur + 3..5 bps` o `BELL_MAKER_TP = 14.09 bps`):
  - La cota inferior discreta 4-pt (`Hit_4ptLB`) cae de `83.3%` (`+1..+2 bps`) a **`78.4%` (`+3 bp`)**, **`74.1%` (`+4 bp`)** y **`60.5%` (`+5 bp`)** (`Hit_60s` cae de `49.4%` a `45.7% / 42.0% / 33.3%`).
  - Los fallos que **revierten negativos a 60 s (`Miss_Neg60`)** suben de `14.8%` a **`18.5% – 27.2%`**, sufriendo una caída media de **`-8.92` a `-14.11 bps` (`Miss_Mean60`)** que prolonga el hold (`p95` ya es `3.26 h` con `mae_p95 = 191.19 bps`) y convierte tiros en zombis crónicos (como los 3 `ADAUSDT` con `-$7.27` uPnL actual).
- **Veredicto `M3_Ref` in-place**: **FALSADO (`NO-GO`)** subir el TP de `M3` a `14–16 bps` sin validación previa con `post_close_update`. Mantener `M3_Ref` intacto preserva además el control experimental de 12 pares.

---

## 3. Auditoría Contrafactual Anti-Liquidación y Cuarentena por Histéresis

### 3.1 Autopsia Minuto a Minuto de Eventos Catastróficos

1. **`RIVERUSDT Short` (`M1_CycleV1` Liquidación `14:40:35 UTC` | `M1_Ref` `PruneEmergency` `14:22:11 UTC`)**:
   - **Entrada**: `13:34:10 UTC`, `entry_px = 0.83680`, $\sigma_{60\text{s}} = \mathbf{151.7\text{ bps}}$, `spread_byb = 5.98 bps`, `score_3f = -0.540`.
   - **Precursores causales minuto a minuto (`regime_1m.jsonl`)**: Ya en `T-60m` (`12:33:35`), $\hat{\sigma}_{1\text{h,RV1s}} = 369.8\text{ bps}$ ($Z_{\text{liq,RV1s}} = \mathbf{1.07}$). En `T-15m` (`13:18:35`), $Z_{\text{liq,RV1s}} = \mathbf{0.99}$ y `range_60m = 676.6 bps`. En `T-1m` (`13:32:35`), $\sigma_{60\text{s}} = 86.5\text{ bps}$, `spread_byb = 7.16 bps`, $\hat{\sigma}_{1\text{h,RV1s}} = 453.4\text{ bps}$, **$Z_{\text{liq,RV1s}} = 0.88$**, **$\text{ER}_{30\text{m}} = 0.71$** y **`range_60m = 1,111.0 bps`** (`+11.1%` en 1h). A los `48 m` (`14:22:11`), `M1_Ref` evacuó vía L2A (`-$2.01` `Micro64`, `-$4.79` `Tier500`/`Control2000`); al carecer de L2A, `M1_CycleV1..V3` sangró hasta `-1946.1 bps` a los `66 m` (`14:40:35`, `-$4.19` `Micro64`, `-$9.98` `Tier500`/`Control2000` por `fill_ratio` `0.30`/`0.08`).
2. **`EDENUSDT Long` (`M4_CycleV1` Liquidación `21:00:12 UTC` + Oleadas `PruneEmergency` `08:21..16:43 UTC`)**:
   - **Entrada**: `11:09:20 UTC`, `entry_px = 0.10723`, $\sigma_{60\text{s}} = \mathbf{85.5\text{ bps}}$, `spread_byb = 2.80 bps`, `score_3f = +0.633`.
   - **Precursores causales**: Durante **toda la hora previa (`10:08 -> 11:08 UTC`)**, $Z_{\text{liq,RV1s}}$ estuvo **continuamente colapsado en `0.50 .. 0.63`** ($\hat{\sigma}_{1\text{h,RV1s}} = 632..789\text{ bps}$, `range_60m = 1,191..1,635 bps`), con $\text{ER}_{30\text{m}} = \mathbf{0.69..0.82}$ en `T-5m..0m` y $\sigma_{60\text{s}} = 96.5..119.7\text{ bps}$. En `M4_Ref` ya habían ocurrido `PruneEmergency` tempranos (`08:21:20` a `sig60=151.9`, `09:45:16` a `sig60=61..74`) y la posición `11:09:20` en `M4_CycleV1` agonizó casi `9.9 h` hasta liquidar en `-1945.8 bps` (`-$4.19` `Micro64`, `-$13.10` `Tier500`/`Control2000`).
3. **Factor de ruido microestructural (`RV1s / 1m-bar`)**: A lo largo de `3,945` barras válidas, $\hat{\sigma}_{1\text{h,RV1s}} / \hat{\sigma}_{1\text{h,bar}}$ presenta mediana **`1.09x`**, media **`1.30x`** y `p90 = 2.09x`. La volatilidad de 1 s de `SymbolMicroState` amplifica el rebote bid-ask en ticks estrechos, haciendo $Z_{\text{liq,RV1s}}$ conservador frente al $Z_{\text{liq,bar}}$ de barras de 1 min (`0.86` vs `1.12` en la entrada de `RIVERUSDT`).

### 3.2 Frontera de Pareto Offline (PnL Realizado y MTM incl. Zombis Abiertos)

Emparejando causalmente las entradas de los `8,587` trades cerrados y de las `153` posiciones abiertas en `latest_state.json` (verificado `0` posiciones anteriores al `pulse_seq = 1`; cobertura causal de `ER_30m`/`range_60m` = `2,894 / 4,432 = 65.3%`):

| Regla Física Candidata | `M1_Ref` (`Base: 19 Emg, Net +$24.35, uPnL -$66.64`) | `M1_CycleV1` (`Base: 3 Liq, Net +$179.48, uPnL -$80.81`) | `M4_Ref` (`Base: 13 Emg, Net -$18.28, uPnL -$34.60`) | `M4_CycleV1` (`Base: 3 Liq, Net +$109.39, uPnL -$32.96`) | Veredicto Pareto |
|---|---|---|---|---|---|
| **`Z_liq_rv1s >= 0.75`** | `16/19` \| `TP_sac 40.3%` \| `Real +$98.58` \| `MTM +$98.58` | `0/3` \| `TP_sac 31.3%` \| `Real -$67.56` \| `MTM -$54.98` | **`13/13`** \| `TP_sac 34.1%` \| `Real +$132.63` \| `MTM +$132.63` | **`3/3`** \| `TP_sac 19.1%` \| `Real +$6.63` \| `MTM +$6.63` | Insuficiente (`Z=0.86` pasa en `RIVER`). |
| **`Z_liq_rv1s >= 1.00`** | **`19/19`** \| `TP_sac 48.1%` \| `3/21 zmb` \| `Real +$83.74` \| `MTM +$84.47` | **`3/3`** \| `TP_sac 36.8%` \| `6/23 zmb` \| `Real -$63.46` \| `MTM -$50.62` | **`13/13`** \| `TP_sac 34.1%` \| `0/15 zmb` \| `Real +$132.63` \| `MTM +$132.63` | **`3/3`** \| `TP_sac 19.1%` \| `0/15 zmb` \| `Real +$6.63` \| `MTM +$6.63` | **100% eliminación** en todos los brazos; en `M1Cycle` sacrifica cola de `RIVER`. |
| **`Z_liq_rv1s >= 2.00..3.00`** | `19/19` \| `TP_sac 72–91%` \| `Real -$6.78..+$32.62` | `3/3` \| `TP_sac 65–91%` \| `Real -$116..-$163` | `13/13` \| `TP_sac 50–77%` \| `Real +$60..+$105` | `3/3` \| `TP_sac 40–73%` \| `Real -$26..-$70` | **`NO-GO (FALSADO)`**: sobre-estrangula el `72%–91%` de TPs sanos. |
| **`sigma_60s <= 60 bps`** | **`19/19`** \| `TP_sac 41.1%` \| `0/21 zmb` \| **`Real +$101.77` \| `MTM +$101.77`** | **`3/3`** \| `TP_sac 34.1%` \| `5/23 zmb` \| `Real -$55.01` \| `MTM -$42.44` | **`13/13`** \| `TP_sac 32.9%` \| `0/15 zmb` \| `Real +$131.87` \| `MTM +$131.87` | **`3/3`** \| `TP_sac 20.6%` \| `0/15 zmb` \| `Real +$2.26` \| `MTM +$2.26` | **Frontera superior en `Ref`**: máximo PnL neto en `M1_Ref` (`+$126.12` total). |
| **`sigma_60s <= 50 bps`** | `19/19` \| `TP_sac 49.9%` \| `Real +$75.79` | `3/3` \| `TP_sac 40.5%` \| `Real -$77.82` | `13/13` \| `TP_sac 35.7%` \| `Real +$127.40` | `3/3` \| `TP_sac 23.1%` \| `Real -$2.05` | Peor que `<= 60 bps` en los 4 brazos. |
| **`spread_byb <= 4.0 bps`** | `10/19` \| `TP_sac 39.8%` \| `9/21 zmb` \| `MTM +$27.74` | `3/3` \| `TP_sac 35.2%` \| `9/23 zmb` \| `MTM -$42.55` | `6/13` \| `TP_sac 21.5%` \| `6/15 zmb` \| `MTM +$91.08` | `0/3` (`EDEN` entró a `sp=2.80`) \| `MTM -$15.33` | No basta solo (deja pasar `EDEN`), pero limpia `9/21` y `6/15` zombis. |
| **`NOT(ER30>=0.5 & rng>=300)`** | `6/19` \| `TP_sac 12.8%` \| `6/21 zmb` \| `MTM +$26.34` | **`3/3`** \| `TP_sac 12.7%` \| `5/23 zmb` \| **`Real +$1.19` \| `MTM +$21.77`** | `0/13` \| `TP_sac 9.4%` \| `MTM -$8.27` | **`3/3`** \| `TP_sac 6.3%` \| `2/15 zmb` \| **`Real +$24.48` \| `MTM +$29.76`** | Cobertura parcial (`65.3%`) y falla en `M4_Ref` temprano; solo sensor auxiliar. |
| **`sig60 <= 60 & Z >= 0.85`** | **`19/19`** \| `TP_sac 46.7%` \| `Real +$89.44` \| `MTM +$89.44` | **`3/3`** \| `TP_sac 36.2%` \| `5/23 zmb` \| `MTM -$49.05` | **`13/13`** \| `TP_sac 35.7%` \| `Real +$127.92` \| `MTM +$127.92` | **`3/3`** \| `TP_sac 21.2%` \| `MTM +$1.92` | Doble seguro físico instantáneo (`sig60`) + 1 h (`Z_rv1s`). |
| **`sig60 <= 60 & Z >= 0.85 & sp <= 4.0`** | **`19/19`** \| `TP_sac 59.2%` \| `9/21 zmb` \| `Real +$54.10` \| `MTM +$71.60` | **`3/3`** \| `TP_sac 49.7%` \| `9/23 zmb` \| `MTM -$67.45` | **`13/13`** \| `TP_sac 38.9%` \| `6/15 zmb` \| `Real +$120.75` \| `MTM +$131.14` | **`3/3`** \| `TP_sac 25.0%` \| `6/15 zmb` \| `MTM +$4.46` | Limpia `39%–43%` de zombis abiertos y 100% de emergencias/liqs; alto sacrificio en `M1_Cycle`. |

**Degradación física de `fill_ratio` en `Tier500` + `Control2000` (Tabla 5C)**:
- En `M1_Ref` (`n=881`), cuando $\sigma_{60\text{s}} \ge 70\text{ bps}$ (`n=313`), el `fill_ratio` cae de `0.540` ($\sigma<25$) a **`0.415`** (`74.1%` parciales), `net_bps` se desploma a **`-16.7 bps`** (`-$94.35`) y ocurren **`11/13` emergencias** de esos tiers.
- En `M4_Ref` (`n=673`), cuando $\sigma_{60\text{s}} \ge 70\text{ bps}$ (`n=195`), el `fill_ratio` cae de `0.662` a **`0.409`** (`74.9%` parciales), `net_bps` cae a **`-22.0 bps`** (`-$132.66`) y ocurren **`8/9` emergencias**; además para `3.0 < spread_byb <= 4.0` (`n=51`) `net_bps = -25.5 bps` (`-$49.36`).
- **Nota de sesgo cero sobre `M1_CycleV1`**: En `Micro64`, `Z_liq_rv1s >= 1.00` y `sig60<=60 & sp<=4` **mejoran** el MTM (`+$5.14` y `+$4.82`), pero en `Control2000` (`Base +$140.25` realizado) bloquean un tramo hiper-rentable de `RIVERUSDT`. Decidir el filtro definitivo requiere ver si la serie `24 h–72 h` de `RIVERUSDT` mantiene ese superávit o acumula múltiples liquidaciones de clip completo (`-$131.25` cada una en `Control2000`).

### 3.3 Deadlock de `G_ciclo` vs `Liq-Debt Carve-Out` y Cuarentena por Histéresis

1. **Mecanismo exacto del Deadlock ([`cycle_flush_types.rs:248-251`](../src/domain/cycle_flush_types.rs#L248-L251), [`ablation_cycle_flush.rs:296-316`](../src/application/ablation_cycle_flush.rs#L296-L316), [`ablation_policy.rs:106-114`](../src/application/ablation_policy.rs#L106-L114))**:
   - Toda liquidación aislada pierde `-margin_e8 = -6.5625% * W_op` a clip lleno (`$4.20` / `$32.81` / `$131.25`) y se resta directamente de `cycle_realized_net_e8` (`G_ciclo`). Mientras `G_ciclo <= 0`, `ratio_within_scaled` devuelve **`false` incondicionalmente**, bloqueando todo `CycleFlush` durante **`~190–380` TPs netos consecutivos** (en el snapshot de 15.66 h, el promedio por TP ganador es `$0.0210` en `Micro64`, `$0.1240` en `Tier500` y `$0.3561–$0.4013` en `Control2000`). En esta muestra de 15.66 h, `G_act` logró mantenerse `> 0` solo porque las liquidaciones ocurrieron con `fill_ratio` reducido (`0.30/0.08` y `0.40/0.10` en `Tier500`/`Control2000`) y después de acumular TPs previos.
2. **Impacto del `Liq-Debt Carve-Out` al corte `pulse_seq = 940` (Tabla 6A)**:
   Separando la pérdida por liquidación en una cubeta `liq_debt_e8` (preservando `drift_e8 == 0` exacto en el ledger y exigiendo `op_wallet_e8 > W_0` para habilitar `vault_transfer_e8` al cierre del ciclo):
   - **`M4_CycleV1 Micro64`**: `G` pasa de `$1.27` (`L/G = 87.5%`, bloqueado) a **`$5.46` (`L/G = 20.3%`, listo para flush bajo techo `35%`)**.
   - **`M4_CycleV1 Tier500`**: `G` pasa de `$19.32` (`L/G = 40.7%`, bloqueado) a **`$32.43` (`L/G = 24.2%`, listo para flush bajo techo `35%`)**.
   - **`M4_CycleV1 Control2000`**: `27.1% -> 23.6%`.
   - **`M1_CycleV1 Micro64 / Tier500`**: ratio cae a más de la mitad (`197.8% -> 85.1%` y `92.1% -> 70.5%`); `Control2000` mejora de `32.3% -> 30.1%`.
3. **Cuarentena Post-Liquidación / Post-Emergencia por Histéresis (Tabla 6B)**:
   - Disparo tras `PruneEmergency` en **`M1_Ref`** (`EDENUSDT 08:21:20`, `RIVERUSDT 14:22:11`): cuarentena `6 h` bloquea `13` emergencias posteriores y **suma `+$25.91` Realizado/MTM**; `12 h / 24 h` sobre-bloquean `RIVERUSDT` y diluyen el beneficio a `+$5.76 / +$0.01`.
   - Disparo tras `PruneEmergency` en **`M4_Ref`** (`EDENUSDT 08:21:20`): bloquea `9–10` emergencias posteriores y **suma `+$42.78` (`6 h`), `+$55.47` (`12 h`) y `+$56.10` (`24 h` / Histéresis `Z>=1.0 & sig<=40` por 30m)**.
   - Disparo tras `IsolatedLiquidation` en `M1_CycleV1` (`14:40:35`): llega demasiado tarde (tras `7.9 h` de operativa); evita `2–3` zombis (`+$8.70..+$8.97`) a costa de `-$36.68..-$37.26` en TPs posteriores (`MTM -$28`). Confirma que la cuarentena con histéresis debe emparejarse con **prevención pre-entrada + L2A temprano**, no sustituirlas.

---

## 4. Blueprint de Arquitectura V4.1 (`11 brazos × 5 tiers = 55 portafolios`)

### 4.1 Mapa Exacto `file:line` en `src/` y Preparación Multi-Tier

| Componente / Contrato | Ubicación Exacta (`file:line`) | Comportamiento V4 Actual | Disposición / Cambio Propuesto para V4.1 (Sin Editar Hoy) |
|---|---|---|---|
| **Leyes D & Chassis** | [`Cargo.toml:15-21`](../Cargo.toml#L15-L21), [`cli.rs:11-34`](../src/interfaces/cli.rs#L11-L34) | `3` deps (`thiserror, serde, serde_json`), `max_file_lines = 350`. | **Inmutable**. Todo nuevo módulo (`ablation_post_close.rs`, `m1_cycle_v4.rs`, etc.) `<= 350` líneas. |
| **Tiers `--tiers`** | [`ablation_types.rs:37-114`](../src/domain/signals/ablation_types.rs#L37-L114), [`cli_paper_live.rs:64-67`](../src/interfaces/cli_paper_live.rs#L64-L67) | `parse_tiers_csv` acepta `1..=10` tiers enteros `>= 10`. `label()` mapea `64->Micro64`, `2000->Control2000`, `200/500/1000->Tier200/Tier500/Tier1000`. | **`0` cambios en Rust**: basta pasar `VORTEX_TIERS=64,200,500,1000,2000` en [`run_v4_168h.sh:8`](../deploy/v4/run_v4_168h.sh#L8). |
| **Registro de Brazos (9 -> 11)** | [`src/domain/arms/mod.rs:218-228`](../src/domain/arms/mod.rs#L218-L228), [`ablation_enums.rs:4-14`](../src/domain/signals/ablation_enums.rs#L4-L14) | `ACTIVE_ARMS: [&'static dyn ArmPolicy; 9]`; `ArmId` con 9 variantes. | Añadir `M1CycleV4` (`M1_CycleV4`) y `M4CycleV4` (`M4_CycleV4`) -> `11` brazos × `5` tiers = **`55` portafolios** (`M_cum_ref` a actualizar en `ablation_runner.rs:17`). |
| **Núcleo TP y Gates** | [`m2_steroids_core.rs:11-246`](../src/domain/arms/m2_steroids_core.rs#L11-L246), [`m3_sprt_bounded.rs:107-181`](../src/domain/arms/m3_sprt_bounded.rs#L107-L181) | Los 9 brazos comparten idéntico `M2SteroidsConfig` (`TP = (0.60*sig60).clamp(10,16)`). `M3_Ref` no usa `SprtTracker` para salidas (`L147-156`). | `M3_Ref` **congelado**. `M1CycleV4`/`M4CycleV4` heredan `M2SteroidsConfig` + compuerta anti-liq calibrada post-24h/72h + L2A + `Liq-Debt Carve-Out`. |
| **Puerta L2A/L2B en Cycle** | [`src/domain/arms/mod.rs:198-200`](../src/domain/arms/mod.rs#L198-L200), [`ablation_pruning.rs:174-192`](../src/application/ablation_pruning.rs#L174-L192) | `uses_emergency_pruning_2a_2b()` devuelve `false` en todos los Cycle; `ablation_runner.rs:253-255` arma cooldown solo tras liquidar. | Permitir L2A (`dist_liq <= 10%`) en `CycleV4` con cooldown por histéresis (`PruningTracker` [`ablation_pruning_state.rs:56-123`](../src/application/ablation_pruning_state.rs#L56-L123)). |
| **Bug Realloc en Markouts** | [`ablation_markout_queue.rs:34, 144-153`](../src/application/ablation_markout_queue.rs#L34), [`ablation_vault.rs:139-145`](../src/application/ablation_vault.rs#L139-L145) | `std::mem::take(&mut self.queue)` reinicia la capacidad del `VecDeque` a `0` cada tick completado + `String::clone()` en cada cierre + scan `O(Arms * Q)`. | Reemplazar por retención in-place o anillo fijo por símbolo (`post_close_update`). |
| **Flushes por Línea & `to_vec`** | [`ablation_telemetry.rs:305-315`](../src/application/ablation_telemetry.rs#L305-L315), [`cli_paper_live.rs:122-134`](../src/interfaces/cli_paper_live.rs#L122-L134), [`ablation_fifo.rs:163`](../src/application/ablation_fifo.rs#L163) | `write_jsonl_line` hace `serde_json::to_string` + `w.flush()` en **cada línea**; `FifoDualClockEngine::on_book` clona `bids.to_vec()`/`asks.to_vec()` × 55 portafolios en cada `BookL2`. | `flush()` periódico en pulso (`60 s`) + `scratch_json: Vec<u8>` reutilizable; compartir L2 snapshot o reducir copias en `FifoDualClockEngine`. |

### 4.2 Diseño Exacto del Nuevo Evento Zero-Alloc `post_close_update`

Para resolver la brecha de observabilidad entre los 4 puntos discretos de `markout_update` (`1s/5s/15s/60s`) y el camino continuo post-cierre hasta `5 min` (`+15s/+30s/+60s/+180s/+300s`), se propone un módulo aislado `src/application/ablation_post_close.rs` (`<= 250` líneas) propiedad única de `AblationVaultHub` ([`ablation_vault.rs:34-40`](../src/application/ablation_vault.rs#L34-L40)):

1. **Estructura fija en memoria (`#[repr(C)] #[derive(Copy, Clone)]`) — exactamente `96 bytes`, `align = 8`, `0` padding desperdiciado, `0` allocs**:
   ```rust
   pub const POST_CLOSE_HORIZONS_NS: [i64; 5] = [
       15_000_000_000, 30_000_000_000, 60_000_000_000, 180_000_000_000, 300_000_000_000,
   ];
   pub const POST_CLOSE_RING_CAP: usize = 2048; // potencia de 2 -> máscara & 2047

   #[repr(C)]
   #[derive(Copy, Clone, Default)]
   pub struct PostCloseSlot {
       pub close_ts_ns: i64,       // 8 B  [0..8]
       pub trade_id: u64,          // 8 B  [8..16]
       pub exit_px_e8: i64,        // 8 B  [16..24]
       pub post_ret_bps: [f64; 5], // 40 B [24..64] (+15s, +30s, +60s, +180s, +300s)
       pub post_mfe_bps: f64,      // 8 B  [64..72]
       pub post_mae_bps: f64,      // 8 B  [72..80]
       pub hit_first_bps: f64,     // 8 B  [80..88] (NaN/0.0 si sin barrera simétrica tocada)
       pub tier_usd: u32,          // 4 B  [88..92]
       pub arm_idx: u8,            // 1 B  [92]
       pub sym_idx: u8,            // 1 B  [93]
       pub side_and_reason: u8,    // 1 B  [94] (bit 7 = Side, bits 0..6 = ExitReason)
       pub done_mask: u8,          // 1 B  [95] (bits 0..4 horizontes; 0x1F = completo)
   } // size_of::<PostCloseSlot>() == 96 bytes exactos
   ```
2. **Topología por símbolo y cursores monótonos**:
   - `PostCloseTracker` pre-aloca al arranque `rings: Box<[SymbolPostCloseRing]>` de tamaño `MAX_SYMBOLS` (o `24`), cada uno con `[PostCloseSlot; 2048]` y 5 cursores `u64` monótonos `h_head: [u64; 5]` (`tail >= h_head[0] >= ... >= h_head[4] == head`), más un único `scratch_json: Vec<u8>` (`with_capacity(512)`).
   - **Cálculo de `post_mfe_bps`, `post_mae_bps` y `hit_first_bps`**: En cada `BookL2(sym_idx, mid_e8, now_ns)`, solo se recorre el anillo de **ese único símbolo** (`rings[sym_idx]`, típicamente `0–30` slots activos; máximo teórico `2,048`) actualizando `post_mfe_bps = max(post_mfe_bps, mk)`, `post_mae_bps = min(post_mae_bps, mk)`, fijando `hit_first_bps` en el primer cruce de barrera simétrica configurada (e.g. `±delta_bps`, signo `+` si alcanzó primero `+delta` y `-` si `-delta`), y avanzando cada cursor `h_head[h]` en `O(1)` cuando `now_ns - close_ts_ns >= POST_CLOSE_HORIZONS_NS[h]`. Al completar `h_head[4]` (`+300 s`), serializa en `scratch_json.clear()` sin crear `String` ni `Vec` temporales y escribe al `BufWriter` de `vault_v4_168h/<arm>/events.jsonl` usando `self.spec_syms[slot.sym_idx as usize].as_str()`.
   - **Overhead de RAM**: `24 símbolos × 2,048 slots × 96 B = 4,718,592 B` = **`4.50 MiB`** (`12.00 MiB` para `MAX_SYMBOLS = 64`). Sumado al resto del motor Rust (`~28–35 MiB`) y el feeder (`~50–60 MiB`), el cgroup `vortex-alfa4-168h.service` (`MemoryHigh=640M / MemoryMax=1024M`) operará en **`~85–110 MiB` RSS** (con >5x de margen).

### 4.3 Auditoría Forense RAM/CPU/Disco en `t3.small Unlimited` (`2 GiB RAM / 13 GiB Disco`)

#### Causa Raíz Exacta de los `203 MiB` RSS de `vortex-alfa4-web.service` en `7 h` (`27` portafolios)
El servicio [`deploy/v4/vortex-alfa4-web.service:18-19`](../deploy/v4/vortex-alfa4-web.service#L18-L19) fija `MemoryHigh=200M` y `MemoryMax=300M`. A la hora 7 ya había rebasado `MemoryHigh=200M` por 5 estructuras acumulativas en [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) y [`klines_cache.py`](../scripts/web_observatory/klines_cache.py):
1. **`_ArmVaultCache.events` (`deque(maxlen=10_000)` por brazo, [`vault_store.py:119, 135-144`](../scripts/web_observatory/vault_store.py#L119))**: saturado rápidamente por `queue_abort` (`859,565` en `15.66 h`) almacenando dicts completos (`808–1,677 B`/item -> **`~70–90 MiB`** en 9 brazos).
2. **`_ArmVaultCache.trades` (`deque(maxlen=25_000)` por brazo, [`vault_store.py:118, 131-133`](../scripts/web_observatory/vault_store.py#L118)) + `_norm_trade` ([`L93-111`](../scripts/web_observatory/vault_store.py#L93-L111))**: dicts de 36 claves sin `sys.intern()` (`1,712 B`/dict en Py3.12, `~2.1 KiB` en Py3.10 -> **`367 MiB`** al tope de 9 brazos; **`449 MiB`** en 11 brazos).
3. **`markouts_by_tid` (`30,000`/brazo, [`vault_store.py:121, 140-142`](../scripts/web_observatory/vault_store.py#L121)) + `markout_events` (`deque(maxlen=3_000)`, [`L120, 143`](../scripts/web_observatory/vault_store.py#L120))**: duplican los markouts en dos estructuras (`126 MiB` en 9 brazos / `154 MiB` en 11 brazos al tope).
4. **`micro64_series` (lista COMPLETAMENTE NO ACOTADA, [`vault_store.py:125, 151-155`](../scripts/web_observatory/vault_store.py#L125)) + `compute_goal_64_to_95` ([`goal_metrics.py:114-188`](../scripts/web_observatory/goal_metrics.py#L114-L188))**: crece indefinidamente hasta `10,080` dicts/brazo (`53 MiB` en 11 brazos) y se reconstruye entera cada `5 s` al consultar `/api/status` antes de comprimirla a 300 pts.
5. **Bomba de arranque/reinicio en `_JsonlTail.poll()` ([`vault_store.py:66-90`](../scripts/web_observatory/vault_store.py#L66-L90))**: lee todo el rango pendiente en chunks de `2 MiB` y materializa **todas las líneas en una lista `out: list[dict]`** con expansión de **`3.3x–5.97x` sobre el tamaño en disco** (`150–500+ MiB` transitorios). Cuando el proceso alcanza `MemoryMax=300M` y `systemd` lo reinicia (`Restart=on-failure`, `RestartSec=5s`), `_JsonlTail.poll()` relee desde `offset=0` y provoca un **bucle infinito de OOM crashes**. *(Agrava: `KlinesCache._offline_candles()` [`klines_cache.py:23, 116-167`](../scripts/web_observatory/klines_cache.py#L23) escanea `8 MiB` de `regime_1m.jsonl` que **ni siquiera contiene precios**, generando `~28–110 MiB` transitorios sin caché).*

#### Proyección Empírica 168 h en V4.1 (`55` Portafolios = `11 × 5`) y Mitigaciones Bloqueantes

| Recurso `t3.small Unlimited` | Estado Actual / Sin Parches (`55p`, `168h`) | Con Mitigaciones Obligatorias V4.1 (`55p`, `168h`) | Margen vs Hardware (`2,048 MiB` / `13 GiB`) |
|---|---|---|---|
| **Disco Vaults (`11` bóvedas)** | `2,752.6 MiB` (`trades=233.4`, `events=2,024.0` incl. `post_close_update=69.8`, `regime=495.2`) | `2,752.6 MiB` (`2.69 GiB`) | `20.7%` de `13 GiB` (`OK`). |
| **Disco Legados (`--out-jsonl` + `--trades-jsonl`)** | `+1,218.5 MiB` (`v4_168h_events=1,153.6`, `v4_168h_trades=64.9`) -> Total `3,971.1 MiB` (`29.8%` de `13 GiB`) | **`0 MiB` si se omiten/desactivan legados cuando `--vault-dir` está activo** (ahorra `1.19 GiB`) | `20.7%`–`29.8%` (`OK` limpiando snapshots previos). |
| **RAM `vortex-alfa4-168h` (Rust + Feeder)** | `~80–110 MiB` RSS (incl. `4.50 MiB` `PostCloseTracker`) | `~80–110 MiB` RSS (`MemoryHigh=640M / Max=1024M`) | `~6x` de holgura. |
| **RAM `vortex-alfa4-tg`** | `~35 MiB` RSS (`MemoryHigh=96M / Max=128M`; añadir lectura streaming en `_read_new_jsonl_rows`) | `~35 MiB` RSS | `~3.6x` de holgura. |
| **RAM `vortex-alfa4-web` (Observatorio)** | **`~950–1,150 MiB` RSS + `250–500 MiB` spike -> `OOM NO-GO`** (y arriesga matar al motor Rust `Restart=no` si se sube el cgroup!) | **`~50–75 MiB` RSS** (6 parches abajo + `MALLOC_ARENA_MAX=2`) | **Seguro debajo de `MemoryHigh=200M / Max=300M`** (`>1.4 GiB` libres en host). |

**Los 6 parches bloqueantes en `scripts/web_observatory/` (y acoplamiento 11 brazos) previos a lanzar V4.1**:
1. Reemplazar `out: list[dict]` en `_JsonlTail.poll()` (`vault_store.py:66-90`) por un callback en streaming línea-a-línea (`on_row(obj)`), eliminando el pico OOM de arranque (`150–500+ MiB`). *(Aplicar el mismo patrón a `_read_new_jsonl_rows` en `vortex_alfa4_telegram.py:1057-1093`)*.
2. Reducir anillos por brazo (`trades` `25,000 -> 2,500`, `events` `10,000 -> 1,000` descartando `queue_abort` del anillo tras incrementar contadores, `markouts_by_tid` `<= 2,500` como tupla de 4 floats en vez de dict, eliminar duplicado `markout_events`), usar clase `__slots__` + `sys.intern()` (`1,712 B -> ~320 B/trade`) y mantener totales/curva FIFO incrementalmente -> **`~687 MiB` caen a `~18 MiB`**.
3. Acotar `micro64_series` a tuplas compactas de 5 enteros y compactar con `compress_series(..., max_points=600)` al superar `1,200`, cacheando `compute_goal_64_to_95` por `pulse_seq` -> `53 MiB -> <0.6 MiB`.
4. Corregir `KlinesCache._offline_candles()` (`klines_cache.py:116-167`) eliminando el escaneo inútil de `regime_1m.jsonl`, bajando `_MAX_SCAN_BYTES` a `1–2 MiB` en streaming y cacheando `15 s`.
5. Cachear la respuesta JSON de `/api/status` durante `2.0 s` (o por `mtime` de `latest_state.json`), evitar duplicar `heatmap` / `heatmap_9x3` en [`http_server.py:107-108`](../scripts/web_observatory/http_server.py#L107-L108) y acotar concurrencia HTTP (`8` hilos) + `MALLOC_ARENA_MAX=2` en [`vortex-alfa4-web.service`](../deploy/v4/vortex-alfa4-web.service).
6. Actualizar el listado fijo de `9` brazos a `11` brazos en `web_observatory/__init__.py:10-20, 32-48`, `ui_app_js.py:6, 13, 210`, `ui_templates.py:76, 86` y `vortex_alfa4_telegram.py:41-90`.

---

## 5. Evidencia Determinista de Verificación

### 5.1 Determinismo del Script, Codificación y Estado del Repositorio

- **Doble ejecución determinista**:
  - Comando: `python scripts/research/audit_v4_14h_v41_feasibility.py` (2 corridas consecutivas sobre `data_local/audit_v4_14h`).
  - `SHA-256` Corrida 1: `c46d80ed093b3c18984e6c15bfe9f6b9ff7b008a8d2e9f8eebaacba25a38a92f` (exit code `0`).
  - `SHA-256` Corrida 2: `c46d80ed093b3c18984e6c15bfe9f6b9ff7b008a8d2e9f8eebaacba25a38a92f` (exit code `0`).
  - `Traceback`: `0` | `nan`: `0` | `inf`: `0` | `crlf`: `0` | `bom`: `False`.
- **Integridad de árbol productivo (`git status --short` y `git status --short -uall`)**:
```text
$ git status --short
 M DOCS/INDEX.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/

$ git status --short -uall
 M DOCS/INDEX.md
?? DOCS/V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md
?? scripts/research/audit_v4_14h_v41_feasibility.py
```
*(Verificado: `git diff --stat -- src Cargo.toml deploy scripts/vortex_alfa4_telegram.py scripts/web_observatory` vacío = **0 bytes modificados**).*

### 5.2 Salida Cruda Sin Editar de `python scripts/research/audit_v4_14h_v41_feasibility.py` (`593` líneas)

```text
====================================================================================================
[SECTION 1] SNAPSHOT INTEGRITY, INVENTORY & V1/V2/V3 EQUIVALENCE
====================================================================================================
Snapshot root       : data_local/audit_v4_14h | run_id=v4_run_1796971295642423523
latest_state.json   : pulse_seq=940 ts=2026-12-11 22:21:36 UTC | events_processed=151,272,594 | drift_e8=0
Trade count cross   : latest_state=8587 | sum(9 vaults)=8587 | v4_168h_trades.jsonl=8587 (bad=0) | open_positions=153
v4_168h_summary.json: NOTE startup-only artifact (events_total=6112, trades_closed=0, drift_e8=0, m_cum_ref=321, rtt_ms=4.0)

-- Table 1A: 9-Vault Inventory, Time Window, Bad Lines, Drift & Exit/Event Counts --
Arm          TrL     EvL  RgL Bad Drift Window UTC                               DurH | Exits (TP/Stub/Emg/Liq)  | Events (QA/MK/FD/PR/LQ)
M3_Ref       163   74465  940   0     0 2026-12-11 06:42:35..22:21:36           15.65 |  162/ 1/ 0/ 0            | 74288/163/13/1/0
M1_Ref      1406  111114  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 | 1376/11/19/ 0            | 109520/1406/154/34/0
M1_CycleV1  1178   93527  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 | 1161/14/ 0/ 3            | 92172/1178/155/19/3
M1_CycleV2  1178   93527  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 | 1161/14/ 0/ 3            | 92172/1178/155/19/3
M1_CycleV3  1178   93527  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 | 1161/14/ 0/ 3            | 92172/1178/155/19/3
M4_Ref      1030  106999  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 | 1010/ 7/13/ 0            | 105907/1030/42/20/0
M4_CycleV1   818   98657  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 |  805/10/ 0/ 3            | 97778/818/45/13/3
M4_CycleV2   818   98657  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 |  805/10/ 0/ 3            | 97778/818/45/13/3
M4_CycleV3   818   98657  940   0     0 2026-12-11 06:42:08..22:21:36           15.66 |  805/10/ 0/ 3            | 97778/818/45/13/3

-- Table 1B: Cycle V1/V2/V3 Normalized Byte Equivalence & LOCKED_24H Verification --
  M1_CycleV1..V3: trades_eq=[('V2', True), ('V3', True)] events_eq=[('V2', True), ('V3', True)] regime_eq=[('V2', False), ('V3', False)] | cycle_phases={'LOCKED_24H': 8460}
  M4_CycleV1..V3: trades_eq=[('V2', True), ('V3', True)] events_eq=[('V2', True), ('V3', True)] regime_eq=[('V2', False), ('V3', False)] | cycle_phases={'LOCKED_24H': 8460}

-- Table 1C: 27-Portfolio Live Ledger Snapshot (pulse_seq=940, latest_state.json) --
Arm        Tier           W0    Wallet     EqMTM     uPnL  SnapNet    TrNet OpenFeeF   Tr   TP St Em Lq Zm Dr
M3_Ref     Micro64        64     64.89     64.71    -0.18    +0.89    +0.89    -0.01   54   54  0  0  0  1  0
M3_Ref     Tier500       500    506.77    505.36    -1.42    +6.77    +6.81    -0.04   54   54  0  0  0  1  0
M3_Ref     Control2000  2000   2027.75   2022.09    -5.67   +27.75   +27.92    -0.17   55   54  1  0  0  1  0
M1_Ref     Micro64        64     62.50     60.27    -2.23    -1.50    -1.14    -0.37  525  519  0  6  0  7  0
M1_Ref     Tier500       500    509.33    487.80   -21.53    +9.33   +12.18    -2.86  448  437  4  7  0  7  0
M1_Ref     Control2000  2000   2010.48   1967.60   -42.88   +10.48   +13.30    -2.83  433  420  7  6  0  7  0
M1_CycleV1 Micro64        64     67.16     60.90    -6.26    +3.16    +3.55    -0.39  370  369  0  0  1  8  0
M1_CycleV1 Tier500       500    532.75    502.60   -30.15   +32.75   +35.68    -2.93  375  369  5  0  1  8  0
M1_CycleV1 Control2000  2000   2137.42   2093.01   -44.41  +137.42  +140.25    -2.83  433  423  9  0  1  7  0
M1_CycleV2 Micro64        64     67.16     60.90    -6.26    +3.16    +3.55    -0.39  370  369  0  0  1  8  0
M1_CycleV2 Tier500       500    532.75    502.60   -30.15   +32.75   +35.68    -2.93  375  369  5  0  1  8  0
M1_CycleV2 Control2000  2000   2137.42   2093.01   -44.41  +137.42  +140.25    -2.83  433  423  9  0  1  7  0
M1_CycleV3 Micro64        64     67.16     60.90    -6.26    +3.16    +3.55    -0.39  370  369  0  0  1  8  0
M1_CycleV3 Tier500       500    532.75    502.60   -30.15   +32.75   +35.68    -2.93  375  369  5  0  1  8  0
M1_CycleV3 Control2000  2000   2137.42   2093.01   -44.41  +137.42  +140.25    -2.83  433  423  9  0  1  7  0
M4_Ref     Micro64        64     64.47     62.27    -2.20    +0.47    +0.50    -0.03  357  353  0  4  0  5  0
M4_Ref     Tier500       500    513.89    505.48    -8.41   +13.89   +14.04    -0.15  351  346  1  4  0  5  0
M4_Ref     Control2000  2000   1966.97   1942.98   -23.99   -33.03   -32.82    -0.21  322  311  6  5  0  5  0
M4_CycleV1 Micro64        64     65.27     64.16    -1.11    +1.27    +1.29    -0.03  285  283  1  0  1  5  0
M4_CycleV1 Tier500       500    519.32    511.47    -7.86   +19.32   +19.49    -0.16  272  268  3  0  1  5  0
M4_CycleV1 Control2000  2000   2088.41   2064.41   -23.99   +88.41   +88.61    -0.21  261  254  6  0  1  5  0
M4_CycleV2 Micro64        64     65.27     64.16    -1.11    +1.27    +1.29    -0.03  285  283  1  0  1  5  0
M4_CycleV2 Tier500       500    519.32    511.47    -7.86   +19.32   +19.49    -0.16  272  268  3  0  1  5  0
M4_CycleV2 Control2000  2000   2088.41   2064.41   -23.99   +88.41   +88.61    -0.21  261  254  6  0  1  5  0
M4_CycleV3 Micro64        64     65.27     64.16    -1.11    +1.27    +1.29    -0.03  285  283  1  0  1  5  0
M4_CycleV3 Tier500       500    519.32    511.47    -7.86   +19.32   +19.49    -0.16  272  268  3  0  1  5  0
M4_CycleV3 Control2000  2000   2088.41   2064.41   -23.99   +88.41   +88.61    -0.21  261  254  6  0  1  5  0

====================================================================================================
[SECTION 2] MARKOUT AUDIT & SIGN INVERSION (9 ARMS x 3 TIERS x REGIMES x SESSIONS x SYMBOLS)
====================================================================================================
-- Join Integrity (trades.jsonl <-> markout_update in events.jsonl on (tier, trade_id)) --
  M3_Ref    : trades= 163 joined= 163 ref_ts==close_ts: 163 ref_px==exit_px: 163 completed: 163
  M1_Ref    : trades=1406 joined=1406 ref_ts==close_ts:1406 ref_px==exit_px:1406 completed:1406
  M1_CycleV1: trades=1178 joined=1178 ref_ts==close_ts:1178 ref_px==exit_px:1178 completed:1178
  M1_CycleV2: trades=1178 joined=1178 ref_ts==close_ts:1178 ref_px==exit_px:1178 completed:1178
  M1_CycleV3: trades=1178 joined=1178 ref_ts==close_ts:1178 ref_px==exit_px:1178 completed:1178
  M4_Ref    : trades=1030 joined=1030 ref_ts==close_ts:1030 ref_px==exit_px:1030 completed:1030
  M4_CycleV1: trades= 818 joined= 818 ref_ts==close_ts: 818 ref_px==exit_px: 818 completed: 818
  M4_CycleV2: trades= 818 joined= 818 ref_ts==close_ts: 818 ref_px==exit_px: 818 completed: 818
  M4_CycleV3: trades= 818 joined= 818 ref_ts==close_ts: 818 ref_px==exit_px: 818 completed: 818

-- Table 2A: All 9 Arms x 3 Tiers Markout Audit on TakeProfitSv --
Arm        Tier        n_TP     Net$    mk1s    mk5s   mk15s   mk60s trim5_60
M3_Ref     Micro64       54    +0.89   +2.40   +2.58   +2.88   +0.94    +0.32
M3_Ref     Tier500       54    +6.81   +2.60   +3.32   +2.98   +0.86    +0.35
M3_Ref     Control2000   54   +27.98   +3.81   +3.98   +3.01   +0.49    +0.31
M1_Ref     Micro64      519   +11.07   +2.92   +1.32   +0.92   +0.11    +0.29
M1_Ref     Tier500      437   +53.67   +5.39   +2.72   +1.84   +5.54    +4.61
M1_Ref     Control2000  420  +148.16   +5.99   +2.06   +2.42   +3.08    +3.86
M1_CycleV1 Micro64      369    +7.74   +3.08   +1.57   +1.94   -1.55    -0.46
M1_CycleV1 Tier500      369   +45.74   +4.40   +2.28   +3.15   -0.29    +0.87
M1_CycleV1 Control2000  423  +150.63   +6.03   +4.60   +4.53   +3.34    +4.27
M1_CycleV2 Micro64      369    +7.74   +3.08   +1.57   +1.94   -1.55    -0.46
M1_CycleV2 Tier500      369   +45.74   +4.40   +2.28   +3.15   -0.29    +0.87
M1_CycleV2 Control2000  423  +150.63   +6.03   +4.60   +4.53   +3.34    +4.27
M1_CycleV3 Micro64      369    +7.74   +3.08   +1.57   +1.94   -1.55    -0.46
M1_CycleV3 Tier500      369   +45.74   +4.40   +2.28   +3.15   -0.29    +0.87
M1_CycleV3 Control2000  423  +150.63   +6.03   +4.60   +4.53   +3.34    +4.27
M4_Ref     Micro64      353    +6.86   +2.90   +1.21   +1.47   +0.26    +0.56
M4_Ref     Tier500      346   +40.23   +3.35   +2.10   +1.64   +0.48    +0.71
M4_Ref     Control2000  311  +113.21   +3.95   +3.24   +3.42   +0.97    +1.53
M4_CycleV1 Micro64      283    +5.48   +2.29   -0.07   +1.44   +1.36    +0.10
M4_CycleV1 Tier500      268   +32.63   +2.64   +0.62   +2.19   +1.86    +0.29
M4_CycleV1 Control2000  254  +101.92   +3.66   +0.85   +3.78   +1.90    -0.05
M4_CycleV2 Micro64      283    +5.48   +2.29   -0.07   +1.44   +1.36    +0.10
M4_CycleV2 Tier500      268   +32.63   +2.64   +0.62   +2.19   +1.86    +0.29
M4_CycleV2 Control2000  254  +101.92   +3.66   +0.85   +3.78   +1.90    -0.05
M4_CycleV3 Micro64      283    +5.48   +2.29   -0.07   +1.44   +1.36    +0.10
M4_CycleV3 Tier500      268   +32.63   +2.64   +0.62   +2.19   +1.86    +0.29
M4_CycleV3 Control2000  254  +101.92   +3.66   +0.85   +3.78   +1.90    -0.05

-- Table 2B: Marginal & 2x2 Regime Sign Inversion (TakeProfitSv, ALL vs Ex-EDEN/RIVER) --
M3_Ref     [ALL     ] n= 162 | sig<25(n=146) mk15=+2.62 mk60= +0.88(tr= +0.91) | sig>=25(n=  16) mk15=+6.04 mk60= -0.29(tr= -0.29) | Welch t15=-0.97 t60=+0.16
  Marginal |s|: |s|<0.60(n= 80) mk60= +0.79(tr= +0.60) | |s|>=0.60(n= 82) mk60= +0.74(tr= +0.07) | Welch t60=+0.02
    2x2 sig<25  x |s|<0.60 : n= 76 mk1=+1.72 mk5=+2.92 mk15=+3.16 mk60= +0.58 (trim5= +0.22, SE=1.87)
    2x2 sig<25  x |s|>=0.60: n= 70 mk1=+3.59 mk5=+2.57 mk15=+2.03 mk60= +1.21 (trim5= +1.29, SE=1.49)
    2x2 sig>=25 x |s|<0.60 : n=  4 mk1=+4.71 mk5=+6.79 mk15=+3.71 mk60= +4.90 (trim5= +4.90, SE=9.37)
    2x2 sig>=25 x |s|>=0.60: n= 12 mk1=+6.23 mk5=+8.71 mk15=+6.81 mk60= -2.02 (trim5= -2.02, SE=9.08)
M3_Ref     [Ex-ED/RV] n= 162 | sig<25(n=146) mk15=+2.62 mk60= +0.88(tr= +0.91) | sig>=25(n=  16) mk15=+6.04 mk60= -0.29(tr= -0.29) | Welch t15=-0.97 t60=+0.16
  Marginal |s|: |s|<0.60(n= 80) mk60= +0.79(tr= +0.60) | |s|>=0.60(n= 82) mk60= +0.74(tr= +0.07) | Welch t60=+0.02
    2x2 sig<25  x |s|<0.60 : n= 76 mk1=+1.72 mk5=+2.92 mk15=+3.16 mk60= +0.58 (trim5= +0.22, SE=1.87)
    2x2 sig<25  x |s|>=0.60: n= 70 mk1=+3.59 mk5=+2.57 mk15=+2.03 mk60= +1.21 (trim5= +1.29, SE=1.49)
    2x2 sig>=25 x |s|<0.60 : n=  4 mk1=+4.71 mk5=+6.79 mk15=+3.71 mk60= +4.90 (trim5= +4.90, SE=9.37)
    2x2 sig>=25 x |s|>=0.60: n= 12 mk1=+6.23 mk5=+8.71 mk15=+6.81 mk60= -2.02 (trim5= -2.02, SE=9.08)
M1_Ref     [ALL     ] n=1376 | sig<25(n=355) mk15=+3.51 mk60= +5.70(tr= +4.70) | sig>=25(n=1021) mk15=+1.03 mk60= +1.71(tr= +1.82) | Welch t15=+1.40 t60=+1.40
  Marginal |s|: |s|<0.60(n=964) mk60= +1.35(tr= +1.55) | |s|>=0.60(n=412) mk60= +5.98(tr= +4.96) | Welch t60=-1.19
    2x2 sig<25  x |s|<0.60 : n=205 mk1=+6.55 mk5=+5.26 mk15=+4.29 mk60= +9.15 (trim5= +7.40, SE=1.66)
    2x2 sig<25  x |s|>=0.60: n=150 mk1=+2.90 mk5=+2.23 mk15=+2.44 mk60= +0.99 (trim5= +0.51, SE=2.12)
    2x2 sig>=25 x |s|<0.60 : n=759 mk1=+4.41 mk5=+1.22 mk15=+1.24 mk60= -0.75 (trim5= -0.63, SE=2.99)
    2x2 sig>=25 x |s|>=0.60: n=262 mk1=+4.82 mk5=+1.53 mk15=+0.45 mk60= +8.84 (trim5= +8.68, SE=4.67)
M1_Ref     [Ex-ED/RV] n= 565 | sig<25(n=350) mk15=+3.23 mk60= +5.44(tr= +4.39) | sig>=25(n= 215) mk15=-1.33 mk60= -2.26(tr= -2.87) | Welch t15=+2.68 t60=+3.15
  Marginal |s|: |s|<0.60(n=341) mk60= +2.93(tr= +1.92) | |s|>=0.60(n=224) mk60= +1.85(tr= +1.28) | Welch t60=+0.45
    2x2 sig<25  x |s|<0.60 : n=203 mk1=+6.47 mk5=+5.11 mk15=+4.19 mk60= +9.08 (trim5= +7.31, SE=1.67)
    2x2 sig<25  x |s|>=0.60: n=147 mk1=+3.02 mk5=+2.26 mk15=+1.91 mk60= +0.41 (trim5= -0.15, SE=2.14)
    2x2 sig>=25 x |s|<0.60 : n=138 mk1=+3.04 mk5=+0.89 mk15=+0.45 mk60= -6.10 (trim5= -6.47, SE=2.27)
    2x2 sig>=25 x |s|>=0.60: n= 77 mk1=+3.99 mk5=+0.88 mk15=-4.52 mk60= +4.61 (trim5= +4.45, SE=3.90)
M1_CycleV1 [ALL     ] n=1161 | sig<25(n=383) mk15=+4.03 mk60= +5.67(tr= +4.65) | sig>=25(n= 778) mk15=+2.90 mk60= -1.84(tr= -0.19) | Welch t15=+0.56 t60=+2.31
  Marginal |s|: |s|<0.60(n=738) mk60= -3.30(tr= -0.55) | |s|>=0.60(n=423) mk60= +7.51(tr= +3.52) | Welch t60=-2.80
    2x2 sig<25  x |s|<0.60 : n=198 mk1=+7.77 mk5=+7.16 mk15=+6.78 mk60=+12.51 (trim5=+10.98, SE=1.83)
    2x2 sig<25  x |s|>=0.60: n=185 mk1=+2.95 mk5=+1.70 mk15=+1.08 mk60= -1.66 (trim5= -2.24, SE=1.84)
    2x2 sig>=25 x |s|<0.60 : n=540 mk1=+4.09 mk5=+2.24 mk15=+2.75 mk60= -9.10 (trim5= -5.96, SE=3.73)
    2x2 sig>=25 x |s|>=0.60: n=238 mk1=+4.26 mk5=+1.79 mk15=+3.24 mk60=+14.64 (trim5=+10.97, SE=4.47)
M1_CycleV1 [Ex-ED/RV] n= 633 | sig<25(n=383) mk15=+4.03 mk60= +5.67(tr= +4.65) | sig>=25(n= 250) mk15=-2.41 mk60= -3.54(tr= -4.30) | Welch t15=+3.80 t60=+4.07
  Marginal |s|: |s|<0.60(n=351) mk60= +5.03(tr= +4.08) | |s|>=0.60(n=282) mk60= -1.70(tr= -2.43) | Welch t60=+3.06
    2x2 sig<25  x |s|<0.60 : n=198 mk1=+7.77 mk5=+7.16 mk15=+6.78 mk60=+12.51 (trim5=+10.98, SE=1.83)
    2x2 sig<25  x |s|>=0.60: n=185 mk1=+2.95 mk5=+1.70 mk15=+1.08 mk60= -1.66 (trim5= -2.24, SE=1.84)
    2x2 sig>=25 x |s|<0.60 : n=153 mk1=+3.98 mk5=+1.91 mk15=+0.85 mk60= -4.64 (trim5= -5.23, SE=2.11)
    2x2 sig>=25 x |s|>=0.60: n= 97 mk1=+2.82 mk5=-0.86 mk15=-7.56 mk60= -1.79 (trim5= -2.50, SE=3.29)
M4_Ref     [ALL     ] n=1010 | sig<25(n=449) mk15=+4.14 mk60= +3.70(tr= +3.30) | sig>=25(n= 561) mk15=+0.52 mk60= -1.96(tr= -1.74) | Welch t15=+1.91 t60=+1.69
  Marginal |s|: |s|<0.60(n=642) mk60= +0.58(tr= +0.79) | |s|>=0.60(n=368) mk60= +0.50(tr= +0.48) | Welch t60=+0.02
    2x2 sig<25  x |s|<0.60 : n=229 mk1=+3.07 mk5=+4.51 mk15=+5.03 mk60= +7.45 (trim5= +6.87, SE=1.42)
    2x2 sig<25  x |s|>=0.60: n=220 mk1=+3.04 mk5=+3.24 mk15=+3.22 mk60= -0.20 (trim5= -0.48, SE=1.49)
    2x2 sig>=25 x |s|<0.60 : n=413 mk1=+4.52 mk5=+2.63 mk15=+1.02 mk60= -3.22 (trim5= -3.17, SE=3.96)
    2x2 sig>=25 x |s|>=0.60: n=148 mk1=+1.18 mk5=-4.54 mk15=-0.87 mk60= +1.55 (trim5= +2.61, SE=4.87)
M4_Ref     [Ex-ED/RV] n= 662 | sig<25(n=449) mk15=+4.14 mk60= +3.70(tr= +3.30) | sig>=25(n= 213) mk15=-2.53 mk60= -6.64(tr= -7.65) | Welch t15=+4.02 t60=+4.32
  Marginal |s|: |s|<0.60(n=358) mk60= -0.28(tr= -0.21) | |s|>=0.60(n=304) mk60= +1.14(tr= +0.32) | Welch t60=-0.70
    2x2 sig<25  x |s|<0.60 : n=229 mk1=+3.07 mk5=+4.51 mk15=+5.03 mk60= +7.45 (trim5= +6.87, SE=1.42)
    2x2 sig<25  x |s|>=0.60: n=220 mk1=+3.04 mk5=+3.24 mk15=+3.22 mk60= -0.20 (trim5= -0.48, SE=1.49)
    2x2 sig>=25 x |s|<0.60 : n=129 mk1=+2.85 mk5=-1.05 mk15=-1.65 mk60=-13.99 (trim5=-14.38, SE=2.39)
    2x2 sig>=25 x |s|>=0.60: n= 84 mk1=+0.47 mk5=-0.87 mk15=-3.88 mk60= +4.66 (trim5= +2.47, SE=3.73)
M4_CycleV1 [ALL     ] n= 805 | sig<25(n=436) mk15=+4.21 mk60= +3.57(tr= +3.19) | sig>=25(n= 369) mk15=+0.32 mk60= -0.51(tr= -2.33) | Welch t15=+1.69 t60=+1.03
  Marginal |s|: |s|<0.60(n=491) mk60= -0.91(tr= -0.97) | |s|>=0.60(n=314) mk60= +5.78(tr= +1.12) | Welch t60=-1.85
    2x2 sig<25  x |s|<0.60 : n=232 mk1=+3.31 mk5=+4.87 mk15=+5.42 mk60= +7.41 (trim5= +6.89, SE=1.39)
    2x2 sig<25  x |s|>=0.60: n=204 mk1=+3.10 mk5=+3.14 mk15=+2.83 mk60= -0.80 (trim5= -1.08, SE=1.55)
    2x2 sig>=25 x |s|<0.60 : n=259 mk1=+3.26 mk5=-3.43 mk15=+0.95 mk60= -8.36 (trim5= -8.15, SE=4.57)
    2x2 sig>=25 x |s|>=0.60: n=110 mk1=+0.35 mk5=-4.73 mk15=-1.16 mk60=+17.99 (trim5=+10.78, SE=6.74)
M4_CycleV1 [Ex-ED/RV] n= 638 | sig<25(n=433) mk15=+4.09 mk60= +3.46(tr= +3.07) | sig>=25(n= 205) mk15=-2.30 mk60= -6.11(tr= -7.15) | Welch t15=+3.74 t60=+3.91
  Marginal |s|: |s|<0.60(n=357) mk60= +0.11(tr= +0.20) | |s|>=0.60(n=281) mk60= +0.74(tr= -0.18) | Welch t60=-0.30
    2x2 sig<25  x |s|<0.60 : n=229 mk1=+3.14 mk5=+4.60 mk15=+5.21 mk60= +7.25 (trim5= +6.70, SE=1.40)
    2x2 sig<25  x |s|>=0.60: n=204 mk1=+3.10 mk5=+3.14 mk15=+2.83 mk60= -0.80 (trim5= -1.08, SE=1.55)
    2x2 sig>=25 x |s|<0.60 : n=128 mk1=+2.91 mk5=-0.62 mk15=-1.14 mk60=-12.67 (trim5=-12.92, SE=2.39)
    2x2 sig>=25 x |s|>=0.60: n= 77 mk1=-0.18 mk5=-1.53 mk15=-4.21 mk60= +4.81 (trim5= +2.50, SE=4.05)

-- Table 2C: UTC Session Breakdown (TakeProfitSv, Ex-EDEN/RIVER) --
Arm        Session        n<25  mk15<25  mk60<25  tr5<25 | n>=25 mk15>=25 mk60>=25 tr5>=25
M3_Ref     Asia(00-08)       9    +5.65    +3.93   +3.93 |     3   +30.75   +46.97  +46.97
M3_Ref     London(08-16)    71    +2.81    -0.25   -0.78 |    12    +0.64   -10.86  -10.86
M3_Ref     NY(16-24)        66    +2.00    +1.68   +2.31 |     1    -3.28   -15.21  -15.21
M1_Ref     Asia(00-08)      93    +1.24    +1.88   +1.18 |    55    -4.86    -2.29   -1.86
M1_Ref     London(08-16)   196    +4.15    +8.54   +6.96 |   132    -0.93    -1.68   -2.63
M1_Ref     NY(16-24)        61    +3.35    +0.90   +0.67 |    28    +3.74    -4.98   -5.48
M1_CycleV1 Asia(00-08)      93    +1.24    +1.88   +1.18 |    55    -4.86    -2.29   -1.86
M1_CycleV1 London(08-16)   200    +3.77    +7.99   +6.35 |   126    -3.21    -3.13   -4.56
M1_CycleV1 NY(16-24)        90    +7.49    +4.42   +3.98 |    69    +1.00    -5.28   -5.98
M4_Ref     Asia(00-08)      75    +5.23    +3.11   +2.47 |    52    -6.14    -4.49   -4.22
M4_Ref     London(08-16)   232    +3.73    +4.97   +4.57 |    90    -5.09    -6.25   -8.21
M4_Ref     NY(16-24)       142    +4.25    +1.94   +2.04 |    71    +3.36    -8.70   -9.61
M4_CycleV1 Asia(00-08)      75    +5.23    +3.11   +2.47 |    52    -6.14    -4.49   -4.22
M4_CycleV1 London(08-16)   216    +3.59    +4.58   +4.21 |    84    -4.87    -5.73   -7.79
M4_CycleV1 NY(16-24)       142    +4.25    +1.94   +2.04 |    69    +3.74    -7.78   -8.64

-- Table 2D: Per-Symbol Markout Breakdown (Ref Arms: M1_Ref / M4_Ref / M3_Ref, TakeProfitSv) --
  [M1_Ref] (12 active symbols): Symbol       n_TP n_All  NetAll$ n<25  mk60<25 n>=25 mk60>=25 All_mk60  tr5_60
    1000PEPEUSDT   11    11    +1.32   10   +10.73     1   -40.44    +6.08   +6.08
    ALGOUSDT      150   150   +15.53   75    +0.36    75    +3.04    +1.70   +1.60
    DOGEUSDT        6     6    +0.92    6    +0.01     0      N/A    +0.01   +0.01
    EDENUSDT      426   443   -58.71    5   +24.30   421    -7.02    -6.65   -4.39
    ENAUSDT        72    75   +12.40   64    +1.23     8   -21.61    -1.31   -0.66
    FILUSDT        30    30    +3.58   30    +2.96     0      N/A    +2.96   +2.81
    IOTXUSDT       77    77   +10.21   45   +12.75    32    -0.14    +7.39   +5.22
    NMRUSDT        98   100   +15.54   50   +12.16    48    +7.33    +9.80   +9.77
    RIVERUSDT     385   392    -0.16    0      N/A   385   +13.47   +13.47  +12.54
    STRKUSDT      109   110   +20.77   65    +5.41    44   -17.35    -3.78   -4.37
    UNIUSDT         9     9    +2.68    5   +13.49     4   -10.72    +2.73   +2.73
    ZETAUSDT        3     3    +0.27    0      N/A     3   -14.11   -14.11  -14.11
  [M4_Ref] (17 active symbols): Symbol       n_TP n_All  NetAll$ n<25  mk60<25 n>=25 mk60>=25 All_mk60  tr5_60
    1000PEPEUSDT   20    20    +4.64   18    +5.85     2   -40.44    +1.22   +0.73
    AAVEUSDT       42    42    +5.99   42    +5.00     0      N/A    +5.00   +4.34
    ALGOUSDT      290   294   +35.19  157    +6.11   133    -1.50    +2.62   +2.36
    AVAXUSDT        6     6    +1.30    6   +10.31     0      N/A   +10.31  +10.31
    DOGEUSDT        6     6    +1.58    6    -1.69     0      N/A    -1.69   -1.69
    DOTUSDT        33    33    +5.96   33    +5.23     0      N/A    +5.23   +5.81
    EDENUSDT      348   362  -132.59    0      N/A   348    +0.90    +0.90   +1.85
    ENAUSDT        72    73   +13.50   66    -0.27     6   -26.01    -2.41   -1.98
    LINKUSDT       12    12    +1.51   12    -8.42     0      N/A    -8.42   -8.42
    NEARUSDT       10    10    +3.66    9    -4.18     1   -15.21    -5.29   -5.29
    PENDLEUSDT      9     9    +2.81    6    +2.01     3    -1.63    +0.80   +0.80
    SOLUSDT        13    13    +1.59   13    +1.05     0      N/A    +1.05   +1.05
    STRKUSDT      124   125   +29.66   62    +5.72    62   -16.64    -5.46   -6.18
    SUIUSDT         7     7    +1.24    7    -4.08     0      N/A    -4.08   -4.08
    UNIUSDT         6     6    +1.59    6    +9.99     0      N/A    +9.99   +9.99
    XLMUSDT         9     9    +3.54    3   -12.31     6   +12.47    +4.21   +4.21
    XRPUSDT         3     3    +0.54    3   -18.95     0      N/A   -18.95  -18.95
  [M3_Ref] (12 active symbols): Symbol       n_TP n_All  NetAll$ n<25  mk60<25 n>=25 mk60>=25 All_mk60  tr5_60
    ADAUSDT         6     6    +1.54    6    -2.69     0      N/A    -2.69   -2.69
    AVAXUSDT        6     6    +1.30    6   +10.31     0      N/A   +10.31  +10.31
    DOGEUSDT       11    11    +3.07   11    -1.51     0      N/A    -1.51   -1.51
    DOTUSDT        48    48    +8.54   45    +3.10     3   -27.95    +1.16   +1.69
    LINKUSDT       14    15    +2.21   14    +7.68     0      N/A    +7.68   +7.68
    NEARUSDT       13    13    +4.36   12    -4.66     1   -15.21    -5.47   -5.47
    PENDLEUSDT     18    18    +3.49   15    -1.38     3    -1.63    -1.43   -1.43
    SOLUSDT        16    16    +2.15   16    -3.00     0      N/A    -3.00   -3.00
    SUIUSDT         6     6    +1.39    6    -0.50     0      N/A    -0.50   -0.50
    UNIUSDT         9     9    +2.61    6    +9.99     3   -25.48    -1.83   -1.83
    XLMUSDT         9     9    +3.88    3   -12.31     6   +29.28   +15.42  +15.42
    XRPUSDT         6     6    +1.09    6    -7.19     0      N/A    -7.19   -7.19

====================================================================================================
[SECTION 3] BELL_MAKER_TP EVALUATION & HIGH-SIGMA REBOUND FALSIFICATION
====================================================================================================
-- Table 3A: Analytical Response Surface (g_cur vs g_bell vs diagnostic g_bell_capped, f_acc=0) --
sig60 sp_byb phi_sp  g_cur | gamma(|s|=.50) g_bell(.50) g_cap(.50) | gamma(|s|=.70) g_bell(.70) g_cap(.70)
   12    1.0  1.000  10.00 |          0.950       13.00      13.00 |          0.600       13.00      13.00
   12    3.0  0.870  10.00 |          0.950       13.00      13.00 |          0.600       13.00      13.00
   12    6.0  0.625  10.00 |          0.950       13.00      13.00 |          0.600       13.00      13.00
   16    1.0  1.000  10.00 |          0.950       15.20      15.20 |          0.600       13.00      13.00
   16    3.0  0.870  10.00 |          0.950       13.22      13.22 |          0.600       13.00      13.00
   16    6.0  0.625  10.00 |          0.950       13.00      13.00 |          0.600       13.00      13.00
   20    1.0  1.000  12.00 |          0.950       19.00      19.00 |          0.600       13.00      13.00
   20    3.0  0.870  12.00 |          0.950       16.52      16.52 |          0.600       13.00      13.00
   20    6.0  0.625  12.00 |          0.950       13.00      13.00 |          0.600       13.00      13.00
   24    1.0  1.000  14.40 |          0.812       19.49      19.49 |          0.600       14.40      14.40
   24    3.0  0.870  14.40 |          0.812       16.95      16.95 |          0.600       13.00      13.00
   24    6.0  0.625  14.40 |          0.812       13.00      13.00 |          0.600       13.00      13.00
   28    1.0  1.000  16.00 |          0.600       16.80      16.00 |          0.600       16.80      16.00
   28    3.0  0.870  16.00 |          0.600       14.61      13.91 |          0.600       14.61      13.91
   28    6.0  0.625  16.00 |          0.600       13.00      13.00 |          0.600       13.00      13.00
   35    1.0  1.000  16.00 |          0.600       21.00      16.00 |          0.600       21.00      16.00
   35    3.0  0.870  16.00 |          0.600       18.26      13.91 |          0.600       18.26      13.91
   35    6.0  0.625  16.00 |          0.600       13.12      13.00 |          0.600       13.12      13.00
   50    1.0  1.000  16.00 |          0.600       22.00      16.00 |          0.600       22.00      16.00
   50    3.0  0.870  16.00 |          0.600       22.00      13.91 |          0.600       22.00      13.91
   50    6.0  0.625  16.00 |          0.600       18.75      13.00 |          0.600       18.75      13.00
   80    1.0  1.000  16.00 |          0.600       22.00      16.00 |          0.600       22.00      16.00
   80    3.0  0.870  16.00 |          0.600       22.00      13.91 |          0.600       22.00      13.91
   80    6.0  0.625  16.00 |          0.600       22.00      13.00 |          0.600       22.00      13.00

-- Table 3B: Empirical BELL_MAKER_TP Quadrant Comparison & 4-Pt Discrete LB Touch Rate --
  NOTE: Hit_4pt_LB = 1 iff max(mk1s, mk5s, mk15s, mk60s) >= (tp_cand - tp_cur). Lower bound only (path peak between 1/5/15/60s unobserved without post_close_update).
  [M3_Ref | Ex-ED/RV] n_TP=162, funded_cost_trades=10
    sig<25  & |s|<0.60 : n=  76 cur=10.62 bell=14.79(+4.18) cap=14.79(+4.18) | mk15=+3.16 mk60= +0.58(tr5= +0.22) | LB_hit_bell=71.1% LB_hit_cap=71.1% neg60=44.7%
    sig<25  & |s|>=0.60: n=  70 cur=10.88 bell=13.06(+2.17) cap=13.06(+2.17) | mk15=+2.03 mk60= +1.21(tr5= +1.29) | LB_hit_bell=82.9% LB_hit_cap=82.9% neg60=42.9%
    sig>=25 & |s|<0.60 : n=   4 cur=15.86 bell=13.03(-2.83) cap=13.00(-2.86) | mk15=+3.71 mk60= +4.90(tr5= +4.90) | LB_hit_bell=100.0% LB_hit_cap=100.0% neg60=50.0%
    sig>=25 & |s|>=0.60: n=  12 cur=15.93 bell=15.99(+0.06) cap=14.13(-1.80) | mk15=+6.81 mk60= -2.02(tr5= -2.02) | LB_hit_bell=100.0% LB_hit_cap=100.0% neg60=75.0%
    OVERALL            : n= 162 cur=11.26 bell=14.09(+2.83) cap=13.95(+2.69) | mk15=+2.96 mk60= +0.76(tr5= +0.36) | LB_hit_bell=79.0% LB_hit_cap=79.0% neg60=46.3%
  [M3_Ref | ALL] n_TP=162, funded_cost_trades=10
    sig<25  & |s|<0.60 : n=  76 cur=10.62 bell=14.79(+4.18) cap=14.79(+4.18) | mk15=+3.16 mk60= +0.58(tr5= +0.22) | LB_hit_bell=71.1% LB_hit_cap=71.1% neg60=44.7%
    sig<25  & |s|>=0.60: n=  70 cur=10.88 bell=13.06(+2.17) cap=13.06(+2.17) | mk15=+2.03 mk60= +1.21(tr5= +1.29) | LB_hit_bell=82.9% LB_hit_cap=82.9% neg60=42.9%
    sig>=25 & |s|<0.60 : n=   4 cur=15.86 bell=13.03(-2.83) cap=13.00(-2.86) | mk15=+3.71 mk60= +4.90(tr5= +4.90) | LB_hit_bell=100.0% LB_hit_cap=100.0% neg60=50.0%
    sig>=25 & |s|>=0.60: n=  12 cur=15.93 bell=15.99(+0.06) cap=14.13(-1.80) | mk15=+6.81 mk60= -2.02(tr5= -2.02) | LB_hit_bell=100.0% LB_hit_cap=100.0% neg60=75.0%
    OVERALL            : n= 162 cur=11.26 bell=14.09(+2.83) cap=13.95(+2.69) | mk15=+2.96 mk60= +0.76(tr5= +0.36) | LB_hit_bell=79.0% LB_hit_cap=79.0% neg60=46.3%
  [M1_Ref | Ex-ED/RV] n_TP=565, funded_cost_trades=24
    sig<25  & |s|<0.60 : n= 203 cur=11.33 bell=15.43(+4.10) cap=15.43(+4.10) | mk15=+4.19 mk60= +9.08(tr5= +7.31) | LB_hit_bell=76.4% LB_hit_cap=76.4% neg60=35.5%
    sig<25  & |s|>=0.60: n= 147 cur=11.94 bell=13.65(+1.71) cap=13.65(+1.71) | mk15=+1.91 mk60= +0.41(tr5= -0.15) | LB_hit_bell=68.7% LB_hit_cap=68.7% neg60=56.5%
    sig>=25 & |s|<0.60 : n= 138 cur=15.91 bell=18.84(+2.93) cap=15.08(-0.83) | mk15=+0.45 mk60= -6.10(tr5= -6.47) | LB_hit_bell=71.7% LB_hit_cap=85.5% neg60=56.5%
    sig>=25 & |s|>=0.60: n=  77 cur=15.93 bell=18.03(+2.10) cap=14.75(-1.18) | mk15=-4.52 mk60= +4.61(tr5= +4.45) | LB_hit_bell=76.6% LB_hit_cap=90.9% neg60=54.5%
    OVERALL            : n= 565 cur=13.23 bell=16.16(+2.92) cap=14.79(+1.55) | mk15=+1.50 mk60= +2.51(tr5= +1.67) | LB_hit_bell=73.3% LB_hit_cap=78.6% neg60=48.7%
  [M1_Ref | ALL] n_TP=1376, funded_cost_trades=27
    sig<25  & |s|<0.60 : n= 205 cur=11.34 bell=15.44(+4.11) cap=15.44(+4.11) | mk15=+4.29 mk60= +9.15(tr5= +7.40) | LB_hit_bell=76.6% LB_hit_cap=76.6% neg60=35.6%
    sig<25  & |s|>=0.60: n= 150 cur=11.97 bell=13.64(+1.67) cap=13.64(+1.67) | mk15=+2.44 mk60= +0.99(tr5= +0.51) | LB_hit_bell=69.3% LB_hit_cap=69.3% neg60=55.3%
    sig>=25 & |s|<0.60 : n= 759 cur=15.98 bell=21.05(+5.06) cap=14.02(-1.96) | mk15=+1.24 mk60= -0.75(tr5= -0.63) | LB_hit_bell=75.0% LB_hit_cap=87.5% neg60=51.1%
    sig>=25 & |s|>=0.60: n= 262 cur=15.98 bell=19.20(+3.22) cap=13.98(-2.00) | mk15=+0.45 mk60= +8.84(tr5= +8.68) | LB_hit_bell=79.0% LB_hit_cap=93.5% neg60=48.1%
    OVERALL            : n=1376 cur=14.85 bell=19.05(+4.20) cap=14.18(-0.67) | mk15=+1.67 mk60= +2.74(tr5= +2.72) | LB_hit_bell=75.4% LB_hit_cap=85.0% neg60=48.7%
  [M1_CycleV1 | Ex-ED/RV] n_TP=633, funded_cost_trades=27
    sig<25  & |s|<0.60 : n= 198 cur=11.60 bell=15.65(+4.05) cap=15.65(+4.05) | mk15=+6.78 mk60=+12.51(tr5=+10.98) | LB_hit_bell=82.3% LB_hit_cap=82.3% neg60=28.8%
    sig<25  & |s|>=0.60: n= 185 cur=11.92 bell=13.57(+1.65) cap=13.57(+1.65) | mk15=+1.08 mk60= -1.66(tr5= -2.24) | LB_hit_bell=71.9% LB_hit_cap=71.9% neg60=57.3%
    sig>=25 & |s|<0.60 : n= 153 cur=15.90 bell=18.87(+2.97) cap=15.14(-0.76) | mk15=+0.85 mk60= -4.64(tr5= -5.23) | LB_hit_bell=71.9% LB_hit_cap=84.3% neg60=54.9%
    sig>=25 & |s|>=0.60: n=  97 cur=15.90 bell=17.59(+1.69) cap=14.88(-1.01) | mk15=-7.56 mk60= -1.79(tr5= -2.50) | LB_hit_bell=71.1% LB_hit_cap=85.6% neg60=61.9%
    OVERALL            : n= 633 cur=13.39 bell=16.12(+2.72) cap=14.80(+1.41) | mk15=+1.48 mk60= +2.03(tr5= +1.21) | LB_hit_bell=75.0% LB_hit_cap=80.3% neg60=48.5%
  [M1_CycleV1 | ALL] n_TP=1161, funded_cost_trades=31
    sig<25  & |s|<0.60 : n= 198 cur=11.60 bell=15.65(+4.05) cap=15.65(+4.05) | mk15=+6.78 mk60=+12.51(tr5=+10.98) | LB_hit_bell=82.3% LB_hit_cap=82.3% neg60=28.8%
    sig<25  & |s|>=0.60: n= 185 cur=11.92 bell=13.57(+1.65) cap=13.57(+1.65) | mk15=+1.08 mk60= -1.66(tr5= -2.24) | LB_hit_bell=71.9% LB_hit_cap=71.9% neg60=57.3%
    sig>=25 & |s|<0.60 : n= 540 cur=15.97 bell=20.82(+4.85) cap=14.11(-1.86) | mk15=+2.75 mk60= -9.10(tr5= -5.96) | LB_hit_bell=72.6% LB_hit_cap=85.9% neg60=54.4%
    sig>=25 & |s|>=0.60: n= 238 cur=15.96 bell=18.70(+2.74) cap=14.03(-1.93) | mk15=+3.24 mk60=+14.64(tr5=+10.97) | LB_hit_bell=80.7% LB_hit_cap=93.3% neg60=47.9%
    OVERALL            : n=1161 cur=14.58 bell=18.35(+3.77) cap=14.27(-0.31) | mk15=+3.27 mk60= +0.64(tr5= +1.67) | LB_hit_bell=75.8% LB_hit_cap=84.6% neg60=49.2%
  [M4_Ref | Ex-ED/RV] n_TP=662, funded_cost_trades=18
    sig<25  & |s|<0.60 : n= 229 cur=11.39 bell=16.10(+4.71) cap=16.10(+4.71) | mk15=+5.03 mk60= +7.45(tr5= +6.87) | LB_hit_bell=75.1% LB_hit_cap=75.1% neg60=36.7%
    sig<25  & |s|>=0.60: n= 220 cur=11.64 bell=13.45(+1.81) cap=13.45(+1.81) | mk15=+3.22 mk60= -0.20(tr5= -0.48) | LB_hit_bell=76.8% LB_hit_cap=76.8% neg60=52.3%
    sig>=25 & |s|<0.60 : n= 129 cur=15.89 bell=19.33(+3.44) cap=15.71(-0.18) | mk15=-1.65 mk60=-13.99(tr5=-14.38) | LB_hit_bell=65.9% LB_hit_cap=79.1% neg60=69.0%
    sig>=25 & |s|>=0.60: n=  84 cur=15.90 bell=17.71(+1.81) cap=15.02(-0.88) | mk15=-3.88 mk60= +4.66(tr5= +2.47) | LB_hit_bell=73.8% LB_hit_cap=88.1% neg60=57.1%
    OVERALL            : n= 662 cur=12.92 bell=16.05(+3.13) cap=15.01(+2.09) | mk15=+2.00 mk60= +0.37(tr5= +0.04) | LB_hit_bell=73.7% LB_hit_cap=78.1% neg60=50.8%
  [M4_Ref | ALL] n_TP=1010, funded_cost_trades=20
    sig<25  & |s|<0.60 : n= 229 cur=11.39 bell=16.10(+4.71) cap=16.10(+4.71) | mk15=+5.03 mk60= +7.45(tr5= +6.87) | LB_hit_bell=75.1% LB_hit_cap=75.1% neg60=36.7%
    sig<25  & |s|>=0.60: n= 220 cur=11.64 bell=13.45(+1.81) cap=13.45(+1.81) | mk15=+3.22 mk60= -0.20(tr5= -0.48) | LB_hit_bell=76.8% LB_hit_cap=76.8% neg60=52.3%
    sig>=25 & |s|<0.60 : n= 413 cur=15.97 bell=21.09(+5.12) cap=14.50(-1.47) | mk15=+1.02 mk60= -3.22(tr5= -3.17) | LB_hit_bell=76.5% LB_hit_cap=87.4% neg60=54.0%
    sig>=25 & |s|>=0.60: n= 148 cur=15.94 bell=19.45(+3.51) cap=14.43(-1.51) | mk15=-0.87 mk60= +1.55(tr5= +2.61) | LB_hit_bell=77.0% LB_hit_cap=93.2% neg60=54.1%
    OVERALL            : n=1010 cur=13.98 bell=18.05(+4.07) cap=14.62(+0.64) | mk15=+2.13 mk60= +0.55(tr5= +0.91) | LB_hit_bell=76.3% LB_hit_cap=83.2% neg60=49.7%
  [M4_CycleV1 | Ex-ED/RV] n_TP=638, funded_cost_trades=18
    sig<25  & |s|<0.60 : n= 229 cur=11.38 bell=16.09(+4.71) cap=16.09(+4.71) | mk15=+5.21 mk60= +7.25(tr5= +6.70) | LB_hit_bell=75.1% LB_hit_cap=75.1% neg60=37.1%
    sig<25  & |s|>=0.60: n= 204 cur=11.67 bell=13.45(+1.78) cap=13.45(+1.78) | mk15=+2.83 mk60= -0.80(tr5= -1.08) | LB_hit_bell=75.5% LB_hit_cap=75.5% neg60=53.9%
    sig>=25 & |s|<0.60 : n= 128 cur=15.89 bell=19.28(+3.39) cap=15.67(-0.22) | mk15=-1.14 mk60=-12.67(tr5=-12.92) | LB_hit_bell=66.4% LB_hit_cap=79.7% neg60=67.2%
    sig>=25 & |s|>=0.60: n=  77 cur=15.91 bell=18.02(+2.11) cap=15.17(-0.74) | mk15=-4.21 mk60= +4.81(tr5= +2.50) | LB_hit_bell=71.4% LB_hit_cap=87.0% neg60=55.8%
    OVERALL            : n= 638 cur=12.92 bell=16.12(+3.19) cap=15.05(+2.12) | mk15=+2.04 mk60= +0.39(tr5= +0.04) | LB_hit_bell=73.0% LB_hit_cap=77.6% neg60=50.8%
  [M4_CycleV1 | ALL] n_TP=805, funded_cost_trades=18
    sig<25  & |s|<0.60 : n= 232 cur=11.40 bell=16.11(+4.72) cap=16.11(+4.72) | mk15=+5.42 mk60= +7.41(tr5= +6.89) | LB_hit_bell=75.4% LB_hit_cap=75.4% neg60=37.1%
    sig<25  & |s|>=0.60: n= 204 cur=11.67 bell=13.45(+1.78) cap=13.45(+1.78) | mk15=+2.83 mk60= -0.80(tr5= -1.08) | LB_hit_bell=75.5% LB_hit_cap=75.5% neg60=53.9%
    sig>=25 & |s|<0.60 : n= 259 cur=15.94 bell=20.53(+4.59) cap=14.85(-1.09) | mk15=+0.95 mk60= -8.36(tr5= -8.15) | LB_hit_bell=71.0% LB_hit_cap=83.8% neg60=62.2%
    sig>=25 & |s|>=0.60: n= 110 cur=15.94 bell=19.07(+3.13) cap=14.63(-1.31) | mk15=-1.16 mk60=+17.99(tr5=+10.78) | LB_hit_bell=78.2% LB_hit_cap=90.0% neg60=50.0%
    OVERALL            : n= 805 cur=13.55 bell=17.26(+3.72) cap=14.83(+1.28) | mk15=+2.43 mk60= +1.70(tr5= +0.09) | LB_hit_bell=74.4% LB_hit_cap=80.1% neg60=51.2%

====================================================================================================
[SECTION 4] M3_Ref IN-PLACE AUDIT (STANDARD_12, 3 TIERS)
====================================================================================================
M3_Ref closed=163, open_zombies=3 (symbols=Counter({'ADAUSDT': 3}))
  [Micro64    ] n= 54 net=$ +0.89 $/shot=$0.0165 open_zomb=1 open_upnl=$-0.18
    sig60: mean=17.68 med=16.69 p90=23.37 p95=26.36 | tp_cur: mean=11.24 med=10.08
    gross: mean=12.54 (tick_lift=+1.31) | net_bps: mean= 8.50 trim5= 8.39 med= 7.38
    mfe  : mean=13.61 med=12.49 | mae: mean=34.92 trim5=24.75 med= 7.24 p90= 60.16 p95=179.84
    hold : mean=1417.94s trim5=787.35s med= 95.57s p90=2148.38s p95= 5366.18s | fill_ratio: mean=0.943 (<0.99:5/54)
    mk   : 1s=+2.40(tr=+2.33) 5s=+2.58(tr=+2.39) 15s=+2.88(tr=+2.62) 60s=+0.94(tr=+0.32, med=+0.88)
  [Tier500    ] n= 54 net=$ +6.81 $/shot=$0.1262 open_zomb=1 open_upnl=$-1.42
    sig60: mean=17.60 med=16.35 p90=23.37 p95=26.36 | tp_cur: mean=11.21 med=10.00
    gross: mean=13.09 (tick_lift=+1.88) | net_bps: mean= 9.05 trim5= 8.87 med= 8.18
    mfe  : mean=14.39 med=13.63 | mae: mean=38.67 trim5=28.80 med= 7.92 p90=108.78 p95=191.19
    hold : mean=1607.88s trim5=991.89s med= 96.34s p90=4954.37s p95=10371.95s | fill_ratio: mean=0.832 (<0.99:11/54)
    mk   : 1s=+2.60(tr=+2.56) 5s=+3.32(tr=+3.22) 15s=+2.98(tr=+2.84) 60s=+0.86(tr=+0.35, med=+2.10)
  [Control2000] n= 55 net=$+27.92 $/shot=$0.5076 open_zomb=1 open_upnl=$-5.67
    sig60: mean=17.79 med=16.43 p90=24.74 p95=28.34 | tp_cur: mean=11.30 med=10.00
    gross: mean=13.72 (tick_lift=+2.42) | net_bps: mean= 9.68 trim5= 9.81 med= 9.70
    mfe  : mean=15.96 med=14.88 | mae: mean=40.65 trim5=31.12 med= 9.90 p90=108.78 p95=191.19
    hold : mean=1651.67s trim5=1051.19s med=134.20s p90=4667.50s p95=11739.67s | fill_ratio: mean=0.744 (<0.99:20/55)
    mk   : 1s=+3.76(tr=+3.65) 5s=+3.87(tr=+3.68) 15s=+2.87(tr=+2.68) 60s=+0.34(tr=+0.15, med=+0.91)
  [ALL        ] n=163 net=$+35.62 $/shot=$0.2186 open_zomb=3 open_upnl=$-7.27
    sig60: mean=17.69 med=16.43 p90=24.74 p95=28.34 | tp_cur: mean=11.25 med=10.00
    gross: mean=13.12 (tick_lift=+1.88) | net_bps: mean= 9.08 trim5= 8.95 med= 8.42
    mfe  : mean=14.66 med=13.71 | mae: mean=38.10 trim5=26.12 med= 8.34 p90=108.78 p95=191.19
    hold : mean=1559.73s trim5=800.12s med=107.82s p90=4954.37s p95=11739.67s | fill_ratio: mean=0.839 (<0.99:36/163)
    mk   : 1s=+2.92(tr=+2.84) 5s=+3.26(tr=+3.05) 15s=+2.91(tr=+2.62) 60s=+0.71(tr=+0.30, med=+0.91)

-- Table 4A: M3_Ref TakeProfitSv Incremental TP Ladder Sensitivity (n=162) --
TP_Rule            MeanTP  Hit_5s Hit_15s Hit_60s Hit_4ptLB Miss_Neg60 Miss_Mean60 Hit_Gain_bps
TP_cur +1bp         12.26   63.6%   55.6%   49.4%     83.3%      14.8%      -17.08        +0.83
TP_cur +2bp         13.26   59.9%   53.7%   48.8%     83.3%      14.8%      -17.08        +1.67
TP_cur +3bp         14.26   51.2%   49.4%   45.7%     78.4%      18.5%      -14.00        +2.35
TP_cur +4bp         15.26   42.0%   44.4%   42.0%     74.1%      21.6%      -12.00        +2.96
TP_cur +5bp         16.26   31.5%   34.6%   33.3%     60.5%      27.2%       -8.92        +3.02
TP_cur +6bp         17.26   28.4%   30.9%   32.7%     56.8%      28.4%       -8.15        +3.41
BELL_MAKER_TP       14.09   50.6%   48.1%   46.9%     79.0%      16.7%      -14.11        +2.16
BELL_CAPPED_DIAG    13.95   50.6%   48.1%   46.9%     79.0%      16.7%      -14.11        +2.05

====================================================================================================
[SECTION 5] ANTI-LIQUIDATION AUTOPSY & PARETO FRONTIER (REALIZED + OPEN-ZOMBIE MTM)
====================================================================================================
Microstructure noise ratio (sigma_1h_rv1s / sigma_1h_1m_bar, n=3945): med=1.09x mean=1.30x p90=2.09x

-- Table 5A: Minute-by-Minute Autopsy Milestones (RIVERUSDT Short & EDENUSDT Long) --
  RIVERUSDT Short | M1_CycleV1 Liq @ 14:40:35 (entry 13:34:10, M1_Ref PruneEmerg 14:22:11)
    Entry micro: entry_px=0.83680 sig60=151.7 sp_byb=5.98 score=-0.540 mae=1946.1bps
     Offset       UTC  sig60 sp_byb sig1h_rv Z_rv1s ER_30m rng60bp  Z_bar       px_e8
       -60m  12:33:35   42.4   7.87    369.8   1.07    N/A   228.1   2.23     0.76240
       -30m  13:03:35   39.1   7.56    376.7   1.05   0.71   433.2   2.07     0.79261
       -15m  13:18:35   41.9   6.18    399.2   0.99   0.54   676.6   1.54     0.80660
        -5m  13:28:35   81.9   9.49    431.5   0.92   0.61   972.2   1.16     0.83356
        -1m  13:32:35   86.5   7.16    453.4   0.88   0.71  1111.0   1.12     0.84410
        +0m  13:33:35   85.2   3.56    459.4   0.86   0.71  1111.0   1.12     0.84410
       +15m  13:48:36  108.2   7.81    616.8   0.64   0.63   838.5   1.18     0.83680
       +30m  14:03:36   78.6   5.74    784.8   0.51    N/A   665.9   1.27     0.83680
       +48m  14:21:36   93.0   5.48    832.1   0.48    N/A   470.1   1.53     0.83680
       +66m  14:39:36   89.7   7.06    864.8   0.46    N/A     N/A    N/A     0.91650
  EDENUSDT Long  | M4_CycleV1 Liq @ 21:00:12 (entry 11:09:20)
    Entry micro: entry_px=0.10723 sig60=85.5 sp_byb=2.80 score=+0.633 mae=1945.8bps
     Offset       UTC  sig60 sp_byb sig1h_rv Z_rv1s ER_30m rng60bp  Z_bar       px_e8
       -60m  10:08:35   91.6   3.53    788.8   0.50   0.34  1355.3   0.41     0.11229
       -30m  10:38:35   52.3   2.53    642.2   0.62   0.60  1635.2   0.45     0.11890
       -15m  10:53:35   64.4   0.91    647.0   0.61   0.51  1625.6   0.43     0.11051
        -5m  11:03:35  110.7   1.88    648.1   0.61   0.82  1191.5   0.61     0.10659
        -1m  11:07:35   96.5   0.94    632.3   0.63   0.78  1191.5   0.64     0.10693
        +0m  11:08:35  119.7   6.53    637.0   0.62   0.69  1191.5   0.63     0.10795
       +60m  12:08:35   82.9   3.08    674.4   0.59   0.29   971.6   0.64     0.09839
      +180m  14:08:36   93.3   7.57    818.9   0.48   0.35  1619.8   0.37     0.09338
      +360m  17:08:36   58.6   6.53    556.6   0.71   0.09   767.3   0.51     0.09247
      +540m  20:08:36   26.5   3.36    248.9   1.59    N/A     N/A    N/A     0.09012
      +590m  20:58:36   34.4   1.15    260.0   1.53    N/A   349.1   0.96     0.08708

Causal ER_30m / range_60m coverage across 4 HiVol/18P arms: 2894/4432 (65.3%)

-- Table 5B: Counterfactual Entry-Gate Pareto Frontier (3 Tiers Summed per Arm) --
  NOTE: Open zombies blocked via causal regime_1m match at entry_ts_ns; EqMTM_d$ = Realized_d$ - blocked_open_upnl$ (excludes open entry fees/funding).

  [M1_Ref] Base: Cats=19, TPs=1376, OpenZomb=21, TrNet=$+24.35, Open_uPnL=$-66.64
  Rule                           CatAv  TP_Sac%  ZmbAv   CfNet$  Real_d$  Open_d$   MTM_d$
  BASELINE (No filter)            0/19     0.0%   0/21   +24.35    +0.00    +0.00    +0.00
  Z_liq_rv1s >= 0.75             16/19    40.3%   0/21  +122.93   +98.58    +0.00   +98.58
  Z_liq_rv1s >= 0.85             16/19    42.1%   0/21  +119.93   +95.58    +0.00   +95.58
  Z_liq_rv1s >= 1.00             19/19    48.1%   3/21  +108.09   +83.74    +0.72   +84.47
  Z_liq_rv1s >= 1.25             19/19    57.3%   3/21   +85.83   +61.48    +0.72   +62.20
  Z_liq_rv1s >= 1.50             19/19    61.8%   3/21   +76.45   +52.10    +0.72   +52.82
  Z_liq_rv1s >= 2.00             19/19    72.2%  10/21   +56.97   +32.62   +20.44   +53.06
  Z_liq_rv1s >= 2.50             19/19    87.3%  16/21   +22.79    -1.56   +53.19   +51.63
  Z_liq_rv1s >= 3.00             19/19    91.5%  18/21   +17.57    -6.78   +53.36   +46.58
  sigma_60s <= 70 bps            16/19    34.2%   0/21  +124.94  +100.60    +0.00  +100.60
  sigma_60s <= 60 bps            19/19    41.1%   0/21  +126.12  +101.77    +0.00  +101.77
  sigma_60s <= 50 bps            19/19    49.9%   0/21  +100.13   +75.79    +0.00   +75.79
  sigma_60s <= 35 bps            19/19    64.0%   4/21   +68.23   +43.88    +0.79   +44.67
  sigma_60s <= 25 bps            19/19    74.2%  10/21   +44.60   +20.25   +15.83   +36.08
  spread_byb <= 4.0 bps          10/19    39.8%   9/21   +34.59   +10.24   +17.50   +27.74
  spread_byb <= 3.0 bps          13/19    51.9%  12/21   +32.18    +7.83   +34.95   +42.78
  NOT(ER30>=0.5 & rng>=300)       6/19    12.8%   6/21   +29.12    +4.77   +21.56   +26.34
  rng60 <= 400 bps               16/19    43.4%   4/21   +34.71   +10.36   +19.98   +30.34
  sig60<=60 & sp<=4.0            19/19    56.4%   9/21   +83.99   +59.64   +17.50   +77.14
  sig60<=50 & sp<=4.0            19/19    61.3%   9/21   +73.60   +49.25   +17.50   +66.75
  Z>=0.85 & sp<=4.0              19/19    57.1%   9/21   +82.26   +57.92   +17.50   +75.41
  Z>=1.00 & sp<=4.0              19/19    59.6%   9/21   +76.75   +52.40   +17.50   +69.90
  sig60<=60 & Z>=0.85            19/19    46.7%   0/21  +113.79   +89.44    +0.00   +89.44
  sig60<=60 & Z>=0.85 & sp<=4    19/19    59.2%   9/21   +78.45   +54.10   +17.50   +71.60

  [M1_CycleV1] Base: Cats=3, TPs=1161, OpenZomb=23, TrNet=$+179.48, Open_uPnL=$-80.81
  Rule                           CatAv  TP_Sac%  ZmbAv   CfNet$  Real_d$  Open_d$   MTM_d$
  BASELINE (No filter)             0/3     0.0%   0/23  +179.48    +0.00    +0.00    +0.00
  Z_liq_rv1s >= 0.75               0/3    31.3%   5/23  +111.92   -67.56   +12.57   -54.98
  Z_liq_rv1s >= 0.85               0/3    31.9%   5/23  +109.75   -69.73   +12.57   -57.16
  Z_liq_rv1s >= 1.00               3/3    36.8%   6/23  +116.02   -63.46   +12.85   -50.62
  Z_liq_rv1s >= 1.25               3/3    47.5%   6/23   +93.23   -86.25   +12.85   -73.40
  Z_liq_rv1s >= 1.50               3/3    51.8%   6/23   +85.60   -93.88   +12.85   -81.03
  Z_liq_rv1s >= 2.00               3/3    64.9%   9/23   +62.81  -116.67   +30.10   -86.56
  Z_liq_rv1s >= 2.50               3/3    84.2%  15/23   +26.89  -152.59   +62.85   -89.74
  Z_liq_rv1s >= 3.00               3/3    90.7%  17/23   +16.19  -163.29   +63.01  -100.28
  sigma_60s <= 70 bps              3/3    30.2%   5/23  +134.77   -44.71   +12.57   -32.13
  sigma_60s <= 60 bps              3/3    34.1%   5/23  +124.47   -55.01   +12.57   -42.44
  sigma_60s <= 50 bps              3/3    40.5%   5/23  +101.66   -77.82   +12.57   -65.25
  sigma_60s <= 35 bps              3/3    53.8%   8/23   +75.17  -104.31   +13.01   -91.30
  sigma_60s <= 25 bps              3/3    67.0%   9/23   +48.40  -131.08   +24.98  -106.10
  spread_byb <= 4.0 bps            3/3    35.2%   9/23  +108.78   -70.70   +28.14   -42.55
  spread_byb <= 3.0 bps            3/3    46.3%  12/23   +95.27   -84.21   +45.60   -38.61
  NOT(ER30>=0.5 & rng>=300)        3/3    12.7%   5/23  +180.67    +1.19   +20.58   +21.77
  rng60 <= 400 bps                 3/3    33.0%  10/23  +126.47   -53.01   +33.15   -19.86
  sig60<=60 & sp<=4.0              3/3    48.5%   9/23   +86.37   -93.11   +28.14   -64.96
  sig60<=50 & sp<=4.0              3/3    52.6%   9/23   +75.94  -103.54   +28.14   -75.39
  Z>=0.85 & sp<=4.0                3/3    47.6%   9/23   +88.92   -90.56   +28.14   -62.41
  Z>=1.00 & sp<=4.0                3/3    49.8%   9/23   +84.83   -94.65   +28.14   -66.51
  sig60<=60 & Z>=0.85              3/3    36.2%   5/23  +117.86   -61.62   +12.57   -49.05
  sig60<=60 & Z>=0.85 & sp<=4      3/3    49.7%   9/23   +83.88   -95.60   +28.14   -67.45

  [M4_Ref] Base: Cats=13, TPs=1010, OpenZomb=15, TrNet=$-18.28, Open_uPnL=$-34.60
  Rule                           CatAv  TP_Sac%  ZmbAv   CfNet$  Real_d$  Open_d$   MTM_d$
  BASELINE (No filter)            0/13     0.0%   0/15   -18.28    +0.00    +0.00    +0.00
  Z_liq_rv1s >= 0.75             13/13    34.1%   0/15  +114.35  +132.63    +0.00  +132.63
  Z_liq_rv1s >= 0.85             13/13    34.1%   0/15  +114.35  +132.63    +0.00  +132.63
  Z_liq_rv1s >= 1.00             13/13    34.1%   0/15  +114.35  +132.63    +0.00  +132.63
  Z_liq_rv1s >= 1.25             13/13    34.9%   2/15  +113.25  +131.53    +2.45  +133.98
  Z_liq_rv1s >= 1.50             13/13    38.2%   2/15  +108.11  +126.39    +2.45  +128.84
  Z_liq_rv1s >= 2.00             13/13    49.8%   6/15   +86.73  +105.01   +20.38  +125.39
  Z_liq_rv1s >= 2.50             13/13    72.6%   9/15   +48.72   +67.00   +27.64   +94.65
  Z_liq_rv1s >= 3.00             13/13    77.1%  11/15   +41.40   +59.68   +27.80   +87.48
  sigma_60s <= 70 bps            11/13    28.4%   0/15  +116.98  +135.26    +0.00  +135.26
  sigma_60s <= 60 bps            13/13    32.9%   0/15  +113.59  +131.87    +0.00  +131.87
  sigma_60s <= 50 bps            13/13    35.7%   0/15  +109.12  +127.40    +0.00  +127.40
  sigma_60s <= 35 bps            13/13    41.9%   2/15   +96.78  +115.07    +0.16  +115.22
  sigma_60s <= 25 bps            13/13    55.5%   6/15   +70.64   +88.92   +15.26  +104.17
  spread_byb <= 4.0 bps           6/13    21.5%   6/15   +62.40   +80.69   +10.39   +91.08
  spread_byb <= 3.0 bps           9/13    29.0%   6/15  +112.84  +131.12   +10.39  +141.51
  NOT(ER30>=0.5 & rng>=300)       0/13     9.4%   2/15   -31.84   -13.55    +5.28    -8.27
  rng60 <= 400 bps               10/13    29.5%   2/15   +31.83   +50.11    +5.28   +55.39
  sig60<=60 & sp<=4.0            13/13    36.8%   6/15  +106.29  +124.57   +10.39  +134.96
  sig60<=50 & sp<=4.0            13/13    39.1%   6/15  +101.84  +120.12   +10.39  +130.51
  Z>=0.85 & sp<=4.0              13/13    37.2%   6/15  +107.17  +125.45   +10.39  +135.85
  Z>=1.00 & sp<=4.0              13/13    37.2%   6/15  +107.17  +125.45   +10.39  +135.85
  sig60<=60 & Z>=0.85            13/13    35.7%   0/15  +109.64  +127.92    +0.00  +127.92
  sig60<=60 & Z>=0.85 & sp<=4    13/13    38.9%   6/15  +102.47  +120.75   +10.39  +131.14

  [M4_CycleV1] Base: Cats=3, TPs=805, OpenZomb=15, TrNet=$+109.39, Open_uPnL=$-32.96
  Rule                           CatAv  TP_Sac%  ZmbAv   CfNet$  Real_d$  Open_d$   MTM_d$
  BASELINE (No filter)             0/3     0.0%   0/15  +109.39    +0.00    +0.00    +0.00
  Z_liq_rv1s >= 0.75               3/3    19.1%   0/15  +116.02    +6.63    +0.00    +6.63
  Z_liq_rv1s >= 0.85               3/3    19.1%   0/15  +116.02    +6.63    +0.00    +6.63
  Z_liq_rv1s >= 1.00               3/3    19.1%   0/15  +116.02    +6.63    +0.00    +6.63
  Z_liq_rv1s >= 1.25               3/3    20.1%   0/15  +114.92    +5.53    +0.00    +5.53
  Z_liq_rv1s >= 1.50               3/3    25.5%   0/15  +105.05    -4.35    +0.00    -4.35
  Z_liq_rv1s >= 2.00               3/3    40.0%   6/15   +83.67   -25.72   +18.73    -6.99
  Z_liq_rv1s >= 2.50               3/3    67.0%   9/15   +46.72   -62.67   +26.00   -36.67
  Z_liq_rv1s >= 3.00               3/3    72.7%  11/15   +39.41   -69.99   +26.16   -43.83
  sigma_60s <= 70 bps              3/3    18.9%   0/15  +114.37    +4.98    +0.00    +4.98
  sigma_60s <= 60 bps              3/3    20.6%   0/15  +111.65    +2.26    +0.00    +2.26
  sigma_60s <= 50 bps              3/3    23.1%   0/15  +107.35    -2.05    +0.00    -2.05
  sigma_60s <= 35 bps              3/3    28.8%   2/15   +98.67   -10.72    +0.16   -10.57
  sigma_60s <= 25 bps              3/3    45.8%   6/15   +71.34   -38.06   +13.61   -24.45
  spread_byb <= 4.0 bps            0/3    14.9%   6/15   +85.32   -24.08    +8.75   -15.33
  spread_byb <= 3.0 bps            0/3    20.4%   6/15   +75.15   -34.25    +8.75   -25.50
  NOT(ER30>=0.5 & rng>=300)        3/3     6.3%   2/15  +133.87   +24.48    +5.28   +29.76
  rng60 <= 400 bps                 3/3    12.5%   2/15  +120.74   +11.34    +5.28   +16.63
  sig60<=60 & sp<=4.0              3/3    24.3%   6/15  +105.44    -3.96    +8.75    +4.79
  sig60<=50 & sp<=4.0              3/3    26.8%   6/15  +101.13    -8.26    +8.75    +0.49
  Z>=0.85 & sp<=4.0                3/3    22.9%   6/15  +109.81    +0.42    +8.75    +9.16
  Z>=1.00 & sp<=4.0                3/3    22.9%   6/15  +109.81    +0.42    +8.75    +9.16
  sig60<=60 & Z>=0.85              3/3    21.2%   0/15  +111.32    +1.92    +0.00    +1.92
  sig60<=60 & Z>=0.85 & sp<=4      3/3    25.0%   6/15  +105.10    -4.29    +8.75    +4.46

-- Table 5B-Tier: Per-Tier Pareto Check for Top Composite Candidates vs Baseline --
  M1_Ref     Micro64     Base=$-1.14(uPnL=$-2.23,Cat=6) | Z_liq_rv1s >= 1.00:CatAv=6/6,Net=$+5.70,MTM_d=$+7.01 | sig60<=60 & sp<=4.0:CatAv=6/6,Net=$+4.73,MTM_d=$+7.09 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=6/6,Net=$+4.44,MTM_d=$+6.80
  M1_Ref     Tier500     Base=$+12.18(uPnL=$-21.53,Cat=7) | Z_liq_rv1s >= 1.00:CatAv=7/7,Net=$+26.38,MTM_d=$+14.48 | sig60<=60 & sp<=4.0:CatAv=7/7,Net=$+21.01,MTM_d=$+16.93 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=7/7,Net=$+19.73,MTM_d=$+15.65
  M1_Ref     Control2000 Base=$+13.30(uPnL=$-42.88,Cat=6) | Z_liq_rv1s >= 1.00:CatAv=6/6,Net=$+76.01,MTM_d=$+62.98 | sig60<=60 & sp<=4.0:CatAv=6/6,Net=$+58.25,MTM_d=$+53.12 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=6/6,Net=$+54.28,MTM_d=$+49.15
  M1_CycleV1 Micro64     Base=$+3.55(uPnL=$-6.26,Cat=1) | Z_liq_rv1s >= 1.00:CatAv=1/1,Net=$+5.18,MTM_d=$+5.14 | sig60<=60 & sp<=4.0:CatAv=1/1,Net=$+3.94,MTM_d=$+4.82 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=1/1,Net=$+3.92,MTM_d=$+4.80
  M1_CycleV1 Tier500     Base=$+35.68(uPnL=$-30.15,Cat=1) | Z_liq_rv1s >= 1.00:CatAv=1/1,Net=$+29.42,MTM_d=$+1.51 | sig60<=60 & sp<=4.0:CatAv=1/1,Net=$+23.39,MTM_d=$+2.63 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=1/1,Net=$+23.12,MTM_d=$+2.36
  M1_CycleV1 Control2000 Base=$+140.25(uPnL=$-44.41,Cat=1) | Z_liq_rv1s >= 1.00:CatAv=1/1,Net=$+81.42,MTM_d=$-57.26 | sig60<=60 & sp<=4.0:CatAv=1/1,Net=$+59.04,MTM_d=$-72.42 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=1/1,Net=$+56.85,MTM_d=$-74.62
  M4_Ref     Micro64     Base=$+0.50(uPnL=$-2.20,Cat=4) | Z_liq_rv1s >= 1.00:CatAv=4/4,Net=$+4.39,MTM_d=$+3.90 | sig60<=60 & sp<=4.0:CatAv=4/4,Net=$+4.18,MTM_d=$+5.09 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=4/4,Net=$+4.01,MTM_d=$+4.92
  M4_Ref     Tier500     Base=$+14.04(uPnL=$-8.41,Cat=4) | Z_liq_rv1s >= 1.00:CatAv=4/4,Net=$+27.34,MTM_d=$+13.30 | sig60<=60 & sp<=4.0:CatAv=4/4,Net=$+25.77,MTM_d=$+14.38 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=4/4,Net=$+24.92,MTM_d=$+13.52
  M4_Ref     Control2000 Base=$-32.82(uPnL=$-23.99,Cat=5) | Z_liq_rv1s >= 1.00:CatAv=5/5,Net=$+82.62,MTM_d=$+115.43 | sig60<=60 & sp<=4.0:CatAv=5/5,Net=$+76.33,MTM_d=$+115.49 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=5/5,Net=$+73.53,MTM_d=$+112.69
  M4_CycleV1 Micro64     Base=$+1.29(uPnL=$-1.11,Cat=1) | Z_liq_rv1s >= 1.00:CatAv=1/1,Net=$+4.39,MTM_d=$+3.09 | sig60<=60 & sp<=4.0:CatAv=1/1,Net=$+4.06,MTM_d=$+3.08 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=1/1,Net=$+4.02,MTM_d=$+3.04
  M4_CycleV1 Tier500     Base=$+19.49(uPnL=$-7.86,Cat=1) | Z_liq_rv1s >= 1.00:CatAv=1/1,Net=$+26.03,MTM_d=$+6.55 | sig60<=60 & sp<=4.0:CatAv=1/1,Net=$+24.10,MTM_d=$+6.70 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=1/1,Net=$+23.82,MTM_d=$+6.42
  M4_CycleV1 Control2000 Base=$+88.61(uPnL=$-23.99,Cat=1) | Z_liq_rv1s >= 1.00:CatAv=1/1,Net=$+85.61,MTM_d=$-3.01 | sig60<=60 & sp<=4.0:CatAv=1/1,Net=$+77.28,MTM_d=$-4.99 | sig60<=60 & Z>=0.85 & sp<=4:CatAv=1/1,Net=$+77.27,MTM_d=$-5.00

-- Table 5C: Liquidity & Fill-Ratio Degradation (Tier500 & Control2000, M1_Ref + M4_Ref) --
  [M1_Ref Tier500+Control2000] n=881
    By spread_byb_bps:
      sp <= 2.0        n= 191 fill=0.417 partial= 72.3% stub=42.9% net_bps=  +3.9 cats= 2 net=$ +29.19
      2.0 < sp <= 3.0  n= 214 fill=0.560 partial= 58.9% stub=25.7% net_bps=  -1.8 cats= 4 net=$  -2.31
      3.0 < sp <= 4.0  n= 108 fill=0.346 partial= 80.6% stub=49.1% net_bps=  -5.4 cats= 2 net=$  +3.04
      sp > 4.0         n= 368 fill=0.451 partial= 71.5% stub=35.6% net_bps=  +0.1 cats= 5 net=$  -4.43
    By sigma_60s_bps:
      sig < 25         n= 215 fill=0.540 partial= 62.8% stub=27.0% net_bps=  +8.8 cats= 0 net=$ +42.23
      25 <= sig < 50   n= 210 fill=0.442 partial= 70.5% stub=40.0% net_bps= +14.0 cats= 0 net=$ +52.52
      50 <= sig < 70   n= 143 fill=0.447 partial= 69.2% stub=39.2% net_bps=  +1.5 cats= 2 net=$ +25.07
      sig >= 70        n= 313 fill=0.415 partial= 74.1% stub=39.3% net_bps= -16.7 cats=11 net=$ -94.35
  [M4_Ref Tier500+Control2000] n=673
    By spread_byb_bps:
      sp <= 2.0        n= 308 fill=0.548 partial= 61.0% stub=29.5% net_bps=  +7.2 cats= 1 net=$ +56.02
      2.0 < sp <= 3.0  n= 169 fill=0.659 partial= 46.2% stub=24.3% net_bps=  +0.5 cats= 2 net=$ +52.62
      3.0 < sp <= 4.0  n=  51 fill=0.510 partial= 66.7% stub=33.3% net_bps= -25.5 cats= 2 net=$ -49.36
      sp > 4.0         n= 145 fill=0.444 partial= 69.7% stub=41.4% net_bps=  -9.8 cats= 4 net=$ -78.06
    By sigma_60s_bps:
      sig < 25         n= 298 fill=0.662 partial= 48.7% stub=19.5% net_bps=  +8.4 cats= 0 net=$ +68.05
      25 <= sig < 50   n= 133 fill=0.537 partial= 59.4% stub=36.1% net_bps= +12.8 cats= 0 net=$ +36.85
      50 <= sig < 70   n=  47 fill=0.469 partial= 66.0% stub=44.7% net_bps=  -7.5 cats= 1 net=$  +8.98
      sig >= 70        n= 195 fill=0.409 partial= 74.9% stub=42.1% net_bps= -22.0 cats= 8 net=$-132.66

====================================================================================================
[SECTION 6] G_CICLO DEADLOCK vs LIQ-DEBT CARVE-OUT & POST-LIQ HYSTERESIS QUARANTINE
====================================================================================================
-- Table 6A: G_ciclo Deadlock vs Liq-Debt Carve-Out at pulse_seq=940 --
Arm        Tier           W0   G_act$  LiqLoss$   L_red$  RatioAct  AvgTP$ TPs2Rec  G_carve$ RatioCarv Status_vs_35%cap
M1_CycleV1 Micro64        64    +3.16      4.19     6.26    197.8%  0.0210     0.0     +7.35     85.1% UNBLOCKED(G>0,needs_$17.88@35%)
M1_CycleV1 Tier500       500   +32.75      9.98    30.15     92.1%  0.1240     0.0    +42.73     70.5% UNBLOCKED(G>0,needs_$86.13@35%)
M1_CycleV1 Control2000  2000  +137.42      9.98    44.41     32.3%  0.3561     0.0   +147.40     30.1% FLUSH_AT_CAP_35%(minG_V3=$30.00)
M4_CycleV1 Micro64        64    +1.27      4.19     1.11     87.5%  0.0194     0.0     +5.46     20.3% FLUSH_AT_CAP_35%(minG_V3=$0.96)
M4_CycleV1 Tier500       500   +19.32     13.10     7.86     40.7%  0.1218     0.0    +32.43     24.2% FLUSH_AT_CAP_35%(minG_V3=$7.50)
M4_CycleV1 Control2000  2000   +88.41     13.10    23.99     27.1%  0.4013     0.0   +101.51     23.6% FLUSH_AT_CAP_35%(minG_V3=$30.00)

-- Table 6B: Post-Liquidation / Post-Emergency Hysteresis Quarantine Simulation --
  [M1_CycleV1] Triggers={'RIVERUSDT': ('14:40:35', 151.7)}
    Fixed 6h                          : blocked_tr=126 blocked_cat= 0 blocked_zmb= 2 | Real_d=$ -36.68 Open_d=$  +8.70 MTM_d=$ -27.99
    Fixed 12h                         : blocked_tr=130 blocked_cat= 0 blocked_zmb= 3 | Real_d=$ -37.26 Open_d=$  +8.97 MTM_d=$ -28.29
    Fixed 24h                         : blocked_tr=130 blocked_cat= 0 blocked_zmb= 3 | Real_d=$ -37.26 Open_d=$  +8.97 MTM_d=$ -28.29
    Vol-scaled tau(6..24h) + Hyst(30m): blocked_tr=130 blocked_cat= 0 blocked_zmb= 3 | Real_d=$ -37.26 Open_d=$  +8.97 MTM_d=$ -28.29
  [M4_CycleV1] Triggers={'EDENUSDT': ('21:00:12', 85.5)}
    Fixed 6h                          : blocked_tr= 13 blocked_cat= 0 blocked_zmb= 3 | Real_d=$  -4.78 Open_d=$  +1.48 MTM_d=$  -3.30
    Fixed 12h                         : blocked_tr= 13 blocked_cat= 0 blocked_zmb= 3 | Real_d=$  -4.78 Open_d=$  +1.48 MTM_d=$  -3.30
    Fixed 24h                         : blocked_tr= 13 blocked_cat= 0 blocked_zmb= 3 | Real_d=$  -4.78 Open_d=$  +1.48 MTM_d=$  -3.30
    Vol-scaled tau(6..24h) + Hyst(30m): blocked_tr= 13 blocked_cat= 0 blocked_zmb= 3 | Real_d=$  -4.78 Open_d=$  +1.48 MTM_d=$  -3.30
  [M1_Ref] Triggers={'EDENUSDT': ('08:21:20', 151.9), 'RIVERUSDT': ('14:22:11', 151.7)}
    Fixed 6h                          : blocked_tr=416 blocked_cat=13 blocked_zmb= 0 | Real_d=$ +25.91 Open_d=$  +0.00 MTM_d=$ +25.91
    Fixed 12h                         : blocked_tr=563 blocked_cat=13 blocked_zmb= 3 | Real_d=$  +5.03 Open_d=$  +0.72 MTM_d=$  +5.76
    Fixed 24h                         : blocked_tr=606 blocked_cat=13 blocked_zmb= 6 | Real_d=$  -2.19 Open_d=$  +2.20 MTM_d=$  +0.01
    Vol-scaled tau(6..24h) + Hyst(30m): blocked_tr=606 blocked_cat=13 blocked_zmb= 6 | Real_d=$  -2.19 Open_d=$  +2.20 MTM_d=$  +0.01
  [M4_Ref] Triggers={'EDENUSDT': ('08:21:20', 151.9)}
    Fixed 6h                          : blocked_tr=240 blocked_cat= 9 blocked_zmb= 0 | Real_d=$ +42.78 Open_d=$  +0.00 MTM_d=$ +42.78
    Fixed 12h                         : blocked_tr=284 blocked_cat=10 blocked_zmb= 2 | Real_d=$ +53.02 Open_d=$  +2.45 MTM_d=$ +55.47
    Fixed 24h                         : blocked_tr=288 blocked_cat=10 blocked_zmb= 3 | Real_d=$ +52.97 Open_d=$  +3.13 MTM_d=$ +56.10
    Vol-scaled tau(6..24h) + Hyst(30m): blocked_tr=288 blocked_cat=10 blocked_zmb= 3 | Real_d=$ +52.97 Open_d=$  +3.13 MTM_d=$ +56.10

====================================================================================================
[SECTION 7] EMPIRICAL V4.1 CAPACITY PROJECTION (55 PORTFOLIOS: DISK, RAM & POST_CLOSE_UPDATE)
====================================================================================================
Measured 15.66h (27p): trades=10.68 MiB (8587 lines, 1304 B/line), events=130.90 MiB (qa=859565, mk=8587, other=978), regime_1m=31.31 MiB
Extrapolated 168h V4  (27p) Vault-only :  1854.8 MiB (trades=114.6, events=1404.3, regime=335.9); + legacy sinks = 2492.3 MiB
Projected    168h V4.1(55p) Vault-only :  2752.6 MiB (trades=233.4, events=2024.0 [incl post_close_update=69.8], regime=495.2)
Projected    168h V4.1(55p) With Legacy:  3971.1 MiB (v4_168h_trades=64.9 MiB + v4_168h_events=1153.6 MiB) -> 29.8% of 13 GiB disk

-- Zero-Alloc post_close_update Ring Sizing & t3.small (2048 MiB RAM) Budget --
  PostCloseSlot (#[repr(C)] Copy, f64): 96 B/slot | 24 syms x 2048 = 4.50 MiB | 64 syms x 2048 = 12.00 MiB
  Estimated 168h total closed trades (55p): 187,654 (~1117.0 trades/h across 55p)
  Host RAM Budget (t3.small Unlimited = 2048 MiB):
    - OS + systemd + journald           : ~250 MiB
    - vortex-alfa4-168h (Rust + Feeder) : ~80-110 MiB RSS (cgroup MemoryHigh=640M / Max=1024M)
    - vortex-alfa4-tg                   : ~35 MiB RSS     (cgroup MemoryHigh=96M / Max=128M)
    - vortex-alfa4-web (UNMODIFIED V4)  : ~950-1150 MiB RSS + 250-500 MiB tail spike -> OOM @ MemoryMax=300M (NO-GO)
    - vortex-alfa4-web (REFACTORED V4.1): ~50-75 MiB RSS  (stream tail + interned slots) -> SAFE (GO)
```

---

## 6. Limitaciones Conocidas, Brechas de Telemetría y Criterios de Entrada para Implementar V4.1

### 6.1 Separación Epistémica (SCAR-LOCK): Demostrado Offline vs Validación en Vivo Requerida

| Afirmación / Resultado | Estado Epistémico | Fundamento y Limitación Exacta |
|---|---|---|
| `drift_e8 == 0`, `bad_lines == 0`, `100%` unión `trades <-> markout_update`, identidad `V1==V2==V3` en `LOCKED_24H` | **DEMOSTRADO OFFLINE** | Verificación exhaustiva byte a byte sobre las `27` bóvedas (`15.66 h`, `8,587` trades) y `latest_state.json`. |
| Inversión de signo en `mk60s` (`sig60 < 25` positivo vs `>= 25` negativo en `Ex-EDEN/RIVER`) y paradoja $2\times 2$ (`sig<25, |s|<0.60` único dulce) | **DEMOSTRADO OFFLINE (`15.66 h`)** | Significativo con Welch $t_{60} \in [+3.15, +4.32]$ en los 4 brazos HiVol/18P y consistente en Asia/London/NY dentro de la muestra de `15.66 h`. |
| Falsación matemática del rebote N-shaped de `BELL_MAKER_TP` hasta `22.0 bps` a $\sigma \ge 35$ | **DEMOSTRADO ANALÍTICA Y EMPÍRICAMENTE** | Propiedad algebraica exacta de la fórmula y verificada en los `8,587` trades reales. |
| Rechazo in-place de `M3_Ref` a `14–16 bps` por decaimiento `5s -> 60s` y regresión negativa de fallos (`-8.92..-14.11 bps`) | **DEMOSTRADO OFFLINE (`n=162`)** | Evidencia directa en `M3_Ref`, aunque el pico continuo exacto `[0s..300s]` requiere `post_close_update`. |
| Tasa exacta de toque de un TP más alto (`BELL_CAPPED` o `M3 +1..+2 bps`), excursión continua y costo real de zombificación | **REQUIERE VALIDACIÓN EN VIVO (`post_close_update` / L2)** | Sin cinta cruda L2, los 4 puntos discretos `[1s, 5s, 15s, 60s]` solo proveen una **cota inferior discreta** (`Hit_4ptLB`); un precio pudo tocar el TP entre los 15 s y los 60 s y revertir, o llenarse más allá de los 60 s (requiere `+180s/+300s` + `post_mfe`/`post_mae`). |
| Simulaciones contrafactuales de Pareto (filtros $Z_{\text{liq}}$, $\sigma_{60\text{s}}$, spread, cuarentena) | **DEMOSTRADO COMO COTA ESTÁTICA SIN REBOTE DE SLOTS** | Asume independencia entre slots bloqueados y el resto del portafolio; en vivo, bloquear entradas tóxicas libera `MAX_TOTAL_SLOTS = 10` y `MAX_SAME_SIDE = 5` para nuevas señales (efecto de segundo orden no simulable sin L2). |
| Eficacia en vivo de `CycleFlushV1..V3` (`Watching -> Armed -> ExecutingMaker`) y descarga real tras `24 h` | **NO OBSERVABLE AÚN (`< 24 h`)** | Todos los pulsos de `CycleV1..V3` están en `LOCKED_24H`; ninguna de las 3 variantes ha disparado ciclo todavía. |
| Riesgo OOM de `web_observatory` (`203 MiB` en `7 h`, `950–1,150 MiB` + spikes en `55p`) | **DEMOSTRADO EN CÓDIGO Y MEDICIÓN `tracemalloc`** | Inspección directa de `vault_store.py`/`klines_cache.py` + `tracemalloc` en CPython sobre esquemas exactos de `src/`. |

### 6.2 Brechas de Telemetría Detectadas en V4
1. **`regime_1m.jsonl` carece de precios `mid_e8`**: [`VaultSymbolRegime`](../src/application/ablation_forensics.rs#L30-L35) solo registra `symbol`, `spread_bps`, `sigma_60s_bps` y `spread_bin_bps` (obligó a reconstruir Kaufman $\text{ER}_W$ desde precios de trades/fondeo con `65.3%` de cobertura y causó que `klines_cache.py` escanease `8 MiB` en vano). Agregar `mid_e8` en `VaultSymbolRegime` para V4.1 añade `~20 B/símbolo` (`~14%`) y brinda `100%` cobertura continua de $\text{ER}_W$ y $\hat{\sigma}_{1\text{h,bar}}$.
2. **Bug cosmético en `VaultTradeRecord::from_bundle` ([`ablation_vault_types.rs:115-120`](../src/application/ablation_vault_types.rs#L115-L120))**: para brazos `Cycle` (`treasury.is_none()`), `trades.jsonl` escribe `compound_e8: 0` y `effective_clip_e8: tier.target_clip_e8()`, omitiendo `cycle_meta.compound_e8`.
3. **Ausencia de `post_close_update` (`+15..+300s`)** y **`v4_168h_summary.json` vacío antes del `EOF`** (solo `latest_state.json` refleja la foto viva intermedia).
4. **Contabilidad de pruebas múltiples (`M_cum_ref = 321`)**: Todos los ensayos de `BELL_CAPPED`, filtros anti-liquidación y nuevos brazos `M1CycleV4`/`M4CycleV4` en V4.1 deberán incrementar formalmente `M_cum` por encima de `321` (`t_crit = 4.1649`) en `ablation_runner.rs:17` y pasar las compuertas estadísticas de League A (`stats.rs`) y League B (`portfolio_metrics.rs`).

### 6.3 Criterios de Entrada (Compuertas `24 h / 72 h / 168 h`) para Implementar V4.1

1. **Corte `24 h` (Primer Desbloqueo `LOCKED_24H -> WATCHING`)**:
   - Confirmar divergencia `V1` vs `V2` vs `V3` (ver cuál variante dispara el primer `CycleFlush`, cuántas veces `V3` arma/desarma y si ocurre `Maker` vs `Taker` fallback).
   - Medir `RSS` real de `vortex-alfa4-web.service` en `sniper-tokio-v4`: si entra en reinicios OOM antes de las `24 h`, aplicar **inmediatamente** los parches de RAM en `web_observatory` (sin tocar `src/` ni detener `vortex-alfa4-168h.service`).
2. **Corte `72 h` (Calibración Estabilizada de `M1CycleV4` / `M4CycleV4` y Decisión sobre `RIVERUSDT`-tipo)**:
   - Evaluar en `M1_CycleV1..V3` si las colas hiper-volátiles (`sigma_60s > 60` / `Z_liq_rv1s < 1.00`) conservan expectativa neta positiva tras incluir nuevas liquidaciones a clip completo (`fill=1.0`), o si confirman el patrón de `M1_Ref`/`M4_Ref`.
   - Congelar los umbrales finales de `M1CycleV4`/`M4CycleV4` (`sigma_60s_max`, `Z_liq_min`, `spread_max`, L2A, `Liq-Debt Carve-Out`, cuarentena por histéresis).
3. **Corte `168 h` (Cierre del Piloto V4 y Lanzamiento Seguro de V4.1 `55` Portafolios)**:
   - Esperar cierre limpio `SIGINT -> EOF` del piloto actual (`summary_all.json` y `v4_168h_summary.json` completos).
   - Codificar e integrar en `V4.1`: (a) los 6 parches de `web_observatory` + 11 brazos en UI/Telegram, (b) `post_close_update` zero-alloc (`96 B × 2048`) + `mid_e8` en `regime_1m` + corrección `std::mem::take` y `flush` por pulso, (c) `M1CycleV4` y `M4CycleV4` (con `M3_Ref` congelado y sin `BELL_MAKER_TP` no acotado), y (d) verificar disco libre `>= 8 GiB` y `cargo test` + `certify_v4_e2e.py --full` antes de arrancar `--tiers 64,200,500,1000,2000`.
