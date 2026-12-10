# VORTEX-ALFA-3 — Clean Hexagonal Chassis (`v2.0-clean-core`)

> **Status**: `v2.0-clean-core` Sterile Base | **Remote**: `https://github.com/jevallejos/VORTEX-ALFA-3.git` | **Crate Dependencies**: `3` (`thiserror`, `serde`, `serde_json`) | **Architecture**: Pure Hexagonal Clean DDD (domain-agnostic, zero strategies on `main`, `src/` <= 350 lines/file, 0 `unsafe`, 0 `unwrap`/`expect`/`panic!`, 100% UTF-8 no-BOM + LF-only)

---

## 1. Document Registry

| Document | Purpose | Scope |
|---|---|---|
| [`INDEX.md`](./INDEX.md) | `VORTEX-ALFA-3` sterile chassis architecture, 4 Laws D, dual statistical judges (League A + League B), CLI quickstart, and disjoint experiment branch registry | `main` entrypoint |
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
│   ├── arms/                       # [V1.3 Clean Foundation] Isolated arm modules behind ArmPolicy + SymbolMask(u64)
│   │   ├── mod.rs                  # SymbolMask(u64), EntryVeto, TpPlacementMode, ExitMode, ArmSpec, ArmPolicy (5 active arms)
│   │   ├── universes.rs            # [V1.3] ORACLE_SYMBOL, STANDARD_12, HIVOL_12, EXTRA_6, UNIVERSE_18, all_v13_tradeable_union
│   │   ├── common_layers.rs        # Shared Anti-LOSS SSOT (frozen check_anti_loss_layers + V1.3 is_imbalance_veto_v13)
│   │   ├── m0_gen2_sv.rs           # M0_GEN2_SV frozen policy (slot-cap guard, PerFill 6 bps TP)
│   │   ├── m1_anti_loss_sv.rs      # M1M2SteroidsHiVolPolicy (M1_M2_STEROIDS_HIVOL on HIVOL_12, delegates 100% to m2_steroids_core)
│   │   ├── m2_green_opt_sv.rs      # M2_GREEN_OPT_SV frozen V1.2 champion (strict oracle, 5x queue abort, UnifiedReplace 10-16 bps TP)
│   │   ├── m2_steroids_core.rs     # [V1.3] Reusable M2SteroidsConfig (for_arm/standard_12/hivol_12/universe_18: M2 core + C01 + hooks + treasury + pruning)
│   │   ├── m3_sprt_bounded.rs      # M3M2Steroids12Policy (delegates to m2_steroids_core) & retained SprtTracker
│   │   └── m4_m2_steroids_18.rs    # [V1.3] M4M2Steroids18Policy (M4_M2_STEROIDS_18 on UNIVERSE_18, delegates 100% to m2_steroids_core)
│   └── signals/
│       ├── mod.rs                  # Extension point for pure domain signals (exp/* & chore/v13-clean-foundation)
│       ├── ablation_types.rs       # 12 operable + BTCUSDT specs, ArmId (5 arms incl. M4M2Steroids18), CapitalTier, LiveEvent, ExitReason
│       ├── ablation_signals.rs     # SignalEngine (3F Gen 2, Binance EWMA60 oracle, Hawkes, BTC shield, delegates to common_layers)
│       └── ablation_exits.rs       # Pure SSOT re-exports from crate::domain::arms
├── application/
│   ├── mod.rs                      # Extension point for causal falsifiers (exp/* & chore/v13-clean-foundation)
│   ├── ablation_fifo.rs            # [KEEP_CORE] FifoDualClockEngine (dual-clock RTT wire queue, conservative L1 FIFO, cancel_all_for_symbol)
│   ├── ablation_forensics.rs       # [V1.3] PruneRule, PruningTracker, PruneEvent, ClosedTradeForensics, ingest_runner_event
│   ├── ablation_hooks.rs           # [V1.3] V1.3 execution hooks 1-3 (funding TP shift, close hardening, min clip)
│   ├── ablation_ledger.rs          # [KEEP_CORE] PortfolioLedger (i128 E8 accounting, Option A+ TreasuryState wiring, drift == 0)
│   ├── ablation_markout_queue.rs   # [V1.3] Bounded TradeMarkoutQueue (+1s/+5s/+15s/+60s) with EOF null drain
│   ├── ablation_metrics.rs         # [KEEP_CORE] RingQuantileBuffer, MarkoutTracker, AblationPulse, AblationSummary (7 diffs)
│   ├── ablation_policy.rs          # Polymorphic ArmRuntime dispatching strictly via &'static dyn ArmPolicy
│   ├── ablation_pruning.rs         # [V1.3.1] 24/7 surgical pruning engine (L2A unconditional, L0 total-fill Anti-Stub, L1 BE>=8h, L2B chronic)
│   ├── ablation_pruning_state.rs   # [V1.3.1] Disjoint pruning state (stub tracker, global 15m L2B cooldown, [i64; 64] 30m L2A symbol cooldown)
│   ├── ablation_runner.rs          # AblationRunner driven by active_arm_registry(), SymbolMask, --tiers, pruning & --vault-dir
│   ├── ablation_telemetry.rs       # OpenPositionView, LedgerClose, PartialExitAccum, and bounded-retry atomic JSON helpers
│   ├── ablation_vault.rs           # [V1.3] AblationVaultHub isolating per-arm trades/events/regime_1m/summary
│   ├── ablation_vault_accums.rs    # [V1.3] Streaming FillRatioAccum & SymbolTradeAccum extracted for Law 3 headroom
│   ├── ablation_vault_summary.rs   # [V1.3] VaultArmSummary, VaultTreasuryTierSummary, sweep_arm_and_log, build_pulse_from_arms
│   └── ablation_vault_types.rs     # [V1.3] Serializable schema structs for isolated per-arm forensic vaults
├── infrastructure/
│   ├── mod.rs                      # Extension point for data adapters/codecs
│   └── live_ndjson_reader.rs       # [KEEP_CORE] Streaming O(1)-RAM buffered NDJSON reader
└── interfaces/
    ├── mod.rs
    ├── cli.rs                      # [KEEP_CORE] Base CLI helpers + chassis-info + paper-live-ablation dispatch
    └── cli_paper_live.rs           # [KEEP_CORE] CLI subcommand paper-live-ablation (--tiers, --vault-dir, JSONL/summary sinks)
