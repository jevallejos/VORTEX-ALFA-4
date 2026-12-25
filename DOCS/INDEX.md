# VORTEX-ALFA-4.3 — CycleV2, TargetV3/V4, Target01, Fortress V3 & M3/M5/M4 Manual Ablation Lab (`v2.0-clean-core`)

> **Status**: `VORTEX-ALFA-4.3` (`DIAGNOSTIC_ABLATION_ONLY`) | **Branch**: `main` (post-`4.3-H` + `4.3-CLEAN-1` + `4.3-CLEAN-2` + `4.3-I` + `4.3-J`) | **Remote**: `https://github.com/jevallejos/VORTEX-ALFA-4.git` | **Crate Dependencies**: `3` (`thiserror`, `serde`, `serde_json`, `0` dev-deps) | **Architecture**: Pure Hexagonal Clean DDD (`93` Rust files / `18,296` lines, `src/` `<= 350` lines/file, `MAX_SRC_LINES = 335`, `0` `unsafe`/`unwrap`/`expect`/`panic!`/`todo!`/`unimplemented!`, `0` `let _ =` in `src/`, `100%` UTF-8 no-BOM + LF-only) | **Matrix**: `16` arms (`M3 -> M5 -> M4`, `M3Manual #5`, `M5Manual #10`, `M4Manual #16`) × `4` tiers (`Tier100/200/1000/2000`) = `64` portfolios (`16` isolated vaults + unified `market_1m.jsonl`, `24` symbols [`BTCUSDT` + `23` operable], `29` causal differentials = `116` tuples, `1 Hz` RAM `live_matrix.json` w/ `open_positions` + `10` `cycle_*` per-cycle counters, `/matrix` per-cycle reset on `13` cycle arms + Hover Zoom + 6-col open panel, `MODE-DRAIN`, continuous `--max-secs 0` + `Uptime Xd Yh Zm`) | **Test Baseline**: `168/168` Rust (`28` integration suites `37,920` L + `2` unit binaries = `30` test binaries) + `56/56` `scripts/tools` + `24/24` `scripts/web_observatory` + `certify_v4_e2e.py --offline-only` (`CERT A` + `CERT C`) + `13` TG `Tier200` alerts (`8` active + `8` silenced) | **Multiple Testing**: `M_CUM_REF = 344` (`t_crit = 4.1806`) | `M_cum_research = 421` (`t_crit alpha=0.01 = 4.2263`)

---

## 1. Active Document Registry (`DOCS/` — 31 Files)

