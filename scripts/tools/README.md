# `scripts/tools/` — VORTEX-ALFA-4 Validation & Forensic Audit Workspace

Clean workspace directory reserved for ex-ante validation, E2E certification, and post-72h/168h forensic audit tools (**VORTEX-ALFA-4**: 9 arms, 9 isolated vaults, Cycle-Flush V1/V2/V3 + Option A+ Ref).

- Keep scripts domain-agnostic, pure-stdlib, and encoded in UTF-8 without BOM using pure LF (`\n`) line endings.
- Do not store transient runtime outputs, logs, or `__pycache__/` artifacts here; runtime captures belong under `data_local/` (gitignored) and temporary test outputs belong in OS `%TEMP%` with guaranteed cleanup.

## Active Scripts & Test Suites Inventory (VORTEX-ALFA-4)

| File | Lines | Role & Static Audit |
|---|---:|---|
| `scripts/live_feeder_bybit.py` | 1,439 | Pure-stdlib Bybit/Binance WS public market data feeder -> NDJSON (`v4`/`v13` 24-symbol union / `v12` 13-symbol / `--symbols` override, `User-Agent: VORTEX-ALFA-4/4.0-LiveFeeder`, 10-topic Bybit subscribe chunking + `0.05s` delay, Binance `1000PEPEUSDT` precision, C03 funding rollover fixed) |
| `scripts/vortex_alfa4_telegram.py` | 1,490 | Pure-stdlib anti-spam Telegram notifier (`🧬 [VORTEX-ALFA-4 \| CICLOS $0]`, 9 isolated vaults, `CycleFlushV1..V3`, `V3 ARMED/DISARMED`, `IsolatedLiquidation`, `PruneEmergency` 2A/2B, `VaultSweep`, `$64->$95` anti-double-count, 4h HB + EOF, `--self-test`, env-only creds) |
| `scripts/vortex_paper_ablation_web.py` | 348 | Modular V4 9-vault Web Observatory CLI facade (`127.0.0.1:8794`, `--vault-dir`, `--offline-klines`, `--summary-json` / `--events-jsonl` / `--trades-jsonl`, plus `PilotStateStore` V4 Ref retrocompat) |
| `scripts/web_observatory/` | 2,576 | 9-module pure-stdlib V4 9-vault observatory package (`__init__.py` 134, `goal_metrics.py` 190, `vault_store.py` 466, `klines_cache.py` 218, `http_server.py` 257, `ui_styles.py` 133, `ui_charts_js.py` 371, `ui_app_js.py` 472, `ui_templates.py` 335; offline HTML5 `<canvas>`, live Cycle-Flush telemetry, 3-unit server health, strict no-`ALL`/`Todos` HTTP 400 validation) |
| `scripts/run_pilot_15m.ps1` | 58 | Windows PowerShell 5.1 15-minute live pilot launcher for `paper-live-ablation` |
| [`scripts/tools/certify_v4_e2e.py`](./certify_v4_e2e.py) | 711 | Pure-stdlib Pre-Deployment E2E + Anti-Cross + 4 Leyes D + Live 24-sym Smoke (180s) + Chaos 1–4 Certifier (`--full` / `--offline-only`, 100% `%TEMP%` cleanup) |
| [`scripts/tools/record_raw_tape.py`](./record_raw_tape.py) | 825 | Pure-stdlib NDJSON raw market tape recorder (`.ndjson.gz` / `--no-gzip` `.ndjson`, `--universe` `v4`/`v13`/`v12` / `--symbols` forwarding, sibling `.meta.json`, disk/deadline/signal guards) & offline `--verify` integrity auditor |
| [`scripts/tools/select_v13_universe.py`](./select_v13_universe.py) | 591 | Pure-stdlib ex-ante 5-gate dual-venue universe selector (`Bybit V5 Linear` + `Binance USDT-M Futures`, 168h realized volatility, `--mode hivol`/`extra6`, `--offline-fixture`, writes audit JSON + `union_all_universes`) |
| [`scripts/tools/test_py_c02_c03_fixes.py`](./test_py_c02_c03_fixes.py) | 650 | Offline stdlib `unittest` + Rust NDJSON contract suite verifying V4 `FINAL_SUMMARY` Ref retrocompat (`PilotStateStore`) and C03 funding rollover/reconnect |
| [`scripts/tools/test_record_raw_tape.py`](./test_record_raw_tape.py) | 522 | Offline stdlib `unittest` suite for `record_raw_tape.py` (gzip/plain capture, `min_free_gb`, `max_secs`, `stop_event`, malformed/tampered/truncated `--verify`, `0` network calls) |
| [`scripts/tools/test_select_v13_universe.py`](./test_select_v13_universe.py) | 397 | Offline stdlib `unittest` suite validating all 5 gates (`qtyStep*px` rejection, 1-tick Gate 4 alignment, `BTCUSDT` exclusion, 168h log-return vol math, `--mode hivol`/`extra6` E2E, `0` network calls) |
| [`scripts/tools/test_v4_integration.py`](./test_v4_integration.py) | 749 | Offline stdlib `unittest` + release-binary E2E contract suite verifying 24-symbol `v4`/`v13` feeder parity, 10-topic Bybit chunking, `1000PEPEUSDT`, WS reconnect rollover, `deploy/v4/` (`3` units + `.env` mode `600` + `bash -n`/`--dry-run`), zero hardcoded secrets or legacy `-tg` tokens, and `vortex-alfa` 24-sym 9-arm 9-vault 27-portfolio (`64,500,2000`) E2E (`m_cum_ref == 321`, `drift_e8 == 0`) |
| [`scripts/tools/test_v4_telegram.py`](./test_v4_telegram.py) | 731 | Offline stdlib `unittest` suite (`8` tests, `0` network calls) verifying `CycleFlushV1/V2/V3`, `V3 ARMED/DISARMED`, `IsolatedLiquidation`, `PruneEmergency` 2A/2B, `VaultSweep`, `$64->$95` anti-double-count, `TakeProfitSv`/`PruneAntiStub` silence, 4h HB + EOF, atomic restart dedup, HTTP 429 retry & secret redaction |
| [`scripts/tools/test_v4_web_observatory.py`](./test_v4_web_observatory.py) | 587 | Offline stdlib `ThreadingHTTPServer` integration suite (`0` network calls): CLI `--port 8794` / `--vault-dir` / `--offline-klines`, 9-vault x 3-tier `200` + Option A+ `1.75%`/`3.50%` + live `cycle_flush` telemetry & filtering + `24` differentials + anti-double-count MTM + 3-unit `server_health`, strict `400` on `ALL`/`Todos`, HTML `<select>`/`<canvas>`/zero-CDN audit on `/` & `/legacy`, and `vortex-alfa` 24-sym E2E -> live Web Observatory |
| [`scripts/tools/README.md`](./README.md) | — | Workspace contract & VORTEX-ALFA-4 scripts inventory record |

