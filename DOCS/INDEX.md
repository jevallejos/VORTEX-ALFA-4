# VORTEX-ALFA-4 — Cycle-Flush Ablation Lab & Clean Hexagonal Core (`v2.0-clean-core`)

> **Status**: `VORTEX-ALFA-4` Cycle-Flush Certified (`main`, `DIAGNOSTIC_ABLATION_ONLY`) | **Remote**: `https://github.com/jevallejos/VORTEX-ALFA-4.git` | **Crate Dependencies**: `3` (`thiserror`, `serde`, `serde_json`, `0` dev-deps) | **Architecture**: Pure Hexagonal Clean DDD (`src/` <= 350 lines/file, `MAX_RS = 348`, `0` `unsafe`/`unwrap`/`expect`/`panic!`, 100% UTF-8 no-BOM + LF-only) | **Test Baseline**: `70/70` Rust (`12` suites) + `40/40` Python (`6` suites) | **Multiple Testing**: `M_cum_base = 170` (`t_crit_170 = 4.0175`), `M_cum_ref = 321` (`t_crit = 4.1649`)

---

## 1. Document Registry

| Document | Purpose | Scope |
|---|---|---|
| [`INDEX.md`](./INDEX.md) | `VORTEX-ALFA-4` Clean Hexagonal Core, 4 Laws D, 9-arm Cycle-Flush module map (`M_cum_ref = 321`, `t_crit = 4.1649`), CLI quickstart, and experiment registry | `main` entrypoint |
| [`EXP_PAPER_LIVE_ABLATION_64U_REPORT.md`](./EXP_PAPER_LIVE_ABLATION_64U_REPORT.md) | Forensic technical report for `exp/paper-live-ablation-64u` V1.1 (`DIAGNOSTIC_ABLATION_ONLY`, `M0`/`M1`/`M2_GREEN_OPT_SV`/`M3` causal ablation, full-position closed-trade counting, Dual-Clock L1 FIFO, `m_cum_ref = 311`, 60s live smoke & 72h `sniper-tokio` runbook) | `exp/paper-live-ablation-64u` |
| [`PHASE_V13_CLEAN_FOUNDATION_REPORT.md`](./PHASE_V13_CLEAN_FOUNDATION_REPORT.md) | Forensic technical audit for V1.3 Clean Foundation (`chore/v13-clean-foundation`: modular `src/domain/arms/*` isolation via `ArmPolicy` + `SymbolMask(u64)`, SHA-256 bit-for-bit parity with V1.2, `GLOBAL_MAX_ABS_DRIFT_E8 == 0`, 6/6 blocking gates, and entry criteria for 5 post-72h isolated prompts) | `chore/v13-clean-foundation` |
| [`PHASE_V13_DEAD_CODE_PURGE_REPORT.md`](./PHASE_V13_DEAD_CODE_PURGE_REPORT.md) | Forensic Pre-0 call-graph audit & cleanliness certification (`chore/v13-clean-foundation`: confirms prior `a3735ad` purge of Tracks 1–17, preserves sterile `v2.0-clean-core` SSOT chassis, catalogs 14 Category C semantic residues, and proves 6/6 blocking gates + bit-exact SHA-256 parity) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PY_C02_C03_PATCH_REPORT.md`](./PHASE_V13_PY_C02_C03_PATCH_REPORT.md) | Forensic Pre-0B Python-only patch report (`chore/v13-clean-foundation`: closes C02 `FINAL_SUMMARY` `"portfolios"` mismatch in `web.py` and C03 Bybit funding rollover/WS reconnect state machine in `live_feeder_bybit.py`, verified by 7 offline + Rust NDJSON E2E tests with `0` Rust changes) | `chore/v13-clean-foundation` |
| [`PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md`](./PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md) | Forensic Phase 2 V1.2 audit report (`data_local/pilot72h_*`: `10,205` trades, `2,522` pulses, `drift_e8 == 0`, 6 mandatory audits + `LEGIT_SUBSECOND_WHIPSAW` + V1.3 quantitative annex via `audit_v12_final.py`, `0` motor changes) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PROMPT0_INFRA_REPORT.md`](./PHASE_V13_PROMPT0_INFRA_REPORT.md) | Forensic Prompt 0 V1.3 infrastructure report (`--tiers`, 5 isolated per-arm forensic vaults `--vault-dir`, 3 dormant `ArmPolicy` hooks, `record_raw_tape.py`, `6/6` blocking gates, bit-exact Golden SHA-256 parity) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md`](./PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md) | Forensic Prompt 1 isolated `M3` lab report (`M3_M2Steroids12`, pure Option A+ `src/domain/treasury.rs`, recalibrated surgical pruning Levels 0/1/2, `C01` + loose directional cap, reusable `m2_steroids_core.rs`, `6/6` gates, `100%` frozen `M0/M1/M2` parity, `drift == 0`) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md`](./PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md) | Forensic Prompt 2 isolated `M1` HiVol lab report (`select_v13_universe.py` 5-gate selector, `v13_hivol_universe_ex_ante.json`, `M1_M2Steroids_HiVol` (`M1_HiVol`), dynamic per-universe `SymbolMask` isolation across `25` specs, `6/6` gates, `100%` frozen `M0/M2/M3` parity, `drift == 0`) | `chore/v13-clean-foundation` |
| [`v13_hivol_universe_ex_ante.json`](./v13_hivol_universe_ex_ante.json) | Frozen live ex-ante 5-gate universe selection snapshot (`2026-12-09T23:50:25Z`, Bybit V5 Linear + Binance USDT-M, `HIVOL_12`, alternates, `ZECUSDT`/`BTCUSDT` objective audit) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PROMPT3_M4_18COINS_REPORT.md`](./PHASE_V13_PROMPT3_M4_18COINS_REPORT.md) | Forensic Prompt 3 isolated `M4` 18-coin lab report (`select_v13_universe.py --mode extra6` Bybit-liquidity selector, `v13_extra6_universe_ex_ante.json`, `EXTRA_6`, `UNIVERSE_18`, `M4_M2Steroids_18` (`M4_18Coins`), V1.3 causal differentials, `25`-portfolio / `5`-vault matrix, `6/6` gates, `100%` frozen `M0..M3` parity, `drift == 0`) | `chore/v13-clean-foundation` |
| [`v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json) | Frozen live ex-ante 5-gate Bybit-liquidity `EXTRA_6` snapshot (`2026-12-10T00:50:03Z`, `vol24h_byb` desc, `HIVOL_12` overlap, and `24`-symbol `union_all_universes` feeder map) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PROMPT4_INTEGRATION_REPORT.md`](./PHASE_V13_PROMPT4_INTEGRATION_REPORT.md) | Forensic Prompt 4 integration & 168h deployment report (24-symbol `V13_SYMBOLS` feeder with 10-topic Bybit chunking & `1000PEPEUSDT`, `record_raw_tape.py` universe forwarding, Telegram V1.3 5-vault + Option A+ + `$64 -> $95` notifier, `deploy/v13/` 168h systemd artifacts, `6/6` gates, `0` diff on `src/` & `web.py`) | `chore/v13-clean-foundation` |
| [`PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md`](./PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md) | Forensic Prompt 4B modular V1.3 5-vault Web Observatory report (`scripts/web_observatory/` 9 modules / 2,446 lines `<= 450`, `vortex_paper_ablation_web.py` 345-line CLI facade + C02 `PilotStateStore`, 5-tab UI + `/legacy`, zero `ALL`/`Todos` HTTP 400 + DOM audit, zero CDNs, anti-double-count `E_total_MTM`, dual uPnL, `$64 -> $95`, `6/6` gates, `0` diff on frozen paths) | `chore/v13-clean-foundation` |
| [`PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md`](./PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md) | Final V1.3 Prompt 5 E2E Release Certificate (`GO` for 168h `sniper-tokio`: 90m real-tape replay `7,546,414` ev @ `139,266.1 ev/s`, `7.19 MiB` RSS, `00:00Z` funding cut, Web `:8793` + Telegram idempotency, 180s live 24-sym smoke `24/24` active, Chaos `1–4` incl. authorized Option A `write_json_pretty_atomic` retry fix in `ablation_telemetry.rs`, `6/6` blocking gates, and exact 168h deployment runbook) | `chore/v13-clean-foundation` |
| [`PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md`](./PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md) | Forensic V1.3.1 Survival Hotfix certificate: decouples Level 2A unconditional survival (`dist_liq <= 10.0%`) from SF/net/1-to-1/15m cooldown while keeping Level 2B chronic (`age >= 24h && MAE >= 600 bps`), deterministic `[i64; 64]` 30m per-symbol cooldown (`ts_ns`), `PruneAntiStub` total-fill ratio & tail/RTT disinfection, Option A+ SF cap `1.75% / 3.50%`, `tests/v13_1_survival_hotfix_tests.rs` (6 adversarial tests, `53/53` Rust + `38/38` Python), Golden/Cert A (`7,546,414` ev, `drift_e8 == 0`, `15/15` Opt A+), `6/6` gates, `0` diff on frozen/immutable paths | `chore/v13-clean-foundation` |
| [`PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md`](./PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md) | Forensic V4 Cycle-Flush Closure certificate (`VORTEX-ALFA-4`, `main`): 9 isolated arms (`M3Ref`, `M1Ref`, `M1CycleV1..V3`, `M4Ref`, `M4CycleV1..V3`), 9 per-arm forensic vaults, `CycleFlushV1..V3` (`CycleFlex-Ratchet` FSM, sub-bps V3 ramp `600_000`, `50%/r/(50%-r)` HWM settlement, monotonic post-ceiling limbo), purged `M0`/`M2`/`deploy/v13/`, `M_cum_ref = 321` (`t_crit = 4.1649`), `70/70` Rust + `32/32` Python, Release E2E + Web `:8794`, `deploy/v4/` `168h` `sniper-tokio-v4` runbook, `6/6` gates (`drift_e8 == 0`) | `VORTEX-ALFA-4` (`main`) |
| [`PHASE_V4_TELEGRAM_PATCH_REPORT.md`](./PHASE_V4_TELEGRAM_PATCH_REPORT.md) | Forensic Micro-Patch V4-TG certificate (`0` bytes Rust diff): dedicated pure-stdlib anti-spam Telegram notifier (`scripts/vortex_alfa4_telegram.py`, `CycleFlushV1..V3`, `V3 ARMED/DISARMED`, `IsolatedLiquidation`, `PruneEmergency` 2A/2B, `VaultSweep`, `$64->$95` anti-double-count, 4h comparative heartbeat + EOF, `TakeProfitSv`/`PruneAntiStub` silenced), `deploy/v4/vortex-alfa4-tg.service`, `.env` mode-`600` check in `install_v4_tokio.sh`, `vault_store.py` 3-service health, `70/70` Rust + `40/40` Python | `VORTEX-ALFA-4` (`main`) |

---

## 2. The 4 Inviolable Laws (Leyes D)

1. **Law 1 — Zero Duplication / SSOT**: Canonical core modules (`stats.rs`, `normal_dist.rs`, `types.rs`, `error.rs`, `ledger.rs`, `fees.rs`) are immutable single sources of truth. All new statistical metrics reuse `welford_mean` and `newey_west` from `src/domain/stats.rs`.
2. **Law 2 — Zero Deviation**: `Cargo.toml` maintains strictly 3 dependencies (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`). Zero trading strategies, asset-specific hacks, or hardcoded calendar constants (`252.0` / `365.0`) exist on `main` (callers supply explicit `days_per_year > 0.0`). Workspace isolation is strict: peer workspaces (`VORTEX-ALFA` live L2 capture and `VORTEX-ALFA-2`) are never modified.
3. **Law 3 — Zero Deluge**: Every `src/**/*.rs` file stays strictly `<= 350` lines after `cargo fmt --all` (`<= 250` lines for `volatility.rs` and `portfolio_metrics.rs`, `<= 180` lines for `cli.rs`).
4. **Law 4 — Zero Disguise**: `#![forbid(unsafe_code)]`, `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]`, zero `todo!()` / `unimplemented!()`, and 100% UTF-8 without BOM + LF-only line endings across all repository files.

