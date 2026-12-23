# VORTEX-ALFA-4.2.1 — Cycle-Flush & Fortress V3 Ablation Lab (`v2.0-clean-core`)

> **Status**: `VORTEX-ALFA-4.2.1` (`DIAGNOSTIC_ABLATION_ONLY`) | **Remote**: `https://github.com/jevallejos/VORTEX-ALFA-4.git` | **Crate Dependencies**: `3` (`thiserror`, `serde`, `serde_json`, `0` dev-deps) | **Architecture**: Pure Hexagonal Clean DDD (`64` Rust files / `12,522` lines, `src/` `<= 350` lines/file, `MAX_SRC_LINES = 349`, `0` `unsafe`/`unwrap`/`expect`/`panic!`, `100%` UTF-8 no-BOM + LF-only) | **Matrix**: `11` arms (`M1 -> M3 -> M4`) × `4` tiers (`Tier100/200/1000/2000`) = `44` portfolios (`11` isolated vaults + `market_1m.jsonl`, `12` causal differentials, `:8794` & Telegram tag `F3`: `M1F3` / `M4F3`, `0` Fortress in `M3`) | **Test Baseline**: `114/114` Rust (`18` suites, `25,236` L) + pure-stdlib Python `unittest` & `certify_v4_e2e.py` | **Multiple Testing**: `M_cum_live = 329` (`t_crit = 4.1705`) | `M_cum_research = 391` (`-> 393` on Monday 168h Blind Gate, `K_prereg_v2 = 2`, `t_crit alpha=0.01 = 4.2108`)

---

## 1. Active Document Registry (`DOCS/` — 7 Files)

