# Informe Forense de Parche de Supervivencia — VORTEX-ALFA-3 V1.3.1

> **Veredicto de Liberación**: **`GO — CERTIFICADO LOCAL`** | **Rama**: `chore/v13-clean-foundation` (post Prompt 5 GO) | **Commit Propuesto**: `fix(v13.1): decouple PruneEmergency from SinkingFund, add per-symbol cooldown, fix PruneAntiStub, and raise SF cap to 3.50%` | **Compuertas Bloqueantes**: **`6/6 PASS`** | **Rust**: `53/53` tests (`47` previos + `6` adversarios V1.3.1), `0` warnings, `MAX_RS = 349 <= 350`, `3` deps (`0` dev-deps) | **Golden Parity**: `SHA-256 = C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4`, `drift_e8 = 0` | **Cert A `90 min`**: `7,546,414` ev @ `116,969.7 ev/s`, `7.23 MiB` RSS pico, `25` portafolios, `15/15` Opción A+, `global_max_abs_drift_e8 = 0` | **Python & TG**: `21/21` `py_compile`, `38/38` unittest, `--self-test` PASS | **Inmutables**: `git diff` vacío (`0` bytes)

---

## 1. Inventario de Archivos Modificados/Creados, Límites Ley 3 & Auditoría de Inmutables

### 1.1 Archivos del Parche V1.3.1 (`src/`, `tests/`, `DOCS/`)

| Archivo | Estado | Líneas | Techo Ley 3 | Rol en V1.3.1 |
|---|---|---:|---:|---|
| [`src/domain/treasury.rs`](../src/domain/treasury.rs) | Modificado | `303` | `<= 350` | Eleva `SINKING_FUND_MID_BPS` (`175` = `1.75%`) y `SINKING_FUND_MAX_BPS` (`350` = `3.50%`) en `b_mid_e8` / `b_max_e8` (Requisito 4) |
| [`src/application/ablation_pruning_state.rs`](../src/application/ablation_pruning_state.rs) | **Nuevo** | `225` | `<= 350` | Constantes/tipos de poda, `[i64; 64]` `emergency_cooldown_until_ns` (`1,800 s`), `total_entry_qty_e8`, `pos_total_fill_ratio`, `on_entry_fill` (Requisitos 2 y 3 + Ley 3) |
| [`src/application/ablation_pruning.rs`](../src/application/ablation_pruning.rs) | Modificado | `315` | `<= 350` | Desdobla Nivel 2 en 2A incondicional (`emergency_taker_close`) y 2B crónico (`chronic_taker_close`), corrige Nivel 0 `PruneAntiStub` (Requisitos 1, 2 y 3) |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Modificado | `341` | `<= 350` | Limpieza `on_entry_fill`, `has_exit_activity` y veto de cooldown `30 min` por `sym_idx` en `try_entry_signal` (solo `M1/M3/M4`) |
| [`src/application/ablation_forensics.rs`](../src/application/ablation_forensics.rs) | Modificado | `270` | `<= 350` | Re-exporta `PruneRule`, `PositionPruneState`, `PruneEvent`, `PruningTracker` desde `ablation_pruning_state.rs` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Modificado | `336` | `<= 350` | Pasa `&self.spec_reg` a `arm.run_pruning(...)` para indexación O(1) de cooldown por `sym_idx` |
| [`src/application/mod.rs`](../src/application/mod.rs) | Modificado | `15` | `<= 350` | Registra `pub mod ablation_pruning_state;` |
| [`tests/v13_prompt1_m3_treasury_tests.rs`](../tests/v13_prompt1_m3_treasury_tests.rs) | Modificado | `1,737` | N/A (`tests/`) | Actualiza aserciones unitarias de `1.25% / 2.50%` a `1.75% / 3.50%` en `treasury_option_a_plus_exact_waterfall_and_hwm` |
| [`tests/v13_1_survival_hotfix_tests.rs`](../tests/v13_1_survival_hotfix_tests.rs) | **Nuevo** | `1,211` | N/A (`tests/`) | Batería adversaria determinista Tests 1–6 (5 tiers, doble emergencia, 2B candados, cooldown `1,800 s`, repro `PruneAntiStub`, SF `3.50%`) |
| [`DOCS/PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md`](./PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md) | **Nuevo** | — | N/A (`DOCS/`) | Informe forense completo de V1.3.1 |
| [`DOCS/INDEX.md`](./INDEX.md) | Modificado | — | N/A (`DOCS/`) | Registra V1.3.1, `ablation_pruning_state.rs` y `v13_1_survival_hotfix_tests.rs` |

