# Forensic Technical Report — `exp/paper-live-ablation-64u` (V1.1)

> **Epistemic Classification**: `DIAGNOSTIC_ABLATION_ONLY` | **Branch**: `exp/paper-live-ablation-64u` (branched cleanly off `main` `v2.0-clean-core`) | **Multiple-Testing Accounting**: `m_cum_ref = 311` preserved (`M_cum_base = 170` on `main`, `t_crit_170 = 4.0175`) | **Execution Mode**: Read-only public market feeds (`$0.00`, zero API keys, zero live orders) | **Global Accounting Drift**: `0` satoshi (`0 E8`)

---

## 1. Inventory & Post-`cargo fmt` Line Counts

All code adheres strictly to hexagonal dependency direction (`Interfaces -> Application -> Domain <- Infrastructure`) and Law 3 (`<= 350` lines per `src/**/*.rs` file after `cargo fmt --all -- --check`, `src/interfaces/cli.rs <= 180` lines).

### 1.1 Created Rust Modules (`src/`)

| File | Layer | Role | Verified Lines | Limit |
|---|---|---|---:|---:|
| [`src/domain/signals/ablation_types.rs`](../src/domain/signals/ablation_types.rs) | Domain | Universe (`12` operable + `BTCUSDT`), `ArmId` (`M0`, `M1`, `M2GreenOptSv`/`M2_GREEN_OPT_SV`, `M3`), `CapitalTier` (`Micro64`/`Control2000`), `InstrumentSpecE8`, `LiveEvent`, `VetoLayer`, `ExitReason`, `ArmMetricsSnapshot` | 286 | `<= 290` / `350` |
| [`src/domain/signals/ablation_signals.rs`](../src/domain/signals/ablation_signals.rs) | Domain | `SignalEngine`, Gen 2 3-Factor (`OFI_L1`, `TFI_5s`, `L2_Geom`), causal Binance `EWMA_60s` oracle, `CausalHawkesState`, 3x friction gate, `BtcGlobalOracleState`, convex imbalance penalty | 340 | `<= 340` / `350` |
| [`src/domain/signals/ablation_exits.rs`](../src/domain/signals/ablation_exits.rs) | Domain | PFQI 2s persistence (`K_PERSIST_NS`), early queue abort (`M1`/`M3` + 5x stricter `should_abort_green_opt_queue`), `green_opt_entry_passes`, `green_opt_tp_bps`, M3 `SprtTracker`, dynamic anti-wick SL, `180s` timeout, convex MFE trailing, `1.5s` escape constant | 197 | `<= 280` / `350` |
| [`src/infrastructure/live_ndjson_reader.rs`](../src/infrastructure/live_ndjson_reader.rs) | Infrastructure | Streaming O(1)-RAM buffered NDJSON reader (`stdin` or path) with 4 KiB reusable line buffer and malformed-line isolation counter | 82 | `<= 220` / `350` |
| [`src/application/ablation_fifo.rs`](../src/application/ablation_fifo.rs) | Application | `FifoDualClockEngine` (dual-clock RTT wire queue, serial `Place`->`Cancel`/`Amend` barrier, conservative L1 shrink-only FIFO, strict resting `P_q` execution, post-only crossing guard) | 329 | `<= 330` / `350` |
| [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) | Application | `PortfolioLedger` (`i128 E8` checked accounting, VIP-0 ceil fees, funding settlement, 5x isolated liquidation with zero sibling contagion, full-position closed-trade counting via `accumulated_realized_net_e8`, EOF MTM close, `drift_e8 == 0`) | 340 | `<= 345` / `350` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Application | Bounded O(1)-RAM `RingQuantileBuffer` (4096 cap), `MarkoutTracker` (1s/5s/15s, 2048 cap), `AblationPulse`, `AblationSummary`, `diff_pair` (`M1-M0`, `M2-M1`, `M3-M1`, `M3-M2`) | 234 | `<= 280` / `350` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Application | `ArmRuntime` policy orchestration per arm/tier (unified single TP for `M2GreenOptSv`, L1 BBO entry, 5x stricter M2 queue abort, M3 SPRT/trailing/escape management, stale cancel, entry gating) | 325 | `<= 335` / `350` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Application | `AblationRunner` coordinating `SignalEngine` + 8 parallel `ArmRuntime`s, periodic `AblationPulse` emission, and `finish()` EOF MTM close (`m_cum_ref = 311`) | 256 | `<= 260` / `350` |
| [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) | Interfaces | CLI subcommand `paper-live-ablation` argument parsing, streaming pulse writer, summary JSON persistence, and human-readable console formatter | 178 | `<= 280` / `350` |

### 1.2 Modified Module Registries & CLI Dispatch (`git diff --name-only main`)

| File | Change Scope | Verified Lines | Limit |
|---|---|---:|---:|
| [`src/domain/signals/mod.rs`](../src/domain/signals/mod.rs) | Exports `ablation_exits`, `ablation_signals`, `ablation_types` | 3 | `<= 350` |
| [`src/infrastructure/mod.rs`](../src/infrastructure/mod.rs) | Exports `live_ndjson_reader` | 1 | `<= 350` |
| [`src/application/mod.rs`](../src/application/mod.rs) | Exports `ablation_fifo`, `ablation_ledger`, `ablation_metrics`, `ablation_policy`, `ablation_runner` | 5 | `<= 350` |
| [`src/interfaces/mod.rs`](../src/interfaces/mod.rs) | Exports `cli` and `cli_paper_live` | 2 | `<= 350` |
| [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) | Adds `paper-live-ablation` dispatch branch and usage line | 135 | `<= 180` |

### 1.3 Tests, Live Ops Scripts & Documentation

