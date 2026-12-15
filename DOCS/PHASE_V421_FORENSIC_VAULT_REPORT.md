# VORTEX-ALFA-4.2.1 — Forensic Anti-Liquidation Vault & Sync Observatory Report

> **Status**: **CERTIFIED LOCAL-ONLY / ZERO-DEPLOY** (`0` SSH, `0` network, `0` git commits/push, `0` changes to `Cargo.toml`/`Cargo.lock`) | **Scope**: "Baul Forense Potenciado Anti-Liquidacion" (`5` Zero-Alloc Sensors + Sync UI `OpW 14px` + `Vault`) | **SCAR-LOCK (`KEEP_A24_72_40`)**: `0` strategy/signal/threshold/accounting changes, `ablation_ledger.rs` untouched (`349` L), `1:1` parity across `44` portfolios (`11` arms × `4` tiers), `global_max_abs_drift_e8 == 0`, `M_CUM_REF == 329` (`t_crit = 4.1705`) | **4 Leyes D**: `64` `.rs` files in `src/` (max `349` L `<= 350` L), `3` Cargo deps (`thiserror`, `serde`, `serde_json`, `0` dev-deps), `0` forbidden tokens, `100%` UTF-8 no-BOM + pure LF, `0` `__pycache__`, `tracemalloc peak = 5.238 MiB < 25 MiB`

---

## 1. Executive Verdict & SCAR-LOCK Parity

`VORTEX-ALFA-4.2.1` ("Baul Forense Potenciado Anti-Liquidacion") instruments the ablation runtime and web observatory with five zero-allocation forensic sensors plus synchronized matrix UI (`OpW 14px` + `Vault`) while holding all execution, signal, risk, and ledger logic invariant:

- **Local-Only / Zero-Deploy Posture**: `0` SSH actions, `0` network side effects, `0` git commits/pushes, and `0` modifications to `Cargo.toml` or `Cargo.lock` (`git diff --stat -- Cargo.toml Cargo.lock` is empty).
- **SCAR-LOCK (`KEEP_A24_72_40`)**: `0` strategy, signal, threshold, or accounting changes. `src/application/ablation_ledger.rs` remains untouched (`349` L). Exact `1:1` deterministic parity holds across all `44` portfolios (`11` arms × `4` tiers) between vault-enabled and vault-disabled runs:
  - `global_max_abs_drift_e8 == 0`
  - `M_CUM_REF == 329` (`t_crit = 4.1705`)
- **Delivered Capabilities**:
  1. **Upgrades 1 & 2 (`market_1m` Enriched + Feeder `mark_px_e8` / `index_px_e8`)**: Carries forward Bybit `indexPrice` in `TickerState` with zero new sockets and adds 9 forensic microstructure/mark/index/basis/funding/Hawkes fields to `Market1mSymbol` without ever fabricating `index_e8` from `mid_e8`.
  2. **Upgrade 3 (`DrawdownLadder` in `trades.jsonl`)**: Inline `TradeTrajectory5` (`48 B`) captures `sec_to_mae_{200,500,945,1500}_bp` and strictly post-`500bp` `best_recovery_after_500bp_bps` with manual `u32::MAX` / `i32::MIN` sentinels and ordering prior to the `THIRTY_MIN_NS` guard.
  3. **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s Zero-Alloc)**: Single startup `Box` ring buffer (`103,680 B`) records `72 B` `FlightSample1s` snapshots triggered by `"near_liq_10pct"` or `"isolated_liquidation"` with `300 s` inter-tier deduplication per `(arm, sym, side, trigger)`.
  4. **Upgrade 5 (`ShieldVetoDedup` & `shield_veto_signal` Tier100-Only)**: Separates `"storm_shield"` and `"vol_cap"` vetoes under `1/min` deduplication per `(arm, sym, side, layer)` on `Tier100` only, including Wave 3 Red-Team remediation (`classify_entry_veto_err`) so `M2SteroidsConfig::check_entry` `Err(VolCap)` routes cleanly through `ArmRuntime::try_entry_signal`.
  5. **Sync UI & RAM-Bounded Observatory**: `vault_store.py` fast-skips heavy `flight_blackbox_60s` and `shield_veto_signal` payloads during ingestion and serves `get_arm_events` via a count-only fast path, while `ui_matrix.py` renders `OpW` top-right at `14px` (`.mx-wal-top`) alongside `Vault` in `.mx-kv`.

---