### 1.2 Verificación de Inmutables (`git diff` vacío obligatorio)

- `Cargo.toml` (`3` deps: `thiserror`, `serde`, `serde_json`, `0` dev-deps): **`0` bytes diff**.
- `src/domain/arms/m0_gen2_sv.rs`: **`0` bytes diff** (`65` líneas).
- `src/domain/arms/m2_green_opt_sv.rs`: **`0` bytes diff** (`144` líneas).
- `src/application/ablation_fifo.rs`: **`0` bytes diff** (`343` líneas).
- `scripts/live_feeder_bybit.py`, `scripts/vortex_paper_ablation_web.py`, `scripts/web_observatory/*`, `scripts/vortex_paper_ablation_telegram.py`: **`0` bytes diff**.
- Techos estrictos Ley 3 verificados: `MAX_RS = 349 <= 350` (`src/domain/signals/ablation_types.rs`), `cli.rs = 135 <= 180`, `universes.rs = 110 <= 120`, `volatility.rs = 137 <= 250`, `portfolio_metrics.rs = 247 <= 250`.

---

## 2. Causa Raíz Forense (`file:line`) de `PruneEmergency` y `PruneAntiStub`

### 2.1 Bloqueo Mortal de `PruneEmergency` (Nivel 2 Pre-V1.3.1)

1. **Acoplamiento en `src/application/ablation_pruning.rs` (pre-parche L270–312)**:
   - Tanto la evacuación de supervivencia (`dist_liq <= 10.0%`) como la higiene crónica (`mae_bps >= 600.0 && age_ns >= 86_400s`) compartían la misma condición compuesta `trig`, protegida por:
     - `cool_ok` (`last_emergency_prune_ns` global de `900 s`),
     - `ctx.ledger.treasury.is_some()`,
     - `cost_e8 <= sf_e8`,
     - `net_e8.saturating_sub(cost_e8) > 0`,
     - selección única `1 a 1` (`best` por menor `dist_liq`).
2. **Desajuste físico con el tamaño del clip y techo `B_max = 2.50%` (`src/domain/treasury.rs:122-126` pre-parche)**:
   - Para un clip completo `21/64 * W_op = 32.8125% W_op` con apalancamiento `5x`, el coste Taker al cruzar `dist_liq = 10.0%` alcanza `~3.115%–3.22% W_op`, superando el antiguo tope `B_max = 2.50% W_op`. Todo fill `> 80.2%` quedaba bloqueado en `cost_e8 <= sf_e8`, provocando liquidaciones evitables (`6.5625% W_op`) y bloqueos entre símbolos por el cooldown global.
3. **Ausencia de cooldown post-evacuación por símbolo**:
   - Tras cerrar un símbolo por `PruneEmergency`, `try_entry_signal` en `src/application/ablation_policy.rs:285-308` permitía re-entrar inmediatamente en el mismo pico adverso (p. ej. `+4 s` en `EDENUSDT Tier200`).

### 2.2 Bug de `PruneAntiStub` en Posiciones Grandes NO-Stub (Nivel 0 Pre-V1.3.1)

