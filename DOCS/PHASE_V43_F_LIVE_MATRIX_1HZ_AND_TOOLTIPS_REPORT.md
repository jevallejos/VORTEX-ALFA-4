# PHASE 4.3-F: Live Matrix 1 Hz RAM Publisher, `/api/matrix` Gzip/Fallback & 11-Arm Tooltips

| Field | Value |
| --- | --- |
| **System / Phase** | `VORTEX-ALFA-4.3` — Phase `4.3-F` |
| **Repository / Branch / HEAD** | `D:\Desarrollo\VORTEX-ALFA-4` \| `main` \| `96018a0` |
| **Execution Mode** | `LOCAL-ONLY / ZERO-DEPLOY` (no SSH, no remote `systemd` changes) |
| **Matrix Dimensions** | `11` arms (`M3 -> M5 -> M4`) x `4` tiers (`Tier100`, `Tier200`, `Tier1000`, `Tier2000`) = `44` portfolios, `24` symbols |
| **Statistical & Accounting Constants** | `M_CUM_REF = 339`, `t_crit_ref = 4.1773`, `global_max_abs_drift_e8 = 0`, `e_total_mtm_e8 == op_wallet_e8 + upnl_e8 + vault_locked_e8` |
| **Hygiene & Size Limits** | Rust `<= 350` L (`max = 342`), Web Python `<= 450` L (`max = 445`), Report `<= 24,576` B, UTF-8 no-BOM, pure LF |

---

## 1. Executive Summary

Phase `4.3-F` upgrades the `/matrix` command dashboard from 60-second disk-vault polling to a dual-path **1 Hz in-RAM live telemetry pipeline** with automatic disk-vault fallback and interactive per-arm forensic tooltips:

1. **Rust 1 Hz RAM Publisher (`src/application/ablation_live_matrix.rs`)**: Emits compact single-line JSON to `--live-matrix-path` (default `/dev/shm/vortex_alfa4/live_matrix.json` in `deploy/v4/`) every `--live-matrix-secs` (default `1`, min `1`; disabled when omitted), atomically via `<path>.tmp` -> `fs::rename` (with retry on Windows), zero disk-vault reads/writes, zero heap allocations on non-due ticks, immediate flush on manual command acks, `PULSE` boundary flushes, and `FINAL_SUMMARY` flush at EOF.
2. **Web Observatory Endpoint (`GET /api/matrix`)**: `LiveMatrixReader` uses an `(st_mtime_ns, st_size)` stat-cache with a `15` s staleness limit and falls back transparently to `vault_fallback` (`project_status_to_matrix`) when the RAM file is missing, corrupt, stale, `FINAL_SUMMARY`, or finalized (`summary_all.json` present). Responses enforce `Cache-Control: no-store` and on-the-fly `gzip.compress(..., compresslevel=1)` when `Accept-Encoding: gzip` is sent (`Vary: Accept-Encoding`), exposing `"live_source": "ram_1hz" | "vault_fallback"` and lean `arms_meta` (without `symbols`).
3. **`/matrix` Anti-Flicker 1 Hz & `#mxArmTip` Tooltips**: Frontend polling uses `MX.busy` concurrency gating, `visibilitychange` auto-pause/resume, `#srcBadge` (`1 Hz RAM` vs `60s Vault`), `Auto 1s: ON / PAUSA`, and `MX.sig` / `MX.cells` differential patching that preserves `<th class="mx-row-hd">` and `M4Manual` `<button class="btn-manual">` controls, paired with delegated hover/focus/Escape `#mxArmTip` tooltips for all `11` arms (`M3R`..`M4M`).
4. **Deployment Hardening (`deploy/v4/`)**: Aligns `run_v4_168h.sh`, `run_v4_web.sh`, `vortex-alfa4-168h.service`, `vortex-alfa4-web.service`, and `install_v4_tokio.sh` for `/dev/shm/vortex_alfa4` (`chmod 755`, `ReadWritePaths=/dev/shm`, `ReadOnlyPaths=/dev/shm`) under strict `LOCAL-ONLY / ZERO-DEPLOY` discipline.

