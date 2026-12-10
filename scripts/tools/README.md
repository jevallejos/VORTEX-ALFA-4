# `scripts/tools/` — Validation & Forensic Audit Workspace

Clean workspace directory reserved for ex-ante validation, E2E certification, and post-72h/168h forensic audit tools (V1.2 -> V1.3 Prompts 0-5).

- Keep scripts domain-agnostic, pure-stdlib when possible, and encoded in UTF-8 without BOM using LF (`\n`) line endings.
- Do not store transient runtime outputs, logs, or `__pycache__/` artifacts here; runtime captures belong under `data_local/` (gitignored) and temporary test outputs belong in OS `%TEMP%` with guaranteed cleanup.

## Surviving Active Scripts Inventory (V1.3 Prompt 5 Certified)

| File | Lines | Role & Static Audit |
|---|---:|---|
| `scripts/live_feeder_bybit.py` | 1,437 | Pure-stdlib Bybit/Binance WS public market data feeder -> NDJSON (`v13` 24-symbol union / `v12` 13-symbol / `--symbols` override, 10-topic Bybit subscribe chunking + `0.05s` delay, Binance `1000PEPEUSDT` handling, C03 funding rollover fixed) |
| `scripts/vortex_paper_ablation_web.py` | 345 | Modular V1.3 5-vault Web Observatory CLI facade (`127.0.0.1:8793`, `--vault-dir`, `--offline-klines`, `--summary-json` / `--events-jsonl` / `--trades-jsonl`, plus `PilotStateStore` C02 retrocompat) |
| `scripts/web_observatory/` | 2,446 | 9-module pure-stdlib V1.3 5-vault observatory package (`__init__.py` 111, `goal_metrics.py` 185, `vault_store.py` 430, `klines_cache.py` 218, `http_server.py` 243, `ui_styles.py` 125, `ui_charts_js.py` 365, `ui_app_js.py` 437, `ui_templates.py` 332; all `<= 450` lines, offline HTML5 `<canvas>`, strict no-`ALL`/`Todos` HTTP 400 validation) |
| `scripts/vortex_paper_ablation_telegram.py` | 2,014 | Pure-stdlib Telegram notifier supporting V1.3 5-vault mode (`--vault-dir`), `--tg-tiers` filtering, critical alerts across all tiers (`liquidation`, `vault_sweep`, `prune_action(Emergency)`), anti-double-count `$64 -> $95` milestone, 4h heartbeat, and EOF summary (`--self-test` verified) |
| `scripts/run_pilot_15m.ps1` | 52 | Windows PowerShell 5.1 15-minute live pilot launcher for `paper-live-ablation` |
| [`scripts/tools/audit_v12_final.py`](./audit_v12_final.py) | 2,062 | Pure-stdlib deterministic read-only forensic analyzer over `data_local/pilot72h_*` (6 mandatory audits + V1.3 design annex, `drift_e8 == 0`, `0` network calls) |
| [`scripts/tools/test_py_c02_c03_fixes.py`](./test_py_c02_c03_fixes.py) | 559 | Offline stdlib `unittest` + Rust NDJSON contract suite verifying C02 (`FINAL_SUMMARY`) and C03 (funding rollover/reconnect) |
| [`scripts/tools/record_raw_tape.py`](./record_raw_tape.py) | 825 | Pure-stdlib NDJSON raw market tape recorder (`.ndjson.gz` / `--no-gzip` `.ndjson`, `--universe` / `--symbols` forwarding, sibling `.meta.json`, disk/deadline/signal guards) & offline `--verify` integrity auditor |
| [`scripts/tools/test_record_raw_tape.py`](./test_record_raw_tape.py) | 522 | Offline stdlib `unittest` suite for `record_raw_tape.py` (gzip/plain capture, `min_free_gb`, `max_secs`, `stop_event`, malformed/tampered/truncated `--verify`, `0` network calls) |
| [`scripts/tools/select_v13_universe.py`](./select_v13_universe.py) | 591 | Pure-stdlib ex-ante 5-gate dual-venue universe selector (`Bybit V5 Linear` + `Binance USDT-M Futures`, 168h realized volatility, `--mode hivol`/`extra6`, `--offline-fixture`, writes audit JSON + `union_all_universes`) |
| [`scripts/tools/test_select_v13_universe.py`](./test_select_v13_universe.py) | 397 | Offline stdlib `unittest` suite validating all 5 gates (incl. `ZECUSDT` `qtyStep*px` rejection, 1-tick Gate 4 alignment, `BTCUSDT` exclusion, 168h log-return vol math, `--mode hivol`/`extra6` E2E, `0` network calls) |
| [`scripts/tools/test_v13_prompt4_integration.py`](./test_v13_prompt4_integration.py) | 1,372 | Offline stdlib `unittest` + release-binary E2E contract suite verifying 24-symbol Rust/JSON/feeder parity, 8-chunk Bybit WS + reconnect rollover, `1000PEPEUSDT`, `record_raw_tape` universe forwarding, 5-vault/25-portfolio Telegram alerts + `$95` anti-double-count, `deploy/v13/` static/CLI contracts, and `vortex-alfa` 24-sym E2E + Telegram `--dry-run --once` |
| [`scripts/tools/test_v13_web_observatory.py`](./test_v13_web_observatory.py) | 417 | Offline stdlib HTTP `ThreadingHTTPServer` integration suite (`0` network calls): CLI `--vault-dir` / `--offline-klines`, 5-vault/25-portfolio `200` + strict `400` (`ALL`/`Todos`/missing tier/bad interval/bad symbol), HTML `<select>`/`<canvas>`/zero-CDN audit on `/` & `/legacy`, anti-double-count `$90.00` + dual uPnL + `$64 -> $95` + markout math, and `vortex-alfa` 24-sym E2E -> live Web Observatory |
| [`scripts/tools/certify_v13_e2e.py`](./certify_v13_e2e.py) | 1,845 | Reproducible pure-stdlib V1.3 Prompt 5 certification & chaos suite (`--full`, `--offline-only`, `--only`, `--smoke-secs`): Golden parity SHA-256, 90m real-tape replay (`7.54M` ev, peak RSS, `00:00Z` funding, Web `:8793`, Telegram idempotency), 180s live 24-sym Bybit/Binance smoke (`24/24` active), Chaos `1–4` (corrupt NDJSON, abrupt EOF MTM, concurrent engine+Web+TG, `deploy/v13` `bash -n`/`--dry-run` + `git archive`), auto-cleaning all `%TEMP%` directories |
| [`scripts/tools/README.md`](./README.md) | — | Workspace contract & surviving scripts inventory record |