tests/
├── adversarial_math_tests.rs       # Closed-form hand-verified tests for Normal, Stats, Fees, GK/EWMA, EquityMetrics, LW, Neff
├── edge_cases_and_drift_tests.rs   # Non-finite guards, zero-variance/bounds, i128 10k-trade zero-drift, chassis-info E2E
├── paper_live_ablation_tests.rs    # Causal ablation falsification suite T1–T12 (dual-clock FIFO, drift == 0, M2/M3, JSONL)
├── v13_foundation_isolation_tests.rs # [V1.3] SymbolMask(u64) bounds/overflow, disjoint ArmPolicy isolation, M4 18-pair readiness
├── v13_prompt0_infra_tests.rs      # [V1.3] 5-tier scaling, isolated per-arm vaults (0 cross-contamination), and 3 dormant hooks
├── v13_prompt1_m3_treasury_tests.rs # [V1.3] Option A+ waterfall/HWM, pruning Levels 0/1/2, C01 + loose cap, frozen parity + 5-tier vaults
├── v13_prompt2_m1_hivol_tests.rs   # [V1.3] Ex-ante HIVOL_12 invariants, 25-spec per-universe SymbolMask isolation, M1 core/Option A+, M0/M2/M3 parity
├── v13_prompt3_m4_18coins_tests.rs # [V1.3] Ex-ante EXTRA_6/UNIVERSE_18 invariants, 25-portfolio/5-vault isolation, M4 slot-cap parity & diffs, M0..M3 golden parity
└── v13_1_survival_hotfix_tests.rs  # [V1.3.1] 6 adversarial tests: 5-tier unconditional L2A, dual L2A, L2B locks, 30m symbol cooldown, AntiStub, SF 1.75%/3.50%
scripts/
├── live_feeder_bybit.py            # Pure-stdlib Bybit/Binance WS public market feeder -> NDJSON (`v13` 24-sym / `v12` 13-sym / `--symbols`, 10-topic chunking, C03)
├── run_pilot_15m.ps1               # Windows PowerShell 5.1 15-minute live pilot launcher
├── vortex_paper_ablation_telegram.py # Pure-stdlib Telegram notifier (legacy + V1.3 5-vault `--vault-dir`, all-tier critical alerts, `$64->$95`, 4h heartbeat, EOF)
├── vortex_paper_ablation_web.py    # [V1.3 Prompt 4B] Modular Web Observatory CLI facade (`127.0.0.1:8793`, `--vault-dir`, `--offline-klines`, plus C02 `PilotStateStore`)
├── web_observatory/                # [V1.3 Prompt 4B] 9-module pure-stdlib 5-vault observatory (`<= 450` lines/file, 2,446 lines, zero CDNs, strict no-ALL HTTP 400)
│   ├── __init__.py                 # V1.3 metadata (`M_cum=314`, `t_crit=4.162`), 5 arms/tiers/universes, `resolve_arm_strict` & `resolve_tier_strict`
│   ├── goal_metrics.py             # Observational Micro64 `$64 -> $95` (+48.44%) tracker, `compress_series` (<=300 pts), first-hit UTC & >=15m gated ETA
│   ├── vault_store.py              # Thread-safe 5-vault `VaultObservatoryStore`, anti-double-count `E_total_MTM`, Option A+ & pruning forensics, 5-tier FIFO curve
│   ├── klines_cache.py             # Thread-safe 128-entry LRU Bybit V5 OHLC kline cache + deterministic vault offline fallback + position overlays
│   ├── http_server.py              # `make_observatory_handler` strict REST/HTML router (`/`, `/legacy`, `/health`, `/api/status`, `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades`)
│   ├── ui_styles.py                # Self-contained dark-mode CSS (`color-scheme: dark`, sticky table headers, accessible tabs & focus rings)
│   ├── ui_charts_js.py             # Pure HTML5 `<canvas>` engine (OHLC + ENTRY/TP/SL/LIQ 5x + hover, 5-tier FIFO capacity, `$64->$95` multi-arm curves)
│   ├── ui_app_js.py                # Vanilla JS controllers (`APP_JS`, `COMMON_JS`, `LEGACY_JS`) for 5-tab observatory (`/`) and `/legacy`
│   └── ui_templates.py             # Standalone offline HTML templates (`render_dashboard_html`, `render_legacy_html`) with 5-arm/5-tier strict `<select>`s
└── tools/
    ├── README.md                   # Clean workspace reserved for ex-ante validation & post-72h/168h forensic audit tools
    ├── audit_v12_final.py          # Deterministic read-only forensic audit of data_local/pilot72h_* (6 audits + V1.3 annex)
    ├── record_raw_tape.py          # Pure-stdlib local raw NDJSON(.gz) tape recorder + `--universe`/`--symbols` forwarding + manifest + `--verify`
    ├── select_v13_universe.py      # [V1.3] Pure-stdlib ex-ante 5-gate universe selector (`--mode hivol`/`extra6`, `--offline-fixture`)
    ├── test_py_c02_c03_fixes.py    # Offline stdlib unittest + Rust NDJSON E2E contract tests for Pre-0B (C02 & C03)
    ├── test_record_raw_tape.py     # Offline stdlib unittest suite for record_raw_tape.py (0 network calls)
    ├── test_select_v13_universe.py # Offline stdlib unittest suite for select_v13_universe.py (0 network calls)
    ├── test_v13_prompt4_integration.py # Offline stdlib unittest + release-binary E2E contract suite for Prompt 4 (feeder, Telegram V1.3, deploy/v13/)
    ├── test_v13_web_observatory.py # [V1.3 Prompt 4B] Offline HTTP `ThreadingHTTPServer` + `vortex-alfa` 24-sym E2E QA suite for Web Observatory `:8793`
    └── certify_v13_e2e.py          # [V1.3 Prompt 5] Reproducible E2E (90m real tape + 180s live 24-sym smoke) & Chaos 1-4 orchestrator
