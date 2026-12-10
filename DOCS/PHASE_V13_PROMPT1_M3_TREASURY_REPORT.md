# Informe Técnico Forense — PROMPT 1: Laboratorio Aislado M3 (`M3_M2Steroids12` + `src/domain/treasury.rs` Opción A+ + Poda Quirúrgica Recalibrada)

> **Rama**: `chore/v13-clean-foundation` (post `feat(v13-prompt0)`) | **Paridad Congelada `M0`/`M1`/`M2`**: **`100% EXACTA E8`** (`6/6` portafolios campo-a-campo + `24` trades `SHA256 = EFF4FE8860A884F8971BAC7B1499D85214BDEE1DAD11CF892F1BD92F62308D7D`) | **Compuertas Bloqueantes**: **`6/6 PASS`** (`39/39` tests Rust + `15/15` unit tests Python + `--self-test`) | **Arch. Inmutables / `Cargo.toml`**: **`0` cambios (`IMMUTABLE_DIFF = ''`, `3` deps, `MAX_RS = 348 <= 350`)**

---

## 1. Veredicto Ejecutivo & Cumplimiento de Guardrails

Prompt 1 convierte únicamente el brazo experimental **`M3`** en **`M3_M2_STEROIDS_12`** (`ArmId::M3M2Steroids12`, baúl `M3_M2Steroids12/`), sobre el núcleo compartido reutilizable [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs), acoplado al módulo puro de dominio Opción A+ ([`src/domain/treasury.rs`](../src/domain/treasury.rs)) y a la poda quirúrgica recalibrada 24/7 ([`src/application/ablation_pruning.rs`](../src/application/ablation_pruning.rs)), preservando intocables `M0`, `M1`, `M2`, FIFO L1 y scripts productivos:

