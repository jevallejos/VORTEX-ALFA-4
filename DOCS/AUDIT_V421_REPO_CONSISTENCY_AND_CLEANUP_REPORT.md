# VORTEX-ALFA-4.2.1 — Repository Consistency, Dead-Code & Pre-V4.3 Cleanup Audit Report

> **Posture**: `100% LOCAL / OFFLINE / ZERO-DEPLOY / ZERO-GIT-COMMIT` | **Live Engine**: `VORTEX-ALFA-4.2.1` (`DIAGNOSTIC_ABLATION_ONLY`) | **Matrix**: `11` arms × `4` tiers = `44` portfolios (`M1 -> M3 -> M4`, `12` causal differentials, `0` Fortress in `M3`, `:8794` & Telegram tag `F3`: `M1F3` / `M4F3`) | **Multiple Testing**: `M_cum_live = 329` (`t_crit = 4.1705`) | `M_cum_research = 391` (`-> 393` on Monday 168h Blind Gate, `K_prereg_v2 = 2`, `t_crit alpha=0.01 = 4.2108`) | **SCAR-LOCK**: `0` live strategy/signal/threshold/accounting changes

---

## 1. Executive Summary

This Wave 3 Single-Source-of-Truth (SSOT) audit certifies repository consistency, pre-V4.3 cleanup hygiene, dead-code remediation, and documentation synchronization across `D:\Desarrollo\VORTEX-ALFA-4` ahead of the Monday 168h Blind Out-of-Sample Gate (`oos_split_pulse = 4320`):