---

## 2. Modified & Created Files + 4 Leyes D Compliance

### 2.1 Rust Engine & Integration Tests

- **Aggregate Metrics**: `TOTAL_SRC_RS = 83`, `MAX_SRC_LINES = 342 <= 350` (`src/application/ablation_manual_state.rs`), `FILES_OVER_350 = 0`.
- **Top-10 `src/**/*.rs` by line count**:
  `ablation_manual_state.rs:342`, `types.rs:331`, `ablation_runner_step.rs:331`, `ablation_flight_recorder.rs:331`, `ablation_market_1m.rs:330`, `ablation_runner.rs:329`, `ablation_signals.rs:327`, `ablation_vault_summary.rs:326`, `ablation_vault_events.rs:326`, `ablation_trade_traj.rs:322`.

| File | Lines | Status | Role in Phase 4.3-F |
| --- | ---: | --- | --- |
| `src/application/ablation_live_matrix.rs` | 249 | NEW | `LiveMatrixWriter`, `is_due(ts)`, compact JSON builder, atomic tmp+rename flush |
| `src/application/mod.rs` | 44 | MOD (+1) | Exposes `pub mod ablation_live_matrix;` |
| `src/application/ablation_runner.rs` | 329 | MOD | `live_matrix` field, `enable_live_matrix`, `PULSE` and `FINAL_SUMMARY` EOF flushes |
| `src/application/ablation_runner_step.rs` | 331 | MOD | `step_manual_and_live_matrix` immediate manual-ack + 1 Hz `is_due(r)` flush hook |
| `src/interfaces/cli_paper_live.rs` | 275 | MOD | `--live-matrix-path` & `--live-matrix-secs` (default `1`, min `1`) CLI wiring |
| `tests/v43_f_live_matrix_1hz_tests.rs` | 513 | NEW | `4` integration tests verifying 1 Hz cadence, zero-alloc gate, manual/EOF flushes, `drift_e8 == 0` |

### 2.2 Python Web Observatory & Integration Tools

- **Aggregate Metrics**: `WEB_PY_FILES = 26`, `MAX_WEB_PY_LINES = 445 <= 450` (`scripts/web_observatory/test_v4_web_observatory.py`), `WEB_OVER_450 = 0`.

| File | Lines | Status | Role in Phase 4.3-F |
| --- | ---: | --- | --- |
| `scripts/web_observatory/live_matrix_reader.py` | 164 | NEW | `LiveMatrixReader` `(st_mtime_ns, st_size)` cache, `15` s staleness, `project_status_to_matrix` |
| `scripts/web_observatory/ui_arm_tooltips.py` | 225 | NEW | `ARM_TOOLTIP_CSS`, `ARM_TOOLTIP_JS` (`#mxArmTip` hover/focus/Escape, clamping, 11-arm specs) |
| `scripts/web_observatory/test_v4_live_matrix.py` | 251 | NEW | `3` unit/integration tests for `LiveMatrixReader`, `/api/matrix` gzip/fallback, `/matrix` tooltips |
| `scripts/web_observatory/http_server.py` | 419 | MOD | `GET /api/matrix` routing, gzip (`compresslevel=1`), `Vary: Accept-Encoding`, fallback cache |
| `scripts/web_observatory/ui_matrix.py` | 415 | MOD | `#srcBadge`, `MX.busy`, `MX.sig`/`MX.cells` diff patching, `visibilitychange`, tooltip wiring |
| `scripts/vortex_paper_ablation_web.py` | 411 | MOD | `--live-matrix-path` CLI argument passed to `make_observatory_handler` |
| `scripts/tools/test_v4_integration.py` | 1381 | MOD | Integration suite coverage aligned with Phase 4.3-F contracts |

