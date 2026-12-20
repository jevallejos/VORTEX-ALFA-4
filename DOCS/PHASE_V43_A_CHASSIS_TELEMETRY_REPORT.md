# VORTEX-ALFA-4.3 — Fase 4.3-A Chassis Hardening & Surgical Telemetry Report

> **Status**: **CERTIFIED LOCAL-ONLY / ZERO-DEPLOY** (`0` SSH, `0` network, `0` git commits/push, `0` changes to `Cargo.toml`/`Cargo.lock`) | **Branch / Scope**: `feat/v43-chassis` (`VORTEX-ALFA-4.3`, Fase 4.3-A: `3` Engineering Blocks `ENG-01/02/03` + `5` V5-Parity Base Sensors `BV-01/03/04/05/06` + `5` Surgical Sensors `BC-01`, `BC-04`, `BG-01 [1T]`, `BG-02`, `BG-03`) | **SCAR-LOCK**: `0` strategy/signal/threshold/accounting changes, `M_CUM_REF = 329`, `11 × 4 = 44` portfolios intact, `global_max_abs_drift_e8 == 0`, exact bit-for-bit parity across all `44` portfolios | **4 Leyes D**: `73` `.rs` files in `src/` (`13,478` L, `MAX_SRC_LINES = 336 <= 350`, `FILES_OVER_350 = 0`), `3` Cargo deps (`thiserror`, `serde`, `serde_json`, `0` dev-deps), `FORBIDDEN_SRC_HITS = 0`, `BOM_HITS = 0`, `CR_HITS = 0`, `PYCACHE_DIRS = 0`

---

## 1. Executive Verdict & SCAR-LOCK Invariance

`VORTEX-ALFA-4.3` Fase 4.3-A (`feat/v43-chassis`) hardens the ablation runtime and Bybit feeder while installing `5` V5-parity base sensors (`BV-01/03/04/05/06`) and `5` surgical sensors (`BC-01`, `BC-04`, `BG-01 [1T]`, `BG-02`, `BG-03`) with zero live strategy, signal, threshold, or accounting perturbations:

- **Local-Only / Zero-Deploy Posture**: `0` SSH actions, `0` network side effects, `0` git commits/pushes, and `0` modifications to `Cargo.toml` or `Cargo.lock` (`git diff --stat -- Cargo.toml Cargo.lock` is empty; `FORBIDDEN_DIFF_START..END` is empty).
- **SCAR-LOCK Deterministic Parity**:
  - `M_CUM_REF = 329` intact across the `11` arms (`M1 -> M3 -> M4`, `0` Fortress in `M3`) × `4` tiers (`Tier100/200/1000/2000`) = `44` portfolios (`global_max_abs_drift_e8 == 0`).
  - `tests/v43_chassis_telemetry_tests.rs` (`test_strategy_invariance_11x4_zero_drift_exact_parity`) verifies exact bit-for-bit equality across all `44` `ArmMetricsSnapshot` portfolios and identical `ClosedTradeRecord` streams across three execution modes on the same 24-symbol rich parity stream: **(a)** vaults disabled, **(b)** vaults enabled with `--no-post-close-telemetry` (`post_close_telemetry = false`), and **(c)** vaults enabled with `post_close_telemetry = true`.
- **Delivered Engineering Blocks (`3`)**:
  1. **`ENG-01` (`FlightRecorder` Per-Tier Dedup, Causal Snapshot & `trade_id` Linkage)**: Upgrades `FlightRecorder` deduplication from arm-wide to per-tier (`FLIGHT_MAX_TIERS = 10`, `tier_table: [i128; 10]`, `dedup_ns` `16 × 10 × 24 × 2 × 3 × 8 B = 184,320 B`), links open positions to monotonic per-arm `trade_id: u64` (`next_open_tid` + `open_trade_id`) inside `FlightBlackboxRecord`, enforces strictly causal sample extraction (`snapshot_samples_at(si, now_ns)` filtering `sec_epoch <= now_sec`), guards `last_state` updates behind `slot_ready` timestamp checks, resets `hawkes_rho = 0.0` at each second rollover with peak accumulation, and deduplicates `clamp_i128_to_i64`.
  2. **`ENG-02` (4 Leyes D Refactored Headroom & Defensive Chassis Guards)**: Extracts `7` cohesive helper/type modules (`stats_batch.rs`, `ablation_ledger_ops.rs`, `ablation_policy_ops.rs`, `ablation_fifo_types.rs`, `ablation_pruning_ops.rs`, `ablation_forensics_helpers.rs`, `ablation_telemetry_views.rs`), lowering `MAX_SRC_LINES` from `349` to `336` across `73` `.rs` files (`FILES_OVER_350 = 0`); adds `ts <= 0` guard in `SlotVetoDedup::should_emit`, checked `i64::try_from(pulse_secs)` in `AblationRunner::with_policies_and_tiers`, single SSOT constant `PRUNE_EMERGENCY_MAE_BPS = NEAR_LIQ_10PCT_MAE_BPS` (`944.5`), and custom `I128Visitor` (`de_i128`) for `u64 > i64::MAX` / `i128` deserialization in tagged `LiveEvent::BookL2`.
  3. **`ENG-03` (Bybit Feeder `OrderBookState` Hardening)**: Bounds depth maps in `scripts/live_feeder_bybit.py` to `ORDERBOOK_MAX_LEVELS = 50` via `prune_outer_levels()` (`heapq.nlargest` / `heapq.nsmallest`, removing full `sorted()` in `top5()`), enforces `u` continuity (`u_val != book.last_u + 1`) and `seq` monotonicity (`seq_val <= book.last_seq`), detects crossed books (`top_bids[0][0] >= top_asks[0][0]`), increments `health.book_resyncs`, suppresses stale deltas while `needs_resync` is set, and triggers `unsubscribe` + re-`subscribe` for `orderbook.50.{sym}` in `run_bybit_feed`.