- **External Archive Executed & Verified**: `123` superseded items (`1,179` regular files, `5,338,783,574` B = `5,091.4608 MiB`) were moved out of the active repository into `D:\Desarrollo\VORTEX-ALFA-4-ARCHIVE\20261218_pre_v43_cleanup\`, backed by `ARCHIVE_MANIFEST_SHA256.json` (`398,898` B, `created_utc: 2026-12-18T20:04:12Z`, `hash_failures: 0`).
- **Active Repository Footprint Slimmed**: `DOCS/` retains `7` canonical active files (`INDEX.md`, this consistency report, `3` current V4.2.1/V4.3 certificates/autopsies, and `2` frozen ex-ante JSON universe fixtures); `data_local/` retains `3` frozen benchmark/audit directories (`133` files, `1,167.71 MiB`); `scripts/research/` retains `6` active items (`18` files) split cleanly between the frozen Blind Gate runner (`lab_v43_antiliq*`) and the `K = 0` 89h liquidation autopsy (`lab_v421_89h_liq_autopsy/`).
- **Dead-Code & Incongruence Remediation (`9` Part A fixes)**: Removed unused Rust post-close conversion helpers, purged dead Python/JS constants and unused helpers across feeder/observatory/Telegram/tooling, fixed `certify_v4_e2e.py` `data_local/` prefix recognition (`"audit_v421_"`), updated `test_py_c02_c03_fixes.py` to the `44`-portfolio / `M_cum_ref = 329` contract, aligned all live banners/headers (`deploy/v4/*`, `:8794`, Telegram, feeder UA) to `VORTEX-ALFA-4.2.1`, and reconciled `mod_d_taxonomy_report.py` (`338` L) + `AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md` with Doc 17 Pilar 2 sensor IDs (`k_budget_spent = 0`).
- **Preserved Surface & V4.3 Backlog (`14` Part B items)**: Audited and intentionally left unchanged (`0` live behavior diff today) the `v2.0-clean-core` library surface, FlightRecorder inter-tier dedup and ordering properties, StormShield calendar-minute phase characteristics, feeder `OrderBookState` hardening candidates, `src/` 350-line headroom watch items, and frozen JSON/test identifier names.
- **4 Leyes D Compliance**: `64` `.rs` files in `src/` (`12,522` total lines, `MAX_SRC_LINES = 349 <= 350` at `src/application/ablation_ledger.rs`), `18` Rust test suites (`25,236` lines, `114/114` tests PASS), `3` Cargo dependencies (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`, `0` dev-deps), `0` `unsafe`/`unwrap`/`expect`/`panic!`, exact `i128 E8` arithmetic (`drift_e8 == 0`), `100%` UTF-8 without BOM + pure LF (`\n`), `0` `__pycache__` directories, and `0` forbidden legacy tokens.

---

## 2. Canonical `VORTEX-LAMBDA` Contract (`Docs 12, 13, 14, 17`)

### 2.1 Live Matrix, Arm Order & Multiple-Testing Budgets

| Contract Item | Sealed Canonical Value | Notes / Parity Target |
|---|---|---|
| **Live Version & Mode** | `VORTEX-ALFA-4.2.1` (`DIAGNOSTIC_ABLATION_ONLY`) | Offline/local telemetry & ablation lab; `0` live prod behavior change |
| **Portfolio Matrix** | `11` arms × `4` tiers = `44` portfolios | `11` isolated vaults + unified `market_1m.jsonl`; `12` causal differentials |
| **Canonical Arm Order (`M1 -> M3 -> M4`)** | `M1Ref`, `M1CycleV1`, `M1CycleV2`, `M1FortressV3`, `M3Ref`, `M3CycleV1`, `M3CycleV2`, `M4Ref`, `M4CycleV1`, `M4CycleV2`, `M4FortressV3` | `0` Fortress arm in `M3`; short visual tag `F3` on `:8794` & Telegram (`M1F3` / `M4F3`) |
| **Capital Tiers (`4`)** | `Tier100`, `Tier200`, `Tier1000`, `Tier2000` | Uniform `--tiers 100,200,1000,2000` across CLI, vaults, web, Telegram, systemd |
| **Live Multiple Testing** | `M_cum_live = 329`, `t_crit = 4.1705` | Enforced across Rust summary, `web_observatory`, `certify_v4_e2e.py`, and tests |
| **Research Multiple Testing** | `M_cum_research = 391` (`-> 393` on Monday 168h Blind Gate) | `K_prereg_v2 = 2` (`CPE_L1_COLLAPSE`, `CPE_COMBO_L1_FLOW`), `oos_split_pulse = 4320`, `t_crit alpha=0.01 = 4.2108` |

### 2.2 Sealed Live Parameters & Active V4.2.1 Sensors

- **StormShield (`A2.4`)**: `72.0 / 40.0 bps` literal activation/release thresholds (`n4 >= 120` 1m closed samples; `src/application/ablation_storm_shield.rs:4-5`).
- **VolCap**: `120 bps` (`CYCLE_MAX_ENTRY_SIGMA_60S_BPS = 120.0`, `src/domain/arms/m2_steroids_core.rs:17`).
- **Hyper1200**: `12.00 bps W_op` (`HYPER1200_CAP_WOP_SCALED = 120_000`, `tau_0 = 30m`, `FR < 15%`).
- **CycleFlush**: `T_init = 24.0 h` / `theta_max = 35%` / `KEEP_30M` (`BABY_IMMUNITY_MAX_AGE_NS == 30m`) / `NET_50_50` / `Liq-Debt Carve-Out`.
- **Pruning & Telemetry**: `0` fractional-unit pruning; `--no-post-close-telemetry` default in prod (`deploy/v4/run_v4_168h.sh`).
- **5 Active V4.2.1 Sensors**:
  1. `market_1m` enriched (`Mark`/`Index`/`Basis`/`Funding` + asymmetric `Bid`/`Ask` L1 + Buy/Sell `Vol` + `Hawkes`).
  2. Feeder `indexPrice` carryover + `mark_px_e8` (`TickerState`, zero new WS sockets).
  3. `DrawdownLadder` (`TradeTrajectory5`, `48 B` inline in `trades.jsonl`).
  4. `FlightRecorder` (`1 Hz × 60 s` `72 B` ring buffer `103,680 B` `Box`, `flight_blackbox_60s`).
  5. `ShieldVetoDedup` (`shield_veto_signal` `Tier100`-only `1/min` dedup).

### 2.3 Sealed V4.3 Pilar 2 Sensors (`Doc 17`, ZERO Reassignment)

| Canonical ID | Target Stream / Scope | Sealed Specification |
|---|---|---|
| `BV-01` | `market_1m.jsonl` | `min_bid_l5_e8` & `min_ask_l5_e8` (L1/L5 collapse visibility) |
| `BV-03` | `trades.jsonl` | `EntryMicroSnap` inline per trade at entry (`T0` microstructure proxy) |
| `BV-04` | `flight_blackbox_60s` | Trigger `fast_dd_500bp` (`sec_to_mae_500 <= 600 s`, dedup `300 s`) |
| `BV-05` | `trades.jsonl` | `queue_wait_ms`, `partial_fills`, `l1_ratio_at_fill` (fill-ratio / execution drag) |
| `BV-06` | `feeder_status` | `engine_rss_kib` & `feeder_rss_kib` (`/proc/self/statm`) every `15 min` (infra telemetry) |
| **Parked post-V4.3** | Deferred | `BV-02`, `BV-07`, `BC-01..BC-06` (zero reassignment of `BV-01..BV-06` IDs) |

---

## 3. Verified External Archive & Active Repository Layout

### 3.1 External Archive Manifest (`D:\Desarrollo\VORTEX-ALFA-4-ARCHIVE\20261218_pre_v43_cleanup\`)

- **Manifest File**: `ARCHIVE_MANIFEST_SHA256.json` (`398,898` B, `created_utc: 2026-12-18T20:04:12Z`, `hash_failures: 0`).
- **Total Archived & Freed**: `123` items, `1,179` regular files, `5,338,783,574` B (`5,091.4608 MiB`).

| Archive Category | Items Moved | Regular Files | Bytes Freed | MiB Freed | Contents Summary |
|---|---:|---:|---:|---:|---|
| `DOCS/` | `41` | `41` | `1,565,156` | `1.4926` | Historical cycle, feasibility, and intermediate audit reports superseded by V4.2.1/V4.3 SSOT |
| `scripts_research/` | `45` (`8` dirs + `37` files) | `88` | `4,495,498` | `4.2872` | Historical offline feasibility/audit/frontier/ablation research scripts & modules |
| `scripts_tools/` | `1` | `1` | `3,146` | `0.0030` | `scripts/run_pilot_15m.ps1` (obsolete Windows 15-minute pilot launcher) |
| `data_local/` | `36` | `1,049` | `5,332,719,774` | `5,085.6779` | Historical `audit_v3_*`, `audit_v4_*`, non-EOF `audit_v41_*`, `audit_v42_4h`, and intermediate `audit_v421_{2h,20h,24h,25h,38h,61h,65h}` snapshots |
| **Total** | **`123`** | **`1,179`** | **`5,338,783,574`** | **`5,091.4608`** | `hash_failures: 0` |

### 3.2 Remaining Active Repository Artifacts

- **`DOCS/` (`7` active files)**:
  1. `DOCS/INDEX.md` — rebuilt `VORTEX-ALFA-4.2.1` SSOT entrypoint & module registry.
  2. `DOCS/AUDIT_V421_REPO_CONSISTENCY_AND_CLEANUP_REPORT.md` — this cleanup & consistency audit certificate.
  3. `DOCS/PHASE_V421_FORENSIC_VAULT_REPORT.md` (`15,036` B, `128` L) — Forensic Anti-Liquidation Vault & Sync UI certificate.
  4. `DOCS/LAB_V43_ANTILIQ_V2_72H_PREREG_REPORT.md` (`18,691` B, `200` L) — Frozen V4.3 V2 72.0h Dev & Monday 168h Blind Gate Pre-Registration.
  5. `DOCS/AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md` (`15,226` B, `169` L) — `K = 0` 89.17h `IsolatedLiquidation` forensic autopsy (`m_cum_research = 391` untouched).
  6. `DOCS/v13_hivol_universe_ex_ante.json` (`52,690` B, `1,722` L) — Frozen ex-ante `HIVOL_12` snapshot.
  7. `DOCS/v13_extra6_universe_ex_ante.json` (`45,609` B, `1,513` L) — Frozen ex-ante `EXTRA_6` snapshot.
- **`data_local/` (`3` frozen directories, `133` files, `1,167.71 MiB`)**:
  - `audit_v41_eof_final/` (`39` files, `159.38 MiB`) — prior EOF baseline for `--v41-dir` cross-comparison.
  - `audit_v421_72h/` (`47` files, `448.40 MiB`) — `72.0 h` pre-registration reference vault.
  - `audit_v421_89h/` (`47` files, `559.93 MiB`) — `89.35 h` live vault (`v4_run_1797297307911698424`) for `K = 0` autopsy.
- **`scripts/research/` (`6` top-level items, `18` files)**:
  - **Frozen Blind Gate**: `lab_v43_antiliq/` (`8` files), `lab_v43_antiliq_runner.py` (`190` L), `test_lab_v43_antiliq.py` (`757` L).
  - **Active `K = 0` 89h Autopsy**: `lab_v421_89h_liq_autopsy/` (`6` files, incl. `mod_d_taxonomy_report.py` `338` L), `audit_v421_89h_isolated_liq.py` (`223` L), `test_audit_v421_89h_isolated_liq.py` (`337` L).

---

## 4. Dead Code & Incongruence Audit Matrix

### 4.1 Part A — Corrected Now (Zero Live Behavior Change)

| # | Target Scope | Remediation Applied | Verification / Effect |
|---:|---|---|---|
| 1 | `src/application/ablation_post_close.rs:5,107` (pre-edit; `285 -> 280` L) | Removed dead `PostCloseSlot::to_vault_event` method and unused `ablation_vault_events::*` wildcard import | Cleaner dead-code-free Rust core; Law 3 headroom improved |
| 2 | `src/application/ablation_vault_events.rs:5,163-192` (pre-edit; `321 -> 291` L) | Removed dead `VaultEventRecord::from_post_close` constructor and unused `PostCloseSlot` import (kept `HitFirst` & `PostCloseUpdate`) | `-30` lines dead glue; `0` telemetry schema diff |
| 3 | `scripts/tools/certify_v4_e2e.py:47-59,373,517,844,1008` (`1,018` L) | Added `"audit_v421_"` to `allowed_dl_prefixes`, removed dead `EXPECTED_UNIVERSE_COUNTS`, aligned docstrings/banners to `VORTEX-ALFA-4.2.1` | Fixes `Cert A` failure on retained `72h`/`89h` vaults |
| 4 | `scripts/tools/test_py_c02_c03_fixes.py` (`690` L) | Updated `2` failing assertions (`m_cum_ref == 329`, `t_crit_ref == 4.1705`, `44` portfolios / `11` arms `M1->M3->M4`, Fortress + Cycle arms excluded from `PilotStateStore` Ref filter) | `7/7` tests aligned with `V4.2.1` |
| 5 | `scripts/live_feeder_bybit.py:35,95,108,187-188` (`1,490` L) | Removed dead `OPERABLE_SYMBOLS`, `BYBIT_SUB_BATCH_SIZE`, `BINANCE_STREAMS_BBO`, `BINANCE_STREAMS_TRADE`; updated `USER_AGENT = "VORTEX-ALFA-4/4.2.1-LiveFeeder"` | Zero wire-format or WS subscription change |
| 6 | `scripts/vortex_alfa4_telegram.py:2,26,44-53,72,1811-1812` (`1,882` L) & `test_v4_telegram.py` (`1,761` L) | Added `flight_blackbox_60s` & `shield_veto_signal` to `_IGNORED_EVENT_TYPES`, removed dead `VAULT_DIR_BY_ARM`, updated `DEFAULT_TAG = "🧬 [VORTEX-ALFA-4.2.1 | CICLOS $0]"` | Zero noisy forensic event spam on Telegram; `11/11` TG tests |
| 7 | `scripts/vortex_paper_ablation_web.py` (`397` L), `scripts/web_observatory/*.py` (`10` mods, `4,291` L), `test_v4_web_observatory.py` (`1,624` L), `test_v4_integration.py` (`950` L) | Removed dead `cycle_variant_for_arm` (`__init__.py`), `compress_series` (`goal_metrics.py`), and `jumpCell` (`ui_app_js.py`); aligned all HTML/JS/API/Audit/UA strings to `VORTEX-ALFA-4.2.1` | Consistent `:8794` headers & UI; `< 25 MiB` `tracemalloc` preserved |
| 8 | `deploy/v4/*` (`install_v4_tokio.sh`, `run_v4_web.sh`, `3` `.service` files) | Updated comments, unit `Description=`, and runbook headers to `VORTEX-ALFA-4.2.1` | `0` functional changes; `bash -n` & `--dry-run` clean |
| 9 | `scripts/research/lab_v421_89h_liq_autopsy/mod_d_taxonomy_report.py` (`338` L `<= 340` L) & `DOCS/AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md` (`15,226` B) | Reconciled `NEFF_14` -> `MIXED_HOT_CALM` (matching Table 4 F3 `PURE_CALM_SWAN` `$568.21` vs `PRE_ENTRY_T0` `$744.32`), labeled `**Gap Audit (FR-DEDUP-300S, non-BV)**`, mapped `BV-01, BV-03, BV-04, BV-05, BV-06` 1:1 with Doc 17 | `k_budget_spent = 0`, `8/8` tests PASS, `exact_e8_conservation_pass=True` |

### 4.2 Part B — Preserved Intentionally / Documented for V4.3 (Zero Live Behavior Change Today)

| # | Location (`file:line`) | Observation / Rationale | V4.3 / Future Disposition |
|---:|---|---|---|
| 1 | `src/domain/{fees.rs:155, ports.rs:6-13, types.rs:215,325, volatility.rs:109}` | `v2.0-clean-core` library surface (`candle_roundtrip_net_bps`, `MarketTapeReader`/`CandleSeriesReader`/`ReportSink`, `Candle`/`TapeEvent`, `CausalGkEwma`) | Preserved intentionally untouched as SSOT domain library API |
| 2 | `src/application/ablation_flight_recorder.rs:16,111,233-253` & `ablation_vault_sensors.rs:175-180,207-218` | Tier-blind `dedup_ns` (`(arm_idx, si, side, trigger)`, `300s`) suppressed `81/144` liqs across tiers in 89h audit | V4.3 Pilar 2: upgrade to per-tier / per-position flight ring |
| 3 | `src/application/ablation_vault_sensors.rs:172-183` | `mark_near_liq_10pct_fired()` runs before `try_build_record()` succeeds; dedup-suppressed sibling tiers permanently lose `near_liq_10pct` eligibility | Fix together with V4.3 per-tier/per-position ring (`#2`) |
| 4 | `src/application/ablation_flight_recorder.rs:47-59` & `ablation_vault.rs:134-144` | `FlightBlackboxRecord` omits `trade_id: u64` although `tid` is assigned right before `emit_liq_blackbox` | Add `trade_id` in V4.3 schema bump alongside `BV-04` |
| 5 | `src/application/ablation_flight_recorder.rs:137-156,175,208-211` | `prepare_slot` resets `hawkes_rho = 0.0` on new second (funding-first second stays `0.0`); `last_state[si]` updated before `prepare_slot` validates `ts_ns > 0` / monotonic `sec` | Guard `last_state` update & preserve/carry `hawkes_rho` in V4.3 |
| 6 | `src/application/ablation_trade_traj.rs:16,272` vs `ablation_flight_recorder.rs:15` & `ablation_vault_sensors.rs:163` | Duplicated `944.5` constant (`MAE_STEP_945_BPS` vs `NEAR_LIQ_10PCT_MAE_BPS`) and exit-BBO vs mid evaluation asymmetry | Unify behind single domain constant in V4.3 refactor |
| 7 | `src/application/ablation_storm_shield.rs:6,107-158` vs `ablation_market_1m.rs:233` | Calendar-minute bucket commit vs pulse-boundary reads introduces bounded `+0.70..0.86 bps` phase lag | Preserved under `SCAR-LOCK`; evaluate only post-168h Gate |
| 8 | `src/application/ablation_market_1m_types.rs:144-155` | `SlotVetoDedup::should_emit` lacks `ts <= 0` guard (unlike `FlightRecorder` / `ShieldVetoDedup`) | Add `ts <= 0` defensive guard in V4.3 telemetry pass |
| 9 | `src/application/ablation_post_close.rs:8` vs `src/domain/arms/mod.rs:26` | `MAX_TRACKED_SYMS = 24` zero-headroom (`24` active specs) vs `SymbolMask::MAX_SYMBOLS = 64` | Keep `24` under `24`-spec freeze; expand if universe grows |
| 10 | `src/application/ablation_runner.rs:79` | Unchecked `pulse_secs as i64` cast during runner construction | Clamp/checked-cast in V4.3 CLI validation |
| 11 | `src/application/` & `src/domain/` (`6` files) | Law 3 (`<= 350` L) headroom watch: `ablation_ledger.rs` (`349`), `stats.rs` (`348`), `ablation_policy.rs` (`348`), `ablation_fifo.rs` (`343`), `ablation_pruning.rs` (`341`), `ablation_forensics.rs` (`341`) | Split helpers before adding any V4.3 features to these modules |
| 12 | `scripts/live_feeder_bybit.py:274-319,725-774` | `OrderBookState` lacks outer-level cap, `u`/`seq` monotonicity check, and auto-snapshot reset on crossed book (`top5()` performs full `sorted()`) | V4.3 feeder robustness hardening (preserves exact current wire output) |
| 13 | `scripts/tools/select_v13_universe.py:343,504` & `test_select_v13_universe.py` | Retains the legacy `gate3_*_quant` JSON schema field name for Gate 3 to maintain 1:1 parity with frozen `v13_*_ex_ante.json` manifests | Frozen intentionally until universe re-selection cycle |
| 14 | `tests/v42_chassis_forensic_tests.rs:227,351` | Legacy function-name size suffixes (`_le_96_`, `_le_40_`) while bodies correctly assert `<= 224 (208)` and `<= 64 (48)` | Cosmetic test-name alignment deferred to V4.3 test cleanup |

---

## 5. Verification Baseline & Hygiene Summary

| Dimension | Verified Count / State | Constraint / Law |
|---|---|---|
| **Rust Core (`src/`)** | `64` `.rs` files, `12,522` total lines; max `349` L (`src/application/ablation_ledger.rs`) | Law 3 `<= 350` L (`cli.rs` `135 <= 180`, `volatility.rs` `137 <= 250`, `portfolio_metrics.rs` `247 <= 250`) |
| **Rust Tests (`tests/`)** | `18` test suites, `25,236` lines, `114/114` tests PASS | `#![forbid(unsafe_code)]`, `i128 E8` `drift_e8 == 0` |
| **Cargo Dependencies** | `3` crates (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`), `0` dev-deps | Law 2 strict minimality |
| **Rust Safety** | `0` `unsafe`, `0` `unwrap(`, `0` `expect(`, `0` `panic!(`, `0` `allow(dead_code)` | Law 4 Zero Disguise |
| **Python Root & Web Observatory** | `3` root scripts (`3,769` L) + `10` `scripts/web_observatory/` modules (`4,291` L) | Pure stdlib, zero CDNs, `< 25 MiB` `tracemalloc` |
| **Tools & Research** | `9` Python files + `README.md` in `scripts/tools/`; `18` active files in `scripts/research/` | Pure stdlib, `0` `__pycache__` directories |
| **Deploy Pack (`deploy/v4/`)** | `6` files (`586` L total: `install_v4_tokio.sh` `314`, `run_v4_168h.sh` `133`, `run_v4_web.sh` `46`, `3` systemd units `31+30+32`) | Loopback `:8794`, `--no-post-close-telemetry` default, `Tier100` TG |
| **Encoding & Legacy Hygiene** | `100%` UTF-8 without BOM + pure LF (`\n`); `0` forbidden legacy tokens | Offline Gate 5 & `Cert A` clean |