| Document | Purpose | Scope |
|---|---|---|
| [`INDEX.md`](./INDEX.md) | `VORTEX-ALFA-4.3` SSOT entrypoint: `16 × 4 = 64` matrix contract, 4 Leyes D, hexagonal module map (`93` `.rs`, `28` Rust suites, `40` web `.py`, `10` tools, `73` research `.py`, `6` deploy units), statistical judges, CLI quickstart, and clean artifact registry | `main` entrypoint |
| [`AUDIT_V421_REPO_CONSISTENCY_AND_CLEANUP_REPORT.md`](./AUDIT_V421_REPO_CONSISTENCY_AND_CLEANUP_REPORT.md) | Pre-V4.3 repository consistency, external archive manifest (`5,091.4608 MiB` freed, `hash_failures: 0`), `9` Part A dead-code/banner remediations, `14` Part B preserved/V4.3 backlog items, and 4 Leyes D verification certificate | `VORTEX-ALFA-4.2.1` (`main`, Consistency Audit) |
| [`PHASE_V421_FORENSIC_VAULT_REPORT.md`](./PHASE_V421_FORENSIC_VAULT_REPORT.md) | Forensic Anti-Liquidation Vault & Sync Observatory certificate (`5` zero-alloc V4.2.1 sensors: enriched `market_1m.jsonl`, Bybit `indexPrice` carryover, `DrawdownLadder`, `FlightRecorder` `1 Hz × 60 s`, `ShieldVetoDedup` `Tier100`-only + `OpW 14px` / `Vault`, `tracemalloc peak = 5.238 MiB < 25 MiB`) | `VORTEX-ALFA-4.2.1` (`main`, Forensic Vault) |
| [`LAB_V43_ANTILIQ_V2_72H_PREREG_REPORT.md`](./LAB_V43_ANTILIQ_V2_72H_PREREG_REPORT.md) | Offline Lab V4.3 Anti-Liq V2 `72.0 h` Dev (`p = 1..4334`) & Blind 168h Pre-Registration Act (`oos_split_pulse = 4320`, `K_prereg_v2 = 2`: `CPE_L1_COLLAPSE` & `CPE_COMBO_L1_FLOW`, `M_cum_research = 391 -> 393`, `t_crit alpha=0.01 = 4.2108`, `CANONICAL_SHA256` `3b02a061...`) | `VORTEX-ALFA-4.2.1` -> `V4.3` Blind Gate Pre-Reg |
| [`AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md`](./AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md) | Offline `K = 0` zero-peeking `89.35 h` (`p = 1..5361`) `IsolatedLiquidation` forensic autopsy (`14` `n_eff` events, `144` liqs, `exact_e8_conservation_pass=True`, Doc 17 Pilar 2 sensor coverage mapping `BV-01, BV-03, BV-04, BV-05, BV-06` + `FR-DEDUP-300S` gap audit, `k_budget_spent = 0`) | `VORTEX-ALFA-4.2.1` (`89h` Autopsy, `K = 0`) |
| [`AUDIT_V421_96H_MASTER_REPORT.md`](./AUDIT_V421_96H_MASTER_REPORT.md) | Offline `K = 0` zero-peeking `96.13 h` (`p = 1..5768`) forensic master audit (`max_abs_drift_e8 = 0`, `15` `n_eff` / `150` liqs, `87` 89h Shorts resolved, `M3` `0` liqs, `6` `CycleFlush`, `Large8 Ref 8/8` scale inversion held, `k_budget_spent = 0`) | `VORTEX-ALFA-4.2.1` (`96h` Master Audit, `K = 0`) |
| [`v13_hivol_universe_ex_ante.json`](./v13_hivol_universe_ex_ante.json) | Frozen live ex-ante 5-gate `HIVOL_12` universe selection snapshot (`2026-12-09T23:50:25Z`, Bybit V5 Linear + Binance USDT-M, verified 1:1 by `tests/v13_prompt2_m1_hivol_tests.rs`) | Protected Ex-Ante Universe Fixture |
| [`v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json) | Frozen live ex-ante 5-gate Bybit-liquidity `EXTRA_6` snapshot (`2026-12-10T00:50:03Z`, `vol24h_byb` desc, overlap, and `24`-symbol `union_all_universes` map, verified 1:1 by `tests/v13_prompt3_m4_18coins_tests.rs`) | Protected Ex-Ante Universe Fixture |
| [`LAB_V43_ISO_DEEP_98H_REPORT.md`](./LAB_V43_ISO_DEEP_98H_REPORT.md) | Offline Track B V4.3 Anti-`IsolatedLiquidation` exhaustive lab (`98.17 h` `p = 1..5890` + `96->98 h` Block 0 + `V4.1 42 h`, `K_track_b = 8`, `M_cum_research = 391 -> 399`, `t_crit alpha=0.01 = 4.2142`, `M3_FAST_DROP_500_15M` `PASS_PREREG_TRACK_B_5890`, `max_abs_drift_e8 = 0`, `zero_peeking = True`) | `VORTEX-ALFA-4.3` Track B (`98h + V4.1 42h`) |
| [`AUDIT_V421_118H_ISO_PATTERNS_REPORT.md`](./AUDIT_V421_118H_ISO_PATTERNS_REPORT.md) | Offline `K = 0` dual zero-peeking `118.70 h` (`p = 1..7123`) forensic audit & `IsolatedLiquidation` pattern mining (`max_abs_drift_e8 = 0`, `183` liqs / `20` `n_eff`, `F3 vs V1` divergence, `10` `CycleFlush`, `6` unsupervised physical patterns, Manski bounds, `1 Hz` `368` blackboxes, `k_budget_spent = 0`) | `VORTEX-ALFA-4.2.1` (`118.6h` Audit & Patterns, `K = 0`) |
| [`LAB_FUT01_MTM_SURGICAL_CUT_REPORT.md`](./LAB_FUT01_MTM_SURGICAL_CUT_REPORT.md) | Offline LAB-FUT-01 surgical `E_total_MTM` ceiling cut (`+1.0%/+1.5%/+2.0%/+3.0%` x `POL_B1_RED_60M`/`POL_B2_RED_30M`, `V5 62.4h` + `V4.2.1 134.2h` + `V4.1 41.9h`, `K_fut01 = 8`, `M_cum_research = 399 -> 407`, `t_crit alpha=0.01 = 4.2187`, `8/8` `FALSADO_SCAR_LOCK`, `max_abs_drift_e8 = 0`) | `VORTEX-ALFA-4.3` / `V5-S02` (`K = 8`) |
| [`LAB_EXP05_BASE_AND_M2_L5CLEAN13_REPORT.md`](./LAB_EXP05_BASE_AND_M2_L5CLEAN13_REPORT.md) | Offline `EXP_05_DIR_DRIFT` base + `M2` (`L5_CLEAN_13` / `DYN_CLEAN_14`) audit across `V4.2.1 134.17h`, `V5 62.45h` (`H43-09`), and `V4.1 41.92h` (`K = 6`, `M_cum_research = 407 -> 413`, `t_crit alpha=0.01 = 4.2220`, parity `0/2154`, `max_abs_drift_e8 = 0`) | `VORTEX-ALFA-4.3` / `V5-S02` (`K = 6`) |
| [`PHASE_V43_A_CHASSIS_TELEMETRY_REPORT.md`](./PHASE_V43_A_CHASSIS_TELEMETRY_REPORT.md) | Fase 4.3-A hardened chassis & surgical telemetry certificate (`ENG-01/02/03`, `5` V5-parity sensors `BV-01/03/04/05/06`, `5` surgical sensors `BC-01/04`, `BG-01 [1T]`, `BG-02/03`; SCAR-LOCK `0` strategy diffs, `drift_e8 = 0`; 4 Leyes D `73` `src/**/*.rs`) | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-A) |
| [`PHASE_V43_B_OBSERVATORY_AND_CERT_REPORT.md`](./PHASE_V43_B_OBSERVATORY_AND_CERT_REPORT.md) | Fase 4.3-B Web Observatory `:8794` (`UI-01` full-history filters & 13-col global sort on Tab 4 & `/legacy`, `18` Python modules `<= 429 <= 450` L, `0` CDNs, `BV-01`/`BV-06`/`BG-01`/`BV-04` fast-skip `tracemalloc peak = 1.450 MiB < 25 MiB`, V4.1/V4.2.1 retrocompat) | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-B) |
| [`LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT.md`](./LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT.md) | Offline-capable `K = 0` ex-ante 8-gate (`G1..G8`) M4 heavy-coin universe audit (`2026-12-21T01:07:52Z`, frozen `v43_m4_heavy_universe_ex_ante.json`, `5` Bybit L5 rounds, `168h` GK vol, Jacobi `N_eff_eigen`, `n_new_pass = 0`, `NO_GO_EXCHANGE_BOTTLENECK`, `M_cum_research = 413` intact) | `VORTEX-ALFA-4.3` (`LAB_V43_M4_HEAVY_SCAN`, `K = 0`) |
| [`v43_m4_heavy_universe_ex_ante.json`](./v43_m4_heavy_universe_ex_ante.json) | Frozen ex-ante 8-gate M4 heavy-coin Bybit/Binance scan payload (`2026-12-21T01:07:52Z`, `128,032` B) backing `LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT.md` | Protected Ex-Ante Universe Fixture |
| [`LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md`](./LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md) | Offline Track A strict Blind OOS gate (`RUN_MODE=TRAIN_DEV_AND_STRICT_BLIND_OOS`, `p = 1..10079`, `blind_oos = 5759`, `oos_split_pulse = 4320`, `max_abs_drift_e8 = 0`, `K_track_a = 2` [`M_cum_research = 413 -> 415`, `t_crit alpha=0.01 = 4.2231`], `2/2` `FALSADO_SCAR_LOCK`, `CANONICAL_SHA256` `ba0396da...`) | `VORTEX-ALFA-4.3` Track A Blind OOS (`168h`, `K = 2`) |
| [`AUDIT_V421_168H_EOF_MASTER_REPORT.md`](./AUDIT_V421_168H_EOF_MASTER_REPORT.md) | Offline `168.00h` EOF forensic master audit (`max_abs_drift_e8 = 0`, `eos_open = 0`, `270` EOS, `M_cum_research = 413 -> 421` [`t_crit = 4.2263`], `CycleV2` beats `V1` `+$145.81`; Dictamen 4.3-C: `H43-09=PIVOT_V6_LAMBDA`, `Cycle=CycleV2/BASE_V2_35`, `Defense1B=NONE`, Matrix `M3_11 + M5_HEAVY<=17 + M4_Control`) | `VORTEX-ALFA-4.2.1` -> `V4.3` `168h` EOF Master Audit |
| [`LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT.md`](./LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT.md) | Live weekday `K = 0` ex-ante 8-gate (`G1..G8`) M5-Bybit-only heavy-coin universe audit (`2026-12-22T13:25:39Z`, `M5_HEAVY_FINAL = 12 <= 17`, `OBSERVE_ONLY = 5` [`LTCUSDT, OPUSDT, INJUSDT, HBARUSDT, APTUSDT`], `RUST_FEEDER_UNION_24 = 24 <= 24`, `M_cum_research = 421` intact) | `VORTEX-ALFA-4.3` (`LAB_V43_M5_HEAVY_WEEKDAY_SCAN`, `K = 0`) |
| [`v43_m5_heavy_universe_ex_ante.json`](./v43_m5_heavy_universe_ex_ante.json) | Frozen weekday ex-ante 8-gate M5 heavy-coin scan manifest (`2026-12-22T13:25:39Z`, `237,092` B) backing `M5_HEAVY_17` | Protected Ex-Ante Universe Fixture |
| [`PHASE_V43_C_MATRIX_M5_AND_BG_SENSORS_REPORT.md`](./PHASE_V43_C_MATRIX_M5_AND_BG_SENSORS_REPORT.md) | Fase 4.3-C matriz `6x4 = 24` (`M3->M5->M4`), purga de legado, unión `24` símbolos (`MAX_TRACKED_SYMS=24`), contratos `#[repr(C)]`/`de_i128` y ecuaciones `BG-01/04/05/06` (`M_CUM_REF=334`, `t_crit=4.1739`, `drift_e8=0`, Gates 1/2/3 PASS, Zero-Deploy) | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-C) |
| [`PHASE_V43_C1_PYTHON_SUITES_AND_RETROCOMPAT_REPORT.md`](./PHASE_V43_C1_PYTHON_SUITES_AND_RETROCOMPAT_REPORT.md) | Fase 4.3-C.1 alineación suites Python V4.3 (`M_cum=334`, `CycleV2`/`M4FortressV3`), `2` fixes productivos retrocompat `V4.1`/`V4.2.1` (`W1` `has_historical_symbol`, `W2` `discover_vault_arms`), clasificación `21` incidencias `V4.2.1` + auditoría Telegram, Zero-Deploy | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-C.1) |
| [`PHASE_V43_D_TARGET_V3_V4_AND_EXP05_REPORT.md`](./PHASE_V43_D_TARGET_V3_V4_AND_EXP05_REPORT.md) | Fase 4.3-D `TargetMtmAll` (`CycleTargetFlush` ALL `100` bps V3 & `300/100` bps V4, Carve-Out + `NET_50_50`, anti-bucle, 0-open-TP) + `EXP_05_DIR_DRIFT` (`360m`, `+-600/+-300` bps drain-only, dedup 1m `Tier100`), `BG-01 [1T]`, `M_CUM_REF=338` (`t_crit=4.1766`), Zero-Deploy | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-D) |
| [`PHASE_V43_E_MANUAL_ARM_AND_TG_TIER200_REPORT.md`](./PHASE_V43_E_MANUAL_ARM_AND_TG_TIER200_REPORT.md) | Fase 4.3-E brazo manual `M4Manual` (`UNIVERSE_18`, `A2.4` + `EXP_05`, sin `CycleV2`/`Target`/`L2`), cola atómica `--manual-cmd-dir` (`ManualPositionClose` 1-a-1 Taker + cooldown `30m` + `ManualCycleFlush`, `[u64; 256]` dedup, candado duro `HTTP 400`/`503`), Telegram `Tier200` (`$200->$300`, `8` activos), `M_CUM_REF=339`, Zero-Deploy | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-E) |
| [`PHASE_V43_F_LIVE_MATRIX_1HZ_AND_TOOLTIPS_REPORT.md`](./PHASE_V43_F_LIVE_MATRIX_1HZ_AND_TOOLTIPS_REPORT.md) | Fase 4.3-F publicador RAM 1 Hz `live_matrix.json` (`--live-matrix-path`, `--live-matrix-secs=1`, `<path>.tmp -> rename`, `0` disk-vault I/O), `GET /api/matrix` (`LiveMatrixReader`, `vault_fallback`, `gzip`), `/matrix` anti-flicker (`MX.sig`/`MX.cells`) + tooltips por brazo, `deploy/v4/` `/dev/shm/vortex_alfa4` | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-F) |
| [`PHASE_V43_G_TARGET01_AND_MANUAL_RESERVE_REPORT.md`](./PHASE_V43_G_TARGET01_AND_MANUAL_RESERVE_REPORT.md) | Fase 4.3-G matriz `14x4=56` (`M3->M5->M4`, `M4Manual #14`, `24` símbolos), `3` brazos base Ref `Target01` (`+0.10%` T100/200, `+0.07%` T1000/2000 neto post-taker, `L2A=ON`, TG silenciado) + Fondo `1/5` asistido (`ManualReserveState` `64` B `#[repr(C)]`, candado `Cerrar` / reembolso `1:1` / `CUBIERTO F1/5`), `M_CUM_REF=342` (`t_crit=4.1793`), `25` diffs=`100` tuplas, `MemoryHigh=768M` | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-G) |
| [`PHASE_V43_H_CYCLES_VAULT50_STEPPER_DRAIN_UPTIME_REPORT.md`](./PHASE_V43_H_CYCLES_VAULT50_STEPPER_DRAIN_UPTIME_REPORT.md) | Fase 4.3-H `7` entregables (`56/56`): `cycles_completed` + `cycle_totals`, `Target01` `50%` Vault `NET_50_50` (`11/11` brazos con ciclos), `M4Manual` `SetManualTarget` Stepper `▲/▼` (`0..=590` bp preservando `F1/5`), visuales permanentes `F1/5` (4 decimales + `/legacy`), `ui_table_sort.py` universal, `--max-secs 0` + `Uptime Xd Yh Zm`, `SetGlobalDrain` `MODE-DRAIN` global | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-H) |
| [`PHASE_V43_CLEAN1_RUST_AUDIT_REPORT.md`](./PHASE_V43_CLEAN1_RUST_AUDIT_REPORT.md) | Ola 1 Rust Clean-1 (`4.3-CLEAN-1`, Zero Behavior Change): descompresión `<= 325` L (`91` `src/**/*.rs`, `MAX_SRC_LINES=325`, `OVER_350=0`), `0` `let _ =` en `src/` (`26->0`), reuso O(1) hot-path (`on_book_into`/`fills_buf`, `LiveMatrixWriter`, `scan_reds`, `&ctx.ledger.positions`), lints endurecidos en `lib.rs`/`main.rs`, `v43_clean1_rust_hygiene_and_o1_tests.rs` + `11` renombres (`158/158` Rust PASS) | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-CLEAN-1) |
| [`PHASE_V43_CLEAN2_PYTHON_DEPLOY_AUDIT_REPORT.md`](./PHASE_V43_CLEAN2_PYTHON_DEPLOY_AUDIT_REPORT.md) | Ola 2 Python & Deploy Clean-2 (`4.3-CLEAN-2`, Zero Behavior Change): `scripts/web_observatory/*.py` `29->37` (`MAX_WEB_PY_LINES=384<=400`, `390<=400` incl. entrypoint), estado TG O(1) (`4096/512/256/64/2048` + dirty-write skip), Feeder WS/pinger/POSIX cleanup, streaming O(k) top-K heaps en `vault_trades_query.py`, SSOT `ui_common_meta.py`, `0` bare/silent `except`/`getattr(..., 'literal')`/unused imports/CDNs, `deploy/v4/` hardening + `MALLOC_ARENA_MAX=2`, `test_v4_clean2_o1_hygiene.py`, `0 B` diff en rutas protegidas, Readiness `4.3-I` (`16x4=64`) | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-CLEAN-2) |
| [`PHASE_V43_I_16X4_M3_M5_MANUAL_AND_MATRIX_UI_REPORT.md`](./PHASE_V43_I_16X4_M3_M5_MANUAL_AND_MATRIX_UI_REPORT.md) | Fase 4.3-I matriz `16x4 = 64` (`M3Manual #5` + `M5Manual #10` Opcion A + `M4Manual #16` intacto, `12` portafolios manuales aislados `[[ManualReserveState; 4]; 3] == 768 B`, hard-lock `13` autonomos), `open_positions` `1 Hz` RAM (`ablation_live_matrix_pos.rs` + `live_matrix_reader.py` fallback), `/matrix` Hover Zoom (`scale(1.38)`, 9-zone) + panel inferior `"Posiciones Abiertas (N/10)"` (`ui_matrix_open_panel.py`, Dell U2722DE `1440x2560`), `M_CUM_REF = 344` (`t_crit = 4.1806`), `29` diffs = `116` tuplas, TG `8/8`, `MemoryHigh=832M`, `164/164` Rust + `20/20` Web + `56/56` Tools PASS | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-I) |
| [`PHASE_V43_J_CYCLE_RESET_COUNTERS_REPORT.md`](./PHASE_V43_J_CYCLE_RESET_COUNTERS_REPORT.md) | Fase 4.3-J reset forense de contadores de ciclo (`CycleBaselineCounters` `64 B` `#[repr(C)]` en `ablation_cycle_counters.rs`, `10` campos aditivos `#[serde(default)]` `cycle_*` en `latest_state.json` y `live_matrix.json`, auditoria y fixes en `4` motores: `CycleV2` `cycle_start_w_op_e8` no-cero, `TargetV3/V4/01`, `ManualCycleFlush` + `F1/5` preservado, Stepper bidireccional `0..=590` bps; propagacion `is not None` + retrocompat V4.1/V4.2.1; `/matrix` por ciclo en `13` brazos con hover `Total corrida` y `3` Ref/`/`/`/legacy` acumulados; `168/168` Rust + `24/24` Web + `56/56` Tools + `CERT A/C` PASS, Zero-Deploy) | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-J) |
| [`LAB_V44_R1_WIN_CEILINGS_17H_FORENSIC_REPORT.md`](./LAB_V44_R1_WIN_CEILINGS_17H_FORENSIC_REPORT.md) | Laboratorio forense Stage-1 `17.05h` Linea R1 sobre techos de `TakeProfitSv` (`V4.3-J` `BG-01..06` + `BV-01/03/05`, `1476` BG-01 `100%` join -> `238` fisicos deduplicados [`6.202x`], `drift_e8=0`, `truncated_tail=0`, Matriz A/B `E0/E1/E2` `7/7` negativos [`run_10_20` `-3.26 bps` `t=-3.89`, `tp_p8` `-3.79 bps` `t=-5.52`], `0/6` reglas condicionales pasan prereg/placebo `1000x`/Holm, `L5` Tier2000 `26.55% >20% L5`, dictamen frio `FALSADO_CONFIRMA_F07`, `CANONICAL_SHA256` `c64f012a...`, laboratorio congelado para examen ciego `>= 168h`) | `VORTEX-ALFA-4.4` (`Linea R1`, Stage-1 `17h`) |
| [`AUDIT_V431_VAULT_TELEMETRY_GAPS_PROPOSAL.md`](./AUDIT_V431_VAULT_TELEMETRY_GAPS_PROPOSAL.md) | Auditoria forense read-only `V4.3.1` sobre codigo `src/`/`scripts/` y baul vivo `V4.3-J` (`17.05h`, `125.91 MiB` -> `1,237.90 MiB/168h`): `10` bugs silenciosos (`TID-MISMATCH` `0/23` blackboxes / `93.6%` colision `open_snap_15m`, `exit_qwait=-`, `actual_red_cost_e8=0` `87/87`, `CycleFlushV2` `cycle_start_w_op_e8`, `BG-01` MID vs BBO, `dual_clock_gap_ns=0` `54%`, `queue_abort` sesgo `91%` T100, `BC-01` sobreconteo), propuesta `TIER-1` (`7` metricas `BG-01B`, `PA-01/02`, `BZ-01/02`, `RC-01`, `BV-07-OI`: `+44.75 KiB` RAM, `+28.04 MiB/168h <= 30 MiB`, `0` WS nuevos, `<= 344/350 L`), `TIER-2` (`BV-08 ETHUSDT` `26` archivos, `BG-01-120S`, `BZ-03`, `BG-06B`), y matriz anti-bloat/4 Leyes D | `VORTEX-ALFA-4.3.1` (`K = 0`, Audit & Proposal) |
| [`PHASE_V431_TELEMETRY_TIER1_AND_P0_REPORT.md`](./PHASE_V431_TELEMETRY_TIER1_AND_P0_REPORT.md) | Fase `V4.3.1` + Adenda `4.3.1b` telemetria quirurgica `TIER-1`, `10` bugfixes P0 (`BUG-01..10`: `open_trade_id` 1:1, `exit_queue_wait_ms`, `FlushCloseAccum`/`close_flush_leg`, pre-flush `w_base`, `tp_placed_ts_ns.get_or_insert`, `queue_abort` `Tier100`, `BC-01`, `FlightRecorder` BBO/liq, `prev_run10_20 == 0`), `7` sensores (`BG-01B`, `PA-01` [`179 L`, `64 B`, `23/23`], `PA-02`, `BZ-01/02` [`72 B`], `RC-01`, `BV-07-OI` [`256 B`, `i128`, `0` WS nuevos]) y cierre de puntos ciegos `4.3.1b` (`BV-03B` [`EntryMicroSnap=56 B`], `TID-02` [`trade_id` en `prune_action`/`funding_settlement`], `LS-01` [`engine_version="v4.3.1"` + `OpenPositionView` `+5` campos], `RC-02` [`CycleExtremaState=64 B` `1 Hz` + pre-cierre en `3` motores]); `0` TIER-2, `K = 0`, `drift_e8 = 0`; `94` `.rs` `MAX_SRC=341<=350`, `41` Web `MAX=392<=400`; `178/178` Rust + `57/57` Tools + `29/29` Web + `CERT A/C` PASS, Zero-Deploy | `VORTEX-ALFA-4.3.1` / `4.3.1b` (`main`, TIER-1, P0 & Blindspots) |
| [`LAB_V44_R2_SMALL_CYCLES_19H_FORENSIC_REPORT.md`](./LAB_V44_R2_SMALL_CYCLES_19H_FORENSIC_REPORT.md) | Laboratorio forense Stage-1 `19.35h` Linea R2 sobre ciclos chicos (`2..300 bps`) y certificacion viva `V4.3.1+4.3.1b` (`17/17 PASS`, `drift_e8=0`, `truncated_tail=0`, `1,490.88 MiB/168h`), anatomia `241` ciclos `RC-01+RC-02` (`2 bp` fee cliff `75.7%` NP / `151.4%` VL, `F1/5 $73.33` = `3.71x` VL, `|min|/gain` med `2.38x`, `M4TargetV3/V4 T2000` `3.78 bp` short), autopsia `12` liqs `M4` (`n_eff=1` `STRKUSDT Short` `-$650.84`) y deconfounding 2 olas (`Ex-STRK-All` `M4F3 +$40.78` > `M4M +$3.55` / `M4T1 +$0.49`), contrafactual `Ex-STRK` (`-$136.43`, `79.9%` Red->TP, `0.0%` liq), estres `L5` `E0/E1/E2` (`M4M T2000` `+$19.57->-$2.44`, min viable `5 bp`), inferencia `0/8` pasan `t_crit=4.1806` (`max|t_NW|=1.58`), `CANONICAL_SHA256` `39af7201...`, gate `PROHIBIDO PROMOVER < 168h` | `VORTEX-ALFA-4.4` (`Linea R2`, Stage-1 `19h`) |