1. **Defecto primario (`src/application/ablation_pruning.rs:166-167, 215-235` pre-parche en interacción con `ablation_ledger.rs:250-268`, `ablation_runner.rs:247-274`, `ablation_telemetry.rs:148-208` y `ablation_forensics.rs:211-217`)**:
   - `ablation_pruning.rs:166` calculaba `f_not = InstrumentSpecE8::notional_e8(p.entry_px_e8, p.qty_e8)` usando **únicamente** la cantidad abierta remanente `p.qty_e8`, ignorando `p.partial_exit.closed_qty_e8`.
   - Cuando una posición grande (`$331.93` en `Tier1000`, `$447.29` en `Control2000`, `$80.75` en `EDENUSDT`) superaba `30 min` (`age_ns > STUB_MIN_AGE_NS`) y recibía un **fill parcial de TakeProfit** (`ablation_ledger.rs:258`: `pos.qty_e8 -= actual`, `pos.partial_exit.record_partial(...)`) dejando `< 15%` remanente en `p.qty_e8`, `ablation_runner.rs:269` invocaba `arm.run_pruning(...)` en ese mismo evento.
   - Al estar en ganancia (`+15.9/+17.8 bps`), `upnl_e8 > 0` producía `cost_e8 = (-upnl_e8).max(0) = 0 <= max_stub_cost`. Con `fr < 0.15` (medido sobre el remanente `< 15%`) y `age_ns > 1_800 s`, Nivel 0 armaba `maker_bbo_evict` con `ExitReason::PruneAntiStub` sobre la cola remanente.
   - Al cerrarse esa cola, `build_ledger_close` (`ablation_telemetry.rs:148, 208`) recomponía la cantidad total `qty_e8 = acc.closed_qty_e8 + p.qty_e8` (restaurando `$331.93`/`$447.29`/`$80.75` y `+15.9/+17.8 bps`) pero estampando todo el trade con el `reason` del último fill (`ExitReason::PruneAntiStub`), y `finalize_close` (`ablation_forensics.rs:211-217`) registraba `fill_ratio >> 0.15` y `is_stub_fill = false`.
2. **Defecto secundario (`ablation_pruning.rs:181-214` pre-parche & `ablation_policy.rs:90-105`)**:
   - Si un stub genuino armaba `st.stub_evict_start_ns` y durante la ventana de RTT recibía un fill de entrada adicional elevando la posición a `>= 15%`, ni `ablation_policy.rs:fills` limpiaba `stub_evict_start_ns` ni `ablation_pruning.rs:181` revalidaba `fr < STUB_FILL_RATIO_MAX` antes de disparar `TakerClose { reason: ExitReason::PruneAntiStub }`.
3. **Defecto terciario de frontera (`ablation_policy.rs:92-95, 293-298`)**:
   - Al abrir un nuevo trade (`first == true`), faltaba una limpieza defensiva explícita de `self.pruning` y `self.taker_sent` para ese símbolo, y `try_entry_signal` en brazos V1.3 no comprobaba `!self.fifo.has_exit_activity(&s.symbol)`.

### 2.3 Remediación Implementada en V1.3.1

- **Nivel 2A incondicional (`src/application/ablation_pruning.rs:154-171`)**: evalúa `vals.4 <= EMERGENCY_MAX_DIST_LIQ_PCT` (`<= 10.0%`) **primero**, sin compuerta de SF, sin `realized_net > 0`, sin límite `1 a 1` ni cooldown global de `15 min`, ordenado determinísticamente por `(dist_liq_pct, symbol)`, emitiendo `action = "emergency_taker_close"` (`ExitReason::PruneEmergency`, `PruneRule::Emergency`).
- **Nivel 2B crónico (`src/application/ablation_pruning.rs:284-313`)**: evalúa `mae_bps >= 600.0 && age_ns >= 86_400 s` manteniendo `cost_e8 <= sf_e8`, `net_e8 - cost_e8 > 0`, regla `1 a 1` y cooldown global `EMERGENCY_COOLDOWN_NS = 900 s`, emitiendo `action = "chronic_taker_close"` (`ExitReason::PruneEmergency`, `PruneRule::Emergency`).
- **Cooldown por símbolo en `[i64; 64]` (`src/application/ablation_pruning_state.rs:56-130`, `ablation_pruning.rs:116-120`, `ablation_policy.rs:292-310`)**: `emergency_cooldown_until_ns[sym_idx] = ts_ns.saturating_add(1_800_000_000_000)` en event-time puro; veta nuevas entradas en `try_entry_signal` cuando `ts_ns < emergency_cooldown_until_ns[sym_idx]` solo si `uses_surgical_pruning_v13()`.
- **Fix completo `PruneAntiStub` (`ablation_pruning_state.rs:98-113, 163-180`, `ablation_pruning.rs:186-249`, `ablation_policy.rs:93-95`)**: usa `total_entry_qty_e8(p) = p.qty_e8 + p.partial_exit.closed_qty_e8` contra `eff_clip = ctx.ledger.effective_clip_e8()`, exige `p.partial_exit.closed_qty_e8 == 0` al armar Nivel 0, desarma y cancela `PruneAntiStub` si `fr >= 0.15` mientras espera `60 s` o ante un nuevo fill de entrada, y limpia `pruning`/`taker_sent` en `first` fill de entrada y al cierre.