## `scripts/web_observatory/` Package Inventory (`127.0.0.1:8794`)

| Module | Lines | Responsibility |
|---|---:|---|
| [`scripts/web_observatory/__init__.py`](../web_observatory/__init__.py) | 134 | V4 constants (`DIAGNOSTIC_ABLATION_ONLY`, `M_CUM_V4=321`, `T_CRIT_V4=4.1649`), 9-arm (`V4_ARMS`) / 5-tier (`V4_TIERS`) / universe metadata, strict arm/tier resolvers rejecting `ALL`/`Todos` |
| [`scripts/web_observatory/goal_metrics.py`](../web_observatory/goal_metrics.py) | 190 | Observational Micro64 `$64 -> $95` (+48.44%) tracker across all 9 arms, deterministic series downsampling (`compress_series`), first-hit UTC & ETA math |
| [`scripts/web_observatory/vault_store.py`](../web_observatory/vault_store.py) | 466 | Thread-safe 9-vault JSONL tailer (`VaultObservatoryStore`), anti-double-count MTM engine (`OpWallet + uPnL + VaultLocked`), live Cycle-Flush & Option A+ queries, 3-unit `systemd` health (`_V4_SVCS`), FIFO curve, text audit builder |
| [`scripts/web_observatory/klines_cache.py`](../web_observatory/klines_cache.py) | 218 | Thread-safe LRU Bybit V5 OHLC kline cache with deterministic vault offline fallback plus `ENTRY`/`TP`/`SL`/`LIQ` overlays |
| [`scripts/web_observatory/http_server.py`](../web_observatory/http_server.py) | 257 | `make_observatory_handler` strict HTTP router (`/`, `/legacy`, `/health`, `/api/status`, `/api/audit`, `/api/vault/{arm}/{trades,events,fifo}`, `/api/klines`, `/api/trades`) |
| [`scripts/web_observatory/ui_styles.py`](../web_observatory/ui_styles.py) | 133 | Self-contained dark-mode CSS design tokens, accessible focus/tablist/table/progress-bar layout |
| [`scripts/web_observatory/ui_charts_js.py`](../web_observatory/ui_charts_js.py) | 371 | Zero-CDN HTML5 `<canvas>` engine for OHLC candles + `ENTRY`/`TP`/`SL`/`LIQ 5x` overlays, tier FIFO chart, and `$64 -> $95` curves |
| [`scripts/web_observatory/ui_app_js.py`](../web_observatory/ui_app_js.py) | 472 | Vanilla JS controllers and DOM renderers for the 9-arm Cycle-Flush observatory (`/`) and compact `/legacy` view |
| [`scripts/web_observatory/ui_templates.py`](../web_observatory/ui_templates.py) | 335 | Standalone offline HTML5 templates (`render_dashboard_html`, `render_legacy_html`) with 9-arm / active-tier selectors, Option A+ `1.75%`/`3.50%`, `cycle_flush` filter, and zero external CDNs |