- **Delivered V5-Parity Base Sensors (`5`)**:
  1. **`BV-01` (`min_bid_l5_e8` & `min_ask_l5_e8` in `market_1m.jsonl`)**: Feeder computes top-5 bid/ask notional sums (`sum((p * q) // 100_000_000)`) in `BookL2`; `MarketBar1mTracker` tracks per-minute minimums (`BIT_HAS_BID_L5` / `BIT_HAS_ASK_L5`) and emits explicit `null` when `ticks_1m == 0` (zero carryover fabrication).
  2. **`BV-03` (`EntryMicroSnap` inline in `trades.jsonl`)**: `32 B` `#[repr(C)] Copy` snapshot (`entry_bid_l1_e8`, `entry_ask_l1_e8`, `entry_basis_bps`, `entry_ofi_10s`, `entry_hawkes_rho`, `entry_spread_bps`) captured causally at first entry fill via `SymbolMicroState` (`ofi_10s_buckets`, `last_basis_bps`, `hawkes_rho_at`, `latest_bbo`).
  3. **`BV-04` (`fast_dd_500bp` trigger in `flight_blackbox_60s`)**: Fires via `on_fast_dd_500bp_check` when `sec_to_mae_500_bp <= FAST_DD_500BP_MAX_SECS` (`600 s`), gated once-per-position by `BIT_FAST_DD_500BP`, `300 s` per-tier dedup, and tagged with `trade_id`.
  4. **`BV-05` (`QueueFillRealism` inline in `trades.jsonl`)**: `12 B` `#[repr(C)] Copy` snapshot capturing `queue_wait_ms` (from `RestingOrder.placed_ns` on maker fills; `0` on taker), `l1_ratio_at_fill` (`fill_qty_e8 / l1_qty` on entry side at first fill), and `partial_fills` count across entry tranches.
  5. **`BV-06` (`engine_rss_kib` & `feeder_rss_kib` in `feeder_status`)**: Feeder reads `/proc/self/statm` via `read_feeder_rss_kib()` (`0` on Windows) on `STARTUP`, `HEALTH`, `RSS_15M` (`RSS_STATUS_INTERVAL_S = 900.0`), `RECONNECT`, and `SHUTDOWN`; engine parses `/proc/self/statm` zero-alloc (`[0u8; 128]`) via `parse_statm_resident_kib` / `read_engine_rss_kib()` (`0` on non-Linux) and emits both inside `VaultEventRecord::FeederStatus`.
- **Delivered Surgical Sensors (`5`)**:
  1. **`BC-01` (`vetoes_caused_while_open` in `trades.jsonl`)**: Incremented via `PortfolioLedger::record_capacity_veto` on non-cooldown `VetoLayer::SlotCap` vetoes for all open positions when `nl + ns >= MAX_TOTAL_SLOTS` (`10`) or matching `blocked_side` on directional/side-cap vetoes.
  2. **`BC-04` (`age_at_max_mae_s` & `best_upnl_after_200bp_bps` in `trades.jsonl`)**: Tracked causally inside `TradeTrajectory5` (`64 B`) via `on_ladder_tick` (`max_mae_f32_bits` updates `age_at_max_mae_s` only on new positive MAE highs; `best_upnl_after_200bp_bps` updates strictly on ticks *after* crossing `200 bps` MAE), emitting explicit `null` when unset.
  3. **`BG-01 [1T]` (`post_tp_first_hit_60s` ONLY `M4_FortressV3` + `Tier100`)**: Bounded zero-alloc `Bg01Tracker` (`[Bg01Slot; 128]` = `8,192 B`) tracks `TakeProfitSv` closes strictly for `ArmId::M4FortressV3` + `CapitalTier::tier100()`, remaining active under `--no-post-close-telemetry`, capturing `+20 / -10 bps` first-passage (`Plus20` / `Minus10` / `Timeout`, `first_hit_ms`), `mo_{5,15,60}s_bps`, `post_mfe_60s_bps`, `post_mae_60s_bps`, and `eof_truncated`.
  4. **`BG-02` (`ExitMicroSnap` inline in `trades.jsonl`)**: `16 B` `#[repr(C)] Copy` snapshot (`exit_sigma_60s_bps`, `exit_spread_byb_bps`, `exit_ofi_10s`, `exit_u_bin_bps`) captured at final `Exit` fill, `check_isolated_liquidation`, and `close_eof_all`.
  5. **`BG-03` (`TpCeilingDiag` inline in `trades.jsonl`)**: `12 B` `#[repr(C)] Copy` struct (`tp_target_bps`, `exit_overshoot_bps`, `tp_clamped_16`) recording the initial TP target and `0.60 * sigma_60s_bps >= 16.0` clamp indicator (resetting to `BREAKEVEN_TP_BPS` / `tp_clamped_16 = 0` on `BreakevenDecay`) plus `actual_gross_bps - tp_target_bps` on `TakeProfitSv` closes (`0.0` otherwise).

---

## 2. 4 Leyes D Compliance & Refactored Headroom (`src/**/*.rs`)

### 2.1 Compliance Summary