---

## 3. Auditoría Matemática (`LaTeX` → `file:line`)

1. **Tamaño de clip efectivo e impacto de liquidación vs evacuación Nivel 2A** (`src/domain/treasury.rs:133-135`, `src/domain/signals/ablation_types.rs:26-29`):
   $$C_0 = \left\lfloor \frac{21}{64} W_{\text{op}} \right\rfloor = 32.8125\%\,W_{\text{op}}, \qquad \text{Liq}_{5\times} = \frac{1}{5} C_0 = 6.5625\%\,W_{\text{op}}$$
   Con `LIQUIDATION_ADVERSE_BPS = -1944.5 bps` (`19.445%`), al cruzar `dist_liq_pct <= 10.0%` (`MAE >= 9.445%` + `0.05%` Taker fee):
   $$\text{Cost}_{\text{2A, max}} = 32.8125\% \times 9.495\% = 3.1155\%\,W_{\text{op}} \quad (\approx 3.22\%\,W_{\text{op}}\text{ con gap})$$
2. **Nuevo colchón Sinking Fund Opción A+** (`src/domain/treasury.rs:5-6, 121-129`):
   $$B_{\text{mid}} = \left\lfloor \frac{175 \cdot W_{\text{op}}}{10\,000} \right\rfloor = 1.75\%\,W_{\text{op}}, \qquad B_{\max} = \left\lfloor \frac{350 \cdot W_{\text{op}}}{10\,000} \right\rfloor = 3.50\%\,W_{\text{op}} > 3.22\%\,W_{\text{op}}$$
   Un SF lleno absorbe `1` emergencia `100%`-fill íntegra dejando `~0.28% W_op` sin morder `vault_pending_e8`, `compound_e8` ni `vault_locked_e8`.
3. **Conservación exacta en `i128` E8 e inmutabilidad de `vault_locked_e8`** (`src/domain/treasury.rs:180-299`, `src/application/ablation_ledger.rs:101-112`):
   $$\text{op\_wallet\_e8} + \text{vault\_locked\_e8} - w_{0,\text{e8}} \equiv \text{realized\_net\_e8} \qquad (\text{drift\_e8} = 0)$$
   $$\text{op\_wallet\_e8} \equiv w_{0,\text{e8}} - \text{deficit\_e8} + \text{compound\_e8} + \text{sinking\_fund\_e8} + \text{vault\_pending\_e8}$$
   Toda pérdida pasa por la cascada `sinking_fund_e8 -> vault_pending_e8 -> compound_e8 -> deficit_e8`; si `op_wallet_e8 < w0_e8` o `deficit_e8 > 0`, `try_sweep_vault` congela los barridos (`src/domain/treasury.rs:258`).
4. **Predicados Nivel 2A vs Nivel 2B** (`src/application/ablation_pruning.rs:154-171, 284-313`):
   - **Nivel 2A**: $\text{dist\_liq\_pct} \le 10.0\%$ (incondicional, paralelo entre símbolos, arma `emergency_cooldown_until_ns[sym_idx] = ts_ns + 1.8 \times 10^{12}\text{ ns}`).
   - **Nivel 2B**: $\text{age\_secs} \ge 86\,400 \land \text{mae\_bps} \ge 600.0 \land \text{cost\_e8} \le \text{sf\_e8} \land (\text{realized\_net\_e8} - \text{cost\_e8}) > 0 \land \Delta t_{\text{emg}} \ge 900\text{ s}$ (`1 a 1` por menor `dist_liq_pct`).
5. **Invariante `PruneAntiStub` Nivel 0** (`src/application/ablation_pruning_state.rs:163-180`, `ablation_pruning.rs:186-249`):
   $$q_{\text{tot}} = q_{\text{open}} + q_{\text{closed\_partial}}, \qquad r_{\text{fill}} = \min\!\left(1, \frac{\lfloor p_{\text{entry}} \cdot q_{\text{tot}} / 10^8 \rfloor}{\text{effective\_clip\_e8}}\right)$$
   Nivel 0 solo arma si $q_{\text{closed\_partial}} = 0 \land r_{\text{fill}} < 0.15 \land \text{age} > 1\,800\text{ s} \land \text{cost\_e8} \le \lfloor 0.15 \cdot \overline{W} \rfloor$, y se desarma si $r_{\text{fill}} \ge 0.15$.