| Document | Purpose | Scope |
|---|---|---|
| [`INDEX.md`](./INDEX.md) | `VORTEX-ALFA-4.2.1` SSOT entrypoint: `VORTEX-LAMBDA` Docs 12/13/14/17 contract, 4 Leyes D, `11 × 4 = 44` module map (`64` `.rs`, `18` test suites), CLI/deploy quickstart, and clean artifact registry | `main` entrypoint |
| [`AUDIT_V421_REPO_CONSISTENCY_AND_CLEANUP_REPORT.md`](./AUDIT_V421_REPO_CONSISTENCY_AND_CLEANUP_REPORT.md) | Pre-V4.3 repository consistency, external archive manifest (`5,091.4608 MiB` freed, `hash_failures: 0`), `9` Part A dead-code/banner remediations, `14` Part B preserved/V4.3 backlog items, and 4 Leyes D verification certificate | `VORTEX-ALFA-4.2.1` (`main`, Consistency Audit) |
| [`PHASE_V421_FORENSIC_VAULT_REPORT.md`](./PHASE_V421_FORENSIC_VAULT_REPORT.md) | Forensic Anti-Liquidation Vault & Sync Observatory certificate (`5` zero-alloc V4.2.1 sensors: enriched `market_1m.jsonl`, Bybit `indexPrice` carryover, `DrawdownLadder`, `FlightRecorder` `1 Hz × 60 s`, `ShieldVetoDedup` `Tier100`-only + `OpW 14px` / `Vault`, `tracemalloc peak = 5.238 MiB < 25 MiB`, `114/114` Rust + `24/24` Python + `Cert A/C`) | `VORTEX-ALFA-4.2.1` (`main`, Forensic Vault) |
| [`LAB_V43_ANTILIQ_V2_72H_PREREG_REPORT.md`](./LAB_V43_ANTILIQ_V2_72H_PREREG_REPORT.md) | Offline Lab V4.3 Anti-Liq V2 `72.0 h` Dev (`p = 1..4334`) & Blind 168h Pre-Registration Act (`oos_split_pulse = 4320`, `K_prereg_v2 = 2`: `CPE_L1_COLLAPSE` & `CPE_COMBO_L1_FLOW`, `M_cum_research = 391 -> 393`, `t_crit alpha=0.01 = 4.2108`, `CANONICAL_SHA256` `3b02a061...`) | `VORTEX-ALFA-4.2.1` -> `V4.3` Blind Gate Pre-Reg |
| [`AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md`](./AUDIT_V421_89H_ISOLATED_LIQ_AUTOPSY_REPORT.md) | Offline `K = 0` zero-peeking `89.35 h` (`p = 1..5361`) `IsolatedLiquidation` forensic autopsy (`14` `n_eff` events, `144` liqs, `exact_e8_conservation_pass=True`, Doc 17 Pilar 2 sensor coverage mapping `BV-01, BV-03, BV-04, BV-05, BV-06` + `FR-DEDUP-300S` non-BV gap audit, `k_budget_spent = 0`, `m_cum_research = 391` untouched) | `VORTEX-ALFA-4.2.1` (`89h` Autopsy, `K = 0`) |
| [`AUDIT_V421_96H_MASTER_REPORT.md`](./AUDIT_V421_96H_MASTER_REPORT.md) | Offline `K = 0` zero-peeking `96.13 h` (`p = 1..5768`) forensic master audit (`44/44` portfolios, `max_abs_drift_e8 = 0`, `15` `n_eff` / `150` liqs, `87` 89h Shorts resolved: `75` open / `6` liq / `6` prune, `M3` `0` liqs, `6` `CycleFlush`, `Large8 Ref 8/8` scale inversion held, `k_budget_spent = 0`, `m_cum_research = 391` untouched) | `VORTEX-ALFA-4.2.1` (`96h` Master Audit, `K = 0`) |
| [`v13_hivol_universe_ex_ante.json`](./v13_hivol_universe_ex_ante.json) | Frozen live ex-ante 5-gate `HIVOL_12` universe selection snapshot (`2026-12-09T23:50:25Z`, Bybit V5 Linear + Binance USDT-M, verified 1:1 by `tests/v13_prompt2_m1_hivol_tests.rs`) | Protected Ex-Ante Universe Fixture |
| [`v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json) | Frozen live ex-ante 5-gate Bybit-liquidity `EXTRA_6` snapshot (`2026-12-10T00:50:03Z`, `vol24h_byb` desc, `HIVOL_12` overlap, and `24`-symbol `union_all_universes` map, verified 1:1 by `tests/v13_prompt3_m4_18coins_tests.rs`) | Protected Ex-Ante Universe Fixture |
| [`LAB_V43_ISO_DEEP_98H_REPORT.md`](./LAB_V43_ISO_DEEP_98H_REPORT.md) | Offline Track B V4.3 Anti-`IsolatedLiquidation` exhaustive lab (`98.17 h` `p = 1..5890` + `96->98 h` Block 0 + `V4.1 42 h`, `K_track_b = 8`, `M_cum_research = 391 -> 399`, `t_crit alpha=0.01 = 4.2142`, `M3_FAST_DROP_500_15M` `PASS_PREREG_TRACK_B_5890` `param_sha256` `566bae32...`, `2` `WATCH_CONDITIONAL`, `5` `FALSADO_SCAR_LOCK`, `max_abs_drift_e8 = 0`, `zero_peeking = True`) | `VORTEX-ALFA-4.3` Track B (`98h + V4.1 42h`) |
| [`AUDIT_V421_118H_ISO_PATTERNS_REPORT.md`](./AUDIT_V421_118H_ISO_PATTERNS_REPORT.md) | Offline `K = 0` dual zero-peeking `118.70 h` (`p = 1..7123`) forensic audit & `IsolatedLiquidation` pattern mining (`44/44` portfolios, `max_abs_drift_e8 = 0`, `183` liqs / `20` `n_eff`, `F3 vs V1` divergence, `10` `CycleFlush`, `6` unsupervised physical patterns, Manski bounds, `1 Hz` `368` blackboxes, `k_budget_spent = 0`, `m_cum_research = 399` untouched) | `VORTEX-ALFA-4.2.1` (`118.6h` Audit & Patterns, `K = 0`) |
| [`LAB_FUT01_MTM_SURGICAL_CUT_REPORT.md`](./LAB_FUT01_MTM_SURGICAL_CUT_REPORT.md) | Offline LAB-FUT-01 surgical `E_total_MTM` ceiling cut (`+1.0%/+1.5%/+2.0%/+3.0%` x `POL_B1_RED_60M`/`POL_B2_RED_30M`, `V5 62.4h` + `V4.2.1 134.2h` [`Pre-V5`/`Overlap-V5`] + `V4.1 41.9h`, `K_fut01 = 8`, `M_cum_research = 399 -> 407`, `t_crit alpha=0.01 = 4.2187`, `M_cum_v5 = 6` untouched, `8/8` `FALSADO_SCAR_LOCK`, `max_abs_drift_e8 = 0`, `zero_peeking = True`) | `VORTEX-ALFA-4.3` / `V5-S02` (`K = 8`) |
| [`LAB_EXP05_BASE_AND_M2_L5CLEAN13_REPORT.md`](./LAB_EXP05_BASE_AND_M2_L5CLEAN13_REPORT.md) | Offline `EXP_05_DIR_DRIFT` base (`M1`/`M3`/`M4`) + `M2` (`L5_CLEAN_13` / `DYN_CLEAN_14`) audit across `V4.2.1 134.17h` [`Pre-V5`/`Overlap-V5`], `V5 62.45h` (`H43-09`), and `V4.1 41.92h` (`K = 6`, `M_cum_research = 407 -> 413`, `t_crit alpha=0.01 = 4.2220`, `M_cum_v5 = 6` intact, parity `0/2154`, `Delta_Live +$66.62 = Static +$86.58 + Slots -$19.96`, `3x FALSADO_SCAR_LOCK` [`M1`/`M3`/`M4`] + `3x CONDITIONAL_LIVE_TEST_ONLY` [`M2` V4.2.1 H43 `-$159.92`/`-$179.37`/`-$163.86`, V5 `-$83.04`/`-$14.86`/`-$10.24`], `max_abs_drift_e8 = 0`, `zero_peeking = True`) | `VORTEX-ALFA-4.3` / `V5-S02` (`K = 6`) |
| [`PHASE_V43_A_CHASSIS_TELEMETRY_REPORT.md`](./PHASE_V43_A_CHASSIS_TELEMETRY_REPORT.md) | Fase 4.3-A hardened chassis & surgical telemetry certificate (`ENG-01/02/03`, `5` V5-parity sensors `BV-01/03/04/05/06`, `5` surgical sensors `BC-01/04`, `BG-01 [1T]`, `BG-02/03`; SCAR-LOCK `0` strategy diffs, `M_CUM_REF = 329`, `44` portfolios, `drift_e8 = 0`; 4 Leyes D `73` `src/**/*.rs`, `MAX_SRC_LINES = 336 <= 350`, `124/124` Rust + `10/10` Python integration PASS) | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-A) |
| [`PHASE_V43_B_OBSERVATORY_AND_CERT_REPORT.md`](./PHASE_V43_B_OBSERVATORY_AND_CERT_REPORT.md) | Fase 4.3-B Web Observatory `:8794` (`UI-01` full-history filters & 13-col global sort on Tab 4 & `/legacy`, `18` Python modules `<= 429 <= 450` L, `0` CDNs, `BV-01` `L5_BV01` / `BV-06` `rss_kib` / `BG-01` & `BV-04` fast-skip `tracemalloc peak = 1.450 MiB < 25 MiB`, V4.1/V4.2.1 retrocompat, `31/31` Python + `Cert A/C` `EXIT=0` + `10/10` `v43_chassis_telemetry_tests`) | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-B) |
| [`LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT.md`](./LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT.md) | Offline-capable `K = 0` ex-ante 8-gate (`G1..G8`) M4 heavy-coin universe audit (`2026-12-21T01:07:52Z`, frozen [`v43_m4_heavy_universe_ex_ante.json`](./v43_m4_heavy_universe_ex_ante.json), `5` Bybit L5 rounds, `168h` GK vol, Jacobi `N_eff_eigen`: `M3_11 = 2.7436` vs `M4_CURRENT_18 = 5.4683` vs `M4_HEAVY_TOP0 = 2.7436`, `n_new_pass = 0`, `NO_GO_EXCHANGE_BOTTLENECK`, `M_cum_research = 413` intact) | `VORTEX-ALFA-4.3` (`LAB_V43_M4_HEAVY_SCAN`, `K = 0`) |
| [`LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md`](./LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md) | Offline Track A strict Blind OOS gate (`RUN_MODE=TRAIN_DEV_AND_STRICT_BLIND_OOS`, `p = 1..10079`, `blind_oos = 5759`, `oos_split_pulse = 4320`, `44/44` portfolios, `max_abs_drift_e8 = 0`, `scar_lock_clean = True`, `K_track_a = 2` [`M_cum_research = 413 -> 415`, `t_crit alpha=0.01 = 4.2231`, runner `k_prereg_v2 = 3` internal artifact], `CPE_L1_COLLAPSE` `trig=29` `36.84% < 47.86%` `-$62.66` [`Ex-EDEN -$38.03`] `FALSADO_SCAR_LOCK`, `CPE_COMBO_L1_FLOW` `trig=19` `40.00% < 47.86%` `-$88.14` [`Ex-EDEN -$63.51`] `FALSADO_SCAR_LOCK`, `CANONICAL_SHA256` `ba0396da2763e985266b7a2dc42f8f92f1657c5a6e1c1058cb2f553e16f08ddc`) | `VORTEX-ALFA-4.3` Track A Blind OOS (`168h`, `K = 2`) |
| [`AUDIT_V421_168H_EOF_MASTER_REPORT.md`](./AUDIT_V421_168H_EOF_MASTER_REPORT.md) | Offline `168.00h` EOF forensic master audit (`44/44` portfolios, `max_abs_drift_e8 = 0`, `eos_open = 0`, `270` EOS, `0` gaps/corrupt, `70` reconnects / `0/227` liqs `+-60s`, `M_cum_live = 329` [`4.1705`], `M_cum_research = 413 -> 421` [`K_track_a = 2`, `K_track_b = 1`, `K_cycles = 5`, `t_crit = 4.2263`], Track B `M3_FAST_DROP_500_15M` `-$49.47` `FALSADO_SCAR_LOCK`, `M3_11` `+$52.02` / `0` liqs / `H43-09 L5 20% +$47.77` [`0` clipped] / `t_NW6 = 0.2344 < 4.1705`, `sprExp r = 0.9994`, `H43-03` `43.51%`, Block 3 `5/5` `FALSADO_SCAR_LOCK`, `CycleV2` beats `V1` `+$145.81`; Dictamen 4.3-C: `H43-09=PIVOT_V6_LAMBDA`, `Cycle=CycleV2/BASE_V2_35`, `Defense1B=NONE`, Matrix `M3_11 + M5_HEAVY<=17 + M4_Control`; `31,545 B <= 36,864 B`, `SHA256_MD` `9db4c0b53dc8fe7a2c46546d3996f46110de0e5c6711f99807964157a70ae275`, `SHA256_JSON` `42a2480450e7d7dd74a0d5add3a73b8a586e316fe762695f5ae5e65fe05048ed`) | `VORTEX-ALFA-4.2.1` -> `V4.3` `168h` EOF Master Audit |
| [`LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT.md`](./LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT.md) | Live weekday `K = 0` ex-ante 8-gate (`G1..G8`) M5-Bybit-only heavy-coin universe audit (`2026-12-22T13:25:39Z`, frozen [`v43_m5_heavy_universe_ex_ante.json`](./v43_m5_heavy_universe_ex_ante.json), `5` Bybit L5 rounds, `168h` GK vol, `M3_11` med = `58.4018` bps, `API_429 = 0` [`305` reqs / `0` retries], `M5_HEAVY_FINAL` = `12 <= 17` [`M3_11` + `AAVEUSDT`], `OBSERVE_ONLY` = `5` [`LTCUSDT, OPUSDT, INJUSDT, HBARUSDT, APTUSDT`], `RUST_FEEDER_UNION_24` = `24 <= 24`, `AAVEUSDT` `m5_core_pass=True` [`VolByb=$20.4M`, `MedL5=$17,272`, `G2_SOFT_ONLY`] & `DOTUSDT` `in_m3_11_core=True` [`VolByb=$6.2M`, `MedL5=$16,724`], Jacobi `N_eff_eigen`: `M3_11 = 2.6827` vs `M4_CURRENT_18 = 5.3975` vs `M5_HEAVY_FINAL = 2.8884`, `new_strict = 0`, `OBSERVE_ONLY_FALLBACK`, `8,676 B <= 24,576 B`, `K = 0`, `M_cum_research = 421` intact) | `VORTEX-ALFA-4.3` (`LAB_V43_M5_HEAVY_WEEKDAY_SCAN`, `K = 0`) |
| [`PHASE_V43_C_MATRIX_M5_AND_BG_SENSORS_REPORT.md`](./PHASE_V43_C_MATRIX_M5_AND_BG_SENSORS_REPORT.md) | Fase 4.3-C matriz `6x4 = 24` (`M3->M5->M4`), purga `M1`/`CycleV1`, union `24` simbolos (`MAX_TRACKED_SYMS=24`), contratos `#[repr(C)]`/`de_i128` y ecuaciones `BG-01/04/05/06` (`M_CUM_REF=334`, `t_crit=4.1739`, `drift_e8=0`, `TOTAL_SRC_RS=73`, `MAX_SRC_LINES=331<=350`, `WEB_PY_FILES=22`, `MAX_WEB_PY_LINES=424<=450`, Gates 1/2/3 PASS, Zero-Deploy) | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-C) |
| [`PHASE_V43_C1_PYTHON_SUITES_AND_RETROCOMPAT_REPORT.md`](./PHASE_V43_C1_PYTHON_SUITES_AND_RETROCOMPAT_REPORT.md) | Fase 4.3-C.1 alineacion suites Python V4.3 (`6x4=24`, `M_cum=334`, `t_crit=4.1739`, `CycleV2`/`M4FortressV3`, `7` diffs x `4` = `28`), `2` fixes productivos retrocompat `V4.1`/`V4.2.1` (`W1` `has_historical_symbol` `mid_history_by_sym`, `W2` `discover_vault_arms` `_HIST_VAULT_DIR_RE`), clasificacion forense `21` incidencias `V4.2.1` en `scripts/tools/` + auditoria Telegram (`0` bugs reales), `53/53` tools + `4/4` web + `Cert A/C` PASS, `tracemalloc <= 5.402 MiB`, Zero-Deploy | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-C.1) |
| [`PHASE_V43_D_TARGET_V3_V4_AND_EXP05_REPORT.md`](./PHASE_V43_D_TARGET_V3_V4_AND_EXP05_REPORT.md) | Fase 4.3-D `TargetMtmAll` (`CycleTargetFlush` ALL `100` bps V3 & `300/100` bps V4, Carve-Out + `NET_50_50`, anti-bucle, 0-open-TP) + `EXP_05_DIR_DRIFT` (`360m`, `+-600/+-300` bps drain-only, dedup 1m `Tier100`), matriz `10x4=40` (`M3->M5->M4`, `24` simbolos intactos, `17` diffs causales, `BG-01` `[1T]`), `M_CUM_REF=338` (`t_crit=4.1766`), `TOTAL_SRC_RS=77` (`MAX_SRC_LINES=334<=350`), `WEB_PY_FILES=22` (`MAX_WEB_PY_LINES=424<=450`), Gate 1 (`138/138` Rust) + Gate 2 (`55/55` tools, `4/4` web `2.119 MiB`, `Cert A/C` `1.482 MiB`, `11` TG alerts, `drift_e8=0`) PASS, `24,004 B <= 32 KiB`, Zero-Deploy | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-D) |
| [`PHASE_V43_E_MANUAL_ARM_AND_TG_TIER200_REPORT.md`](./PHASE_V43_E_MANUAL_ARM_AND_TG_TIER200_REPORT.md) | Fase 4.3-E brazo manual #11 `M4Manual` (`UNIVERSE_18`, `A2.4` + `EXP_05`, sin `CycleV2`/`Target`/`L2`), cola atomica `--manual-cmd-dir` (`ManualPositionClose` 1-a-1 Taker + cooldown `30m` + `ManualCycleFlush` `Carve-Out` + `NET_50_50`, `[u64; 256]` dedup, candado duro `HTTP 400`/`503` + `manual_command_rejected`), botones Web `:8794` (`Cerrar` / `Cerrar Ciclo` con `confirm()` exclusivos a `M4Manual`), matriz `11x4=44` (`M3->M5->M4`, `24` simbolos, `19` diffs = `76` tuplas, `BG-01` `[1T]` `11` brazos), `M_CUM_REF=339` (`t_crit=4.1773`), Telegram `Tier200` (`$200->$300`, `8` brazos activos), `TOTAL_SRC_RS=82` (`MAX_SRC_LINES=343<=350`), `WEB_PY_FILES=23` (`MAX_WEB_PY_LINES=445<=450`), Gate 1 (`144/144` Rust) + Gate 2 (`56/56` tools, `5/5` web `2.315 MiB`, `Cert A/C` `<=1.637 MiB`, `13` TG alerts, `drift_e8=0`) + Gate 3 PASS, Zero-Deploy | `VORTEX-ALFA-4.3` (`feat/v43-chassis`, Fase 4.3-E) |
| [`PHASE_V43_F_LIVE_MATRIX_1HZ_AND_TOOLTIPS_REPORT.md`](./PHASE_V43_F_LIVE_MATRIX_1HZ_AND_TOOLTIPS_REPORT.md) | Fase 4.3-F publicador RAM 1 Hz `live_matrix.json` (`--live-matrix-path`, `--live-matrix-secs=1`, `<path>.tmp` -> `fs::rename`, `LiveMatrixWriter::is_due` zero-alloc, flush inmediato manual ack / `PULSE` / `FINAL_SUMMARY` EOF, `0` lectura/escritura disk-vault), `GET /api/matrix` (`LiveMatrixReader` `(st_mtime_ns, st_size)` max `15` s staleness, `vault_fallback` automatico, `gzip` `compresslevel=1` + `Vary: Accept-Encoding` + `Cache-Control: no-store`, `live_source` `ram_1hz`/`vault_fallback`, `arms_meta` lean sin `symbols`), `/matrix` anti-flicker (`MX.busy`, `visibilitychange`, `#srcBadge`, `Auto 1s`, `MX.sig`/`MX.cells` diff patching + `#mxArmTip` 11 brazos `M3R`..`M4M`), `deploy/v4/` `/dev/shm/vortex_alfa4`, `TOTAL_SRC_RS=83` (`MAX_SRC_LINES=342<=350`), `WEB_PY_FILES=26` (`MAX_WEB_PY_LINES=445<=450`), Gate 1 (`148/148` Rust, `23` suites incl. `4/4` `v43_f_live_matrix_1hz_tests`) + Gate 2 (`13` TG alerts, `56/56` tools `<=5.555 MiB`, `8/8` web `2.328 MiB`, `Cert A/C` `<=1.637 MiB`, `drift_e8=0`) + Gate 3 PASS, `16,955 B <= 24 KiB`, `HEAD 96018a0`, Zero-Deploy | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-F) |
| [`PHASE_V43_G_TARGET01_AND_MANUAL_RESERVE_REPORT.md`](./PHASE_V43_G_TARGET01_AND_MANUAL_RESERVE_REPORT.md) | Fase 4.3-G matriz `14x4=56` (`M3->M5->M4`, `M4Manual` `#14`, `24` simbolos), `3` brazos base Ref ultra-cortos (`M3Target01`/`M5HeavyTarget01`/`M4Target01` a `+0.10%` T100/200 y `+0.07%` T1000/2000 neto post-taker, `sweep_to_vault=false`, `VaultLocked==$0.00`, `L2A=ON`, TG silenciado) + Fondo `1/5` asistido en `M4Manual` (`ablation_manual_reserve.rs` `ManualReserveState` `64` B `#[repr(C)]`, `1`-de-`5` wins -> `manual_reserve_e8`, candado duro UI+Rust en `ManualPositionClose` con `insufficient_manual_reserve` / `Cerrar (Falta $X.XX)` + reembolso `1:1` / `CUBIERTO F1/5`, `ablation_manual_state.rs` intacto `342<=350` L), `M_CUM_REF=342` (`t_crit=4.1793`), `25` diffs=`100` tuplas, `deploy/v4` `MemoryHigh=768M`, `TOTAL_SRC_RS=85` (`MAX_SRC_LINES=343<=350`), `WEB_PY_FILES=26` (`MAX_WEB_PY_LINES=445<=450`), Gate 1 (`152/152` Rust, `24` suites) + Gate 2 (`13` TG alerts, `56/56` tools, `10/10` web `2.928 MiB`, `Cert A/C` `<=2.114 MiB`, `drift_e8=0`) + Gate 3 PASS, Zero-Deploy | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-G) |
| [`PHASE_V43_H_CYCLES_VAULT50_STEPPER_DRAIN_UPTIME_REPORT.md`](./PHASE_V43_H_CYCLES_VAULT50_STEPPER_DRAIN_UPTIME_REPORT.md) | Fase 4.3-H `7` entregables (`56/56` portafolios): contadores `cycles_completed` + `cycle_totals` (`global`/`by_group`/`by_arm`), `Target01` con `50%` Vault `NET_50_50` (`target_cycle_sweeps_vault=true`, `11/11` brazos con ciclos), `M4Manual` `SetManualTarget` (`0=OFF`, `1..=590` bps stepper `▲/▼` preservando `F1/5`), visuales permanentes `F1/5` (`4` decimales + `/legacy` + `14/14` tooltips), `ui_table_sort.py` (`162<=230` L) ordenamiento universal (`/` y `/legacy`, `UI-01` intacto), `--max-secs 0` continuo + widget `Uptime Xd Yh Zm` (sin barra `168h`), `SetGlobalDrain` global `MODE-DRAIN` (`56/56` entradas congeladas + `purge_pending_entries`, zombis vivos), `ablation_operator_ctrl.rs` (`274<=280` L), `TOTAL_SRC_RS=86` (`MAX_SRC_LINES=342<=350`), `WEB_PY_FILES=29` (`MAX_WEB_PY_LINES=445<=450`), Gate 1 (`155/155` Rust, `27` bins) + Gate 2 (`13` TG alerts, `56/56` tools `<=5.609 MiB`, `12/12` web `2.959 MiB`, `Cert A/C` `<=2.132 MiB`, `drift_e8=0`) + Gate 3 PASS, Zero-Deploy | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-H) |
| [`PHASE_V43_CLEAN1_RUST_AUDIT_REPORT.md`](./PHASE_V43_CLEAN1_RUST_AUDIT_REPORT.md) | Ola 1 Rust Clean-1 (`4.3-CLEAN-1`, Zero Behavior Change): descompresión `<= 325` L (`91` `src/**/*.rs`, `MAX_SRC_LINES=325`, `OVER_350=0`), `0` `let _ =` en `src/` (`26->0`, limpieza explícita en `v4_manual_cmds`/`.tmp`), reuso O(1) hot-path (`on_book_into`/`fills_buf`, `LiveMatrixWriter`, `scan_reds`, `&ctx.ledger.positions`, `OpenPosition` sin clone, `SignalEngine`), `ManualCmdDedupRing` `2088 B` O(1) preservado, lints endurecidos en `lib.rs`/`main.rs`, guardas `f64` y `pub(crate)`, `3` tests O(1)/hygiene + `11` renombres (`163/163` Rust PASS), `0 B` diff en `Cargo.*`/`scripts/`/`deploy/`, Gates 1/2/3 PASS | `VORTEX-ALFA-4.3` (`main`, Fase 4.3-CLEAN-1) |