## 2. 4 Leyes D Compliance

| Law / Invariant | Verified Measurement | Limit / Target | Status |
|---|---|---|---|
| **Line Ceiling (`src/**/*.rs`)** | `64` `.rs` files in `src/`; max = `349` L (`ablation_ledger.rs`, `stats.rs` `348` L, `ablation_policy.rs` `348` L) | `<= 350` L per file | **PASS** |
| **Minimal Dependencies** | `3` Cargo deps (`thiserror`, `serde`, `serde_json`), `0` dev-deps; `git diff --stat -- Cargo.toml Cargo.lock` empty | `<= 3` deps, `0` lockfile diff | **PASS** |
| **Forbidden Rust Tokens** | `0` occurrences (`unsafe`, `unwrap(`, `expect(`, `panic!(`, etc.) (`forbidden_src_tokens=0`) | `0` hits | **PASS** |
| **Hygiene & Encoding** | `100%` UTF-8 without BOM + pure LF; `0` `__pycache__` (`pycache_dirs=0`); `data_local_unexpected=0` | `0` BOM / CRLF / `__pycache__` | **PASS** |
| **Observatory RAM Bound** | `tracemalloc cur = 4.777 MiB`, `peak = 5.238 MiB` under `500` × `flight_blackbox_60s` + `5,000` × `shield_veto_signal` | `< 25 MiB` peak | **PASS** |

---

## 3. Verified `Sensor / Struct / Formula -> file:line` Registry

