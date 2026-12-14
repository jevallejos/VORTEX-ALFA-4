# VORTEX-ALFA-4.1 — Cycle-Flush Ablation Lab & Clean Hexagonal Core (`v2.0-clean-core`)

> **Status**: `VORTEX-ALFA-4.1` Pre-Deployment Certified (`GO` for `168 h` on `sniper-tokio-4`, `main`, `DIAGNOSTIC_ABLATION_ONLY`) | **Remote**: `https://github.com/jevallejos/VORTEX-ALFA-4.git` | **Crate Dependencies**: `3` (`thiserror`, `serde`, `serde_json`, `0` dev-deps) | **Architecture**: Pure Hexagonal Clean DDD (`56` Rust files / `10,360` lines, `src/` `<= 350` lines/file, `MAX_RS = 348`, `0` `unsafe`/`unwrap`/`expect`/`panic!`, 100% UTF-8 no-BOM + LF-only) | **Matrix**: `9` arms (`M3Ref`, `M3CycleV1/V2`, `M1Ref`, `M1CycleV1/V2`, `M4Ref`, `M4CycleV1/V2`) × `4` tiers (`Tier100/200/1000/2000`) = `36` portfolios (`9` vaults) | **Test Baseline**: `84/84` Rust (`14` suites) + `42/42` Python + `--self-test` + `certify_v4_e2e.py --full` | **Multiple Testing**: `M_cum_base = 170` (`t_crit_170 = 4.0175`), `M_cum_ref = 327` (`t_crit = 4.1691`)

---

## 1. Document Registry