> **External Historical Archive**: Superseded docs (`41` files, `1,565,156` B), historical research scripts (`45` items / `88` files, `4,495,498` B), `scripts/run_pilot_15m.ps1` (`3,146` B), and historical/intermediate `data_local/` snapshots (`36` items / `1,049` files, `5,332,719,774` B) reside outside the repo at `D:\Desarrollo\VORTEX-ALFA-4-ARCHIVE\20261218_pre_v43_cleanup\` (with reports under `DOCS\`, verified by `ARCHIVE_MANIFEST_SHA256.json`: `398,898` B, `created_utc: 2026-12-18T20:04:12Z`, `hash_failures: 0`).
>
> **Active Frozen `data_local/` (`3` dirs, `133` files, `1,167.71 MiB`)**: `audit_v41_eof_final/` (`39` files, `159.38 MiB`), `audit_v421_72h/` (`47` files, `448.40 MiB`), `audit_v421_89h/` (`47` files, `559.93 MiB`).

---

## 2. Canonical `VORTEX-LAMBDA` Contract (`Docs 12, 13, 14, 17`)

- **11-Arm × 4-Tier Matrix (`44` Portfolios, `M1 -> M3 -> M4`)**:
  - `M1` (`HIVOL_12`): `M1Ref`, `M1CycleV1`, `M1CycleV2`, `M1FortressV3` (`M1F3`).
  - `M3` (`STANDARD_12`): `M3Ref`, `M3CycleV1`, `M3CycleV2` (`0` Fortress in `M3`).
  - `M4` (`UNIVERSE_18`): `M4Ref`, `M4CycleV1`, `M4CycleV2`, `M4FortressV3` (`M4F3`).
  - **Tiers (`4`)**: `Tier100`, `Tier200`, `Tier1000`, `Tier2000`.
  - **Causal Differentials (`12`)**: `M1V1 - M1Ref`, `M1V2 - M1Ref`, `M1FortressV3 - M1Ref`, `M1FortressV3 - M1CycleV1`, `M3V1 - M3Ref`, `M3V2 - M3Ref`, `M4V1 - M4Ref`, `M4V2 - M4Ref`, `M4FortressV3 - M4Ref`, `M4FortressV3 - M4CycleV1`, `M1Ref - M3Ref`, `M4Ref - M3Ref`.
- **Multiple Testing Budgets**:
  - **Live Engine**: `M_cum_live = 329` (`t_crit = 4.1705`) atop reserved `M_cum_base = 170` (`t_crit_170 = 4.0175`).
  - **Research Lab**: `M_cum_research = 391` (`-> 393` only on Monday 168h Blind Gate with `K_prereg_v2 = 2`: `CPE_L1_COLLAPSE`, `CPE_COMBO_L1_FLOW`, `oos_split_pulse = 4320`, `t_crit alpha=0.01 = 4.2108`).
- **Sealed Live Parameters (`SCAR-LOCK`)**:
  - **StormShield `A2.4`**: `72.0 / 40.0 bps` literal activation/release thresholds (`n4 >= 120` 1m samples).
  - **VolCap**: `120 bps` (`CYCLE_MAX_ENTRY_SIGMA_60S_BPS = 120.0`).
  - **Hyper1200**: `12.00 bps W_op` (`HYPER1200_CAP_WOP_SCALED = 120_000`, `tau_0 = 30m`, `FR < 15%`).
  - **CycleFlush**: `T_init = 24.0 h` / `theta_max = 35%` / `KEEP_30M` / `NET_50_50` / `Liq-Debt Carve-Out`.
  - **Pruning & Prod Telemetry**: `0` fractional-unit pruning; `--no-post-close-telemetry` default in prod.
  - **5 Active V4.2.1 Sensors**: enriched `market_1m` (`Mark`/`Index`/`Basis`/`Funding` + `Bid`/`Ask` L1 + `Vol` + `Hawkes`), `indexPrice` carryover (`TickerState`), `DrawdownLadder` (`trades.jsonl`), `FlightRecorder` (`1 Hz × 60 s`), `ShieldVetoDedup` (`Tier100`-only).
- **Sealed V4.3 Pilar 2 Sensors (`Doc 17`, ZERO reassignment)**:
  - `BV-01`: `min_bid_l5_e8` & `min_ask_l5_e8` in `market_1m.jsonl`.
  - `BV-03`: `EntryMicroSnap` inline in `trades.jsonl`.
  - `BV-04`: Trigger `fast_dd_500bp` in `flight_blackbox_60s` (`sec_to_mae_500 <= 600 s`, dedup `300 s`).
  - `BV-05`: `queue_wait_ms`, `partial_fills`, `l1_ratio_at_fill` in `trades.jsonl`.
  - `BV-06`: `engine_rss_kib` & `feeder_rss_kib` (`/proc/self/statm`) every `15 min` in `feeder_status`.
  - **Parked post-V4.3**: `BV-02`, `BV-07`, `BC-01..BC-06`.

---

## 3. The 4 Inviolable Laws (`Leyes D`)

1. **Law 1 — Zero Duplication / SSOT**: Canonical core modules (`stats.rs`, `normal_dist.rs`, `types.rs`, `error.rs`, `ledger.rs`, `fees.rs`) are immutable single sources of truth. All statistical metrics reuse `welford_mean` and `newey_west` from `src/domain/stats.rs`.
2. **Law 2 — Zero Deviation**: `Cargo.toml` maintains strictly `3` dependencies (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`), `0` dev-dependencies. Zero asset-specific hacks or hardcoded calendar constants (`252.0` / `365.0`) exist on `main` (callers supply explicit `days_per_year > 0.0`). Workspace isolation is strict: peer workspaces are never touched and legacy prior-generation runtime/doc tokens are purged (`0` hits).
3. **Law 3 — Zero Deluge**: Every `src/**/*.rs` file stays strictly `<= 350` lines after `cargo fmt --all` (`MAX_SRC_LINES = 349` at `src/application/ablation_ledger.rs`; `<= 250` L for `volatility.rs` `137` L and `portfolio_metrics.rs` `247` L; `<= 180` L for `cli.rs` `135` L).
4. **Law 4 — Zero Disguise**: `#![forbid(unsafe_code)]`, `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]`, zero `todo!()` / `unimplemented!()`, zero `#[allow(dead_code)]`, exact `i128 E8` accounting (`drift_e8 == 0`), `0` `__pycache__`, and `100%` UTF-8 without BOM + pure LF (`\n`) line endings across repository text files.