| Component | Symbol / Formula / Behavior | Verified Location (`file:line`) |
|---|---|---|
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `TickerState` | `scripts/live_feeder_bybit.py:322` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `handle_bybit_ticker`: `indexPrice` carryover & zero-new-socket emit | `scripts/live_feeder_bybit.py:827` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `LiveEvent::FundingTick` w/ `#[serde(alias = "mark_px_e8")]` & `#[serde(default, alias = "index_px_e8")] index_price_e8` | `src/domain/signals/ablation_types.rs:182` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `SymbolMicroState::hawkes_rho_at` | `src/domain/signals/ablation_signals.rs:227` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `MarketBar1mSlot` (`#[repr(C)] Copy`, `208 B <= 224 B`) | `src/application/ablation_market_1m_types.rs:20` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `Market1mSymbol` (+9 forensic fields) | `src/application/ablation_market_1m_types.rs:64` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `build_open_snap_pos` | `src/application/ablation_market_1m_types.rs:165` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `MarketBar1mTracker` | `src/application/ablation_market_1m.rs:61` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `on_book_l2`: asymmetric bid/ask L1 min depth | `src/application/ablation_market_1m.rs:89` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `on_trade`: buy/sell USD E8 volume | `src/application/ablation_market_1m.rs:125` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `on_funding_tick`: mark/index/basis/funding (never fabricating `index_e8` from `mid_e8`) | `src/application/ablation_market_1m.rs:138` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `on_hawkes` | `src/application/ablation_market_1m.rs:179` |
| **Upgrades 1 & 2 (`market_1m` + Feeder)** | `build_pulse_record` | `src/application/ablation_market_1m.rs:218` |
| **Upgrade 3 (`DrawdownLadder`)** | `TradeTrajectory5` (`#[repr(C)] Copy`, `48 B <= 64 B`, manual `Default` w/ `u32::MAX` / `i32::MIN` sentinels) | `src/application/ablation_trade_traj.rs:29` |
| **Upgrade 3 (`DrawdownLadder`)** | `on_ladder_tick`: updates `sec_to_mae_{200,500,945,1500}_bp` and strictly post-500bp `best_recovery_after_500bp_bps` | `src/application/ablation_trade_traj.rs:127` |
| **Upgrade 3 (`DrawdownLadder`)** | `on_book_tick`: invokes `on_ladder_tick` before `THIRTY_MIN_NS` guard | `src/application/ablation_trade_traj.rs:164` |
| **Upgrade 3 (`DrawdownLadder`)** | `update_pos_traj_on_mark` | `src/application/ablation_trade_traj.rs:283` |
| **Upgrade 3 (`DrawdownLadder`)** | `ClosedTradeRecord` | `src/application/ablation_telemetry.rs:74` |
| **Upgrade 3 (`DrawdownLadder`)** | `build_ledger_close` | `src/application/ablation_telemetry.rs:176` |
| **Upgrade 3 (`DrawdownLadder`)** | `VaultTradeRecord` | `src/application/ablation_vault_types.rs:15` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `FlightSample1s` (`#[repr(C)] Copy`, `72 B <= 96 B`) | `src/application/ablation_flight_recorder.rs:21` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `FlightTrigger`: `"near_liq_10pct"` / `"isolated_liquidation"` | `src/application/ablation_flight_recorder.rs:38` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `FlightBlackboxRecord` | `src/application/ablation_flight_recorder.rs:47` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `FlightRecorder` (single startup `Box` alloc `103,680 B`) | `src/application/ablation_flight_recorder.rs:107` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `snapshot_samples` | `src/application/ablation_flight_recorder.rs:216` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `should_emit`: 300s inter-tier dedup per `(arm, sym, side, trigger)` | `src/application/ablation_flight_recorder.rs:233` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `calc_dist_liq_pct` | `src/application/ablation_flight_recorder.rs:283` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `VaultEventRecord::FlightBlackbox60s` | `src/application/ablation_vault_events.rs:157` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `on_near_liq_check` | `src/application/ablation_vault_sensors.rs:151` |
| **Upgrade 4 (`FlightRecorder` 1 Hz × 60 s)** | `emit_liq_blackbox` | `src/application/ablation_vault_sensors.rs:187` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `StormShieldTracker::current_medians` | `src/application/ablation_storm_shield.rs:199` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `ShieldVetoLayer`: `"storm_shield"` / `"vol_cap"` | `src/application/ablation_shield_veto.rs:20` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `classify_slot_veto` | `src/application/ablation_shield_veto.rs:62` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `classify_shield_veto` | `src/application/ablation_shield_veto.rs:111` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `classify_entry_veto_err` (Wave 3 Red-Team fix for `M2SteroidsConfig::check_entry` `Err(VolCap)` bypass) | `src/application/ablation_shield_veto.rs:127` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `ShieldVetoRecord` | `src/application/ablation_shield_veto.rs:141` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `ShieldVetoDedup` (1/min dedup) | `src/application/ablation_shield_veto.rs:160` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `VaultEventRecord::ShieldVetoSignal` | `src/application/ablation_vault_events.rs:159` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `on_shield_veto_signal` | `src/application/ablation_vault_sensors.rs:225` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `dispatch_entry_signal` | `src/application/ablation_vault_sensors.rs:265` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `ArmRuntime::try_entry_signal` (wired via `classify_entry_veto_err`, `348` L) | `src/application/ablation_policy.rs:299` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `feed_vault_sensors` call site | `src/application/ablation_runner.rs:180` |
| **Upgrade 5 (`ShieldVetoDedup`)** | `feed_vault_sensors` | `src/application/ablation_runner_step.rs:16` |
| **Sync UI & Observatory** | `ingest_event`: fast-skip of `flight_blackbox_60s` and `shield_veto_signal` | `scripts/web_observatory/vault_store.py:437` |
| **Sync UI & Observatory** | `get_arm_events`: count-only fast path | `scripts/web_observatory/vault_store.py:1154` |
| **Sync UI & Observatory** | `.mx-cell-hd` (`justify-content: space-between; align-items: baseline;`) | `scripts/web_observatory/ui_matrix.py:115` |
| **Sync UI & Observatory** | `.mx-wal-top` (`14px`) | `scripts/web_observatory/ui_matrix.py:122` |
| **Sync UI & Observatory** | `renderMatrixCell`: `OpW` top-right + `Vault` in `.mx-kv` | `scripts/web_observatory/ui_matrix.py:176` |

---

## 4. Struct `size_of`, Runtime RAM & 168 h Disk Projection

### 4.1 Fixed Struct Footprints & Observatory RAM

| Structure / Component | Unit Size (`size_of`) | Allocation / Capacity Layout | Fixed / Measured RAM |
|---|---|---|---|
| `MarketBar1mSlot` | `208 B` (`<= 224 B` limit) | `24` slots static in `MarketBar1mTracker` | `4,992 B` static |
| `TradeTrajectory5` | `48 B` (`<= 64 B` limit) | Inline inside `OpenPosition` | `0` extra heap allocs |
| `FlightSample1s` | `72 B` (`<= 96 B` limit) | `FlightRecorder` ring buffer (`24 * 60 * 72 B = 103,680 B` / `101.25 KiB`) + `dedup_ns` (`12,288 B` / `12.00 KiB`), single startup `Box` alloc | `~113.3 KiB` fixed startup (`0 B` disk in normal operation) |
| `ShieldVetoDedup` | `8 B` (`i64` timestamps) | `16 * 24 * 2 * 2 * 8 B` fixed array | `12,288 B` (`12.00 KiB`) fixed |
| `web_observatory` (`test_ram_bounds_streaming_and_status_cache_ttl`) | Streaming reader + TTL cache | Evaluated w/ `500` × `flight_blackbox_60s` (`30,000` samples) and `5,000` × `shield_veto_signal` in `events.jsonl` | `tracemalloc cur = 4.777 MiB`, `peak = 5.238 MiB` (`< 25 MiB` budget) |