> **External Historical Archive**: Superseded docs (`41` files, `1,565,156` B), historical research scripts (`45` items / `88` files, `4,495,498` B), `scripts/run_pilot_15m.ps1` (`3,146` B), and historical/intermediate `data_local/` snapshots (`36` items / `1,049` files, `5,332,719,774` B) reside outside the repo at `D:\Desarrollo\VORTEX-ALFA-4-ARCHIVE\20261218_pre_v43_cleanup\` (verified by `ARCHIVE_MANIFEST_SHA256.json`: `398,898` B, `created_utc: 2026-12-18T20:04:12Z`, `hash_failures: 0`).
>
> **Active Frozen `data_local/` (`8` dirs, `383` files, `4,773.39 MiB` / `5,005.26 MB`)**: `audit_v41_eof_final/` (`39` files, `159.38 MiB`), `audit_v421_72h/` (`47` files, `448.40 MiB`), `audit_v421_89h/` (`47` files, `559.93 MiB`), `audit_v421_96h/` (`47` files, `584.85 MiB`), `audit_v421_98h/` (`47` files, `602.08 MiB`), `audit_v421_118h/` (`47` files, `699.16 MiB`), `audit_v421_134h/` (`48` files, `776.37 MiB`), `audit_v421_168h_eof/` (`61` files, `943.22 MiB`).

---

## 2. Canonical `VORTEX-LAMBDA` Contract (`VORTEX-ALFA-4.3`)

- **16-Arm × 4-Tier Matrix (`64` Portfolios, `M3 -> M5 -> M4`, `24` Symbols)**:
  - **`M3` (`5` arms, `M3_11`, `11` pairs)**: `M3Ref` (`M3R`), `M3CycleV2` (`M3V2`), `M3TargetV3` (`M3V3`), `M3Target01` (`M3T1`), `M3Manual` (`M3M`, `#5`).
  - **`M5` (`5` arms, `M5_HEAVY_17`, `17` pairs = `M3_11` + `AAVE, LTC, INJ, HBAR, APT, OP`)**: `M5HeavyRef` (`M5R`), `M5HeavyCycleV2` (`M5V2`), `M5HeavyTargetV3` (`M5V3`), `M5HeavyTarget01` (`M5T1`), `M5Manual` (`M5M`, `#10`, literal `M5Manual`, not `M5HeavyManual`).
  - **`M4` (`6` arms, `UNIVERSE_18`, `18` pairs = `M3_11` + `PENDLE, EDEN, ENA, STRK, 1000PEPE, AAVE, ALGO`)**: `M4Ref` (`M4R`), `M4FortressV3` (`M4F3`), `M4TargetV3` (`M4V3`), `M4TargetV4` (`M4V4`), `M4Target01` (`M4T1`), `M4Manual` (`M4M`, `#16`).
  - **Oracle & Union (`24` Symbols)**: `ORACLE_SYMBOL = BTCUSDT` (never operable) + `23` operable symbols (`all_v43_tradeable_union()`).
  - **Tiers (`4`)**: `Tier100`, `Tier200`, `Tier1000`, `Tier2000`.
  - **Causal Differentials (`29` × `4` = `116` tuples)**: `M3V2-M3Ref`, `M3V3-M3V2`, `M3V3-M3Ref`, `M3T1-M3Ref`, `M3T1-M3V3`, `M3Manual-M3Ref`, `M3Manual-M3V2`, `M5V2-M5Ref`, `M5V3-M5V2`, `M5V3-M5Ref`, `M5T1-M5Ref`, `M5T1-M5V3`, `M5Manual-M5Ref`, `M5Manual-M5V2`, `M5V2-M3V2`, `M5V3-M3V3`, `M5Ref-M3Ref`, `M4FortressV3-M4Ref`, `M4V3-M4FortressV3`, `M4V3-M4Ref`, `M4V4-M4FortressV3`, `M4V4-M4V3`, `M4V4-M4Ref`, `M4T1-M4Ref`, `M4T1-M4V3`, `M4Ref-M3Ref`, `M4FortressV3-M3V2`, `M4Manual-M4Ref`, `M4Manual-M4FortressV3`.