## `scripts/web_observatory/` Package Inventory (Prompt 4B)

| Module | Lines | Responsibility |
|---|---:|---|
| [`scripts/web_observatory/__init__.py`](../web_observatory/__init__.py) | 111 | V1.3 constants (`DIAGNOSTIC_ABLATION_ONLY`, `M_cum=314`, `t_crit=4.162`), 5-arm/5-tier/universe metadata, strict arm/tier resolvers rejecting `ALL`/`Todos` |
| [`scripts/web_observatory/goal_metrics.py`](../web_observatory/goal_metrics.py) | 185 | Observational Micro64 `$64 -> $95` (+48.44%) tracker, deterministic series downsampling (`compress_series`), first-hit UTC & ETA math |
| [`scripts/web_observatory/vault_store.py`](../web_observatory/vault_store.py) | 430 | Thread-safe 5-vault JSONL tailer (`VaultObservatoryStore`), anti-double-count MTM engine, Option A+ & pruning forensic queries, FIFO 5-tier curve, text audit builder |
| [`scripts/web_observatory/klines_cache.py`](../web_observatory/klines_cache.py) | 218 | Thread-safe LRU Bybit V5 OHLC kline cache with deterministic offline fallback from `regime_1m.jsonl` / `trades.jsonl` / `events.jsonl` / `open_positions` plus `ENTRY`/`TP`/`LIQ` overlays |
| [`scripts/web_observatory/http_server.py`](../web_observatory/http_server.py) | 243 | `make_observatory_handler` strict HTTP router (`/`, `/legacy`, `/health`, `/api/status`, `/api/audit`, `/api/vault/{arm}/{trades,events,fifo}`, `/api/klines`, `/api/trades`) |
| [`scripts/web_observatory/ui_styles.py`](../web_observatory/ui_styles.py) | 125 | Self-contained dark-mode CSS design tokens, accessible focus/tablist/table/progress-bar layout |
| [`scripts/web_observatory/ui_charts_js.py`](../web_observatory/ui_charts_js.py) | 365 | Zero-CDN HTML5 `<canvas>` engine for OHLC candles + `ENTRY`/`TP`/`SL`/`LIQ 5x` overlays, 5-tier FIFO bar/line chart, and `$64 -> $95` curves |
| [`scripts/web_observatory/ui_app_js.py`](../web_observatory/ui_app_js.py) | 437 | Vanilla JS controllers and DOM renderers for the 5-tab observatory (`/`) and compact `/legacy` view |
| [`scripts/web_observatory/ui_templates.py`](../web_observatory/ui_templates.py) | 332 | Standalone offline HTML5 templates (`render_dashboard_html`, `render_legacy_html`) with 5-arm / 5-tier selectors and zero external CDNs |