deploy/
└── v13/
    ├── install_v13_tokio.sh        # Idempotent 168h installer (`-j 1` release build, NTP, >= 5 GiB, `.env` chmod 600 check, systemd units without enable)
    ├── run_ablation_168h.sh        # FIFO pipeline wrapper (`feeder --universe v13` -> `vortex-alfa --input -`) with feeder-only SIGINT trap for EOF flush
    ├── run_web_observatory.sh      # Loopback Web Observatory wrapper with conditional `--vault-dir` check via `--help` (Prompt 4B bridge)
    ├── vortex-ablation-168h.service # Single-shot 168h systemd service (`Restart=no`, `640M`/`1024M`, `KillSignal=SIGINT`, `TimeoutStopSec=30`)
    ├── vortex-ablation-tg.service  # Decoupled Telegram V1.3 service (`--vault-dir`, `--tg-tiers Micro64`, `--heartbeat-secs 14400`)
    └── vortex-ablation-web.service # Loopback Web Observatory service (`VORTEX_VAULT_DIR=data_local/vault_168h`, `ReadOnlyPaths=.../data_local`)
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

Check chassis health, reserved global multiple-testing counter `M_cum_base = 170`, and `t_crit_170 = 4.0175`:

```powershell
cargo run -- chassis-info
cargo run -- chassis-info --out chassis_info.json
```