---

## 4. Clean Hexagonal Module Map

Dependencies point strictly inward (`Interfaces -> Application -> Domain <- Infrastructure`).

### 4.1 Rust Production Core (`src/` — `64` `.rs` files, `12,522` lines)

```text
src/
├── lib.rs                                      #   7 L | Crate root: #![forbid(unsafe_code)], #![deny(clippy::unwrap_used, expect_used, panic)]
├── main.rs                                     #  17 L | Thin binary entrypoint delegating to interfaces::cli::run_cli
├── domain/                                     # Pure domain math, invariants, and ports (zero I/O, zero infra deps)
│   ├── mod.rs                                  #  14 L | Domain module exports
│   ├── error.rs                                #  45 L | DomainError (thiserror::Error) across hexagonal boundaries
│   ├── types.rs                                # 331 L | PriceE8, QtyE8, NotionalE8, Bps, TimestampNs, BookTop, Candle, TapeEvent
│   ├── fees.rs                                 # 179 L | FeeSchedule (binding vs DiagZero non-binding), leg_fee_e8 ceil, Book & Candle net bps
│   ├── ledger.rs                               # 113 L | EquityLedgerE8 (i128 checked arithmetic, Drift == 0 invariant)
│   ├── normal_dist.rs                          # 217 L | Cody (1969) erfc_exact, normal_cdf, Acklam + Halley normal_inv_cdf
│   ├── stats.rs                                # 348 L | League A Judge: Welford, Moments4, Newey-West LRV, Holm-Bonferroni, DSR, GateVerdict
│   ├── volatility.rs                           # 137 L | Universal OHLC range volatility: garman_klass_var/vol, CausalGkEwma (explicit days_per_year)
│   ├── portfolio_metrics.rs                    # 247 L | League B Judge & Geometry: compute_equity_metrics, ledoit_wolf_sharpe_diff, effective_rank_neff
│   ├── ports.rs                                #  18 L | Traits: MarketTapeReader, CandleSeriesReader, ReportSink
│   ├── treasury.rs                             # 303 L | Pure Option A+ i128 E8 treasury (HWM, Steps 1-3, SF 1.75%/3.50%, MTM sweep, drift == 0)
│   ├── cycle_flush_types.rs                    # 292 L | CycleFlushVariant (V1/V2), CyclePhase (Locked24h/Watching), theta_cap 35%, Baby Immunity 30m
│   ├── cycle_flush.rs                          # 191 L | CycleFlushState FSM (Locked24h -> Watching), NET_50_50 + Liq-Debt Carve-Out settlement
│   ├── arms/                                   # Isolated 11-arm modules behind ArmPolicy + SymbolMask(u64)
│   │   ├── mod.rs                              # 268 L | SymbolMask(u64), EntryVeto, TpPlacementMode, ExitMode, ArmSpec, ArmPolicy
│   │   ├── universes.rs                        # 110 L | ORACLE_SYMBOL (BTCUSDT), STANDARD_12, HIVOL_12, EXTRA_6, UNIVERSE_18, all_v13_tradeable_union
│   │   ├── common_layers.rs                    # 136 L | Shared Anti-LOSS SSOT (check_anti_loss_layers + is_imbalance_veto_v13)
│   │   ├── m1_anti_loss_sv.rs                  #  84 L | M1RefPolicy (HIVOL_12: M2SteroidsConfig + Option A+ + surgical pruning 0/1/2A/2B)
│   │   ├── m1_cycle_variants.rs                # 104 L | M1CycleV1Policy / M1CycleV2Policy (HIVOL_12 + CycleFlush + Hyper1200 + VolCap 120 bps)
│   │   ├── m2_steroids_core.rs                 # 268 L | Reusable M2SteroidsConfig (CYCLE_MAX_ENTRY_SIGMA_60S_BPS=120, HYPER1200_CAP_WOP_SCALED=120_000)
│   │   ├── m3_sprt_bounded.rs                  # 181 L | M3RefPolicy (STANDARD_12: M2SteroidsConfig + Option A+ + pruning) & SprtTracker
│   │   ├── m3_cycle_variants.rs                # 104 L | M3CycleV1Policy / M3CycleV2Policy (STANDARD_12 + CycleFlush + Hyper1200 + VolCap 120 bps)
│   │   ├── m4_m2_steroids_18.rs                #  84 L | M4RefPolicy (UNIVERSE_18: M2SteroidsConfig + Option A+ + surgical pruning 0/1/2A/2B)
│   │   ├── m4_cycle_variants.rs                # 104 L | M4CycleV1Policy / M4CycleV2Policy (UNIVERSE_18 + CycleFlush + Hyper1200 + VolCap 120 bps)
│   │   └── fortress_v3_variants.rs             # 109 L | M1FortressV3Policy & M4FortressV3Policy (V1 + Hyper1200 + A2.4 StormShield; 0 in M3)
│   └── signals/
│       ├── mod.rs                              #   4 L | Signal submodule exports
│       ├── ablation_enums.rs                   # 120 L | ArmId (11 arms M1->M3->M4), VetoLayer, QueueAbortReason, ExitReason, VetoCounts
│       ├── ablation_types.rs                   # 331 L | 24-sym specs, CapitalTier, LiveEvent (incl. FundingTick mark/index aliases), ArmMetricsSnapshot
│       ├── ablation_signals.rs                 # 316 L | SignalEngine (3F Gen 2, Binance EWMA60 oracle, hawkes_rho_at, BTC shield)
│       └── ablation_exits.rs                   #  10 L | Pure SSOT re-exports from crate::domain::arms
├── application/
│   ├── mod.rs                                  #  27 L | Application module exports
│   ├── ablation_cycle_flush.rs                 # 319 L | CycleFlushController (collect_reds, Baby Immunity 30m, NET_50_50 + Liq-Debt Carve-Out)
│   ├── ablation_fifo.rs                        # 343 L | FifoDualClockEngine (dual-clock RTT wire queue, conservative L1 FIFO, cancel_all_for_symbol)
│   ├── ablation_flight_recorder.rs             # 295 L | FlightRecorder (103,680 B Box 1 Hz x 60 s ring, FlightSample1s 72 B, 300s dedup)
│   ├── ablation_forensics.rs                   # 341 L | ClosedTradeForensics, compute_entry_order, SpecRegistry, ingest_runner_event
│   ├── ablation_hooks.rs                       # 218 L | Execution hooks 1-3 (funding TP shift, close hardening, min clip)
│   ├── ablation_io.rs                          #  86 L | open_jsonl, open_vault_writers [trades, events, regime_1m, open_snap_15m]
│   ├── ablation_ledger.rs                      # 349 L | PortfolioLedger (i128 E8, Option A+ & CycleLedgerMeta HWM accounting, drift == 0)
│   ├── ablation_market_1m.rs                   # 317 L | MarketBar1mTracker (unified root market_1m.jsonl OHLC, L1 bid/ask depth, basis, Hawkes)
│   ├── ablation_market_1m_types.rs             # 204 L | MarketBar1mSlot (208 B Copy), Market1mSymbol (+9 V4.2.1 fields), SlotVetoDedup (3,840 B)
│   ├── ablation_markout_queue.rs               # 171 L | Bounded TradeMarkoutQueue (+1s/+5s/+15s/+60s) with EOF null drain
│   ├── ablation_metrics.rs                     # 336 L | RingQuantileBuffer, MarkoutTracker, AblationPulse, AblationSummary (12 V4.2.1 causal diffs)
│   ├── ablation_policy.rs                      # 348 L | ArmRuntime dispatching via &'static dyn ArmPolicy + ShieldVeto classification
│   ├── ablation_post_close.rs                  # 280 L | Zero-alloc post-close tracking (Option<PostCloseTracker>, 0 B heap when --no-post-close-telemetry)
│   ├── ablation_pruning.rs                     # 341 L | Surgical pruning (L2A/L2B Ref-only, L0 Hyper1200 AntiStub & L1 BreakevenDecay on Cycle/Fortress)
│   ├── ablation_pruning_state.rs               # 238 L | Disjoint pruning state (stub tracker, 15m L2B cooldown, [i64; 64] 30m L2A/Liq cooldown)
│   ├── ablation_runner.rs                      # 293 L | AblationRunner (M_CUM_REF = 329, 11 arms, 11 vaults, StormShieldTracker, CycleFlush dispatch)
│   ├── ablation_runner_step.rs                 # 218 L | Runner tick/event step helpers & feed_vault_sensors wiring
│   ├── ablation_shield_veto.rs                 # 201 L | ShieldVetoDedup (12,288 B, Tier100-only 1/min) & classify_entry_veto_err (StormShield vs VolCap)
│   ├── ablation_storm_shield.rs                # 206 L | StormShieldTracker ([[f32; 240]; 24], A2.4 activate 72.0 / release 40.0 bps literal)
│   ├── ablation_telemetry.rs                   # 336 L | OpenPositionView, ClosedTradeRecord, LedgerClose, bounded-retry atomic JSON helpers
│   ├── ablation_trade_traj.rs                  # 286 L | TradeTrajectory5 (48 B Copy): DrawdownLadder sec_to_mae_{200,500,945,1500}_bp & post-500bp recovery
│   ├── ablation_vault.rs                       # 278 L | AblationVaultHub isolating 11 per-arm vaults + root market_1m.jsonl & blackbox triggers
│   ├── ablation_vault_accums.rs                #  75 L | Streaming FillRatioAccum & SymbolTradeAccum extracted for Law 3 headroom
│   ├── ablation_vault_events.rs                # 291 L | VaultEventRecord serialization (FlightBlackbox60s, ShieldVetoSignal, CycleFlush, Liq, Prune)
│   ├── ablation_vault_sensors.rs               # 308 L | on_near_liq_check, emit_liq_blackbox, on_shield_veto_signal, dispatch_entry_signal
│   ├── ablation_vault_summary.rs               # 315 L | VaultArmSummary, VaultTreasuryTierSummary, sweep_arm_and_log, build_pulse_from_arms
│   └── ablation_vault_types.rs                 # 250 L | Serializable vault trade, regime_1m (no symbols), and open_snap_15m schemas
├── infrastructure/
│   ├── mod.rs                                  #   1 L | Infrastructure exports
│   └── live_ndjson_reader.rs                   #  82 L | Streaming O(1)-RAM buffered NDJSON reader
└── interfaces/
    ├── mod.rs                                  #   2 L | Interface exports
    ├── cli.rs                                  # 135 L | Base CLI helpers + chassis-info + paper-live-ablation dispatch
    └── cli_paper_live.rs                       # 240 L | paper-live-ablation (--tiers, --vault-dir, --no-post-close-telemetry, JSONL/summary sinks)
```