| Document | Purpose | Scope |
|---|---|---|
| [`INDEX.md`](./INDEX.md) | `VORTEX-ALFA-4.1` Clean Hexagonal Core, 4 Laws D, `9 x 4 = 36` Cycle-Flush module map (`M_cum_ref = 327`, `t_crit = 4.1691`), CLI quickstart, and clean artifact registry | `main` entrypoint |
| [`PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md`](./PHASE_V4_CYCLE_FLUSH_CLOSURE_REPORT.md) | Forensic V4 Cycle-Flush Closure certificate (`VORTEX-ALFA-4`, `main`): 9 isolated arms (`M3Ref`, `M1Ref`, `M1CycleV1..V3`, `M4Ref`, `M4CycleV1..V3`), 9 per-arm forensic vaults, `CycleFlushV1..V3` (`CycleFlex-Ratchet` FSM, sub-bps V3 ramp `600_000`, `50%/r/(50%-r)` HWM settlement, monotonic post-ceiling limbo), `M_cum_ref = 321` (`t_crit = 4.1649`), `deploy/v4/` `168h` `sniper-tokio-v4` (`drift_e8 == 0`) | `VORTEX-ALFA-4` (`main`) |
| [`PHASE_V4_TELEGRAM_PATCH_REPORT.md`](./PHASE_V4_TELEGRAM_PATCH_REPORT.md) | Forensic Micro-Patch V4-TG certificate (`0` bytes Rust diff): dedicated pure-stdlib anti-spam Telegram notifier (`scripts/vortex_alfa4_telegram.py`, `CycleFlushV1..V3`, `V3 ARMED/DISARMED`, `IsolatedLiquidation`, `PruneEmergency` 2A/2B, `VaultSweep`, `$64->$95` anti-double-count, 4h comparative heartbeat + EOF, `TakeProfitSv`/`PruneAntiStub` silenced), `deploy/v4/vortex-alfa4-tg.service`, `.env` mode-`600` check in `install_v4_tokio.sh`, `vault_store.py` 3-service health | `VORTEX-ALFA-4` (`main`) |
| [`PHASE_V4_FINAL_CERTIFICATION_REPORT.md`](./PHASE_V4_FINAL_CERTIFICATION_REPORT.md) | Final Pre-Deployment Audit, Anti-Cross-Contamination Purge, Live 24-Symbol (`180 s`, `159,440` events) E2E, Deterministic Chaos `1–4` & `git archive` Certificate (`GO` for `168 h` on `sniper-tokio-v4` `52.194.189.19`) | `VORTEX-ALFA-4` (`main`) |
| [`V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md`](./V4_14H_FORENSIC_AUDIT_AND_V41_FEASIBILITY.md) | Offline Forensic Audit (`15.66 h`, `pulse_seq = 940`, `0` src diff) & V4.1 Feasibility Blueprint (`BELL_MAKER_TP` & `M3` in-place falsifications, Anti-Liq Pareto & `G_ciclo` Carve-Out, `post_close_update` zero-alloc `96 B`, `55p` `t3.small` & `web_observatory` OOM audit) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`LIQ_PREDICTOR_BENCHMARK_15H.md`](./LIQ_PREDICTOR_BENCHMARK_15H.md) | Offline Mathematical Audit & Benchmark of `LIQ_HAZARD_DIR` (`Bachelier-Levy + SER_30m + 30m Hysteresis`, M0..M3 Pareto, `RIVERUSDT`/`EDENUSDT` asymmetry, `TAIL_300/500/CATASTROPHIC` ROC/PR-AUC, LOSO, `--self-test` & 72h OOS protocol) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`LAB_V2_CONVEX12_FIRST_PASS_15H.md`](./LAB_V2_CONVEX12_FIRST_PASS_15H.md) | Offline First-Pass Lab for `V2-Convex12` (`15.67 h` empirical + `72 h` synthetic continuation, exact `i128` E8 arithmetic `drift_e8 == 0`, `EDENUSDT Long` & `<30m` baby-immunity proofs, `NET_50_50` vs `GROSS_50`, `theta_max` `25%–50%` sensitivity, `--self-test` & 72h OOS protocol) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`LAB_18H_V1_V2_V3_CONVEX_18H.md`](./LAB_18H_V1_V2_V3_CONVEX_18H.md) | Offline 18h-Floor Comparative Lab (`V1@18h`, `V2@18h`, `V3@18h`, `V2-Convex18` vs `V1/V2/V3@24h` & `V2-Convex12` on `18.05h` snapshot + `72h` synthetic continuation, Block A `GROSS_50_HWM` vs Block B `NET_50_50 + Carve-Out`, Rust-parity `V3` Guards 1 & 2, Maker `0/50/100%` & `entry_freeze` sensitivity, `drift_e8 == 0`) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`LAB_INTEGRATED_V41_MASTER_18H.md`](./LAB_INTEGRATED_V41_MASTER_18H.md) | Offline Integrated Master Ablation Lab V4.1 (`18.05h` real + `72h` synthetic continuation, exact `i128 E8` `drift_e8 == 0`, 5 layers: `g_sweet` sin rebote N + `M3_Ref`, `P3` Anti-Liq + LOSO, `ELASTIC_POST_LIQ_LOCK Q0..Q3`, `Baby Immunity <30m/-250bp` + `NET_50_50 + Carve-Out` + `V1/V2/V2-Convex18/24`, Ladder `L0->L4` sin doble conteo, `8/8 --self-test` y protocolo OOS `72h`) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`AUDIT_V4_22H_PRE_UNLOCK.md`](./AUDIT_V4_22H_PRE_UNLOCK.md) | Forensic 22h Cutoff (`22.5836 h`, `p = 1355`) & Pre-Unlock `24.00 h` Radiography (`18.05h -> 22.58h` delta, `+16` new catastrophic events, `BreakevenDecay @ 8h` audit, live `18.00..22.58h` window, OOS stability of Layers 0–5, `T-1.42h` `Cycle` pre-unlock map, `+5.05s` live-copy skew disclosure, `0` src diff) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`AUDIT_V4_29H_POST_UNLOCK.md`](./AUDIT_V4_29H_POST_UNLOCK.md) | Forensic Post-Unlock `24.00 h` Audit (`29.5003 h`, `p = 1770`), `08:23 CLT` (`11:23 UTC`) Shot-Drought Autopsy, Exact `E8` `L0 <-> latest_state.json` Reconciliation (`residual_e8 = 0`), `22.58h -> 29.50h` Delta (`+28` catastrophic events), Live `WATCHING` & `G <= 0` Deadlock Audit (`V1==V2==V3`), and OOS Stability of Layers `L0..L4` (`0` src diff) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`LAB_WIN_UPSIDE_29H.md`](./LAB_WIN_UPSIDE_29H.md) | Deep Mathematical `$/WIN` & `net_bps/WIN` Upside Lab (`29.50 h` sealed, `14,828` / `7,718` canonical TPs, `Train 0..18.05h -> OOS 18.05..29.50h` + `LOSO`), 4-Brake Compression Radiography, Causal Post-TP Drift Map (`K_lab = 266`, `t_crit_cum = 4.3006`), Static Maker Cap `S2_ENT_SP_+8`, Zero-Zombie Protected Runner `[-5,+15]` (`ZZ_GATE=ON`), Exact `i128 E8` `s_clip` vs `84` Catastrophes (`drift_e8 == 0`), `fill_ratio` Taker Paradox, `7/7 --self-test` (`0` src diff) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`AUDIT_V3_CROSS_FINDINGS_ON_V4.md`](./AUDIT_V3_CROSS_FINDINGS_ON_V4.md) | Read-only Cross-Audit of V3 (`47.80 h`) forensic findings on V4 (`HEAD f73f35b`, `audit_v4_29h/` `29.5003 h`, `audit_v4_18h/`): `Some(si)` -> `b_si` fix + VWAP partial-exit `ref_px_e8` artifact (`0` `>2,000 bps`, `0%` `TakeProfitSv` corruption), `8/8` frozen-script indemnity matrix, `89.78% echo_zero` & `feeder_status == 0` streaming `O(1)` audit, `EXTRA_6 -> STANDARD_12` spillover (`8.58x` `slot_cap`, `-35.02%/-37.55%` `S12` trades), Glosten-Milgrom & `M3_Ref` dedup (`NO-GO` freeze), V4.1 `M_cum = 327` (`t_crit = 4.170`) checklist (`6/6 --self-test`, `0` src diff) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`AUDIT_V3_51H_TRANSFER_TO_V41.md`](./AUDIT_V3_51H_TRANSFER_TO_V41.md) | Read-only Transfer Audit of V3 V1.3.1 (`51.07 h`, `pulse_seq = 3064`, `5` arms x `5` tiers `64/200/500/1000/2000`) -> V4.1 (`[PRE_V4_IND_16.4H]` vs `[OVERLAP_V4_34.6H]` vs `[FULL_V3_51.1H]`): `Tier200`/`Tier1000` scale radiography + `Tier100` interpolation, exact `i128 E8` `M3_Cycle` (`V1..V3/Theta0_Cong` + `G_min = 1.5%` zero-block proof + `90.6%` TP `Baby Immunity` in `STANDARD_12`), `sig60 {60..150}` + spreadless quarantine (`LOSO Ex-ED/RV` & `[NON_TRANSFERABLE_TO_CYCLE]` boundary), and `M4` `(n_S12, n_E6)` occupancy / counterfactual `E6_cap {3,4,5}` (`7/7 --self-test`, `drift_e8 == 0`, `0` src diff) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`GATE_V4_38H_PRE_V41.md`](./GATE_V4_38H_PRE_V41.md) | Final Offline Gate on clean V4.0 EOF snapshot (`37.9005 h` op / `37.9129 h` EOF, `pulse_seq = 2274`, `drift_e8 == 0`, `max_eof_resid_e8 == 0`, `0%` `TakeProfitSv` markout corruption): `9 x 3` EOF closing table (`25` canonical Liqs, `835/835m` deadlock solved `0/835m` by `Liq-Debt Carve-Out`), Decision #1 (`V3` ELIMINATED, `V1/V2` survive + `M3_Cycle` exact `E8`), Decision #2 (`sig60 <= 120` `GO_V41` [alt `180`], `Q_FIX_{1,2,4}h` `NO_GO`, `E6_cap {3,4,5}` `NO_GO`), Decision #3 (`Pess_Zombie` + `Pess_BB` -> `TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE` + `Baby Immunity <30m/-250bp` `GO_V41`), 10-row Frozen V4.1 Spec, `7/7 --self-test`, dual-run `SHA-256` (`0` src diff) | `VORTEX-ALFA-4` (`main`, Offline Research) |
| [`PHASE_V41_A_CHASSIS_VAULT_REPORT.md`](./PHASE_V41_A_CHASSIS_VAULT_REPORT.md) | Forensic V4.1-A Hardened Rust Chassis & Zero-Alloc Vault Report (`55` `.rs` / `10,395` L, `MAX_SRC = 348`, `MAX_V41A = 343`): Patches `1–5` (`resolved_si` `24`-sym, `last_exit_px_e8` vs VWAP, per-fill `FillMkt` + `b_lpx`, `echo_zero` + `qa_logged`, `TradeMarkoutQueue` in-place `shrink_to(256)` + pulse/EOF `BufWriter` + `Cycle` `compound_e8`/`effective_clip_e8` + `FeederStatus`), Block 2A `post_close_update` (`96 B/slot`, `4.50 MiB` heap-only, `0` hot-path allocs, `+15..300s` + barriers `p8`/`m5_p15`/`m8_p15`), Block 2B `mid_e8` `100%` causal in `regime_1m.jsonl`, `76/76` Rust (`13` suites) + `42/42` Python + handoff V4.1-B (`M_cum = 327`) | `VORTEX-ALFA-4` (`main`, Phase V4.1-A) |
| [`PHASE_V41_B_CYCLE_ENGINE_REPORT.md`](./PHASE_V41_B_CYCLE_ENGINE_REPORT.md) | Forensic V4.1-B CycleFlush Engine & `9 x 4 = 36` Matrix Report (`56` `.rs` / `10,360` L, `MAX_SRC = 348`, `MAX_V41B = 346`): total `V3` purge (`2`-state FSM `Locked24h`/`Watching`, `0` `entry_freeze`), `M3CycleV1/V2` on `STANDARD_12`, `NET_50_50 + Liq-Debt Carve-Out` (`i128 E8`, `drift_e8 == 0`), `Baby Immunity` (`<30m & >-250bp`), `sigma_60s <= 120.0 bps` (`VolCap` on `6` Cycle arms only, `3` Ref frozen), uniform `Tier100/200/1000/2000` naming, `8` V4.1 diffs, `M_cum = 327` (`t_crit = 4.1691`), `84/84` Rust (`14` suites) & handoff V4.1-C | `VORTEX-ALFA-4` (`main`, Phase V4.1-B) |
| [`PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md`](./PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md) | Final Pre-Deployment V4.1-C Satellite RAM-Bounded Refactor, Telegram `Tier100` (`--heartbeat-secs 0` no summary), `deploy/v4/` (`sniper-tokio-4`) & Gate 1–3 (`84/84` Rust `14` suites, `42/42` Python, `--self-test`, `certify_v4_e2e.py --full` Cert A/B/C) Certificate (`0` bytes core diff) | `VORTEX-ALFA-4.1` (`main`, Phase V4.1-C) |
| [`AUDIT_V41_14H_FORENSIC_REPORT.md`](./AUDIT_V41_14H_FORENSIC_REPORT.md) | Read-only Offline Forensic Audit of Live V4.1 `14.28 h` (`p=857`, `36` portfolios, `5,667` `post_close_update`, `0` src diff): `drift_e8 == 0` (`36/36` live `residual_e8 == 0`, `0%` VWAP artifact, `100%` `mid_e8`/PCU, `4` benign feeder reconnects), Tick-a-Tick WIN ceiling falsification (`MANTENER TP_ESTANDAR`, `Ex-ED/RV` `+120.70 -> +31.50 bp`, max `t_nw = +2.37` vs `t_crit = 4.1691`), `EDENUSDT` Liq/`AntiStub`/`VolCap <= 120` autopsy + causal `mid_e8` (`sigma_1h` / `range_60m`) counterfactuals, `24.00 h` projection (`DEJAR CORRER`, `8/8 --self-test`, dual-run `SHA-256`) | `VORTEX-ALFA-4.1` (`main`, Offline Audit) |
| [`LAB_V42_ANTILIQ_QUARANTINE_REPORT.md`](./LAB_V42_ANTILIQ_QUARANTINE_REPORT.md) | Offline Cross-Dataset Anti-Liq & Dual Quarantine Lab (`A38H` `37.90h` <-> `B14H` `14.28h`, `0` src diff, `0` blacklists, strict `ts_obs < entry_ts_ns`, `B0 -> B1` normalization): `25` post-`B1` leaks (`96.0%` precursor vs calm swans), `391` configs across `F1` (`M_tau`, `sigma_1h_RMS`, `EWMA`, `Hyst`), `F2` (`POST_LIQ BOTH/ASYM`, `DUAL_TRIGGER`, `PROACTIVE_MID_STORM` / Bachelier-Levy), `F3` (`AntiStub 150/250/350bp` + coupled `POST_LIQ`), `F4` Pareto + frozen `A<->B` cross-val + LOSO + `1,000`-block bootstrap (`7/391` pass all 5 constraints — `AntiStub` only; `F1`/`F2` falsified on `A38H`, `10/10 --self-test`, dual-run `SHA-256`) | `VORTEX-ALFA-4.1` (`main`, Offline V4.2 Lab) |
| [`LAB_V42_FRONTIER_TOXICITY_REPORT.md`](./LAB_V42_FRONTIER_TOXICITY_REPORT.md) | Offline Frontier Anti-Liq & Adaptive Quarantine Lab (`A38H` `37.90h` <-> `B18H` `18.82h` [`~56.7h`], `0` src diff, `0` blacklists, strict `ts_obs < eval_ts_ns`): Bloque 0 `10`-feature `ROC/PR-AUC` separability & `B14H->B18H` delta, `33` configs (`<=36`) across `F1` (`Psi_book`/dislocation), `F2` (Shiryaev-Roberts `PRE`/`DUAL`), `F3` (endogenous multivariable Hawkes `BOTH`/`ASYM`), `F4` (`Lo-MacKinlay VR_30m` ballistic + `Confluence 2-of-3` + `Two-Stage Soft/Hard` w/ `0.50x` clip-throttling `MaxDD`/Calmar audit), `F5` (`AntiStub 350bp` + blind `A38H` top picks): `0/32` frontier/combo pass all 5 constraints -> **`FALSADO`** (`F5.0_AntiStub(350bp)_SOLO` sole survivor `+$35.18`; `F4.1_VR_Ballistic` closest `+$7.47`/`+$201.90` `p_placebo=0.0140`), `500x` symbol-permutation placebo, `1,000`-block bootstrap, `12/12 --self-test`, dual-run `SHA-256` | `VORTEX-ALFA-4.1` (`main`, Offline V4.2 Frontier Lab) |
| [`LAB_EDEN_77H_ANATOMY_EXPLOIT_REPORT.md`](./LAB_EDEN_77H_ANATOMY_EXPLOIT_REPORT.md) | Offline 77.33h `EDENUSDT` Autopsy & 3-Axis Causal Exploit Lab (`V3_77H` `77.33h` + `V3_ONLY` `20.62h` OOS + `V40_38H` `37.90h` + `V41_18H` `18.82h`, strict clock dedup, `0` src diff, `0` blacklists, anti-VWAP hygiene, `ts_obs < eval_ts_ns`): `N_macro=6` / `N_waves_independent=10` `>=19.45%` waves (`100%` Asia/London, `87.5%` 12h whip), `EDEN` structural capital destruction (`-$496.93` V3 / `-$150.93` V4.1), 24-feature `ROC/PR-AUC/KS` (`queue_abort`, `L1 fill_ratio`, `markout_15s/hold`, `funding`), 12-rule Axis A (`A2.4_Geom_4h_72_45` `0%` Ex-ED/RV sac; `A5 VR_Ballistic` OOS falsified `-$12.87`), Axis B (`96.6%/100%` replay, `Cond_MAE1200_H60m` beats `Hold_5x` across all 4 splits; `Blind_-9.45%` falsified), Axis C Momentum Flip falsified (`0/108` vs `t_crit=4.1691`), `12/12 --self-test`, dual-run `SHA-256` | `VORTEX-ALFA-4.1` (`main`, Offline 77h Lab) |
| [`AUDIT_V41_21H_DECISION_V3_REPORT.md`](./AUDIT_V41_21H_DECISION_V3_REPORT.md) | Pre-Unlock `21.90 h` Forensic Audit & `V3` Architecture Decision Lab (`V41_21H` `21.9004 h`, `p=1314`, crossed w/ `V41_18H`/`V40_38H`/`V3_77H` across `79.7763 h` 5-seg dedup, `0` src diff, `0` blacklists): `drift_e8=0`, `36/36` `residual_e8=0`, `mid_e8=100%`, `V1==V2`, `1` canonical new Liq (`M4 Tier100/200 EDEN -$6.56/-$13.12`), `24/24` Cycle viability (`Carve-Out` prevents `6/24` deadlocks -> `24/24 G_c>0`, `0/24` flush @ `24h` [`r_c=58.9–93.7%`], `M4 T100/200` `50.7–84.9 h` debt amort), head-to-head `V1` vs `V3-A..V3-E` (`V3-C/D/D2/E` & `V3-B` falsified; `V3-A` `+$187.76`/`+$407.13` MTM vs `-$75.36` `V40` -> **`DEJAR CORRER V4.1 SIN REINICIAR`**), `M_cum_live=327`, `12/12 --self-test`, dual-run `SHA-256` | `VORTEX-ALFA-4.1` (`main`, Pre-Unlock Audit) |
| [`LAB_V42_V3_DESIGN_CERT_REPORT.md`](./LAB_V42_V3_DESIGN_CERT_REPORT.md) | Official `24.00 h` Unlock Certification (`V41_24H` `24.2338 h`, `p=1454`, `LOCKED_24H->WATCHING` `24/24`, `36/36` `residual_e8=0`, `drift_e8=0`, `mid_e8=100%`, `0` new Liqs/Emgs, `+6` PruneAntiStub) & `V3` Design Cert across `82.1180 h` 5-seg dedup (`overlap_ns=0`, `0` src diff, `0` blacklists): empirical Stub & Wounded Zombie censuses, `K_lab=14` `i128 E8` (`M_cum=330->344`) -> **`GO_IMPLEMENT_V3` (`V3_HYPER_1200`)** (`+$66.60`, `21` LqAv, `0.081%` Sac, `CI=[+$20.53, +$128.03]`, `t_NW=+2.34 < t_crit=4.1712/4.1806`), `13/14` rules `FALSADO` (`V3_CORE_350`, `V3_HYPER_1723`, `V3_UNCOND`, `*_T15`, `V3_BE_*`, `STUB_CD_300S`, `+BE`), `CycleFlush V3` `drift_e8=0` (`0` deadlocks), `12/12 --self-test`, Rust blueprint | `VORTEX-ALFA-4.1` -> `V4.2` Design Cert (`main`) |
| [`LAB_V42_V4_UNITPRUNE_LAB1_REPORT.md`](./LAB_V42_V4_UNITPRUNE_LAB1_REPORT.md) | Offline `V4` UnitPrune + Payback Lock Lab 1 (`V41_26H` `26.0505 h`, `p=1563`, `36/36` `residual_e8=0`, `drift_e8=0`, `mid_e8=100%`, `0` new Liqs/Flushes, `+1` M1_Ref EMG, `+18` AntiStub) across `83.9347 h` 5-seg dedup (`overlap_ns=0`, `gap_ns=0`, `0` src diff, `0` blacklists): Mature Zombies (`8.6%->0.0%` @ `>=8h`, `3,891.83 h`), `51` Liqs (`18 >=8h`), congestion `M1=84.31%/M4=74.31%` vs `M3=4.71%`, `22`-arm `i128 E8` (`NoVault` `vault_locked_e8=0`, `M_cum=344->364`, `t_crit=4.1935`), `V4_A24_CF_NOVLT` (`+$63.45` FC/`+$46.03` CP, `13` Liqs, `Ex-ED/RV=+$10.36`, `M3=+$0.00`) beats `V4_FULL_CAP5/CAP6` (`+$30.36/+$32.43` FC, `Ex-ED/RV=-$21.94/-$19.47`), Sub-block 3 `U_CAP5_M10` (`+$95.08` FC/`+$78.70` CP, `Ex-ED/RV=+$42.78`, `t_NW=+0.46`) & `U_CAP6_T12H` (`+$78.76` FC/`+$66.86` CP, `Ex-ED/RV=+$25.67`), `M3` UnitPrune `-$20.46..-48.38` -> **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`** (`UnitPrune` `M1/M4`-only, Lab 2 `m=1.0x × T_start=12h`), `12/12 --self-test`, dual-run `SHA-256` | `VORTEX-ALFA-4.1` -> `V4.2` UnitPrune Lab 1 (`main`, Offline Research) |
| [`LAB_V42_V1V2_HYPER1200_CERT_REPORT.md`](./LAB_V42_V1V2_HYPER1200_CERT_REPORT.md) | Offline Pre-Impl Cert `V1/V2 + V3_HYPER_1200` (`K_hyper=0`) & Empirical/CF `Baby Immunity` (`K_baby=4`, `M_cum=364->368`, `t_crit=4.1959`) across `86.0847 h` 5-seg dedup (`V40_38H_B1` `37.9006h` [`p=2274`] + `V41_28H` `28.2005h` [`p=1692`, `36/36` `residual_e8=0`, `drift=0`, `mid_cov=100%`, `V1==V2`, `watching_ok=24/24`, `theta=1500/1400bp`] + `V3_ONLY` `19.9836h`; `overlap_ns=0`, `gap_ns=0`, `0` src diff, `0` blacklists) + sep `V3_86H_FULL` (`86.0847h`): Rust B1 parity (`position_mtm_e8`, `PruneAntiStub->G_c`, HWM lock, `[0,30m)∩(30m,+∞)=∅`), `COMBINED_DEDUP_86H @ +5bps` (`M1+M4`: `+$65.86` FC/`+$67.81` CP, `19` LqAv, `52` Stubs, `0.109%` nBE Sac; ALL `3/3` splits > 0, `0.065%` nBE Sac, `M3` `+$0.50`/`0.00%` Sac, `Ex-ED/RV=+$12.04/+$12.47`, `Ex-EDEN=+$13.35`, `CI95%=[+$20.95, +$135.55]`, `t_NW=+2.14`, `C5=MATCH`), fails C1 strictly on `V3_86H_FULL` CP (`M1+M4`: `-$35.17` V1/`-$34.61` V2, `Tier1000` `-$85.64/-$81.02` flush shift) -> **`HOLD_V1V2`**; `Baby Immunity` `30..120m` (`P(TP)=81.85%..77.14%`, `0` spared liqs, `+$0.00/-$0.17` MTM fails Cond 1) -> **`KEEP_30M`**, `12/12 --self-test`, dual-run `SHA-256` | `VORTEX-ALFA-4.1` -> `V4.2` `V1/V2+Hyper1200` Cert (`main`, Offline Research) |
| [`v13_hivol_universe_ex_ante.json`](./v13_hivol_universe_ex_ante.json) | Frozen live ex-ante 5-gate `HIVOL_12` universe selection snapshot (`2026-12-09T23:50:25Z`, Bybit V5 Linear + Binance USDT-M, verified 1:1 by `tests/v13_prompt2_m1_hivol_tests.rs`) | Protected Ex-Ante Universe Fixture |
| [`v13_extra6_universe_ex_ante.json`](./v13_extra6_universe_ex_ante.json) | Frozen live ex-ante 5-gate Bybit-liquidity `EXTRA_6` snapshot (`2026-12-10T00:50:03Z`, `vol24h_byb` desc, `HIVOL_12` overlap, and `24`-symbol `union_all_universes` map, verified 1:1 by `tests/v13_prompt3_m4_18coins_tests.rs`) | Protected Ex-Ante Universe Fixture |
| [`PHASE_V42_1C_V1V2_HYPER1200_REPORT.md`](./PHASE_V42_1C_V1V2_HYPER1200_REPORT.md) | Forensic Phase 1C V4.2 Rust implementation certificate (`LOCAL ONLY` / `ZERO-DEPLOY` / 4 Leyes D): symmetric `V1/V2 + Hyper1200` (`HYPER1200_CAP_WOP_SCALED = 120_000` `i128` E8 across 6 Cycle arms `M1/M3/M4 x V1/V2`, 3 `Ref` controls frozen `None`, `compute_max_stub_cost_e8`, `KEEP_30M` `BABY_IMMUNITY_MAX_AGE_NS == 30m`, `PruneAntiStub -> G_c`), 5/5 `tests/hyper1200_v1v2_parity.rs` (`89/89` Rust across 15 suites), Gates 1–6 & handoff to Phase 2 Lab 2 | `VORTEX-ALFA-4.2` (`main`, Phase 1C) |
| [`LAB_V42_V3_FORTRESS_LAB2_REPORT.md`](./LAB_V42_V3_FORTRESS_LAB2_REPORT.md) | Offline Phase 2B Fortress-Serial Lab 2 (`M1+M4`, `M3=OFF` SCAR-LOCK, `_scale_record_e8` Compounded `IsolatedLiquidation` residual fix, `0` src diff) across `88.7181h` 5-seg dedup (`V40_38H_B1` `37.9006h` + `V41_30H` `30.8172h` [`p=1,849`, `36/36` `residual_e8=0`, `drift=0`, `mid_cov=100%`, `liqs_after_29.82h=0`, `3` real `M3` `CycleFlush` (`M3CycleV1/V2 T200` + `M3CycleV1 T1000`, `V2-V1=-$1.94`)] + `V3_ONLY` `20.0003h`; `overlap_ns=0`, `gap_ns=0`) + sep `V3_88H_FULL`: `18` arms (`4` Refs + `K_lab2=14`, `M_cum=368->382`, `t_crit=4.2044`), Eje 1 factorial (`pause_liq ON->OFF +$90.25 @8h`, `T_start 8h->12h -$96.38`, `4` BE rescues), Eje 2 `A2.4` `med_2h <= 60` (`V40` `+$20.25/+12.88`, `0` `V41` Liqs), Eje 3 autopsy (`3` extra `ZETAUSDT` Liqs) & Duel (`L2_E2_UP_REL60` `+$104.21` FC / `+$94.25` CP, `t_NW=+0.50`, `Ex-ED/RV=+$23.90` vs `L2_E2_CF_REL60` `+$89.73` FC / `+$80.60` CP) -> **`RETAIN_UNTIL_GATE_72H`**, `14/14 --self-test`, dual-run `SHA-256` | `VORTEX-ALFA-4.2` (`main`, Phase 2B Lab 2) |

---

## 2. The 4 Inviolable Laws (Leyes D)

1. **Law 1 — Zero Duplication / SSOT**: Canonical core modules (`stats.rs`, `normal_dist.rs`, `types.rs`, `error.rs`, `ledger.rs`, `fees.rs`) are immutable single sources of truth. All new statistical metrics reuse `welford_mean` and `newey_west` from `src/domain/stats.rs`.
2. **Law 2 — Zero Deviation**: `Cargo.toml` maintains strictly 3 dependencies (`thiserror = "2"`, `serde = "1"`, `serde_json = "1"`), `0` dev-dependencies. Zero asset-specific hacks or hardcoded calendar constants (`252.0` / `365.0`) exist on `main` (callers supply explicit `days_per_year > 0.0`). Workspace isolation is strict: peer workspaces are never touched and legacy ALFA-3 runtime/doc residues are purged.
3. **Law 3 — Zero Deluge**: Every `src/**/*.rs` file stays strictly `<= 350` lines after `cargo fmt --all` (`<= 250` lines for `volatility.rs` and `portfolio_metrics.rs`, `<= 180` lines for `cli.rs`).
4. **Law 4 — Zero Disguise**: `#![forbid(unsafe_code)]`, `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]`, zero `todo!()` / `unimplemented!()`, zero `#[allow(dead_code)]`, and 100% UTF-8 without BOM + LF-only line endings across all repository files.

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
│   ├── treasury.rs                 # Pure Option A+ i128 E8 treasury (HWM, Steps 1-3, SF 1.75%/3.50%, MTM sweep, drift == 0)
│   ├── cycle_flush_types.rs        # [V4] CycleFlushVariant (V1..V3), CyclePhase, G_min, V3 early gate, cross-multiplied ratios, 50%/r/(50%-r) settlement
│   ├── cycle_flush.rs              # [V4] CycleFlushState FSM (LOCKED_24H -> WATCHING -> ARMED -> EXECUTING_MAKER), sub-bps ramp (600_000), limbo_ns
│   ├── arms/                       # Isolated 9-arm modules behind ArmPolicy + SymbolMask(u64)
│   │   ├── mod.rs                  # SymbolMask(u64), EntryVeto, TpPlacementMode, ExitMode, ArmSpec, ArmPolicy (9 active arms), uses_emergency_pruning_2a_2b
│   │   ├── universes.rs            # ORACLE_SYMBOL, STANDARD_12, HIVOL_12, EXTRA_6, UNIVERSE_18, all_v13_tradeable_union
│   │   ├── common_layers.rs        # Shared Anti-LOSS SSOT (check_anti_loss_layers + is_imbalance_veto_v13)
│   │   ├── m1_anti_loss_sv.rs      # M1RefPolicy (M1_REF on HIVOL_12: M2SteroidsConfig + Option A+ + surgical pruning 0/1/2A/2B)
│   │   ├── m1_cycle_variants.rs    # [V4] M1CycleV1Policy..M1CycleV3Policy on HIVOL_12 (uses_treasury: false, CycleFlushV1..V3)
│   │   ├── m2_steroids_core.rs     # Reusable M2SteroidsConfig + green_opt helpers (standard_12/hivol_12/universe_18 + *_cycle presets)
│   │   ├── m3_sprt_bounded.rs      # M3RefPolicy (M3_REF on STANDARD_12: M2SteroidsConfig + Option A+ + pruning) & live MFE/MAE SprtTracker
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
│   ├── ablation_fifo.rs            # FifoDualClockEngine (dual-clock RTT wire queue, conservative L1 FIFO, cancel_all_for_symbol)
│   ├── ablation_forensics.rs       # ClosedTradeForensics, compute_entry_order, SpecRegistry, ingest_runner_event
│   ├── ablation_hooks.rs           # Execution hooks 1-3 (funding TP shift, close hardening, min clip)
│   ├── ablation_ledger.rs          # PortfolioLedger (i128 E8, Option A+ & CycleLedgerMeta HWM accounting, drift == 0)
│   ├── ablation_markout_queue.rs   # Bounded TradeMarkoutQueue (+1s/+5s/+15s/+60s) with EOF null drain
│   ├── ablation_metrics.rs         # RingQuantileBuffer, MarkoutTracker, AblationPulse, AblationSummary (8 V4 diffs, extract_tier_vault_fields)
│   ├── ablation_policy.rs          # [V4] Polymorphic ArmRuntime dispatching via &'static dyn ArmPolicy + CycleFlushController integration
│   ├── ablation_pruning.rs         # Surgical pruning (L2A/L2B gated by uses_emergency_pruning_2a_2b, L0 Anti-Stub & L1 Breakeven-Decay preserved for Cycle)
│   ├── ablation_pruning_state.rs   # Disjoint pruning state (stub tracker, global 15m L2B cooldown, [i64; 64] 30m L2A/Liq symbol cooldown)
│   ├── ablation_runner.rs          # [V4] AblationRunner (M_CUM_REF = 321, 9 arms, 9 vaults, 5x Liq cooldown on Cycle arms, CycleFlush dispatch)
│   ├── ablation_telemetry.rs       # OpenPositionView, LedgerClose, PartialExitAccum, and bounded-retry atomic JSON helpers
│   ├── ablation_vault.rs           # [V4] AblationVaultHub isolating 9 per-arm vaults (trades/events/regime_1m/summary + cycle_flush events)
│   ├── ablation_vault_accums.rs    # Streaming FillRatioAccum & SymbolTradeAccum extracted for Law 3 headroom
│   ├── ablation_vault_summary.rs   # VaultArmSummary, VaultTreasuryTierSummary (incl. cycle_flush), sweep_arm_and_log, build_pulse_from_arms
│   └── ablation_vault_types.rs     # Serializable schema structs (incl. VaultEventRecord::CycleFlush & VaultRegimeTier.cycle_flush)
├── infrastructure/
│   ├── mod.rs                      # Extension point for data adapters/codecs
│   └── live_ndjson_reader.rs       # Streaming O(1)-RAM buffered NDJSON reader
└── interfaces/
    ├── mod.rs
    ├── cli.rs                      # Base CLI helpers + chassis-info + paper-live-ablation dispatch
    └── cli_paper_live.rs           # CLI subcommand paper-live-ablation (--tiers, --vault-dir, JSONL/summary sinks)
