# Informe Técnico Forense — `chore/v13-clean-foundation` (V1.3 Clean Foundation)

> **Veredicto Ejecutivo**: `PASS — ZERO LOGIC CHANGE (BIT-FOR-BIT PARITY WITH V1.2)` | **Drift Contable Global**: `GLOBAL_MAX_ABS_DRIFT_E8 == 0` | **Compuertas Bloqueantes**: `6/6` **GREEN** | **Rama**: `chore/v13-clean-foundation` (desde `55eba0d` `exp/paper-live-ablation-64u`) | **Clasificación Epistémica**: `DIAGNOSTIC_ABLATION_ONLY` (`m_cum_ref = 311` preservado; `M_cum_base = 170` en `main` estéril intacto) | **Estado Git**: Listo para commit único en `chore/v13-clean-foundation`

---

## 1. Veredicto Ejecutivo e Inventario Exacto

La fase **V1.3 Clean Foundation** refactoriza la capa de brazos experimentales (`M0`, `M1`, `M2_GREEN_OPT_SV`, `M3`) hacia un contrato polimórfico puro en dominio (`ArmPolicy` + `ArmSpec` + `SymbolMask(u64)` en `src/domain/arms/*`), elimina la duplicación de capas Anti-LOSS y los métodos booleanos `ArmId::uses_*()` en la capa de aplicación, sanea el visor web (`scripts/vortex_paper_ablation_web.py`) y deja limpio el espacio de trabajo (`data_local/` vacío, `scripts/__pycache__/` purgado, `scripts/tools/` creado), manteniendo **paridad matemática bit-a-bit (SHA-256 idéntico)** frente a V1.2 sobre el tape determinista Golden y `0` satoshis de drift (`GLOBAL_MAX_ABS_DRIFT_E8 == 0`).

### 1.1 Archivos Creados

| Archivo | Capa DDD | Líneas | Rol Verificado |
|---|---|---:|---|
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | Domain | 189 | `SymbolMask(u64)` (`MAX_SYMBOLS=64`, `ALL_12`), `EntryVeto`, `TpPlacementMode`, `ExitMode`, `ArmSpec`, `ArmPolicy`, `ACTIVE_ARMS`, `active_arm_registry()`, `policy_for()` |
| [`src/domain/arms/common_layers.rs`](../src/domain/arms/common_layers.rs) | Domain | 109 | SSOT de `K_PERSIST_NS`, `ESCAPE_MAKER_TIMEOUT_NS`, `DEFAULT_SV_TP_BPS`, `can_amend_resting_order`, `is_imbalance_penalty_veto`, `check_slot_cap_only`, `check_anti_loss_layers`, `should_abort_resting_queue` |
| [`src/domain/arms/m0_gen2_sv.rs`](../src/domain/arms/m0_gen2_sv.rs) | Domain | 65 | `M0Gen2SvPolicy` / `M0_POLICY` (`M0_GEN2_SV`: `SymbolMask::ALL_12`, `PassiveTp(PerFill)`, TP fijo `6.0` bps, sólo `SlotCap`) |
| [`src/domain/arms/m1_anti_loss_sv.rs`](../src/domain/arms/m1_anti_loss_sv.rs) | Domain | 67 | `M1AntiLossSvPolicy` / `M1_POLICY` (`M1_ANTILOSS_SV`: `SymbolMask::ALL_12`, 5 capas Anti-LOSS, queue abort estándar, `PassiveTp(PerFill)` `6.0` bps) |
| [`src/domain/arms/m2_green_opt_sv.rs`](../src/domain/arms/m2_green_opt_sv.rs) | Domain | 144 | `M2GreenOptSvPolicy` / `M2_POLICY` (`M2_GREEN_OPT_SV`, campeón V1.2 congelado: oráculo positivo estricto, queue abort 5x, `UnifiedReplace` TP `[10.0, 16.0]` bps) |
| [`src/domain/arms/m3_sprt_bounded.rs`](../src/domain/arms/m3_sprt_bounded.rs) | Domain | 167 | `M3SprtBoundedPolicy` / `M3_POLICY` + `SprtTracker` (`M3_ANTILOSS_SPRT_BOUNDED`: `ActiveSprtEscape`, Wald SPRT `±2.20`, `sl_dyn_bps`, `trail_stop_bps`, `TAU_MAX_NS=180s`) |
| [`tests/v13_foundation_isolation_tests.rs`](../tests/v13_foundation_isolation_tests.rs) | Integration Tests | 516 | 3 tests de aislamiento (`symbol_mask_bounds_and_shift_overflow_safety`, `registry_order_and_disjoint_arm_isolation`, `future_m4_18_pairs_plugin_readiness`) |
| [`scripts/tools/README.md`](../scripts/tools/README.md) | Scripts / Audit | 6 | Contrato de espacio limpio para utilidades ex-ante y auditoría forense post-72h (Prompts 0–4) |
| [`DOCS/PHASE_V13_CLEAN_FOUNDATION_REPORT.md`](./PHASE_V13_CLEAN_FOUNDATION_REPORT.md) | Docs | 201 | Este informe técnico forense (6 secciones obligatorias, UTF-8 sin BOM, LF puro) |