### 4.2 Rust Integration & Red-Team Suites (`tests/` — `18` files, `25,236` lines, `114` tests)

| Suite | Lines | Tests | Scope |
|---|---:|---:|---|
| `tests/adversarial_math_tests.rs` | `396` | `11` | Closed-form verification for Normal, Stats, Fees, GK/EWMA, EquityMetrics, LW, Neff |
| `tests/edge_cases_and_drift_tests.rs` | `394` | `6` | Non-finite guards, zero-variance bounds, `i128` 10k-trade zero-drift, `chassis-info` E2E |
| `tests/hyper1200_v1v2_parity.rs` | `951` | `5` | `Cycle` V1/V2 + `Hyper1200` (`12.00 bps W_op`), `Ref` parity, `KEEP_30M`, `PruneAntiStub -> G_c` |
| `tests/paper_live_ablation_tests.rs` | `1,639` | `12` | Causal ablation falsification suite `T1–T12` (`11` arms, `M_cum_ref = 329`, `drift == 0`) |
| `tests/v13_1_redteam_edge_tests.rs` | `1,478` | `5` | Flash-Gap liquidation precedence, 4ms RTT race, Short->Long cooldown, hourly funding, Release deficit |
| `tests/v13_1_survival_hotfix_tests.rs` | `1,216` | `6` | 5-tier unconditional L2A, dual L2A, L2B locks, 30m cooldown, AntiStub, SF `3.50%` |
| `tests/v13_foundation_isolation_tests.rs` | `591` | `3` | `SymbolMask(u64)` bounds/overflow, disjoint `ArmPolicy` isolation, `M4` 18-pair readiness |
| `tests/v13_prompt0_infra_tests.rs` | `2,011` | `3` | Multi-tier scaling, isolated per-arm vaults (`0` cross-contamination), `3` execution hooks |
| `tests/v13_prompt1_m3_treasury_tests.rs` | `1,807` | `4` | Option A+ waterfall/HWM (`1.75%`/`3.50%`), pruning Levels 0/1/2, `C01` + loose cap, `M3Ref` parity |
| `tests/v13_prompt2_m1_hivol_tests.rs` | `1,692` | `4` | Ex-ante `HIVOL_12` invariants, per-universe `SymbolMask` isolation, `M1Ref` core/Option A+ |
| `tests/v13_prompt3_m4_18coins_tests.rs` | `1,754` | `4` | Ex-ante `EXTRA_6`/`UNIVERSE_18` invariants, `M4Ref` isolation & causal diffs |
| `tests/v41_b_cycle_engine_tests.rs` | `1,838` | `8` | `2`-state FSM (`Locked24h`/`Watching`), `M3CycleV1/V2`, `NET_50_50 + Liq-Debt Carve-Out`, `Baby Immunity`, `VolCap` |
| `tests/v41_chassis_forensic_tests.rs` | `1,818` | `8` | Hardened chassis (`resolved_si`, `last_exit_px_e8`, `TradeMarkoutQueue`, `FeederStatus`, `post_close_update`, `mid_e8`) |
| `tests/v421_forensic_antiliq_tests.rs` | `1,984` | `12` | `5` V4.2.1 sensors (`market_1m`, `indexPrice`, `DrawdownLadder`, `FlightRecorder`, `ShieldVetoDedup` + `classify_entry_veto_err`), `drift == 0` |
| `tests/v42_chassis_forensic_tests.rs` | `1,521` | `7` | Unified `market_1m.jsonl`, `SlotVetoDedup`, `TradeTrajectory5`, `open_snap_15m.jsonl`, `--no-post-close-telemetry` |
| `tests/v42_fortress_v3_tests.rs` | `1,111` | `6` | `M1FortressV3` / `M4FortressV3` (`0` in `M3`), `StormShieldTracker` `72.0/40.0`, `11 × 4 = 44` matrix, `M_CUM_REF = 329` |
| `tests/v4_cycle_flush_tests.rs` | `1,412` | `5` | Closed-form `theta` plateau, `<30m` reds/green/0-red, 4-cycle HWM, `72h` limbo, `44`-portfolio E2E |
| `tests/v4_redteam_edge_tests.rs` | `1,623` | `5` | L2A/2B exclusion on Cycle vs Ref, `5x` Liq + 30m cooldown, L0/L1 preservation, pathological guards |