---

## 4. Vectores Numéricos de Verificación (Entrada / Esperado / Real)

| Vector / Test (`tests/v13_1_survival_hotfix_tests.rs`) | Entrada | Esperado | Real Observado | Estado |
|---|---|---|---|---|
| **Test 1A (5/5 Tiers `SF=0`, `net<0`)** | `M1/M3/M4` × `{64,200,500,1000,2000}`, `100%` fill `DOGEUSDT`, `-950 bps` (`dist_liq = 9.945%`) | `15/15` evacuaciones `PruneEmergency`, `0` liquidaciones, pérdida `2.9%–3.5% W_0`, `deficit > 0`, `drift = 0` | `15/15` `emergency_taker_close` (`5/5` tiers/arm), `0` liq, pérdida `~3.14%–3.15%`, `deficit > 0`, `drift = 0` | **PASS** |
| **Test 1B (`vault_locked > 0` + HWM freeze)** | `Micro64`: `140` TP wins (`VL > $0.64`), 1ª emergencia `-1200 bps` vacía `SF=0`, 2ª emergencia en `AVAXUSDT` + TP `LINKUSDT` | `vault_locked` inmutable al satoshi, `sweeps` congelados bajo `W_0`, `SF_2 == 0`, `drift = 0` | `VL == locked_before`, `last_sweep_ts < emg_0`, `deficit > 0`, `emg_b.len() == 2`, `drift = 0` | **PASS** |
| **Test 2 (Doble/Triple Emergencia Simultánea)** | `SOLUSDT` (`-950 bps`), `AVAXUSDT` (`-1050 bps`, `+1 ms`), `LINKUSDT` (`-1000 bps`, `+5 s`) en `Tier200`, `SF=0` | `3/3` evacúan en el mismo pulso sin bloqueo `900 s`, `0` liquidaciones, `drift = 0` | `closed_emg == ["SOLUSDT", "AVAXUSDT", "LINKUSDT"]`, `0` liq, `drift = 0` | **PASS** |
| **Test 3 (Nivel 2B Crónico)** | **3A**: `25 h`, `-700 bps` (`dist_liq = 12.445%`), `SF=0`; **3B**: `LINK` (`cost > SF`), `AVAX` (`-800 bps`), `SOL` (`-700 bps`) | **3A**: `0` podas; **3B**: `LINK` bloqueado, `AVAX` poda `chronic_taker_close`, `SOL` bloqueado a `+10 s / +899 s` y poda a `+900 s` | **3A**: `EndOfStreamMtm`; **3B**: `["AVAXUSDT", "SOLUSDT"]` (`2` `chronic_taker_close`), `drift = 0` | **PASS** |
| **Test 4 (Cooldown `30 min` Event-Time)** | Emergencia `DOGEUSDT` en `t_emg` (`5` brazos `Tier500`); señal `DOGE` a `+4 s` y `+1,794 s`, `UNI` a `+20 s`, `DOGE` a `+1,800 s` | `M1/M3/M4`: `DOGE` vetado `< 1,800 s`, `UNI` entra a `+20 s`, `DOGE` entra `>= 1,800 s`; `M0/M2` sin impacto (`slot_cap=0`) | `M1/M3/M4`: `2` trades `DOGE` (`PruneEmergency`, `TakeProfitSv >= t_emg + 1800s`), `slot_cap >= 2`, `UNI = 1`; `M0/M2` `slot_cap = 0` | **PASS** |
| **Test 5 (Repro Bug `PruneAntiStub` + Control)** | **5A**: `100%` fill `Tier1000/Control2000`, `35 m`, TP `+18 bps` parcial `92%` (`8% < 15%` remanente) + `90 s`; **5B**: stub `3%` -> `100%` TP -> race `50 ms` RTT | **5A**: `0` eventos `AntiStub`, cierre `TakeProfitSv` (`fill_ratio >= 0.99`); **5B**: `[PruneAntiStub, TakeProfitSv, TakeProfitSv]` | **5A**: `0` `AntiStub`, `TakeProfitSv`, `net_bps > 10.0`; **5B**: exacto `[PruneAntiStub, TakeProfitSv, TakeProfitSv]`, `drift = 0` | **PASS** |
| **Test 6 (Tesorería `1.75% / 3.50%`)** | `5` tiers (`64..2000`): llenar `SF = 3.50% * W_op`, aplicar pérdida `3.22% W_op`, luego 2ª pérdida `3.22% W_op` | `B_mid = 1.75%`, `B_max = 3.50%`, 1ª pérdida 100% absorbida por SF (`VP/Comp/VL` intactos), 2ª cascada `SF->VP->Comp->Def` con `VL` intacto y `drift = 0` | `5/5` tiers exactos al E8, `SF_after = SF_0 - emg_loss > 0`, `assert_invariants == 0` | **PASS** |

