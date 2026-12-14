# VORTEX-ALFA-4.2 — Phase 1C Symmetric V1/V2 + Hyper1200 Rust Implementation Report

> **Mode**: `LOCAL ONLY` / `ZERO-DEPLOY` / `4 Leyes D` / Strict 7-File `src/` Whitelist
> **Target Binary & Lib**: `vortex-alfa` / `vortex_alfa` (`Cargo.toml` unchanged: 3 dependencies, 0 dev-dependencies)
> **Scope Compliance**: Zero network calls, zero SSH/scp/curl, zero production host touch (`sniper-tokio-4` / `sniper-tokio` untouched), zero legacy tokens.

---

## 1. Executive Summary

Phase 1C V4.2 promotes the certified Level 0 Anti-Stub Hyper1200 cap (`12.00 bps` of operational capital `W_op`, scaled to `HYPER1200_CAP_WOP_SCALED = 120_000` on `1e8` denominator `HYPER_WOP_CAP_DENOM = 100_000_000`) symmetrically onto all 6 Cycle-Flush arms (`M1CycleV1`, `M1CycleV2`, `M3CycleV1`, `M3CycleV2`, `M4CycleV1`, `M4CycleV2`), while leaving all 3 Reference controls (`M1Ref`, `M3Ref`, `M4Ref`) untouched (`None`) and preserving `KEEP_30M` (`BABY_IMMUNITY_MAX_AGE_NS == 30m`), all Level 0 pruning guards, and exact `PruneAntiStub -> G_c` (`cycle_op_gain_e8`) accounting with `drift_e8 == 0` and `liq_debt_e8 == 0`.

---

## 2. File & Line-Count Inventory (10 Files Touched)

| # | File | Role | Lines Before | Lines After | Limit / Status |
|---|---|---|---:|---:|---|
| 1 | `src/domain/arms/mod.rs` | `ArmPolicy::stub_hyper_cap_wop_scaled(&self) -> Option<i128>` default `None` + exhaustive `policy_for` | 253 | 257 | `<= 350` PASS |
| 2 | `src/domain/arms/m2_steroids_core.rs` | `pub const HYPER1200_CAP_WOP_SCALED: i128 = 120_000;` | 266 | 268 | `<= 350` PASS |
| 3 | `src/domain/arms/m1_cycle_variants.rs` | Symmetric `Some(HYPER1200_CAP_WOP_SCALED)` on `M1CycleV1`, `M1CycleV2` | 101 | 104 | `<= 350` PASS |
| 4 | `src/domain/arms/m3_cycle_variants.rs` | Symmetric `Some(HYPER1200_CAP_WOP_SCALED)` on `M3CycleV1`, `M3CycleV2` | 101 | 104 | `<= 350` PASS |
| 5 | `src/domain/arms/m4_cycle_variants.rs` | Symmetric `Some(HYPER1200_CAP_WOP_SCALED)` on `M4CycleV1`, `M4CycleV2` | 101 | 104 | `<= 350` PASS |
| 6 | `src/application/ablation_pruning_state.rs` | `HYPER_WOP_CAP_DENOM = 100_000_000` + `compute_max_stub_cost_e8` (`i128` E8) | 218 | 238 | `<= 350` PASS |
| 7 | `src/application/ablation_pruning.rs` | Re-export + call `compute_max_stub_cost_e8` in `evaluate_surgical_pruning` | 336 | 341 | `<= 350` PASS (`MAX_V42_1C = 341`) |
| 8 | `tests/hyper1200_v1v2_parity.rs` | 5 adversarial unit & E2E parity tests (9 arms, 4 tiers, edge cases, E2E guards, non-regression) | — (new) | 947 | UTF-8 no-BOM, LF-only |
| 9 | `DOCS/PHASE_V42_1C_V1V2_HYPER1200_REPORT.md` | Forensic Phase 1C report | — (new) | 177 | UTF-8 no-BOM, LF-only |
| 10 | `DOCS/INDEX.md` | `+1` row appended at end of Document Registry table | 206 | 207 | UTF-8 no-BOM, LF-only |

---

## 3. Exact Mathematical Specification (`i128` E8) & Traceability Map

### 3.1 Governing Equation

For operational capital $W_{\text{op},e8}$ (`ledger.w_op_e8()`), cold/running mean winning trade $\overline{W}_{e8}$ (`avg_win`), and optional arm-level Hyper1200 cap multiplier $c_{\text{scaled}} \in \{\text{None}, \text{Some}(120\_000)\}$ over denominator $D = 10^8$ (`HYPER_WOP_CAP_DENOM`), exact truncating integer division toward zero (`/`) in `i128` E8 yields:

$$\text{base\_cap}_{e8} = \left\lfloor \frac{15 \cdot \max(0, \overline{W}_{e8})}{100} \right\rfloor$$

$$\text{hyper\_cap}_{e8} = \begin{cases} \left\lfloor \dfrac{\max(0, W_{\text{op},e8}) \cdot c_{\text{scaled}}}{100\,000\,000} \right\rfloor, & \text{if } c_{\text{scaled}} = \text{Some}(s) \land s > 0 \\ 0, & \text{otherwise} \end{cases}$$

$$\text{max\_stub\_cost}_{e8} = \begin{cases} \max(\text{base\_cap}_{e8}, \text{hyper\_cap}_{e8}), & \text{if } c_{\text{scaled}} = \text{Some}(s) \land s > 0 \\ \text{base\_cap}_{e8}, & \text{otherwise} \end{cases}$$

Dimensional check: $12.00\text{ bps} = \frac{12}{10\,000} = 0.0012 = \frac{120\,000}{100\,000\,000}$. For $W_{\text{op}} = \$100.00 = 10^{10}\text{ E8}$, $\text{hyper\_cap}_{e8} = \lfloor 10^{10} \cdot 120\,000 / 10^8 \rfloor = 12\,000\,000\text{ E8} = \$0.12$. All multiplications use `saturating_mul` in `i128` with zero floating-point conversion and zero heap allocation.

### 3.2 Traceability Map (`file:line`)

| Symbol / Invariant | Location (`file:line`) | Verification |
|---|---|---|
| `HYPER1200_CAP_WOP_SCALED: i128 = 120_000` | `src/domain/arms/m2_steroids_core.rs:18-19` | `120_000 / 100_000_000 = 12.00 bps` |
| `ArmPolicy::stub_hyper_cap_wop_scaled` default `None` | `src/domain/arms/mod.rs:203-205` | Inherited `None` by `M1Ref`, `M3Ref`, `M4Ref` |
| Exhaustive `policy_for(arm: ArmId)` (no wildcard) | `src/domain/arms/mod.rs:245-256` | Dispatches all 9 `ArmId` variants |
| `M1CycleV1`, `M1CycleV2 -> Some(HYPER1200_CAP_WOP_SCALED)` | `src/domain/arms/m1_cycle_variants.rs:1,80-82` | Symmetric V1/V2 on `HIVOL_12` |
| `M3CycleV1`, `M3CycleV2 -> Some(HYPER1200_CAP_WOP_SCALED)` | `src/domain/arms/m3_cycle_variants.rs:1,80-82` | Symmetric V1/V2 on `STANDARD_12` |
| `M4CycleV1`, `M4CycleV2 -> Some(HYPER1200_CAP_WOP_SCALED)` | `src/domain/arms/m4_cycle_variants.rs:1,80-82` | Symmetric V1/V2 on `UNIVERSE_18` |
| `HYPER_WOP_CAP_DENOM: i128 = 100_000_000` | `src/application/ablation_pruning_state.rs:24` | Exact `1e8` denominator |
| `compute_max_stub_cost_e8` (`i128` E8) | `src/application/ablation_pruning_state.rs:225-238` | `#[inline]`, `#[must_use]`, zero heap allocs |
| `evaluate_surgical_pruning` Level 0 `max_stub_cost` | `src/application/ablation_pruning.rs:11-16,172-176` | Uses `ctx.ledger.w_op_e8()` & `ctx.policy.stub_hyper_cap_wop_scaled()` |
| Level 0 guards (`closed_qty_e8 == 0`, `fr < 0.15`, `age > 30m`, `cost <= max_stub_cost`, `maker_bbo_evict` -> 60s `taker_fallback_close`) | `src/application/ablation_pruning.rs:215-261` | Unchanged |
| `PortfolioLedger::w_op_e8(&self) -> i128` (read-only ref) | `src/application/ablation_ledger.rs:99-105` | Verified read-only (zero edits) |
| `BABY_IMMUNITY_MAX_AGE_NS == 30 * NS_PER_MIN` (`KEEP_30M`) | `src/domain/cycle_flush_types.rs:12` | Verified read-only (zero edits) |
| `PruneAntiStub -> on_operational_delta` (`G_c`, never `D_liq`) | `src/application/ablation_cycle_flush.rs:272-290` | Verified read-only (zero edits) |

---

## 4. Analytical & E2E Numerical Vectors (`tests/hyper1200_v1v2_parity.rs`)