### 4.3 Python Runtime, Web Observatory, Tools, Research & Deploy (`scripts/` & `deploy/v4/`)

- **Root Scripts (`3` files, `3,769` L)**:
  - `scripts/live_feeder_bybit.py` (`1,490` L, `48,222` B) — Pure-stdlib Bybit/Binance WS public market feeder -> NDJSON (`v4`/`v13` 24-sym / `v12` 13-sym / `--symbols`, `User-Agent: VORTEX-ALFA-4/4.2.1-LiveFeeder`, Bybit `indexPrice` carryover, 10-topic chunking, `feeder_status`, C03 rollover).
  - `scripts/vortex_alfa4_telegram.py` (`1,882` L, `78,604` B) — Pure-stdlib anti-spam Telegram notifier (`🧬 [VORTEX-ALFA-4.2.1 | CICLOS $0]`, `11` vaults, `F3` tag, ignores `flight_blackbox_60s` & `shield_veto_signal`, default `--tiers Tier100 --heartbeat-secs 0`, `--self-test`).
  - `scripts/vortex_paper_ablation_web.py` (`397` L, `23,767` B) — Read-only `11`-vault Web Observatory CLI facade (`127.0.0.1:8794`, `BoundedThreadingHTTPServer`, `--vault-dir`, `--offline-klines`, plus `PilotStateStore` retrocompat).