---

## 3. Clean Hexagonal Module Map

Dependencies point strictly inward (`Interfaces -> Application -> Domain <- Infrastructure`):

```text
src/
├── lib.rs                          # Crate root: #![forbid(unsafe_code)], #![deny(clippy::unwrap_used, expect_used, panic)]
├── main.rs                         # Thin binary entrypoint delegating to interfaces::cli::run_cli
├── domain/                         # Pure domain math, invariants, and ports (zero I/O, zero infra deps)
│   ├── mod.rs
│   ├── error.rs                    # DomainError (thiserror::Error) across all hexagonal boundaries
│   ├── types.rs                    # PriceE8, QtyE8, NotionalE8, Bps, TimestampNs, BookTop, Candle, TapeEvent
│   ├── fees.rs                     # FeeSchedule (binding vs DiagZero non-binding), leg_fee_e8 ceil, Book & Candle net bps
│   ├── ledger.rs                   # EquityLedgerE8 (i128 checked arithmetic, Drift == 0 invariant)
│   ├── normal_dist.rs              # Cody (1969) erfc_exact, normal_cdf, Acklam + Halley normal_inv_cdf
│   ├── stats.rs                    # League A Judge: Welford, Moments4, Newey-West LRV, Holm-Bonferroni, DSR, compute_n_min, GateVerdict
│   ├── volatility.rs               # Universal OHLC range volatility: garman_klass_var/vol, CausalGkEwma (explicit days_per_year)
│   ├── portfolio_metrics.rs        # League B Judge & Geometry: compute_equity_metrics, ledoit_wolf_sharpe_diff, effective_rank_neff
│   ├── ports.rs                    # Traits: MarketTapeReader, CandleSeriesReader, ReportSink
│   ├── treasury.rs                 # [V1.3.1] Pure Option A+ i128 E8 treasury (HWM, Steps 1-3, SF 1.75%/3.50%, MTM sweep, drift == 0)
│   ├── cycle_flush_types.rs        # [V4] CycleFlushVariant (V1..V3), CyclePhase, G_min, V3 early gate, cross-multiplied ratios, 50%/r/(50%-r) settlement
│   ├── cycle_flush.rs              # [V4] CycleFlushState FSM (LOCKED_24H -> WATCHING -> ARMED -> EXECUTING_MAKER), sub-bps ramp (600_000), limbo_ns
│   ├── arms/                       # Isolated 9-arm modules behind ArmPolicy + SymbolMask(u64) (m0_gen2_sv.rs & m2_green_opt_sv.rs purged)
│   │   ├── mod.rs                  # SymbolMask(u64), EntryVeto, TpPlacementMode, ExitMode, ArmSpec, ArmPolicy (9 active arms), uses_emergency_pruning_2a_2b
│   │   ├── universes.rs            # [V1.3] ORACLE_SYMBOL, STANDARD_12, HIVOL_12, EXTRA_6, UNIVERSE_18, all_v13_tradeable_union
│   │   ├── common_layers.rs        # Shared Anti-LOSS SSOT (frozen check_anti_loss_layers + V1.3 is_imbalance_veto_v13)
│   │   ├── m1_anti_loss_sv.rs      # M1RefPolicy (M1_REF on HIVOL_12: M2SteroidsConfig + Option A+ + surgical pruning 0/1/2A/2B)
│   │   ├── m1_cycle_variants.rs    # [V4] M1CycleV1Policy..M1CycleV3Policy on HIVOL_12 (uses_treasury: false, CycleFlushV1..V3)
│   │   ├── m2_steroids_core.rs     # [V1.3/V4] Reusable M2SteroidsConfig + green_opt helpers (standard_12/hivol_12/universe_18 + *_cycle presets)
│   │   ├── m3_sprt_bounded.rs      # M3RefPolicy (M3_REF on STANDARD_12: M2SteroidsConfig + Option A+ + pruning) & retained SprtTracker
│   │   ├── m4_m2_steroids_18.rs    # M4RefPolicy (M4_REF on UNIVERSE_18: M2SteroidsConfig + Option A+ + surgical pruning 0/1/2A/2B)
│   │   └── m4_cycle_variants.rs    # [V4] M4CycleV1Policy..M4CycleV3Policy on UNIVERSE_18 (uses_treasury: false, CycleFlushV1..V3)
│   └── signals/
│       ├── mod.rs                  # Extension point for pure domain signals
│       ├── ablation_enums.rs       # [V4] ArmId (9 V4 arms), VetoLayer, QueueAbortReason, ExitReason (incl. CycleFlushV1..V3), VetoCounts
│       ├── ablation_types.rs       # 12 operable + BTCUSDT specs, CapitalTier, LiveEvent, ArmMetricsSnapshot (with cycle_flush telemetry)
│       ├── ablation_signals.rs     # SignalEngine (3F Gen 2, Binance EWMA60 oracle, Hawkes, BTC shield, delegates to common_layers)
│       └── ablation_exits.rs       # Pure SSOT re-exports from crate::domain::arms
├── application/
│   ├── mod.rs                      # Extension point for causal falsifiers
│   ├── ablation_cycle_flush.rs     # [V4] CycleFlushController (collect_reds, entry_freeze cancel, 30s Maker-First -> Taker, HWM settlement)
│   ├── ablation_fifo.rs            # [KEEP_CORE] FifoDualClockEngine (dual-clock RTT wire queue, conservative L1 FIFO, cancel_all_for_symbol)
│   ├── ablation_forensics.rs       # [V1.3/V4] ClosedTradeForensics, compute_entry_order, SpecRegistry, ingest_runner_event
│   ├── ablation_hooks.rs           # [V1.3] V1.3 execution hooks 1-3 (funding TP shift, close hardening, min clip)
│   ├── ablation_ledger.rs          # [KEEP_CORE/V4] PortfolioLedger (i128 E8, Option A+ & CycleLedgerMeta HWM accounting, drift == 0)
│   ├── ablation_markout_queue.rs   # [V1.3] Bounded TradeMarkoutQueue (+1s/+5s/+15s/+60s) with EOF null drain
│   ├── ablation_metrics.rs         # [KEEP_CORE/V4] RingQuantileBuffer, MarkoutTracker, AblationPulse, AblationSummary (8 V4 diffs, extract_tier_vault_fields)
│   ├── ablation_policy.rs          # [V4] Polymorphic ArmRuntime dispatching via &'static dyn ArmPolicy + CycleFlushController integration
│   ├── ablation_pruning.rs         # [V1.3.1/V4] Surgical pruning (L2A/L2B gated by uses_emergency_pruning_2a_2b, L0 Anti-Stub & L1 Breakeven-Decay preserved for Cycle)
│   ├── ablation_pruning_state.rs   # [V1.3.1] Disjoint pruning state (stub tracker, global 15m L2B cooldown, [i64; 64] 30m L2A/Liq symbol cooldown)
│   ├── ablation_runner.rs          # [V4] AblationRunner (M_CUM_REF = 321, 9 arms, 9 vaults, 5x Liq cooldown on Cycle arms, CycleFlush dispatch)
│   ├── ablation_telemetry.rs       # OpenPositionView, LedgerClose, PartialExitAccum, and bounded-retry atomic JSON helpers
│   ├── ablation_vault.rs           # [V1.3/V4] AblationVaultHub isolating 9 per-arm vaults (trades/events/regime_1m/summary + cycle_flush events)
│   ├── ablation_vault_accums.rs    # [V1.3] Streaming FillRatioAccum & SymbolTradeAccum extracted for Law 3 headroom
│   ├── ablation_vault_summary.rs   # [V1.3/V4] VaultArmSummary, VaultTreasuryTierSummary (incl. cycle_flush), sweep_arm_and_log, build_pulse_from_arms
│   └── ablation_vault_types.rs     # [V1.3/V4] Serializable schema structs (incl. VaultEventRecord::CycleFlush & VaultRegimeTier.cycle_flush)
├── infrastructure/
│   ├── mod.rs                      # Extension point for data adapters/codecs
│   └── live_ndjson_reader.rs       # [KEEP_CORE] Streaming O(1)-RAM buffered NDJSON reader
└── interfaces/
    ├── mod.rs
    ├── cli.rs                      # [KEEP_CORE] Base CLI helpers + chassis-info + paper-live-ablation dispatch
    └── cli_paper_live.rs           # [KEEP_CORE] CLI subcommand paper-live-ablation (--tiers, --vault-dir, JSONL/summary sinks)
tests/
├── adversarial_math_tests.rs       # Closed-form hand-verified tests for Normal, Stats, Fees, GK/EWMA, EquityMetrics, LW, Neff (11 tests)
├── edge_cases_and_drift_tests.rs   # Non-finite guards, zero-variance/bounds, i128 10k-trade zero-drift, chassis-info E2E (6 tests)
├── paper_live_ablation_tests.rs    # Causal ablation falsification suite T1–T12 adapted to V4 (9 arms, M_cum_ref=321, drift == 0; 12 tests)
├── v13_foundation_isolation_tests.rs # SymbolMask(u64) bounds/overflow, disjoint 9-arm ArmPolicy isolation, M4 18-pair readiness (3 tests)
├── v13_prompt0_infra_tests.rs      # Multi-tier scaling, isolated 9-arm vaults (0 cross-contamination), and 3 V1.3 hooks (3 tests)
├── v13_prompt1_m3_treasury_tests.rs # Option A+ waterfall/HWM (1.75%/3.50%), pruning Levels 0/1/2, C01 + loose cap, M3Ref parity (4 tests)
├── v13_prompt2_m1_hivol_tests.rs   # Ex-ante HIVOL_12 invariants, per-universe SymbolMask isolation, M1Ref core/Option A+ (4 tests)
├── v13_prompt3_m4_18coins_tests.rs # Ex-ante EXTRA_6/UNIVERSE_18 invariants, M4Ref isolation & causal diffs (4 tests)
├── v13_1_survival_hotfix_tests.rs  # 6 adversarial survival tests: 5-tier unconditional L2A, dual L2A, L2B locks, 30m cooldown, AntiStub, SF 3.50%
├── v13_1_redteam_edge_tests.rs     # 5 Red-Team tests: Flash-Gap liquidation precedence, 4ms RTT race, Short->Long cooldown, hourly funding, Release deficit
├── v4_cycle_flush_tests.rs         # [V4] 5 deterministic Cycle-Flush tests: closed-form theta/1500m ramp, <30m reds/green/0-red, 4-cycle HWM, 72h limbo, 9x3x24 E2E
└── v4_redteam_edge_tests.rs        # [V4] 5 Red-Team V4 tests: L2A/2B exclusion on Cycle vs Ref, 5x Liq + 30m cooldown, L0/L1 preservation, V3 FSM + 30s Maker->Taker, pathological guards
scripts/
├── live_feeder_bybit.py            # Pure-stdlib Bybit/Binance WS public market feeder -> NDJSON (`v13`/`v4` 24-sym / `v12` 13-sym / `--symbols`, 10-topic chunking, C03)
├── run_pilot_15m.ps1               # Windows PowerShell 5.1 15-minute V4 live pilot launcher (`--tiers 64,500,2000`, `:8794`)
├── vortex_alfa4_telegram.py        # [V4-TG] Pure-stdlib anti-spam Telegram notifier (9 vaults, CycleFlushV1..V3, V3 ARMED/DISARMED, 4h HB + EOF, `--self-test`)
├── vortex_paper_ablation_web.py    # [V4] Modular 9-vault Web Observatory CLI facade (`127.0.0.1:8794`, `--vault-dir`, `--offline-klines`, plus C02 `PilotStateStore`)
├── web_observatory/                # [V4] 9-module pure-stdlib 9-vault observatory (2,583 lines total, zero CDNs, strict no-ALL HTTP 400)
│   ├── __init__.py                 # V4 metadata (`M_CUM_V4=321`, `T_CRIT_V4=4.1649`), 9 arms/5 tiers/universes, `resolve_arm_strict` & `resolve_tier_strict`
│   ├── goal_metrics.py             # Observational Micro64 `$64 -> $95` (+48.44%) tracker across 9 arms, `compress_series` (<=300 pts), ETA & `cycle_flush` vault read
│   ├── vault_store.py              # Thread-safe 9-vault `VaultObservatoryStore`, anti-double-count `E_total_MTM`, live `cycle_flush` + Option A+ (1.75%/3.50%) + 3-unit health
│   ├── klines_cache.py             # Thread-safe 128-entry LRU Bybit V5 OHLC kline cache (`VORTEX-ALFA-4/4.0`) + vault offline fallback + position overlays
│   ├── http_server.py              # `make_observatory_handler` strict REST/HTML router (`/`, `/legacy`, `/health`, `/api/status`, `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades`)
│   ├── ui_styles.py                # Self-contained dark-mode CSS (`.b-cyc`, `.b-lock`, `.b-freeze` Cycle-Flush badges, sticky headers, accessible tabs)
│   ├── ui_charts_js.py             # Pure HTML5 `<canvas>` engine (OHLC + ENTRY/TP/SL/LIQ 5x, FIFO capacity, 9-arm `$64->$95` curves)
│   ├── ui_app_js.py                # Vanilla JS controllers (`APP_JS`, `COMMON_JS`, `LEGACY_JS`) for 5-tab V4 observatory (`/`, `cycleBody`) and `/legacy`
│   └── ui_templates.py             # Standalone offline HTML templates (`render_dashboard_html`, `render_legacy_html`) with 9-arm selectors, Cycle-Flush table & `cycle_flush` filter
└── tools/
    ├── README.md                   # Clean workspace & VORTEX-ALFA-4 scripts/deploy inventory
    ├── audit_v12_final.py          # Deterministic read-only forensic audit of data_local/pilot72h_* (6 audits + V1.3 annex)
    ├── record_raw_tape.py          # Pure-stdlib local raw NDJSON(.gz) tape recorder + `--universe`/`--symbols` forwarding + manifest + `--verify`
    ├── select_v13_universe.py      # Pure-stdlib ex-ante 5-gate universe selector (`--mode hivol`/`extra6`, `--offline-fixture`)
    ├── test_py_c02_c03_fixes.py    # Offline stdlib unittest + Rust NDJSON E2E contract tests for V4 Ref retrocompat (`PilotStateStore`, `M_cum_ref=321`) & C03
    ├── test_record_raw_tape.py     # Offline stdlib unittest suite for record_raw_tape.py (0 network calls)
    ├── test_select_v13_universe.py # Offline stdlib unittest suite for select_v13_universe.py (0 network calls)
    ├── test_v4_integration.py      # [V4] Offline unittest + Release E2E suite (24-sym `v4`/`v13` parity, 10-topic Bybit, `deploy/v4/` 3 units & `.env` 600 checks, 0 hardcoded secrets, 9x3x24 E2E)
    ├── test_v4_telegram.py         # [V4-TG] Offline stdlib unittest suite for `vortex_alfa4_telegram.py` (`8` tests, `0` network calls)
    └── test_v4_web_observatory.py  # [V4] Offline HTTP `ThreadingHTTPServer` + `vortex-alfa` 24-sym E2E QA suite for Web Observatory `:8794` (`certify_v13_e2e.py` & V1.3 QA scripts purged)
deploy/
└── v4/                             # [V4] Single-shot 168h deployment pack for `sniper-tokio-v4` (replacing purged `deploy/v13/`)
    ├── install_v4_tokio.sh         # Idempotent 168h installer (`-j 1` release build, NTP, >= 5 GiB, `.env` mode 600 check, 3 systemd units without enable, `--dry-run`)
    ├── run_v4_168h.sh              # FIFO pipeline wrapper (`feeder --universe v13` -> `vortex-alfa --tiers 64,500,2000 --vault-dir data_local/vault_v4_168h`)
    ├── run_v4_web.sh               # Loopback Web Observatory wrapper (`127.0.0.1:8794`, conditional `--vault-dir` check via `--help`)
    ├── vortex-alfa4-168h.service   # Single-shot 168h systemd service (`Restart=no`, `640M`/`1024M`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30`)
    ├── vortex-alfa4-tg.service     # [V4-TG] Dedicated anti-spam Telegram notifier (`EnvironmentFile=.../.env`, `96M`/`128M`, `Nice=15`, `IOSchedulingClass=idle`, `Restart=on-failure`)
    └── vortex-alfa4-web.service    # Loopback Web Observatory service (`VORTEX_WEB_PORT=8794`, `VORTEX_VAULT_DIR=data_local/vault_v4_168h`, `ReadOnlyPaths=.../data_local`)