tests/
├── adversarial_math_tests.rs       # Closed-form hand-verified tests for Normal, Stats, Fees, GK/EWMA, EquityMetrics, LW, Neff (11 tests)
├── edge_cases_and_drift_tests.rs   # Non-finite guards, zero-variance/bounds, i128 10k-trade zero-drift, chassis-info E2E (6 tests)
├── paper_live_ablation_tests.rs    # Causal ablation falsification suite T1–T12 adapted to V4 (9 arms, M_cum_ref=321, drift == 0; 12 tests)
├── v13_foundation_isolation_tests.rs # SymbolMask(u64) bounds/overflow, disjoint 9-arm ArmPolicy isolation, M4 18-pair readiness (3 tests)
├── v13_prompt0_infra_tests.rs      # Multi-tier scaling, isolated 9-arm vaults (0 cross-contamination), and 3 execution hooks (3 tests)
├── v13_prompt1_m3_treasury_tests.rs # Option A+ waterfall/HWM (1.75%/3.50%), pruning Levels 0/1/2, C01 + loose cap, M3Ref parity (4 tests)
├── v13_prompt2_m1_hivol_tests.rs   # Ex-ante HIVOL_12 invariants, per-universe SymbolMask isolation, M1Ref core/Option A+ (4 tests)
├── v13_prompt3_m4_18coins_tests.rs # Ex-ante EXTRA_6/UNIVERSE_18 invariants, M4Ref isolation & causal diffs (4 tests)
├── v13_1_survival_hotfix_tests.rs  # 6 adversarial survival tests: 5-tier unconditional L2A, dual L2A, L2B locks, 30m cooldown, AntiStub, SF 3.50%
├── v13_1_redteam_edge_tests.rs     # 5 Red-Team tests: Flash-Gap liquidation precedence, 4ms RTT race, Short->Long cooldown, hourly funding, Release deficit
├── v4_cycle_flush_tests.rs         # [V4] 5 deterministic Cycle-Flush tests: closed-form theta/1500m ramp, <30m reds/green/0-red, 4-cycle HWM, 72h limbo, 9x3x24 E2E
└── v4_redteam_edge_tests.rs        # [V4] 5 Red-Team V4 tests: L2A/2B exclusion on Cycle vs Ref, 5x Liq + 30m cooldown, L0/L1 preservation, V3 FSM + 30s Maker->Taker, pathological guards
scripts/
├── live_feeder_bybit.py            # Pure-stdlib Bybit/Binance WS public market feeder -> NDJSON (`v4`/`v13` 24-sym / `v12` 13-sym / `--symbols`, `VORTEX-ALFA-4/4.0-LiveFeeder`, 10-topic chunking, `feeder_status`, C03; 1,493 L)
├── run_pilot_15m.ps1               # Windows PowerShell 5.1 15-minute V4.1 live pilot launcher (`--tiers 100,200,1000,2000`, `:8794`; 58 L)
├── vortex_alfa4_telegram.py        # [V4.1-TG] Pure-stdlib anti-spam Telegram notifier (9 vaults, `--tiers Tier100 --heartbeat-secs 0` no summary by default, `CycleFlushV1/V2`, `LiqDebt acum`, `$100->$150` anti-double-count, O(1) JSONL tail, `--self-test`; 1,843 L)
├── vortex_paper_ablation_web.py    # [V4.1] Modular 9-vault Web Observatory CLI facade (`127.0.0.1:8794`, `BoundedThreadingHTTPServer` max_workers=8, `--vault-dir`, `--offline-klines`, plus C02 `PilotStateStore` 12-Ref retrocompat; 392 L)
├── web_observatory/                # [V4.1] 9-module pure-stdlib 9-vault observatory (3,691 lines total, zero CDNs, bounded RAM, strict no-ALL HTTP 400)
│   ├── __init__.py                 # Strict V4.1 metadata (`M_CUM_V4=327`, `T_CRIT_V4=4.1691`), 9 arms (`M3CycleV1/V2` incl., V3 purged), 4 tiers (`Tier100..2000`), strict resolvers (143 L)
│   ├── goal_metrics.py             # Observational Tier100 `$100 -> $150` (+50.00%) tracker across 9 arms, `compress_compact_series` (<=300 pts), ETA & `cycle_flush` vault read (225 L)
│   ├── vault_store.py              # Thread-safe bounded-RAM 9-vault `VaultObservatoryStore` (256 KiB `_JsonlTail`, `__slots__`, `sys.intern`, caps 2000/1000/1500/240, discards `queue_abort`/`post_close_update` keeping summaries), 36p/32d, `feeder_health`, `post_close_summary`, `mid_e8_coverage` (1,162 L)
│   ├── klines_cache.py             # Thread-safe 128-entry LRU Bybit V5 OHLC kline cache (`VORTEX-ALFA-4.1/4.1`) + 1 MiB streaming `_iter_jsonl_tail`/`mid_e8` offline fallback (`15.0 s` TTL) + overlays (278 L)
│   ├── http_server.py              # `make_observatory_handler` strict REST/HTML router (`/`, `/legacy`, `/health`, `/api/status` 2.0s TTL + `stat` invalidation, `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades`; 302 L)
│   ├── ui_styles.py                # Self-contained dark-mode CSS (`.b-cyc`, `.b-v2`, `.time-panel`, `.hm-table` 9x4 cells, sticky headers, accessible tabs; 203 L)
│   ├── ui_charts_js.py             # Pure HTML5 `<canvas>` engine (OHLC + ENTRY/TP/SL/LIQ 5x, FIFO capacity, 9-arm `$100->$150` curves; 371 L)
│   ├── ui_app_js.py                # Vanilla JS controllers (`APP_JS`, `COMMON_JS`, `LEGACY_JS`) for 5-tab V4.1 observatory (`/`, `168h` bar, enriched 9x4 matrix, `upnlVsNetInfo`) and `/legacy` (622 L)
│   └── ui_templates.py             # Standalone offline HTML5 templates (`render_dashboard_html`, `render_legacy_html`) with `168h` bar, top 9x4 matrix, 9 V4.1 arms, 4 tiers, `vol_cap`, `cycle_flush` filter (385 L)
├── research/
│   ├── audit_v4_14h_v41_feasibility.py # Offline deterministic 15.66h forensic audit & V4.1 feasibility script (pure stdlib, 0 network)
│   ├── lab_v2_convex12_first_pass.py   # Offline exact-E8 V2-Convex12 first-pass lab (15.67h empirical + 72h synthetic, `--self-test`, 0 network)
│   └── test_liq_predictor_offline.py   # Offline causal LIQ_HAZARD_DIR benchmark, Bachelier-Levy audit, LOSO & `--self-test` suite (pure stdlib, 0 network)
└── tools/
    ├── README.md                   # Clean workspace & VORTEX-ALFA-4.1 scripts/deploy inventory (50 L)
    ├── certify_v4_e2e.py           # [V4.1-FINAL] Pre-deployment Anti-Cross (V3 & V4.0 purge), 4 Leyes D, Live 24-sym Smoke (180s), Web RSS (<160 MiB), Telegram Tier100, Chaos 1–4 & `git archive` certifier (959 L)
    ├── record_raw_tape.py          # Pure-stdlib local raw NDJSON(.gz) tape recorder + `--universe v4/v13/v12` / `--symbols` forwarding + manifest + `--verify` (825 L)
    ├── select_v13_universe.py      # Pure-stdlib ex-ante 5-gate universe selector (`--mode hivol`/`extra6`, `--offline-fixture`; 591 L)
    ├── test_py_c02_c03_fixes.py    # Offline stdlib unittest + Rust NDJSON E2E contract tests for V4.1 `PilotStateStore` (`M_cum_ref=327`, `vol_cap`) & C03 (669 L)
    ├── test_record_raw_tape.py     # Offline stdlib unittest suite for record_raw_tape.py (0 network calls; 522 L)
    ├── test_select_v13_universe.py # Offline stdlib unittest suite for select_v13_universe.py (0 network calls; 397 L)
    ├── test_v4_integration.py      # [V4.1] Offline unittest + Release E2E suite (24-sym `v4`/`v13` parity, 10-topic Bybit, `deploy/v4/` V4.1 checks, 0 secrets/V3/V4.0 tokens, 9x4=36 E2E; 876 L)
    ├── test_v4_telegram.py         # [V4.1-TG] Offline stdlib unittest suite for `vortex_alfa4_telegram.py` (`9` tests, `0` network calls; 1,606 L)
    └── test_v4_web_observatory.py  # [V4.1] Offline HTTP `ThreadingHTTPServer` + `tracemalloc` bounded-RAM (`<25 MiB`) + `2.0s` TTL cache + `vortex-alfa` 24-sym E2E QA suite for `:8794` (1,066 L)