### 1.2 Archivos Modificados (`git diff` vs `55eba0d`)

| Archivo | Capa / Tipo | Líneas (`HEAD -> Worktree`) | Diff (`+ / -`) | Alcance Exacto del Cambio |
|---|---|---:|---:|---|
| [`src/domain/mod.rs`](../src/domain/mod.rs) | Domain | `10 -> 11` | `+1 / -0` | Expone `pub mod arms;` manteniendo módulos base intactos |
| [`src/domain/signals/ablation_exits.rs`](../src/domain/signals/ablation_exits.rs) | Domain | `197 -> 13` | `+13 / -197` | Convertido a re-exportaciones SSOT puras desde `crate::domain::arms::{common_layers, m2_green_opt_sv, m3_sprt_bounded}` |
| [`src/domain/signals/ablation_signals.rs`](../src/domain/signals/ablation_signals.rs) | Domain | `340 -> 318` | `+4 / -26` | `SignalEngine::is_imbalance_penalty_veto` y `check_anti_loss_entry` delegan a `common_layers` (cero lógica duplicada) |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Domain | `286 -> 277` | `+0 / -9` | Eliminados métodos booleanos `ArmId::uses_anti_loss_entry`, `uses_green_opt`, `uses_sprt_exit` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Application | `335 -> 330` | `+73 / -78` | `ArmRuntime` almacena `&'static dyn ArmPolicy` y despacha vía `tp_placement_mode()`, `uses_queue_abort()`, `check_entry()`, `should_abort_queue()`, `resolve_tp_bps()`, `evaluate_active_exit()`, `symbol_mask()` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Application | `302 -> 311` | `+14 / -5` | `AblationRunner::new` itera `active_arm_registry()`; `step_arms` filtra por `arm.policy.symbol_mask().contains(si)`; `try_entry_signal` recibe `si`; `build_open_positions` recibe `a.policy` |
| [`src/application/ablation_telemetry.rs`](../src/application/ablation_telemetry.rs) | Application | `212 -> 207` | `+14 / -19` | `tp_px_e8` y `build_open_positions` aceptan `policy: &dyn ArmPolicy` (`resolve_tp_bps`, `tp_placement_mode`, `telemetry_sl_bps`) |
| [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | Integration Tests | `1490 -> 1491` | `+2 / -1` | Línea `1423` migrada de `op.arm.uses_sprt_exit()` a `policy_for(op.arm).spec().uses_sprt_exit` |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | Scripts / Web | `1879 -> 1491` | `+1304 / -1692` | Dual Web Observatory (`M0/M1/M2 Focus`, 6 rutas `/`, `/legacy`, `/api/status`, `/api/trades`, `/api/audit`, `/health`) con sondeos muertos `companions`/`vortex-m2b`/`vortex-macro` purgados |
| [`.gitignore`](../.gitignore) | Config | `12 -> 21` | `+9 / -0` | Añade `*.bak`, `*.orig`, `*.jsonl`, `*.ndjson`, `*.tmp`, `*.pyo`, `*.pyd`, `.pytest_cache/`, `scripts/**/__pycache__/` |
| [`DOCS/INDEX.md`](./INDEX.md) | Docs | `106 -> 135` | `+36 / -7` | Actualiza Sección 1 (Registro), Sección 3 (Mapa Hexagonal V1.3) y Sección 6 (Protocolo de Ramas) sin alterar las 4 Leyes D |

### 1.3 Artefactos Purgados (Higiene de Workspace)

| Ruta Purgada | Detalle de Limpieza | Estado Post-Limpieza Verificado |
|---|---|---|
| `scripts/__pycache__/` | Eliminados `7` archivos `.pyc` (`312,501` bytes) | `0` directorios `__pycache__` bajo `scripts/` (`scripts_pycache_dirs=[]`) |
| `data_local/` | Purgadas `15` entradas de nivel superior / `241` archivos / `120,217,855` bytes (`114.65 MiB`: `par_a/`, `par_c/`, `track16_hivol/`, `track17_elliott_geom/`, `pilot*`) | Directorio `data_local/` preservado limpio y vacío (`data_local_exists=True`, `0` ítems) para artefactos `pilot72h_*` |

### 1.4 Módulos Intactos `[KEEP_CORE]` y Preservados (`0` bytes modificados vs `HEAD`)

- **Core / Crate / Config**: [`Cargo.toml`](../Cargo.toml) (`21`), [`src/lib.rs`](../src/lib.rs) (`7`), [`src/main.rs`](../src/main.rs) (`17`), [`rustfmt.toml`](../rustfmt.toml) (`4`), [`.gitattributes`](../.gitattributes) (`8`).
- **Dominio SSOT Estéril (`main`)**: [`src/domain/error.rs`](../src/domain/error.rs) (`45`), [`src/domain/types.rs`](../src/domain/types.rs) (`331`), [`src/domain/fees.rs`](../src/domain/fees.rs) (`179`), [`src/domain/ledger.rs`](../src/domain/ledger.rs) (`113`), [`src/domain/normal_dist.rs`](../src/domain/normal_dist.rs) (`217`), [`src/domain/stats.rs`](../src/domain/stats.rs) (`348`), [`src/domain/volatility.rs`](../src/domain/volatility.rs) (`137`), [`src/domain/portfolio_metrics.rs`](../src/domain/portfolio_metrics.rs) (`247`), [`src/domain/ports.rs`](../src/domain/ports.rs) (`18`).
- **Motor Causal, Infraestructura e Interfaces**: [`src/application/ablation_fifo.rs`](../src/application/ablation_fifo.rs) (`329`), [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) (`340`), [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) (`237`), [`src/application/mod.rs`](../src/application/mod.rs) (`6`), [`src/domain/signals/mod.rs`](../src/domain/signals/mod.rs) (`3`), [`src/infrastructure/live_ndjson_reader.rs`](../src/infrastructure/live_ndjson_reader.rs) (`82`), [`src/infrastructure/mod.rs`](../src/infrastructure/mod.rs) (`1`), [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) (`135`), [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) (`218`), [`src/interfaces/mod.rs`](../src/interfaces/mod.rs) (`2`).
- **Tests, Scripts y Reporte V1.1**: [`tests/adversarial_math_tests.rs`](../tests/adversarial_math_tests.rs) (`396`), [`tests/edge_cases_and_drift_tests.rs`](../tests/edge_cases_and_drift_tests.rs) (`394`), [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) (`1179`), [`scripts/run_pilot_15m.ps1`](../scripts/run_pilot_15m.ps1) (`52`), [`scripts/vortex_paper_ablation_telegram.py`](../scripts/vortex_paper_ablation_telegram.py) (`562`), [`DOCS/EXP_PAPER_LIVE_ABLATION_64U_REPORT.md`](./EXP_PAPER_LIVE_ABLATION_64U_REPORT.md) (`402`).

---

## 2. Auditoría de Invariancia Matemática y Paridad Golden (V1.2 vs V1.3)

### 2.1 Fixture Determinista Golden (`golden_v12_tape.ndjson`)

El fixture sintético determinista de Fase 0 (`golden_v12_tape.ndjson`, `20,113` bytes, SHA-256 `AFEDF1816E83C1885B2451DC1148290E15CF2695BA18F5578ED4D6635AC04805`) consta de **`115` líneas**:
- **`13` eventos `Spec`** (`12` pares operables + `BTCUSDT`),
- **`100` eventos de mercado** (`58` `BookL2`, `18` `Trade`, `1` `FundingTick`, `13` `OracleBbo`, `10` `OracleTrade`),
- **`2` líneas malformadas** (`{malformed_golden_line_1` y `not_json_golden_line_2`).

Su ejecución con `rtt_ms = 4.0` procesa `events_total = 113` (`specs_loaded = 13`, `malformed_lines = 2`) y emite **`8` pulsos (`pulses.jsonl`)** desde `ts_ns = 30,010,000,000` (`48` eventos) hasta `ts_ns = 283,000,000,000` (`111` eventos), produciendo **`32` trades cerrados (`trades.jsonl`)** que ejercitan las **7 variantes de `ExitReason`**:
- `TakeProfitSv`: `10` (`M0`: `4`, `M1`: `4`, `M2`: `2`),
- `EndOfStreamMtm`: `12` (`M0`: `4`, `M1`: `4`, `M2`: `4`),
- `IsolatedLiquidation`: `2` (`M0`: `2`),
- `DynamicStop`: `2` (`M3`: `2`),
- `SprtAbort`: `2` (`M3`: `2`),
- `Timeout180s`: `2` (`M3`: `2`),
- `TrailingMfe`: `2` (`M3`: `2`).

### 2.2 Paridad Bit-a-Bit SHA-256 (V1.2 `55eba0d` vs V1.3 `chore/v13-clean-foundation`)

| Artefacto | Bytes | Líneas | SHA-256 V1.2 | SHA-256 V1.3 | Paridad |
|---|---:|---:|---|---|---|
| `summary.json` | 12,198 | 440 | `915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D` | `915AE95D1EDEAD1E9865EFF9B0FE1C34AD9838CA4F1F0439781AF65503AB757D` | `EXACT MATCH` |
| `pulses.jsonl` | 75,493 | 8 | `A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A` | `A06F59443D71F64C0501C659295FD0675FB38613FAFF9ED0F935AC2FF3DDE30A` | `EXACT MATCH` |
| `trades.jsonl` | 11,373 | 32 | `A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6` | `A6BCABEE49F2FC5C7BD19EFEFC78EB08A6558E81B62F4589520296BECDB8B1F6` | `EXACT MATCH` |

### 2.3 Tabla Exacta de Paridad E8 por Portafolio (8 Filas `(Arm, Tier)`)

Verificado directamente en `golden_v12_summary.json` y `golden_v13_summary.json` (`global_max_abs_drift_e8 == 0`, diferencial `m1_minus_m0`, `m2_minus_m1`, `m3_minus_m1`, `m3_minus_m2` idénticos):

| Brazo | Tier | `trades_closed` | `W / L` | `wallet_e8` | `realized_net_e8` | `fees_e8` | `funding_e8` | `q_aborts` | `liq` | `veto_breakdown` (`O/H/F/B/S/I`) | `max_abs_drift_e8` |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|---:|
| `M0Gen2Sv` | `Micro64` | 5 | `2 / 3` | `5963432049` | `-436567951` | `5810026` | `200000` | 0 | 1 | `0/0/0/0/0/0` | `0` |
| `M0Gen2Sv` | `Control2000` | 5 | `2 / 3` | `186444532760` | `-13555467240` | `158883290` | `6000000` | 0 | 1 | `0/0/0/0/0/0` | `0` |
| `M1AntiLossSv` | `Micro64` | 4 | `2 / 2` | `6383852049` | `-16147951` | `4467951` | `200000` | 1 | 0 | `10/0/1/1/0/0` | `0` |
| `M1AntiLossSv` | `Control2000` | 4 | `2 / 2` | `199537612760` | `-462387240` | `117087240` | `6000000` | 3 | 0 | `10/0/1/1/0/0` | `0` |
| `M2GreenOptSv` | `Micro64` | 3 | `1 / 2` | `6385151989` | `-14848011` | `3668011` | `0` | 1 | 0 | `21/0/3/1/0/0` | `0` |
| `M2GreenOptSv` | `Control2000` | 3 | `1 / 2` | `199596107060` | `-403892940` | `93092940` | `0` | 2 | 0 | `21/0/3/1/0/0` | `0` |
| `M3AntiLossSprtBounded` | `Micro64` | 4 | `1 / 3` | `6373157339` | `-26842661` | `5162661` | `200000` | 1 | 0 | `9/0/2/1/0/0` | `0` |
| `M3AntiLossSprtBounded` | `Control2000` | 4 | `1 / 3` | `199224569900` | `-775430100` | `137930100` | `6000000` | 3 | 0 | `9/0/2/1/0/0` | `0` |

### 2.4 Trazabilidad `archivo:línea` de Cero Cambios de Ecuación

- **Constantes y 5 Capas Anti-LOSS + Imbalance Convexa**: [`src/domain/arms/common_layers.rs:L10-L108`](../src/domain/arms/common_layers.rs#L10-L108) preserva bit-a-bit `K_PERSIST_NS = 2_000_000_000`, `ESCAPE_MAKER_TIMEOUT_NS = 1_500_000_000`, `DEFAULT_SV_TP_BPS = 6.0`, `is_imbalance_penalty_veto` ($\text{req} = 0.35 \cdot (1 + 0.25(\lvert N_L - N_S\rvert - 2))$), el orden estricto `[Oracle, Hawkes, Friction, BtcGuard, SlotCap]` en `check_anti_loss_layers`, y `should_abort_resting_queue`.
- **Ecuaciones `M2_GREEN_OPT_SV` Congeladas**: [`src/domain/arms/m2_green_opt_sv.rs:L9-L71`](../src/domain/arms/m2_green_opt_sv.rs#L9-L71) mantiene `GREEN_OPT_MIN_SCORE_3F = 0.48`, `GREEN_OPT_MIN_U_BPS = 1.0`, `GREEN_OPT_MIN_BIN_TFI = 0.10`, `GREEN_OPT_TP_MIN_BPS = 10.0`, `GREEN_OPT_TP_MAX_BPS = 16.0`, `green_opt_entry_passes`, `should_abort_green_opt_queue` (5x más estricto) y `green_opt_tp_bps(sigma) = (0.60 * sigma).clamp(10.0, 16.0)`.
- **Ecuaciones `M3_ANTILOSS_SPRT_BOUNDED`**: [`src/domain/arms/m3_sprt_bounded.rs:L8-L104`](../src/domain/arms/m3_sprt_bounded.rs#L8-L104) mantiene intactos `SPRT_ABORT_BOUND = -2.20`, `SPRT_UPPER_CAP = 2.20`, `TAU_MAX_NS = 180_000_000_000`, `TRAIL_FLOOR_BPS = 4.5`, `ADVERSE_HOLD_NS = 500_000_000`, `SprtTracker::sl_dyn_bps`, `trail_stop_bps` y `evaluate`.
- **Despacho en Runtime (`ArmRuntime` & `AblationRunner`)**: [`src/application/ablation_policy.rs:L84-L122,L169-L195,L211-L269`](../src/application/ablation_policy.rs#L84-L122) sustituye únicamente los `if uses_*` por llamadas polimórficas a `self.policy` (`TpPlacementMode::UnifiedReplace` vs `PerFill`, `evaluate_active_exit`, `resolve_tp_bps`, `maybe_abort_resting_queue`, `symbol_mask().contains(sym_idx)`), y [`src/application/ablation_runner.rs:L41-L47,L132-L141,L194-L197`](../src/application/ablation_runner.rs#L41-L47) instancía en orden idéntico los brazos vía `active_arm_registry()`.

---

## 3. Auditoría de Aislamiento Modular por Brazo y Preparación M4

### 3.1 Contrato `ArmPolicy` + `ArmSpec` y Aislamiento Estático por Brazo

[`src/domain/arms/mod.rs:L79-L165`](../src/domain/arms/mod.rs#L79-L165) define `EntryVeto`, `TpPlacementMode` (`PerFill`, `UnifiedReplace`), `ExitMode` (`PassiveTp(TpPlacementMode)`, `ActiveSprtEscape`), el descriptor declarativo `ArmSpec` y el trait `ArmPolicy: Send + Sync`:

1. **`M0_GEN2_SV`** ([`src/domain/arms/m0_gen2_sv.rs:L8-L65`](../src/domain/arms/m0_gen2_sv.rs#L8-L65)): `M0_POLICY` implementa `check_slot_cap_only`, `uses_queue_abort() == false`, `PassiveTp(PerFill)` con `DEFAULT_SV_TP_BPS = 6.0`, sin salida activa.
2. **`M1_ANTILOSS_SV`** ([`src/domain/arms/m1_anti_loss_sv.rs:L10-L67`](../src/domain/arms/m1_anti_loss_sv.rs#L10-L67)): `M1_POLICY` delega entrada a `check_anti_loss_layers` y aborto en cola a `should_abort_resting_queue` (ambos en `common_layers.rs`), con `PassiveTp(PerFill)` `6.0` bps.
3. **`M2_GREEN_OPT_SV` (Campeón Congelado V1.2)** ([`src/domain/arms/m2_green_opt_sv.rs:L74-L144`](../src/domain/arms/m2_green_opt_sv.rs#L74-L144)): `M2_POLICY` permanece **congelado bit-a-bit** como benchmark inmutable: aplica `check_anti_loss_layers` + `green_opt_entry_passes` (oráculo positivo estricto $s\cdot u_{\text{bps}} \ge +1.0$, $s\cdot \text{TFI}^{\text{bin}}_{5\text{s}} \ge +0.10$, $\lvert\text{score}_{3f}\rvert \ge 0.48$), `should_abort_green_opt_queue` (5x más estricto) y `UnifiedReplace` reteniendo el `existing_tp_bps` de entrada (`[10.0, 16.0]` bps escalado por $\sigma_{60\text{s}}$).
4. **`M3_ANTILOSS_SPRT_BOUNDED`** ([`src/domain/arms/m3_sprt_bounded.rs:L107-L167`](../src/domain/arms/m3_sprt_bounded.rs#L107-L167)): `M3_POLICY` usa `ExitMode::ActiveSprtEscape` (`tp_placement_mode() == None`), comparte las 6 capas Anti-LOSS de `common_layers.rs` y evalúa `SprtTracker::evaluate` + `telemetry_sl_bps`.

Las señales y re-exportaciones legadas (`src/domain/signals/ablation_signals.rs:L1,L300-L311` y `src/domain/signals/ablation_exits.rs:L3-L13`) apuntan directamente a `common_layers` y a `m2_green_opt_sv` / `m3_sprt_bounded` con **cero duplicación SSOT**.

### 3.2 `SymbolMask(u64)` y Enchufe Sin Fricción de `M4` (18 Pares)

- **Máscara O(1) Segura contra Desbordamiento**: [`src/domain/arms/mod.rs:L14-L77`](../src/domain/arms/mod.rs#L14-L77) define `SymbolMask(u64)` con `MAX_SYMBOLS = 64`, `EMPTY = Self(0)`, `ALL_12 = Self((1u64 << 12) - 1)` (valor `Default` para paridad V1.2), `from_count(count)` con clamping seguro a `u64::MAX` cuando `count >= 64`, `with_index(sym_idx)` protegido con `sym_idx < 64` y `contains(sym_idx)` protegido con `sym_idx < Self::MAX_SYMBOLS && ((self.0 >> sym_idx) & 1) != 0`.
- **Registro Declarativo `ACTIVE_ARMS`**: [`src/domain/arms/mod.rs:L169-L179`](../src/domain/arms/mod.rs#L169-L179) centraliza `[&M0_POLICY, &M1_POLICY, &M2_POLICY, &M3_POLICY]` vía `active_arm_registry()`. Añadir un futuro brazo **`M4` sobre 18 pares** (`SymbolMask::from_count(18)`) únicamente requiere crear su módulo en `src/domain/arms/` y añadir `&M4_POLICY` a `ACTIVE_ARMS`, **sin tocar `ablation_fifo.rs`, `ablation_ledger.rs` ni `ablation_runner.rs`**.
- **Verificación de Aislamiento y M4**: [`tests/v13_foundation_isolation_tests.rs:L67-L516`](../tests/v13_foundation_isolation_tests.rs#L67-L516) demuestra:
  1. `symbol_mask_bounds_and_shift_overflow_safety`: `from_count(0/18/64/100/usize::MAX)` y `with_index`/`contains` en índices `>= 64` sin pánico ni *shift overflow*.
  2. `registry_order_and_disjoint_arm_isolation`: orden `[M0, M1, M2, M3]` y respuestas disjuntas ante oráculo tóxico, penalización convexa de desbalance, aborto en cola (`u_bps = -0.6` aborta en M2 pero no en M1) y salidas activas M3.
  3. `future_m4_18_pairs_plugin_readiness`: `MockM4Policy` (`SymbolMask::from_count(18)`) opera sobre índices `0..18` mientras `M0..M3` rechazan `12..18` en $O(1)$.

---

## 4. Verificación de Clean DDD y 4 Leyes D

### 4.1 Dirección de Dependencias e Independencia de Flags Booleanos

- **Dirección Hexagonal Estricta**: `Interfaces -> Application -> Domain <- Infrastructure`. `src/domain/` no importa `application/`, `infrastructure/` ni `interfaces/`.
- **Eliminación de Despacho Booleano en `ArmId`**: `ArmId` en [`src/domain/signals/ablation_types.rs:L32-L54`](../src/domain/signals/ablation_types.rs#L32-L54) posee **0** métodos `uses_*()`; `src/application/` (`ablation_policy.rs`, `ablation_runner.rs`, `ablation_telemetry.rs`) tiene **0** referencias a `uses_anti_loss_entry`, `uses_green_opt` o `uses_sprt_exit`.

### 4.2 Ley 3 — Conteo Completo de los `34` Archivos `src/**/*.rs`

Todos los `34` archivos fuente en `src/` cumplen `<= 350` líneas post-`cargo fmt --all` (`max = 348` en `src/domain/stats.rs`, `cli.rs = 135 <= 180`, `volatility.rs = 137 <= 250`, `portfolio_metrics.rs = 247 <= 250`):

| Archivo (`src/**/*.rs`) | Líneas | Archivo (`src/**/*.rs`) | Líneas |
|---|---:|---|---:|
| `src/lib.rs` | 7 | `src/domain/arms/m2_green_opt_sv.rs` | 144 |
| `src/main.rs` | 17 | `src/domain/arms/m3_sprt_bounded.rs` | 167 |
| `src/domain/mod.rs` | 11 | `src/domain/signals/mod.rs` | 3 |
| `src/domain/error.rs` | 45 | `src/domain/signals/ablation_exits.rs` | 13 |
| `src/domain/types.rs` | 331 | `src/domain/signals/ablation_signals.rs` | 318 |
| `src/domain/fees.rs` | 179 | `src/domain/signals/ablation_types.rs` | 277 |
| `src/domain/ledger.rs` | 113 | `src/application/mod.rs` | 6 |
| `src/domain/normal_dist.rs` | 217 | `src/application/ablation_fifo.rs` | 329 |
| `src/domain/stats.rs` | 348 | `src/application/ablation_ledger.rs` | 340 |
| `src/domain/volatility.rs` | 137 | `src/application/ablation_metrics.rs` | 237 |
| `src/domain/portfolio_metrics.rs` | 247 | `src/application/ablation_policy.rs` | 330 |
| `src/domain/ports.rs` | 18 | `src/application/ablation_runner.rs` | 311 |
| `src/domain/arms/mod.rs` | 189 | `src/application/ablation_telemetry.rs` | 207 |
| `src/domain/arms/common_layers.rs` | 109 | `src/infrastructure/mod.rs` | 1 |
| `src/domain/arms/m0_gen2_sv.rs` | 65 | `src/infrastructure/live_ndjson_reader.rs` | 82 |
| `src/domain/arms/m1_anti_loss_sv.rs` | 67 | `src/interfaces/mod.rs` | 2 |
| `src/interfaces/cli.rs` | 135 | `src/interfaces/cli_paper_live.rs` | 218 |

### 4.3 Ley 2 (`Cargo.toml`), Ley 4 (Seguridad), Visor Web y Encoding

- **`Cargo.toml`** ([`Cargo.toml:L15-L21`](../Cargo.toml#L15-L21)): estrictamente **`3` dependencias** (`thiserror = "2"`, `serde = { version = "1", features = ["derive"] }`, `serde_json = "1"`), `0` dev-dependencies.
- **Seguridad Estática en `src/` y `tests/v13_foundation_isolation_tests.rs`**: `0` `.unwrap(`, `0` `.expect(`, `0` `panic!(`, `0` `todo!(`, `0` `unimplemented!(`, y únicamente `2` ocurrencias de `unsafe` correspondientes a `#![forbid(unsafe_code)]` en [`src/lib.rs:L1`](../src/lib.rs#L1) y [`src/main.rs:L1`](../src/main.rs#L1). `tests/v13_foundation_isolation_tests.rs` tiene `0` `assert!`/`assert_eq!`/`assert_ne!` (usa `TestResult` y `check()`).
- **Limpieza del Visor Web ([`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py))**: `1491` líneas, `0` referencias a `companions`, `vortex-m2b` ni `vortex-macro` en todo `scripts/`.
  - *Observación verídica de Compuerta 6*: en modo `FINAL_SUMMARY`, [`scripts/vortex_paper_ablation_web.py:L451-L453`](../scripts/vortex_paper_ablation_web.py#L451-L453) consulta `summary.get("snapshots")` mientras `AblationSummary` en [`src/application/ablation_metrics.rs:L141`](../src/application/ablation_metrics.rs#L141) serializa `"portfolios"`, por lo que `/api/status` devuelve `portfolios_count=0` en resumen final (`golden_v13_summary.json` directo sí reporta las `8` filas de `portfolios` y `global_max_abs_drift_e8=0`). Es comportamiento preexistente heredado de `web.py` en Tokio y se deja intacto bajo la restricción de cero cambios lógicos de V1.3, quedando registrado para corrección en Prompt 0/1.
- **Encoding e Higiene**: `100%` UTF-8 sin BOM + LF puro (`\n`, `BAD_ENCODING_OR_EOL=0` en los `50` archivos fuente/script/doc/config auditados); `data_local/` vacío (`0` ítems) y `scripts/__pycache__/` purgado (`0` directorios).

---

## 5. Evidencia Determinista Cruda (Compuertas 1–6)

| Compuerta | Comando / Verificación | Exit Code | Resultado Crudo Observado |
|---|---|---:|---|
| **Gate 1 (`fmt`)** | `cargo fmt --all -- --check` | `0` | Sin diferencias de formato en todo el crate. |
| **Gate 2 (`clippy`)** | `cargo clippy --all-targets -- -D warnings` | `0` | Compilación limpia con `0` warnings en lib, bin y los 4 targets de test. |
| **Gate 3 (`tests`)** | `cargo test --all-targets` | `0` | **`32 passed, 0 failed`**: `0` unit lib/bin + `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`). |
| **Gate 4 (`Golden`)** | Paridad V1.2 vs V1.3 sobre `golden_v12_tape.ndjson` (`115` líneas) | `0` | `V12==V13 summary: True`, `pulses: True`, `trades: True` (`diff = 0`; SHA-256 `915AE95D...`, `A06F5944...`, `A6BCABEE...`), `global_max_abs_drift_e8 = 0`. |
| **Gate 5 (`4 Leyes D`)** | `python -B gate5_audit.py` + verificación UTF-8/LF final | `0` | `TOTAL_SRC_FILES=34`, `MAX_LINES=348 (src/domain/stats.rs)`, `CLI_LINES=135`, `0` tokens prohibidos, `0` hits `companions|vortex-m2b|vortex-macro`, `BAD_ENCODING_OR_EOL=0`, `data_local_items=0`, `scripts_pycache_dirs=[]`. |
| **Gate 6 (`Python/Web`)** | `py_compile` (en tempdir) + `vortex_paper_ablation_telegram.py --self-test` + `gate6_smoke.py` | `0` | `py_compile` OK en los `3` `.py`; Telegram: `SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.`; HTTP offline `200` en 6/6 rutas: `/` (`16729` B), `/legacy` (`21392` B), `/api/status` (`10165` B, `FINAL_SUMMARY`, `pulses=8`, `events_processed=113`, `trades_stored_m012=24`, `trades_skipped_m3=8`, `global_max_abs_drift_e8=0`), `/api/trades` (`9478` B, `total_matched=24`, 5 símbolos), `/api/audit` (`4853` B), `/health` (`11` B, `{"ok":true}`), `companions=False`, `GATE6_SMOKE=PASS`. |

---

## 6. Criterios Exactos de Entrada para los 5 Prompts Aislados Post-72h

1. **Prompt 0 — Auditoría Forense V1.2 Post-72h**:
   - *Entrada*: Cierre de la corrida `sniper-tokio` de 72h y recolección de artefactos `pilot72h_*` dentro de `data_local/` (gitignorado). Todo script auxiliar de análisis se escribe exclusivamente en `scripts/tools/`.
   - *Criterios*: Verificar `global_max_abs_drift_e8 == 0`, reconciliación exacta de `trades_closed` vs `realized_net_e8`, y decisión empírica frente al campeón congelado `M2_GREEN_OPT_SV` (más corrección explícita de `web.py:453` `"snapshots"` -> `"portfolios"` si se aprueba fuera de V1.3).
2. **Prompt 1 — Aislamiento de Reemplazo de `M3` (`m3_sprt_bounded.rs` -> `M3_M2Steroids_12`)**:
   - *Entrada*: Parámetros calibrados en Prompt 0 para reemplazar `M3` manteniendo a `M2_GREEN_OPT_SV` congelado como referencia.
   - *Aislamiento*: Editar únicamente `src/domain/arms/m3_sprt_bounded.rs` (y su registro/tests/docs); **cero ediciones** en `m0_gen2_sv.rs`, `m1_anti_loss_sv.rs`, `m2_green_opt_sv.rs`, `ablation_fifo.rs`, `ablation_ledger.rs` ni `ablation_runner.rs`. Exigir paridad intacta de `M0`/`M1`/`M2` sobre Golden tape, 4 Leyes D y `DRIFT == 0`.
3. **Prompt 2 — Aislamiento de Reemplazo de `M1` (`m1_anti_loss_sv.rs` -> `M1_M2Steroids_HiVol`)**:
   - *Entrada*: Prompt 1 en verde y congelado; especificación validada de la variante `HiVol` para `M1`.
   - *Aislamiento*: Editar únicamente `src/domain/arms/m1_anti_loss_sv.rs` (y tests/docs acotados); **cero ediciones** en `m0_gen2_sv.rs`, `m2_green_opt_sv.rs`, `m3_sprt_bounded.rs`, `ablation_fifo.rs`, `ablation_ledger.rs` ni `ablation_runner.rs`. Verificar paridad de `M0`/`M2`/`M3`, 4 Leyes D y `DRIFT == 0`.
4. **Prompt 3 — Enchufe de `M4` (18 Monedas vía `SymbolMask::from_count(18)` y `ACTIVE_ARMS`)**:
   - *Entrada*: Prompts 1 y 2 verdes; lista exacta de 18 símbolos (`0..18`) y especificación de `M4`.
   - *Aislamiento*: Crear el módulo `src/domain/arms/m4_*.rs` con `symbol_mask: SymbolMask::from_count(18)` y registrar `&M4_POLICY` en `ACTIVE_ARMS` (`src/domain/arms/mod.rs`), conservando `SymbolMask::ALL_12` en `M0..M3` sin reescribir `ablation_fifo.rs`, `ablation_ledger.rs` ni `ablation_runner.rs`. Validar en test que `M0..M3` rechazan índices `12..18` en $O(1)$, `4` Leyes D y `DRIFT == 0`.
5. **Prompt 4 — Integración y Despliegue Controlado 168h**:
   - *Entrada*: Prompts 0–3 completados con las `6/6` compuertas bloqueantes verdes (`cargo fmt`, `cargo clippy -D warnings`, `cargo test --all-targets`, no-regresión Golden para brazos congelados, auditoría estática 4 Leyes D + UTF-8 sin BOM/LF, smoke Python/Web/Telegram).
   - *Despliegue*: Desplegar ejecución read-only controlada de 168h en `sniper-tokio` actualizando el contador acumulado de hipótesis `m_cum_ref` y garantizando `DRIFT == 0` en cada pulso y al cierre EOF.