```

---

## 4. Dual Statistical Judges (League A + League B) & Universal Primitives

### League A — Absolute Statistical Falsifier (`src/domain/stats.rs`)
- **HAC Significance**: Newey–West (`newey_west`) Bartlett long-run variance with automatic lag $L = \lfloor 4(N/100)^{2/9} \rfloor$ (`newey_west_lag`) over `welford_mean`.
- **Multiple-Testing Control**: Holm–Bonferroni (`holm_bonferroni_adjust`) and critical threshold `t_crit_holm(M)` floored at `3.50` (`t_crit_holm(170) = 4.0175`), plus Bailey & López de Prado `deflated_sharpe_ratio` (`DSR >= 0.95`) using real cross-sectional Sharpe dispersion (`sr_cross_std`), skewness, and kurtosis, `compute_n_min`, and `evaluate_gate` (`GateVerdict`).
- **Non-Binding Diagnostic Guard**: `FeeSchedule::diag_zero_maker()` (`is_binding_for_verdict = false`) can never return `GateVerdict::Pass`.

### League B — Benchmark-Relative Sharpe Dominance & Geometry (`src/domain/portfolio_metrics.rs`)
- **Explicit-Calendar Equity Evaluation (`compute_equity_metrics`)**: Computes `total_return_pct`, `cagr_pct`, `ann_vol_pct`, `ann_sharpe_raw`, `sortino_raw`, `max_drawdown_pct`, and `calmar_ratio` from strictly positive equity points using caller-supplied `days_per_year > 0.0` (no implicit annualization assumptions).
- **Ledoit–Wolf (2008) HAC Sharpe-Difference Test (`ledoit_wolf_sharpe_diff`)**: Tests $H_0: \text{SR}_S = \text{SR}_B$ on paired excess return series ($N \ge 10$) by evaluating `newey_west` from `stats.rs` on the empirical influence function difference:
  $$z_t = \left(\frac{\tilde{r}_{S,t}}{\hat{\sigma}_S} - \frac{\hat{\mu}_S}{2\hat{\sigma}_S^3}\left(\tilde{r}_{S,t}^2 - \hat{\sigma}_S^2\right)\right) - \left(\frac{\tilde{r}_{B,t}}{\hat{\sigma}_B} - \frac{\hat{\mu}_B}{2\hat{\sigma}_B^3}\left(\tilde{r}_{B,t}^2 - \hat{\sigma}_B^2\right)\right), \qquad t_{\text{LW}} = \frac{\hat{\mu}_S/\hat{\sigma}_S - \hat{\mu}_B/\hat{\sigma}_B}{\text{SE}_{\text{NW}}(\Delta\widehat{\text{SR}}_{\text{raw}} + z_t)}$$
- **Spectral Effective Rank (`effective_rank_neff`)**: Computes $N_{\text{eff}} = \exp(-\sum_{p_i > 0} p_i \ln p_i)$ over normalized non-negative eigenvalues to audit factor/portfolio orthogonality.

### Universal Range Volatility (`src/domain/volatility.rs`)
- **Garman–Klass Estimator (`garman_klass_var`, `garman_klass_vol`)**: Strict OHLC positivity and bounds checking, exact `0.0` on flat bars, defensive `.max(0.0)` clamping.
- **Causal EWMA (`CausalGkEwma`)**: Parameterized strictly by `(span_bars >= 1, days_per_year > 0.0)` with zero implicit annualization constants.

---

## 5. CLI Quickstart (`vortex-alfa`)

Check chassis health, reserved global multiple-testing counter `M_cum_base = 170` (`t_crit_170 = 4.0175`), and run the 9-arm V4 Cycle-Flush ablation (`M_cum_ref = 321`, `t_crit = 4.1649`):

```powershell
cargo run -- chassis-info
cargo run -- chassis-info --out chassis_info.json
```

---

## 6. Registered Tracks & Disjoint Experiment Protocol (`VORTEX-ALFA-4`)

`VORTEX-ALFA-4` (`main`) hosts the 9-arm Cycle-Flush causal ablation lab (`DIAGNOSTIC_ABLATION_ONLY`, `M_cum_ref = 321`, `t_crit = 4.1649`) atop the sterile `v2.0-clean-core` hexagonal core (`M_cum_base = 170`, `t_crit_170 = 4.0175`), preserving strict isolation from peer workspaces (`VORTEX-ALFA`, `VORTEX-ALFA-2`, `VORTEX-ALFA-3`).

### Registered Tracks & Historical Experiment Lineage

| Repository / Branch | Status | Purpose | Isolation Rule |
|---|---|---|---|
| `VORTEX-ALFA-4` (`main`) | **Active — Certified (`DIAGNOSTIC_ABLATION_ONLY`, `6/6` Gates + V4-TG Patch)** | 9-arm Cycle-Flush Ablation Lab (`M3Ref`, `M1Ref`, `M1CycleV1..V3`, `M4Ref`, `M4CycleV1..V3`, `9` isolated vaults, `24` symbols, `M_cum_ref = 321`, `t_crit = 4.1649`, `deploy/v4/` `168h` single-shot `sniper-tokio-v4`, Web Observatory `:8794`, dedicated anti-spam Telegram notifier `scripts/vortex_alfa4_telegram.py` + `vortex-alfa4-tg.service`, `70/70` Rust + `40/40` Python, `drift_e8 == 0`); see [`PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md`](./PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md) & [`PHASE_V4_TELEGRAM_PATCH_REPORT.md`](./PHASE_V4_TELEGRAM_PATCH_REPORT.md) | Seeded from VORTEX-ALFA-3 V1.3.1 (`c2397c7`); pure domain/application hexagonal boundaries (`src/` `<= 350` lines, `3` Cargo deps, `0` Telegram/env tokens in `src/`, `0` diff on `src/`/`Cargo.*`/`tests/` during V4-TG) |
| `exp/paper-live-ablation-64u` | Historical (`VORTEX-ALFA-3` V1.2) | Paper-live causal ablation (`M0`–`M3` with `M2_GREEN_OPT_SV`, `open_positions` + `trades.jsonl` + dual `/legacy` + Telegram, `$64` vs `$2,000`, Dual-Clock FIFO, `m_cum_ref = 311`); see [`EXP_PAPER_LIVE_ABLATION_64U_REPORT.md`](./EXP_PAPER_LIVE_ABLATION_64U_REPORT.md) | Branched off `VORTEX-ALFA-3` `main`; isolated historical baseline |
| `chore/v13-clean-foundation` | Historical (`VORTEX-ALFA-3` V1.3.1 — Seed Baseline `c2397c7` for V4) | Modular V1.3 / V1.3.1 research track (`55eba0d` -> Pre-0 purge -> Pre-0B `C02/C03` -> Phase 2 `pilot72h` audit -> Prompt 0 -> Prompt 1 -> Prompt 2 -> Prompt 3 -> Prompt 4 -> Prompt 4B -> Prompt 5 E2E Release Sign-Off [`certify_v13_e2e.py`] -> V1.3.1 Survival Hotfix: unconditional Level 2A `dist_liq <= 10.0%`, Level 2B chronic hygiene, 30m `[i64; 64]` cooldown, `PruneAntiStub`, Option A+ SF `1.75% / 3.50%`, `53/53` Rust + `38/38` Python + `7,546,414` ev Cert A, `6/6` gates); see [`PHASE_V13_CLEAN_FOUNDATION_REPORT.md`](./PHASE_V13_CLEAN_FOUNDATION_REPORT.md), [`PHASE_V13_DEAD_CODE_PURGE_REPORT.md`](./PHASE_V13_DEAD_CODE_PURGE_REPORT.md), [`PHASE_V13_PY_C02_C03_PATCH_REPORT.md`](./PHASE_V13_PY_C02_C03_PATCH_REPORT.md), [`PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md`](./PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md), [`PHASE_V13_PROMPT0_INFRA_REPORT.md`](./PHASE_V13_PROMPT0_INFRA_REPORT.md), [`PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md`](./PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md), [`PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md`](./PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md), [`PHASE_V13_PROMPT3_M4_18COINS_REPORT.md`](./PHASE_V13_PROMPT3_M4_18COINS_REPORT.md), [`PHASE_V13_PROMPT4_INTEGRATION_REPORT.md`](./PHASE_V13_PROMPT4_INTEGRATION_REPORT.md), [`PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md`](./PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md), [`PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md`](./PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md) & [`PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md`](./PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md) | Seeded `VORTEX-ALFA-4` (`c2397c7`); historical `M0`/`M2`/Telegram/`deploy/v13/` artifacts subsequently purged in V4 |
| `exp/par-a-convex-core` | Reserved (`VORTEX-ALFA-3` lineage) | Future Par A convex-core research track | Isolated from `VORTEX-ALFA-4` `main` and `exp/hft-os-dbmm-probe` |
| `exp/hft-os-dbmm-probe` | Reserved (`VORTEX-ALFA-3` lineage) | Future HFT OS-DBMM probe research track | Isolated from `VORTEX-ALFA-4` `main` and `exp/par-a-convex-core` |

### Lab & Isolation Rules (`VORTEX-ALFA-4`)
1. **Strict Hexagonal Boundaries & 4 Laws D**: All production code stays within `src/domain/`, `src/application/`, `src/infrastructure/`, and `src/interfaces/` (`<= 350` lines/file, `3` Cargo deps, zero `unsafe`/`unwrap`/`expect`/`panic!`).
2. **Multiple-Testing Accounting**: Account all cumulative Cycle-Flush and Ref hypotheses against `M_cum_ref = 321` (`t_crit_holm(321) = 4.1649`) atop the reserved `M_cum_base = 170` baseline (`t_crit_holm(170) = 4.0175`).
3. **Strict Workspace Isolation**: Never cross-contaminate peer workspaces (`VORTEX-ALFA`, `VORTEX-ALFA-2`, `VORTEX-ALFA-3`) or re-introduce purged `M0`/`M2`/legacy Telegram (`vortex-ablation-tg`)/`deploy/v13/` components.
4. **Disjoint Experimental Extensions**: Populate only designated hexagonal extension points (`src/domain/arms/`, `src/domain/signals/`, `src/application/`, `src/infrastructure/`, `src/interfaces/cli_*.rs`, `tests/`, `scripts/`, `deploy/v4/`), preserving canonical statistical/accounting core files (`stats.rs`, `normal_dist.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`).