- **Multiple Testing Budgets**:
  - **Live Engine**: `M_CUM_REF = 344` (`t_crit = 4.1806`) atop reserved `M_cum_base = 170` (`t_crit_170 = 4.0175`).
  - **Research Lab**: `M_cum_research = 421` (`t_crit alpha=0.01 = 4.2263`).
- **Active `VORTEX-ALFA-4.3` Strategy, Cycle & Operator Contracts**:
  - **CycleV2 (`M3CycleV2`, `M5HeavyCycleV2`, `M4FortressV3`)**: `T_init = 24.0 h` / `theta_max = 10% -> 35%` (`49h`) / `KEEP_30M` / `NET_50_50` / `Liq-Debt Carve-Out`.
  - **Fortress V3 (`M4FortressV3`)**: `CycleV2` + `Hyper1200` (`12.00 bps W_op`, `tau_0 = 30m`, `FR < 15%`) + `VolCap 120 bps` (`CYCLE_MAX_ENTRY_SIGMA_60S_BPS = 120.0`) + `StormShield A2.4` (`72.0 / 40.0 bps`, `n4 >= 120`).
  - **TargetMtmAll (`TargetV3`, `TargetV4`, `Target01`)**: `CycleTargetFlush` ALL `100` bps (`+1.0%` V3), `300/100` bps (`+3.0%/+1.0%` V4), and `10/7` bps (`+0.10%/+0.07%` `Target01` base Ref with `50%` Vault `NET_50_50`, `L0/L1/L2A=ON`, `L2B=0`, `OptA+=OFF`, Telegram silenced). All cycle-enabled arms share `NET_50_50`.
  - **`EXP_05_DIR_DRIFT`**: `360m` causal directional drift filter (`+-600 / +-300` bps drain-only, `1m Tier100` dedup on `M4TargetV3`, `M4TargetV4`, `M4Manual`).
  - **3 Manual Arms (`M3Manual #5`, `M5Manual #10`, `M4Manual #16`) & Operator Plane**: `M3Manual` & `M5Manual` use exact Option A (`VolCap 120`, `Hyper1200`, `L0/L1`; `A2.4=OFF`, `EXP_05=OFF`, `CycleV2=OFF`, `L2A/L2B=OFF`, `OptA+=OFF`), while `M4Manual` remains intact (`VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0/L1`; no `CycleV2`/`L2`). Atomic queue `--manual-cmd-dir` with strict hard-lock against all `13` autonomous arms (`HTTP 400`/`503` + `manual_command_rejected` `arm_not_manual` + `[u64; 256]` `ManualCmdDedupRing`), `3 × 4 = 12` isolated manual portfolios (`ManualReserveState == 64 B`, `[ManualReserveState; 4] == 256 B`, `[[ManualReserveState; 4]; 3] == 768 B` `#[repr(C)]`), `ManualPositionClose` (`1-a-1` Taker + `30m` cooldown + Fondo `1/5` `1:1` reimbursement), `ManualCycleFlush`, Stepper `▲/▼` `SetManualTarget` (`0 = OFF`, `1..=590` bps `NET_50_50` preserving `F1/5`), global `MODE-DRAIN` (`SetGlobalDrain` freezing entries & cancelling pending FIFO limits across `64/64`), `1 Hz` RAM `live_matrix.json` with `open_positions` (`ablation_live_matrix_pos.rs` + `vault_fallback` parity), `/matrix` Hover Zoom (`scale(1.38)`, 9-zone) + bottom 6-col panel `"Posiciones Abiertas (N/10)"` (`ui_matrix_open_panel.py`, Dell U2722DE `1440x2560`), continuous `--max-secs 0` + `Uptime Xd Yh Zm`, universal table sort (`ui_table_sort.py`), and Telegram `Tier200` (`$200->$300`, `8` active arms + `8` silenced [`M3Ref`, `M3Target01`, `M3Manual`, `M5HeavyRef`, `M5HeavyTarget01`, `M5Manual`, `M4Ref`, `M4Target01`], with full `F1/5` opt-in for `M3Manual`/`M5Manual`).
  - **Per-Cycle Reset Counters (`4.3-J`, `13` Cycle Arms + `3` Ref Untouched)**: `CycleBaselineCounters` (`64 B` `#[repr(C)]`, `ablation_cycle_counters.rs`) snapshots baselines across all `4` cycle engines (`CycleV2` w/ non-zero `cycle_start_w_op_e8`, `TargetV3/V4/Target01`, `ManualCycleFlush` preserving `F1/5`, and bidirectional `SetManualTarget` Stepper sync), emitting `10` additive `#[serde(default)]` `cycle_*` fields in both `latest_state.json` and `live_matrix.json` (`0` extra heap allocs). `/matrix` shows per-cycle `%`, `Neto`, `uPnL/Net`, `T`, `Liq`, `A2.4`, `DD` (with `Total corrida` hover) on the `13` cycle arms while keeping `Vault`/`VL+F1/5`, `OpW`, `e_total_mtm_usd`, `Cyc N`, `F1/5`, the `3` `Ref` arms, `/`, and `/legacy` cumulative.