### 2.3 Deployment Wrappers & Systemd Units (`deploy/v4/`)

| File | Lines | Status | Alignment Summary |
| --- | ---: | --- | --- |
| `deploy/v4/run_v4_168h.sh` | 144 | MOD | Creates `/dev/shm/vortex_alfa4` (`chmod 755`), passes `--live-matrix-path` & `--live-matrix-secs` |
| `deploy/v4/run_v4_web.sh` | 63 | MOD | Passes `--live-matrix-path` (default `/dev/shm/vortex_alfa4/live_matrix.json`) when supported |
| `deploy/v4/vortex-alfa4-168h.service` | 34 | MOD | Sets `VORTEX_LIVE_MATRIX_PATH=/dev/shm/vortex_alfa4/live_matrix.json`, `VORTEX_LIVE_MATRIX_SECS=1`, `ReadWritePaths=/dev/shm` |
| `deploy/v4/vortex-alfa4-web.service` | 36 | MOD | Sets `VORTEX_LIVE_MATRIX_PATH=/dev/shm/vortex_alfa4/live_matrix.json`, `ReadOnlyPaths=/dev/shm` |
| `deploy/v4/install_v4_tokio.sh` | 319 | MOD | Runbook updated with `/api/matrix` & `/dev/shm/vortex_alfa4/live_matrix.json` verification |

---

## 3. Technical Contracts

### 3.1 Contract 1 — Engine 1 Hz RAM Publisher (`live_matrix.json`)

- **CLI Flags (`cli_paper_live.rs`)**:
  - `--live-matrix-path <PATH>`: Enables `AblationRunner::enable_live_matrix(path, live_matrix_secs)`. If omitted, RAM matrix emission stays completely disabled.
  - `--live-matrix-secs <N>`: Publication interval in seconds; defaults to `1`, minimum `1` (`0` returns `DomainError::Cli("--live-matrix-secs must be >= 1")`).
- **Atomic Single-Line Emission**:
  - Serializes a single compact JSON line (no pretty indentation) to `<path>.tmp` and atomically replaces `<path>` via `fs::rename` (with retry loop on Windows sharing/lock errors).
  - Performs **zero** disk-vault reads or writes during live matrix publication.
- **Hot-Path Allocation Discipline**:
  - On non-due ticks, `LiveMatrixWriter::is_due(ts)` performs pure integer timestamp comparison and returns `false` with **zero heap allocations**.
- **Flush Triggers**:
  - **1 Hz Periodic**: `step_manual_and_live_matrix` invokes `flush_live_matrix_now(r, "RUNNING")` when `lm.is_due(r)` is true.
  - **Immediate Manual-Ack**: Any increment of `ManualCommandProcessor::acks_count` (`ManualPositionClose` or `ManualCycleFlush`) triggers immediate `flush_live_matrix_now(r, "RUNNING")` on the same tick.
  - **Pulse Boundary**: `AblationRunner::emit_pulse` flushes with status `"PULSE"`.
  - **Clean EOF**: `AblationRunner::finish_with` calls `flush_live_matrix_eof(&summary)` emitting `"FINAL_SUMMARY"` after `close_eof_all` and final sweeps.
- **Exact `i128` E8 & Matrix Invariants**:
  - All `44` portfolios maintain `e_total_mtm_e8 == op_wallet_e8 + upnl_e8 + vault_locked_e8` with `global_max_abs_drift_e8 == 0`, `M_CUM_REF = 339`, and `t_crit_ref = 4.1773`.

### 3.2 Contract 2 — Web Observatory `GET /api/matrix` & `LiveMatrixReader`

- **Stat-Cache & Staleness Guard (`live_matrix_reader.py`)**:
  - Tracks `(st_mtime_ns, st_size)` so repeated 1 Hz requests avoid redundant disk/RAM parsing when the snapshot has not changed.
  - Enforces a `15` s maximum staleness threshold against current timestamp/clock.