## `deploy/v4/` Packaging Note (`sniper-tokio-v4`)

Production single-shot 168h deployment artifacts live in `deploy/v4/` (all UTF-8 without BOM, pure LF `\n`):
- `deploy/v4/install_v4_tokio.sh` (313 lines): Idempotent installer (disk/NTP checks, `.env` mode-`600` & key presence validation without printing values or overwriting `.env`, `cargo build --release -j 1 --bin vortex-alfa`, installs all 3 systemd units without running `systemctl enable`, supports `--dry-run --repo-dir . --skip-build`).
- `deploy/v4/run_v4_168h.sh` (131 lines): FIFO pipeline wrapper connecting `scripts/live_feeder_bybit.py` (`--universe v4`) to `target/release/vortex-alfa paper-live-ablation --input - --tiers 64,500,2000 --vault-dir data_local/vault_v4_168h` with signal-safe `SIGINT` forwarding solely to the feeder so the engine consumes EOF cleanly.
- `deploy/v4/run_v4_web.sh` (40 lines): Loopback (`127.0.0.1:8794`) launcher inspecting `scripts/vortex_paper_ablation_web.py --help` before conditionally appending `--vault-dir data_local/vault_v4_168h`.
- `deploy/v4/vortex-alfa4-168h.service` (31 lines): Single-shot systemd unit (`WorkingDirectory=/home/ubuntu/vortex-alfa-4`, `Restart=no`, `MemoryHigh=640M`, `MemoryMax=1024M`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30`).
- `deploy/v4/vortex-alfa4-tg.service` (30 lines): Dedicated anti-spam Telegram notifier unit (`WorkingDirectory=/home/ubuntu/vortex-alfa-4`, `EnvironmentFile=/home/ubuntu/vortex-alfa-4/.env`, `MemoryHigh=96M`, `MemoryMax=128M`, `Nice=15`, `IOSchedulingClass=idle`, `Restart=on-failure`, `RestartSec=5s`).
- `deploy/v4/vortex-alfa4-web.service` (31 lines): Loopback Web Observatory unit (`WorkingDirectory=/home/ubuntu/vortex-alfa-4`, `VORTEX_WEB_PORT=8794`, `VORTEX_VAULT_DIR=data_local/vault_v4_168h`, `ReadOnlyPaths=/home/ubuntu/vortex-alfa-4/data_local`).