- **Aislamiento estricto de brazos congelados (`M0`, `M1`, `M2`)**: `git diff -- src/domain/arms/m0_gen2_sv.rs src/domain/arms/m1_anti_loss_sv.rs src/domain/arms/m2_green_opt_sv.rs src/application/ablation_fifo.rs Cargo.toml scripts/live_feeder_bybit.py scripts/vortex_paper_ablation_web.py scripts/vortex_paper_ablation_telegram.py` está vacío (`0` bytes). En modo default (`64,2000` sin `--vault-dir`), los `6` portafolios de `M0`/`M1`/`M2` conservan paridad exacta `i128` E8 campo-a-campo (`wallet_e8`, `equity_mtm_e8`, `realized_net_e8`, `fees_e8`, `funding_e8`, `trades_closed`, `liquidations_count`, `queue_aborts_count`, `veto_breakdown`, `max_abs_drift_e8 = 0`) y `trades.jsonl` filtrado a `M0/M1/M2` (`24` líneas) mantiene el SHA-256 exacto `EFF4FE8860A884F8971BAC7B1499D85214BDEE1DAD11CF892F1BD92F62308D7D`.
- **Navaja de Ockham (Camino A — solo Fase 2 validado)**: Cero tope duro `3L/3S`, cero stop `-350 bps`, cero Nivel 2 agresivo (`6h/350` o `4h/300`), cero Estrategia D (`Equity Reset > 12h`), cero escalón `-10 bps @ 24h` en Nivel 1, y cero filtros NY no validados (`S_BIN <= 2.5`, aborto dimensional, clip elástico reductor).
- **Identidad contable inmutable (`drift_e8 == 0`)**: Tanto en [`TreasuryState::assert_invariants`](../src/domain/treasury.rs#L284-L299) como en [`PortfolioLedger::update_max_drift`](../src/application/ablation_ledger.rs#L105-L112) se verifican ambas identidades `i128` en cada entrada, funding, salida, liquidación y barrido: `op_wallet_e8 + vault_locked_e8 - w0_e8 == realized_net_e8` y `op_wallet_e8 == w0_e8 - deficit_e8 + compound_e8 + sinking_fund_e8 + vault_pending_e8` con `global_max_abs_drift_e8 == 0`.
- **Reutilización limpia para Prompts 2 y 3 (`0` duplicación)**: [`M2SteroidsConfig::standard_12`](../src/domain/arms/m2_steroids_core.rs#L36-L50) encapsula parámetros, filtros `check_entry`, cola Maker `should_abort_queue`, TP `10–16 bps` `resolve_tp_bps`, y banderas de hooks/tesorería/poda; Prompts 2 (`M1 HiVol`) y 3 (`M4 18p`) solo necesitan instanciar [`M2SteroidsConfig`](../src/domain/arms/m2_steroids_core.rs#L19-L31) con su respectiva `SymbolMask` y horizonte `ArmId` sin duplicar lógica en `src/`.

---

## 2. Inventario Completo `src/**/*.rs` (`43` Archivos, Techo `<= 350` L) & Archivos Modificados

Todos los `43` archivos Rust bajo `src/` cumplen estrictamente `<= 350` líneas tras `cargo fmt --all` (`MAX = 348` en `stats.rs`, `cli.rs = 135 <= 180`), `100%` UTF-8 sin BOM + LF puro (`\n`) y `0` tokens prohibidos:

| Archivo | Estado P1 | Líneas | Techo | Rol Hexagonal |
|---|---|---:|---:|---|
| [`src/domain/treasury.rs`](../src/domain/treasury.rs) | **Nuevo** | 300 | 350 | **Domain**: Tesorería pura Opción A+ (`i128` E8 exacto, 0 deps) |
| [`src/domain/arms/m2_steroids_core.rs`](../src/domain/arms/m2_steroids_core.rs) | **Nuevo** | 151 | 350 | **Domain**: Núcleo reutilizable `M2SteroidsConfig` (`M3` ahora; `M1`/`M4` en P2/P3) |
| [`src/domain/arms/m3_sprt_bounded.rs`](../src/domain/arms/m3_sprt_bounded.rs) | Modificado | 182 | 350 | **Domain**: `M3M2Steroids12Policy` (`M3_POLICY`) + preserva `SprtTracker` |
| [`src/domain/arms/common_layers.rs`](../src/domain/arms/common_layers.rs) | Modificado | 137 | 350 | **Domain**: Mantiene `M0..M2` intactos; agrega `is_imbalance_veto_v13` |
| [`src/domain/arms/mod.rs`](../src/domain/arms/mod.rs) | Modificado | 224 | 350 | **Domain**: Hooks `uses_treasury_option_a_plus`, `uses_surgical_pruning_v13`, `"M3_M2Steroids12"` |
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Modificado | 346 | 350 | **Domain**: `ArmId::M3M2Steroids12`, `ExitReason::{PruneAntiStub, PruneEmergency}` |
| [`src/domain/mod.rs`](../src/domain/mod.rs) | Modificado | 12 | 350 | **Domain**: Exporta `pub mod treasury;` |
| [`src/application/ablation_pruning.rs`](../src/application/ablation_pruning.rs) | **Nuevo** | 341 | 350 | **Application**: Motor 24/7 Poda Quirúrgica Niveles 0, 1 y 2 (`1 a 1`) |
| [`src/application/ablation_forensics.rs`](../src/application/ablation_forensics.rs) | **Nuevo** | 310 | 350 | **Application**: `PruneRule`, `PruningTracker`, `PruneEvent`, forense por trade |
| [`src/application/ablation_hooks.rs`](../src/application/ablation_hooks.rs) | Modificado | 215 | 350 | **Application**: Hooks V1.3 (TP funding, cancel residual en cierre, piso `0.50`) |
| [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) | Modificado | 340 | 350 | **Application**: `TreasuryState` integrado en flujos y `try_sweep_vault` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Modificado | 347 | 350 | **Application**: Métricas de cierre y construcción `AblationSummary` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Modificado | 337 | 350 | **Application**: `ArmRuntime` con `enable_treasury(None)`, `PruningTracker` y `run_pruning` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Modificado | 338 | 350 | **Application**: Disparo `run_pruning`, `sweep_arm_and_log` y registro `events.jsonl` |
| [`src/application/ablation_telemetry.rs`](../src/application/ablation_telemetry.rs) | Modificado | 329 | 350 | **Application**: Registro `ClosedTradeRecord`, helpers JSONL atómicos |
| [`src/application/ablation_vault.rs`](../src/application/ablation_vault.rs) | Modificado | 318 | 350 | **Application**: `on_vault_sweep`, `on_prune_action`, aislamiento `0` cruce |
| [`src/application/ablation_vault_summary.rs`](../src/application/ablation_vault_summary.rs) | **Nuevo** | 326 | 350 | **Application**: `VaultArmSummary`, `VaultTreasuryTierSummary`, `sweep_arm_and_log` |
| [`src/application/ablation_vault_types.rs`](../src/application/ablation_vault_types.rs) | Modificado | 298 | 350 | **Application**: `VaultEventRecord::{VaultSweep, PruneAction}` + campos reales Opción A+ |
| [`src/application/mod.rs`](../src/application/mod.rs) | Modificado | 13 | 350 | **Application**: Exporta módulos `ablation_forensics`, `ablation_pruning`, `ablation_vault_summary` |
| Resto de `src/` (24 archivos intactos, max `stats.rs = 348`, `cli.rs = 135`) | Intacto | 1–348 | 350 | `ablation_fifo.rs` (343), `m0_gen2_sv.rs` (65), `m1_anti_loss_sv.rs` (67), `m2_green_opt_sv.rs` (144), `cli.rs` (135), etc. |
| [`tests/v13_prompt1_m3_treasury_tests.rs`](../tests/v13_prompt1_m3_treasury_tests.rs) | **Nuevo** | 1,737 | N/A | **Tests**: 4 suites integrales (`treasury`, `pruning`, `C01`, `golden parity + 5-tier vaults`) |
| `tests/{paper_live_ablation,v13_foundation_isolation,v13_prompt0_infra}_tests.rs` | Modificado | 1,552 / 521 / 1,942 | N/A | **Tests**: Renombrado `ArmId::M3M2Steroids12` (`0` aserciones relajadas) |

---

## 3. Evidencia Arquitectónica `Requisito -> file:line`

### 3.1 Tesorería Pura Opción A+ (`src/domain/treasury.rs`)

- **Escala discreta proporcional (`1.0% * W_0`) y umbrales dinámicos**: [`TreasuryConfig::option_a_plus`](../src/domain/treasury.rs#L43-L50) fija `min_sweep_lot_e8 = w0_e8 / 100` (`$0.64` en `$64`, `$2.00` en `$200`, `$5.00` en `$500`, `$10.00` en `$1,000`, `$20.00` en `$2,000`); [`w_op_e8`](../src/domain/treasury.rs#L112-L114), [`b_mid_e8`](../src/domain/treasury.rs#L118-L120) (`1.25%`), [`b_max_e8`](../src/domain/treasury.rs#L124-L126) (`2.50%`) y [`effective_clip_e8`](../src/domain/treasury.rs#L130-L132) (`w_op_e8 * 21 / 64`) operan en `i128` exacto con soporte opcional `w_cap_e8` (`None` en piloto 168h, `Some` en Fase 3).
- **Waterfall exacto + HWM + Cascada de pérdidas**: [`TreasuryState::on_realized_pnl`](../src/domain/treasury.rs#L180-L249) absorbe `delta_e8 < 0` estrictamente en orden `sinking_fund_e8 -> vault_pending_e8 -> compound_e8 -> deficit_e8` sin tocar jamás el `vault_locked_e8` irreversible ([L184-L197](../src/domain/treasury.rs#L184-L197)). Con `delta_e8 > 0`, amortiza `100%` de `deficit_e8` hasta recuperar `W_0` ([L199-L204](../src/domain/treasury.rs#L199-L204)), luego llena `Step 1` (`100% -> SF` hasta `B_mid`, [L207-L211](../src/domain/treasury.rs#L207-L211)), `Step 2` (`50% SF / 35% VP / 15% Comp` hasta `B_max` conservando restos enteros `<= 2 E8`, [L212-L234](../src/domain/treasury.rs#L212-L234)) y `Step 3` (`Payback 50/50`, `HouseMoney 35/65`, `FifoCap 100/0`, [L235-L248](../src/domain/treasury.rs#L235-L248)).
- **Compuerta MTM segura e invariantes**: [`try_sweep_vault`](../src/domain/treasury.rs#L252-L280) bloquea barridos si `deficit_e8 > 0 || op_wallet_e8 < w0_e8 || vault_pending_e8 <= 0`, exige `avail = (op_wallet_e8 + upnl_open_e8 - w_op_e8()).max(0)` y exige `transfer >= min_sweep_lot_e8`. [`PortfolioLedger::try_sweep_vault`](../src/application/ablation_ledger.rs#L113-L127) y [`sweep_arm_and_log`](../src/application/ablation_vault_summary.rs) debitan `ev.amount_e8` de `wallet_e8`, registran `VaultEventRecord::VaultSweep` y verifican `drift == 0`.

### 3.2 Núcleo Reutilizable `M2 con Esteroides`, Fix `C01` y Brazo `M3_M2Steroids12`

- **Fix `C01` + Tope Direccional Holgado**: [`is_imbalance_veto_v13`](../src/domain/arms/common_layers.rs#L28-L46) veta con `Some(false)` solo cuando `same_side_count >= 5` o `side_imbalance + 1 > 4` (`V13_MAX_SAME_SIDE_SLOTS = 5`, `V13_MAX_DIR_IMBALANCE = 4`), permitiendo `3L` y `4L` sin la regresión `3L/3S`; desde `side_imbalance >= 3`, [`is_imbalance_veto_v13`](../src/domain/arms/common_layers.rs#L38-L44) exige `score_abs >= 0.48 * (1.0 + 0.20 * d_s)` (`V13_IMBALANCE_BASE_SCORE = 0.48`, `V13_IMBALANCE_STEP_SLOPE = 0.20`), cerrando el residuo `C01` (`0.35 -> 0.48`). El helper heredado [`is_imbalance_penalty_veto`](../src/domain/arms/common_layers.rs#L50-L58) permanece intacto para `M1` y `M2`.
- **Núcleo compartido + Arm `M3`**: [`M2SteroidsConfig::standard_12`](../src/domain/arms/m2_steroids_core.rs#L36-L50) hereda las compuertas estrictas de `M2_GREEN_OPT_SV` (`|score_3f| >= 0.48`, `u_bin >= +1.0 bps`, `TFI_bin >= +0.10`, aborto en cola 5x estricto, TP `10–16 bps` `UnifiedReplace`), e integra [`M3M2Steroids12Policy`](../src/domain/arms/m3_sprt_bounded.rs#L107-L182) con `funding_indexed_tp = true`, `cancel_resting_entry_on_close = true`, `min_entry_clip_ratio = 0.50`, `uses_treasury_option_a_plus = true`, `uses_surgical_pruning_v13 = true` y `vault_dir_name() == "M3_M2Steroids12"` ([`src/domain/arms/mod.rs:L197`](../src/domain/arms/mod.rs#L197)).

### 3.3 Poda Quirúrgica Recalibrada 24/7 (`src/application/ablation_pruning.rs`)

Ejecutada únicamente cuando `policy.uses_surgical_pruning_v13()` (`true` solo en `M3`), en cada evento de libro, trade o funding (`src/application/ablation_runner.rs:L267-L276`):

- **Nivel 0 — *Anti-Stub* ([L151-L156, L181-L235](../src/application/ablation_pruning.rs#L181-L235))**: Si `fill_ratio < 0.15`, `age > 30 min` (`1_800_000_000_000 ns`) y `cost_e8 <= 0.15 * ref_avg_win_e8` (donde `ref_avg_win_e8` usa `sum_wins / wins` o `effective_clip * 8 / 10_000`), cancela el TP vigente, coloca salida `PostOnly` al BBO (`maker_bbo_evict`) y tras `60 s` (`STUB_MAKER_EVICT_TIMEOUT_NS`) liquida vía `WireAction::TakerClose` con `ExitReason::PruneAntiStub` y `PruneRule::AntiStub`.
- **Nivel 1 — *Breakeven-Decay* Pasivo desde `8 h` ([L236-L267](../src/application/ablation_pruning.rs#L236-L267))**: Si `age > 8 h` (`28_800_000_000_000 ns`) y `mae_bps > 120.0`, recalcula el TP pasivo exactamente a `+4.0 bps + accrued_funding` cuantizado al tick (`ceil` Long / `floor` Short) solo cuando acerca el TP al mercado, sin escalón negativo `-10 bps @ 24 h`.
- **Nivel 2 — Emergencia `1 a 1` Financiada por `sinking_fund_e8` ([L270-L339](../src/application/ablation_pruning.rs#L270-L339))**: Requiere cooldown `>= 15 min` (`900 s`), `net_e8 - cost_e8 > 0`, `cost_e8 <= sf_e8` y `(dist_liq_pct <= 10.0) || (mae_bps >= 600.0 && age >= 24 h)`. Entre las candidatas elegibles selecciona **estrictamente 1** —la de menor `dist_liq_pct`— y ejecuta `TakerClose` con `ExitReason::PruneEmergency` / `PruneRule::Emergency`.

---

## 4. Tablas de Paridad Exacta (`M0`/`M1`/`M2`) & Baúl Multi-Escala `M3`

### 4.1 Paridad Congelada `M0`/`M1`/`M2` en Modo Default (`golden_v12_tape.ndjson`, `64,2000`, sin `--vault-dir`)

Comparación exacta campo-a-campo contra el baseline capturado de Prompt 0 + SHA-256 del subconjunto congelado (`24` líneas de `M0Gen2Sv`, `M1AntiLossSv`, `M2GreenOptSv` en `trades.jsonl`):

| Arm | Tier | `wallet_e8` (= `equity_mtm_e8`) | `realized_net_e8` | `fees_e8` | `funding_e8` | `trades` / `liq` / `q_abort` | `vetoes` | `drift` | Estado |
|---|---|---:|---:|---:|---:|---|---:|---:|---|
| `M0Gen2Sv` | `Micro64` | `5963432049` | `-436567951` | `5810026` | `200000` | `5` / `1` / `0` | `0` | `0` | **EXACT MATCH** |
| `M0Gen2Sv` | `Control2000` | `186444532760` | `-13555467240` | `158883290` | `6000000` | `5` / `1` / `0` | `0` | `0` | **EXACT MATCH** |
| `M1AntiLossSv` | `Micro64` | `6383852049` | `-16147951` | `4467951` | `200000` | `4` / `0` / `1` | `12` (`10,0,1,1,0`) | `0` | **EXACT MATCH** |
| `M1AntiLossSv` | `Control2000` | `199537612760` | `-462387240` | `117087240` | `6000000` | `4` / `0` / `3` | `12` (`10,0,1,1,0`) | `0` | **EXACT MATCH** |
| `M2GreenOptSv` | `Micro64` | `6385151989` | `-14848011` | `3668011` | `0` | `3` / `0` / `1` | `25` (`21,0,3,1,0`) | `0` | **EXACT MATCH** |
| `M2GreenOptSv` | `Control2000` | `199596107060` | `-403892940` | `93092940` | `0` | `3` / `0` / `2` | `25` (`21,0,3,1,0`) | `0` | **EXACT MATCH** |

- **`trades.jsonl` congelado (`M0/M1/M2`, `24` líneas)**: `SHA256 = EFF4FE8860A884F8971BAC7B1499D85214BDEE1DAD11CF892F1BD92F62308D7D` (**`PARITY=100%`**).

### 4.2 Identidad Contable `M3_M2Steroids12` en `5` Escalas con `--vault-dir` (`20` Portafolios, `drift == 0`)

| Tier | `W_0` (E8) | `op_wallet_e8` | `vault_locked_e8` | `deficit_e8` | `realized_net_e8` | `effective_clip_e8` | `phase` | `op + locked - W_0 == net` | `drift` |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| `Micro64` | `6400000000` | `6385151989` | `0` | `14848011` | `-14848011` | `2100000000` | `Payback` | `-14848011 == -14848011` | `0` |
| `Tier200` | `20000000000` | `19954047005` | `0` | `45952995` | `-45952995` | `6562500000` | `Payback` | `-45952995 == -45952995` | `0` |
| `Tier500` | `50000000000` | `49881936536` | `0` | `118063464` | `-118063464` | `16406250000` | `Payback` | `-118063464 == -118063464` | `0` |
| `Tier1000` | `100000000000` | `99767212900` | `0` | `232787100` | `-232787100` | `32812500000` | `Payback` | `-232787100 == -232787100` | `0` |
| `Control2000` | `200000000000` | `199596107060` | `0` | `403892940` | `-403892940` | `65625000000` | `Payback` | `-403892940 == -403892940` | `0` |

*(Los baúles aislados `['M0_Gen2Sv', 'M1_AntiLossSv', 'M2_GreenOptSv', 'M3_M2Steroids12']` cerraron con `20` portafolios en `summary_all.json` / `latest_state.json`, `GLOBAL_DRIFT = 0` y `M3_VAULT_ISOLATION = 0_CROSS_CONTAMINATION` en `trades.jsonl`, `events.jsonl` y `regime_1m.jsonl`.)*

---

## 5. Resultados Crudos de las 6 Compuertas Bloqueantes

| Compuerta | Comando Ejecutado | Exit | Evidencia Cruda Observada |
|---|---|---:|---|
| **Gate 1 (`fmt`)** | `cargo fmt --all -- --check` | `0` | Exit `0`, cero diferencias de formato en todo el crate |
| **Gate 2 (`clippy`)** | `cargo clippy --all-targets -- -D warnings` | `0` | Exit `0`, `0` warnings con `--all-targets -D warnings` |
| **Gate 3 (`test`)** | `cargo test --all-targets` | `0` | **`39 passed, 0 failed, 0 ignored`**: `11` (`adversarial_math_tests`) + `6` (`edge_cases_and_drift_tests`) + `12` (`paper_live_ablation_tests`) + `3` (`v13_foundation_isolation_tests`) + `3` (`v13_prompt0_infra_tests`) + `4` (`v13_prompt1_m3_treasury_tests`: `m3_c01_imbalance_and_loose_cap`, `treasury_option_a_plus_exact_waterfall_and_hwm`, `surgical_pruning_levels_0_1_2_exact_rules`, `golden_parity_frozen_m0_m1_m2_and_m3_5tiers_vaults`) |
| **Gate 4 (`Golden + Vaults`)** | `vortex-alfa.exe paper-live-ablation` default + `--tiers 64,200,500,1000,2000 --vault-dir` | `0` | `6/6` portafolios congelados `M0/M1/M2` idénticos E8 + `FROZEN_TRADES_LINES=24 SHA256=EFF4FE88...` + `20` portafolios / `4` baúles / `0` cruce / `GLOBAL_DRIFT=0` |
| **Gate 5 (`4 Leyes D + Hygiene`)** | Auditoría Python `-B` stdin (`src/`, `Cargo.toml`, `git diff`, UTF-8/LF, `__pycache__`) | `0` | `SRC_FILES=43`, `MAX_LINES=348` (`stats.rs`), `CLI_LINES=135`, `FORBIDDEN=0`, `CARGO_TOML=OK_3_DEPS_0_DEV_DEPS`, `ALL_REPO_FILES_UTF8_LF_VERIFIED=70`, `PYCACHE_COUNT=0`, `IMMUTABLE_FILES_CLEAN=8` |
| **Gate 6 (`Python`)** | `py_compile` + `unittest` + `--self-test` (`python -B`) | `0` | `py_compile` exit `0`, `test_py_c02_c03_fixes.py` (`Ran 7 tests in 0.499s — OK`), `test_record_raw_tape.py` (`Ran 8 tests in 4.092s — OK`), `vortex_paper_ablation_telegram.py --self-test` (`SELF-TEST PASS: 5 messages verified, 0 duplicates, 0 network calls.`) |

---

## 6. Estado del Working Tree (Listo para Commit)

Todos los cambios permanecen limpios en disco sin `commit` ejecutado, listos para `feat(v13-prompt1): implement M3_M2Steroids12, pure Option A+ treasury, and recalibrated surgical pruning` y para reutilizar `M2SteroidsConfig` + `TreasuryState` + `ablation_pruning` directamente en **Prompt 2 (`M1 HiVol`)** y **Prompt 3 (`M4 18p`)**.