- **Automatic `vault_fallback`**:
  - Falls back automatically to `project_status_to_matrix(payload, manual_enabled=...)` (backed by `_status_disk_sig` + `matrix_fb_cache`) whenever `live_matrix.json` is missing, unreadable/corrupt JSON, stale (`> 15` s), has `status == "FINAL_SUMMARY"`, or when `<vault_dir>/summary_all.json` exists.
- **Payload & HTTP Headers (`http_server.py`)**:
  - Sets `"live_source": "ram_1hz"` when served from valid live RAM snapshot, or `"vault_fallback"` when projected from vault status.
  - Keeps `arms_meta` lean (omits per-arm `symbols` arrays to minimize 1 Hz wire size).
  - Always emits `Cache-Control: no-store`.
  - When request headers include `Accept-Encoding: gzip`, returns `gzip.compress(raw, compresslevel=1)` with `Content-Encoding: gzip` and `Vary: Accept-Encoding`.

### 3.3 Contract 3 — `/matrix` Anti-Flicker 1 Hz & 11-Arm Tooltips

- **Polling & Visibility Control (`ui_matrix.py`)**:
  - `MX.busy` concurrency lock prevents overlapping `fetch("/api/matrix", { cache: "no-store" })` requests under jitter or slow links.
  - `document.addEventListener("visibilitychange", ...)` skips background ticks while hidden and triggers an immediate `refreshMatrix()` when returning visible if `MX.auto` is active.
  - Header controls expose `#srcBadge` (`1 Hz RAM` [`badge b-ok`] vs `60s Vault` [`badge b-univ`]) and `#btnAuto` toggling `Auto 1s: ON` / `Auto 1s: PAUSA`.
- **Anti-Flicker Differential DOM Patching**:
  - `MX.sig` caches active `arms.join(",") + "|" + tiers.join(",")`. `rebuildMatrixSkeleton` runs only when matrix topology changes.
  - `MX.cells` stores per-cell DOM node references and last-rendered HTML/style strings (`cls`, `bg`, `topHtml`, `footHtml`), updating only changed fragments.
  - Row headers (`<th class="mx-row-hd mx-row-hd-hover" data-arm="..." tabindex="0">`) and `<button class="btn-manual">` (`Cerrar Ciclo` on `M4Manual`) are never torn down or recreated across 1 Hz updates, preserving focus, hover state, and click targets.
- **`#mxArmTip` Delegated Tooltip (`ui_arm_tooltips.py`)**:
  - Single floating `<div id="mxArmTip" class="mx-tip" role="tooltip" hidden>` anchored via event delegation on `mouseenter`/`mouseleave`, `focusin`/`focusout`, and `Escape` dismissal, with dynamic viewport clamping.
  - Complete specification of all `11` canonical arms (`M3R`..`M4M`):