deploy/
└── v4/                             # [V4.1] Single-shot 168h deployment pack for `sniper-tokio-4` (578 lines total across 6 files)
    ├── install_v4_tokio.sh         # Idempotent 168h installer (`-j 1` release build, NTP, >= 5 GiB, `.env` mode 600 check, 3 systemd units without enable, `--dry-run`; 314 L)
    ├── run_v4_168h.sh              # FIFO pipeline wrapper (`feeder --universe v4` -> `vortex-alfa --tiers 100,200,1000,2000 --vault-dir data_local/vault_v4_168h --out-jsonl /dev/null`, no `--trades-jsonl`; 126 L)
    ├── run_v4_web.sh               # Loopback Web Observatory wrapper (`127.0.0.1:8794`, conditional `--vault-dir` check via `--help`; 45 L)
    ├── vortex-alfa4-168h.service   # Single-shot 168h systemd service (`36 Portfolios, 9 Vaults`, `Restart=no`, `640M`/`1024M`, `KillMode=mixed`, `KillSignal=SIGINT`, `TimeoutStopSec=30`; 31 L)
    ├── vortex-alfa4-tg.service     # [V4.1-TG] Dedicated anti-spam Telegram notifier (`--tiers Tier100 --heartbeat-secs 0` no summary, `EnvironmentFile=.../.env`, `96M`/`128M`, `Nice=15`, `IOSchedulingClass=idle`, `Restart=on-failure`; 30 L)
    └── vortex-alfa4-web.service    # Loopback Web Observatory service (`MALLOC_ARENA_MAX=2`, `MemoryHigh=160M`/`MemoryMax=256M`, `VORTEX_WEB_PORT=8794`, `VORTEX_VAULT_DIR=data_local/vault_v4_168h`, `ReadOnlyPaths=.../data_local`; 32 L)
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

