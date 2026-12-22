# PHASE 4.3-G: 14x4 Matrix (`Target01` +0.10%/+0.07% No-Treasury) & `M4Manual` Fondo 1/5 Hard Lock

| Field | Value |
| --- | --- |
| **System / Phase** | `VORTEX-ALFA-4.3` — Phase `4.3-G` |
| **Repository / Branch / Base Commit** | `D:\Desarrollo\VORTEX-ALFA-4` \| `main` \| `db50ab7` |
| **Execution Mode** | `LOCAL-ONLY / ZERO-DEPLOY` (no SSH, no remote `systemd`, no `git commit`/`push`) |
| **Matrix Dimensions** | `14` arms (`M3 -> M5 -> M4`, `M4Manual` `#14`) x `4` tiers (`Tier100/200/1000/2000`) = `56` portfolios, `24` symbols |
| **Statistical & Accounting Invariants** | `M_CUM_REF = 342`, `t_crit_ref = 4.1793` (`4.179308` Acklam `@0.01`), `25` causal diffs (`100` tuples), `global_max_abs_drift_e8 = 0` |
| **Exact `i128` E8 Identities** | `op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8 == realized_net_e8`; `e_total_mtm_e8 == op_wallet_e8 + upnl_e8 + vault_locked_e8 + manual_reserve_e8` |
| **Compliance & Size Caps** | `src/**/*.rs = 85` (`max = 343 <= 350`), `scripts/web_observatory/*.py = 26` (`max = 445 <= 450`), Report `<= 28,672` B, `UTF-8` LF |

---

## 1. Executive Summary

Phase `4.3-G` expands the canonical ablation lab from `11x4 = 44` to **`14x4 = 56` portfolios** while keeping the `24`-symbol tradeable union intact and preserving strict single-binary isolation across all `14` vaults:

1. **Three Ultra-Short Base-Ref Arms (`M3Target01`, `M5HeavyTarget01`, `M4Target01`)**: Placed right after each family's `TargetV3` arm in canonical `M3 -> M5 -> M4` order (`M4Manual` moved cleanly to `#14`). Each replicates its parent `Ref` entry filter and defenses (`VolCap=OFF`, `Hyper1200=OFF`, `A2.4=OFF`, `EXP_05=OFF`, `L0=ON`, `L1=ON`, `L2A=ON`, `L2B` inactive via `SF=0`), disables treasury sweeps (`uses_treasury_option_a_plus() = false`, `target_cycle_sweeps_vault() = false`, `VaultLocked == $0.00`), compounds `100%` into `OpWallet`, triggers `CycleTargetFlush` at **`+0.10%` (`10` bps)** on `Tier100`/`Tier200` and **`+0.07%` (`7` bps)** on `Tier1000`/`Tier2000` net post-taker, and remains completely silenced in Telegram (`SILENCED_TARGET01_ARMS`).
2. **Assisted Fondo 1/5 & UI+Rust Hard Lock on `M4Manual`**: Implemented in `src/application/ablation_manual_reserve.rs` (`ManualReserveState`, `64` B `#[repr(C)]`) without adding lines to `ablation_manual_state.rs` (`342 <= 350` L). Every `5`-th net-positive closed trade (`manual_win_count % 5 == 0`) atomically moves `100%` of that net win into `manual_reserve_e8`. Before `ManualPositionClose`, Rust evaluates Taker close equity at live BBO (`VIP-0` ceil fee) and enforces `loss_e8 <= manual_reserve_e8`; insufficient reserve rejects the close (`insufficient_manual_reserve`) with zero state mutation or cooldown, while covered red closes reimburse `loss_e8` 1:1 from `manual_reserve_e8` -> `op_wallet_e8`. In Web Observatory (`:8794`), `"Cerrar"` renders `disabled` (`Cerrar (Falta $X.XX)`) when uncovered and shows `<span class="badge b-cov">CUBIERTO F1/5</span>` when covered.
3. **Systemd Memory Headroom (`deploy/v4/`)**: Updates `vortex-alfa4-168h.service` to `MemoryHigh=768M` (`MemoryMax=1024M`) and updates unit descriptions and scripts to `14` arms / `56` portfolios while maintaining the `8` active Telegram arms.