- **`scripts/web_observatory/` (`10` modules, `4,291` L)**:
  - `__init__.py` (`165`), `goal_metrics.py` (`218`), `http_server.py` (`340`), `klines_cache.py` (`317`), `ui_app_js.py` (`635`), `ui_charts_js.py` (`373`), `ui_matrix.py` (`347`), `ui_styles.py` (`208`), `ui_templates.py` (`378`), `vault_store.py` (`1,310`).
  - Serves `/`, `/matrix` (`100vw × 100vh` fullscreen + `OpW 14px` `.mx-wal-top` + `Vault`), `/legacy`, `/health`, `/api/status` (`2.0s` TTL + `stat` invalidation), `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades`; fast-skips `flight_blackbox_60s` & `shield_veto_signal` (`tracemalloc peak = 5.238 MiB < 25 MiB`).
- **`scripts/tools/` (`9` Python files + [`README.md`](../scripts/tools/README.md))**:
  - `certify_v4_e2e.py` (`1,018` L), `record_raw_tape.py` (`825` L), `select_v13_universe.py` (`591` L), `test_py_c02_c03_fixes.py` (`690` L), `test_record_raw_tape.py` (`522` L), `test_select_v13_universe.py` (`397` L), `test_v4_integration.py` (`950` L), `test_v4_telegram.py` (`1,761` L), `test_v4_web_observatory.py` (`1,624` L). See [`scripts/tools/README.md`](../scripts/tools/README.md) for full details.