---

## 6. Disjoint Experiment Branch Protocol (`VORTEX-ALFA-3`)

`main` is strictly reserved for the sterile, domain-agnostic `v2.0-clean-core` chassis.

### Registered Disjoint Experiment Branches

| Branch | Status | Purpose | Isolation Rule |
|---|---|---|---|
| `exp/paper-live-ablation-64u` | Active (`DIAGNOSTIC_ABLATION_ONLY`, V1.2) | Paper-live causal ablation (`M0`–`M3` with `M2_GREEN_OPT_SV`, `open_positions` + `trades.jsonl` + dual `/legacy` + Telegram, `$64` vs `$2,000`, Dual-Clock FIFO, `m_cum_ref = 311`); see [`EXP_PAPER_LIVE_ABLATION_64U_REPORT.md`](./EXP_PAPER_LIVE_ABLATION_64U_REPORT.md) | Branched directly off sterile `main`; zero strategy code on `main`; isolated from `exp/par-a-convex-core` & `exp/hft-os-dbmm-probe` |
| `chore/v13-clean-foundation` | Active (`DIAGNOSTIC_ABLATION_ONLY`, V1.3.1 Survival Hotfix Certified — Ready for Review & Commit) | Modular V1.3 / V1.3.1 research track (`55eba0d` -> Pre-0 purge -> Pre-0B `C02/C03` -> Phase 2 `pilot72h` audit -> Prompt 0 -> Prompt 1 -> Prompt 2 -> Prompt 3 -> Prompt 4 -> Prompt 4B -> Prompt 5 E2E Release Sign-Off -> V1.3.1 Survival Hotfix): freezes `M0`, `M1`, `M2`, `M3` (`100%` exact Golden parity, `GLOBAL_MAX_ABS_DRIFT_E8 == 0`), adds `--tiers`, isolated `--vault-dir` baúles, Prompt 1 (`M3_M2Steroids12`, Option A+ `treasury.rs`, surgical pruning), Prompt 2 (`select_v13_universe.py`, `HIVOL_12`, `M1_M2Steroids_HiVol`), Prompt 3 (`EXTRA_6` via `vol24h_byb`, `UNIVERSE_18`, 5th arm `M4_M2Steroids_18` / `M4_18Coins`, `25`-portfolio / `5`-vault matrix, V1.3 causal diffs), Prompt 4 (24-symbol multi-universe `V13_SYMBOLS` feeder with 10-topic Bybit chunking & `1000PEPEUSDT`, `record_raw_tape.py` `--universe`/`--symbols`, Telegram V1.3 5-vault + Option A+ + `$64 -> $95` notifier, `deploy/v13/` 168h single-shot systemd pack), Prompt 4B (modular 9-file `scripts/web_observatory/` 5-vault Web Observatory `:8793`, 5-tab UI + `/legacy`, zero `ALL`/`Todos` HTTP 400, zero CDNs, anti-double-count `E_total_MTM`, dual uPnL, Option A+ & `$64 -> $95`), Prompt 5 ([`certify_v13_e2e.py`](../scripts/tools/certify_v13_e2e.py) 90m real-tape replay + 180s live 24-symbol smoke + Chaos `1–4` + authorized Option A bounded rename-retry in `ablation_telemetry.rs`, `6/6` blocking gates), and V1.3.1 Survival Hotfix (unconditional Level 2A `dist_liq <= 10.0%`, Level 2B chronic hygiene, 30m deterministic `[i64; 64]` per-symbol cooldown, `PruneAntiStub` total-fill ratio & tail/RTT disinfection, Option A+ SF `1.75% / 3.50%`, `53/53` Rust + `38/38` Python + `7,546,414` ev Cert A, `6/6` gates); see [`PHASE_V13_CLEAN_FOUNDATION_REPORT.md`](./PHASE_V13_CLEAN_FOUNDATION_REPORT.md), [`PHASE_V13_DEAD_CODE_PURGE_REPORT.md`](./PHASE_V13_DEAD_CODE_PURGE_REPORT.md), [`PHASE_V13_PY_C02_C03_PATCH_REPORT.md`](./PHASE_V13_PY_C02_C03_PATCH_REPORT.md), [`PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md`](./PHASE_V12_FINAL_FORENSIC_AUDIT_REPORT.md), [`PHASE_V13_PROMPT0_INFRA_REPORT.md`](./PHASE_V13_PROMPT0_INFRA_REPORT.md), [`PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md`](./PHASE_V13_PROMPT1_M3_TREASURY_REPORT.md), [`PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md`](./PHASE_V13_PROMPT2_M1_HIVOL_REPORT.md), [`PHASE_V13_PROMPT3_M4_18COINS_REPORT.md`](./PHASE_V13_PROMPT3_M4_18COINS_REPORT.md), [`PHASE_V13_PROMPT4_INTEGRATION_REPORT.md`](./PHASE_V13_PROMPT4_INTEGRATION_REPORT.md), [`PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md`](./PHASE_V13_PROMPT4B_WEB_OBSERVATORY_REPORT.md), [`PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md`](./PHASE_V13_FINAL_E2E_CERTIFICATION_REPORT.md) & [`PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md`](./PHASE_V13_1_SURVIVAL_HOTFIX_REPORT.md) | Branched cleanly off `exp/paper-live-ablation-64u` (`55eba0d`); preserves `main` sterile (`M_cum_base = 170`); zero changes to immutable `Cargo.toml`, `m0_gen2_sv.rs`, `m2_green_opt_sv.rs`, `ablation_fifo.rs`, `live_feeder_bybit.py`, `vortex_paper_ablation_web.py`, `scripts/web_observatory/*`, or `vortex_paper_ablation_telegram.py` |
| `exp/par-a-convex-core` | Pending Initialization | Future Par A convex-core research track | Branched directly off sterile `main`; isolated from `exp/hft-os-dbmm-probe` |
| `exp/hft-os-dbmm-probe` | Pending Initialization | Future HFT OS-DBMM probe research track | Branched directly off sterile `main`; isolated from `exp/par-a-convex-core` |

### Branch Rules
1. **Never develop or commit domain-specific strategies directly on `main`.**
2. Branch cleanly off `main` into one of the disjoint experiment branches above and populate only the designated hexagonal extension points (`src/domain/arms/`, `src/domain/signals/`, `src/application/`, `src/infrastructure/`, `src/interfaces/cli_*.rs`, `tests/`, `scripts/`, `scripts/tools/`).
3. Account cumulative hypotheses tested on top of the reserved `M_cum_base = 170` baseline (`t_crit_holm(M_cum_base) = 4.0175`).
4. Never cross-contaminate files or commits between `exp/par-a-convex-core`, `exp/hft-os-dbmm-probe`, and `main`. Only domain-agnostic chassis bugfixes or universal primitives (strictly compliant with the 4 Laws D) may land on `main`.
