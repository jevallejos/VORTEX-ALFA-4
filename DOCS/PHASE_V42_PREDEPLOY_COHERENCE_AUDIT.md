# VORTEX-ALFA-4.2 — Pre-Deployment Coherence, SSOT & Hygiene Audit

- **Scope**: `VORTEX-ALFA-4.2` (`main`, base commit `b469053`, `LOCAL ONLY` / `ZERO-DEPLOY`)
- **Invariants**: 4 Leyes D, `DRIFT_E8 == 0`, `0` strategy/accounting formula edits, `0` network calls, `0` `git commit`/`push`, `0` production changes on `sniper-tokio-4`
- **Statistical Budget**: `M_CUM_REF = 329` (`t_crit_holm(329) = 4.1705`)

---

## 1. Cross-Layer SSOT 1:1 Verification Matrix (`Rust <-> Web <-> JS <-> Telegram <-> Deploy <-> Cert`)

### 1.1 Canonical 11 Arms (`M1 -> M3 -> M4`)

| # | Rust `ArmId` / Web / JS / TG | Rust `as_str()` | `vault_dir_name()` | Universe | Variant | `max_entry_sigma_60s_bps` | `uses_storm_shield_a24` | `TG --include-tp-arm` |
|---|---|---|---|---|---|---|---|---|
| 1 | `M1Ref` | `M1_REF` | `M1_Ref` | `HIVOL_12` | `Ref` (`OptA+`) | `None` | `false` | Silenced (Ref) |
| 2 | `M1CycleV1` | `M1_CYCLE_V1` | `M1_CycleV1` | `HIVOL_12` | `CycleFlushV1` | `Some(120.0)` | `false` | Included |
| 3 | `M1CycleV2` | `M1_CYCLE_V2` | `M1_CycleV2` | `HIVOL_12` | `CycleFlushV2` | `Some(120.0)` | `false` | Included |
| 4 | `M1FortressV3` | `M1_FORTRESS_V3` | `M1_FortressV3` | `HIVOL_12` | `V1 + A2.4` | `Some(120.0)` | `true` | Included |
| 5 | `M3Ref` | `M3_REF` | `M3_Ref` | `STANDARD_12` | `Ref` (`OptA+`) | `None` | `false` | Silenced (Ref) |
| 6 | `M3CycleV1` | `M3_CYCLE_V1` | `M3_CycleV1` | `STANDARD_12` | `CycleFlushV1` | `Some(120.0)` | `false` | Included |
| 7 | `M3CycleV2` | `M3_CYCLE_V2` | `M3_CycleV2` | `STANDARD_12` | `CycleFlushV2` | `Some(120.0)` | `false` | Included |
| 8 | `M4Ref` | `M4_REF` | `M4_Ref` | `UNIVERSE_18` | `Ref` (`OptA+`) | `None` | `false` | Silenced (Ref) |
| 9 | `M4CycleV1` | `M4_CYCLE_V1` | `M4_CycleV1` | `UNIVERSE_18` | `CycleFlushV1` | `Some(120.0)` | `false` | Included |
| 10 | `M4CycleV2` | `M4_CYCLE_V2` | `M4_CycleV2` | `UNIVERSE_18` | `CycleFlushV2` | `Some(120.0)` | `false` | Included |
| 11 | `M4FortressV3` | `M4_FORTRESS_V3` | `M4_FortressV3` | `UNIVERSE_18` | `V1 + A2.4` | `Some(120.0)` | `true` | Included |

### 1.2 Canonical 4 Tiers (`11 x 4 = 44` Portfolios)

- Uniform across `CapitalTier::ALL`, `cli_paper_live.rs` (`DEFAULT_TIERS_CSV = "100,200,1000,2000"`), `V4_TIERS`, `DEFAULT_TIERS`, `TIER_ORDER`, `deploy/v4/run_v4_168h.sh`: `Tier100`, `Tier200`, `Tier1000`, `Tier2000` (`0` emissions of purged `Micro64`, `Tier500`, `Control2000`, `Tier10000`).

### 1.3 Canonical 12 Causal Differentials (`M1 -> M3 -> M4`, 12/12 Parity)