---

## 5. Evidencia Cruda de las `6` Compuertas Bloqueantes + Cert A `90 min`

### 5.1 Resumen Verbatim de las `6` Compuertas

| Compuerta | Comando Ejecutado | Exit | Evidencia Verbatim Observada |
|---|---|---:|---|
| **Gate 1 (Formato)** | `cargo fmt --all -- --check` | `0` | Exit `0` sin diferencias pendientes tras formato |
| **Gate 2 (Clippy)** | `cargo clippy --all-targets -- -D warnings` | `0` | `Finished dev profile ... in 0.17s` (`0` warnings en todos los targets) |
| **Gate 3 (Tests Rust)** | `cargo test --all-targets` | `0` | **`53 passed; 0 failed; 0 ignored`** (`11` `adversarial_math` + `6` `edge_cases_and_drift` + `12` `paper_live_ablation` + **`6` `v13_1_survival_hotfix`** + `3` `v13_foundation` + `3` `v13_prompt0` + `4` `v13_prompt1` + `4` `v13_prompt2` + `4` `v13_prompt3`) |
| **Gate 4 (Golden + Cert A)** | `cargo build --release --bin vortex-alfa`, `certify_v13_e2e.py --only golden`, `certify_v13_e2e.py --only cert_a` | `0` | Release `0.06s` (caché post-edición; compilación limpia previa `15.26s`). **Golden**: `0.047s`, `10` portafolios, `24` trades `M0..M3`, **`SHA256 = C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4`**, `drift_e8 = 0`. **Cert A**: `7,546,414` ev, `64.516s` (`67.797s` fase), **`116,969.7 ev/s`**, **`7.23 MiB` RSS**, **`3.19 MiB` Pagefile**, `15/15` Opción A+, `global_max_abs_drift_e8 = 0`, Web `22x200` + `10x400`, TG `79 -> 0` |
| **Gate 5 (4 Leyes D + Higiene)** | Verificación PowerShell + Python (post-edición `DOCS/`) | `0` | `MAX_RS = 349 <= 350`, `cli.rs = 135 <= 180`, `universes.rs = 110 <= 120`, `Cargo.toml = 3` deps / `0` dev-deps, `0` tokens prohibidos, `100%` UTF-8 sin BOM + LF puro (`0` CRLF, `0` BOM), `0` `__pycache__/`, `git diff` vacío en inmutables |
| **Gate 6 (Python & TG)** | `py_compile` (`21` `.py` -> `%TEMP%`), `5` suites `unittest` (`-B`), `telegram --self-test` | `0` | `PY_COMPILE_OK count=21`; `test_py_c02_c03_fixes` (`7/7`, `0.436s`) + `test_record_raw_tape` (`8/8`, `4.090s`) + `test_select_v13_universe` (`7/7`, `0.507s`) + `test_v13_prompt4_integration` (`11/11`, `2.608s`) + `test_v13_web_observatory` (`5/5`, `2.836s`) = **`38/38 OK`**; `SELF-TEST PASS: legacy (5 msgs) + V1.3 5-vault/25-portfolio (11 msgs) verified, 0 duplicates, 0 network calls.` |

### 5.2 Matriz Completa Cert A `90 min` (`7,546,414` ev, `25` Portafolios × `5` Baúles)