| Vector Group | Inputs / Setup | Expected / Verified Output | Test Function |
|---|---|---|---|
| **9-Arm Matrix** | `M1Ref`, `M3Ref`, `M4Ref` vs `M1/M3/M4 x CycleV1/V2` | 3 Ref `-> None`; 6 Cycle `-> Some(120_000)` via `policy_for` & `ACTIVE_ARMS` | `arm_policy_matrix_9_arms_hyper1200_parity` |
| **Tier100** | $W_{\text{op}} = \$100$ (`10_000_000_000`), `Some(120_000)` vs `None` | Hyper `= 12_000_000` (`$0.12`) vs Base `= 1_200_000` (`$0.012` at `avg_win = $0.08`) | `dimensional_e8_exactness_four_tiers` |
| **Tier200** | $W_{\text{op}} = \$200$ (`20_000_000_000`), `Some(120_000)` vs `None` | Hyper `= 24_000_000` (`$0.24`) vs Base `= 2_400_000` (`$0.024`) | `dimensional_e8_exactness_four_tiers` |
| **Tier1000** | $W_{\text{op}} = \$1000$ (`100_000_000_000`), `Some(120_000)` vs `None` | Hyper `= 120_000_000` (`$1.20`) vs Base `= 12_000_000` (`$0.12`) | `dimensional_e8_exactness_four_tiers` |
| **Tier2000** | $W_{\text{op}} = \$2000$ (`200_000_000_000`), `Some(120_000)` vs `None` | Hyper `= 240_000_000` (`$2.40`) vs Base `= 24_000_000` (`$0.24`) | `dimensional_e8_exactness_four_tiers` |
| **Edge: $W_{\text{op}} < W_0$** | $W_{\text{op}} = \$80$, `avg_win = 0`, `Some(120_000)` | `9_600_000` (`$0.096`) | `compute_max_stub_cost_e8_edge_cases_and_no_overflow` |
| **Edge: $W_{\text{op}} \le 0$** | $W_{\text{op}} = 0$ and $-10\text{ USD}$; `avg_win = 0` or `$0.08` | `0` (`avg_win = 0`); `1_200_000` (`avg_win = $0.08`) | `compute_max_stub_cost_e8_edge_cases_and_no_overflow` |
| **Edge: $\overline{W} \le 0$** | `avg_win = 0` / `-50_000_000`, $W_{\text{op}} = \$100$ | `12_000_000` (`Some(120_000)`) vs `0` (`None`) | `compute_max_stub_cost_e8_edge_cases_and_no_overflow` |
| **Edge: `base_cap > hyper_cap`** | `avg_win = 100_000_000` (`$1.00`), $W_{\text{op}} = \$100$, `Some(120_000)` | `15_000_000` (`base_cap` dominates `12_000_000`) | `compute_max_stub_cost_e8_edge_cases_and_no_overflow` |
| **Edge: `Some(0)` / `Some(-10)`** | `avg_win = 8_000_000`, $W_{\text{op}} = \$100$ | `1_200_000` (`base_cap` fallback) | `compute_max_stub_cost_e8_edge_cases_and_no_overflow` |
| **Edge: `i128` Extremes** | `i128::MAX` / `i128::MIN` (`saturating_mul` + trunc `/`) | `i128::MAX / 100`, `0`, `i128::MAX / 100_000_000`, zero overflow/panic | `compute_max_stub_cost_e8_edge_cases_and_no_overflow` |
| **E2E 4a (`<= $0.12` Stub)** | `Tier100` (`eff_clip = $32.8125`), `FR = 0.1219 < 0.15`, `closed_qty == 0`, `age = 30m+1ns`, `cost = $0.1101 <= $0.12` | 6/6 Cycle arms emit `maker_bbo_evict` + `taker_fallback_close` -> `PruneAntiStub`; 3/3 Ref hold (`0` AntiStub events -> `EndOfStreamMtm`) | `e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards` |
| **E2E 4b (`$0.13` Stub)** | Same stub with `cost > $0.12` (`-$0.13` gross, `-$0.132` MTM) | `0/9` arms evict (`0` AntiStub events, all 9 `EndOfStreamMtm`) | `e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards` |
| **E2E 4c (`FR == 0.15`)** | `qty = 0.75 @ $6.5625` (`fill_ratio == 0.15` exact), `cost <= $0.12` | `0/9` arms evict (`0` AntiStub events) | `e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards` |
| **E2E 4d (`closed_qty > 0`)** | `0.02` closed via partial TP (`exit_px_e8 > last_exit_px_e8`), `0.02` open, `FR = 0.1219 < 0.15`, `cost = $0.11` | `0/9` arms evict (`0` AntiStub events) | `e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards` |
| **E2E 4e (`age == 30m`)** | `age_ns == STUB_MIN_AGE_NS` exact (`1_800_000_000_000`) | `0/9` arms evict (`0` AntiStub events) | `e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards` |
| **Non-Regression** | `BABY_IMMUNITY_MAX_AGE_NS`, `STUB_MIN_AGE_NS`, E2E `PruneAntiStub` accounting | Both `== 1_800_000_000_000` (`30m`); 6/6 Cycle `liq_debt_e8 == 0`, `cycle_op_gain_e8 == sum(net_e8) < 0`, `drift_e8 == 0` | `non_regression_baby_immunity_stub_age_and_prune_antistub_to_gc` |

