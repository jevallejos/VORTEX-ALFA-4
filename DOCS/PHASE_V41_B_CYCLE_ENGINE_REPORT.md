# VORTEX-ALFA-4.1 — Reporte Forense Fase V4.1-B: Motor `CycleFlush` V4.1, Matriz `9 x 4 = 36`, Purga `V3` y `M_cum = 327`

> **Estado**: **FASE V4.1-B CERRADA Y CERTIFICADA (`DIAGNOSTIC_ABLATION_ONLY`)** | **Rama**: `main` | **Dependencias `Cargo.toml`**: `3` (`thiserror`, `serde`, `serde_json`, `0` dev-deps) | **Métricas `src/`**: `56` archivos `.rs` / `10,360` líneas (`MAX_SRC_LINES = 348` en [`src/domain/stats.rs`](../src/domain/stats.rs) `<= 350`; máx V4.1-B = `346` en [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) y [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs)) | **4 Leyes D**: `0` `unsafe`/`unwrap`/`expect`/`panic!`/`todo!`/`unimplemented!`/`#[allow(dead_code)]`, `100%` UTF-8 sin BOM + LF (`\n`) | **Compuertas**: `cargo fmt --all -- --check` `0`, `cargo clippy --all-targets -- -D warnings` `0`, `cargo build --release --bin vortex-alfa` OK, `84/84` tests Rust (`14` suites, `0` failed, `0` ignored) | **Matriz**: `9` brazos × `4` tiers = `36` portafolios (`M_CUM_REF = 327`, `t_crit_holm(327) = 4.1691`)

---

## 1. Inventario Completo de Archivos y Conteo Exacto de Líneas

### 1.1 Resumen Estructural de `src/` y Límites de la Ley 3 (`Zero Deluge`)