---

## 2. Canonical 14-Arm x 4-Tier = 56-Portfolio Matrix (`M3 -> M5 -> M4`)

| # | Code | `ArmId` / Policy Name | `VaultDir` | Universe (`N`) | Cycle / Target / Treasury Mode | Exact Defenses (`1:1` Rust) | TG Tier200 |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | `M3R` | `M3Ref` / `M3_REF` | `M3_Ref` | `M3_11` (`11`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 2 | `M3V2` | `M3CycleV2` / `M3_CYCLE_V2` | `M3_CycleV2` | `M3_11` (`11`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 3 | `M3V3` | `M3TargetV3` / `M3_TARGET_V3` | `M3_TargetV3` | `M3_11` (`11`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 4 | `M3T1` | `M3Target01` / `M3_TARGET_01` | `M3_Target01` | `M3_11` (`11`) | `TargetMtmAll +0.10%/+0.07%` (`0%` Vault, `100% OpW`) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 5 | `M5R` | `M5HeavyRef` / `M5_HEAVY_REF` | `M5_Heavy_Ref` | `M5_HEAVY_17` (`17`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 6 | `M5V2` | `M5HeavyCycleV2` / `M5_HEAVY_CYCLE_V2` | `M5_Heavy_CycleV2` | `M5_HEAVY_17` (`17`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 7 | `M5V3` | `M5HeavyTargetV3` / `M5_HEAVY_TARGET_V3` | `M5_Heavy_TargetV3` | `M5_HEAVY_17` (`17`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 8 | `M5T1` | `M5HeavyTarget01` / `M5_HEAVY_TARGET_01` | `M5_Heavy_Target01` | `M5_HEAVY_17` (`17`) | `TargetMtmAll +0.10%/+0.07%` (`0%` Vault, `100% OpW`) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 9 | `M4R` | `M4Ref` / `M4_REF` | `M4_Ref` | `UNIVERSE_18` (`18`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 10 | `M4F3` | `M4FortressV3` / `M4_FORTRESS_V3` | `M4_FortressV3` | `UNIVERSE_18` (`18`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `L0`, `L1`; sin `L2A/L2B`, `EXP_05` | `ON` |
| 11 | `M4V3` | `M4TargetV3` / `M4_TARGET_V3` | `M4_TargetV3` | `UNIVERSE_18` (`18`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `L2A/L2B` | `ON` |
| 12 | `M4V4` | `M4TargetV4` / `M4_TARGET_V4` | `M4_TargetV4` | `UNIVERSE_18` (`18`) | `TargetMtmAll +3.0%/+1.0%` (`300/100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `L2A/L2B` | `ON` |
| 13 | `M4T1` | `M4Target01` / `M4_TARGET_01` | `M4_Target01` | `UNIVERSE_18` (`18`) | `TargetMtmAll +0.10%/+0.07%` (`0%` Vault, `100% OpW`) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 14 | `M4M` | `M4Manual` / `M4_MANUAL` | `M4_Manual` | `UNIVERSE_18` (`18`) | Manual `1-a-1` (`30m` cd) + Fondo `1/5` + `ManualCycleFlush` | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`; sin `CycleV2`/`Target`/`L2` | `ON` |

- **25 Causal Differentials (`100` tuples)**: Adds `m3_t01_minus_m3_ref`, `m3_t01_minus_m3_v3`, `m5_heavy_t01_minus_m5_heavy_ref`, `m5_heavy_t01_minus_m5_heavy_v3`, `m4_t01_minus_m4_ref`, `m4_t01_minus_m4_v3` alongside the `19` prior pairs (`src/application/ablation_metrics_diffs.rs`).

---

## 3. Core Engine & Observatory Contracts

### 3.1 `Target01` Base-Ref Ultra-Short Cycle (`sweep_to_vault = false`)

- Defined in `src/domain/arms/target01_ref_variants.rs` via `target01_bps_for_tier(tier)` (`Some(10)` for `Tier100`/`Tier200`, `Some(7)` for `Tier1000`/`Tier2000`) and wired into `TargetCycleController::with_sweep_to_vault(false)` (`src/application/ablation_target_cycle.rs`).
- **Taker-Fee Post-Close Gate**: Computes `E_realizable = W_op + sum(position_mtm_e8)` with exact integer `VIP-0` ceil taker fees; refuses to fire if gross MTM exceeds `target_e8` while `E_realizable < target_e8`.
- **100% Compounding & Zero Loops**: On crossing `E_realizable >= target_e8`, closes all open positions (`ExitReason::CycleTargetFlush`, `exit_queue_wait_ms = 0`), cancels pending FIFO entries, sets `vault_swept = 0` (`liq_debt_paid = 0`, `VaultLocked == $0.00` always), increments `cycles_completed`, advances `cycle_start_w_op_e8 = max(W_0, W_op_post)`, and maintains `drift_e8 == 0`. Handles `0`-open-position crossing after `TakeProfitSv` cleanly with `0` taker fills.

### 3.2 `M4Manual` Fondo 1/5 & Hard Lock UI + Rust

1. **Isolation**: Active exclusively for `ArmId::M4Manual`; the other `13` arms keep `manual_reserve_e8 == 0` and `manual_win_mod5 == 0`. Zero automatic closes ever occur even when a red position is fully covered.
2. **Causal 1-of-5 Accumulation (`apply_manual_reserve_win`)**: Each closed trade in `M4Manual` with `net_pnl_e8 > 0` increments `manual_win_count`. Whenever `manual_win_count % 5 == 0`, `dep = net_pnl_e8.min(wallet_e8.max(0))` moves atomically from `wallet_e8` -> `manual_reserve_e8` with `update_max_drift()`.
3. **Hard Lock & Reimbursement (`ablation_manual_cmd.rs`, `check_close_covered`)**:
   - Computes `(exit_px_e8, net_close_taker_e8) = position_mtm_e8(&pos, &books)` and `check_close_covered(net_close_taker_e8, manual_reserve_e8)`.
   - **Insufficient Reserve (`Err(shortfall)`)**: Aborts immediately without closing the position, mutating wallets/reserve, or arming cooldown; deletes cmd file and logs `manual_command_rejected` with `reason = "insufficient_manual_reserve"`, `required_reserve_e8`, and `available_reserve_e8`.
   - **Covered (`Ok(loss_e8)`, including green/breakeven where `loss_e8 == 0`)**: Executes `ExitReason::ManualPositionClose` (Taker), arms `30`-min per-`(symbol, side)` cooldown, calls `reimburse_manual_close_loss(loss_e8)` (`manual_reserve_e8 -> wallet_e8`, keeping `OpWallet` intact on covered red closes), flushes `latest_state.json` + `live_matrix.json`, and logs `manual_command_ack` with `reserve_reimbursed_e8` and `manual_reserve_after_e8`.
   - **Independence of `ManualCycleFlush`**: Never blocked by `manual_reserve_e8` and preserves `manual_reserve_e8` intact.
4. **Live JSON & UI Surfaces**:
   - `latest_state.json` & `live_matrix.json`: Flatten reserve fields (`manual_reserve_e8`, `manual_reserve_usd`, `manual_win_mod5`) directly on `ArmMetricsSnapshot` & `LiveMatrixPortfolio` (avoiding `#[serde(flatten)]` + `i128` deserialization errors), plus `close_cost_taker_e8`, `reserve_covered`, `reserve_shortfall_e8` (`loss.saturating_sub(avail).max(0)`) on `M4Manual` `open_positions`.
   - Web Observatory (`ui_matrix.py`, `ui_common_js.py`, `ui_app_js.py`, `ui_arm_tooltips.py`, `ui_styles.py`): Sticky `/matrix` header for `14` rows, `14/14` Rust-aligned tooltips, F1/5 badge + disabled `Cerrar (Falta $X.XX)` vs enabled `<span class="badge b-cov">CUBIERTO F1/5</span> Cerrar` with F1/5 breakdown in `confirm()`.

---

## 4. Layout Sizes (`#[repr(C)]`), 4 Leyes D & Verification Summary

- **Key `size_of` Invariants**:
  - `ManualReserveState` (`#[repr(C)]`): **`64` B** (`const _: () = assert!(size_of::<ManualReserveState>() == 64)`)
  - `Bg01Slot` (`#[repr(C)]`): **`128` B** (`const _: () = assert!(size_of::<Bg01Slot>() == 128)`)
  - `Bg01ArmTray`: **`<= 20,480` B** (`128` slots) | `[Bg01ArmTray; 14]`: **`<= 286,720` B** (`ablation_bg01_tracker.rs` + `v43_g` test)
- **Line Caps & Scope (`4 Leyes D`)**:
  - `TOTAL_SRC_RS = 85` | `MAX_SRC_LINES = 343 <= 350` (`src/application/ablation_manual_cmd.rs`) | `FILES_OVER_350 = 0` (`ablation_manual_state.rs` untouched at `342` L).
  - `WEB_PY_FILES = 26` in `scripts/web_observatory/*.py` (`MAX_WEB_PY_LINES = 445 <= 450` in `test_v4_web_observatory.py`, `WEB_OVER_450 = 0`; `test_v4_target01_and_reserve.py = 213 <= 300` L).
  - Zero edits to `Cargo.toml`, `Cargo.lock`, `scripts/live_feeder_bybit.py`, `data_local/`, or `scripts/research/`.
- **Systemd Alignment (`deploy/v4/`)**:
  - `vortex-alfa4-168h.service`: `MemoryHigh=768M`, `MemoryMax=1024M`, updated `14` arms / `56` portfolios / `14` vaults across `deploy/v4/*` (`LOCAL-ONLY / ZERO-DEPLOY`).
- **Gate Checklist**:
  - **Gate 1 (Rust)**: `cargo fmt --all -- --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --all-targets` (`24` suites / `152` tests), `cargo build --release --bin vortex-alfa`.
  - **Gate 2 (Python & E2E/Chaos)**: `vortex_alfa4_telegram.py --self-test` (`13` Tier200 alerts, `0` Ref/Target01 leaks), `scripts/tools` (`56/56`), `scripts/web_observatory` (`10/10`, `tracemalloc <= 2.928 MiB`), `certify_v4_e2e.py --offline-only` (`Cert A + Cert C Chaos 1..4 PASS`).
  - **Gate 3 (Hygiene & Scope)**: `FORBIDDEN_SRC_HITS=0`, `CARGO/FEEDER/DATA_LOCAL/RESEARCH_DIFF_BYTES=0`, `BOM=0`, `CRLF=0`, `PYCACHE=0`.

---

## 5. Operator Deployment Checklist (`sniper-tokio-4`)

1. Run `bash deploy/v4/install_v4_tokio.sh --dry-run --repo-dir . --skip-build` -> `bash deploy/v4/install_v4_tokio.sh`.
2. Confirm `systemctl show -p MemoryHigh,MemoryMax vortex-alfa4-168h.service` reports `MemoryHigh=805306368` (`768M`) and `MemoryMax=1073741824` (`1024M`).
3. Start single-shot engine without `systemctl enable` on `168h`: `sudo systemctl start vortex-alfa4-168h.service`, then `sudo systemctl start vortex-alfa4-web.service vortex-alfa4-tg.service`.
4. Verify `/api/matrix` serves `14x4 = 56` rows (`m_cum=342`, `t_crit=4.1793`, `F1/5` fields on `M4Manual`), Telegram sends only the `8` active arms, and `M3Target01`/`M5HeavyTarget01`/`M4Target01` stay silent on Telegram.