> **Calibration note on Tier100 E2E (`4a`–`4e`)**: In `paper-live-ablation` (`--tiers 100`), `PortfolioLedger::effective_clip_e8()` evaluates to `3_281_250_000` (`$32.8125`). With cold `wins == 0`, `avg_win = $0.02625` (`base_cap = $0.0039375`), while `hyper_cap = $0.12` (`12_000_000`). Both `base_cap = $0.0039375` (cold E2E) and `base_cap = $0.012` (`avg_win = $0.08`, verified directly in `dimensional_e8_exactness_four_tiers` and `compute_max_stub_cost_e8_edge_cases_and_no_overflow`) are strictly below `$0.11 <= $0.12`.

---

## 5. 4 Leyes D, Legacy-Token & Encoding Audit

| Law / Check | Requirement | Observed Status |
|---|---|---|
| **Ley 1 (SSOT / Zero-Alloc)** | 0 heap allocs in hot path; exact `i128` E8 truncating `/` | PASS (`compute_max_stub_cost_e8` pure `i128`, `#[inline]`) |
| **Ley 2 (Zero Disguise in `src/`)** | 0 `.unwrap()`, `.expect(`, `panic!(`, `todo!(`, `unimplemented!(`, `unsafe` in `src/` | PASS (0 hits across all 7 edited `src/` files) |
| **Ley 3 (Zero Deviation / Deluge)** | `Cargo.toml` & `Cargo.lock` untouched (3 deps, 0 dev-deps); all `src/**/*.rs <= 350` L | PASS (`ablation_pruning.rs` = 341 L; `git diff Cargo.toml Cargo.lock` empty) |
| **Ley 4 (Conservation)** | `drift_e8 == 0`, `liq_debt_e8 == 0`, exact `CycleFlush` + HWM | PASS (`0` drift across all Rust tests & Chaos 1–4) |
| **Legacy Tokens** | 0 hits of purged V3/V4.0 tokens in new/modified code | PASS (`0` hits in all 7 modified `src/` files + `tests/hyper1200_v1v2_parity.rs`; 2 pre-existing untouched hits in `ablation_post_close.rs:221` & `universes.rs:30`) |
| **Encoding** | UTF-8 without BOM (`bom=False`) and LF-only (`cr=0`) across all 10 files | PASS (verified post-final-edit in Gate 4) |

---

## 6. Blocking Gates 1–6 Evidence (Verbatim)

### Gate 1 & Gate 2 (`cargo fmt --check` & `cargo clippy --all-targets -- -D warnings`)
```text
GATE1_EXIT=0
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.16s
GATE2_EXIT=0
```

### Gate 3 (`cargo test --all-targets` — 89/89 passing across 15 suites, incl. 5/5 `tests/hyper1200_v1v2_parity.rs`)
```text
     Running tests\hyper1200_v1v2_parity.rs (target\debug\deps\hyper1200_v1v2_parity-78f6c4d3a9711717.exe)

running 5 tests
test compute_max_stub_cost_e8_edge_cases_and_no_overflow ... ok
test arm_policy_matrix_9_arms_hyper1200_parity ... ok
test dimensional_e8_exactness_four_tiers ... ok
test non_regression_baby_immunity_stub_age_and_prune_antistub_to_gc ... ok
test e2e_evaluate_surgical_pruning_hyper1200_vs_ref_guards ... ok

test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.59s
...
GATE3_EXIT=0
```