| Métrica / Archivo Crítico | Valor Medido | Umbral Contractual | Estado |
|---|---:|---:|---|
| Total archivos `.rs` en `src/` | `56` | — | Cumplido |
| Total líneas en `src/` | `10,360` | — | Cumplido |
| Máximo global en `src/` ([`src/domain/stats.rs`](../src/domain/stats.rs)) | `348` | `<= 350` | Cumplido |
| Máximo en archivos V4.1-B ([`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs), [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs)) | `346` | `<= 350` | Cumplido |
| [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) | `135` | `<= 180` | Cumplido |
| [`src/domain/volatility.rs`](../src/domain/volatility.rs) | `137` | `<= 250` | Cumplido |
| [`src/domain/portfolio_metrics.rs`](../src/domain/portfolio_metrics.rs) | `247` | `<= 250` | Cumplido |

### 1.2 Archivos Creados y Modificados en Fase V4.1-B (`31` archivos totales)

#### Núcleo Rust (`src/`: `1` creado, `16` modificados)

| # | Archivo | Acción | Líneas | Rol Técnico Exacto en Fase V4.1-B |
|---:|---|---|---:|---|
| `1` | [`src/domain/arms/m3_cycle_variants.rs`](../src/domain/arms/m3_cycle_variants.rs) | `CREADO` | `101` | Nuevos brazos `M3CycleV1` (`M3_V1_POLICY`) y `M3CycleV2` (`M3_V2_POLICY`) sobre `STANDARD_12` (`uses_treasury: false`, L0/L1 activos, L2A/2B desactivados, `sigma_60s <= 120.0`). |
| `2` | [`src/domain/signals/ablation_enums.rs`](../src/domain/signals/ablation_enums.rs) | `MODIFICADO` | `104` | `ArmId` actualizado a los `9` brazos V4.1 (`M3CycleV1`/`V2`, purga `M1CycleV3`/`M4CycleV3`), `ExitReason` sin `CycleFlushV3`, y `VetoLayer::VolCap` + `VetoCounts.vol_cap` (`#[serde(default)]`). |
| `3` | [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | `MODIFICADO` | `328` | `CapitalTier::ALL` = `[Tier100, Tier200, Tier1000, Tier2000]`; `label()` uniforme `"Tier{X}"` sin `"Micro64"` ni `"Control2000"`; `TryFrom<String>` acepta `"Tier{X}"` o entero `"{X}"`. |
| `4` | [`src/domain/cycle_flush_types.rs`](../src/domain/cycle_flush_types.rs) | `MODIFICADO` | `292` | Purga completa de `V3`, `CyclePhase` exhaustiva (`Locked24h`/`Watching`), `CycleLedgerMeta.w_op_e8`, `is_protected_baby_red`, `compute_cycle_settlement` (`NET_50_50 + Liq-Debt Carve-Out`) y telemetría enriquecida. |
| `5` | [`src/domain/cycle_flush.rs`](../src/domain/cycle_flush.rs) | `MODIFICADO` | `191` | FSM `CycleFlushState` de `2` estados con `cycle_op_gain_e8`, `liq_debt_e8`, `cumulative_debt_paid_e8`, regla `0` maduros en `evaluate` y `settle_and_complete`. |
| `6` | [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | `MODIFICADO` | `253` | Registro `ACTIVE_ARMS` (`9` brazos V4.1), `vault_dir_name`, `policy_for`, módulo `m3_cycle_variants` y método `ArmPolicy::max_entry_sigma_60s_bps() -> Option<f64>`. |
| `7` | [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs) | `MODIFICADO` | `266` | Constante `CYCLE_MAX_ENTRY_SIGMA_60S_BPS = 120.0`, `standard_12_cycle` y filtro `VetoLayer::VolCap` activo solo en `*_cycle` (`None` en los `3` `Ref` congelados). |
| `8` | [`src/domain/arms/m1_cycle_variants.rs`](../src/domain/arms/m1_cycle_variants.rs) | `MODIFICADO` | `101` | Purga de `M1CycleV3Policy`/`M1_V3_POLICY` e implementación de `max_entry_sigma_60s_bps()` para `M1CycleV1`/`V2`. |
| `9` | [`src/domain/arms/m4_cycle_variants.rs`](../src/domain/arms/m4_cycle_variants.rs) | `MODIFICADO` | `101` | Purga de `M4CycleV3Policy`/`M4_V3_POLICY` e implementación de `max_entry_sigma_60s_bps()` para `M4CycleV1`/`V2`. |
| `10` | [`src/application/ablation_cycle_flush.rs`](../src/application/ablation_cycle_flush.rs) | `MODIFICADO` | `319` | `RedBookSummary` (`Baby Immunity`), ejecución Taker exclusiva sobre `mature_reds` sin `entry_freeze`, enrutamiento `on_ledger_fill` (`cycle_op_gain_e8` vs `liq_debt_e8` vs `flush_exit_cashflow_e8`) y liquidación `NET_50_50 + Carve-Out`. |
| `11` | [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) | `MODIFICADO` | `346` | `CycleLedgerMeta::for_w0(w)` en `new`, `w_op_e8()` desde `cycle_meta.w_op_e8` y reinicio `w_op_e8 = Some(self.wallet_e8.max(0))` en `apply_cycle_vault_transfer` (`drift_e8 == 0`). |
| `12` | [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | `MODIFICADO` | `337` | `8` diferenciales causales V4.1 en `AblationSummary` y `build_ablation_summary` (`m3_v1_minus_m3_ref`, `m3_v2_minus_m3_ref` en lugar de `V3`). |
| `13` | [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | `MODIFICADO` | `346` | Eliminado `entry_freeze` en `try_entry_signal` y agregada guarda defensiva `max_entry_sigma_60s_bps()` -> `VetoLayer::VolCap`. |
| `14` | [`src/application/ablation_post_close.rs`](../src/application/ablation_post_close.rs) | `MODIFICADO` | `286` | `TierStr::serialize` unificado a `"Tier100"`, `"Tier200"`, `"Tier500"`, `"Tier1000"`, `"Tier2000"`, `"Tier{other}"` (cero `"Micro64"`/`"Control2000"`). |
| `15` | [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | `MODIFICADO` | `237` | `const M_CUM_REF: usize = 327;` (`t_crit_holm(327) = 4.1691`). |
| `16` | [`src/application/ablation_vault_events.rs`](../src/application/ablation_vault_events.rs) | `MODIFICADO` | `278` | `VaultEventRecord::CycleFlush` y `from_cycle_flush` sin `maker_fills` y con `cycle_op_gain_e8`, `liq_debt_e8`, `debt_paid_e8`, `babies_spared`. |
| `17` | [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) | `MODIFICADO` | `236` | `DEFAULT_TIERS_CSV = "100,200,1000,2000"` como valor por defecto en `parse_args` (`--tiers <csv>` preservado). |

#### Tests Rust y Documentación (`tests/`: `1` creado, `11` modificados; `DOCS/`: `1` creado, `1` modificado)

| # | Archivo | Acción | Líneas | Rol en Fase V4.1-B |
|---:|---|---|---:|---|
| `18` | [`tests/v41_b_cycle_engine_tests.rs`](../tests/v41_b_cycle_engine_tests.rs) | `CREADO` | `1,831` | Suite adversarial dedicada de `8` tests cerrando `NET_50_50 + Carve-Out`, desbloqueo `G <= 0`, `Baby Immunity`, `sig60 <= 120`, `M3CycleV1/V2`, matriz `36` portafolios `Tier*`, `30m` cooldown sin `Q_FIX`/`E6_cap` y `TP estándar` + `post_close_update`. |
| `19` | [`tests/v4_cycle_flush_tests.rs`](../tests/v4_cycle_flush_tests.rs) | `MODIFICADO` | `1,376` | Migrada a `V1/V2`, `Baby Immunity`, `NET_50_50 + Carve-Out`, limbo `V1/V2` y E2E `9 x 4 = 36` portafolios (`M_cum = 327`). |
| `20` | [`tests/v4_redteam_edge_tests.rs`](../tests/v4_redteam_edge_tests.rs) | `MODIFICADO` | `1,622` | Migrada a los `6` `Cycle` V4.1, FSM de `2` estados sin `entry_freeze`, `Baby Immunity`, `30m` cooldown (`Tier2000`) y guardias patológicas `VolCap`/carve-out. |
| `21` | [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | `MODIFICADO` | `1,634` | Migrada a `M_cum = 327`, `36` portafolios por defecto, `8` diferenciales V4.1 y `Tier100`/`Tier2000`. |
| `22` | [`tests/v13_foundation_isolation_tests.rs`](../tests/v13_foundation_isolation_tests.rs) | `MODIFICADO` | `574` | Registro de `9` brazos V4.1 (`M3CycleV1/V2`, sin `V3`) y verificación de `max_entry_sigma_60s_bps()` + `VolCap`. |
| `23` | [`tests/v13_prompt0_infra_tests.rs`](../tests/v13_prompt0_infra_tests.rs) | `MODIFICADO` | `1,991` | `9` baúles V4.1, `Tier64`/`Tier2000`, `M_cum = 327`, `8` diferenciales V4.1 y tolerancia de volatilidad `<= 120 bps` en cinta dorada. |
| `24` | [`tests/v13_prompt1_m3_treasury_tests.rs`](../tests/v13_prompt1_m3_treasury_tests.rs) | `MODIFICADO` | `1,806` | `Tier2000`, `36` portafolios por defecto (`M_cum = 327`) y prueba explícita `64,2000` (`18` portafolios). |
| `25` | [`tests/v13_prompt2_m1_hivol_tests.rs`](../tests/v13_prompt2_m1_hivol_tests.rs) | `MODIFICADO` | `1,702` | `M3CycleV1/V2`, sin `M1CycleV3`, `M_cum = 327`, `vol_cap` en `VetoCounts`, `36` portafolios por defecto y `VolCap` en pico dorado `154 bps`. |
| `26` | [`tests/v13_prompt3_m4_18coins_tests.rs`](../tests/v13_prompt3_m4_18coins_tests.rs) | `MODIFICADO` | `1,759` | `9` baúles V4.1, `8` diferenciales V4.1, `M_cum = 327`, `36` portafolios por defecto y `vol_cap: 0`. |
| `27` | [`tests/v13_1_survival_hotfix_tests.rs`](../tests/v13_1_survival_hotfix_tests.rs) | `MODIFICADO` | `1,216` | `CapitalTier::from_usd(64)` / `tier2000()` y semilla de volatilidad `<= 120 bps` para `M1_V1`/`M4_V1`. |
| `28` | [`tests/v13_1_redteam_edge_tests.rs`](../tests/v13_1_redteam_edge_tests.rs) | `MODIFICADO` | `1,471` | `Tier64`, semilla `<= 120 bps` y verificación Rust pura de artefactos del baúl (`M_cum = 327`, `9` baúles V4.1, `0` `"Micro64"`/`"Control2000"`, sin importar `web_observatory/`). |
| `29` | [`tests/v41_chassis_forensic_tests.rs`](../tests/v41_chassis_forensic_tests.rs) | `MODIFICADO` | `1,781` | `Tier64`/`Tier2000`, `m_cum_ref: 327`, `8` diferenciales V4.1 y semilla `<= 120 bps` en `open_long_pos`/`open_short_pos`. |
| `30` | [`DOCS/PHASE_V41_B_CYCLE_ENGINE_REPORT.md`](../DOCS/PHASE_V41_B_CYCLE_ENGINE_REPORT.md) | `CREADO` | — | Este reporte forense de cierre de Fase V4.1-B. |
| `31` | [`DOCS/INDEX.md`](../DOCS/INDEX.md) | `MODIFICADO` | `173` | Registro de [`PHASE_V41_B_CYCLE_ENGINE_REPORT.md`](./PHASE_V41_B_CYCLE_ENGINE_REPORT.md) en la Sección 1. |

### 1.3 Confirmación Explícita de Exclusiones Intactas (`0` bytes de diff)

Permanecieron **100% intactos** (`0` bytes modificados en `git diff`):
- [`Cargo.toml`](../Cargo.toml) (`3` dependencias, `0` dev-dependencies).
- [`scripts/web_observatory/`](../scripts/web_observatory/), [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py), [`deploy/v4/`](../deploy/v4/), [`scripts/tools/`](../scripts/tools/), [`scripts/research/`](../scripts/research/), `data_local/`.
- Módulos canónicos SSOT (`stats.rs`, `normal_dist.rs`, `types.rs`, `error.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`, `universes.rs`, `m3_sprt_bounded.rs`, `m1_anti_loss_sv.rs`, `m4_m2_steroids_18.rs`).

---

## 2. Especificación Matemática y Mapeo Verificado `fórmula -> file:line`

### 2.1 Curvas $\theta_{\text{bps}}(t)$ y Contabilidad de Ciclo `i128 E8` (`Liq-Debt Carve-Out`)

- **Horizontes y curvas intactas** ([`src/domain/cycle_flush_types.rs:8-11,155-161,210-242`](../src/domain/cycle_flush_types.rs#L8-L242)):
  - Bloqueo inicial $T_{\text{lock}} = 24.0\,\text{h}$ (`LOCKED_24H_NS`), techo $\theta_{\max} = 3500\,\text{bps}$ (`THETA_CAP_BPS`), piso operativo:
    $$G_{\min} = \left\lfloor \frac{W_{\text{op},e8}}{100} \right\rfloor \quad (1.0\% \cdot W_{\text{op}})$$
    (con centinela `i128::MAX` si $W_{\text{op},e8} \le 0$).
  - **V1**: $\theta_1(t) = \min\!\left(3500,\; 1500 + 100 \cdot \max\!\left(0, \lfloor t/1\text{h}\rfloor - 36\right)\right)$ bps para $t \ge 24\,\text{h}$ (techo en $56\,\text{h}$).
  - **V2**: $\theta_2(t) = \min\!\left(3500,\; 1000 + 100 \cdot \max\!\left(0, \lfloor t/1\text{h}\rfloor - 24\right)\right)$ bps para $t \ge 24\,\text{h}$ (techo en $49\,\text{h}$).
- **Dos acumuladores `i128 E8` estrictamente realizados** (`0` uPnL, [`src/domain/cycle_flush.rs:11-13,55-64`](../src/domain/cycle_flush.rs#L11-L64) y [`src/application/ablation_cycle_flush.rs:272-300`](../src/application/ablation_cycle_flush.rs#L272-L300)):
  1. `cycle_op_gain_e8` ($G_c$): acumula toda variación realizada neta (`realized_net_e8() - prev`) de fills operativos (`TakeProfitSv`, `PruneAntiStub`, `BreakevenDecay`, entradas y `funding` realizado), excluyendo `IsolatedLiquidation` y los cierres del propio flush (`CycleFlushV1`/`V2`).
  2. `liq_debt_e8 >= 0`: ante `ExitReason::IsolatedLiquidation`, `loss_e8 = (-delta).max(0)` se debita normalmente de `wallet_e8` (`drift_e8 == 0`) y se acumula en `liq_debt_e8 += loss_e8` sin restarse de $G_c$.

### 2.2 Inmunidad de Zombis Bebés (`Baby Immunity`) y Compuerta de Disparo

- **Regla Bebé** ([`src/domain/cycle_flush_types.rs:12-13,165-171`](../src/domain/cycle_flush_types.rs#L12-L171), [`src/application/ablation_cycle_flush.rs:98-119`](../src/application/ablation_cycle_flush.rs#L98-L119)):
  Una posición abierta con $\text{uPnL}_{e8} < 0$ es **bebé protegido** si y solo si:
  $$\text{age}_{\text{ns}} = (\text{now}_{\text{ns}} - \text{entry\_ts\_ns}) \in [0,\; 1{,}800{,}000{,}000{,}000) \quad \wedge \quad \text{entry\_notional}_{e8} > 0 \quad \wedge \quad \text{uPnL}_{\text{bps}} = \frac{\text{uPnL}_{e8}}{\text{entry\_notional}_{e8}} \cdot 10^4 > -250.0$$
  Las posiciones con $\text{age}_{\text{ns}} \ge 30\,\text{min}$ o $\text{uPnL}_{\text{bps}} \le -250.0$ forman el subconjunto `mature_reds` con costo estimado Taker $L_{\text{mat},e8} = \sum_{p \in \text{mature\_reds}} (-\text{uPnL}_{e8}(p))$.
- **Compuerta de disparo (`t >= 24h`)** ([`src/domain/cycle_flush.rs:67-103`](../src/domain/cycle_flush.rs#L67-L103), [`src/domain/cycle_flush_types.rs:246-261`](../src/domain/cycle_flush_types.rs#L246-L261)):
  - Si `total_reds > 0 && mature_reds_count == 0` -> no dispara (`CycleEvalAction::None`).
  - Si `total_reds == 0` -> $L_{\text{mat}} = 0$ ($r_c = 0\,\text{bps} \le \theta_{\text{bps}}$) y dispara barrido limpio (`0` cierres).
  - En general, dispara `CycleEvalAction::StartTakerExec` si y solo si:
    $$G_c \ge G_{\min} \quad \wedge \quad L_{\text{mat},e8} \cdot 10{,}000 \le G_c \cdot \theta_{\text{bps}}$$

### 2.3 Liquidación `NET_50_50 + Amortización de Deuda` (`drift_e8 == 0`)

Implementada en [`compute_cycle_settlement`](../src/domain/cycle_flush_types.rs#L265-L292), [`CycleFlushState::settle_and_complete`](../src/domain/cycle_flush.rs#L106-L135), [`CycleFlushController::finish_cycle_settlement`](../src/application/ablation_cycle_flush.rs#L206-L250) y [`PortfolioLedger::apply_cycle_vault_transfer`](../src/application/ablation_ledger.rs#L109-L118):

$$\text{net\_post}_{e8} = G_c + \text{flush\_realized\_net}_{e8}, \qquad \text{surplus}_{e8} = \max(0,\; \text{net\_post}_{e8})$$
$$\text{debt\_paid}_{e8} = \min(\text{surplus}_{e8},\; \text{liq\_debt}_{e8}), \qquad \text{liq\_debt}'_{e8} = \text{liq\_debt}_{e8} - \text{debt\_paid}_{e8}$$
$$\text{rem\_surplus}_{e8} = \text{surplus}_{e8} - \text{debt\_paid}_{e8}, \qquad \text{raw\_vault}_{e8} = \left\lfloor \frac{\text{rem\_surplus}_{e8}}{2} \right\rfloor$$
$$\text{max\_sweep}_{e8} = \max(0,\; \text{op\_after\_flush}_{e8} - W_{0,e8}), \qquad \text{vault\_transfer}_{e8} = \min(\text{raw\_vault}_{e8},\; \text{max\_sweep}_{e8})$$
$$\text{wallet}'_{e8} = \text{wallet}_{e8} - \text{vault\_transfer}_{e8}, \qquad \text{vault\_locked}'_{e8} = \text{vault\_locked}_{e8} + \text{vault\_transfer}_{e8}, \qquad W_{\text{op},e8}' = \max(0,\; \text{wallet}'_{e8})$$

- Reinicio del ciclo: `cycle_op_gain_e8 = 0`, `cycle_start_ts_ns = Some(ts_ns)`, `phase = CyclePhase::Locked24h`, `cycles_completed += 1`, preservando `limbo_ns` y `liq_debt_e8`.

### 2.4 FSM de 2 Estados y Guardia `sigma_60s <= 120.0 bps` (`6` `Cycle` vs `3` `Ref` congelados)

- **FSM de `2` estados**: `CyclePhase` ([`src/domain/cycle_flush_types.rs:42-48`](../src/domain/cycle_flush_types.rs#L42-L48)) contiene únicamente `Locked24h` (`"LOCKED_24H"`) y `Watching` (`"WATCHING"`), sin `Armed`, `ExecutingMaker` ni `entry_freeze`.
- **Guardia `sigma_60s <= 120.0 bps`**:
  - [`src/domain/arms/mod.rs:199-201`](../src/domain/arms/mod.rs#L199-L201): `ArmPolicy::max_entry_sigma_60s_bps(&self) -> Option<f64> { None }`.
  - [`src/domain/arms/m2_steroids_core.rs:17,134-160,202-206`](../src/domain/arms/m2_steroids_core.rs#L17-L206): `CYCLE_MAX_ENTRY_SIGMA_60S_BPS = 120.0` habilitado únicamente en `standard_12_cycle`, `hivol_12_cycle` y `universe_18_cycle`; si `!sigma_60s_bps.is_finite() || sigma_60s_bps > 120.0`, retorna `VetoLayer::VolCap` (`veto_breakdown.vol_cap += 1`, estrictamente *drain-only*, sin cerrar abiertas ni crear listas negras). Los `3` brazos `Ref` (`M3Ref`, `M1Ref`, `M4Ref`) retornan `None` y quedan `100%` congelados.
  - Guarda defensiva redundante en [`src/application/ablation_policy.rs:326-333`](../src/application/ablation_policy.rs#L326-L333).
  - **Confirmaciones de no-cambio**: `EMERGENCY_SYMBOL_COOLDOWN_NS = 30m` en `ablation_pruning_state.rs`, `MAX_TOTAL_SLOTS = 10` / `V13_MAX_SAME_SIDE_SLOTS = 5` sin `E6_cap`, y TP estándar `(0.60 * sigma_60s).clamp(10.0, 16.0)` intacto en los `9` brazos.

---

## 3. Matriz `9 x 4 = 36` Portafolios, `9` Baúles, `8` Diferenciales y `M_cum = 327`

### 3.1 Registro de `9` Brazos y Baúles V4.1 ([`src/domain/arms/mod.rs:207-252`](../src/domain/arms/mod.rs#L207-L252))

| # | `ArmId` | `as_str()` | `vault_dir_name()` | Universo | L2A / L2B | `sigma_60s <= 120` | Tesorería / Ciclo |
|---:|---|---|---|---|---|---|---|
| `1` | `M3Ref` | `M3_REF` | `M3_Ref` | `STANDARD_12` | `On` | `None` (congelado) | Option A+ (`1.75%/3.50%`) |
| `2` | `M3CycleV1` | `M3_CYCLE_V1` | `M3_CycleV1` | `STANDARD_12` | `Off` (`L0/L1 On`) | `Some(120.0)` | `CycleFlushV1` |
| `3` | `M3CycleV2` | `M3_CYCLE_V2` | `M3_CycleV2` | `STANDARD_12` | `Off` (`L0/L1 On`) | `Some(120.0)` | `CycleFlushV2` |
| `4` | `M1Ref` | `M1_REF` | `M1_Ref` | `HIVOL_12` | `On` | `None` (congelado) | Option A+ (`1.75%/3.50%`) |
| `5` | `M1CycleV1` | `M1_CYCLE_V1` | `M1_CycleV1` | `HIVOL_12` | `Off` (`L0/L1 On`) | `Some(120.0)` | `CycleFlushV1` |
| `6` | `M1CycleV2` | `M1_CYCLE_V2` | `M1_CycleV2` | `HIVOL_12` | `Off` (`L0/L1 On`) | `Some(120.0)` | `CycleFlushV2` |
| `7` | `M4Ref` | `M4_REF` | `M4_Ref` | `UNIVERSE_18` | `On` | `None` (congelado) | Option A+ (`1.75%/3.50%`) |
| `8` | `M4CycleV1` | `M4_CYCLE_V1` | `M4_CycleV1` | `UNIVERSE_18` | `Off` (`L0/L1 On`) | `Some(120.0)` | `CycleFlushV1` |
| `9` | `M4CycleV2` | `M4_CYCLE_V2` | `M4_CycleV2` | `UNIVERSE_18` | `Off` (`L0/L1 On`) | `Some(120.0)` | `CycleFlushV2` |

### 3.2 `4` Tiers Uniformes por Defecto (`--tiers 100,200,1000,2000`) -> `36` Portafolios

| Tier (`CapitalTier`) | Etiqueta JSON/Display | $W_0$ (`E8`) | Clip Objetivo `W_0 * 21 / 64` | Brazos | Total Portafolios |
|---|---|---:|---:|---:|---:|
| `CapitalTier::tier100()` | `"Tier100"` | `10_000_000_000` (`$100`) | `3_281_250_000` (`$32.8125`) | `9` | `9` |
| `CapitalTier::tier200()` | `"Tier200"` | `20_000_000_000` (`$200`) | `6_562_500_000` (`$65.6250`) | `9` | `9` |
| `CapitalTier::tier1000()` | `"Tier1000"` | `100_000_000_000` (`$1000`) | `32_812_500_000` (`$328.1250`) | `9` | `9` |
| `CapitalTier::tier2000()` | `"Tier2000"` | `200_000_000_000` (`$2000`) | `65_625_000_000` (`$656.2500`) | `9` | `9` |
| **Total Matriz V4.1** | — | — | — | `9` | **`36`** |

### 3.3 `8` Diferenciales Causales Emparejados y Presupuesto `M_cum = 327`

- [`src/application/ablation_metrics.rs:149-164,327-334`](../src/application/ablation_metrics.rs#L149-L334):
  1. `m3_v1_minus_m3_ref` (`M3CycleV1 - M3Ref`)
  2. `m3_v2_minus_m3_ref` (`M3CycleV2 - M3Ref`)
  3. `m1_v1_minus_m1_ref` (`M1CycleV1 - M1Ref`)
  4. `m1_v2_minus_m1_ref` (`M1CycleV2 - M1Ref`)
  5. `m4_v1_minus_m4_ref` (`M4CycleV1 - M4Ref`)
  6. `m4_v2_minus_m4_ref` (`M4CycleV2 - M4Ref`)
  7. `m1_ref_minus_m3_ref` (`M1Ref - M3Ref`)
  8. `m4_ref_minus_m3_ref` (`M4Ref - M3Ref`)
- [`src/application/ablation_runner.rs:17`](../src/application/ablation_runner.rs#L17): `const M_CUM_REF: usize = 327;` (`t_crit_holm(327) = 4.1691`, bajo techo `4.170`).

---

## 4. Verificación de las 4 Leyes D, Purga `V3` y Conservación `E8`

| Ley / Regla | Criterio de Auditoría | Evidencia Observada en V4.1-B |
|---|---|---|
| **Ley 1 — Zero Duplication / SSOT** | Módulos core estadísticos/contables intactos; una sola fuente para `Baby Immunity`, `compute_cycle_settlement` y `VolCap` | `100%` cumplido (`stats.rs`, `normal_dist.rs`, `types.rs`, `error.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`, `universes.rs` con `0` bytes de diff). |
| **Ley 2 — Zero Deviation** | `Cargo.toml` con `3` deps (`0` dev-deps), `0` modificaciones en capa satélite/research/data, `0` emisiones `"Micro64"`/`"Control2000"`, purga total de `V3` | `100%` cumplido (`SRC_V3_HITS = []`, `SRC_LEGACY_TIER_HITS = []`, `Cargo.toml` intacto). |
| **Ley 3 — Zero Deluge** | Todo `src/**/*.rs <= 350` líneas tras `cargo fmt --all` (`cli.rs <= 180`, `volatility.rs <= 250`, `portfolio_metrics.rs <= 250`) | `100%` cumplido (`56` archivos / `10,360` L; `MAX_SRC = 348` en `stats.rs`; máx V4.1-B = `346` en `ablation_ledger.rs` y `ablation_policy.rs`; `OVER_350 = []`). |
| **Ley 4 — Zero Disguise** | `#![forbid(unsafe_code)]`, `#![deny(clippy::unwrap_used, expect_used, panic)]`, `0` `todo!`/`unimplemented!`/`#[allow(dead_code)]`, `100%` UTF-8 sin BOM + LF | `100%` cumplido (`LAW4_FORBIDDEN_HITS = []`, `ENCODING_ISSUES = []` en `src/`, `tests/` y `DOCS/`). |
| **Conservación Entera `i128 E8`** | `DRIFT_E8 == 0` en todas las operaciones de ciclo, liquidación aislada y transferencias de bóveda | `100%` cumplido y verificado en las `14` suites Rust (`global_max_abs_drift_e8 == 0`). |

---

## 5. Evidencia Cruda Completa de Compilación, Tests y Auditoría Estática

### 5.1 Compuertas Rust (`fmt`, `clippy -D warnings`, `build --release`, `test --all-targets`)

```text
> cargo fmt --all -- --check
PASS (exit 0)

> cargo clippy --all-targets -- -D warnings
Checking vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.52s (exit 0, 0 warnings)

> cargo build --release --bin vortex-alfa
Finished `release` profile [optimized] target(s) in 0.16s (fresh after 16.94s clean build, exit 0)

> cargo test --all-targets
unittests src\lib.rs:                  0 passed; 0 failed; 0 ignored
unittests src\main.rs:                 0 passed; 0 failed; 0 ignored
adversarial_math_tests.rs:            11 passed; 0 failed; 0 ignored
edge_cases_and_drift_tests.rs:         6 passed; 0 failed; 0 ignored
paper_live_ablation_tests.rs:         12 passed; 0 failed; 0 ignored
v13_1_redteam_edge_tests.rs:           5 passed; 0 failed; 0 ignored
v13_1_survival_hotfix_tests.rs:        6 passed; 0 failed; 0 ignored
v13_foundation_isolation_tests.rs:     3 passed; 0 failed; 0 ignored
v13_prompt0_infra_tests.rs:            3 passed; 0 failed; 0 ignored
v13_prompt1_m3_treasury_tests.rs:      4 passed; 0 failed; 0 ignored
v13_prompt2_m1_hivol_tests.rs:         4 passed; 0 failed; 0 ignored
v13_prompt3_m4_18coins_tests.rs:       4 passed; 0 failed; 0 ignored
v41_b_cycle_engine_tests.rs:           8 passed; 0 failed; 0 ignored
v41_chassis_forensic_tests.rs:         8 passed; 0 failed; 0 ignored
v4_cycle_flush_tests.rs:               5 passed; 0 failed; 0 ignored
v4_redteam_edge_tests.rs:              5 passed; 0 failed; 0 ignored
TOTAL:                                84 passed; 0 failed; 0 ignored (14 integration suites, exit 0)
```

### 5.2 Cobertura Cerrada en [`tests/v41_b_cycle_engine_tests.rs`](../tests/v41_b_cycle_engine_tests.rs) (`8/8 PASS`)

| # | Test (`fn`) | Línea | Invariante Verificado |
|---:|---|---:|---|
| `1` | `test_net_50_50_carve_out_exact_e8_with_partial_and_full_debt_repayment` | `263` | Casos exactos a mano `$100+$15-$6.56-$3 -> debt_paid=$6.56, vault=$2.72, wallet=$102.72, debt=0` y `-$15 -> debt_paid=$12, vault=0, wallet=$97, debt=$3`, `drift_e8 == 0`. |
| `2` | `test_carve_out_eliminates_g_le_0_deadlock` | `415` | Tras liquidaciones (`wallet < W_0`, `G_raw < 0`), el ciclo sigue disparando cuando `G_c >= 1% W_op`, envía `0%` a Bóveda y amortiza `liq_debt_e8` (`drift_e8 == 0`). |
| `3` | `test_baby_immunity_spares_young_healthy_reds_and_cuts_flash_crash` | `564` | Bordes exactos `29m59s/-249bp` (spared), `29m59s/-250bp` (closed), `30m00s/-10bp` (closed), `total_reds > 0 && mature == 0` (no flush), `0` reds (clean sweep `r=0`), libro mixto. |
| `4` | `test_sigma_60s_120_gate_cycle_only_and_ref_frozen` | `901` | `120.1` bloquea `6` `Cycle` con `VetoLayer::VolCap` y permite `3` `Ref` congelados; `119.9`/`120.0` permiten los `9`; estrictamente *drain-only*. |
| `5` | `test_m3_cycle_v1_v2_isolated_on_standard_12_and_zero_v3_symbols` | `1163` | Registro `9` brazos V4.1, `0` símbolos `V3`, `M3CycleV1/V2` aislados en `STANDARD_12` sin L2A/2B (`uses_emergency_pruning_2a_2b == false`, `Some(120.0)`). |
| `6` | `test_uniform_tier_naming_36_portfolios_e2e_zero_drift` | `1289` | E2E CLI (`--tiers 100,200,1000,2000` por defecto) sobre `24` símbolos -> `9` baúles, `36` portafolios, `m_cum_ref == 327`, `t_crit_holm(327) ≈ 4.1691`, `0` `"Micro64"`/`"Control2000"`, `drift == 0`. |
| `7` | `test_no_qfix_extended_only_30m_liq_cooldown_and_no_e6_cap` | `1463` | Cooldown post-Liq exacto de `30m` (bloqueado a `1799s`, libre a `1800s`, sin `Q_FIX`) y `M4CycleV1` abre `6` `EXTRA_6` + `4` `STANDARD_12` = `10` slots compartidos sin `E6_cap`. |
| `8` | `test_tp_standard_preserved_and_post_close_emits_tier_names` | `1705` | `(0.60*sig60).clamp(10,16)` intacto en los `9` brazos y `post_close_update` emitiendo `"Tier100"`/`"Tier200"`/`"Tier1000"`/`"Tier2000"`. |

### 5.3 Auditoría Estática

```text
SRC_FILES=56 SRC_TOTAL_LINES=10360 MAX_SRC=348 (src/domain/stats.rs) OVER_350=[]
LIMIT_CHECK src/interfaces/cli.rs: 135 <= 180 -> True
LIMIT_CHECK src/domain/volatility.rs: 137 <= 250 -> True
LIMIT_CHECK src/domain/portfolio_metrics.rs: 247 <= 250 -> True
LAW4_FORBIDDEN_HITS=[]
ENCODING_ISSUES=[]
SRC_V3_HITS=[]
SRC_LEGACY_TIER_HITS=[]
```

---

## 6. Handoff Exacto a Fase V4.1-C (Capa Satélite y Despliegue)

Con el núcleo Rust V4.1-B certificado, **Fase V4.1-C** actualizará la capa satélite actualmente intacta:
1. [`scripts/web_observatory/`](../scripts/web_observatory/): actualizar registro de `9` brazos (`M3CycleV1/V2`, `M1CycleV1/V2`, `M4CycleV1/V2` + `3` `Ref`, retirando `CycleV3`), `4` tiers uniformes (`Tier100`, `Tier200`, `Tier1000`, `Tier2000` -> `36` portafolios), `M_cum = 327` (`t_crit = 4.1691`), `8` diferenciales V4.1, métricas `cycle_op_gain_e8`, `liq_debt_e8`, `debt_paid_e8`, `babies_spared`, y conteos `vol_cap`.
2. [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py): alinear los `9` baúles V4.1, tiers `"Tier{X}"` (sin `"Micro64"`/`"Control2000"` ni `CycleV3`/`ARMED`/`DISARMED`) y métricas `Liq-Debt Carve-Out`.
3. [`deploy/v4/`](../deploy/v4/): actualizar `run_v4_168h.sh` a `--tiers 100,200,1000,2000` (o default V4.1) y validar unidades `systemd` para `sniper-tokio-v4`.
4. [`scripts/tools/`](../scripts/tools/): actualizar `test_v4_*.py` y `certify_v4_e2e.py` a `9 x 4 = 36`, `M_cum = 327`, `Tier*`, y restaurar/actualizar la verificación cruzada contra `web_observatory.vault_store` sobre los artefactos V4.1-B.