| # | Rust `AblationSummary` Field | Web `CAUSAL_DIFF_PAIRS` / JS `DIFF_SPECS` | Telegram `CYCLE_DIFF_GROUPS` | Pair (`arm_a - arm_b`) |
|---|---|---|---|---|
| 1 | `m1_v1_minus_m1_ref` | `M1V1 - M1Ref` | `dM1`: `M1CycleV1-M1Ref` | `M1CycleV1 - M1Ref` |
| 2 | `m1_v2_minus_m1_ref` | `M1V2 - M1Ref` | `dM1`: `M1CycleV2-M1Ref` | `M1CycleV2 - M1Ref` |
| 3 | `m1_fortress_v3_minus_m1_ref` | `M1FortressV3 - M1Ref` | `dM1`: `M1FortressV3-M1Ref` | `M1FortressV3 - M1Ref` |
| 4 | `m1_fortress_v3_minus_m1_v1` | `M1FortressV3 - M1CycleV1` | `dM1`: `M1FortressV3-M1CycleV1` | `M1FortressV3 - M1CycleV1` |
| 5 | `m3_v1_minus_m3_ref` | `M3V1 - M3Ref` | `dM3`: `M3CycleV1-M3Ref` | `M3CycleV1 - M3Ref` |
| 6 | `m3_v2_minus_m3_ref` | `M3V2 - M3Ref` | `dM3`: `M3CycleV2-M3Ref` | `M3CycleV2 - M3Ref` |
| 7 | `m4_v1_minus_m4_ref` | `M4V1 - M4Ref` | `dM4`: `M4CycleV1-M4Ref` | `M4CycleV1 - M4Ref` |
| 8 | `m4_v2_minus_m4_ref` | `M4V2 - M4Ref` | `dM4`: `M4CycleV2-M4Ref` | `M4CycleV2 - M4Ref` |
| 9 | `m4_fortress_v3_minus_m4_ref` | `M4FortressV3 - M4Ref` | `dM4`: `M4FortressV3-M4Ref` | `M4FortressV3 - M4Ref` |
| 10 | `m4_fortress_v3_minus_m4_v1` | `M4FortressV3 - M4CycleV1` | `dM4`: `M4FortressV3-M4CycleV1` | `M4FortressV3 - M4CycleV1` |
| 11 | `m1_ref_minus_m3_ref` | `M1Ref - M3Ref` | `dRef`: `M1Ref-M3Ref` | `M1Ref - M3Ref` |
| 12 | `m4_ref_minus_m3_ref` | `M4Ref - M3Ref` | `dRef`: `M4Ref-M3Ref` | `M4Ref - M3Ref` |

### 1.4 Phase 3A & 2C JSON Telemetry Contract

- `market_1m.jsonl`: `pulse_seq`, `ts_ns`, `btc_u_bps`, `symbols[]` (`symbol`, `mid_e8`, `open_mid_e8`, `high_mid_e8`, `low_mid_e8`, `close_mid_e8`, `min_l1_depth_e8`, `spread_bps`, `spread_max_1m_bps`, `spread_bin_bps`, `sigma_60s_bps`, `ticks_1m`).
- `regime_1m.jsonl`: `pulse_seq`, `ts_ns`, `arm`, `btc_u_bps`, `tiers[]` (`tier`, `wallet_e8`, `equity_mtm_e8`, `upnl_e8`, `upnl_pct_cap`, `trades_closed`, `zombies_open`, `max_abs_drift_e8`, `sinking_fund_e8`, `vault_pending_e8`, `vault_locked_e8`, `compound_e8`, `effective_clip_e8`, `treasury_phase`, `vol_cap_vetoes`, `storm_shield_vetoes`, `cycle_flush`). Zero `symbols[]` field emitted in V4.2.
- `summary.json` / `summary_all.json`: `VaultArmSummary` exposes `vol_cap_vetoes` and `storm_shield_vetoes`, matching `VaultObservatoryStore` and `test_v4_integration.py`.
- `latest_state.json`, `open_snap_15m.jsonl`, `trades.jsonl`, `events.jsonl`: 1:1 deserialization across `vault_store.py`, `klines_cache.py`, `http_server.py`, and `vortex_alfa4_telegram.py`.

---

## 2. Findings Detected & Fixed (and Clean Categories)