| File | Stack / Role | Verified Lines |
|---|---|---:|
| [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | Comprehensive falsification suite `T1`–`T11` (dual-clock FIFO, `i128` 1000-fill zero drift, multi-slot/BTC guard, `M2GreenOptSv` closed-form + full-position counting anti-WR-inflation, Hawkes, Binance EWMA60 + PFQI, M3 SPRT/escape, bit-for-bit causality, CLI E2E) | 1254 |
| [`scripts/live_feeder_bybit.py`](../scripts/live_feeder_bybit.py) | Pure Python 3 stdlib read-only public feeder (Bybit REST `instruments-info` + Bybit Linear WS v5 + Binance Futures `@bookTicker`/`@aggTrade` WS -> NDJSON) | 1179 |
| [`scripts/run_pilot_15m.ps1`](../scripts/run_pilot_15m.ps1) | Windows PowerShell 5.1 15-minute live pilot launcher (`python` feeder piped into `vortex-alfa.exe paper-live-ablation`, targeting `data_local/pilot_events.jsonl` and `data_local/pilot_summary.json`) | 51 |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | Pure Python 3 stdlib HTTP diagnostic dashboard bound strictly to `127.0.0.1:8793` (polls `/api/status` every 2s with incremental JSONL tailing; V1.1 `M2_GREEN_OPT_SV` labels) | 1255 |
| [`DOCS/EXP_PAPER_LIVE_ABLATION_64U_REPORT.md`](./EXP_PAPER_LIVE_ABLATION_64U_REPORT.md) | This forensic technical report (6 required sections, UTF-8 no-BOM, pure LF) | 306 |
| [`DOCS/INDEX.md`](./INDEX.md) | Chassis documentation registry updated with `exp/paper-live-ablation-64u` V1.1 and report link | 106 |

---

## 2. Mathematical Specification Traceability Table (`LaTeX -> archivo:linea`)

| Component | Exact Mathematical Specification (`LaTeX`) | Verified Implementation (`archivo:linea`) |
|---|---|---|
| **Universe, Arms & Tier Sizing** | 12 operable perpetuals + `BTCUSDT` oracle; 4 arms $\times$ 2 tiers ($W_0^{(64)}=\$64$, $W_0^{(2000)}=\$2{,}000$); clip $\rho = \frac{21}{64} = 32.8125\%$ ($C_{64}=\$21$, $C_{2000}=\$656.25$); leverage $L = 5\times$ isolated; $N_{\text{total}} \le 10$, $N_L \le 6$, $N_S \le 6$; liquidation at $r_{\text{liq}} = -1944.5\text{ bps} = -19.445\%$. | [`src/domain/signals/ablation_types.rs:L5-L81`](../src/domain/signals/ablation_types.rs#L5-L81) |
| **3-Factor Gen 2 Entry Score** | $\text{OFI}_{L1}$ (2s window BBO delta), $\text{TFI}_{5\text{s}}$ (5s signed volume ratio), $\text{L2}_{\text{Geom}} = \frac{\sum_{k=1}^5 2^{-(k-1)}(q^b_k - q^a_k)}{\sum_{k=1}^5 2^{-(k-1)}(q^b_k + q^a_k)}$; $\text{score}_{3f} = 0.40\,\text{OFI}_{L1} + 0.35\,\text{TFI}_{5\text{s}} + 0.25\,\text{L2}_{\text{Geom}}$; signal fires iff $\lvert\text{score}_{3f}\rvert \ge 0.35$ with $s = \operatorname{sgn}(\text{score}_{3f})$. | [`src/domain/signals/ablation_signals.rs:L8-L50`](../src/domain/signals/ablation_signals.rs#L8-L50), [`L163-L299`](../src/domain/signals/ablation_signals.rs#L163-L299) |
| **Layer 1: Binance Fair-Value Oracle** | Causal pre-update evaluation: $F_{\text{fair},t} = S^{\text{bin}}_t \exp(-\hat{b}_{t-1})$, $u_{\text{bps}} = 10^4 \ln(F_{\text{fair},t} / S^{\text{byb}}_t)$, followed by causal basis update $\hat{b}_t = (1-\lambda_t)\hat{b}_{t-1} + \lambda_t \ln(S^{\text{bin}}_t / S^{\text{byb}}_t)$ with $\lambda_t = 1 - e^{-\Delta t / 60\text{s}}$. Veto iff $s\cdot u_{\text{bps}} < -2.5$ or $s\cdot \text{TFI}^{\text{bin}}_{5\text{s}} < -0.25$ (or non-finite). | [`src/domain/signals/ablation_signals.rs:L13`](../src/domain/signals/ablation_signals.rs#L13), [`L152-L162`](../src/domain/signals/ablation_signals.rs#L152-L162), [`L323`](../src/domain/signals/ablation_signals.rs#L323) |
| **Layer 2: Causal $O(1)$ Adaptive Hawkes** | Baseline $\tau=120\text{s}$: $M_b \leftarrow M_b e^{-\Delta t/\tau}+1$, $I_b \leftarrow I_b e^{-\Delta t/\tau}+\tau(1-e^{-\Delta t/\tau})$, $\hat{\mu} = \max(M_b/\max(I_b,1), 10^{-6})$. Excitation ($\alpha=1.0, \beta=2.0\text{ s}^{-1}$): $R \leftarrow R e^{-\beta\Delta t}+1$, $R_s \leftarrow R_s e^{-\beta\Delta t}+s_{\text{tr}}$, $\eta_t = \frac{\alpha R}{\hat{\mu}+\alpha R}$ ($\eta_{\text{steady}} = \frac{\alpha}{\beta+\alpha} = \frac{1}{3}$). Veto iff $\eta_t \ge 0.65 \land \frac{d\eta}{dt} > 0 \land s\cdot R_s \le 0$; after $\ge 50\text{ms}$ idle, $\frac{d\eta}{dt} = -\beta \eta_t(1-\eta_t) < 0$ enables rebound. | [`src/domain/signals/ablation_signals.rs:L9-L12`](../src/domain/signals/ablation_signals.rs#L9-L12), [`L50-L90`](../src/domain/signals/ablation_signals.rs#L50-L90), [`L324`](../src/domain/signals/ablation_signals.rs#L324) |
| **Layer 3: Early Queue Abort & PFQI 2s (`M1`/`M3`)** | PFQI persistence gate: $\Delta t_{\text{rest}} \ge K_{\text{persist}} = 2.0\text{s}$ before amend/stale cancel. Queue abort triggers `OracleToxic` if $s\cdot u_{\text{bps}} < -2.5 \lor s\cdot\text{TFI}^{\text{bin}}_{5\text{s}} < -0.25$, or `AdverseQueueDepletion` if $\frac{q_{\text{ahead}}}{q_{\text{init}}} < 0.25 \land (s\cdot\text{OFI}_{L1} < -0.35 \lor s\cdot u_{\text{bps}} < -1.5)$. | [`src/domain/signals/ablation_exits.rs:L6`](../src/domain/signals/ablation_exits.rs#L6), [`L20-L49`](../src/domain/signals/ablation_exits.rs#L20-L49) (`ablation_policy.rs:L165-L212`, `ablation_fifo.rs:L275`) |
| **Layer 4: 3x Friction Gate** | $\text{spread}_{\text{bps}} = 2\cdot 10^4 \frac{P_a - P_b}{P_a + P_b} \le 10.0\text{ bps}$ and 1s-bucketed 60s volatility $\sigma_{60\text{s}} = 10^4 \sqrt{\frac{60}{\text{clamp}(\Delta T,1,60)}\sum_i (\ln\frac{m_i}{m_{i-1}})^2} \ge 12.0\text{ bps}$. | [`src/domain/signals/ablation_signals.rs:L14-L16`](../src/domain/signals/ablation_signals.rs#L14-L16), [`L218-L231`](../src/domain/signals/ablation_signals.rs#L218-L231), [`L325`](../src/domain/signals/ablation_signals.rs#L325) |
| **Layer 5: Multi-Slot, Convex Imbalance & BTC Guard** | Slot governance: $N_L+N_S < 10$, $N_L<6$, $N_S<6$, single slot/symbol. When $\lvert N_L - N_S\rvert \ge 3$ and entry widens imbalance, required score scales to $0.35\cdot\left(1 + 0.25(\lvert N_L-N_S\rvert - 2)\right)$. BTC Global Shield vetoes iff $s\cdot u_{\text{btc},10\text{s}} < -10.0\text{ bps}$ or $s\cdot \text{TFI}_{\text{btc},5\text{s}} < -0.70$. | [`src/domain/signals/ablation_signals.rs:L92-L137`](../src/domain/signals/ablation_signals.rs#L92-L137), [`L300-L333`](../src/domain/signals/ablation_signals.rs#L300-L333) |
| **V1.1 `M2GreenOptSv` (100% Optimized "Siempre Verde", L1 BBO)** | Preserves M1's 6 Anti-LOSS layers + strict positive entry (`green_opt_entry_passes`): $s\cdot u_{\text{bps}} \ge +1.0 \land s\cdot\text{TFI}^{\text{bin}}_{5\text{s}} \ge +0.10$ (`Oracle`) and $\lvert\text{score}_{3f}\rvert \ge 0.48$ (`Friction`). Strictly **L1 BBO** execution (`-2 bps` behind BBO refuted by Track 4). 5x stricter queue abort (`should_abort_green_opt_queue`): `OracleToxic` if $s\cdot u_{\text{bps}} < -0.5 \lor s\cdot\text{TFI}^{\text{bin}}_{5\text{s}} < -0.10$; `AdverseQueueDepletion` if $\frac{q_{\text{ahead}}}{q_{\text{init}}} < 0.40 \land (s\cdot\text{OFI}_{L1} < -0.15 \lor s\cdot u_{\text{bps}} < 0)$. Single 100% Maker PostOnly TP (0 SL, 0 timeout, 0 partial harvest): $\text{TP}_{\text{green}} = \operatorname{clamp}(0.60\,\sigma_{60\text{s}}, 10.0, 16.0)\text{ bps}$; extra entry fills replace unified TP for `p.qty_e8`. | [`src/domain/signals/ablation_exits.rs:L11-L15`](../src/domain/signals/ablation_exits.rs#L11-L15), [`L51-L107`](../src/domain/signals/ablation_exits.rs#L51-L107) (`ablation_policy.rs:L70-L85,L141-L152,L192-L201,L236-L243`) |
| **Layer 6: M3 Wald SPRT, Anti-Wick SL, `180s` Cap, Trailing & Escape** | SPRT: $\Lambda_t = \min\!\left(2.20,\; \Lambda_{t-1} + \frac{2.2}{\text{clamp}(\sigma_{60\text{s}},10,45)}\Delta r_t\right)$, abort if $\Lambda_t \le -2.20$ and trail inactive. Stop: $\text{SL}_{\text{dyn}} = \text{clamp}(2.5\sigma_{60\text{s}}, 18, 45)\text{ bps}$ with 2-tick / $500\text{ms}$ anti-wick filter (immediate at $-1.25\,\text{SL}_{\text{dyn}}$). Timeout $\tau_{\max}=180\text{s}$. Uncapped convex trail ($\text{MFE}>4.5\text{ bps}$): $\text{stop} = \max(4.5,\; \text{MFE} - (2.0 + 0.5\sqrt{\text{MFE}-4.5}))$. Exit timeout `ESCAPE_MAKER_TIMEOUT_NS = 1.5s` escalates Maker to `TakerClose`. | [`src/domain/signals/ablation_exits.rs:L7-L18`](../src/domain/signals/ablation_exits.rs#L7-L18), [`L109-L197`](../src/domain/signals/ablation_exits.rs#L109-L197) (`ablation_policy.rs:L117-L162`) |
| **Dual-Clock Wire Queue & Conservative L1 FIFO** | Commands release iff $t_{\text{recv}} \ge t_{0,\text{recv}} + \Delta_{\text{rtt}} \land t_{\text{exch}} \ge t_{0,\text{exch}} + \Delta_{\text{rtt}}$ with serial order barrier. Book updates shrink queue conservatively $q_{\text{ahead}}' = \min(q_{\text{ahead}}, d(P_q))$ (never decreases on replenish); fills execute strictly at resting $P_q$; crossing post-only orders rejected. | [`src/application/ablation_fifo.rs:L130-L329`](../src/application/ablation_fifo.rs#L130-L329) |
| **Exact `i128 E8` Accounting & Full-Position Trade Counting** | Zero-drift invariant $\text{drift}_{E8} = W_{E8} - (W_{0,E8} + G_{E8} - F_{E8} - \text{Fund}_{E8}) \equiv 0$; Bybit VIP-0 ceil fees ($2.0\text{ bps}$ Maker / $5.5\text{ bps}$ Taker); isolated 5x liquidation at $r \le -1944.5\text{ bps}$; partial exit fills settle `wallet_e8` & `accumulated_realized_net_e8` without incrementing `trades_closed`; `trades_closed += 1` & `wins`/`losses` finalize **only** at full close (`remaining_qty_e8 == 0`), liquidation, or EOF MTM, guaranteeing post-EOF $N_W\overline{w} + N_L\overline{l} \equiv \text{realized\_net}_{E8}/10^8$. | [`src/application/ablation_ledger.rs:L40-L340`](../src/application/ablation_ledger.rs#L40-L340) |

---

## 3. Causal & Anti-Illusion Audit

1. **Epistemic Classification & Hypothesis Accounting**:
   - All outputs emit `"classification": "DIAGNOSTIC_ABLATION_ONLY"` and `"m_cum_ref": 311` ([`src/application/ablation_runner.rs:L14,L237-L238`](../src/application/ablation_runner.rs#L14)).
   - The branch never overrides `GateVerdict` on `main` and preserves `M_cum_base = 170` (`t_crit_170 = 4.0175`) in [`src/interfaces/cli.rs:L12`](../src/interfaces/cli.rs#L12) cleanly.

2. **Dual-Clock Causality & In-Flight Vulnerability (`rtt_ms = 4.0`)**:
   - Every submitted `WireAction` (`Place`, `Cancel`, `Amend`, `TakerClose`) is stamped with dual clocks `(release_recv_ns, release_exch_ns) = (r_ns + 4_000_000, e_ns + 4_000_000)` in [`FifoDualClockEngine::submit`](../src/application/ablation_fifo.rs#L146-L157).
   - Release requires BOTH clocks to clear their deadlines (`r >= release_recv_ns && e >= release_exch_ns`), preventing wall-clock skew or exchange timestamp skew from granting zero-latency fills.
   - Cancels remain exposed to adverse selection while in flight (`in_flight_vulnerability` explicitly verified in `T1` at `6ms < 8ms`).

3. **Bit-for-Bit Zero Look-Ahead**:
   - `SignalEngine` evaluates `u_bps` at `t` using prior basis $\hat{b}_{t-1}$ *before* integrating the contemporaneous observation into $\hat{b}_t$ ([`ablation_signals.rs:L155-L160`](../src/domain/signals/ablation_signals.rs#L155-L160)).
   - `T9` confirms bit-for-bit JSON equality of `AblationPulse` streams and `EntrySignal` emissions across prefixes when future events contain an extreme 50% crash shock (`100 -> 50`).

4. **Anti-Illusion Proof: `Wallet` vs `Equity MTM` & Zombie Realization (60s Live Run)**:
   - Open positions distort closed-trade `win_rate` and `wallet` if an engine ignores unrealized mark-to-market losses (`uPnL`). In the real 60-second live capture ([`data_local/pilot60s_events.jsonl`](../data_local/pilot60s_events.jsonl) Pulse #2 at `events_processed = 142,553` vs [`data_local/pilot60s_summary.json`](../data_local/pilot60s_summary.json) post-EOF):
     - **`M0Gen2Sv [Micro64]`** reported in Pulse #2 `wallet = $63.9782` (`$63.97821215`, `6/6` closed wins = **`100.0%` win rate**), while simultaneously carrying **`10` open zombie slots (`6L/4S`)** with **`uPnL = -$0.3591`** (`-35,907,513 E8`) -> true `equity_mtm = $63.6191` (`6,361,913,702 E8`). Immediately afterward at EOF, `close_all_eof_mtm` liquidated all `10` zombies at live executable BBO with Taker VIP-0 fees (`5.5 bps`), collapsing `wallet` to **`$63.6191`** (`6,361,913,702 E8`), `win_rate` to **`37.5%` (`6W/10L`)**, and `realized_net` to **`-$0.3809`** — **0 satoshi discrepancy** between Pulse #2 `equity_mtm_e8` and post-EOF `wallet_e8`!
     - **`M0Gen2Sv [Control2000]`** exhibited the exact same anti-illusion reconciliation: Pulse #2 showed `wallet = $1998.9713` (`12W/0L = 100.0%` WR) with `10` zombies (`5L/5S`) at `uPnL = -$10.2687` -> `equity_mtm = $1988.7027`; post-EOF realized `wallet = $1988.7027` (`12W/10L = 54.55%` WR, `realized_net = -$11.2973`, exact 0 E8 gap).
     - **`M1AntiLossSv [Micro64]`** & **`M2AntiLossHarvestSv [Micro64]`**: Pulse #2 `wallet = $63.9892` (`2W/0L = 100.0%` WR) with `6` open zombies (`uPnL = -$0.0975`) -> `equity_mtm = $63.8917`; post-EOF `wallet = equity_mtm = $63.8917` (`2W/6L = 25.0%` WR, `realized_net = -$0.1083`).

5. **V1.1 Full-Position Trade Counting & Track 4 Microstructure Guard**:
   - **Anti-WR-Inflation Fix (`ablation_ledger.rs`)**: In the 15-minute V1.0 pilot, counting every partial exit fragment inflated `Control2000` `trades_closed` (`178` fragments vs ~17 real positions). V1.1 introduces `accumulated_realized_net_e8` on `OpenPosition`: partial exit fills update global `wallet_e8`, `cumulative_gross_pnl_e8`, `cumulative_fees_e8` (`drift_e8 == 0`) and accumulate pro-rata net into `accumulated_realized_net_e8` without incrementing `trades_closed` / `wins` / `losses`. Only full closure (`remaining_qty_e8 == 0`), isolated liquidation, or `close_all_eof_mtm` calls `close_position`, guaranteeing $(W\cdot \overline{w} + L\cdot \overline{l}) \equiv \text{realized\_net}_{E8}/10^8$ post-EOF (`0.0` USD discrepancy verified in `T11`, `T10`, and V1.1 60s smoke).
   - **Track 4 Refutation of `-2 bps` Behind BBO & `M2GreenOptSv` Schema Compatibility**: Placing Maker entries `-2 bps` behind BBO was refuted by Track 4 adverse-selection testing; `M2GreenOptSv` places entries strictly at **L1 BBO** behind the strict positive oracle gate ($s\cdot u_{\text{bps}} \ge +1.0 \land s\cdot \text{TFI}^{\text{bin}}_{5\text{s}} \ge +0.10$, $\lvert\text{score}_{3f}\rvert \ge 0.48$) and 5x stricter queue abort, exiting 100% via a single dynamic TP $\text{clamp}(0.60\,\sigma_{60\text{s}}, 10.0, 16.0)\text{ bps}$. `tranche_collapse_count` (`== 0`) and `skipped_min_notional_count` remain in `ArmMetricsSnapshot` for JSONL/web schema compatibility.

---

## 4. Compliance with the 4 Laws D

| Law | Requirement | Verified Evidence |
|---|---|---|
| **Law 1 — Zero Duplication / SSOT** | Zero edits to canonical frozen core (`Cargo.toml`, `src/lib.rs`, `src/main.rs`, `src/domain/{error,fees,ledger,normal_dist,portfolio_metrics,ports,stats,types,volatility}.rs`); reuse existing E8 types & fee math. | `git diff --name-only main` on frozen files returns **`[]`**. `ablation_ledger.rs` directly reuses `FeeSchedule::bybit_vip0()`, `leg_fee_e8`, `NotionalE8`, `PriceE8`, `QtyE8`, `Side`, `DomainError`, `SCALE_E8`, `BPS_PER_UNIT`; `cli_paper_live.rs` reuses `take_arg` & `write_json_pretty` from `src/interfaces/cli.rs`. |
| **Law 2 — Zero Deviation** | Strictly 3 dependencies in `Cargo.toml`; zero strategies on `main`; strict workspace & branch isolation. | `Cargo.toml` frozen at exact 3 crates (`thiserror`, `serde`, `serde_json`). Strategy/ablation logic is isolated to `exp/paper-live-ablation-64u`. Python scripts (`live_feeder_bybit.py`, `vortex_paper_ablation_web.py`) use **100% Python 3 stdlib** (`0` third-party packages). |
| **Law 3 — Zero Deluge** | All `src/**/*.rs` files `<= 350` lines after `cargo fmt`; `cli.rs <= 180` lines; `volatility.rs` & `portfolio_metrics.rs <= 250` lines; zero `#[rustfmt::skip]`; streaming O(1) RAM. | Max `src/` file is `348` lines (`src/domain/stats.rs`); max created file is `340` lines (`ablation_signals.rs`, `ablation_ledger.rs <= 345`); `cli.rs` is `135 <= 180`; line violations = **`[]`**; `rustfmt::skip` count = **`0`**. Bounded ring buffers (`4096`/`2048`) + 4 KiB streaming line buffer yielded `5.58 MiB` Peak Working Set RAM in V1.0 live measurement. |
| **Law 4 — Zero Disguise** | `#![forbid(unsafe_code)]`; `#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]`; zero `todo!`/`unimplemented!`; `drift_e8 == 0`; 100% UTF-8 no-BOM + pure LF (`\n`). | Pattern audit across `src/` found only the `#![forbid(unsafe_code)]` attribute declarations in `src/lib.rs:1` and `src/main.rs:1` (`0` unsafe blocks, `0` `.unwrap()`, `0` `.expect(`, `0` `panic!(`, `0` `todo!(`, `0` `unimplemented!(`). `global_max_abs_drift_e8 == 0` in T3, T10, T11, and V1.1 60s live smoke. Encoding audit violations = **`[]`**. |

---

## 5. Literal Blocking Gate Outputs, `T1`–`T11` Matrix & 60s Live Smoke Results (V1.1)

### 5.1 Blocking Gates 1–5 (Directly Observed)

| Gate | Command | Exact Observed Output / Result |
|---|---|---|
| **Gate 1 (`fmt`)** | `$env:CARGO_BUILD_JOBS = "2"; cargo fmt --all -- --check` | Exit code `0` |
| **Gate 2 (`clippy`)** | `$env:CARGO_BUILD_JOBS = "2"; cargo clippy --all-targets --all-features -- -D warnings` | Exit code `0`, `0` warnings |
| **Gate 3 (`test` + `py_compile`)** | `$env:CARGO_BUILD_JOBS = "2"; cargo test --all-targets` & `python -m py_compile scripts/live_feeder_bybit.py scripts/vortex_paper_ablation_web.py` | **28 passed, 0 failed** (`11` `adversarial_math_tests` + `6` `edge_cases_and_drift_tests` + `11` `paper_live_ablation_tests`), exit `0`; `py_compile` exit `0` |
| **Gate 4 (Line & Pattern Audit)** | Python audit across `src/` and `Cargo.toml` vs `main` | `FROZEN_DIFF=[]`, `CARGO_DEPS=['thiserror', 'serde', 'serde_json'] (3)`, `MAX_SRC=(348, 'src/domain/stats.rs')`, `ABLA_LEDGER=340`, `CLI=135`, `LINE_VIOLATIONS=[]`, `FORBIDDEN_PATTERNS=[]` |
| **Gate 5 (Encoding Audit)** | Byte-level UTF-8 no-BOM & zero `\r` check on `*.rs`, `*.py`, `*.ps1`, `*.md`, `*.toml` | `ENC_VIOLATIONS=[]` |

### 5.2 Gate 6 — Real 60-Second Live Smoke Test (`Bybit + Binance -> Rust Engine V1.1`)

Executed live pipeline command:

```powershell
python scripts/live_feeder_bybit.py --max-secs 60 | .\target\release\vortex-alfa.exe paper-live-ablation --input - --rtt-ms 4.0 --pulse-secs 30 --out-jsonl data_local/pilot60s_v11_events.jsonl --summary-json data_local/pilot60s_v11_summary.json
```

- **Telemetry & Stream Integrity** ([`data_local/pilot60s_v11_summary.json`](../data_local/pilot60s_v11_summary.json)):
  - `events_total = 129,924` (`specs = 13`, `bybit_book = 20,732`, `bybit_trade = 5,702`, `bybit_funding = 240`, `binance_bbo = 99,058`, `binance_trade = 4,179`, `malformed_lines = 0`, `pulses = 1` in [`pilot60s_v11_events.jsonl`](../data_local/pilot60s_v11_events.jsonl))
  - Live WebSocket reconnects: `(bybit: 0, binance_bbo: 0, binance_trade: 0)`
  - **`global_max_abs_drift_e8 = 0`** across all 8 portfolios; max reconciliation discrepancy `|(W * avg_win) + (L * avg_loss) - realized_net| = 0.0` across all 8 portfolios.

#### 5.2.1 Exact 8-Portfolio Summary (`data_local/pilot60s_v11_summary.json`, Post-EOF MTM Close)

| Arm | Tier | Wallet (`$`) | Equity MTM (`$`) | Realized Net (`$`) | Fees (`$`) | Closed (W/L) | WR (%) | Avg Win / Avg Loss (`$`) | Zombies @ EOF | Queue Aborts | Collapses | MAE p95 (bps) | Hold Med (s) | Vetoes (`Orc/Hk/Fr/BTC/Cap [Imb]`) | Drift (`E8`) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | `63.7598` | `63.7598` | `-0.2402` | `0.1514` | `10` (`0/10`) | `0.0%` | `0.0000 / -0.0240` | `10` | `0` | `0` | `18.07` | `48.77` | `1065` (`0/0/0/0/1065 [0]`) | `0` |
| `M0Gen2Sv` | `Control2000` | `1993.4706` | `1993.4706` | `-6.5294` | `4.1629` | `10` (`0/10`) | `0.0%` | `0.0000 / -0.6529` | `10` | `0` | `0` | `18.03` | `50.53` | `1781` (`0/0/0/0/1781 [0]`) | `0` |
| `M1AntiLossSv` | `Micro64` | `63.9568` | `63.9568` | `-0.0432` | `0.0132` | `1` (`0/1`) | `0.0%` | `0.0000 / -0.0432` | `1` | `40` | `0` | `17.01` | `44.16` | `6038` (`1899/0/3234/73/832 [633]`) | `0` |
| `M1AntiLossSv` | `Control2000` | `1999.9423` | `1999.9423` | `-0.0577` | `0.0177` | `1` (`0/1`) | `0.0%` | `0.0000 / -0.0577` | `1` | `40` | `0` | `17.01` | `44.16` | `6038` (`1899/0/3234/73/832 [633]`) | `0` |
| `M2GreenOptSv` | `Micro64` | `64.0000` | `64.0000` | `0.0000` | `0.0000` | `0` (`0/0`) | `0.0%` | `0.0000 / 0.0000` | `0` | `19` | `0` | `0.00` | `0.00` | `9172` (`4899/0/3881/103/289 [289]`) | `0` |
| `M2GreenOptSv` | `Control2000` | `2000.0000` | `2000.0000` | `0.0000` | `0.0000` | `0` (`0/0`) | `0.0%` | `0.0000 / 0.0000` | `0` | `19` | `0` | `0.00` | `0.00` | `9172` (`4899/0/3881/103/289 [289]`) | `0` |
| `M3AntiLossSprtBounded` | `Micro64` | `63.9628` | `63.9628` | `-0.0372` | `0.0132` | `1` (`0/1`) | `0.0%` | `0.0000 / -0.0372` | `0` | `40` | `0` | `13.61` | `32.57` | `6164` (`1946/0/3311/73/834 [635]`) | `0` |
| `M3AntiLossSprtBounded` | `Control2000` | `1999.9503` | `1999.9503` | `-0.0497` | `0.0177` | `1` (`0/1`) | `0.0%` | `0.0000 / -0.0497` | `0` | `40` | `0` | `13.61` | `32.57` | `6164` (`1946/0/3311/73/834 [635]`) | `0` |

#### 5.2.2 Causal Ablation Differentials (`data_local/pilot60s_v11_summary.json`)

| Differential Pair | Tier | $\Delta\text{Realized Net}$ (`$`) | $\Delta\text{Equity MTM}$ (`$`) | $\Delta\text{MAE}_{p95}$ (bps) | $\Delta\text{MAE}_{p99}$ (bps) | $\Delta\text{Liq}$ | $\Delta\text{WR}$ |
|---|---|---:|---:|---:|---:|---:|---:|
| `M1 - M0` (Anti-Loss Gates) | `Micro64` | `+0.19697608` | `+0.19697608` | `-1.0597` | `-1.7534` | `0` | `0.0000` |
| `M1 - M0` (Anti-Loss Gates) | `Control2000` | `+6.47175726` | `+6.47175726` | `-1.0196` | `-1.7454` | `0` | `0.0000` |
| `M2 - M1` (`M2GreenOptSv`) | `Micro64` | `+0.04324200` | `+0.04324200` | `-17.0126` | `-17.0126` | `0` | `0.0000` |
| `M2 - M1` (`M2GreenOptSv`) | `Control2000` | `+0.05765600` | `+0.05765600` | `-17.0126` | `-17.0126` | `0` | `0.0000` |
| `M3 - M1` (SPRT Bounded) | `Micro64` | `+0.00600330` | `+0.00600330` | `-3.4025` | `-3.4025` | `0` | `0.0000` |
| `M3 - M1` (SPRT Bounded) | `Control2000` | `+0.00800440` | `+0.00800440` | `-3.4025` | `-3.4025` | `0` | `0.0000` |
| `M3 - M2` (SPRT vs GreenOpt) | `Micro64` | `-0.03723870` | `-0.03723870` | `+13.6101` | `+13.6101` | `0` | `0.0000` |
| `M3 - M2` (SPRT vs GreenOpt) | `Control2000` | `-0.04965160` | `-0.04965160` | `+13.6101` | `+13.6101` | `0` | `0.0000` |

> **Diagnostic Takeaway (V1.1 60s Smoke)**: `M2GreenOptSv` enforced `4,899` strict positive Oracle vetoes + `3,881` Friction (`score >= 0.48` / spread / vol) vetoes, placed resting L1 BBO entries (`2` still resting at EOF), and triggered **`19` strict early queue aborts** (`u_bps < -0.5` / `bin_tfi < -0.10` / `q < 0.40`), completely avoiding the adverse fills taken by `M0` (`-$0.2402`/`-$6.5294`), `M1` (`-$0.0432`/`-$0.0577`), and `M3` (`-$0.0372`/`-$0.0497`). Full statistical discrimination requires the 72-hour `sniper-tokio` run.

### 5.3 Test Suite Verification Matrix (`T1`–`T11`, [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs))

| Test | Input / Scenario | Expected Invariant | Actual Verified Result |
|---|---|---|---|
| **T1** (`L110-L172`) | `FifoDualClockEngine::new(4.0)` (`4ms` RTT); `Place(oid1)` at `(0,0)`; ticks `(5ms, 3.999999ms)`, `(3.999999ms, 5ms)`, `(4ms, 4ms)`; `Cancel(oid1)` at `(4ms, 4ms)` + sell trade `11.0 @ 100` at `(6ms, 6ms)`; `Place(oid2)` + `Cancel(oid2)` at `(14ms, 14ms)` checked at `(18ms, 17.999999ms)` and `(18ms, 18ms)`. | Dual-clock release waits until BOTH `recv_ns` & `exch_ns` reach `+4ms`; `Cancel(oid1)` stays vulnerable in flight at `6ms` so trade fills `1.0`; `Cancel(oid2)` waits for both clocks `>= 18ms`. | **PASS** (`ok`; all 6 assertions verified) |
| **T2** (`L174-L250`) | Crossing post-only `Long @ 101` / `Short @ 100` on `100/101` book; `Long 5.0 @ 100` (`q_ahead=10`); book shrink to `4.0` then replenish to `9.0`; trade `6.0 @ 100` then crossing trade `5.0 @ 99`. | Crossing post-only rejected (`0` resting); `q_ahead` shrinks `10->4` and ignores replenish (`4`); `6.0 @ 100` fills `2.0` Maker at `P_q=100` leaving `rem=3.0`; `5.0 @ 99` fills `3.0` strictly at resting `P_q=100`. | **PASS** (`ok`; all assertions verified) |
| **T3** | `PortfolioLedger(M1, Control2000)` over `1,000` alternating Long/Short trades (`2.0 SOL`) + open `AVAXUSDT` & `LINKUSDT`; funding events; `AVAXUSDT` liquidation (`-1944.5 bps`); `close_all_eof_mtm` on `LINKUSDT`. | Exact VIP-0 ceil fees; exact funding debit (`-5_000_000 E8`); isolated liquidation with zero contagion; `drift_e8 == 0`; `sum_wins_e8 + sum_losses_e8 == wallet_e8 - initial_wallet_e8`. | **PASS** (`ok`; `trades_closed == 1000`, `max_abs_drift_e8 == 0`) |
| **T4** | `SignalEngine::check_anti_loss_entry` tested at `5L/5S`, `6L/0S`, `0L/6S`, busy symbol, `3L/0S` convex imbalance, and BTC shocks. | Enforces `10/6/6` caps, 1 slot/sym, convex penalty `0.4375` at `3L/0S`, and `BtcGuard` vetoes. | **PASS** (`ok`) |
| **T5** | `green_opt_tp_bps(10, 20, 40, NaN)`; `green_opt_entry_passes` (`u=0.5`, `bt=0.05`, `score=0.40`, `NaN`, valid Long/Short); `should_abort_green_opt_queue` (`u=-0.6`, `bt=-0.11`, `ratio=0.35 + ofi=-0.20`, `ratio=0.35 + u=-0.1`, benign boundary); `ArmId::M2GreenOptSv.as_str()`. | `TP = clamp(0.60*sigma, 10, 16)` -> `10/12/16/10`; rejects weak oracle (`Oracle`) / score (`Friction`); 5x stricter `OracleToxic` & `AdverseQueueDepletion`; `"M2_GREEN_OPT_SV"`. | **PASS** (`ok`) |
| **T6** | `CausalHawkesState`: `12,000` steady `50 Hz` Long trades, `160`-trade `500 Hz` burst, `+60ms` relaxation rebound. | Steady converges `< 0.40`; burst fires `VetoLayer::Hawkes`; relaxation `deta_dt < 0` permits rebound. | **PASS** (`ok`) |
| **T7** | `SignalEngine` causal `u_bps` at `t=0`/`60.001s`; `should_abort_resting_queue`; Oracle vetoes; PFQI `2s` (`K_PERSIST_NS`). | Pre-update `b_hat` causality; queue abort distinctions; FIFO blocks `Amend < 2s` and applies `>= 2s`. | **PASS** (`ok`) |
| **T8** | `SprtTracker` unit edge checks + `AblationRunner` live escape test. | `sl_dyn = clamp(2.5*sigma, 18, 45)`; convex trail; 2-tick anti-wick SL; `180s` timeout; `1.5s` Maker->Taker escape. | **PASS** (`ok`) |
| **T9** | Dual `AblationRunner(4.0, 1)` & `SignalEngine` fed shared prefix vs `seq_b` with `50%` crash at `t = 5s`. | All `AblationPulse` JSON outputs and `EntrySignal` emissions up to `T_split` match **bit-for-bit**. | **PASS** (`ok`) |
| **T10** | Temp NDJSON tape (`3` specs, `2` malformed lines, `OracleBbo`/`Trade`/`BookL2`/`FundingTick`) via `run_cli(["vortex-alfa", "paper-live-ablation", ...])`. | `m_cum_ref=311`, `malformed_lines=2`, `global_max_abs_drift_e8=0`, `M2GreenOptSv` `tranche_collapse_count == 0`, `m2_2k.oracle > m1_2k.oracle`, exact `wins*avg_win + losses*avg_loss == realized_net`. | **PASS** (`ok`) |
| **T11** | Open `10.0` Long `SOLUSDT @ $100` (Maker), close in `5` partial fills of `2.0 @ $101` (Maker); then open `AVAXUSDT` + funding + partial exit + `close_all_eof_mtm`. | Fills 1..4 keep `trades_closed == 0, wins == 0, drift_e8 == 0`; fill 5 emits `trades_closed == 1, wins == 1, avg_win_usd == 9.598`; EOF closes 2nd position with exact E8 reconciliation & `max_abs_drift_e8 == 0`. | **PASS** (`ok`) |

---

## 6. 72-Hour Production `systemd` Runbook for `sniper-tokio`

### 6.1 Pre-Flight Build & Environment Verification (`sniper-tokio`, Linux)

Run on the target `sniper-tokio` host (zero API keys, strictly read-only `$0.00` mode):

```bash
cd /home/ubuntu/vortex-ablation-64u
git checkout exp/paper-live-ablation-64u
CARGO_BUILD_JOBS=2 cargo build --release --bin vortex-alfa
./target/release/vortex-alfa chassis-info
python3 -m py_compile scripts/live_feeder_bybit.py scripts/vortex_paper_ablation_web.py
mkdir -p /home/ubuntu/vortex-ablation-64u/data_local
```

### 6.2 `systemd` Unit 1 — 72h Paper-Live Pipeline (`/etc/systemd/system/vortex-ablation-72h.service`)

Uses `--max-secs 259200` (`72h = 259,200s`) and `--pulse-secs 60` so the Python feeder closes stdout cleanly at 72h, causing `vortex-alfa` to reach EOF, run `close_all_eof_mtm`, and persist `/home/ubuntu/vortex-ablation-64u/data_local/pilot72h_summary.json` with zero open zombie distortion.

```ini
[Unit]
Description=VORTEX-ALFA-3 V1.1 72h Read-Only Paper-Live Ablation Pipeline (M0..M3, $64 vs $2000)
Documentation=file:///home/ubuntu/vortex-ablation-64u/DOCS/EXP_PAPER_LIVE_ABLATION_64U_REPORT.md
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/vortex-ablation-64u
Environment=PYTHONUNBUFFERED=1
ExecStart=/bin/bash -lc 'set -o pipefail; exec python3 scripts/live_feeder_bybit.py --max-secs 259200 --health-secs 30 | ./target/release/vortex-alfa paper-live-ablation --input - --rtt-ms 4.0 --pulse-secs 60 --out-jsonl data_local/pilot72h_events.jsonl --summary-json data_local/pilot72h_summary.json'

# Non-intrusive resource bounds alongside co-located services
Nice=15
IOSchedulingClass=idle
MemoryHigh=180M
MemoryMax=240M

# Zero-privilege, zero-API-key read-only hardening
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/home/ubuntu/vortex-ablation-64u/data_local
Restart=no
TimeoutStopSec=30s
StandardOutput=journal
StandardError=journal
SyslogIdentifier=vortex-ablation-72h

[Install]
WantedBy=multi-user.target
```

> **Resource Sizing Rationale**: Live 60s measurement of `vortex-alfa` recorded `5.58 MiB` Peak Working Set RAM, and `pilot72h_events.jsonl` at `--pulse-secs 60` writes `~6.6 KiB` per minute (`~28.5 MiB` total disk over 72h). Setting `MemoryHigh=180M` / `MemoryMax=240M`, `Nice=15`, and `IOSchedulingClass=idle` gives generous Python WS/buffer headroom with negligible impact on co-located workloads on `sniper-tokio`.

### 6.3 `systemd` Unit 2 — Loopback Web Dashboard (`/etc/systemd/system/vortex-ablation-web.service`)

Binds strictly to `127.0.0.1:8793` (`--port 8793`) with incremental byte-offset JSONL reading (`PilotStateStore` in `vortex_paper_ablation_web.py`):

```ini
[Unit]
Description=VORTEX-ALFA-3 V1.1 Loopback Ablation Dashboard (127.0.0.1:8793)
After=vortex-ablation-72h.service
PartOf=vortex-ablation-72h.service

[Service]
Type=simple
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/vortex-ablation-64u
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 scripts/vortex_paper_ablation_web.py --port 8793 --summary-json data_local/pilot72h_summary.json --events-jsonl data_local/pilot72h_events.jsonl

Nice=15
IOSchedulingClass=idle
MemoryHigh=180M
MemoryMax=240M

NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadOnlyPaths=/home/ubuntu/vortex-ablation-64u/data_local
Restart=on-failure
RestartSec=5s
StandardOutput=journal
StandardError=journal
SyslogIdentifier=vortex-ablation-web

[Install]
WantedBy=multi-user.target
```

### 6.4 Deployment, Monitoring, Log Inspection & Safe Stop/Restart Operations

> **Single-Shot 72h Rule**: Start both units manually with `systemctl start` (do **NOT** `systemctl enable` so the single 72h run does not auto-relaunch across reboots).

```bash
# 1. Reload systemd & start single-shot 72h read-only ablation + loopback UI (NO enable)
sudo systemctl daemon-reload
sudo systemctl start vortex-ablation-72h.service vortex-ablation-web.service

# 2. Verify cgroup memory, nice level, and loopback-only binding
systemctl status vortex-ablation-72h.service vortex-ablation-web.service --no-pager
ss -tlnp | grep 8793
curl -s http://127.0.0.1:8793/health

# 3. Inspect live feeder health & Rust summary stream in journald (bounded journal footprint)
journalctl -u vortex-ablation-72h.service -f -n 100
journalctl --disk-usage

# 4. Safe SSH tunnel from operator workstation to view dashboard locally
ssh -N -L 8793:127.0.0.1:8793 ubuntu@sniper-tokio
# Open http://127.0.0.1:8793/ in local browser

# 5. Safe early stop preserving EOF MTM close & summary JSON flush:
#    Send SIGTERM only to live_feeder_bybit.py first so vortex-alfa reads EOF and writes pilot72h_summary.json
FEEDER_PID=$(pgrep -f "live_feeder_bybit.py --max-secs 259200")
[ -n "$FEEDER_PID" ] && sudo kill -TERM "$FEEDER_PID"
# Wait ~5s for summary write, then stop services cleanly:
sudo systemctl stop vortex-ablation-web.service vortex-ablation-72h.service

# 6. Safe archive & clean manual restart (preserve previous 72h artifacts with UTC timestamp)
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
mv data_local/pilot72h_events.jsonl "data_local/pilot72h_events_${STAMP}.jsonl"
mv data_local/pilot72h_summary.json "data_local/pilot72h_summary_${STAMP}.json"
sudo systemctl start vortex-ablation-72h.service vortex-ablation-web.service
```

> **Journald Log Hygiene**: `vortex-ablation-72h` logs only feeder health lines (`--health-secs 30` $\approx 8{,}640$ short lines in 72h) and final Rust summary (`10` lines), keeping `journald` footprint `< 2 MiB`. Standard `SystemMaxUse=200M` in `/etc/systemd/journald.conf` suffices without external `logrotate` scripts on `pilot72h_events.jsonl` (single active 72h capture capped at `~28.5 MiB` at `--pulse-secs 60`).

---

## 7. V1.2 Extension — Open Positions Telemetry, `--trades-jsonl`, Dual Web View (`/` + `/legacy`) & Telegram Notifier

### 7.1 V1.2 File Inventory & Line Counts (Post-`cargo fmt`)

| File | Role / V1.2 Scope | Verified Lines | Limit |
|---|---|---:|---:|
| [`src/application/ablation_telemetry.rs`](../src/application/ablation_telemetry.rs) | New telemetry module: `OpenPositionView` (13 fields), `ClosedTradeRecord` (17 fields), `PartialExitAccum`, `LedgerClose`, `build_ledger_close`, `calc_liq_px_e8`, `build_open_positions` | 212 | `<= 220` / `350` |
| [`src/application/ablation_ledger.rs`](../src/application/ablation_ledger.rs) | Tracks partial exits via `PartialExitAccum`, delegates full-close `LedgerClose` construction to `ablation_telemetry`, exposes `position_mtm_e8` | 340 | `<= 350` |
| [`src/application/ablation_metrics.rs`](../src/application/ablation_metrics.rs) | Adds `#[serde(default)] pub open_positions: Vec<OpenPositionView>` to `AblationPulse` (backward-compatible with V1.1 JSONL) | 237 | `<= 350` |
| [`src/application/ablation_policy.rs`](../src/application/ablation_policy.rs) | Forwards closed `ClosedTradeRecord`s from full exit fills & liquidations without altering trading rules | 335 | `<= 350` |
| [`src/application/ablation_runner.rs`](../src/application/ablation_runner.rs) | Adds `process_event_with` & `finish_with` callbacks, populates `open_positions` per pulse | 302 | `<= 350` |
| [`src/interfaces/cli_paper_live.rs`](../src/interfaces/cli_paper_live.rs) | Adds optional `--trades-jsonl <path>` with immediate per-trade JSONL flush | 218 | `<= 350` |
| [`src/interfaces/cli.rs`](../src/interfaces/cli.rs) | Adds `[--trades-jsonl <path>]` to CLI usage string | 135 | `<= 180` |
| [`tests/paper_live_ablation_tests.rs`](../tests/paper_live_ablation_tests.rs) | Adds `T12` verifying `open_positions` MTM reconciliation, `--trades-jsonl` (partial-exit completion, liquidation, EOF MTM), `drift_e8 == 0`, and V1.1 compatibility | 1490 | — |
| [`scripts/vortex_paper_ablation_web.py`](../scripts/vortex_paper_ablation_web.py) | Adds `--trades-jsonl`, incremental tailing (max 150 trades in RAM), `open_positions`/`recent_trades` in `/api/status`, mutual navigation button, and dark `/legacy` classic view (raw strings `r"""..."""`) | 1879 | — |
| [`scripts/vortex_paper_ablation_telegram.py`](../scripts/vortex_paper_ablation_telegram.py) | New stdlib decoupled Telegram notifier (`🧪 [PAPER-LAB-64U | SIMULACIÓN $0]`, env/`.env` credentials only, forced `Micro64` liquidation alerts, 4h `M0..M3` heartbeat, atomic offset persistence, `--self-test`) | 562 | — |
| [`scripts/run_pilot_15m.ps1`](../scripts/run_pilot_15m.ps1) | Passes `--trades-jsonl data_local/pilot_trades.jsonl` to engine & web UI command | 52 | — |

### 7.2 Telemetry Schemas (`AblationPulse.open_positions` & `--trades-jsonl`)

- **`OpenPositionView` (in `AblationPulse.open_positions`)**:
  `arm`, `tier`, `symbol`, `side`, `qty_e8`, `entry_px_e8`, `mark_px_e8`, `tp_px_e8: Option<i128>`, `sl_px_e8: Option<i128>`, `liq_px_e8`, `upnl_e8`, `hold_secs`, `entry_ts_ns`.
  Exact invariant per `(arm, tier)` in every pulse: $\sum \text{upnl}_{E8} \equiv \text{ArmMetricsSnapshot.unrealized\_pnl}_{E8}$.
- **`ClosedTradeRecord` (1 JSON line per full close in `--trades-jsonl`)**:
  `ts_ns`, `arm`, `tier`, `symbol`, `side`, `qty_e8`, `entry_px_e8`, `exit_px_e8`, `gross_e8`, `fees_e8`, `funding_e8`, `net_e8`, `net_bps`, `hold_secs`, `exit_reason`, `wallet_after_e8`, `drift_e8`.
  Exact accounting invariants per trade and per portfolio: `gross_e8 - fees_e8 - funding_e8 == net_e8`, `sum(net_e8) == realized_net_e8`, `count(records) == trades_closed`, and `drift_e8 == 0`.

### 7.3 Dual Web Viewer (`/` + `/legacy`, `127.0.0.1:8793`)

- **`GET /`** (`DASHBOARD_HTML = r"""..."""`): Preserves the V1.1 8-portfolio ablation comparison view and adds a top-bar navigation button **`Vista Clasica (Posiciones y Tiros)`** linking to `/legacy`.
- **`GET /legacy`** (`LEGACY_HTML = r"""..."""`): Dark VORTEX/BOCPD classic operations view with `DIAGNOSTIC_ABLATION_ONLY ($0.00)` banner and **`Volver a Vista Ablacion`** link back to `/`, interactive **Brazo** & **Capital** filters, 7 filtered KPI cards (`Equity MTM`, `Wallet`, `uPnL abierto`, `Posiciones L / S`, `Tiros cerrados W / L`, `Liquidaciones`, `Drift E8`), **Posiciones Abiertas en Vivo** table with zombie alert (`hold_secs > 300`), and **Ledger de Tiros Cerrados** (last 150 newest-first in `America/Santiago` time).

### 7.4 Updated 72h `systemd` Runbook (`sniper-tokio`, 3 Services)

1. **`/etc/systemd/system/vortex-ablation-72h.service`**: Update `ExecStart` to pass `--trades-jsonl data_local/pilot72h_trades.jsonl`:

```ini
ExecStart=/bin/bash -lc 'set -o pipefail; exec python3 scripts/live_feeder_bybit.py --max-secs 259200 --health-secs 30 | ./target/release/vortex-alfa paper-live-ablation --input - --rtt-ms 4.0 --pulse-secs 60 --out-jsonl data_local/pilot72h_events.jsonl --summary-json data_local/pilot72h_summary.json --trades-jsonl data_local/pilot72h_trades.jsonl'
```

2. **`/etc/systemd/system/vortex-ablation-web.service`**: Update `ExecStart` to pass `--trades-jsonl data_local/pilot72h_trades.jsonl`:

```ini
ExecStart=/usr/bin/python3 scripts/vortex_paper_ablation_web.py --port 8793 --summary-json data_local/pilot72h_summary.json --events-jsonl data_local/pilot72h_events.jsonl --trades-jsonl data_local/pilot72h_trades.jsonl
```

3. **`/etc/systemd/system/vortex-ablation-tg.service`** (decoupled Telegram notifier; reads credentials strictly from `.env` outside git):

```ini
[Unit]
Description=VORTEX-ALFA-3 V1.2 Decoupled Telegram Notifier (Micro64 + Liquidations)
After=vortex-ablation-72h.service
PartOf=vortex-ablation-72h.service

[Service]
Type=simple
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/vortex-ablation-64u
Environment=PYTHONUNBUFFERED=1
EnvironmentFile=/home/ubuntu/vortex-ablation-64u/.env
ExecStart=/usr/bin/python3 scripts/vortex_paper_ablation_telegram.py --trades-jsonl data_local/pilot72h_trades.jsonl --events-jsonl data_local/pilot72h_events.jsonl --state-file data_local/pilot72h_tg_state.json --tag "🧪 [PAPER-LAB-64U | SIMULACIÓN $0]" --arms "M1AntiLossSv,M2GreenOptSv,M3AntiLossSprtBounded" --tier Micro64 --min-interval-secs 1.5 --heartbeat-secs 14400

Nice=15
IOSchedulingClass=idle
MemoryHigh=96M
MemoryMax=128M

NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/home/ubuntu/vortex-ablation-64u/data_local
Restart=on-failure
RestartSec=5s
StandardOutput=journal
StandardError=journal
SyslogIdentifier=vortex-ablation-tg

[Install]
WantedBy=multi-user.target
```

### 7.5 V1.2 Blocking Gates 1–6 Verification Summary

- **Gate 1 (`cargo fmt --all -- --check`)**: Exit `0`.
- **Gate 2 (`cargo clippy --all-targets --all-features -- -D warnings`)**: Exit `0`, `0` warnings.
- **Gate 3 (`cargo test --all-targets` + `py_compile` + `--self-test`)**: **29 passed, 0 failed** (`11 + 6 + 12`, including `T12`), `py_compile` exit `0`, `--self-test` (`5` synthetic messages, `0` duplicates, `0` network calls) **PASS**.
- **Gate 4 (Line / Frozen / Pattern Audit)**: `FROZEN_MAIN_DIFF=[]`, `UNTOUCHED_HEAD_DIFF=[]` (`ablation_signals.rs` = 340, `ablation_fifo.rs` = 329 untouched), `ablation_telemetry.rs` = 212 (`<= 220`), `cli.rs` = 135 (`<= 180`), max `src/` = 348 (`stats.rs <= 350`), `Cargo.toml` = 3 crates, `FORBIDDEN_PATTERNS=[]`, `RAW_HTML_STRINGS=True`.
- **Gate 5 (Encoding Audit)**: `ENC_VIOLATIONS=[]` (100% UTF-8 no-BOM, pure LF `\n`).
- **Gate 6 (30s Live Smoke + HTTP Dual View + Telegram `--dry-run --once`)**:
  - `live_feeder_bybit.py --max-secs 30 | vortex-alfa.exe paper-live-ablation ... --pulse-secs 5 --trades-jsonl data_local/pilot30s_v12_trades.jsonl`: `events=53,689` (`bad_lines=0`, `pulses=6`, `max_open_positions_in_pulse=12`, `trades_jsonl_lines=12`, **`global_max_abs_drift_e8=0`**).
  - HTTP local verification: `/` -> `200` (links `/legacy` `Vista Clasica (Posiciones y Tiros)`), `/legacy` -> `200` (links `/` `Volver a Vista Ablacion`), `/api/status` -> `200` (`open_positions=12` in pulse mode, `recent_trades=12`, `global_max_abs_drift_e8=0`).
  - Telegram `--dry-run --once`: emitted tagged `🧪 [PAPER-LAB-64U | SIMULACIÓN $0]` heartbeat and trade notifications (`Drift: 0`) cleanly with persistent offset state.