### Gate 4 (4 Leyes D, Legacy Tokens & Encoding across all 10 files)
```text
=== MODIFIED_SRC_LINES ===
src/domain/arms/mod.rs: 257
src/domain/arms/m2_steroids_core.rs: 268
src/domain/arms/m1_cycle_variants.rs: 104
src/domain/arms/m3_cycle_variants.rs: 104
src/domain/arms/m4_cycle_variants.rs: 104
src/application/ablation_pruning_state.rs: 238
src/application/ablation_pruning.rs: 341
MAX_SRC_LINES=348 (src/domain/stats.rs) <= 350: True
CARGO_DEPS=3 ['thiserror', 'serde', 'serde_json'] DEV_DEPS=0 GIT_DIFF_CARGO_LEN=0
FORBID_MOD7_HITS=0 []
LEGACY_SRC_HITS=2 ['src/application/ablation_post_close.rs:221:Tier500', 'src/domain/arms/universes.rs:30:Micro64']
=== ENCODING_ALL_10 ===
src/domain/arms/mod.rs: bom=False cr=0 lines=257
src/domain/arms/m2_steroids_core.rs: bom=False cr=0 lines=268
src/domain/arms/m1_cycle_variants.rs: bom=False cr=0 lines=104
src/domain/arms/m3_cycle_variants.rs: bom=False cr=0 lines=104
src/domain/arms/m4_cycle_variants.rs: bom=False cr=0 lines=104
src/application/ablation_pruning_state.rs: bom=False cr=0 lines=238
src/application/ablation_pruning.rs: bom=False cr=0 lines=341
tests/hyper1200_v1v2_parity.rs: bom=False cr=0 lines=947
DOCS/PHASE_V42_1C_V1V2_HYPER1200_REPORT.md: bom=False cr=0
DOCS/INDEX.md: bom=False cr=0 lines=207
```

### Gate 5 (`certify_v4_e2e.py --offline-only` + `run_cert_c()` against rebuilt release binary)
- Default invocation without `--offline-only` invokes live Bybit/Binance WS (`run_cert_b()`), prohibited under Candado 2 (`Cero red`).
- `--offline-only` passed `run_cert_a()` checks through line 458 and halted at line 459 on pre-existing `scripts/research/__pycache__` (untouched per Candado 1 / Section 1). Offline `run_cert_c()` passed 4/4 Chaos checks (`drift_e8=0`, `36` portfolios):
```text
AssertionError: __pycache__ directories found: ['scripts/research/__pycache__']
OFFLINE_CERT_EXIT=1
[CERT C PASS] {"chaos_1": {"rc": 0, "malformed_lines": 4, "portfolios": 36, "drift_e8": 0, "echo_zero": 0, "decoy_btc_trades": 0}, "chaos_2": {"rc": 0, "eof_closes_total": 72, "arms_with_eof_mtm": 9, "open_positions_after": 0, "drift_e8": 0}, "chaos_3": {"rc": 0, "http_requests": 178, "tg_polls": 3, "errors": 0, "final_status": "FINAL_SUMMARY", "portfolios": 36, "drift_e8": 0}, "chaos_4": {"bash_syntax_ok": 3, "installer_dry_run_rc": 0, "git_archive_entries": 154, "forbidden_archive_entries": 0}}
CERT_C_EXIT=0
```

### Gate 6 (`git status --short` & `git diff --stat`)
- Pre-existing dirty workspace items from prior V4.2 offline research (`DOCS/INDEX.md` +5 prior rows, 6 `DOCS/*_REPORT.md`, 6 `scripts/research/*.py`) were left untouched; Phase 1C touched only the 7 whitelisted `src/` files, `tests/hyper1200_v1v2_parity.rs`, `DOCS/PHASE_V42_1C_V1V2_HYPER1200_REPORT.md`, and `+1` row in `DOCS/INDEX.md`.

---

## 7. Handoff to Phase 2 Lab 2

- **Production untouched**: `sniper-tokio-4` / `sniper-tokio` were not accessed or restarted; deployment scripts under `deploy/` were not modified.
- **Controls frozen**: `M1Ref`, `M3Ref`, and `M4Ref` inherit default `stub_hyper_cap_wop_scaled() == None` with zero diffs in Ref modules.
- **Invariants intact**: `KEEP_30M` (`BABY_IMMUNITY_MAX_AGE_NS == 30m`), Level 0 guard conditions (`closed_qty_e8 == 0`, `fr < 0.15`, `age_ns > 30m`, `cost_e8 <= max_stub_cost`), and `PruneAntiStub -> G_c` (`cycle_op_gain_e8`, never `liq_debt_e8`) remain verified across all 15 Rust test suites (`89/89` tests) and offline Chaos 1–4 (`run_cert_c()`).
- **Pre-existing workspace note**: `scripts/research/__pycache__` existed prior to Phase 1C inside a Candado-1 read-restricted path and was left untouched; `certify_v4_e2e.py --offline-only` passes `run_cert_a()` checks through line 458 before stopping on line 459 (`__pycache__`), while `run_cert_c()` passes 4/4 offline chaos scenarios against the rebuilt release binary (`target/release/vortex-alfa.exe`).