### 2.1 Findings Corrected
1. **Rust JSON field parity (`vol_cap_vetoes`)**: Added `vol_cap_vetoes` (`#[serde(default)]`) to `VaultRegimeTier` (`src/application/ablation_vault_types.rs`) and `VaultArmSummary` (`src/application/ablation_vault_summary.rs`), plus symmetrical fallback in `scripts/web_observatory/vault_store.py`.
2. **Telegram 12/12 causal differential parity & self-test cleanup**: Added `dRef` (`M1Ref-M3Ref`, `M4Ref-M3Ref`) to `CYCLE_DIFF_GROUPS` in `scripts/vortex_alfa4_telegram.py`, removed duplicate test event appends in `run_self_test()`, and updated V4.1 docstrings to V4.2.
3. **Systemd Telegram `--include-tp-arm` policy**: Updated `deploy/v4/vortex-alfa4-tg.service` `ExecStart` to explicitly silence the 3 `Ref` arms and include the 8 Cycle/Fortress arms (`M1CycleV1,M1CycleV2,M1FortressV3,M3CycleV1,M3CycleV2,M4CycleV1,M4CycleV2,M4FortressV3`), enforced by unit tests in `test_v4_telegram.py` and `test_v4_integration.py`.
4. **Web Observatory UX parity (`:8794`)**: Added `Posiciones Abiertas (<span id="openCnt">0/10</span>)` (`MAX_TOTAL_SLOTS = 10`), `#verBanner` (`VORTEX-ALFA-4.2 | M_cum=329 | t_crit=4.1705`) across `/`, `/matrix`, `/legacy`, and updated 168h milestone tooltips/labels to reflect `V1 / V2 / V3 Fortress`. Also normalized legacy comment order in `scripts/vortex_paper_ablation_web.py` and docstrings/comments in `scripts/web_observatory/__init__.py` and `scripts/tools/certify_v4_e2e.py`.
5. **Local PowerShell launcher (`scripts/run_pilot_15m.ps1`)**: Updated header from `VORTEX-ALFA-4.1` / `9 isolated vaults` (`M3 -> M1 -> M4`) to `VORTEX-ALFA-4.2` / `11x4 = 44` (`M1 -> M3 -> M4`, `11 isolated vaults + market_1m.jsonl`).
6. **Cosmetic Rust test renames**: Renamed the 4 legacy `9_arms` / `36_portfolios` test names to `11_arms` / `44_portfolios` across `tests/hyper1200_v1v2_parity.rs`, `tests/v41_b_cycle_engine_tests.rs`, `tests/v42_chassis_forensic_tests.rs`, and `tests/v4_cycle_flush_tests.rs`.
7. **Phase 2C report Table 1 accuracy**: Corrected `max_entry_sigma_60s_bps` for `M3CycleV1` and `M3CycleV2` from `None` to `Some(120.0)` in `DOCS/PHASE_V42_2C_FORTRESS_V3_REPORT.md`.

### 2.2 Categories Confirmed Clean (`0` Hits)
- **Zero legacy V3 CycleFlex-Ratchet tokens** (`ARMED`, `DISARMED`, `entry_freeze`, `ExecutingMaker`, `THETA_V3_UNIT_PER_BPS`, `r_min_pct`, `CycleFlushV3`, `M1CycleV3`, `M4CycleV3`).
- **Zero discarded UnitPrune / Payback Lock tokens** (`UnitPrune`, `unit_prune`, `PaybackLock`, `payback_lock`, `Payback Lock`, `prune_debt`, `hol_skipped`).
- **Zero purged tier emissions** (`Micro64`, `Tier500`, `Control2000`, `Tier10000`).
- **Zero broken DOM refs or external CDNs** across `/`, `/matrix`, `/legacy` (`node --check` `rc=0`, `0` `hmBody` references).
- **Zero `Cargo.toml` / `Cargo.lock` modifications**, `MAX_SRC_LINES <= 350`, `0` `__pycache__`, `100%` UTF-8 no-BOM + LF-only, clean `git archive HEAD`.

---

## 3. Verification Gates (Gates 1–6)

- **Gate 1 (`cargo fmt --all -- --check` + `cargo clippy --all-targets -- -D warnings`)**: PASS (`GATE1_EXIT=0`, 0 warnings)
- **Gate 2 (`cargo test --all-targets`)**: PASS (`GATE2_EXIT=0`, `102/102` PASS across 17 integration test suites)
- **Gate 3 (`cargo build --release`)**: PASS (`GATE3_EXIT=0`)
- **Gate 4 (`unittest` Python Observatory + Telegram + Integration)**: PASS (`GATE4_EXIT=0`, `23` tests OK, `[RAM_BOUNDS] cur_mib=4.768 MiB peak_mib=5.235 MiB` < `25 MiB`)
- **Gate 5 (`certify_v4_e2e.py --offline-only`)**: PASS (`GATE5_EXIT=0`, `[CERT A PASS]`: `v3_hits=0`, `v40_hits=0`, `hardcode_9x4_hits=0`, `max_rs_lines=349`, `cargo_deps=3`, `forbidden_src_tokens=0`, `pycache_dirs=0`; `[CERT C PASS]` 4/4 Chaos: `44p`, `M_cum=329`, `drift_e8=0`, `git_archive_entries=182`, `forbidden_archive_entries=0`)
- **Gate 6 (SSOT 1:1, `node --check`, token scan, 4 Leyes D, UTF-8/LF, `git archive HEAD`)**: PASS (`GATE6_EXIT=0`, SSOT `11 arms / 4 tiers / 12 diffs`, `node --check rc=0` on `/`, `/matrix`, `/legacy`, `0` forbidden tokens across 79 operational files, `MAX_SRC_LINES=349`, `GIT_DIFF_CARGO_LEN=0`, `TOUCHED_UTF8_LF=22`, `PYCACHE_COUNT=0`, `out_of_scope=0`)

**Verdict**: **GO_DEPLOY_SNIPER_TOKIO_4** (`LOCAL ONLY` / `ZERO-DEPLOY`)