| # | Code | Canonical Arm | Universe | Cycle / Mode | Defenses (`VolCap 120`, `Hyper1200`, `A2.4 (72/40)`, `EXP_05 (6h)`, `Poda L2A/L2B`) | TG Tier200 Alerts |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `M3R` | `M3Ref` | `M3_11` (`11`) | Ref (`Sinking Fund`, `OptA+`, sin Cycle) | `Poda L2A/L2B` (`2A+2B+OptA+`); sin `VolCap 120`, sin `Hyper1200`, sin `A2.4`, sin `EXP_05` | `OFF` |
| 2 | `M3V2` | `M3CycleV2` | `M3_11` (`11`) | `CycleV2` (`10%->35%`, `24h->49h`) | `VolCap 120`, `Hyper1200`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B`, sin `A2.4`, sin `EXP_05` | `ON` |
| 3 | `M3V3` | `M3TargetV3` | `M3_11` (`11`) | `TargetV3` (`+1.0%` / `100` bps `TargetMtmAll`) | `VolCap 120`, `Hyper1200`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B`, sin `A2.4`, sin `EXP_05` | `ON` |
| 4 | `M5R` | `M5HeavyRef` | `M5_HEAVY_17` (`17`) | Ref (`Sinking Fund`, `OptA+`, sin Cycle) | `Poda L2A/L2B` (`2A+2B+OptA+`); sin `VolCap 120`, sin `Hyper1200`, sin `A2.4`, sin `EXP_05` | `OFF` |
| 5 | `M5V2` | `M5HeavyCycleV2` | `M5_HEAVY_17` (`17`) | `CycleV2` (`10%->35%`, `24h->49h`) | `VolCap 120`, `Hyper1200`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B`, sin `A2.4`, sin `EXP_05` | `ON` |
| 6 | `M5V3` | `M5HeavyTargetV3` | `M5_HEAVY_17` (`17`) | `TargetV3` (`+1.0%` / `100` bps `TargetMtmAll`) | `VolCap 120`, `Hyper1200`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B`, sin `A2.4`, sin `EXP_05` | `ON` |
| 7 | `M4R` | `M4Ref` | `UNIVERSE_18` (`18`) | Ref (`Sinking Fund`, `OptA+`, sin Cycle) | `Poda L2A/L2B` (`2A+2B+OptA+`); sin `VolCap 120`, sin `Hyper1200`, sin `A2.4`, sin `EXP_05` | `OFF` |
| 8 | `M4F3` | `M4FortressV3` | `UNIVERSE_18` (`18`) | `CycleV2` (`10%->35%`, `24h->49h`) | `VolCap 120`, `Hyper1200`, `A2.4 (72/40)`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B`, sin `EXP_05` | `ON` |
| 9 | `M4V3` | `M4TargetV3` | `UNIVERSE_18` (`18`) | `TargetV3` (`+1.0%` / `100` bps `TargetMtmAll`) | `VolCap 120`, `Hyper1200`, `A2.4 (72/40)`, `EXP_05 (6h)`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B` | `ON` |
| 10 | `M4V4` | `M4TargetV4` | `UNIVERSE_18` (`18`) | `TargetV4` (`+3.0%` `Tier100/200`, `+1.0%` `Tier1000/2000`) | `VolCap 120`, `Hyper1200`, `A2.4 (72/40)`, `EXP_05 (6h)`, Podas `AntiStub` + `BE Decay`; sin `L2A/L2B` | `ON` |
| 11 | `M4M` | `M4Manual` | `UNIVERSE_18` (`18`) | Manual (`1-a-1` `30m` cd + `ManualCycleFlush`) | `VolCap 120`, `Hyper1200`, `A2.4 (72/40)`, `EXP_05 (6h)`; sin `CycleV2`, sin `Target`, sin `Poda L2A/L2B` | `ON` |

---

## 4. Forensic Verification Results