| Law / Gate | Verified Measurement | Limit / Target | Status |
|---|---|---|---|
| **Cargo Dependencies (Law 2)** | `Cargo.toml` untouched: `3` deps (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`), `0` dev-deps; `git diff --stat -- Cargo.toml Cargo.lock` empty | `<= 3` deps, `0` lockfile diff | **PASS** |
| **Rust File & Line Ceiling (Law 3)** | `73` `.rs` files in `src/` (`13,478` L total); `MAX_SRC_LINES = 336 <= 350`; `FILES_OVER_350 = 0` | `<= 350` L per file | **PASS** |
| **Forbidden Rust Tokens (Law 4)** | `FORBIDDEN_SRC_HITS = 0` (`unsafe`, `unwrap(`, `expect(`, `panic!(`, `todo!(`, `unimplemented!(`, `#[allow(dead_code)]`) | `0` hits | **PASS** |
| **Encoding & Hygiene (Gate 6)** | `BOM_HITS = 0`, `CR_HITS = 0`, `PYCACHE_DIRS = 0`, `FORBIDDEN_DIFF_START..END` empty | `0` BOM / CR / `__pycache__` | **PASS** |
| **Verification Suites (Gates 1–5)** | `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --all-targets` (`124/124` across `19` suites), `cargo build --release`, `py_compile` + `unittest` (`10/10` in `test_v4_integration.py`) | All `EXIT=0` | **PASS** |

### 2.2 Top-10 `src/**/*.rs` Files (`MAX_SRC_LINES = 336 <= 350`)

| Rank | Lines | File (`src/**/*.rs`) | Headroom to `350` L |
|---:|---:|---|---:|
| 1 | `336` | `src/application/ablation_metrics.rs` | `14` |
| 2 | `333` | `src/domain/signals/ablation_signals.rs` | `17` |
| 3 | `331` | `src/domain/types.rs` | `19` |
| 4 | `331` | `src/application/ablation_flight_recorder.rs` | `19` |
| 5 | `330` | `src/application/ablation_market_1m.rs` | `20` |
| 6 | `329` | `src/domain/signals/ablation_types.rs` | `21` |
| 7 | `322` | `src/application/ablation_trade_traj.rs` | `28` |
| 8 | `319` | `src/application/ablation_cycle_flush.rs` | `31` |
| 9 | `315` | `src/application/ablation_vault_summary.rs` | `35` |
| 10 | `312` | `src/application/ablation_vault_events.rs` | `38` |

### 2.3 Refactored Headroom Modules (`ENG-02`)

| Refactored Module | V4.2.1 Lines | V4.3-A Lines | Headroom (`350 - L`) | Extracted Companion / Refactor |
|---|---:|---:|---:|---|
| `src/application/ablation_ledger.rs` | `349` | **`251`** | `99` | `src/application/ablation_ledger_ops.rs` (`117` L) |
| `src/domain/stats.rs` | `348` | **`223`** | `127` | `src/domain/stats_batch.rs` (`134` L) |
| `src/application/ablation_policy.rs` | `348` | **`222`** | `128` | `src/application/ablation_policy_ops.rs` (`227` L) |
| `src/application/ablation_fifo.rs` | `343` | **`232`** | `118` | `src/application/ablation_fifo_types.rs` (`124` L) |
| `src/application/ablation_pruning.rs` | `341` | **`209`** | `141` | `src/application/ablation_pruning_ops.rs` (`147` L) |
| `src/application/ablation_forensics.rs` | `341` | **`205`** | `145` | `src/application/ablation_forensics_helpers.rs` (`149` L) |
| `src/application/ablation_telemetry.rs` | `336` | **`279`** | `71` | `src/application/ablation_telemetry_views.rs` (`105` L) |
| `src/application/ablation_vault_sensors.rs` | `308` | **`305`** | `45` | Re-exported `dispatch_entry_signal` from `ablation_policy_ops.rs` + shared `emit_flight_bb` |

---

## 3. `size_of`, Runtime RAM & 168 h Disk Projection

### 3.1 Verified `size_of` & Fixed Allocation Footprint

All compile-time `const _: () = assert!(...)` bounds and runtime checks are verified in `tests/v43_chassis_telemetry_tests.rs::test_struct_sizes_and_zero_alloc_invariants` and `tests/v421_forensic_antiliq_tests.rs::struct_sizes_zero_alloc_compile_and_runtime_assertions`:

| Struct / Component | Exact `size_of` | Compile / Test Assertion | Allocation & Fixed Runtime RAM |
|---|---:|---|---|
| `MarketBar1mSlot` | `240 B` | `<= 256 B` (`== 240 B`) | `24 * 240 B = 5,760 B` static array in `MarketBar1mTracker` (`0` heap allocs) |
| `EntryMicroSnap` | `32 B` | `<= 48 B` (`== 32 B`) | Inline inside `OpenPosition` & `ClosedTradeRecord` (`0` heap allocs) |
| `QueueFillRealism` | `12 B` | `== 12 B` | Inline inside `OpenPosition` & `ClosedTradeRecord` (`0` heap allocs) |
| `TradeTrajectory5` | `64 B` | `<= 64 B` (`== 64 B`) | Inline inside `OpenPosition` (`0` heap allocs) |
| `ExitMicroSnap` | `16 B` | `== 16 B` | Inline in `ClosedTradeRecord` / `VaultTradeRecord` (`0` heap allocs) |
| `TpCeilingDiag` | `12 B` | `<= 16 B` (`== 12 B`) | Inline inside `OpenPosition` & `ClosedTradeRecord` (`0` heap allocs) |
| `FlightSample1s` | `72 B` | `<= 96 B` (`== 72 B`) | `FlightRecorder` startup `Box` allocs: `rings` `24 * 60 * 72 B = 103,680 B` + `dedup_ns` `16 * 10 * 24 * 2 * 3 * 8 B = 184,320 B` + `tier_table` `10 * 16 B = 160 B` (plus `last_state` `1,728 B`, `last_sec` `192 B`; `0` per-tick heap allocs) |
| `Bg01Slot` / `Bg01Tracker` | `64 B` | `Bg01Slot == 64 B`; `[Bg01Slot; 128] == 8,192 B <= 12,288 B` (`12 KiB`) | Fixed `[Bg01Slot; 128]` array (`8,192 B`) inside `Bg01Tracker`, `0` heap allocs |

### 3.2 168 h Disk Projection (Incremental Telemetry Delta)

| Sensor / Stream | Target Artifact & Emission Scope | Projected 168 h Incremental Volume |
|---|---|---:|
| **`BV-01`** | `min_bid_l5_e8`, `min_ask_l5_e8` in `market_1m.jsonl` (`10,080` pulses × `24` syms) | `~10–12 MiB / 168 h` |
| **`BV-03` / `BV-05` / `BC-01` / `BC-04` / `BG-02` / `BG-03`** | Inline scalar fields in per-arm `trades.jsonl` | `~5–8 MiB / 168 h` |
| **`BV-04` / `ENG-01`** | `fast_dd_500bp` + per-tier `300 s` dedup + `trade_id` in `flight_blackbox_60s` (`events.jsonl`) | `~2–6 MiB / 168 h` |
| **`BV-06`** | `engine_rss_kib`, `feeder_rss_kib` in `feeder_status` (`RSS_15M` + lifecycle events) | `< 0.5 MiB / 168 h` |
| **`BG-01 [1T]`** | `post_tp_first_hit_60s` ONLY `M4_FortressV3` + `Tier100` (`events.jsonl`) | **`~0.8 MiB / 168 h`** |

---

## 4. Verified `ENG / BV / BC / BG -> file:line` Map

| Block / Sensor | Key Symbols & Behavior | Verified Location (`file:line`) |
|---|---|---|
| **`ENG-01`** | `FLIGHT_MAX_TIERS = 10`, `FAST_DD_500BP_MAX_SECS = 600`, `FLIGHT_DEDUP_LEN` (`16 * 10 * 24 * 2 * 3`) | `src/application/ablation_flight_recorder.rs:11-16` |
| **`ENG-01`** | `FlightBlackboxRecord` (`pub trade_id: u64`), `clamp_i128_to_i64` SSOT helper | `src/application/ablation_flight_recorder.rs:47-72` |
| **`ENG-01`** | `FlightRecorder` (`rings`, `dedup_ns`, `tier_table`), `slot_ready`, `prepare_slot` (`hawkes_rho = 0.0` reset & valid-ts guard) | `src/application/ablation_flight_recorder.rs:89-129` |
| **`ENG-01`** | `snapshot_samples_at` (`sec_epoch <= now_sec`), `resolve_tier_idx`, `should_emit_for_tier`, `should_emit_tier`, `try_build_record_with_tid` | `src/application/ablation_flight_recorder.rs:195-309` |
| **`ENG-01`** | `next_open_tid: Vec<u64>`, `open_trade_id`, `oid` assignment on first entry fill | `src/application/ablation_runner.rs:37,93`, `src/application/ablation_runner_step.rs:168,178-183`, `src/application/ablation_forensics.rs:76,133`, `src/application/ablation_policy.rs:146-153` |
| **`ENG-01`** | `emit_liq_blackbox((ai, rsi, tid), ...)`, shared `emit_flight_bb` | `src/application/ablation_vault.rs:153`, `src/application/ablation_vault_sensors.rs:174-264` |
| **`ENG-02`** | `7` refactored sub-modules (`stats_batch`, `ablation_ledger_ops`, `ablation_policy_ops`, `ablation_fifo_types`, `ablation_pruning_ops`, `ablation_forensics_helpers`, `ablation_telemetry_views`) | `src/domain/stats_batch.rs:1`, `src/application/ablation_ledger_ops.rs:1`, `src/application/ablation_policy_ops.rs:1`, `src/application/ablation_fifo_types.rs:1`, `src/application/ablation_pruning_ops.rs:1`, `src/application/ablation_forensics_helpers.rs:1`, `src/application/ablation_telemetry_views.rs:1` |
| **`ENG-02`** | Unified SSOT `PRUNE_EMERGENCY_MAE_BPS = NEAR_LIQ_10PCT_MAE_BPS` (`944.5`) & re-exports | `src/domain/signals/ablation_types.rs:32-33`, `src/application/ablation_pruning_state.rs:8`, `src/application/ablation_flight_recorder.rs:4` |
| **`ENG-02`** | `I128Visitor`, `de_i128` (`u64`/`i128` safe deserialization in `BookL2`), `SlotVetoDedup::should_emit` (`ts <= 0` guard), `i64::try_from(pulse_secs)`, shared `clamp_i128_to_i64` | `src/domain/signals/ablation_enums.rs:122-150`, `src/application/ablation_market_1m_types.rs:154-164`, `src/application/ablation_runner.rs:79-81`, `src/application/ablation_market_1m.rs:210` |
| **`ENG-03`** | `ORDERBOOK_MAX_LEVELS = 50`, `_opt_nonneg_int`, `FeederHealth.book_resyncs` | `scripts/live_feeder_bybit.py:102,235,258` |
| **`ENG-03`** | `OrderBookState` (`last_u`, `last_seq`, `top_n`, `needs_resync`), `prune_outer_levels` (`heapq`), `top5` (crossed-book auto-reset, zero `sorted()`) | `scripts/live_feeder_bybit.py:278-340` |
| **`ENG-03`** | `handle_bybit_orderbook` (`u`/`seq` continuity & `needs_resync` gating), `run_bybit_feed` active `unsubscribe`/`subscribe` resync | `scripts/live_feeder_bybit.py:767-829,1244-1276` |
| **`BV-01`** | `bid_l5_e8` & `ask_l5_e8` top-5 notional sums in Bybit `BookL2` emission & `LiveEvent::BookL2` deserialization | `scripts/live_feeder_bybit.py:830-842`, `src/domain/signals/ablation_types.rs:173-176` |
| **`BV-01`** | `feed_vault_sensors` -> `on_book_l2_sensor_l5`, `BIT_HAS_BID_L5`/`BIT_HAS_ASK_L5`, `MarketBar1mSlot` (`240 B`), `Market1mSymbol`, `upd_min`, `on_book_l2_with_l5`, `build_pulse_record` (honest `null` on `ticks_1m == 0`) | `src/application/ablation_runner_step.rs:35`, `src/application/ablation_vault_sensors.rs:128`, `src/application/ablation_market_1m_types.rs:16-17,30-31,96-99`, `src/application/ablation_market_1m.rs:23,97,135-136,295-298` |
| **`BV-03`** | `SymbolMicroState` (`ofi_10s_buckets`, `last_mark_e8`, `last_index_e8`, `hawkes_rho_at`, `ofi_10s_at`, `last_basis_bps`, `on_funding`) | `src/domain/signals/ablation_signals.rs:140-142,172-175,226-251,290` |
| **`BV-03`** | `EntryMicroSnap` (`32 B`), `capture_entry_micro_snap`, `apply_entry_fill_sensors`, `OpenPosition`/`ClosedTradeRecord`/`VaultTradeRecord` flattening | `src/application/ablation_v43_sensors.rs:15-26,90-105,179-200`, `src/application/ablation_policy.rs:156`, `src/application/ablation_telemetry.rs:31,108,267`, `src/application/ablation_vault_types.rs:94,183` |
| **`BV-04`** | `BIT_FAST_DD_500BP`, `FAST_DD_500BP_MAX_SECS = 600`, `FlightTrigger::FastDd500bp`, `on_fast_dd_500bp_check` | `src/application/ablation_trade_traj.rs:11,284-289`, `src/application/ablation_flight_recorder.rs:13,41-42`, `src/application/ablation_runner_step.rs:179-184`, `src/application/ablation_vault_sensors.rs:218-237` |
| **`BV-05`** | `FillReport.queue_wait_ms` & `f_rep` (`placed_ns` maker wait vs `0` taker), `QueueFillRealism` (`12 B`), `compute_l1_ratio_at_fill`, `apply_entry_fill_sensors` | `src/application/ablation_fifo_types.rs:48-49,107-123`, `src/application/ablation_v43_sensors.rs:29-36,157-200`, `src/application/ablation_policy.rs:156`, `src/application/ablation_telemetry.rs:33,110,268`, `src/application/ablation_vault_types.rs:96,184` |
| **`BV-06`** | `RSS_STATUS_INTERVAL_S = 900.0`, `read_feeder_rss_kib`, `emit_feeder_status`, `run_rss_logger`, `LiveEvent::FeederStatus::feeder_rss_kib` | `scripts/live_feeder_bybit.py:103,392-431,1436-1449`, `src/domain/signals/ablation_types.rs:224-225`, `src/interfaces/cli_paper_live.rs:158,162` |
| **`BV-06`** | `parse_statm_resident_kib`, `read_engine_rss_kib`, `record_feeder_status_rss`, `on_feeder_status_rss`, `VaultEventRecord::FeederStatus` / `feeder_rss` | `src/application/ablation_v43_sensors.rs:204-252`, `src/application/ablation_runner.rs:137-149`, `src/application/ablation_vault_sensors.rs:95-115`, `src/application/ablation_vault_events.rs:90-94,214-230` |
| **`BC-01`** | `PortfolioLedger::record_capacity_veto`, `try_entry_signal` `VetoLayer::SlotCap` hook, `vetoes_caused_while_open` | `src/application/ablation_ledger_ops.rs:110-116`, `src/application/ablation_policy_ops.rs:165`, `src/application/ablation_telemetry.rs:35,112,269`, `src/application/ablation_vault_types.rs:98,185` |
| **`BC-04`** | `TradeTrajectory5` (`64 B`), `max_mae_f32_bits`, `on_ladder_tick`, `age_at_max_mae_s`, `best_upnl_after_200bp_bps` | `src/application/ablation_trade_traj.rs:46-50,115-116,137-178,265-275`, `src/application/ablation_telemetry.rs:114-116,270-271`, `src/application/ablation_vault_types.rs:100-102,186-187` |
| **`BG-01 [1T]`** | `BG01_RING_CAP = 128`, `FirstHit1020`, `Bg01Slot` (`64 B`), `PostTpFirstHit60sRecord`, `Bg01Tracker` (`push_tp`, `on_book_mid`, `drain_eof`), `build_bg01_record` | `src/application/ablation_bg01_tracker.rs:9-218` |
| **`BG-01 [1T]`** | Strict `ArmId::M4FortressV3 && CapitalTier::tier100()` routing (active under `--no-post-close-telemetry`), `write_bg01_slot`, `VaultEventRecord::PostTpFirstHit60s` | `src/application/ablation_vault.rs:39,56-61,94,174-186,207-209,276-277`, `src/application/ablation_vault_events.rs:165-166` |
| **`BG-02`** | `ExitMicroSnap` (`16 B`), `capture_exit_micro_snap`, wired at `check_isolated_liquidation`, `fills` `Exit`, `close_eof_all` | `src/application/ablation_v43_sensors.rs:40-48,109-119`, `src/application/ablation_policy.rs:121,187`, `src/application/ablation_policy_ops.rs:72`, `src/application/ablation_telemetry.rs:118,272`, `src/application/ablation_vault_types.rs:104,188` |
| **`BG-03`** | `TpCeilingDiag` (`12 B`), `record_tp_target_diag`, `finalize_tp_diag`, `tp_set` / `place_entry_tp`, `BreakevenDecay` reset, `manage`, `build_ledger_close` | `src/application/ablation_v43_sensors.rs:52-60,122-153`, `src/application/ablation_hooks.rs:67-85,109-129`, `src/application/ablation_policy.rs:77-87,173`, `src/application/ablation_policy_ops.rs:43-47`, `src/application/ablation_telemetry.rs:37,120,228-229,273`, `src/application/ablation_vault_types.rs:106,189` |

---

## 5. JSON Key Parity Verification (`trades.jsonl`, `market_1m.jsonl`, `events.jsonl`) vs `VORTEX-5-EXPERIMENTAL`

All `BV-01`, `BV-03`, `BV-04`, `BV-05`, and `BV-06` schemas preserve `1:1` JSON key-name, type, and nullability parity against `VORTEX-5-EXPERIMENTAL`, while the `5` surgical additions (`BC-01`, `BC-04`, `BG-01 [1T]`, `BG-02`, `BG-03`) use strictly disjoint field/event names with `#[serde(default)]` backwards compatibility:

| Stream / Record Type | Sensor / Block | Exact Serialized JSON Keys | Type / Parity Contract |
|---|---|---|---|
| **`market_1m.jsonl`** (`Market1mSymbol`) | **`BV-01`** | `min_bid_l5_e8`, `min_ask_l5_e8` | `Option<i128>`; explicit `null` when `ticks_1m == 0` (`1:1` V5 parity) |
| **`trades.jsonl`** (`VaultTradeRecord` / `ClosedTradeRecord`) | **`BV-03`** | `entry_bid_l1_e8`, `entry_ask_l1_e8`, `entry_basis_bps`, `entry_ofi_10s`, `entry_hawkes_rho`, `entry_spread_bps` | Flattened `EntryMicroSnap` (`i64`, `i64`, `f32`, `f32`, `f32`, `f32`; `1:1` V5 parity) |
| **`trades.jsonl`** (`VaultTradeRecord` / `ClosedTradeRecord`) | **`BV-05`** | `queue_wait_ms`, `l1_ratio_at_fill`, `partial_fills` | Flattened `QueueFillRealism` (`u32`, `f32`, `u16`; `1:1` V5 parity) |
| **`trades.jsonl`** (`VaultTradeRecord` / `ClosedTradeRecord`) | **`BC-01`** | `vetoes_caused_while_open` | `u32` (Surgical `BC-01`) |
| **`trades.jsonl`** (`VaultTradeRecord` / `ClosedTradeRecord`) | **`BC-04`** | `age_at_max_mae_s`, `best_upnl_after_200bp_bps` | `Option<u32>`, `Option<i32>`; explicit `null` when unset (Surgical `BC-04`) |
| **`trades.jsonl`** (`VaultTradeRecord` / `ClosedTradeRecord`) | **`BG-02`** | `exit_sigma_60s_bps`, `exit_spread_byb_bps`, `exit_ofi_10s`, `exit_u_bin_bps` | Flattened `ExitMicroSnap` (`f32`, `f32`, `f32`, `f32`; Surgical `BG-02`) |
| **`trades.jsonl`** (`VaultTradeRecord` / `ClosedTradeRecord`) | **`BG-03`** | `tp_target_bps`, `exit_overshoot_bps`, `tp_clamped_16` | Flattened `TpCeilingDiag` (`f32`, `f32`, `u8`; Surgical `BG-03`) |
| **`events.jsonl`** (`event_type: "flight_blackbox_60s"`) | **`BV-04` / `ENG-01`** | `event_type`, `ts_ns`, `arm`, `tier`, `trade_id`, `symbol`, `side`, `trigger` (`"near_liq_10pct"` \| `"isolated_liquidation"` \| `"fast_dd_500bp"`), `entry_px_e8`, `mark_px_e8`, `mae_bps`, `dist_liq_pct`, `samples` (`sec_epoch`, `mid_e8`, `mark_e8`, `bid_l1_e8`, `ask_l1_e8`, `buy_vol_1s_e8`, `sell_vol_1s_e8`, `spread_bps`, `sigma_60s_bps`, `hawkes_rho`) | `1:1` V5 parity (`fast_dd_500bp` + `trade_id` + per-tier `300 s` dedup) |
| **`events.jsonl`** (`event_type: "feeder_status"`) | **`BV-06`** | `event_type`, `ts_ns`, `arm`, `status`, `detail`, `engine_rss_kib`, `feeder_rss_kib` | `u64`, `u64` KiB (`1:1` V5 parity; `0` on non-Linux) |
| **`events.jsonl`** (`event_type: "post_tp_first_hit_60s"`) | **`BG-01 [1T]`** | `event_type`, `ts_ns`, `arm`, `tier`, `trade_id`, `symbol`, `side`, `tp_target_bps`, `mo_5s_bps`, `mo_15s_bps`, `mo_60s_bps`, `post_mfe_60s_bps`, `post_mae_60s_bps`, `first_hit_10_20` (`"Plus20"` \| `"Minus10"` \| `"Timeout"`), `first_hit_ms`, `eof_truncated` | Emitted strictly for `M4_FortressV3` + `Tier100` even with `--no-post-close-telemetry` (Surgical `BG-01`) |
| **Feeder NDJSON** (`LiveEvent::BookL2` & `feeder_status`) | **`BV-01` / `BV-06`** | `BookL2`: `bid_l5_e8`, `ask_l5_e8`; `feeder_status`: `feeder_rss_kib` | Retrocompat via `#[serde(default)]` / `de_i128` (`1:1` V5 parity) |

---

## 6. Verbatim Blocking Gates 1–6 STDOUT

### Gates 1–3 (`cargo fmt`, `cargo clippy`, `cargo test --all-targets` — `124/124` PASS across `19` Suites)

```text
=== GATE 1: cargo fmt --all -- --check ===
GATE1_EXIT=0
=== GATE 2: cargo clippy --all-targets -- -D warnings ===
    Checking vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 5.26s
GATE2_EXIT=0
=== GATE 3: cargo test --all-targets ===
   Compiling vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `test` profile [unoptimized + debuginfo] target(s) in 15.52s
     Running unittests src\lib.rs (target\debug\deps\vortex_alfa-a216a8d1bd8b90ff.exe)

running 0 tests

test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

     Running unittests src\main.rs (target\debug\deps\vortex_alfa-e53f0a43f8dc11a2.exe)

running 0 tests

test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

     Running tests\adversarial_math_tests.rs (target\debug\deps\adversarial_math_tests-1e7b3596f2b1b423.exe)

running 11 tests
test test_causal_gk_ewma_closed_form_and_252_vs_365_scaling ... ok
test test_acklam_normal_inv_cdf_accuracy ... ok
test test_effective_rank_neff_uniform_collapsed_and_mixed ... ok
test test_garman_klass_closed_form_and_flat_bar ... ok
test test_holm_bonferroni_order_and_monotonicity ... ok
test test_equity_metrics_closed_form_252_vs_365 ... ok
test test_ledoit_wolf_identical_and_strict_dominance_closed_form ... ok
test test_dsr_cross_sectional_std_and_diag_never_passes ... ok
test test_moments4_closed_form_exact ... ok
test test_newey_west_closed_form_n8 ... ok
test test_vip0_ceil_fee_e8_and_book_roundtrip_asymmetry ... ok

test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

     Running tests\edge_cases_and_drift_tests.rs (target\debug\deps\edge_cases_and_drift_tests-2a9b90ac347a6026.exe)

running 6 tests
test test_dust_notional_crossed_book_and_invalid_ohlc_rejected ... ok
test test_reject_non_finite_across_all_core_components ... ok
test test_volatility_and_portfolio_metrics_guards ... ok
test test_zero_variance_never_passes_or_nans ... ok
test test_equity_ledger_10000_trades_zero_drift ... ok
test test_cli_chassis_info_end_to_end ... ok

test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.48s

     Running tests\hyper1200_v1v2_parity.rs (target\debug\deps\hyper1200_v1v2_parity-78f6c4d3a9711717.exe)

running 5 tests
test dimensional_e8_exactness_four_tiers ... ok
test arm_policy_matrix_11_arms_hyper1200_parity ... ok
test compute_max_stub_cost_e8_edge_cases_and_no_overflow ... ok
test non_regression_baby_immunity_stub_age_and_prune_antistub_to_gc ... ok
test e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards ... ok

test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.89s

     Running tests\paper_live_ablation_tests.rs (target\debug\deps\paper_live_ablation_tests-05121eb56b3c703a.exe)

running 12 tests
test t5_m2_green_opt_sv_closed_form ... ok
test t4_multi_slot_governance_caps_convex_imbalance_and_btc_shield ... ok
test t11_full_position_closed_trade_counting_anti_wr_inflation ... ok
test t1_dual_clock_causality_and_inflight_vulnerability ... ok
test t2_conservative_fifo_l1_queue_partial_postonly_and_price ... ok
test t7_binance_fair_value_ewma60_early_queue_abort_and_pfqi_2s ... ok
test t6_hawkes_causal_o1_adaptive_baseline_non_saturation_and_relaxation ... ok
test t8_m3_sprt_sl_dyn_timeout180_trailing_and_escape ... ok
test t3_i128_accounting_1000_fills_funding_isolated_liq_eof_zero_drift ... ok
test t9_bit_for_bit_zero_lookahead ... ok
test t10_cli_paper_live_ablation_end_to_end ... ok
test t12_v12_open_positions_and_closed_trades_jsonl ... ok

test result: ok. 12 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.09s

     Running tests\v13_1_redteam_edge_tests.rs (target\debug\deps\v13_1_redteam_edge_tests-fc2c7b70494d9c76.exe)

running 5 tests
test redteam_2_dual_clock_rtt_reentry_and_tp_collision ... ok
test redteam_3_bidirectional_30m_cooldown_short_to_long_and_tier_isolation ... ok
test redteam_1_flash_gap_liquidation_precedence_zero_disguise ... ok
test redteam_4_hourly_funding_settlement_and_level2ab_reconciliation ... ok
test redteam_5_release_binary_deep_deficit_and_observatory_store ... ok

test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.72s

     Running tests\v13_1_survival_hotfix_tests.rs (target\debug\deps\v13_1_survival_hotfix_tests-b40d3fa9220e5454.exe)

running 6 tests
test test_2_level2a_double_emergency_simultaneous_no_global_cooldown ... ok
test test_6_treasury_175_350_and_full_emergency_coverage_zero_drift ... ok
test test_5_prune_antistub_bug_repro_and_genuine_stub_positive_control ... ok
test test_3_level2b_chronic_preserves_sf_net_1to1_and_15m_cooldown ... ok
test test_4_per_symbol_30m_cooldown_post_emergency_event_time ... ok
test test_1_level2a_unconditional_all_5_tiers_sf_zero_and_vault_locked ... ok

test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.63s

     Running tests\v13_foundation_isolation_tests.rs (target\debug\deps\v13_foundation_isolation_tests-ba1c359ced939eaf.exe)

running 3 tests
test symbol_mask_bounds_and_shift_overflow_safety ... ok
test future_m4_18_pairs_plugin_readiness ... ok
test registry_order_and_disjoint_arm_isolation ... ok

test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

     Running tests\v13_prompt0_infra_tests.rs (target\debug\deps\v13_prompt0_infra_tests-79dd5f0a2a2d1513.exe)

running 3 tests
test dormant_v13_hooks_unit_and_integration ... ok
test tiers_5_scales_zero_drift ... ok
test isolated_vaults_zero_cross_contamination ... ok

test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.15s

     Running tests\v13_prompt1_m3_treasury_tests.rs (target\debug\deps\v13_prompt1_m3_treasury_tests-acc012c6acb64cc3.exe)

running 4 tests
test m3_c01_imbalance_and_loose_cap ... ok
test treasury_option_a_plus_exact_waterfall_and_hwm ... ok
test surgical_pruning_levels_0_1_2_exact_rules ... ok
test golden_parity_frozen_m0_m1_m2_and_m3_5tiers_vaults ... ok

test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.97s

     Running tests\v13_prompt2_m1_hivol_tests.rs (target\debug\deps\v13_prompt2_m1_hivol_tests-241866747ced1b43.exe)

running 4 tests
test m1_hivol_universe_invariants ... ok
test m1_shares_m2_steroids_core_and_treasury_identity ... ok
test frozen_parity_m0_m2_m3_on_golden_tape ... ok
test symbol_mask_strict_disjoint_isolation_25_specs ... ok

test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.48s

     Running tests\v13_prompt3_m4_18coins_tests.rs (target\debug\deps\v13_prompt3_m4_18coins_tests-661f7e3072813e48.exe)

running 4 tests
test m4_universe_18_invariants ... ok
test frozen_parity_m0_m1_m2_m3_on_golden_tape ... ok
test m4_slot_cap_parity_with_m3_and_causal_diffs_present ... ok
test full_25_portfolios_5_isolated_vaults_zero_drift ... ok

test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.62s

     Running tests\v41_b_cycle_engine_tests.rs (target\debug\deps\v41_b_cycle_engine_tests-3e6c2b4352bf7fc9.exe)

running 8 tests
test test_net_50_50_carve_out_exact_e8_with_partial_and_full_debt_repayment ... ok
test test_no_qfix_extended_only_30m_liq_cooldown_and_no_e6_cap ... ok
test test_sigma_60s_120_gate_cycle_only_and_ref_frozen ... ok
test test_tp_standard_preserved_and_post_close_emits_tier_names ... ok
test test_carve_out_eliminates_g_le_0_deadlock ... ok
test test_m3_cycle_v1_v2_isolated_on_standard_12_and_zero_v3_symbols ... ok
test test_baby_immunity_spares_young_healthy_reds_and_cuts_flash_crash ... ok
test test_uniform_tier_naming_44_portfolios_e2e_zero_drift ... ok

test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 3.08s

     Running tests\v41_chassis_forensic_tests.rs (target\debug\deps\v41_chassis_forensic_tests-6466d152d110cb8c.exe)

running 8 tests
test test_post_close_slot_size_le_96_and_zero_alloc_ring_wrap ... ok
test test_post_close_eof_partial_horizons_none ... ok
test test_last_exit_px_eliminates_vwap_partial_exit_artifact ... ok
test test_per_fill_bbo_isolation_cross_symbol_release ... ok
test test_echo_zero_queue_abort_suppressed_and_multitier_preserved ... ok
test test_post_close_tick_by_tick_barriers_exact_order ... ok
test test_regime_1m_emits_mid_e8_100pct_even_without_trades ... ok
test test_feeder_status_wired_and_cycle_compound_e8_accurate ... ok

test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.58s

     Running tests\v421_forensic_antiliq_tests.rs (target\debug\deps\v421_forensic_antiliq_tests-60cc483b43bc0d67.exe)

running 12 tests
test flight_recorder_out_of_order_ts_and_i128_overflow_zero_panics ... ok
test drawdown_ladder_emitted_on_eof_mtm_and_all_close_reasons ... ok
test drawdown_ladder_recovery_after_500bp_to_tp ... ok
test drawdown_ladder_isolated_liquidation_non_decreasing_milestones ... ok
test funding_tick_retrocompat_without_mark_or_index_never_fabricates_index ... ok
test drawdown_ladder_clean_tp_all_null ... ok
test struct_sizes_zero_alloc_compile_and_runtime_assertions ... ok
test market_1m_enrichment_mark_index_basis_funding_l1_vol_hawkes_and_carryover ... ok
test flight_recorder_near_liq_and_liq_dump_chronological_and_dedup_300s_inter_tier ... ok
test flight_recorder_zero_events_in_normal_operation ... ok
test e2e_44_portfolios_strategy_invariance_and_accounting_parity ... ok
test shield_veto_signal_tier100_only_dedup_1m_storm_and_volcap ... ok

test result: ok. 12 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.95s

     Running tests\v42_chassis_forensic_tests.rs (target\debug\deps\v42_chassis_forensic_tests-18712cca9270b69e.exe)

running 7 tests
test test_trade_trajectory_5_size_le_40_stub_to_nonstub_30m_snap_and_be_touch ... ok
test test_slot_veto_signal_dedup_60s_and_strict_gate_exclusivity ... ok
test test_market_1m_slot_size_le_96_ohlc_min_l1_depth_and_carryover ... ok
test test_open_snap_15m_cadence_and_reconciliation ... ok
test test_disk_weight_reduction_market_1m_vs_duplicated_regime ... ok
test test_no_post_close_telemetry_flag_zero_alloc_and_zero_events ... ok
test test_full_e2e_v42_chassis_11_arms_44_portfolios_zero_drift ... ok

test result: ok. 7 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.90s

     Running tests\v42_fortress_v3_tests.rs (target\debug\deps\v42_fortress_v3_tests-f8542c2e1184e95d.exe)

running 6 tests
test test_arm_matrix_11_arms_canonical_order_m1_m3_m4_and_m3_no_fortress ... ok
test test_m_cum_329_t_crit_41705_and_12_causal_differentials ... ok
test test_storm_shield_a24_hysteresis_exact_parity_72_to_40_zero_lookahead ... ok
test test_fortress_v3_drain_only_preserves_open_exits_tp_hyper1200_and_cycle_flush ... ok
test test_full_e2e_11_arms_44_portfolios_zero_drift ... ok
test test_fortress_v3_parity_with_v1_when_calm_and_divergence_on_storm ... ok

test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.73s

     Running tests\v43_chassis_telemetry_tests.rs (target\debug\deps\v43_chassis_telemetry_tests-799457c62b73894a.exe)

running 10 tests
test test_bv06_engine_rss_kib_zero_panic_cross_platform ... ok
test test_bv01_l5_depth_and_carryover_honest_null ... ok
test test_bg02_exit_micro_snap_and_bg03_tp_ceiling_diag ... ok
test test_bv03_entry_micro_snap_and_bv05_queue_realism_populated ... ok
test test_struct_sizes_and_zero_alloc_invariants ... ok
test test_bc04_age_at_max_mae_and_best_upnl_after_200bp_strictly_causal ... ok
test test_bc01_vetoes_caused_while_open_slot_cap_and_side_cap_attribution ... ok
test test_bg01_post_tp_first_hit_60s_only_m4f3_tier100_plus20_minus10_timeout_under_no_post_close ... ok
test test_eng01_and_bv04_flight_recorder_per_tier_dedup_trade_id_fast_dd_500bp_zero_future ... ok
test test_strategy_invariance_11x4_zero_drift_exact_parity ... ok

test result: ok. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.58s

     Running tests\v4_cycle_flush_tests.rs (target\debug\deps\v4_cycle_flush_tests-76a1b2d1b6ea62ac.exe)

running 5 tests
test closed_form_theta_v1_v2_and_zero_drift ... ok
test post_ceiling_limbo_regime_monotonic_without_forced_close ... ok
test hwm_lock_after_isolated_liquidation_partial_and_full_recovery ... ok
test cycle_flush_spares_baby_closes_mature_red_preserves_green_and_handles_zero_reds ... ok
test full_11_arms_11_vaults_44_portfolios_24_symbols_e2e ... ok

test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 2.36s

     Running tests\v4_redteam_edge_tests.rs (target\debug\deps\v4_redteam_edge_tests-5fb0d187fb3e8c56.exe)

running 5 tests
test redteam_5_pathological_guards_zero_panic_nan_overflow_drift ... ok
test redteam_2_real_5x_liq_and_isolated_bidirectional_30m_cooldown ... ok
test redteam_4_v41_two_state_fsm_no_entry_freeze_and_baby_vs_mature_flush ... ok
test redteam_3_preserved_l0_antistub_and_l1_breakeven_decay_on_cycle_arms ... ok
test redteam_1_no_zombie_stops_cycle_arms_vs_ref_control ... ok

test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.44s

GATE3_EXIT=0
```

### Gates 4–5 (`cargo build --release` & Python `py_compile` + `unittest`)

```text
=== GATE 4: cargo build --release ===
   Compiling vortex-alfa v0.1.0 (D:\Desarrollo\VORTEX-ALFA-4)
    Finished `release` profile [optimized] target(s) in 28.75s
GATE4_EXIT=0
=== GATE 5: Python py_compile & unittest ===
PY_COMPILE_EXIT=0
test_1000pepeusdt_bybit_and_binance_subcent_precision (scripts.tools.test_v4_integration.TestV4Integration.test_1000pepeusdt_bybit_and_binance_subcent_precision) ... ok
test_bv01_l5_notional_sums_and_bv06_feeder_rss_kib (scripts.tools.test_v4_integration.TestV4Integration.test_bv01_l5_notional_sums_and_bv06_feeder_rss_kib) ... ok
test_bybit_10_topic_chunking_and_binance_urls (scripts.tools.test_v4_integration.TestV4Integration.test_bybit_10_topic_chunking_and_binance_urls) ... ok
test_bybit_ws_reconnect_rollover_once (scripts.tools.test_v4_integration.TestV4Integration.test_bybit_ws_reconnect_rollover_once) ... [feeder warn] bybit_linear disconnected: forced drop before rollover
ok
test_deploy_v4_static_and_dry_run_contracts (scripts.tools.test_v4_integration.TestV4Integration.test_deploy_v4_static_and_dry_run_contracts) ... ok
test_eng03_crossed_book_auto_resync_and_outer_pruning (scripts.tools.test_v4_integration.TestV4Integration.test_eng03_crossed_book_auto_resync_and_outer_pruning) ... ok
test_eng03_orderbook_seq_gap_disorder_and_resync (scripts.tools.test_v4_integration.TestV4Integration.test_eng03_orderbook_seq_gap_disorder_and_resync) ... ok
test_feeder_24_symbol_universe_and_cli_parity (scripts.tools.test_v4_integration.TestV4Integration.test_feeder_24_symbol_universe_and_cli_parity) ... ok
test_release_binary_24_sym_11_arm_11_vault_44_portfolio_e2e (scripts.tools.test_v4_integration.TestV4Integration.test_release_binary_24_sym_11_arm_11_vault_44_portfolio_e2e) ... ok
test_v4_telegram_security_and_zero_legacy_or_hardcoded_secrets (scripts.tools.test_v4_integration.TestV4Integration.test_v4_telegram_security_and_zero_legacy_or_hardcoded_secrets) ... ok

----------------------------------------------------------------------
Ran 10 tests in 1.704s

OK
GATE5_EXIT=0
```

### Gate 6 (4 Leyes D + Scope + Hygiene)

```text
=== GATE 6: 4 Leyes D + Scope + Hygiene ===
TOTAL_SRC_RS=73 MAX_SRC_LINES=336 FILES_OVER_350=0
TOP_10_SRC_LINES:
  336 src/application/ablation_metrics.rs
  333 src/domain/signals/ablation_signals.rs
  331 src/domain/types.rs
  331 src/application/ablation_flight_recorder.rs
  330 src/application/ablation_market_1m.rs
  329 src/domain/signals/ablation_types.rs
  322 src/application/ablation_trade_traj.rs
  319 src/application/ablation_cycle_flush.rs
  315 src/application/ablation_vault_summary.rs
  312 src/application/ablation_vault_events.rs
REFACTORED_HEADROOM:
  251 src/application/ablation_ledger.rs
  223 src/domain/stats.rs
  222 src/application/ablation_policy.rs
  232 src/application/ablation_fifo.rs
  209 src/application/ablation_pruning.rs
  205 src/application/ablation_forensics.rs
  279 src/application/ablation_telemetry.rs
  305 src/application/ablation_vault_sensors.rs
FORBIDDEN_SRC_HITS=0
BOM_HITS=0 CR_HITS=0 PYCACHE_DIRS=0
FORBIDDEN_DIFF_START
FORBIDDEN_DIFF_END
```