Check chassis health, reserved global multiple-testing counter `M_cum_base = 170` (`t_crit_170 = 4.0175`), and run the 9-arm × 4-tier (`36` portfolios) V4.1 Cycle-Flush ablation (`M_cum_ref = 327`, `t_crit = 4.1691`):

```powershell
cargo run -- chassis-info
cargo run -- chassis-info --out chassis_info.json
```

---

## 6. Lab & Isolation Rules (`VORTEX-ALFA-4.1`)

`VORTEX-ALFA-4.1` (`main`) hosts the 9-arm (`M3Ref`, `M3CycleV1/V2`, `M1Ref`, `M1CycleV1/V2`, `M4Ref`, `M4CycleV1/V2`) × 4-tier (`Tier100`, `Tier200`, `Tier1000`, `Tier2000` = `36` portfolios) Cycle-Flush causal ablation lab (`DIAGNOSTIC_ABLATION_ONLY`, `M_cum_ref = 327`, `t_crit = 4.1691`) atop the sterile `v2.0-clean-core` hexagonal core (`M_cum_base = 170`, `t_crit_170 = 4.0175`), with zero ALFA-3 cross-contamination and full V4.1 E2E + RAM + Chaos certification recorded in [`PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md`](./PHASE_V41_C_SATELLITE_AND_CERT_REPORT.md) (building upon [`PHASE_V41_B_CYCLE_ENGINE_REPORT.md`](./PHASE_V41_B_CYCLE_ENGINE_REPORT.md) and [`PHASE_V4_FINAL_CERTIFICATION_REPORT.md`](./PHASE_V4_FINAL_CERTIFICATION_REPORT.md)):