## `deploy/v13/` Packaging Note (`sniper-tokio`)

Production single-shot 168h deployment artifacts live in `deploy/v13/` (all UTF-8 without BOM, pure LF `\n`):
- `deploy/v13/install_v13_tokio.sh` (309 lines): Idempotent installer (disk/NTP/`.env` mode-600 read-only checks without echoing/overwriting `.env`, `cargo build --release -j 1 --bin vortex-alfa`, installs systemd units without running `systemctl enable`).
- `deploy/v13/run_ablation_168h.sh` (130 lines): FIFO pipeline wrapper connecting `scripts/live_feeder_bybit.py --universe v13` to `target/release/vortex-alfa paper-live-ablation --input - --tiers 64,200,500,1000,2000 --vault-dir data_local/vault_168h` with signal-safe SIGINT forwarding solely to the feeder so the engine consumes EOF cleanly.
- `deploy/v13/run_web_observatory.sh` (40 lines): Loopback (`127.0.0.1:8793`) launcher inspecting `scripts/vortex_paper_ablation_web.py --help` before conditionally appending `--vault-dir`.
- `deploy/v13/vortex-ablation-168h.service` (31 lines): Single-shot systemd unit (`Restart=no`, `MemoryHigh=640M`, `MemoryMax=1024M`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30`).
- `deploy/v13/vortex-ablation-tg.service` (30 lines): Decoupled Telegram notifier unit (`--vault-dir data_local/vault_168h --tg-tiers Micro64 --heartbeat-secs 14400 --state-file data_local/pilot168h_tg_state.json`).
- `deploy/v13/vortex-ablation-web.service` (30 lines): Loopback Web Observatory unit (`VORTEX_VAULT_DIR=data_local/vault_168h`, `ReadOnlyPaths=/home/ubuntu/vortex-ablation-64u/data_local`).

Workspace hygiene notes: `data_local/` is gitignored and stores the 4 read-only `pilot72h_*` capture artifacts audited in Phase 2, `scripts/__pycache__/` and `scripts/tools/__pycache__/` do not exist (`0` dirs), and `.gitignore` covers `data_local/`, `scripts/__pycache__/`, `scripts/**/__pycache__/`, `*.jsonl`, `*.ndjson`, `*.pyc`, `*.pyo`, `*.pyd`, `*.tmp`, `*.bak`, `*.orig`, `.pytest_cache/`, and `.env`.