- **Active Forensic Telemetry (`V4.2.1` + `V4.3`)**:
  - `BV-01` (`min_bid_l5_e8` & `min_ask_l5_e8` in `market_1m.jsonl`), `BV-03` (`EntryMicroSnap` `32` B / `ExitMicroSnap` `48` B in `trades.jsonl`), `BV-04` (`fast_dd_500bp` in `flight_blackbox_60s` `1 Hz × 60 s`), `BV-05` (`queue_wait_ms`, `partial_fills`, `l1_ratio_at_fill`), `BV-06` (`engine_rss_kib` & `feeder_rss_kib` every `15 min`), `BG-01 [1T]` (`128`-slot per-arm post-TP `60s` ring `Tier100`, `[Bg01ArmTray; 16] <= 327_680 B`), `BG-04`/`BG-05`/`BG-06` (`stop10_hit`), `BC-01/04`, `BG-02/03`, `DrawdownLadder`, `ShieldVetoDedup` (`Tier100`-only, `16/16`), and `--no-post-close-telemetry` prod flag.

---

## 3. The 4 Inviolable Laws (`Leyes D`)

1. **Law 1 — Zero Duplication / SSOT**: Canonical math/accounting SSOT modules (`stats.rs`, `stats_batch.rs`, `normal_dist.rs`, `types.rs`, `market_types.rs`, `error.rs`, `ledger.rs`, `fees.rs`) and Web SSOT modules (`scripts/web_observatory/__init__.py`, `ui_common_meta.py`, `vault_io.py`, `ui_arm_tooltips.py`) eliminate duplicated constants, badges, and parsers.
2. **Law 2 — Zero Deviation**: `Cargo.toml` maintains strictly `3` dependencies (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`), `0` dev-dependencies. Zero asset-specific hacks or hardcoded calendar constants (`252.0`/`365.0`) exist (explicit `days_per_year > 0.0`). Strict workspace isolation and zero legacy token contamination enforced by `certify_v4_e2e.py`.
3. **Law 3 — Zero Deluge**: Every `src/**/*.rs` file stays strictly `<= 350` lines after `cargo fmt --all` (`93` `.rs` files, `18,296` L, `MAX_SRC_LINES = 335 <= 350` at `src/application/ablation_cycle_flush.rs`, `OVER_350 = 0`; `volatility.rs` `137` L, `portfolio_metrics.rs` `247` L, `cli.rs` `135` L). Every `scripts/web_observatory/*.py` (`40` files, `10,080` L, `MAX_WEB_PY_LINES = 392 <= 400` at `ui_common_js.py`, `WEB_OVER_400 = 0`) and `scripts/vortex_paper_ablation_web.py` (`390` L) stays `<= 400` L (`<= 450` Cert A limit).
4. **Law 4 — Zero Disguise**: `#![forbid(unsafe_code)]`, `#![deny(unused_must_use, clippy::unwrap_used, clippy::expect_used, clippy::panic, clippy::todo, clippy::unimplemented, clippy::dbg_macro, clippy::redundant_clone, clippy::inefficient_to_string)]` in `src/lib.rs` & `src/main.rs`, `0` `let _ =` in `src/`, `0` `#[allow(dead_code)]`, `0` bare `except:` / `0` silent `pass` in Python prod/web, `0` `getattr(..., 'literal')` in Python prod/web, exact `i128 E8` accounting (`global_max_abs_drift_e8 == 0`), `30` Rust test binaries (`168/168` PASS), `0` `__pycache__`, and `100%` UTF-8 without BOM + pure LF (`\n`).

---

## 4. Clean Hexagonal Module Map

Dependencies point strictly inward (`Interfaces -> Application -> Domain <- Infrastructure`).

### 4.1 Rust Production Core (`src/` — `93` `.rs` files, `18,296` lines, `MAX_SRC_LINES = 335`)

```text
src/
├── lib.rs                                      #  17 L | Crate root: #![forbid(unsafe_code)], strict clippy/unused_must_use denies
├── main.rs                                     #  27 L | Thin binary entrypoint delegating to interfaces::cli::run_cli
├── domain/                                     # Pure domain math, invariants, and ports (zero I/O, zero infra deps; 15 files, 2,519 L)
│   ├── mod.rs, error.rs, ports.rs              #  16 + 45 + 18 L | Module exports, DomainError, MarketTapeReader/ReportSink traits
│   ├── types.rs, market_types.rs               # 222 + 123 L | PriceE8, QtyE8, NotionalE8, BookTop, Candle, TapeEvent*
│   ├── fees.rs, ledger.rs, treasury.rs         # 182 + 113 + 303 L | FeeSchedule (binding vs DiagZero), EquityLedgerE8, Option A+ treasury
│   ├── normal_dist.rs, stats.rs, stats_batch.rs# 217 + 223 + 134 L | Cody/Acklam, Welford/NW/Holm/DSR, evaluate_hypothesis_batch
│   ├── volatility.rs, portfolio_metrics.rs     # 137 + 247 L | Garman-Klass/CausalGkEwma, Ledoit-Wolf Sharpe diff & spectral Neff
│   ├── cycle_flush_types.rs, cycle_flush.rs    # 308 + 231 L | CycleFlushVariant (V2), CyclePhase (Locked24h/Watching), NET_50_50, cycle_start_w_op_e8
│   ├── arms/                                   # Isolated 16-arm policies behind ArmPolicy + SymbolMask(u64) (12 files, 1,979 L)
│   │   ├── mod.rs, universes.rs                # 305 + 89 L | SymbolMask(u64), ArmPolicy, ACTIVE_ARMS (16), ORACLE/M3_11/M5_HEAVY_17/U18
│   │   ├── common_layers.rs, m2_steroids_core.rs # 136 + 268 L | Shared Anti-LOSS SSOT, VolCap 120 bps & Hyper1200 12.00 bps W_op
│   │   ├── m3_sprt_bounded.rs, m3_cycle_variants.rs # 181 + 95 L | M3Ref (+SprtTracker) & M3CycleV2
│   │   ├── m5_heavy_variants.rs, m4_m2_steroids_18.rs # 118 + 84 L | M5HeavyRef / M5HeavyCycleV2 & M4Ref
│   │   ├── fortress_v3_variants.rs             #  99 L | M4FortressV3Policy (CycleV2 + Hyper1200 + A2.4 StormShield)
│   │   ├── target_cycle_variants.rs            # 178 L | M3TargetV3, M5HeavyTargetV3, M4TargetV3 (+1.0%), M4TargetV4 (+3.0%/+1.0%)
│   │   ├── target01_ref_variants.rs            # 151 L | M3Target01, M5HeavyTarget01, M4Target01 (+0.10%/+0.07% Ref + 50% Vault)
│   │   └── manual_variant.rs                   # 275 L | M3Manual (#5) & M5Manual (#10) Option A + M4Manual (#16: A2.4+EXP_05, no CycleV2/L2)
│   └── signals/                                # 7 files, 1,222 L
│       ├── mod.rs, ablation_enums.rs, ablation_exits.rs # 6 + 321 + 10 L | ArmId (16 arms M3->M5->M4), CapitalTier, ExitReason, VetoCounts
│       ├── ablation_types.rs, ablation_hawkes.rs # 263 + 51 L | 24-sym InstrumentSpecE8, LiveEvent, 10 cycle_* fields, CausalHawkesState
│       └── ablation_signals.rs, ablation_signals_bg05.rs # 288 + 283 L | SignalEngine (3F Gen 2, EWMA60 oracle) & L5 depth BG-05
├── application/                                # Orchestration, runners, vaults, sensors & O(1) rings (52 files, 12,037 L)
│   ├── mod.rs                                  #  51 L | Application submodules registry
│   ├── ablation_runner.rs, ablation_runner_step.rs, ablation_runner_sensors.rs # 305 + 269 + 114 L | AblationRunner (M_CUM_REF=344, fills_buf)
│   ├── ablation_policy.rs, ablation_policy_ops.rs, ablation_hooks.rs # 331 + 294 + 259 L | ArmRuntime dispatch, cycle reset hooks & escape step
│   ├── ablation_ledger.rs, ablation_ledger_ops.rs # 273 + 162 L | PortfolioLedger (i128 E8, Option A+/Cycle HWM, drift == 0)
│   ├── ablation_fifo.rs, ablation_fifo_types.rs # 286 + 124 L | FifoDualClockEngine (reusable L1/L5 buffers, conservative RTT queue)
│   ├── ablation_cycle_flush.rs, ablation_target_cycle.rs, ablation_cycle_counters.rs # 335 + 297 + 131 L | CycleFlushController, TargetCycleController & CycleBaselineCounters (64 B)
│   ├── ablation_pruning.rs, ablation_pruning_ops.rs, ablation_pruning_state.rs # 215 + 147 + 239 L | L0/L1/L2A/L2B pruning & cooldowns
│   ├── ablation_storm_shield.rs, ablation_shield_veto.rs, ablation_dir_drift.rs # 206 + 224 + 280 L | StormShield A2.4, ShieldVetoDedup (16/16), EXP_05 DirDrift
│   ├── ablation_manual_cmd.rs, ablation_manual_parse.rs, ablation_manual_state.rs, ablation_manual_vault.rs, ablation_manual_reserve.rs # 312 + 315 + 320 + 230 + 187 L | 3-Manual queue, [u64; 256] dedup, 30m cooldown & Fondo 1/5 (64/256/768 B)
│   ├── ablation_operator_ctrl.rs, ablation_live_matrix.rs, ablation_live_matrix_pos.rs # 292 + 236 + 175 L | SetManualTarget (0..=590 bp bidirectional sync), SetGlobalDrain, 1 Hz RAM matrix + open_positions + cycle_*
│   ├── ablation_vault.rs, ablation_vault_accums.rs, ablation_vault_events.rs, ablation_vault_events_ops.rs, ablation_vault_sensors.rs, ablation_vault_summary.rs, ablation_vault_types.rs # 323 + 152 + 182 + 156 + 306 + 259 + 296 L | 16 isolated vaults & summaries
│   ├── ablation_market_1m.rs, ablation_market_1m_types.rs, ablation_io.rs # 280 + 280 + 103 L | Root market_1m.jsonl + atomic tmp cleanup
│   ├── ablation_metrics.rs, ablation_metrics_diffs.rs, ablation_markout_queue.rs, ablation_post_close.rs # 256 + 188 + 171 + 280 L | 29 causal diffs (116 tuples), cycle_* views, +1s/+5s/+15s/+60s markouts
│   ├── ablation_forensics.rs, ablation_forensics_helpers.rs, ablation_telemetry.rs, ablation_telemetry_views.rs # 205 + 157 + 282 + 137 L | Trade forensics & views
│   └── ablation_trade_traj.rs, ablation_flight_recorder.rs, ablation_flight_types.rs, ablation_v43_sensors.rs, ablation_bg01_tracker.rs, ablation_bg01_eval.rs # 322 + 270 + 68 + 284 + 191 + 280 L | DrawdownLadder, 1 Hz x 60s blackbox, BV-03/04/05/06, BG-01 ([16] <= 327_680 B)/04/06
├── infrastructure/                             # 2 files, 83 L
│   ├── mod.rs                                  #   1 L | Infrastructure exports
│   └── live_ndjson_reader.rs                   #  82 L | Streaming O(1)-RAM buffered NDJSON reader
└── interfaces/                                 # 3 files, 412 L
    ├── mod.rs                                  #   2 L | Interface exports
    ├── cli.rs                                  # 135 L | Base CLI helpers + chassis-info + paper-live-ablation dispatch
    └── cli_paper_live.rs                       # 275 L | paper-live-ablation (--tiers, --vault-dir, --manual-cmd-dir, --live-matrix-path, --no-post-close-telemetry)
```

### 4.2 Rust Integration & Red-Team Suites (`tests/` — `28` files, `37,920` lines; `30` binaries, `168` tests)

| Suite | Lines | Scope |
|---|---:|---|
| `tests/adversarial_math_tests.rs` | `396` | Closed-form verification for Normal, Stats, Fees, GK/EWMA, EquityMetrics, LW, Neff |
| `tests/edge_cases_and_drift_tests.rs` | `394` | Non-finite guards, zero-variance bounds, `i128` 10k-trade zero-drift, `chassis-info` E2E |
| `tests/hyper1200_v1v2_parity.rs` | `992` | `CycleV2` + `Hyper1200` (`12.00 bps W_op`), `Ref` parity, `KEEP_30M`, `16`-arm matrix parity |
| `tests/paper_live_ablation_tests.rs` | `1,706` | Causal ablation falsification suite `T1–T12` (`16` arms, `M_cum_ref = 344`, `drift == 0`) |
| `tests/v13_1_redteam_edge_tests.rs` | `1,510` | Flash-Gap liquidation precedence, 4ms RTT race, Short->Long cooldown, hourly funding, Release deficit |
| `tests/v13_1_survival_hotfix_tests.rs` | `1,222` | 5-tier unconditional L2A, dual L2A, L2B locks, 30m cooldown, AntiStub, SF `3.50%` |
| `tests/v13_foundation_isolation_tests.rs` | `589` | `SymbolMask(u64)` bounds/overflow, disjoint `ArmPolicy` isolation, `M4` 18-pair readiness |
| `tests/v13_prompt0_infra_tests.rs` | `2,057` | Multi-tier scaling, isolated per-arm vaults (`0` cross-contamination), `3` execution hooks |
| `tests/v13_prompt1_m3_treasury_tests.rs` | `1,809` | Option A+ waterfall/HWM (`1.75%`/`3.50%`), pruning Levels 0/1/2, `C01` + loose cap, `M3Ref` parity |
| `tests/v13_prompt2_m1_hivol_tests.rs` | `1,733` | Ex-ante `HIVOL_12` fixture invariants, per-universe `SymbolMask` isolation |
| `tests/v13_prompt3_m4_18coins_tests.rs` | `1,734` | Ex-ante `EXTRA_6`/`UNIVERSE_18` invariants, `M4Ref` isolation & causal diffs |
| `tests/v41_b_cycle_engine_tests.rs` | `1,883` | `2`-state FSM (`Locked24h`/`Watching`), `M3CycleV2`, `NET_50_50 + Liq-Debt Carve-Out`, `Baby Immunity`, `VolCap`, `64` portfolios |
| `tests/v41_chassis_forensic_tests.rs` | `1,863` | Hardened chassis (`resolved_si`, `last_exit_px_e8`, `TradeMarkoutQueue`, `FeederStatus`, `post_close_update`, `mid_e8`) |
| `tests/v421_forensic_antiliq_tests.rs` | `2,014` | `5` V4.2.1 sensors (`market_1m`, `indexPrice`, `DrawdownLadder`, `FlightRecorder`, `ShieldVetoDedup`), `64`-portfolio parity, `drift == 0` |
| `tests/v42_chassis_forensic_tests.rs` | `1,544` | Unified `market_1m.jsonl`, `SlotVetoDedup`, `TradeTrajectory5`, `open_snap_15m.jsonl`, `--no-post-close-telemetry`, `16` arms / `64` portfolios |
| `tests/v42_fortress_v3_tests.rs` | `1,209` | `M4FortressV3` (`0` in `M3`/`M5`), `StormShieldTracker` `72.0/40.0`, `16 × 4 = 64` matrix, `M_CUM_REF = 344` |
| `tests/v43_chassis_telemetry_tests.rs` | `1,734` | Fase 4.3-A sensors `BV-01/03/04/05/06`, `BC-01/04`, `BG-01/02/03`, SCAR-LOCK & `16x4` zero-drift parity |
| `tests/v43_c_matrix_and_bg_sensors_tests.rs` | `1,342` | Fase 4.3-C `M3->M5->M4` matrix, `#[repr(C)]` invariants, `BG-01/04/05/06` equations across `16` arms |
| `tests/v43_d_target_v3_v4_and_exp05_tests.rs` | `1,570` | Fase 4.3-D `TargetMtmAll` (`+1%`, `+3%/+1%`), `EXP_05_DIR_DRIFT`, `BG-01 [1T]` across `16` arms |
| `tests/v43_e_manual_arm_and_controls_tests.rs` | `959` | Fase 4.3-E manual arm controls, `--manual-cmd-dir` atomic queue, `ManualPositionClose`/`ManualCycleFlush`, `[u64; 256]` dedup, hard-lock |
| `tests/v43_f_live_matrix_1hz_tests.rs` | `517` | Fase 4.3-F 1 Hz RAM `live_matrix.json` writer, flush inmediato, zero disk-vault reads |
| `tests/v43_g_target01_and_manual_reserve_tests.rs` | `1,318` | Fase 4.3-G `Target01` (`+0.10%/+0.07%`) & Fondo `1/5` (`ManualReserveState` `64` B `#[repr(C)]`) |
| `tests/v43_h_stepper_vault50_drain_tests.rs` | `709` | Fase 4.3-H `cycle_totals`, `Target01` `50%` Vault `NET_50_50`, `SetManualTarget` `0..=590` bp, `SetGlobalDrain` `MODE-DRAIN` |
| `tests/v43_clean1_rust_hygiene_and_o1_tests.rs` | `738` | Fase 4.3-CLEAN-1 `#[repr(C)]` invariants, O(1) bounded memory over long runs, `let _ =` / lint hygiene (`3` tests) |
| `tests/v43_i_16x4_m3_m5_manual_and_matrix_pos_tests.rs` | `2,067` | Fase 4.3-I `16x4 = 64` Option A (`M3Manual`/`M5Manual`/`M4Manual`), `M_CUM_REF = 344` (`4.1806`), `29` diffs, `12` isolated manual portfolios (`768 B`), `13` auto hard-lock, `BG-01 [16]`, `1 Hz` `open_positions` (`6` tests) |
| `tests/v43_j_cycle_reset_counters_tests.rs` | `1,237` | Fase 4.3-J reset de contadores `cycle_*` en `4` motores (`CycleV2`, `TargetV3/V4/01`, `ManualCycleFlush`, Stepper bidireccional), `CycleBaselineCounters` (`64 B`), `F1/5` intacto, `3` Ref acumulados (`4` tests) |
| `tests/v4_cycle_flush_tests.rs` | `1,485` | Closed-form `theta` plateau, `<30m` reds/green/0-red, 4-cycle HWM, `72h` limbo, `16`-arm / `64`-portfolio E2E |
| `tests/v4_redteam_edge_tests.rs` | `1,589` | L2A/2B exclusion on Cycle vs Ref, `5x` Liq + 30m cooldown, L0/L1 preservation, pathological guards |

### 4.3 Python Runtime, Web Observatory, Tools, Research & Deploy (`scripts/` & `deploy/v4/`)

- **Root Scripts (`3` files, `4,656` L)**:
  - `scripts/live_feeder_bybit.py` (`1,753` L) — Pure-stdlib Bybit/Binance WS public market feeder -> NDJSON (`v4`/`v13` `24`-sym / `v12` `13`-sym / `--symbols`, `--max-secs 0` continuous mode + clean `SIGINT`/`SIGTERM` POSIX shutdown, `StdlibWebSocket.close()` cleanup, `pinger()` wakeup + error handling, `indexPrice` carryover, `feeder_status` + `read_feeder_rss_kib()`, C03 rollover).
  - `scripts/vortex_alfa4_telegram.py` (`2,513` L) — Pure-stdlib anti-spam Telegram notifier (`🧬 [VORTEX-ALFA-4.3 | CICLOS $0]`, `16` vaults, `Tier200` `$200->$300` default, `8` active arms + `8` silenced [`M3Ref`, `M3Target01`, `M3Manual`, `M5HeavyRef`, `M5HeavyTarget01`, `M5Manual`, `M4Ref`, `M4Target01`] with `SILENCED_MANUAL_ARMS` full `F1/5` opt-in, O(1) `v4_tg_state.json` `4096/512/256/64/2048` + dirty-write skip, `--self-test` `13` alerts).
  - `scripts/vortex_paper_ablation_web.py` (`390` L) — Read-only `16`-vault Web Observatory CLI facade (`127.0.0.1:8794`, `BoundedThreadingHTTPServer`, `--vault-dir`, `--manual-cmd-dir`, `--live-matrix-path`, `--offline-klines`, plus `PilotStateStore` retrocompat with `_hourly_samples` `deque(maxlen=2048)`).
- **`scripts/web_observatory/` (`40` modules, `10,080` L, `MAX_WEB_PY_LINES = 392 <= 400`, `24/24` tests)**:
  - Core & I/O (`7` files): `__init__.py` (`300`), `vault_io.py` (`151`), `vault_records.py` (`298`), `vault_arm_cache.py` (`309`), `vault_store.py` (`376`), `vault_queries.py` (`86`), `vault_trades_query.py` (`374`, streaming O(k) top-K heaps).
  - History, Enrichment, Metrics & Server (`11` files): `vault_builders.py` (`302`), `vault_history.py` (`287`), `vault_history_diffs.py` (`148`), `vault_payload.py` (`283`), `bg01_metrics.py` (`237`), `goal_metrics.py` (`242`), `live_matrix_reader.py` (`259`, `ram_1hz` + `vault_fallback` `open_positions` + `cycle_*` parity), `manual_cmd.py` (`325`, `3` manual / `13` auto hard-lock), `status_enricher.py` (`223`), `http_server.py` (`273`), `klines_cache.py` (`321`). (`7` Core + `11` Backend = `18` non-UI modules).
  - UI SSOT, Templates, CSS & Vanilla JS (`14` files): `ui_common_meta.py` (`96`, SSOT constants + `SHARED_BADGE_CSS`), `ui_styles.py` (`184`), `ui_matrix_css.py` (`166`, Hover Zoom `scale(1.38)` 9-zone), `ui_matrix_open_panel.py` (`233`, 6-col open-positions panel), `ui_arm_tooltips.py` (`262`, `16/16` tooltips), `ui_operator_controls.py` (`318`), `ui_table_sort.py` (`162`), `ui_common_js.py` (`392`), `ui_app_js.py` (`365`), `ui_charts_js.py` (`373`), `ui_legacy_js.py` (`95`), `ui_legacy_template.py` (`157`), `ui_matrix.py` (`289`), `ui_templates.py` (`277`).
  - Test & Fixture Suites (`8` files, `24` tests): `_test_v43_fixtures.py` (`199`), `test_v4_web_observatory.py` (`241`), `test_v4_live_matrix.py` (`255`), `test_v4_target01_and_reserve.py` (`224`), `test_v4_phase43h.py` (`206`), `test_v4_clean2_o1_hygiene.py` (`270`), `test_v4_phase43i.py` (`295`), `test_v4_phase43j.py` (`227`).
- **`scripts/tools/` (`10` files: `9` `.py` + [`README.md`](../scripts/tools/README.md), `56/56` unittest PASS)**:
  - `certify_v4_e2e.py` (`1,240` L), `record_raw_tape.py` (`825` L), `select_v13_universe.py` (`591` L), `test_py_c02_c03_fixes.py` (`738` L), `test_record_raw_tape.py` (`522` L), `test_select_v13_universe.py` (`397` L), `test_v4_integration.py` (`1,392` L), `test_v4_telegram.py` (`2,077` L), `test_v4_web_observatory.py` (`2,558` L).
- **`scripts/research/` (`27` top-level items, `73` `.py` files, `0 B` diff)**:
  - Frozen & historical audit/lab packs: `audit_v421_{96h,118h,168h_eof}`, `lab_v421_89h_liq_autopsy`, `lab_v43_{antiliq,iso_deep,m4_heavy}`, `lab_fut01_mtm_cut`, `lab_exp05_m2l5` (runners, subpackages & tests).
- **`deploy/v4/` (`6` files, `646` L)**:
  - `install_v4_tokio.sh` (`323` L, `chmod 700` temp unit dir, runbook `MemoryHigh=832M / MemoryMax=1024M` + `VORTEX_MAX_SECS=0` + `16x4=64`), `run_v4_168h.sh` (`148` L, `VORTEX_MAX_SECS` validation, guarded `chmod 755`), `run_v4_web.sh` (`73` L, `PORT` `1..65535` validation, guarded `mkdir -p`), `vortex-alfa4-168h.service` (`35` L, `VORTEX_MAX_SECS=0`, `MemoryHigh=832M / MemoryMax=1024M`, `Restart=no`, `KillMode=mixed`, `KillSignal=SIGINT`), `vortex-alfa4-tg.service` (`31` L, `MALLOC_ARENA_MAX=2`, `16` vaults, `Tier200`, `8` active / `8` silenced), `vortex-alfa4-web.service` (`36` L, `MALLOC_ARENA_MAX=2`, `127.0.0.1:8794`, `ReadOnlyPaths=data_local`).

---

## 5. Dual Statistical Judges (League A + League B) & Universal Primitives

### League A — Absolute Statistical Falsifier (`src/domain/stats.rs`, `src/domain/stats_batch.rs`)
- **HAC Significance**: Newey–West (`newey_west`) Bartlett long-run variance with automatic lag $L = \lfloor 4(N/100)^{2/9} \rfloor$ (`newey_west_lag`) over `welford_mean`.
- **Multiple-Testing Control**: Holm–Bonferroni (`holm_bonferroni_adjust`) and critical threshold `t_crit_holm(M)` floored at `3.50` (`t_crit_holm(170) = 4.0175`, `t_crit_holm(344) = 4.1806`, `t_crit_holm(421) = 4.2263`), plus Bailey & López de Prado `deflated_sharpe_ratio` (`DSR >= 0.95`) using real cross-sectional Sharpe dispersion (`sr_cross_std`), skewness, and kurtosis, `compute_n_min`, `evaluate_gate` (`GateVerdict`), and batch evaluation `evaluate_hypothesis_batch`.
- **Non-Binding Diagnostic Guard**: `FeeSchedule::diag_zero_maker()` (`is_binding_for_verdict = false`) can never return `GateVerdict::Pass`.

### League B — Benchmark-Relative Sharpe Dominance & Geometry (`src/domain/portfolio_metrics.rs`)
- **Explicit-Calendar Equity Evaluation (`compute_equity_metrics`)**: Computes `total_return_pct`, `cagr_pct`, `ann_vol_pct`, `ann_sharpe_raw`, `sortino_raw`, `max_drawdown_pct`, and `calmar_ratio` from strictly positive equity points using caller-supplied `days_per_year > 0.0`.
- **Ledoit–Wolf (2008) HAC Sharpe-Difference Test (`ledoit_wolf_sharpe_diff`)**: Tests $H_0: \text{SR}_S = \text{SR}_B$ on paired excess return series ($N \ge 10$) via `newey_west` from `stats.rs` on the empirical influence function difference.
- **Spectral Effective Rank (`effective_rank_neff`)**: Computes $N_{\text{eff}} = \exp(-\sum_{p_i > 0} p_i \ln p_i)$ over normalized non-negative eigenvalues.

### Universal Range Volatility (`src/domain/volatility.rs`)
- **Garman–Klass Estimator (`garman_klass_var`, `garman_klass_vol`)**: Strict OHLC positivity and bounds checking, exact `0.0` on flat bars, defensive `.max(0.0)` clamping.
- **Causal EWMA (`CausalGkEwma`)**: Parameterized strictly by `(span_bars >= 1, days_per_year > 0.0)` with zero implicit annualization constants.

---

## 6. CLI & Verification Quickstart (`vortex-alfa`)

```powershell
# 1. Gate 1 — Rust formatting, strict clippy, all 30 test binaries (168/168), rustdoc, release binary
cargo fmt --all -- --check
cargo clippy --all-targets -- -D warnings
cargo test --all-targets
$env:RUSTDOCFLAGS = "-D warnings"; cargo doc --no-deps; Remove-Item Env:RUSTDOCFLAGS
cargo build --release --bin vortex-alfa

# 2. Chassis info & offline 16x4=64 ablation binary verification
cargo run -- chassis-info
./target/release/vortex-alfa paper-live-ablation --input <tape.ndjson> --rtt-ms 4.0 --pulse-secs 60 --tiers 100,200,1000,2000 --vault-dir <dir> --manual-cmd-dir <cmd_dir> --live-matrix-path <live_matrix.json> --live-matrix-secs 1 --out-jsonl <events.jsonl> --summary-json <summary.json> --no-post-close-telemetry

# 3. Gate 2 — Telegram self-test (8 active / 8 silenced), 56 tools tests, 24 web_observatory tests, Cert A & Cert C offline
python -B scripts/vortex_alfa4_telegram.py --self-test
python -B -m unittest discover -s scripts/tools -p "test_*.py" -v
python -B -m unittest discover -s scripts/web_observatory -p "test_*.py" -v
python -B scripts/tools/certify_v4_e2e.py --offline-only

# 4. Continuous feeder & deploy dry-run (--max-secs 0 continuous mode)
python -B scripts/live_feeder_bybit.py --universe v4 --max-secs 0
bash deploy/v4/install_v4_tokio.sh --dry-run --repo-dir . --skip-build
```

---

## 7. Lab & Isolation Rules (`VORTEX-ALFA-4.3`)

1. **Strict Hexagonal Boundaries & 4 Leyes D**: All production Rust stays within `src/domain/`, `src/application/`, `src/infrastructure/`, and `src/interfaces/` (`93` `.rs` / `18,296` L, `<= 350` L/file, `MAX_SRC_LINES = 335`, `3` Cargo deps, `0` `let _ =`, `0` `unsafe`/`unwrap`/`expect`/`panic!`/`todo!`/`unimplemented!`, `0` `#[allow(dead_code)]`, `168/168` Rust tests across `30` binaries, `40` web `.py` `<= 392` L / `390` L incl. entrypoint, `100%` UTF-8 no-BOM + pure LF, `0` `__pycache__`).
2. **Multiple-Testing Accounting**: Account all live `16 × 4 = 64` portfolios (`24` symbols, `29` causal differentials = `116` tuples) against `M_CUM_REF = 344` (`t_crit = 4.1806`) atop `M_cum_base = 170` (`t_crit_170 = 4.0175`), and research experiments against `M_cum_research = 421` (`t_crit alpha=0.01 = 4.2263`).
3. **Strict Workspace, Runtime & `data_local/` Isolation**: Never cross-contaminate peer workspaces or re-introduce purged prior-generation/V4.0/M1/CycleV1 host, port, tier, coin, or arm tokens (`certify_v4_e2e.py` `Cert A`). Preserve the `8` active frozen `data_local/` directories (`383` files, `4,773.39 MiB`).
4. **Disjoint Experimental Extensions**: Populate only designated hexagonal extension points (`src/domain/arms/`, `src/domain/signals/`, `src/application/`, `src/infrastructure/`, `src/interfaces/cli_*.rs`, `tests/`, `scripts/`, `deploy/v4/`), preserving canonical statistical/accounting SSOT files (`stats.rs`, `stats_batch.rs`, `normal_dist.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`, `ablation_ledger.rs`).