1. **Strict Hexagonal Boundaries & 4 Laws D**: All production code stays within `src/domain/`, `src/application/`, `src/infrastructure/`, and `src/interfaces/` (`56` `.rs` / `10,360` lines, `<= 350` lines/file, `3` Cargo deps, zero `unsafe`/`unwrap`/`expect`/`panic!`, zero `#[allow(dead_code)]`, `84/84` Rust tests across `14` suites, 100% UTF-8 no-BOM + LF-only).
2. **Multiple-Testing Accounting**: Account all cumulative Cycle-Flush (`V1/V2`, incl. `M3CycleV1/V2`) and Ref hypotheses against `M_cum_ref = 327` (`t_crit_holm(327) = 4.1691`) atop the reserved `M_cum_base = 170` baseline (`t_crit_holm(170) = 4.0175`).
3. **Strict Workspace & Runtime Isolation**: Never cross-contaminate peer workspaces (`VORTEX-ALFA`, `VORTEX-ALFA-2`, `VORTEX-ALFA-3`) or re-introduce purged ALFA-3 components (`176.34.1.60`, `:8793`, `deploy/v13/`, `vortex-ablation-*`, `M0`/`M2`, `pilot168h_*`, `pilot72h_*`) or purged V4.0 tokens (`M1CycleV3`, `M4CycleV3`, `CycleFlushV3`, `ARMED`/`DISARMED`, `entry_freeze`, `Micro64`, `Tier500`, `Control2000`, `r_min_pct`). Preserve intact `data_local/audit_v4_*` directories.
4. **Disjoint Experimental Extensions**: Populate only designated hexagonal extension points (`src/domain/arms/`, `src/domain/signals/`, `src/application/`, `src/infrastructure/`, `src/interfaces/cli_*.rs`, `tests/`, `scripts/`, `deploy/v4/`), preserving canonical statistical/accounting core files (`stats.rs`, `normal_dist.rs`, `ledger.rs`, `fees.rs`, `treasury.rs`, `cycle_flush*.rs`, `ablation_cycle_flush.rs`, `ablation_fifo.rs`, `ablation_ledger.rs`, `ablation_post_close.rs`).