- **Corte `00:00:00 UTC`**: `17,368` `FundingTick` procesados; `M0_Gen2Sv` liquidó `50` eventos `funding_settlement` desde `2026-12-10T00:00:00Z` (`cost_sum_usd = -$0.014302`); `M1..M4` sin posiciones abiertas en `00:00:00Z`.
- **Paridad congelada `M0Gen2Sv` y `M2GreenOptSv`**: bit-a-bit idéntica al certificado Prompt 5 (`M0 Micro64 = $63.1149 / 68 trades`, `M0 Control2000 = $1972.6067 / 67 trades`; `M2 Micro64 = $64.0413 / 3 trades`, `M2 Control2000 = $2000.9444 / 3 trades`).
- **Brazos V1.3 (`M1`, `M3`, `M4`)**:
  - `M1M2SteroidsHiVol`: `0` trades (`54` `queue_aborts`, `0` fugas inter-universo sobre `{DOGEUSDT, UNIUSDT}`), `drift_e8 = 0`.
  - `M3M2Steroids12` & `M4M2Steroids18` (`M4 - M3 = $0.0000` exacto en los `5/5` tiers):
    - `Micro64`: `Op = $64.0425`, `Net = +$0.0425`, `3 (3/0)`, `WR = 100%`, `Fill = 1.0000`, `MAE p95/p99 = 1.67/1.76`, `QA = 306`, `drift_e8 = 0`.
    - `Tier200`: `Op = $200.1435`, `Net = +$0.1435`, `3 (3/0)`, `QA = 306`, `drift_e8 = 0`.
    - `Tier500`: `Op = $500.3376`, `Net = +$0.3376`, `3 (3/0)`, `QA = 305`, `drift_e8 = 0`.
    - `Tier1000`: `Op = $1000.6802`, `Net = +$0.6802`, `3 (3/0)`, `QA = 305`, `drift_e8 = 0`.
    - `Control2000`: `Op = $2001.4232`, `Net = +$1.4232`, `3 (3/0)`, `QA = 305`, `drift_e8 = 0`.
- **Diferenciales Causales (`90 min`)**: `M2 - M0` (`+$0.9264`..`+$28.3378`), `M3 - M2` (`+$0.0012`..`+$0.4788`), `M4 - M3 = $0.0000` en los `5/5` tiers.

---

## 6. Limitaciones Residuales & Notas de Despliegue

1. **Etiquetas visuales del Observatorio Web inmutable (`scripts/web_observatory/`)**:
   - Por restricción de inmutabilidad en V1.3.1, `scripts/web_observatory/vault_store.py:214` (`"b_mid_e8": (w_op * 125) // 10_000, "b_max_e8": (w_op * 250) // 10_000`), `scripts/web_observatory/ui_app_js.py:72-73, 241` (`B_mid (1.25%)`, `B_max (2.50%)`) y `scripts/web_observatory/ui_templates.py:174` mantienen las marcas visuales antiguas `1.25% / 2.50%` en la UI HTML/JS. El motor Rust (`src/domain/treasury.rs`), los cálculos de `sinking_fund_e8` y todos los baúles JSONL/JSON operan estrictamente con **`1.75% / 3.50%`** (`175 / 350 bps`). Una actualización visual opcional en un PR posterior de UI podrá alinear esos textos.
2. **Notificador Telegram inmutable (`scripts/vortex_paper_ablation_telegram.py:428-478`)**:
   - Las alertas de Nivel 2A (`action = "emergency_taker_close"`) y Nivel 2B (`action = "chronic_taker_close"`) emiten ambas `rule = PruneRule::Emergency` y `ExitReason::PruneEmergency`, manteniendo 100% compatibilidad de parseo sin cambios en Python; el campo `Acción:` en la alerta distingue explícitamente `emergency_taker_close` (2A supervivencia incondicional) frente a `chronic_taker_close` (2B higiene crónica).
3. **Cooldown por símbolo volátil en memoria (`[i64; 64]`)**:
   - `emergency_cooldown_until_ns` reside en memoria dentro de `PruningTracker` por portafolio `(arm, tier)` y cubre hasta `64` símbolos indexados en `SpecRegistry`. Un reinicio en frío del proceso comienza con el array en cero (sin estado persistido en disco); durante ejecución continua (`168 h`) aplica determinísticamente en `ts_ns` (`event-time`).
4. **Working Tree Local Listo para Revisión**:
   - No se ejecutó ningún comando remoto ni `git commit`. El working tree queda limpio y certificado para revisión humana y commit propuesto: `fix(v13.1): decouple PruneEmergency from SinkingFund, add per-symbol cooldown, fix PruneAntiStub, and raise SF cap to 3.50%`.

---

## 7. Anexo Red-Team (`5/5 PASS`)