### 4.2 168 h Disk Projection (Incremental Overhead)

| Telemetry Stream / Artifact | Emission Cadence & Rate-Limiting | 168 h Projected Volume |
|---|---|---|
| `market_1m.jsonl` | `10,080` pulses × `24` syms × `~450 B/sym` (w/ 9 new fields) | `~105–120 MiB` total (`+~45 MiB` incremental vs V4.2 `~60 MiB`) |
| `DrawdownLadder` (`trades.jsonl`) | `+5` scalar fields per closed trade (~`10,000–25,000` trades across `11` arms) | `~1.5–3.5 MiB` incremental |
| `flight_blackbox_60s` (`events.jsonl`) | `0 B` in calm regime; `~8.5–12 KiB/event` (`60` 1s JSON samples), capped by `300 s` inter-tier dedup per `(arm, sym, side, trigger)` (e.g., `200` near-liq/liq events) | `~2 MiB` (projected ceiling for `200` events) |
| `shield_veto_signal` (`events.jsonl`) | `Tier100`-only + `1/min` dedup per `(arm, sym, side, layer)` (`~260 B/record`; e.g., `10,000` records) | `~2.6 MiB` (projected ceiling for `10,000` records) |
| **Total V4.2.1 Incremental Disk (168 h)** | Combined incremental delta over V4.2 baseline | **`~50–55 MiB`** (well within sub-GiB `t3.small` pilot envelope) |

---

## 5. Post-Fix Verification Gates

All verification gates passed after the final Wave 3 Red-Team fix (`classify_entry_veto_err` in `src/application/ablation_shield_veto.rs:127` / `src/application/ablation_policy.rs:299`):

| Gate | Command | Observed Result |
|---|---|---|
| **Formatting** | `cargo fmt --check` | `EXIT=0` |
| **Static Lint** | `cargo clippy --all-targets -- -D warnings` | `EXIT=0` |
| **Rust Test Suite** | `cargo test --all-targets` | `EXIT=0` (`114/114` Rust tests across `18` test suites, incl. `12/12` `tests/v421_forensic_antiliq_tests.rs`, `7/7` `tests/v42_chassis_forensic_tests.rs`, `6/6` `tests/v42_fortress_v3_tests.rs`) |
| **Release Build** | `cargo build --release` | `EXIT=0` (`Finished release profile in 17.99s`) |
| **4 Leyes D / Lockfile Freeze** | `git diff --stat -- Cargo.toml Cargo.lock` & `src/**/*.rs` line count audit | Empty Cargo diff; top 3 longest `src/**/*.rs`: `ablation_ledger.rs` (`349` L), `stats.rs` (`348` L), `ablation_policy.rs` (`348` L) |
| **Python Observatory & Integration Tests** | `python -B -m unittest -v scripts/tools/test_v4_web_observatory.py scripts/tools/test_v4_telegram.py scripts/tools/test_v4_integration.py` | `Ran 24 tests in 18.422s — OK`; `[RAM_BOUNDS] cur_mib=4.777 MiB peak_mib=5.238 MiB` |
| **Offline E2E & Chaos Certification** | `python -B scripts/tools/certify_v4_e2e.py --offline-only` | `[CERT A PASS]` (`src_rs_files=64`, `max_rs_lines=349`, `forbidden_src_tokens=0`, `pycache_dirs=0`, `data_local_unexpected=0`) + `[CERT C PASS]` (`chaos_1..4` `rc=0`, `drift_e8=0`, `portfolios=44`, `m_cum=329`) |
| **UI Script Syntax & Matrix Sync** | `node --check` on `/` and `/matrix` | `/` (`html_len=97814`) `rc=0`; `/matrix` (`html_len=40222`) `rc=0`; `matrix_ui_sync=PASS` (`mx-wal-top` + `font-size: 14px`) |