- **`scripts/research/` (`6` top-level items, `18` active files)**:
  - **Frozen Blind Gate**: `lab_v43_antiliq/` (`8` files), `lab_v43_antiliq_runner.py` (`190` L), `test_lab_v43_antiliq.py` (`757` L).
  - **Active `K = 0` 89h Autopsy**: `lab_v421_89h_liq_autopsy/` (`6` files, incl. `mod_d_taxonomy_report.py` `338` L), `audit_v421_89h_isolated_liq.py` (`223` L), `test_audit_v421_89h_isolated_liq.py` (`337` L).
- **`deploy/v4/` (`6` files, `586` L)**:
  - `install_v4_tokio.sh` (`314`), `run_v4_168h.sh` (`133`), `run_v4_web.sh` (`46`), `vortex-alfa4-168h.service` (`31`), `vortex-alfa4-tg.service` (`30`), `vortex-alfa4-web.service` (`32`).

---

## 5. Dual Statistical Judges (League A + League B) & Universal Primitives

### League A — Absolute Statistical Falsifier (`src/domain/stats.rs`)
- **HAC Significance**: Newey–West (`newey_west`) Bartlett long-run variance with automatic lag $L = \lfloor 4(N/100)^{2/9} \rfloor$ (`newey_west_lag`) over `welford_mean`.
- **Multiple-Testing Control**: Holm–Bonferroni (`holm_bonferroni_adjust`) and critical threshold `t_crit_holm(M)` floored at `3.50` (`t_crit_holm(170) = 4.0175`, `t_crit_holm(329) = 4.1705`, `t_crit_holm(391) = 4.2097`, `t_crit_holm(393) = 4.2108`), plus Bailey & López de Prado `deflated_sharpe_ratio` (`DSR >= 0.95`) using real cross-sectional Sharpe dispersion (`sr_cross_std`), skewness, and kurtosis, `compute_n_min`, and `evaluate_gate` (`GateVerdict`).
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
# 1. Rust formatting, clippy, and all 18 test suites (114/114 tests)
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test --all-targets
cargo build --release --bin vortex-alfa

# 2. Chassis info & offline ablation binary verification
cargo run -- chassis-info
cargo run -- chassis-info --out chassis_info.json
./target/release/vortex-alfa paper-live-ablation --input <tape.ndjson> --rtt-ms 4.0 --pulse-secs 60 --tiers 100,200,1000,2000 --vault-dir <dir> --out-jsonl <events.jsonl> --summary-json <summary.json> --no-post-close-telemetry

# 3. Python test suites, offline E2E & Chaos certifier, and deploy dry-run
python -B -m unittest -v scripts/tools/test_v4_web_observatory.py scripts/tools/test_v4_telegram.py scripts/tools/test_v4_integration.py scripts/tools/test_py_c02_c03_fixes.py scripts/tools/test_record_raw_tape.py scripts/tools/test_select_v13_universe.py
python -B scripts/tools/certify_v4_e2e.py --offline-only
bash deploy/v4/install_v4_tokio.sh --dry-run --repo-dir . --skip-build

# 4. Monday 168h Blind Gate (K_prereg_v2 = 2, M_cum_research = 391 -> 393)
python -B scripts/research/lab_v43_antiliq_runner.py --snapshot-dir data_local/audit_v421_168h_eof/vault_v4_168h --v41-dir data_local/audit_v41_eof_final --oos-split-pulse 4320 --json-out data_local/audit_v421_168h_eof/lab_v43_antiliq_v2_168h_blind_oos.json --md-out DOCS/LAB_V43_ANTILIQ_V2_168H_BLIND_OOS_REPORT.md
```

---

## 7. Lab & Isolation Rules (`VORTEX-ALFA-4.2.1`)

1. **Strict Hexagonal Boundaries & 4 Leyes D**: All production Rust stays within `src/domain/`, `src/application/`, `src/infrastructure/`, and `src/interfaces/` (`64` `.rs` / `12,522` L, `<= 350` L/file, `3` Cargo deps, `0` `unsafe`/`unwrap`/`expect`/`panic!`, `0` `#[allow(dead_code)]`, `114/114` Rust tests across `18` suites, `100%` UTF-8 no-BOM + pure LF, `0` `__pycache__`).
2. **Multiple-Testing Accounting**: Account all live `11 × 4 = 44` portfolios against `M_cum_live = 329` (`t_crit = 4.1705`) atop `M_cum_base = 170` (`t_crit_170 = 4.0175`), and research experiments against `M_cum_research = 391` (`-> 393` on Monday 168h Blind Gate, `K_prereg_v2 = 2`, `t_crit alpha=0.01 = 4.2108`).
3. **Strict Workspace & Runtime Isolation**: Never cross-contaminate peer workspaces or re-introduce purged legacy host/port/tier/arm identifiers. Preserve the `3` active frozen `data_local/` directories (`audit_v41_eof_final/`, `audit_v421_72h/`, `audit_v421_89h/`).
4. **Disjoint Experimental Extensions**: Populate only designated hexagonal extension points (`src/domain/arms/`, `src/domain/signals/`, `src/application/`, `src/infrastructure/`, `src/interfaces/cli_*.rs`, `tests/`, `scripts/`, `deploy/v4/`), preserving canonical statistical/accounting SSOT files (`stats.rs`, `normal_dist.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`, `ablation_ledger.rs`).