Validación extra de fronteras sobre [`tests/v13_1_redteam_edge_tests.rs`](../tests/v13_1_redteam_edge_tests.rs) con cero ediciones en `src/`, `scripts/`, `Cargo.toml` o `deploy/`.

| Bloque Red-Team (`tests/v13_1_redteam_edge_tests.rs`) | Vector / Frontera Atacada | Real Observado | Veredicto |
|---|---|---|---|
| **Red-Team 1 (Precedencia Flash-Gap)** | Salto único `dist_liq +12.045% -> -2.05%` (`BookL2` `-2,149.5 bps` en `M1/M3/M4` × `{Micro64, Tier200}`, `SF=0`) + `FundingTick` mark (`-2,150 bps`, `vault_locked > 0`, `M3 Micro64`) | `6/6` + `1/1` cierres exclusivos `IsolatedLiquidation`, `0` `prune_action` (`0` `emergency_taker_close`), `vault_locked_e8` intacto, `drift_e8 = 0` | **PASS** |
| **Red-Team 2 (Dual-Clock `4.0 ms` + TP en vuelo)** | `M3 Tier200`: Subcaso A (`Breakeven-Decay` `>8 h`, `MAE 160 bps`) y Subcaso B (TP normal `<8 h`); ráfaga `t0..t0+3.0 ms` (`dist_liq <= 9.5%`) con cruce TP en vuelo a `t0+2.5 ms` | Exactamente `1` `emergency_taker_close` y `1` cierre por subcaso; a `t0+10 s`: `open_positions = 0`, `0` órdenes FIFO colgadas tras barrido `±10%`, `drift_e8 = 0` | **PASS** |
| **Red-Team 3 (Cooldown `30 min` Short→Long + Tiers)** | `PruneEmergency` `Short` en `M1 Tier200` (`+958.9 bps`, `DOGEUSDT`), `M1 Control2000` sin emergencia; señales `Long` a `+4 s`, `+1,799 s`, `+1,800 s` (`M0/M1/M2`) | `M1 Tier200`: `Long` vetado hasta `<1,800 s` (`slot_cap >= 2`) y re-entra a `+1,800 s`; `M1 Control2000`: entra a `+4 s` (`slot_cap = 0`); `M0/M2`: `0` emergencias / `0` vetos; `drift_e8 = 0` | **PASS** |
| **Red-Team 4 (Funding Horario `±0.80%/h` + 2A/2B)** | `M1/M3` × `{Micro64, Tier500}` (`funding_interval_mins = 60`), `4` `FundingTick` horarios pagando (`+0.0080`)→2A y cobrando (`-0.0080`)→2B (`25 h`, `MAE 650 bps`, `SF > cost`) | `4/4` `funding_settlement` por portafolio, `sum(funding_cost) == tr.funding_e8 == sn.funding_e8`, `sum(net_e8) == realized_net_e8`, `op_wallet + vault_locked - W_0 == realized_net_e8`, `drift_e8 = 0` | **PASS** |
| **Red-Team 5 (Binario Release + Déficit + Telegram)** | `target/release/vortex-alfa` (`stdin` NDJSON, `25` portafolios `64..2000`): `VaultSweep` + `6` `PruneEmergency` (`Micro64` `-19%` aprox. bajo `W_0`) + post-entradas + `chronic_taker_close` (`M1`) + `python -B` TG | Exit `0`, `0` panics, `25/25` `wallet_e8 > 0`, `vault_locked` inmutable, `0` sweeps en déficit, Hook 3 `fill_ratio >= 0.50`, `M1` `1/5` `chronic_taker_close`, TG parsea `2A`/`2B`/`SWEEP`/`EOF` (`0` duplicados), `drift_e8 = 0` | **PASS** |

- **Compuertas post-anexo**: `cargo fmt --all -- --check` (exit `0`), `cargo clippy --all-targets -- -D warnings` (exit `0`, `0` warnings), `cargo build --release --bin vortex-alfa` (exit `0`), `cargo test --all-targets` (**`58/58` PASS** = `53` previos + `5` Red-Team), `git diff -- src/ scripts/ Cargo.toml deploy/` idéntico (`SHA-256 = 8CC6B211C716F03057D68896EAC5250A9C310C251A8230D6139B32A47920F422`), `0` `__pycache__/`.