| Gate | Command / Suite | Observed Result |
| --- | --- | --- |
| **GATE 1** | `cargo fmt --all -- --check` | `PASS` (`0` formatting diffs) |
| **GATE 1** | `cargo clippy --all-targets -- -D warnings` | `PASS` (`0` warnings) |
| **GATE 1** | `cargo test --all-targets` | `PASS` (`148/148` passed across `23` integration suites, incl. `4/4` `v43_f_live_matrix_1hz_tests`) |
| **GATE 1** | `cargo build --release --bin vortex-alfa` | `PASS` (`0` warnings, `0` failures) |
| **GATE 2** | `vortex_alfa4_telegram.py --self-test` | `PASS` (`13` Tier200 alerts) |
| **GATE 2** | `scripts/tools` suite (`test_v4_integration.py`) | `PASS` (`56/56`, `RAM_BOUNDS cur=5.137/peak=5.555 MiB`, `RAM_BOUNDS_V43 cur=0.686/peak=1.456 MiB`) |
| **GATE 2** | `scripts/web_observatory` suite | `PASS` (`8/8`, `tracemalloc peak=2.328 MiB`) |
| **GATE 2** | `certify_v4_e2e.py --offline-only` (Cert A + Cert C Chaos 1..4) | `PASS` (`scanned_v3_files=128`, `v3_hits=0`, `v40_hits=0`, `hardcode_matrix_hits=0`, `v43_purge_hits=0`, `offline_e2e.tracemalloc_peak_mib=1.637`, `chaos_3.tracemalloc_peak_mib=1.241`, `chaos_4.git_archive_entries=271`, `forbidden_archive_entries=0`) |
| **GATE 3** | Source & Path Integrity Audit | `FORBIDDEN_SRC_HITS=0`, `CARGO_DIFF_BYTES=0`, `FEEDER_DIFF_BYTES=0`, `TG_DIFF_BYTES=0`, `DATA_LOCAL_DIFF_BYTES=0`, `RESEARCH_DIFF_BYTES=0`, `BOM=0`, `CRLF=0`, `PYCACHE=0`, `GIT_HEAD=96018a0` |

---

## 5. Deployment Checklist (`sniper-tokio-4`, `LOCAL-ONLY / ZERO-DEPLOY`)

> **Status**: Not deployed in Phase `4.3-F`. Execute only during an explicit operator deployment window on `sniper-tokio-4`.

1. **Systemd Namespace & `/dev/shm` Pre-Flight**:
   - `vortex-alfa4-168h.service`: uses `ReadWritePaths=/dev/shm` (not `/dev/shm/vortex_alfa4`), preventing `226/NAMESPACE` if `/dev/shm/vortex_alfa4` does not exist yet at unit boot.
   - `run_v4_168h.sh`: runs `mkdir -p "$LIVE_MATRIX_DIR"` + `chmod 755 "$LIVE_MATRIX_DIR"` (`/dev/shm/vortex_alfa4`) before spawning `vortex-alfa` with `--live-matrix-path /dev/shm/vortex_alfa4/live_matrix.json --live-matrix-secs 1`.
   - `vortex-alfa4-web.service`: uses `ReadOnlyPaths=/dev/shm` (avoiding `226/NAMESPACE` on reboot if web starts before `/dev/shm/vortex_alfa4` exists), and `run_v4_web.sh` passes `--live-matrix-path /dev/shm/vortex_alfa4/live_matrix.json`.
2. **Install & Single-Shot Start (`do NOT run systemctl enable` on `168h`)**:
   - `bash deploy/v4/install_v4_tokio.sh --dry-run` -> `bash deploy/v4/install_v4_tokio.sh`
   - `sudo systemctl start vortex-alfa4-168h.service`
   - `sudo systemctl start vortex-alfa4-web.service vortex-alfa4-tg.service`
3. **Loopback Tunnel & `curl` Verification**:
   - Local tunnel: `ssh -N -L 8794:127.0.0.1:8794 ubuntu@sniper-tokio-4`
   - Health check: `curl -s http://127.0.0.1:8794/health`
   - 1 Hz matrix payload check (`"live_source":"ram_1hz"` while running, `"vault_fallback"` if stale/EOF): `curl -s http://127.0.0.1:8794/api/matrix`
   - Gzip header check (`Content-Encoding: gzip`, `Vary: Accept-Encoding`, `Cache-Control: no-store`): `curl -s -H "Accept-Encoding: gzip" -D - http://127.0.0.1:8794/api/matrix -o /dev/null`
   - Matrix UI check: `curl -sI http://127.0.0.1:8794/matrix`
4. **Clean Early Stop (Preserves EOF `FINAL_SUMMARY` & Vault Flush)**:
   - `sudo systemctl stop vortex-alfa4-tg.service vortex-alfa4-web.service vortex-alfa4-168h.service`
