# Informe Técnico Forense Definitivo V1.2 — Auditoría Integral `data_local/pilot72h_*` (Fase 2 / Pre-V1.3)

> **Rama**: `chore/v13-clean-foundation` (`2acc5e3`) | **Modo**: `SOLO LECTURA SOBRE MOTOR` (`0` bytes modificados en `src/`, `Cargo.toml`, `tests/`, `scripts/*.py` ni `data_local/*`) | **Ventana Capturada**: `2026-12-08 02:57:42.515700272Z` -> `2026-12-09 21:00:21.221435062Z` (`42.0441 h` / `42.02 h` reporte pulso) | **Veredicto Auditoría #1**: `LEGIT_SUBSECOND_WHIPSAW` (`0` trades `< 4.0 ms`) | **Integridad Contable**: `global_max_abs_drift_e8 == 0` (`10,205/10,205` trades reconciliados)

---

## 0. Verificación de Inputs, SHA-256 y Reconciliación Contable

### 0.1 Integridad de Artefactos (`data_local/pilot72h_*`)

| Archivo | Bytes | SHA-256 Verificado | Rol |
|---|---:|---|---|
| [`data_local/pilot72h_events.jsonl`](../data_local/pilot72h_events.jsonl) | 53,264,313 | `08bd6ae365411a29a6bd6b87b4a589e5a2c5a3f1640ed26bb2c60128fc725af1` | 2,522 pulsos (60s) con snapshots y `open_positions` |
| [`data_local/pilot72h_final_audit.txt`](../data_local/pilot72h_final_audit.txt) | 16,889 | `c2b7f10902ae9b94a9453aee3d7f64f114c846246b9f10c896a10e2ca64e15bc` | Reporte de estado del servidor al pulso `#2522` (pre-EOF) |
| [`data_local/pilot72h_summary.json`](../data_local/pilot72h_summary.json) | 12,944 | `b22c6f94e3a46d1d47c8a81b69c4b973b750c388ae1be1305110dba48aec2abc` | Resumen post-EOF (`close_all_eof_mtm`) de los 8 portafolios |
| [`data_local/pilot72h_trades.jsonl`](../data_local/pilot72h_trades.jsonl) | 3,808,038 | `c2c8fe6d9c6b20118caab03cdf17cefd7cb398954481b5bb519336a282db6f6e` | 10,205 cierres individuales (`M0..M3` x `2` tiers) |

- **Volumen procesado**: `316,500,987` eventos de mercado, `13` specs (`12` operables + `BTCUSDT`), `malformed_lines = 0`, `rtt_ms = 4.0`, `2,522` pulsos, `10,205` trades cerrados.
- **Trazabilidad `open_positions` vs `trades.jsonl`**: `5,756` trayectorias únicas observadas en pulsos; `m012_ambig_keys = 0`, `m012_unmatched_keys = 0` (`100%` emparejamiento 1:1 en `M0/M1/M2`).
- **Nota sobre `pilot72h_final_audit.txt` vs `pilot72h_summary.json`**: `pilot72h_final_audit.txt` refleja el último pulso en vivo (`#2522`, `20:59:44Z–21:00:21Z`, `2,119` trades `M0/M1/M2` + `8,029` `M3` = `10,148`), mientras `pilot72h_summary.json` y `pilot72h_trades.jsonl` añaden los `57` cierres finales ejecutados al EOF (`53` `EndOfStreamMtm` en `M0/M1/M2`, `3` cierres intraminuto `TakeProfitSv`/`TrailingMfe` + `4` `EndOfStreamMtm` en `M3`, total `10,205`).

### 0.2 Reconciliación Contable Exacta (8 Portafolios, `drift_e8 == 0`)

Verificado mediante [`scripts/tools/audit_v12_final.py`](../scripts/tools/audit_v12_final.py) sobre los `10,205` registros: `gross_e8 - fees_e8 - funding_e8 == net_e8` (recordar que en [`PortfolioLedger`](../src/application/ablation_ledger.rs#L24-L43) `funding_e8` representa **`funding_cost_e8`**: `> 0` costo pagado, `< 0` rebate recibido), `sum(trades) == summary` y `W0 + realized_net_e8 == wallet_e8` con **`0` satoshis de drift**.

| Brazo | Tier | `W0 ($)` | `Wallet/MTM Final ($)` | `Realized Net ($)` | `Fees ($)` | `Funding Cost ($)` | `Trades (W/L)` | `WR (%)` | `Zombies @ EOF` | `MAE p95 (tick)` | `MAE 1m p95` | `Drift E8` |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | 64.00 | 60.7389 | -3.2611 | 3.9681 | -0.0020 | 485 (`474/11`) | 97.73% | 10 | 249.24 | 240.02 | `0` |
| `M0Gen2Sv` | `Control2000` | 2,000.00 | 1,905.4224 | -94.5776 | 99.1904 | +0.1815 | 420 (`407/13`) | 96.90% | 10 | 270.45 | 261.52 | `0` |
| `M1AntiLossSv` | `Micro64` | 64.00 | 61.6204 | -2.3796 | 3.2947 | +0.0025 | 441 (`430/11`) | 97.51% | 10 | 259.86 | 245.01 | `0` |
| `M1AntiLossSv` | `Control2000` | 2,000.00 | 1,917.6605 | -82.3395 | 65.8380 | +0.2783 | 440 (`430/10`) | 97.73% | 10 | 223.65 | 204.07 | `0` |
| `M2GreenOptSv` | `Micro64` | 64.00 | 65.5117 | +1.5117 | 1.5591 | -0.0042 | 196 (`190/6`) | 96.94% | 6 | 298.58 | 293.20 | `0` |
| `M2GreenOptSv` | `Control2000` | 2,000.00 | 2,044.9443 | +44.9443 | 38.3315 | -0.0408 | 190 (`183/7`) | 96.32% | 7 | 315.52 | 313.72 | `0` |
| `M3AntiLossSprtBounded` | `Micro64` | 64.00 | 4.0021 | -59.9979 | 42.1170 | -0.0014 | 3570 (`724/2846`) | 20.28% | 1 | 24.49 | — | `0` |
| `M3AntiLossSprtBounded` | `Control2000` | 2,000.00 | 475.5130 | -1,524.4870 | 1,087.3844 | -0.0722 | 4463 (`868/3595`) | 19.45% | 3 | 25.61 | — | `0` |

---

## 1. AUDITORÍA #1 (BLOQUEANTE) — Cierres Instantáneos `hold=00h00m00s` y Dual-Clock `4.0 ms`

### 1.1 Veredicto Binario y Prueba de Código (`file:line`)

- **VEREDICTO BINARIO**: **`LEGIT_SUBSECOND_WHIPSAW`** (NO es bug de carrera temporal; es un artefacto de formato visual que trunca `hold_secs < 1.0 s` a `00h00m00s`).
- **Evidencia empírica en `10,205` trades**: **`0`** trades con `hold == 0 ns` y **`0`** trades con `0 < hold < 4.0 ms` en toda la captura (`M0`, `M1`, `M2` y `M3`). Los tiempos mínimos observados superan ampliamente la barrera de `4.0 ms`: `M0 = 70.822 ms`, `M1 = 10.981 ms`, `M2 = 571.570 ms`, `M3 = 7.903 ms`.
- **Prueba en código Rust (`SOLO LECTURA`)**:
  1. [`src/application/ablation_fifo.rs:L146-L157`](../src/application/ablation_fifo.rs#L146-L157): `FifoDualClockEngine::submit()` asigna `release_recv_ns = r_ns + rtt_ns` y `release_exch_ns = e_ns + rtt_ns` (`rtt_ns = 4_000_000 ns`).
  2. [`src/application/ablation_fifo.rs:L206-L219`](../src/application/ablation_fifo.rs#L206-L219): `release_eligible()` exige `r >= cmd.release_recv_ns && e >= cmd.release_exch_ns` y mantiene barrera serial para `Cancel`/`Amend` frente a su `Place` (`L211-L212`).
  3. [`src/application/ablation_fifo.rs:L177-L205`](../src/application/ablation_fifo.rs#L177-L205) y [`src/application/ablation_runner.rs:L215,L236`](../src/application/ablation_runner.rs#L215): en cada evento `on_trade`/`on_book`, `release_eligible()` corre *antes* de emparejar el libro, y `arm.fills()` ([`ablation_policy.rs:L77-L122`](../src/application/ablation_policy.rs#L77-L122)) envía la orden `TakeProfitSv` *después*; por tanto el TP nunca entra a `resting` en el mismo evento y requiere `>= 4.0 ms` en ambos relojes para liberarse.
  4. [`src/application/ablation_ledger.rs:L216`](../src/application/ablation_ledger.rs#L216) y [`src/application/ablation_telemetry.rs:L107`](../src/application/ablation_telemetry.rs#L107): `entry_ts_ns` queda fijado en el primer fill de entrada y `hold_secs = (ts_ns - entry_ts_ns) * 1e-9`.
  5. **Caveats teóricos de llenado parcial (para endurecimiento en V1.3, no ocurridos en V1.2 `< 4 ms`)**: (a) en `TpPlacementMode::UnifiedReplace` ([`ablation_policy.rs:L88-L108`](../src/application/ablation_policy.rs#L88-L108)), un 2.º fill parcial en `t2` envía `Cancel(prev_oid)` + `Place(new_oid, qty=p.qty_e8)`; si `prev_oid` se llena en vuelo `[t2, t2+4ms)`, `apply_exit_fill` recorta `actual = cq.min(p.qty_e8)` ([`ablation_ledger.rs:L242`](../src/application/ablation_ledger.rs#L242)) y `on_closed` cancela salidas ([`ablation_policy.rs:L61`](../src/application/ablation_policy.rs#L61)), pero conviene cancelar entradas/salidas huérfanas con barrera explícita; (b) `on_closed` (`L58-L62`) no cancela un remanente `Entry` aún en `resting` si coincide con una nueva reapertura.

### 1.2 Distribución de Cierres `< 1.0 s` por Brazo y Tier

| Brazo | Tier | `N Total` | `< 1.0 s` | `== 0 ns` | `(0, 4 ms)` | `[4 ms, 100 ms)` | `[100 ms, 1 s)` | `Min Hold (ms)` | `Net < 1s ($)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | 485 | 8 | 0 | 0 | 1 | 7 | 70.822 | +0.046351 |
| `M0Gen2Sv` | `Control2000` | 420 | 7 | 0 | 0 | 0 | 7 | 296.103 | +0.822568 |
| `M1AntiLossSv` | `Micro64` | 441 | 17 | 0 | 0 | 1 | 16 | 10.981 | +0.083257 |
| `M1AntiLossSv` | `Control2000` | 440 | 14 | 0 | 0 | 0 | 14 | 150.911 | +1.856851 |
| `M2GreenOptSv` | `Micro64` | 196 | 3 | 0 | 0 | 0 | 3 | 571.570 | +0.050924 |
| `M2GreenOptSv` | `Control2000` | 190 | 3 | 0 | 0 | 0 | 3 | 571.570 | +1.174534 |
| `M3AntiLossSprtBounded` | `Micro64` | 3,570 | 22 | 0 | 0 | 2 | 20 | 7.903 | -0.020453 |
| `M3AntiLossSprtBounded` | `Control2000` | 4,463 | 22 | 0 | 0 | 2 | 20 | 10.753 | +0.188007 |

### 1.3 Los 4 Casos Señalados (Precisión Nanosegundos) + Impacto en PnL de `M2`

| Caso Señalado | Brazo | Tier | Símbolo | Lado | `entry_ts_ns (est)` | `ts_ns (cierre)` | `hold (ns)` | `hold (ms)` | `Notional ($)` | `Net ($)` | `Net (bps)` |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `12-08 19:06:11Z` | `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Short` | `1796756771537558408` | `1796756771548539783` | `10,981,375` | 10.981 | 18.1560 | +0.004740 | +2.61 |
| `12-09 15:00:42Z` | `M1AntiLossSv` | `Micro64` | `UNIUSDT` | `Long` | `1796828441884784832` | `1796828442630957938` | `746,173,106` | 746.173 | 20.7896 | +0.007281 | +3.50 |
| `12-09 15:00:42Z` | `M1AntiLossSv` | `Control2000` | `UNIUSDT` | `Long` | `1796828441884784832` | `1796828442630957938` | `746,173,106` | 746.173 | 254.2728 | +0.089053 | +3.50 |
| `12-09 10:21:43Z` | `M2GreenOptSv` | `Micro64` | `LINKUSDT` | `Long` | `1796811702792701360` | `1796811703364271095` | `571,569,735` | 571.570 | 20.5212 | +0.014187 | +6.91 |
| `12-09 17:20:24Z` | `M2GreenOptSv` | `Micro64` | `SUIUSDT` | `Short` | `1796836823037733000` | `1796836824005568010` | `967,835,010` | 967.835 | 17.9670 | +0.010817 | +6.02 |
| `12-09 10:21:43Z` | `M2GreenOptSv` | `Control2000` | `LINKUSDT` | `Long` | `1796811702792701360` | `1796811703364271095` | `571,569,735` | 571.570 | 109.2021 | +0.075495 | +6.91 |
| `12-09 17:20:24Z` | `M2GreenOptSv` | `Control2000` | `SUIUSDT` | `Short` | `1796836823037733000` | `1796836824005568010` | `967,835,010` | 967.835 | 479.1200 | +0.288448 | +6.02 |

- **Impacto exacto en PnL de `M2GreenOptSv` (`Micro64`)**: trades `< 4 ms`: **`0`** (`$0.0000` / **`0.00%`**); trades `< 1.0 s`: **`3`** trades por **`$+0.050924`**, representando **`3.37%`** del PnL neto realizado total (`$+1.5117`) y **`1.57%`** del PnL de `TakeProfitSv` (`$+3.2407`).
- **Impacto exacto en PnL de `M2GreenOptSv` (`Control2000`)**: trades `< 4 ms`: **`0`** (`$0.0000` / **`0.00%`**); trades `< 1.0 s`: **`3`** trades por **`$+1.174534`**, representando **`2.61%`** del PnL neto realizado total (`$+44.9443`) y **`1.44%`** del PnL de `TakeProfitSv` (`$+81.4840`).

### 1.4 Listado Completo de los `52` Trades `< 1.0 s` en `M0` (`15`), `M1` (`31`) y `M2` (`6`) + Top `10` Más Cortos de `M3`

| # | Brazo | Tier | Símbolo | Lado | Cierre UTC (ns) | `hold (ms)` | `Notional ($)` | `Entry Px` | `Exit Px` | `Net ($)` | `Net (bps)` | `ExitReason` |
|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | `M0Gen2Sv` | `Micro64` | `SOLUSDT` | `Short` | `2026-12-08 14:47:14.077992617Z` | 780.339 | 17.74 | 59.14000 | 59.10000 | +0.004906 | +2.76 | `TakeProfitSv` |
| 2 | `M0Gen2Sv` | `Micro64` | `SUIUSDT` | `Short` | `2026-12-08 14:47:27.353532553Z` | 942.374 | 17.55 | 0.58510 | 0.58470 | +0.004981 | +2.84 | `TakeProfitSv` |
| 3 | `M0Gen2Sv` | `Micro64` | `SOLUSDT` | `Short` | `2026-12-08 15:25:42.306067827Z` | 660.790 | 17.60 | 58.67000 | 58.63000 | +0.004962 | +2.82 | `TakeProfitSv` |
| 4 | `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Short` | `2026-12-09 01:05:49.122986350Z` | 368.839 | 20.72 | 2.91800 | 2.91600 | +0.005916 | +2.86 | `TakeProfitSv` |
| 5 | `M0Gen2Sv` | `Micro64` | `UNIUSDT` | `Long` | `2026-12-09 10:21:51.102074184Z` | 201.032 | 20.87 | 3.86500 | 3.86800 | +0.007848 | +3.76 | `TakeProfitSv` |
| 6 | `M0Gen2Sv` | `Micro64` | `XRPUSDT` | `Long` | `2026-12-09 10:22:19.221738905Z` | 843.205 | 20.94 | 0.80840 | 0.80890 | +0.004572 | +2.18 | `TakeProfitSv` |
| 7 | `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Long` | `2026-12-09 17:24:28.639451087Z` | 854.012 | 20.77 | 2.84500 | 2.84700 | +0.006290 | +3.03 | `TakeProfitSv` |
| 8 | `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Short` | `2026-12-09 19:05:18.308745165Z` | 70.822 | 20.82 | 2.73900 | 2.73700 | +0.006876 | +3.30 | `TakeProfitSv` |
| 9 | `M0Gen2Sv` | `Control2000` | `NEARUSDT` | `Long` | `2026-12-09 07:08:25.814541784Z` | 941.798 | 656.14 | 2.86400 | 2.86600 | +0.195651 | +2.98 | `TakeProfitSv` |
| 10 | `M0Gen2Sv` | `Control2000` | `DOGEUSDT` | `Long` | `2026-12-09 07:08:36.972781904Z` | 425.940 | 656.22 | 0.04895 | 0.04898 | +0.139610 | +2.13 | `TakeProfitSv` |
| 11 | `M0Gen2Sv` | `Control2000` | `ADAUSDT` | `Long` | `2026-12-09 07:08:48.935725812Z` | 900.726 | 656.19 | 0.12940 | 0.12950 | +0.244524 | +3.73 | `TakeProfitSv` |
| 12 | `M0Gen2Sv` | `Control2000` | `DOGEUSDT` | `Long` | `2026-12-09 10:22:17.476749010Z` | 296.103 | 656.22 | 0.04924 | 0.04927 | +0.137241 | +2.09 | `TakeProfitSv` |
| 13 | `M0Gen2Sv` | `Control2000` | `SUIUSDT` | `Long` | `2026-12-09 14:39:17.362360830Z` | 620.302 | 6.04 | 0.60360 | 0.60400 | +0.001585 | +2.63 | `TakeProfitSv` |
| 14 | `M0Gen2Sv` | `Control2000` | `XRPUSDT` | `Long` | `2026-12-09 14:48:19.369212588Z` | 741.670 | 11.86 | 0.82370 | 0.82420 | +0.002454 | +2.07 | `TakeProfitSv` |
| 15 | `M0Gen2Sv` | `Control2000` | `UNIUSDT` | `Short` | `2026-12-09 19:00:08.037072327Z` | 394.919 | 274.35 | 3.89700 | 3.89400 | +0.101503 | +3.70 | `TakeProfitSv` |
| 16 | `M1AntiLossSv` | `Micro64` | `DOGEUSDT` | `Long` | `2026-12-08 18:08:26.791329158Z` | 956.661 | 20.98 | 0.04902 | 0.04905 | +0.004445 | +2.12 | `TakeProfitSv` |
| 17 | `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Short` | `2026-12-08 19:06:11.548539783Z` | 10.981 | 18.16 | 60.52000 | 60.48000 | +0.004740 | +2.61 | `TakeProfitSv` |
| 18 | `M1AntiLossSv` | `Micro64` | `PENDLEUSDT` | `Short` | `2026-12-09 02:32:06.246972674Z` | 365.205 | 20.82 | 0.94620 | 0.94560 | +0.004876 | +2.34 | `TakeProfitSv` |
| 19 | `M1AntiLossSv` | `Micro64` | `PENDLEUSDT` | `Long` | `2026-12-09 07:08:28.207399197Z` | 801.851 | 20.99 | 0.95420 | 0.95480 | +0.004800 | +2.29 | `TakeProfitSv` |
| 20 | `M1AntiLossSv` | `Micro64` | `LINKUSDT` | `Long` | `2026-12-09 07:08:35.579653203Z` | 998.287 | 19.61 | 7.26400 | 7.26900 | +0.005652 | +2.88 | `TakeProfitSv` |
| 21 | `M1AntiLossSv` | `Micro64` | `PENDLEUSDT` | `Short` | `2026-12-09 07:09:49.358023537Z` | 949.514 | 20.06 | 0.95510 | 0.95450 | +0.004580 | +2.28 | `TakeProfitSv` |
| 22 | `M1AntiLossSv` | `Micro64` | `NEARUSDT` | `Short` | `2026-12-09 08:51:20.132482481Z` | 368.263 | 20.82 | 2.81300 | 2.81100 | +0.006476 | +3.11 | `TakeProfitSv` |
| 23 | `M1AntiLossSv` | `Micro64` | `XRPUSDT` | `Long` | `2026-12-09 10:22:17.333386952Z` | 150.911 | 20.92 | 0.80780 | 0.80830 | +0.004579 | +2.19 | `TakeProfitSv` |
| 24 | `M1AntiLossSv` | `Micro64` | `DOGEUSDT` | `Long` | `2026-12-09 10:22:19.220583850Z` | 493.464 | 20.99 | 0.04928 | 0.04931 | +0.004380 | +2.09 | `TakeProfitSv` |
| 25 | `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Long` | `2026-12-09 12:36:12.386244181Z` | 498.107 | 18.42 | 61.40000 | 61.44000 | +0.004630 | +2.51 | `TakeProfitSv` |
| 26 | `M1AntiLossSv` | `Micro64` | `XRPUSDT` | `Long` | `2026-12-09 14:48:19.369212588Z` | 741.670 | 11.86 | 0.82370 | 0.82420 | +0.002454 | +2.07 | `TakeProfitSv` |
| 27 | `M1AntiLossSv` | `Micro64` | `UNIUSDT` | `Long` | `2026-12-09 15:00:42.630957938Z` | 746.173 | 20.79 | 3.99800 | 4.00100 | +0.007281 | +3.50 | `TakeProfitSv` |
| 28 | `M1AntiLossSv` | `Micro64` | `SUIUSDT` | `Short` | `2026-12-09 19:00:06.813648614Z` | 706.967 | 17.79 | 0.59290 | 0.59250 | +0.004888 | +2.75 | `TakeProfitSv` |
| 29 | `M1AntiLossSv` | `Micro64` | `SUIUSDT` | `Short` | `2026-12-09 19:00:07.857098682Z` | 487.968 | 17.76 | 0.59190 | 0.59150 | +0.004900 | +2.76 | `TakeProfitSv` |
| 30 | `M1AntiLossSv` | `Micro64` | `NEARUSDT` | `Short` | `2026-12-09 19:05:00.606720876Z` | 145.200 | 20.82 | 2.77600 | 2.77400 | +0.006675 | +3.21 | `TakeProfitSv` |
| 31 | `M1AntiLossSv` | `Micro64` | `NEARUSDT` | `Short` | `2026-12-09 19:05:22.422821725Z` | 887.630 | 20.95 | 2.72100 | 2.71900 | +0.007022 | +3.35 | `TakeProfitSv` |
| 32 | `M1AntiLossSv` | `Micro64` | `PENDLEUSDT` | `Short` | `2026-12-09 19:35:51.200614583Z` | 222.208 | 3.80 | 0.95070 | 0.95010 | +0.000879 | +2.31 | `TakeProfitSv` |
| 33 | `M1AntiLossSv` | `Control2000` | `DOTUSDT` | `Long` | `2026-12-08 10:32:56.532674960Z` | 536.289 | 656.21 | 0.54040 | 0.54080 | +0.223140 | +3.40 | `TakeProfitSv` |
| 34 | `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | `2026-12-08 18:08:29.158946401Z` | 701.099 | 655.88 | 60.73000 | 60.77000 | +0.169560 | +2.59 | `TakeProfitSv` |
| 35 | `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | `2026-12-08 18:11:43.663120014Z` | 967.730 | 652.38 | 60.97000 | 61.01000 | +0.166963 | +2.56 | `TakeProfitSv` |
| 36 | `M1AntiLossSv` | `Control2000` | `PENDLEUSDT` | `Short` | `2026-12-09 02:32:06.246972674Z` | 365.205 | 62.45 | 0.94620 | 0.94560 | +0.014628 | +2.34 | `TakeProfitSv` |
| 37 | `M1AntiLossSv` | `Control2000` | `ADAUSDT` | `Long` | `2026-12-09 07:08:48.935725812Z` | 900.726 | 656.19 | 0.12940 | 0.12950 | +0.244524 | +3.73 | `TakeProfitSv` |
| 38 | `M1AntiLossSv` | `Control2000` | `NEARUSDT` | `Short` | `2026-12-09 08:51:20.132482481Z` | 368.263 | 394.95 | 2.81300 | 2.81100 | +0.122878 | +3.11 | `TakeProfitSv` |
| 39 | `M1AntiLossSv` | `Control2000` | `XRPUSDT` | `Long` | `2026-12-09 10:22:17.333386952Z` | 150.911 | 656.18 | 0.80780 | 0.80830 | +0.143598 | +2.19 | `TakeProfitSv` |
| 40 | `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | `2026-12-09 12:36:12.386244181Z` | 498.107 | 442.08 | 61.40000 | 61.44000 | +0.111110 | +2.51 | `TakeProfitSv` |
| 41 | `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | `2026-12-09 12:38:10.869634590Z` | 181.624 | 505.78 | 61.68000 | 61.72000 | +0.125624 | +2.48 | `TakeProfitSv` |
| 42 | `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | `2026-12-09 12:38:11.405882999Z` | 426.482 | 654.34 | 61.73000 | 61.77000 | +0.162180 | +2.48 | `TakeProfitSv` |
| 43 | `M1AntiLossSv` | `Control2000` | `UNIUSDT` | `Long` | `2026-12-09 15:00:42.630957938Z` | 746.173 | 254.27 | 3.99800 | 4.00100 | +0.089053 | +3.50 | `TakeProfitSv` |
| 44 | `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Short` | `2026-12-09 19:05:16.671292977Z` | 778.289 | 651.16 | 61.43000 | 61.39000 | +0.163622 | +2.51 | `TakeProfitSv` |
| 45 | `M1AntiLossSv` | `Control2000` | `PENDLEUSDT` | `Short` | `2026-12-09 19:35:51.225450894Z` | 451.669 | 410.49 | 0.95020 | 0.94960 | +0.095057 | +2.32 | `TakeProfitSv` |
| 46 | `M1AntiLossSv` | `Control2000` | `PENDLEUSDT` | `Short` | `2026-12-09 19:35:59.737032372Z` | 361.255 | 107.25 | 0.94910 | 0.94850 | +0.024914 | +2.32 | `TakeProfitSv` |
| 47 | `M2GreenOptSv` | `Micro64` | `XRPUSDT` | `Long` | `2026-12-09 07:08:26.124880022Z` | 953.928 | 20.98 | 0.79480 | 0.79610 | +0.025920 | +12.35 | `TakeProfitSv` |
| 48 | `M2GreenOptSv` | `Micro64` | `LINKUSDT` | `Long` | `2026-12-09 10:21:43.364271095Z` | 571.570 | 20.52 | 7.32900 | 7.33700 | +0.014187 | +6.91 | `TakeProfitSv` |
| 49 | `M2GreenOptSv` | `Micro64` | `SUIUSDT` | `Short` | `2026-12-09 17:20:24.005568010Z` | 967.835 | 17.97 | 0.59890 | 0.59830 | +0.010817 | +6.02 | `TakeProfitSv` |
| 50 | `M2GreenOptSv` | `Control2000` | `XRPUSDT` | `Long` | `2026-12-09 07:08:26.126896498Z` | 955.944 | 656.19 | 0.79480 | 0.79610 | +0.810590 | +12.35 | `TakeProfitSv` |
| 51 | `M2GreenOptSv` | `Control2000` | `LINKUSDT` | `Long` | `2026-12-09 10:21:43.364271095Z` | 571.570 | 109.20 | 7.32900 | 7.33700 | +0.075495 | +6.91 | `TakeProfitSv` |
| 52 | `M2GreenOptSv` | `Control2000` | `SUIUSDT` | `Short` | `2026-12-09 17:20:24.005568010Z` | 967.835 | 479.12 | 0.59890 | 0.59830 | +0.288448 | +6.02 | `TakeProfitSv` |

**Top `10` cierres más cortos en `M3AntiLossSprtBounded` (todos `>= 7.903 ms`, `0` por debajo de `4.0 ms`)**:

| # | Tier | Símbolo | Lado | Cierre UTC (ns) | `hold (ms)` | `Net ($)` | `Net (bps)` | `ExitReason` |
|---:|---|---|---|---|---:|---:|---:|---|
| 1 | `Micro64` | `LINKUSDT` | `Short` | `2026-12-09 19:00:04.423900155Z` | 7.903 | -0.008326 | -4.00 | `TrailingMfe` |
| 2 | `Control2000` | `LINKUSDT` | `Short` | `2026-12-09 19:00:04.426750649Z` | 10.753 | -0.262272 | -4.00 | `TrailingMfe` |
| 3 | `Micro64` | `SOLUSDT` | `Short` | `2026-12-08 19:06:11.591186234Z` | 53.628 | +0.001739 | +0.96 | `TrailingMfe` |
| 4 | `Control2000` | `SOLUSDT` | `Short` | `2026-12-08 19:06:11.591186234Z` | 53.628 | +0.062618 | +0.96 | `TrailingMfe` |
| 5 | `Control2000` | `DOGEUSDT` | `Long` | `2026-12-09 16:44:39.635569908Z` | 111.443 | +0.001001 | +0.02 | `TrailingMfe` |
| 6 | `Micro64` | `SOLUSDT` | `Long` | `2026-12-09 13:42:46.266914697Z` | 210.599 | +0.001509 | +0.81 | `TrailingMfe` |
| 7 | `Micro64` | `DOTUSDT` | `Long` | `2026-12-08 10:32:56.240526816Z` | 244.141 | -0.000629 | -0.30 | `TrailingMfe` |
| 8 | `Micro64` | `NEARUSDT` | `Short` | `2026-12-08 08:18:06.388739988Z` | 260.528 | -0.008307 | -4.00 | `TrailingMfe` |
| 9 | `Micro64` | `XRPUSDT` | `Long` | `2026-12-08 16:53:18.159481166Z` | 314.569 | -0.003039 | -1.45 | `TrailingMfe` |
| 10 | `Control2000` | `XRPUSDT` | `Long` | `2026-12-08 16:53:18.159481166Z` | 314.569 | -0.094984 | -1.45 | `TrailingMfe` |

---

## 2. AUDITORÍA #2 — `M2GreenOptSv`: Sesiones UTC/NY, Hora a Hora, `fill_ratio`, `MaxDD`, `PENDLEUSDT`, `EndOfStreamMtm` y `uPnL`

### 2.1 Desglose por Bloque Horario UTC en `M2GreenOptSv`

#### `M2GreenOptSv — Micro64` (Sesiones UTC)

| Bloque UTC | Entradas | Cierres (TP / EOF) | `Net TP ($)` | `Net Total ($)` | `Avg bps (TP)` | `MAE 1m p95 / Max` | `MO1s / 5s / 15s (acum. fin)` | `uPnL Mean / Min ($)` |
|---|---:|---|---:|---:|---:|---|---|---|
| `00-08Z Asia` | 31 | 29 (`29/0`) | +0.4731 | +0.4731 | +8.64 | 219.5 / 472.1 | +0.09 / +0.32 / +1.12 | -1.343 / -2.153 |
| `08-13Z London` | 39 | 36 (`36/0`) | +0.6237 | +0.6237 | +8.58 | 48.8 / 150.2 | +0.19 / +0.18 / +0.91 | -1.500 / -1.991 |
| `13-21Z NY` | 122 | 120 (`120/0`) | +2.0738 | +2.0738 | +8.96 | 337.6 / 462.4 | -0.52 / -0.82 / -0.92 | -1.604 / -2.829 |
| `21-24Z Post-NY` | 4 | 11 (`5/6`) | +0.0700 | -1.6590 | +7.41 | 577.7 / 757.8 | -0.39 / +0.22 / +0.86 | -1.850 / -1.972 |

#### `M2GreenOptSv — Control2000` (Sesiones UTC)

| Bloque UTC | Entradas | Cierres (TP / EOF) | `Net TP ($)` | `Net Total ($)` | `Avg bps (TP)` | `MAE 1m p95 / Max` | `MO1s / 5s / 15s (acum. fin)` | `uPnL Mean / Min ($)` |
|---|---:|---|---:|---:|---:|---|---|---|
| `00-08Z Asia` | 31 | 29 (`29/0`) | +11.5288 | +11.5288 | +8.36 | 219.5 / 472.1 | +0.23 / -0.18 / +1.57 | -23.368 / -41.142 |
| `08-13Z London` | 39 | 36 (`36/0`) | +15.8081 | +15.8081 | +8.53 | 48.8 / 150.2 | +0.27 / -0.21 / +1.00 | -25.286 / -36.872 |
| `13-21Z NY` | 116 | 113 (`113/0`) | +52.3011 | +52.3011 | +9.19 | 287.6 / 462.4 | -0.41 / -0.68 / -0.26 | -29.094 / -61.970 |
| `21-24Z Post-NY` | 4 | 12 (`5/7`) | +1.8460 | -34.6937 | +7.04 | 599.0 / 757.8 | -0.66 / -0.54 / +0.24 | -32.551 / -39.184 |

### 2.2 Evolución Hora a Hora Completa en `M2GreenOptSv` (`44` Bloques Horarios UTC)

| Hora UTC | `M64 Ent` | `M64 Cls (TP/EOF)` | `M64 Net ($)` | `M64 AvgTP bp` | `M64 MAEmax` | `M64 MO1/5/15` | `M64 uPnL Mean/Min` | `C2K Ent` | `C2K Cls (TP/EOF)` | `C2K Net ($)` | `C2K AvgTP bp` | `C2K uPnL Mean/Min` | `C2K EqEnd ($)` |
|---|---:|---|---:|---:|---:|---|---|---:|---|---:|---:|---|---:|
| `2026-12-08 02Z` | 0 | 0/0 | +0.0000 | +0.00 | 0.0 | +0.00/+0.00/+0.00 | +0.000/+0.000 | 0 | 0/0 | +0.0000 | +0.00 | +0.00/+0.00 | 2,000.00 |
| `2026-12-08 03Z` | 6 | 3/0 | +0.0343 | +8.84 | 34.1 | +3.96/+5.89/+4.76 | -0.163/-0.519 | 6 | 3/0 | +0.5276 | +6.88 | -2.71/-7.75 | 1,995.74 |
| `2026-12-08 04Z` | 1 | 2/0 | +0.0484 | +11.62 | 131.0 | +3.15/+4.31/+3.34 | -0.225/-0.574 | 1 | 2/0 | +0.4535 | +11.55 | -5.82/-13.24 | 1,987.54 |
| `2026-12-08 05Z` | 3 | 3/0 | +0.0349 | +6.76 | 17.3 | +2.28/+3.50/+4.18 | -0.605/-0.942 | 3 | 3/0 | +0.8427 | +6.67 | -13.24/-20.14 | 1,985.81 |
| `2026-12-08 06Z` | 1 | 0/0 | +0.0000 | +0.00 | 0.0 | +2.22/+3.39/+3.47 | -0.859/-1.074 | 1 | 0/0 | +0.0000 | +0.00 | -17.79/-21.95 | 1,985.12 |
| `2026-12-08 07Z` | 3 | 3/0 | +0.0371 | +6.57 | 8.5 | +1.21/+1.53/+1.83 | -0.636/-0.909 | 3 | 3/0 | +0.8289 | +6.16 | -12.64/-17.63 | 1,988.40 |
| `2026-12-08 08Z` | 3 | 3/0 | +0.0497 | +9.27 | 45.9 | +0.54/+0.88/+2.02 | -0.833/-1.228 | 3 | 3/0 | +1.2186 | +9.20 | -16.08/-24.35 | 1,983.31 |
| `2026-12-08 09Z` | 0 | 0/0 | +0.0000 | +0.00 | 0.0 | +0.54/+0.88/+2.02 | -1.393/-1.872 | 0 | 0/0 | +0.0000 | +0.00 | -25.20/-32.46 | 1,978.81 |
| `2026-12-08 10Z` | 6 | 6/0 | +0.1246 | +10.16 | 32.9 | -0.88/-0.62/+1.13 | -1.384/-1.565 | 6 | 6/0 | +3.2136 | +11.34 | -23.21/-27.09 | 1,983.89 |
| `2026-12-08 11Z` | 7 | 6/0 | +0.0913 | +7.31 | 32.6 | -0.99/-0.93/+1.01 | -1.454/-1.625 | 7 | 6/0 | +1.9432 | +6.66 | -24.16/-27.45 | 1,982.98 |
| `2026-12-08 12Z` | 1 | 0/0 | +0.0000 | +0.00 | 0.0 | -0.98/-0.83/+0.96 | -1.713/-1.925 | 1 | 0/0 | +0.0000 | +0.00 | -31.22/-36.87 | 1,976.06 |
| `2026-12-08 13Z` | 2 | 1/0 | +0.0128 | +6.10 | 0.0 | -0.76/-0.68/+0.94 | -1.744/-1.930 | 2 | 1/0 | +0.4002 | +6.10 | -34.65/-40.50 | 1,975.34 |
| `2026-12-08 14Z` | 8 | 9/0 | +0.1589 | +9.21 | 253.6 | -0.90/-0.60/+0.95 | -1.689/-1.879 | 8 | 9/0 | +4.6933 | +9.96 | -34.32/-41.92 | 1,976.35 |
| `2026-12-08 15Z` | 10 | 9/0 | +0.1129 | +7.53 | 462.4 | -0.81/-0.91/+0.56 | -1.590/-1.844 | 10 | 9/0 | +2.7019 | +7.95 | -36.03/-44.50 | 1,974.42 |
| `2026-12-08 16Z` | 3 | 3/0 | +0.0491 | +7.81 | 23.4 | -0.84/-1.01/+0.69 | -1.725/-1.834 | 3 | 3/0 | +1.5390 | +7.82 | -43.38/-46.64 | 1,973.01 |
| `2026-12-08 17Z` | 1 | 1/0 | +0.0132 | +6.31 | 0.0 | -0.79/-0.95/+0.72 | -1.839/-2.004 | 1 | 1/0 | +0.4140 | +6.31 | -42.26/-46.42 | 1,975.94 |
| `2026-12-08 18Z` | 6 | 6/0 | +0.0928 | +7.91 | 226.3 | -0.49/-0.40/+1.11 | -1.908/-2.081 | 6 | 6/0 | +3.1628 | +8.05 | -36.55/-43.00 | 1,988.09 |
| `2026-12-08 19Z` | 2 | 2/0 | +0.0353 | +9.04 | 63.3 | -0.51/-0.39/+1.06 | -1.799/-1.929 | 2 | 2/0 | +0.7116 | +8.25 | -32.56/-35.47 | 1,994.03 |
| `2026-12-08 20Z` | 1 | 1/0 | +0.0130 | +6.20 | 0.0 | -0.51/-0.32/+1.09 | -1.873/-2.008 | 1 | 1/0 | +0.4068 | +6.20 | -33.75/-37.35 | 1,986.83 |
| `2026-12-08 21Z` | 0 | 0/0 | +0.0000 | +0.00 | 0.0 | -0.51/-0.32/+1.09 | -1.873/-1.972 | 0 | 0/0 | +0.0000 | +0.00 | -35.59/-39.18 | 1,993.29 |
| `2026-12-08 22Z` | 1 | 0/0 | +0.0000 | +0.00 | 0.0 | -0.59/+0.04/+0.69 | -1.815/-1.907 | 1 | 0/0 | +0.0000 | +0.00 | -30.10/-32.16 | 1,991.43 |
| `2026-12-08 23Z` | 3 | 4/0 | +0.0532 | +6.94 | 23.3 | -0.39/+0.22/+0.86 | -1.863/-1.951 | 3 | 4/0 | +1.7673 | +6.96 | -31.97/-34.74 | 1,993.40 |
| `2026-12-09 00Z` | 0 | 0/0 | +0.0000 | +0.00 | 0.0 | -0.39/+0.22/+0.86 | -1.904/-1.977 | 0 | 0/0 | +0.0000 | +0.00 | -31.67/-32.85 | 1,994.45 |
| `2026-12-09 01Z` | 1 | 1/0 | +0.0148 | +7.06 | 12.4 | -0.39/+0.09/+0.73 | -1.912/-1.997 | 1 | 1/0 | +0.4101 | +7.06 | -30.09/-32.08 | 1,996.51 |
| `2026-12-09 02Z` | 0 | 1/0 | +0.0175 | +8.36 | 472.1 | -0.39/+0.09/+0.73 | -1.907/-2.000 | 0 | 1/0 | +0.5484 | +8.36 | -30.93/-35.36 | 1,990.34 |
| `2026-12-09 03Z` | 4 | 4/0 | +0.0658 | +8.50 | 278.4 | -0.43/+0.08/+0.67 | -1.972/-2.153 | 4 | 4/0 | +1.7362 | +8.74 | -35.94/-41.14 | 1,993.91 |
| `2026-12-09 04Z` | 0 | 1/0 | +0.0138 | +7.74 | 36.9 | -0.43/+0.08/+0.67 | -1.780/-1.946 | 0 | 1/0 | +0.5076 | +7.74 | -31.00/-36.32 | 1,998.45 |
| `2026-12-09 05Z` | 2 | 2/0 | +0.0265 | +6.35 | 17.8 | -0.39/+0.09/+0.62 | -1.841/-1.950 | 2 | 2/0 | +0.8338 | +6.35 | -31.37/-34.61 | 1,996.86 |
| `2026-12-09 06Z` | 0 | 0/0 | +0.0000 | +0.00 | 0.0 | -0.39/+0.09/+0.62 | -1.927/-2.040 | 0 | 0/0 | +0.0000 | +0.00 | -32.85/-35.60 | 1,993.71 |
| `2026-12-09 07Z` | 10 | 9/0 | +0.1799 | +9.99 | 45.7 | +0.09/+0.32/+1.12 | -1.773/-2.011 | 10 | 9/0 | +4.8401 | +10.02 | -28.50/-34.17 | 2,004.75 |
| `2026-12-09 08Z` | 3 | 3/0 | +0.0473 | +7.56 | 57.6 | +0.00/+0.10/+0.99 | -1.673/-1.821 | 3 | 3/0 | +1.4879 | +7.56 | -26.77/-30.20 | 2,008.81 |
| `2026-12-09 09Z` | 3 | 4/0 | +0.0525 | +6.54 | 35.6 | +0.03/+0.14/+0.92 | -1.669/-1.779 | 3 | 4/0 | +1.7115 | +6.53 | -26.75/-28.95 | 2,007.89 |
| `2026-12-09 10Z` | 7 | 6/0 | +0.1166 | +9.59 | 25.4 | +0.18/+0.40/+0.93 | -1.595/-1.771 | 7 | 6/0 | +2.3892 | +9.50 | -24.64/-28.25 | 2,011.11 |
| `2026-12-09 11Z` | 0 | 0/0 | +0.0000 | +0.00 | 0.0 | +0.18/+0.40/+0.93 | -1.856/-1.991 | 0 | 0/0 | +0.0000 | +0.00 | -31.53/-35.56 | 2,004.88 |
| `2026-12-09 12Z` | 9 | 8/0 | +0.1416 | +8.77 | 150.2 | +0.19/+0.18/+0.91 | -1.426/-1.890 | 9 | 8/0 | +3.8441 | +8.83 | -23.30/-35.35 | 2,031.63 |
| `2026-12-09 13Z` | 6 | 8/0 | +0.1185 | +8.07 | 384.4 | +0.01/+0.05/+0.78 | -0.987/-1.179 | 6 | 7/0 | +3.0147 | +8.61 | -12.90/-21.73 | 2,023.99 |
| `2026-12-09 14Z` | 19 | 16/0 | +0.3015 | +9.66 | 456.0 | -0.13/-0.18/-0.28 | -1.538/-2.775 | 20 | 18/0 | +9.5943 | +9.86 | -28.04/-56.36 | 2,003.40 |
| `2026-12-09 15Z` | 8 | 9/0 | +0.1475 | +8.19 | 29.7 | -0.35/-0.28/-0.25 | -2.108/-2.829 | 9 | 9/0 | +2.9994 | +7.77 | -40.53/-61.97 | 2,030.32 |
| `2026-12-09 16Z` | 9 | 10/0 | +0.1462 | +8.07 | 356.4 | -0.37/-0.53/-0.53 | -1.415/-1.884 | 9 | 11/0 | +5.1155 | +8.10 | -14.82/-29.71 | 2,054.18 |
| `2026-12-09 17Z` | 6 | 6/0 | +0.0999 | +8.59 | 338.7 | -0.36/-0.60/-0.63 | -1.175/-1.457 | 6 | 6/0 | +1.7936 | +7.74 | -12.39/-16.86 | 2,054.85 |
| `2026-12-09 18Z` | 2 | 3/0 | +0.0422 | +6.97 | 125.4 | -0.34/-0.57/-0.72 | -1.068/-1.276 | 2 | 3/0 | +0.8846 | +6.84 | -9.42/-12.82 | 2,056.68 |
| `2026-12-09 19Z` | 24 | 22/0 | +0.4634 | +10.67 | 337.5 | -0.40/-0.79/-0.65 | -1.596/-2.794 | 19 | 16/0 | +10.7501 | +12.31 | -24.84/-41.87 | 2,052.70 |
| `2026-12-09 20Z` | 15 | 14/0 | +0.2664 | +9.56 | 207.0 | -0.52/-0.82/-0.92 | -1.604/-2.166 | 12 | 11/0 | +4.1195 | +9.53 | -29.05/-34.95 | 2,046.42 |
| `2026-12-09 21Z` | 0 | 1/6 | -1.7121 | +9.44 | 757.8 | +0.00/+0.00/+0.00 | +0.000/+0.000 | 0 | 1/7 | -36.4610 | +9.44 | +0.00/+0.00 | 0.00 |

### 2.3 Curva de `fill_ratio` (`filled_notional / target_clip`) y Divergencia `$64 (+2.36%)` vs `$2,000 (+2.25%)`

| Brazo | Tier | `N` | `Min` | `p10` | `p25` | `p50` | `Mean` | `p75` | `p90` | `>= 99%` | `< 50%` | `< 15%` | `TP Mean Fill` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | 485 | 0.0888 | 0.8409 | 0.9784 | 0.9923 | 0.9565 | 0.9979 | 0.9992 | 55.3% | 2.1% | 0.2% | 0.9564 |
| `M0Gen2Sv` | `Control2000` | 420 | 0.0029 | 0.3140 | 0.9971 | 0.9998 | 0.8808 | 0.9999 | 1.0000 | 82.9% | 13.3% | 6.7% | 0.8803 |
| `M1AntiLossSv` | `Micro64` | 441 | 0.0164 | 0.5686 | 0.8503 | 0.9699 | 0.8707 | 0.9969 | 0.9992 | 39.0% | 7.7% | 1.8% | 0.8691 |
| `M1AntiLossSv` | `Control2000` | 440 | 0.0004 | 0.0182 | 0.0657 | 0.6381 | 0.5574 | 0.9996 | 0.9999 | 43.4% | 46.8% | 33.2% | 0.5553 |
| `M2GreenOptSv` | `Micro64` | 196 | 0.0050 | 0.8434 | 0.8685 | 0.9900 | 0.9226 | 0.9980 | 0.9994 | 50.0% | 3.1% | 1.5% | 0.9233 |
| `M2GreenOptSv` | `Control2000` | 190 | 0.0002 | 0.0652 | 0.4132 | 0.9988 | 0.7552 | 0.9999 | 1.0000 | 64.2% | 26.8% | 14.7% | 0.7649 |

**Explicación cuantitativa exacta de por qué `Micro64 (+2.36%)` superó a `Control2000 (+2.25%)` en `M2`:**
- **Motor de TP (`TakeProfitSv`)**: `Micro64` ejecutó `190` TPs con `tp_mean_fill_ratio = 92.33%` (`$3,683.85` llenados, `+8.80 bps`), generando **`+$3.2407` = `+5.06%`** sobre `$64`. En contraste, `Control2000` necesitaba llenar clips de `$656.25` contra un L1 BBO finito: el `26.8%` de sus trades llenó `< 50%` (`tp_mean_fill_ratio = 76.49%`, `p10 = 6.52%`, `p25 = 41.32%`), generando `183` TPs por **`+$81.4840` = `+4.07%`** sobre `$2,000` (pese a idéntica calidad por dólar lleno: `+8.87 bps`).
- **Arrastre de `EOF` (`EndOfStreamMtm`)**: aunque `Micro64` tuvo mayor carga relativa de EOF (`-$1.7290` = `-2.70%` por el clip fijo de `$9.29` en `PENDLEUSDT` = `0.73%` de `$64` vs `0.02%` de `$2,000`) que `Control2000` (`-$36.5397` = `-1.83%`), la ventaja de **`+0.99%` (`+5.06%` vs `+4.07%`)** en capacidad de llenado TP superó el lastre relativo de `-0.87%` en EOF, cerrando `+2.3620%` vs `+2.2472%` (`+11.5 bps` de ventaja).

### 2.4 `MaxDD` Pico-a-Valle sobre los `2,522` Pulsos (+ `W_0` y `EOF`)

| Brazo | Tier | `MaxDD ($)` | `MaxDD (%)` | Pico (`$`, UTC) | Valle (`$`, UTC) | `MaxDD Solo Pulsos (%)` |
|---|---|---:|---:|---|---|---:|
| `M0Gen2Sv` | `Micro64` | 3.6156 | 5.65% | `$64.00` (`2026-12-08 02:58:40Z`) | `$60.38` (`2026-12-09 15:00:44Z`) | 5.65% |
| `M0Gen2Sv` | `Control2000` | 156.5060 | 7.83% | `$2,000.00` (`2026-12-08 02:58:40Z`) | `$1,843.49` (`2026-12-09 15:04:44Z`) | 7.83% |
| `M1AntiLossSv` | `Micro64` | 3.4760 | 5.43% | `$64.04` (`2026-12-08 03:16:40Z`) | `$60.56` (`2026-12-08 12:18:41Z`) | 5.43% |
| `M1AntiLossSv` | `Control2000` | 98.4019 | 4.91% | `$2,002.13` (`2026-12-08 03:19:40Z`) | `$1,903.73` (`2026-12-09 15:00:44Z`) | 4.91% |
| `M2GreenOptSv` | `Micro64` | 1.7050 | 2.60% | `$65.68` (`2026-12-09 19:00:44Z`) | `$63.98` (`2026-12-09 19:36:44Z`) | 2.60% |
| `M2GreenOptSv` | `Control2000` | 43.7208 | 2.15% | `$2,038.07` (`2026-12-09 13:30:44Z`) | `$1,994.35` (`2026-12-09 15:00:44Z`) | 2.15% |
| `M3AntiLossSprtBounded` | `Micro64` | 59.9979 | 93.75% | `$64.00` (`2026-12-08 02:58:40Z`) | `$4.00` (`2026-12-09 21:00:21Z`) | 93.72% |
| `M3AntiLossSprtBounded` | `Control2000` | 1,524.4870 | 76.22% | `$2,000.00` (`2026-12-08 02:58:40Z`) | `$475.51` (`2026-12-09 21:00:21Z`) | 76.07% |

### 2.5 Trayectoria Completa de `PENDLEUSDT Short` en `M2GreenOptSv`

- **Entrada idéntica en ambos tiers**: `2026-12-08 06:25:38.442555193Z` @ `$0.9290`, `qty = 10.0`, `notional = $9.29` (fill ratio `44.24%` en `Micro64`, **`1.42%` stub en `Control2000`**), `liq_px = $1.10964`.
- **Extremos en `2,315` pulsos**: Máximo `MAE_1m = 757.80 bps` (`mark = $0.9994` a las `2026-12-09 15:36:44Z`), mínima `Dist. Liq = 11.03%`, peor `uPnL = $-0.7095`.
- **Cierre `EndOfStreamMtm` (`2026-12-09 21:00:21.221435062Z`, edad `38.58 h`)**: `exit_px = $0.9764`, `gross = $-0.4740`, `fees = $0.0072`, `funding = $-0.0048` (rebate recibido de `+$0.004778` en los 5 cortes), **`net = $-0.4764` (`-512.86 bps`)**.

| Hito UTC | Edad (`h`) | `Mark Px ($)` | `MAE_1m (bps)` | `Dist. Liq (%)` | `uPnL ($)` |
|---|---:|---:|---:|---:|---:|
| `2026-12-08 06:25:41Z` | 0.00 | 0.9295 | 5.38 | 19.38% | -0.0101 |
| `2026-12-08 10:25:41Z` | 4.00 | 0.9618 | 353.07 | 15.37% | -0.3333 |
| `2026-12-08 14:25:41Z` | 8.00 | 0.9614 | 348.76 | 15.42% | -0.3293 |
| `2026-12-08 18:25:42Z` | 12.00 | 0.9522 | 249.73 | 16.53% | -0.2372 |
| `2026-12-08 22:25:42Z` | 16.00 | 0.9625 | 360.60 | 15.29% | -0.3403 |
| `2026-12-09 02:25:43Z` | 20.00 | 0.9522 | 249.73 | 16.53% | -0.2372 |
| `2026-12-09 06:25:43Z` | 24.00 | 0.9459 | 181.92 | 17.31% | -0.1742 |
| `2026-12-09 10:25:43Z` | 28.00 | 0.9577 | 308.93 | 15.87% | -0.2923 |
| `2026-12-09 14:25:44Z` | 32.00 | 0.9665 | 403.66 | 14.81% | -0.3803 |
| `2026-12-09 18:25:44Z` | 36.00 | 0.9824 | 574.81 | 12.95% | -0.5394 |
| `2026-12-09 20:59:44Z` | 38.57 | 0.9750 | 495.16 | 13.81% | -0.4654 |

### 2.6 Listado Completo de Cierres `EndOfStreamMtm` en `M0 / M1 / M2` (`53` Registros al Minuto `42.04 h`)

| Brazo | Tier | Símbolo | Lado | `Edad (h)` | `Notional ($)` | `Gross ($)` | `Fee ($)` | `Funding Cost ($)` | `Net ($)` | `Net (bps)` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | `ADAUSDT` | `Short` | 17.51 | 20.99 | -0.7682 | 0.0162 | -0.0043 | -0.7800 | -371.58 |
| `M0Gen2Sv` | `Micro64` | `AVAXUSDT` | `Long` | 6.10 | 20.79 | -0.5950 | 0.0153 | +0.0021 | -0.6123 | -294.53 |
| `M0Gen2Sv` | `Micro64` | `DOGEUSDT` | `Short` | 17.49 | 20.99 | -0.5852 | 0.0161 | -0.0044 | -0.5969 | -284.35 |
| `M0Gen2Sv` | `Micro64` | `LINKUSDT` | `Long` | 5.99 | 20.77 | -0.6750 | 0.0152 | +0.0021 | -0.6923 | -333.32 |
| `M0Gen2Sv` | `Micro64` | `PENDLEUSDT` | `Long` | 4.65 | 20.83 | -0.3318 | 0.0154 | +0.0000 | -0.3472 | -166.73 |
| `M0Gen2Sv` | `Micro64` | `SOLUSDT` | `Short` | 28.01 | 17.64 | -0.9810 | 0.0138 | -0.0055 | -0.9893 | -560.82 |
| `M0Gen2Sv` | `Micro64` | `SUIUSDT` | `Short` | 17.55 | 17.36 | -0.5130 | 0.0133 | -0.0036 | -0.5227 | -301.04 |
| `M0Gen2Sv` | `Micro64` | `UNIUSDT` | `Long` | 3.93 | 20.62 | -0.2860 | 0.0153 | +0.0000 | -0.3013 | -146.14 |
| `M0Gen2Sv` | `Micro64` | `XLMUSDT` | `Long` | 5.31 | 20.92 | -0.5312 | 0.0154 | +0.0021 | -0.5487 | -262.32 |
| `M0Gen2Sv` | `Micro64` | `XRPUSDT` | `Short` | 1.40 | 20.98 | -0.6121 | 0.0161 | +0.0000 | -0.6282 | -299.40 |
| `M0Gen2Sv` | `Control2000` | `ADAUSDT` | `Long` | 0.88 | 656.19 | -0.5036 | 0.4919 | +0.0000 | -0.9955 | -15.17 |
| `M0Gen2Sv` | `Control2000` | `AVAXUSDT` | `Short` | 41.64 | 656.21 | -22.2666 | 0.5025 | -0.3349 | -22.4342 | -341.88 |
| `M0Gen2Sv` | `Control2000` | `DOGEUSDT` | `Long` | 3.72 | 656.21 | -8.3248 | 0.4876 | +0.0000 | -8.8124 | -134.29 |
| `M0Gen2Sv` | `Control2000` | `DOTUSDT` | `Long` | 3.60 | 656.23 | -6.8230 | 0.4884 | +0.0000 | -7.3115 | -111.42 |
| `M0Gen2Sv` | `Control2000` | `LINKUSDT` | `Long` | 5.99 | 656.13 | -21.3250 | 0.4804 | +0.0649 | -21.8702 | -333.32 |
| `M0Gen2Sv` | `Control2000` | `PENDLEUSDT` | `Short` | 27.92 | 655.52 | -33.8174 | 0.5102 | -0.2046 | -34.1230 | -520.55 |
| `M0Gen2Sv` | `Control2000` | `SOLUSDT` | `Short` | 17.56 | 653.57 | -35.4090 | 0.5097 | -0.1366 | -35.7821 | -547.49 |
| `M0Gen2Sv` | `Control2000` | `SUIUSDT` | `Long` | 6.10 | 650.52 | -18.9740 | 0.4775 | +0.0645 | -19.5159 | -300.00 |
| `M0Gen2Sv` | `Control2000` | `UNIUSDT` | `Short` | 1.40 | 3.80 | -0.1120 | 0.0029 | +0.0000 | -0.1149 | -302.48 |
| `M0Gen2Sv` | `Control2000` | `XRPUSDT` | `Long` | 5.99 | 656.21 | -14.7994 | 0.4840 | +0.0650 | -15.3483 | -233.89 |
| `M1AntiLossSv` | `Micro64` | `ADAUSDT` | `Short` | 0.04 | 20.91 | -0.0644 | 0.0157 | +0.0000 | -0.0801 | -38.31 |
| `M1AntiLossSv` | `Micro64` | `AVAXUSDT` | `Short` | 41.91 | 20.58 | -0.7733 | 0.0159 | -0.0106 | -0.7786 | -378.33 |
| `M1AntiLossSv` | `Micro64` | `DOGEUSDT` | `Long` | 5.84 | 20.99 | -0.7393 | 0.0153 | +0.0021 | -0.7567 | -360.52 |
| `M1AntiLossSv` | `Micro64` | `DOTUSDT` | `Long` | 33.70 | 20.98 | -0.3522 | 0.0155 | +0.0081 | -0.3758 | -179.15 |
| `M1AntiLossSv` | `Micro64` | `LINKUSDT` | `Short` | 1.40 | 20.99 | -0.5974 | 0.0161 | +0.0000 | -0.6135 | -292.30 |
| `M1AntiLossSv` | `Micro64` | `PENDLEUSDT` | `Short` | 1.40 | 15.14 | -0.4864 | 0.0116 | +0.0000 | -0.4980 | -329.03 |
| `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Long` | 0.88 | 18.62 | -0.0060 | 0.0140 | +0.0000 | -0.0200 | -10.72 |
| `M1AntiLossSv` | `Micro64` | `SUIUSDT` | `Short` | 1.40 | 17.39 | -0.4860 | 0.0133 | +0.0000 | -0.4993 | -287.11 |
| `M1AntiLossSv` | `Micro64` | `UNIUSDT` | `Long` | 5.99 | 20.78 | -0.4524 | 0.0153 | +0.0021 | -0.4698 | -226.04 |
| `M1AntiLossSv` | `Micro64` | `XRPUSDT` | `Long` | 5.99 | 20.92 | -0.4719 | 0.0154 | +0.0021 | -0.4894 | -233.89 |
| `M1AntiLossSv` | `Control2000` | `AVAXUSDT` | `Short` | 41.91 | 91.77 | -3.4485 | 0.0707 | -0.0471 | -3.4721 | -378.33 |
| `M1AntiLossSv` | `Control2000` | `DOGEUSDT` | `Short` | 17.49 | 656.20 | -18.2928 | 0.5022 | -0.1361 | -18.6589 | -284.35 |
| `M1AntiLossSv` | `Control2000` | `DOTUSDT` | `Long` | 33.70 | 84.84 | -1.4242 | 0.0628 | +0.0329 | -1.5199 | -179.15 |
| `M1AntiLossSv` | `Control2000` | `LINKUSDT` | `Long` | 5.84 | 655.86 | -18.0827 | 0.4820 | +0.0652 | -18.6298 | -284.05 |
| `M1AntiLossSv` | `Control2000` | `NEARUSDT` | `Long` | 6.09 | 655.99 | -48.4211 | 0.4654 | +0.0638 | -48.9502 | -746.21 |
| `M1AntiLossSv` | `Control2000` | `PENDLEUSDT` | `Short` | 1.40 | 15.14 | -0.4864 | 0.0116 | +0.0000 | -0.4980 | -329.03 |
| `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | 0.88 | 651.84 | -0.2100 | 0.4888 | +0.0000 | -0.6988 | -10.72 |
| `M1AntiLossSv` | `Control2000` | `SUIUSDT` | `Short` | 17.55 | 654.04 | -19.3230 | 0.5012 | -0.1350 | -19.6891 | -301.04 |
| `M1AntiLossSv` | `Control2000` | `UNIUSDT` | `Long` | 5.99 | 111.92 | -2.4360 | 0.0826 | +0.0111 | -2.5297 | -226.04 |
| `M1AntiLossSv` | `Control2000` | `XRPUSDT` | `Short` | 0.44 | 656.19 | -9.9866 | 0.4825 | +0.0000 | -10.4691 | -159.54 |
| `M2GreenOptSv` | `Micro64` | `AVAXUSDT` | `Long` | 4.26 | 20.60 | -0.4025 | 0.0152 | +0.0000 | -0.4177 | -202.80 |
| `M2GreenOptSv` | `Micro64` | `DOGEUSDT` | `Short` | 0.54 | 20.96 | -0.3741 | 0.0159 | +0.0000 | -0.3900 | -186.10 |
| `M2GreenOptSv` | `Micro64` | `DOTUSDT` | `Long` | 1.96 | 20.99 | -0.0393 | 0.0157 | +0.0000 | -0.0550 | -26.22 |
| `M2GreenOptSv` | `Micro64` | `PENDLEUSDT` | `Short` | 38.58 | 9.29 | -0.4740 | 0.0072 | -0.0048 | -0.4764 | -512.86 |
| `M2GreenOptSv` | `Micro64` | `UNIUSDT` | `Short` | 0.07 | 20.61 | -0.1166 | 0.0155 | +0.0000 | -0.1321 | -64.10 |
| `M2GreenOptSv` | `Micro64` | `XRPUSDT` | `Short` | 0.30 | 20.95 | -0.2418 | 0.0158 | +0.0000 | -0.2576 | -123.01 |
| `M2GreenOptSv` | `Control2000` | `AVAXUSDT` | `Long` | 4.26 | 188.32 | -3.6800 | 0.1392 | +0.0000 | -3.8192 | -202.80 |
| `M2GreenOptSv` | `Control2000` | `DOGEUSDT` | `Short` | 0.54 | 173.64 | -3.0994 | 0.1319 | +0.0000 | -3.2314 | -186.10 |
| `M2GreenOptSv` | `Control2000` | `DOTUSDT` | `Long` | 1.96 | 66.16 | -0.1239 | 0.0496 | +0.0000 | -0.1735 | -26.22 |
| `M2GreenOptSv` | `Control2000` | `LINKUSDT` | `Short` | 1.40 | 592.79 | -16.7895 | 0.4538 | +0.0000 | -17.2433 | -290.88 |
| `M2GreenOptSv` | `Control2000` | `PENDLEUSDT` | `Short` | 38.58 | 9.29 | -0.4740 | 0.0072 | -0.0048 | -0.4764 | -512.86 |
| `M2GreenOptSv` | `Control2000` | `UNIUSDT` | `Long` | 5.84 | 656.10 | -3.6239 | 0.3368 | +0.0218 | -3.9826 | -60.70 |
| `M2GreenOptSv` | `Control2000` | `XRPUSDT` | `Short` | 0.30 | 618.94 | -7.1452 | 0.4681 | +0.0000 | -7.6133 | -123.01 |

### 2.7 Verificación `uPnL` / Fee Taker `5.5 bps` (`file:line`) y Contraste Pulso MTM vs EOF

- **Confirmación exacta en código Rust (`SÍ` descuenta `5.50 bps` de cierre)**:
  - [`src/application/ablation_ledger.rs:L74-L80`](../src/application/ablation_ledger.rs#L74-L80): `bbo_px` marca `Long` al `bid` y `Short` al `ask` ejecutable.
  - [`src/application/ablation_ledger.rs:L327-L339`](../src/application/ablation_ledger.rs#L327-L339): `position_mtm_e8` llama `self.calc_fee(px, p.qty_e8, true)?` -> `FeeSchedule::bybit_vip0().taker_bps` = **`5.50 bps`** con redondeo `ceil` en `i128` ([`src/domain/fees.rs:L24-L31,L63-L95`](../src/domain/fees.rs#L24-L31)) y devuelve `gross - fee` (`L331`).
  - [`src/application/ablation_metrics.rs:L157-L159`](../src/application/ablation_metrics.rs#L157-L159) y [`src/application/ablation_telemetry.rs:L181,L201`](../src/application/ablation_telemetry.rs#L181): `equity_mtm_e8 = wallet_e8 + upnl` ya netea el costo Taker de salida idéntico al usado por `close_all_eof_mtm` ([`ablation_ledger.rs:L311-L326`](../src/application/ablation_ledger.rs#L311-L326)). En el Anexo 7.3 se usa `cost_i = max(0, -uPnL_i)` sin restar `5.5 bps` dos veces.

| Brazo | Tier | `Penúltimo #2521 MTM ($)` | `Último #2522 MTM ($)` | `EOF Final Wallet ($)` | `Diff #2522 -> EOF ($)` | `Cierres Mid-Gap` | `Trades EOF` |
|---|---|---:|---:|---:|---:|---|---:|
| `M0Gen2Sv` | `Micro64` | 60.7952 | 60.8129 | 60.7389 | -0.0740 | 0 (`$+0.0000`) | 10 |
| `M0Gen2Sv` | `Control2000` | 1,900.5594 | 1,903.8386 | 1,905.4224 | +1.5838 | 0 (`$+0.0000`) | 10 |
| `M1AntiLossSv` | `Micro64` | 61.5962 | 61.5896 | 61.6204 | +0.0309 | 0 (`$+0.0000`) | 10 |
| `M1AntiLossSv` | `Control2000` | 1,916.1224 | 1,916.7652 | 1,917.6605 | +0.8952 | 0 (`$+0.0000`) | 10 |
| `M2GreenOptSv` | `Micro64` | 65.5697 | 65.5477 | 65.5117 | -0.0360 | 1 (`$+0.0169`) | 6 |
| `M2GreenOptSv` | `Control2000` | 2,047.6847 | 2,046.4191 | 2,044.9443 | -1.4748 | 1 (`$+0.0787`) | 7 |
| `M3AntiLossSprtBounded` | `Micro64` | 4.0400 | 4.0206 | 4.0021 | -0.0185 | 1 (`$-0.0074`) | 1 |
| `M3AntiLossSprtBounded` | `Control2000` | 481.3836 | 478.5879 | 475.5130 | -3.0749 | 2 (`$-1.5556`) | 3 |

*(Las pequeñas diferencias entre `#2522` (`20:59:44Z`) y `EOF` (`21:00:21Z`) corresponden exclusivamente a `37 s` de movimiento de BBO más `1` cierre TP de `SUIUSDT Long` en `M2` a las `21:00:07Z` y `3` cierres `M3` antes del corte final).* 

---

## 3. AUDITORÍA #3 — Erosión y Pérdidas por *Funding* en `TakeProfitSv` + Anomalía `C03`

### 3.1 Resumen Agregado en `TakeProfitSv` (`funding_e8 != 0`)

| Brazo | Tier | `N TP fund!=0` | `Pagados (>0)` | `Rebates (<0)` | `Net <= 0` | `Erosión > 20%` | `Funding Pagado Bruto ($)` | `Costo Medio en Pagados (bps)` | `Funding Neto ($)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | 28 | 14 | 14 | 1 | 14 | 0.04293 | +1.47 | +0.00958 |
| `M0Gen2Sv` | `Control2000` | 26 | 14 | 12 | 3 | 14 | 1.50651 | +1.64 | +0.66331 |
| `M1AntiLossSv` | `Micro64` | 24 | 13 | 11 | 1 | 12 | 0.02462 | +1.17 | -0.00127 |
| `M1AntiLossSv` | `Control2000` | 27 | 15 | 12 | 0 | 15 | 0.90213 | +1.20 | +0.42356 |
| `M2GreenOptSv` | `Micro64` | 15 | 6 | 9 | 0 | 3 | 0.01942 | +1.80 | +0.00060 |
| `M2GreenOptSv` | `Control2000` | 15 | 6 | 9 | 0 | 3 | 0.44329 | +1.66 | -0.05786 |

- **Lectura estructural**: en `M0` (`6 bps` TP bruto = `2 bps` netos tras `4 bps` de fees Maker), **el `100%` (`28/28`)** de los trades que pagaron funding sufrieron erosión `> 20%` de su ganancia esperada y `4` cerraron en **pérdida neta** (hasta `-1.48 bps`). En `M1`, `27/28` (`96.4%`) sufrieron erosión `> 20%` y `1` cerró en pérdida neta. En `M2` (`10–16 bps` TP dinámico), **ninguno (`0/30`) cerró en pérdida neta**, pero `6/12` trades pagadores (`3` en `Micro64`, `3` en `Control2000`) perdieron **`> 20%`** (hasta **`46.3%`** de erosión en `AVAXUSDT Long` `26.2h`, cobrando `+3.39 bps` en lugar de los `+6.31 bps` esperados sin funding). Indexar `tp_px` a `accrued_funding_e8` habría recuperado **`$0.0194` (`+1.80 bps`)** en `M2 Micro64` y **`$0.4433` (`+1.66 bps`)** en `M2 Control2000` sobre los TPs pagadores (o protegido los `5` TPs perdedores de `M0/M1`).

### 3.2 Todos los Cierres `TakeProfitSv` de `M2` (`30`) y Pérdidas Netas de `M0/M1` (`5`)

| Brazo | Tier | Símbolo | Lado | `Hold (h)` | `Notional ($)` | `Gross ($)` | `Fees ($)` | `Funding Cost ($)` | `Fund (bps)` | `Net ($)` | `Net (bps)` | `Erosión (%)` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | `XRPUSDT` | `Long` | 22.06 | 20.94 | +0.01300 | 0.00838 | +0.00616 | +2.94 | -0.00154 | -0.74 | +133.4% |
| `M0Gen2Sv` | `Control2000` | `XRPUSDT` | `Long` | 22.06 | 656.24 | +0.40720 | 0.26258 | +0.19304 | +2.94 | -0.04842 | -0.74 | +133.5% |
| `M0Gen2Sv` | `Control2000` | `LINKUSDT` | `Long` | 22.80 | 656.13 | +0.43900 | 0.26254 | +0.19151 | +2.92 | -0.01505 | -0.23 | +108.5% |
| `M0Gen2Sv` | `Control2000` | `DOTUSDT` | `Long` | 29.84 | 656.24 | +0.48440 | 0.26259 | +0.25469 | +3.88 | -0.03288 | -0.50 | +114.8% |
| `M1AntiLossSv` | `Micro64` | `XRPUSDT` | `Long` | 22.05 | 3.95 | +0.00245 | 0.00158 | +0.00116 | +2.94 | -0.00029 | -0.74 | +133.4% |
| `M2GreenOptSv` | `Micro64` | `DOGEUSDT` | `Short` | 11.63 | 20.97 | +0.03052 | 0.00838 | -0.00212 | -1.01 | +0.02426 | +11.57 | -9.6% |
| `M2GreenOptSv` | `Control2000` | `DOGEUSDT` | `Short` | 11.63 | 656.23 | +0.95501 | 0.26230 | -0.06647 | -1.01 | +0.75918 | +11.57 | -9.6% |
| `M2GreenOptSv` | `Micro64` | `NEARUSDT` | `Short` | 10.97 | 20.87 | +0.02160 | 0.00834 | -0.00211 | -1.01 | +0.01537 | +7.37 | -15.9% |
| `M2GreenOptSv` | `Control2000` | `NEARUSDT` | `Short` | 10.97 | 347.76 | +0.36000 | 0.13903 | -0.03524 | -1.01 | +0.25621 | +7.37 | -15.9% |
| `M2GreenOptSv` | `Micro64` | `ADAUSDT` | `Long` | 0.24 | 20.91 | +0.03260 | 0.00837 | +0.00209 | +1.00 | +0.02214 | +10.59 | +8.6% |
| `M2GreenOptSv` | `Control2000` | `ADAUSDT` | `Long` | 0.24 | 656.13 | +1.02280 | 0.26266 | +0.06561 | +1.00 | +0.69453 | +10.59 | +8.6% |
| `M2GreenOptSv` | `Micro64` | `UNIUSDT` | `Long` | 3.46 | 20.84 | +0.02120 | 0.00834 | +0.00205 | +0.98 | +0.01081 | +5.19 | +15.9% |
| `M2GreenOptSv` | `Control2000` | `UNIUSDT` | `Long` | 3.46 | 655.86 | +0.66720 | 0.26248 | +0.06455 | +0.98 | +0.34017 | +5.19 | +15.9% |
| `M2GreenOptSv` | `Micro64` | `NEARUSDT` | `Short` | 10.47 | 20.89 | +0.02160 | 0.00835 | -0.00422 | -2.02 | +0.01746 | +8.36 | -31.8% |
| `M2GreenOptSv` | `Control2000` | `NEARUSDT` | `Short` | 10.47 | 656.14 | +0.67830 | 0.26232 | -0.13241 | -2.02 | +0.54839 | +8.36 | -31.8% |
| `M2GreenOptSv` | `Micro64` | `XRPUSDT` | `Short` | 10.14 | 18.17 | +0.01856 | 0.00726 | -0.00183 | -1.01 | +0.01313 | +7.23 | -16.2% |
| `M2GreenOptSv` | `Control2000` | `XRPUSDT` | `Short` | 10.14 | 18.17 | +0.01856 | 0.00726 | -0.00183 | -1.01 | +0.01313 | +7.23 | -16.2% |
| `M2GreenOptSv` | `Micro64` | `DOGEUSDT` | `Short` | 0.78 | 20.97 | +0.02586 | 0.00838 | -0.00210 | -1.00 | +0.01958 | +9.34 | -12.0% |
| `M2GreenOptSv` | `Control2000` | `DOGEUSDT` | `Short` | 0.78 | 656.24 | +0.80934 | 0.26233 | -0.06568 | -1.00 | +0.61268 | +9.34 | -12.0% |
| `M2GreenOptSv` | `Micro64` | `UNIUSDT` | `Long` | 19.02 | 6.28 | +0.00640 | 0.00252 | +0.00123 | +1.96 | +0.00265 | +4.22 | +31.7% |
| `M2GreenOptSv` | `Control2000` | `UNIUSDT` | `Long` | 19.02 | 6.28 | +0.00640 | 0.00252 | +0.00123 | +1.96 | +0.00265 | +4.22 | +31.7% |
| `M2GreenOptSv` | `Micro64` | `AVAXUSDT` | `Long` | 26.20 | 20.94 | +0.02160 | 0.00838 | +0.00612 | +2.92 | +0.00710 | +3.39 | +46.3% |
| `M2GreenOptSv` | `Control2000` | `AVAXUSDT` | `Long` | 26.20 | 656.16 | +0.67680 | 0.26260 | +0.19168 | +2.92 | +0.22252 | +3.39 | +46.3% |
| `M2GreenOptSv` | `Micro64` | `DOTUSDT` | `Long` | 25.61 | 20.95 | +0.02340 | 0.00839 | +0.00611 | +2.91 | +0.00891 | +4.25 | +40.7% |
| `M2GreenOptSv` | `Control2000` | `DOTUSDT` | `Long` | 25.61 | 268.44 | +0.29976 | 0.10743 | +0.07825 | +2.91 | +0.11408 | +4.25 | +40.7% |
| `M2GreenOptSv` | `Micro64` | `SUIUSDT` | `Long` | 0.35 | 18.24 | +0.02100 | 0.00730 | +0.00182 | +1.00 | +0.01187 | +6.51 | +13.3% |
| `M2GreenOptSv` | `Control2000` | `SUIUSDT` | `Long` | 0.35 | 419.59 | +0.48300 | 0.16793 | +0.04197 | +1.00 | +0.27310 | +6.51 | +13.3% |
| `M2GreenOptSv` | `Micro64` | `NEARUSDT` | `Short` | 2.57 | 20.81 | +0.02160 | 0.00832 | -0.00210 | -1.01 | +0.01538 | +7.39 | -15.8% |
| `M2GreenOptSv` | `Control2000` | `NEARUSDT` | `Short` | 2.57 | 656.03 | +0.68100 | 0.26228 | -0.06608 | -1.01 | +0.48480 | +7.39 | -15.8% |
| `M2GreenOptSv` | `Micro64` | `DOGEUSDT` | `Short` | 1.77 | 0.70 | +0.00098 | 0.00028 | -0.00007 | -1.01 | +0.00077 | +11.04 | -10.0% |
| `M2GreenOptSv` | `Control2000` | `DOGEUSDT` | `Short` | 1.77 | 0.70 | +0.00098 | 0.00028 | -0.00007 | -1.01 | +0.00077 | +11.04 | -10.0% |
| `M2GreenOptSv` | `Control2000` | `XRPUSDT` | `Short` | 2.01 | 656.23 | +0.72414 | 0.26235 | -0.06639 | -1.01 | +0.52818 | +8.05 | -14.4% |
| `M2GreenOptSv` | `Micro64` | `LINKUSDT` | `Short` | 3.06 | 20.83 | +0.02240 | 0.00833 | -0.00213 | -1.02 | +0.01620 | +7.78 | -15.1% |
| `M2GreenOptSv` | `Control2000` | `LINKUSDT` | `Short` | 3.06 | 655.55 | +0.70480 | 0.26208 | -0.06698 | -1.02 | +0.50970 | +7.78 | -15.1% |
| `M2GreenOptSv` | `Micro64` | `UNIUSDT` | `Short` | 4.58 | 20.96 | +0.02160 | 0.00838 | -0.00215 | -1.02 | +0.01537 | +7.33 | -16.2% |

<details>
<summary>Tabla completa adicional: los 100 cierres TakeProfitSv restantes de M0 y M1 con funding_e8 != 0 (net &gt; 0)</summary>

| Brazo | Tier | Símbolo | Lado | `Hold (h)` | `Notional ($)` | `Gross ($)` | `Fees ($)` | `Funding Cost ($)` | `Fund (bps)` | `Net ($)` | `Net (bps)` | `Erosión (%)` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Control2000` | `DOTUSDT` | `Long` | 0.12 | 656.21 | +0.49348 | 0.26258 | +0.06556 | +1.00 | +0.16534 | +2.52 | +28.4% |
| `M0Gen2Sv` | `Micro64` | `SUIUSDT` | `Short` | 5.29 | 17.68 | +0.01200 | 0.00707 | -0.00177 | -1.00 | +0.00670 | +3.79 | -36.0% |
| `M0Gen2Sv` | `Control2000` | `SUIUSDT` | `Short` | 5.30 | 654.35 | +0.44400 | 0.26165 | -0.06559 | -1.00 | +0.24794 | +3.79 | -36.0% |
| `M0Gen2Sv` | `Micro64` | `XRPUSDT` | `Short` | 1.16 | 20.97 | +0.01330 | 0.00838 | -0.00210 | -1.00 | +0.00702 | +3.35 | -42.8% |
| `M0Gen2Sv` | `Micro64` | `DOTUSDT` | `Long` | 2.16 | 20.97 | +0.01568 | 0.00839 | +0.00208 | +0.99 | +0.00521 | +2.48 | +28.6% |
| `M0Gen2Sv` | `Control2000` | `SOLUSDT` | `Long` | 0.99 | 655.93 | +0.44000 | 0.26246 | +0.06544 | +1.00 | +0.11210 | +1.71 | +36.9% |
| `M0Gen2Sv` | `Micro64` | `LINKUSDT` | `Long` | 2.39 | 20.91 | +0.01400 | 0.00837 | +0.00207 | +0.99 | +0.00356 | +1.70 | +36.8% |
| `M0Gen2Sv` | `Control2000` | `LINKUSDT` | `Long` | 2.39 | 655.60 | +0.43900 | 0.26233 | +0.06506 | +0.99 | +0.11161 | +1.70 | +36.8% |
| `M0Gen2Sv` | `Micro64` | `XLMUSDT` | `Long` | 5.13 | 20.89 | +0.01690 | 0.00836 | +0.00207 | +0.99 | +0.00647 | +3.10 | +24.2% |
| `M0Gen2Sv` | `Control2000` | `ADAUSDT` | `Long` | 2.93 | 656.12 | +0.50510 | 0.26255 | +0.06516 | +0.99 | +0.17739 | +2.70 | +26.9% |
| `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Long` | 3.02 | 20.93 | +0.01400 | 0.00837 | +0.00206 | +0.98 | +0.00357 | +1.71 | +36.5% |
| `M0Gen2Sv` | `Control2000` | `XLMUSDT` | `Long` | 5.71 | 656.19 | +0.53090 | 0.26258 | +0.06493 | +0.99 | +0.20338 | +3.10 | +24.2% |
| `M0Gen2Sv` | `Control2000` | `XRPUSDT` | `Long` | 4.47 | 656.19 | +0.41135 | 0.26256 | +0.06504 | +0.99 | +0.08375 | +1.28 | +43.7% |
| `M0Gen2Sv` | `Micro64` | `DOGEUSDT` | `Short` | 10.75 | 20.98 | +0.01305 | 0.00839 | -0.00212 | -1.01 | +0.00678 | +3.23 | -45.5% |
| `M0Gen2Sv` | `Micro64` | `UNIUSDT` | `Short` | 11.89 | 20.63 | +0.01590 | 0.00825 | -0.00208 | -1.01 | +0.00973 | +4.71 | -27.1% |
| `M0Gen2Sv` | `Control2000` | `UNIUSDT` | `Short` | 11.89 | 655.97 | +0.50550 | 0.26229 | -0.06598 | -1.01 | +0.30920 | +4.71 | -27.1% |
| `M0Gen2Sv` | `Control2000` | `DOGEUSDT` | `Short` | 11.90 | 656.21 | +0.41013 | 0.26240 | -0.06661 | -1.01 | +0.21433 | +3.27 | -45.1% |
| `M0Gen2Sv` | `Control2000` | `UNIUSDT` | `Short` | 0.03 | 483.23 | +0.37440 | 0.19322 | -0.04830 | -1.00 | +0.22948 | +4.75 | -26.7% |
| `M0Gen2Sv` | `Micro64` | `DOGEUSDT` | `Short` | 0.29 | 20.95 | +0.01311 | 0.00838 | -0.00210 | -1.00 | +0.00683 | +3.26 | -44.3% |
| `M0Gen2Sv` | `Control2000` | `NEARUSDT` | `Short` | 0.04 | 655.97 | +0.44960 | 0.26230 | -0.06570 | -1.00 | +0.25300 | +3.86 | -35.1% |
| `M0Gen2Sv` | `Micro64` | `SUIUSDT` | `Short` | 0.34 | 17.49 | +0.01200 | 0.00699 | -0.00175 | -1.00 | +0.00676 | +3.86 | -35.0% |
| `M0Gen2Sv` | `Control2000` | `XLMUSDT` | `Short` | 0.80 | 656.14 | +0.53870 | 0.26235 | -0.06578 | -1.00 | +0.34213 | +5.21 | -23.8% |
| `M0Gen2Sv` | `Micro64` | `LINKUSDT` | `Short` | 1.45 | 20.40 | +0.01400 | 0.00816 | -0.00204 | -1.00 | +0.00789 | +3.87 | -35.0% |
| `M0Gen2Sv` | `Control2000` | `SOLUSDT` | `Long` | 2.14 | 651.09 | +0.44000 | 0.26052 | +0.06463 | +0.99 | +0.11485 | +1.76 | +36.0% |
| `M0Gen2Sv` | `Micro64` | `PENDLEUSDT` | `Long` | 1.79 | 20.71 | +0.01320 | 0.00829 | +0.00205 | +0.99 | +0.00286 | +1.38 | +41.8% |
| `M0Gen2Sv` | `Control2000` | `ADAUSDT` | `Long` | 5.87 | 656.13 | +0.50010 | 0.26255 | +0.06416 | +0.98 | +0.17338 | +2.64 | +27.0% |
| `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Long` | 8.40 | 20.87 | +0.01380 | 0.00835 | +0.00202 | +0.97 | +0.00343 | +1.64 | +37.0% |
| `M0Gen2Sv` | `Micro64` | `ADAUSDT` | `Short` | 20.75 | 20.94 | +0.01640 | 0.00837 | -0.00422 | -2.01 | +0.01225 | +5.85 | -52.6% |
| `M0Gen2Sv` | `Micro64` | `UNIUSDT` | `Long` | 0.32 | 20.80 | +0.01620 | 0.00832 | +0.00208 | +1.00 | +0.00580 | +2.79 | +26.4% |
| `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Short` | 1.06 | 20.80 | +0.01420 | 0.00832 | -0.00208 | -1.00 | +0.00796 | +3.83 | -35.4% |
| `M0Gen2Sv` | `Micro64` | `AVAXUSDT` | `Short` | 21.85 | 20.81 | +0.01480 | 0.00832 | -0.00629 | -3.02 | +0.01277 | +6.13 | -97.1% |
| `M0Gen2Sv` | `Control2000` | `SOLUSDT` | `Short` | 9.23 | 651.64 | +0.44000 | 0.26057 | -0.06565 | -1.01 | +0.24508 | +3.76 | -36.6% |
| `M0Gen2Sv` | `Control2000` | `XLMUSDT` | `Short` | 9.86 | 656.18 | +0.54140 | 0.26236 | -0.06560 | -1.00 | +0.34464 | +5.25 | -23.5% |
| `M0Gen2Sv` | `Micro64` | `SUIUSDT` | `Short` | 10.94 | 17.47 | +0.01200 | 0.00699 | -0.00177 | -1.01 | +0.00679 | +3.89 | -35.4% |
| `M0Gen2Sv` | `Micro64` | `DOGEUSDT` | `Short` | 11.35 | 20.97 | +0.01314 | 0.00839 | -0.00213 | -1.01 | +0.00688 | +3.28 | -44.7% |
| `M0Gen2Sv` | `Control2000` | `DOGEUSDT` | `Short` | 11.36 | 656.24 | +0.41118 | 0.26242 | -0.06653 | -1.01 | +0.21529 | +3.28 | -44.7% |
| `M0Gen2Sv` | `Micro64` | `PENDLEUSDT` | `Long` | 3.22 | 20.14 | +0.01260 | 0.00806 | +0.00199 | +0.99 | +0.00255 | +1.26 | +43.9% |
| `M0Gen2Sv` | `Control2000` | `ADAUSDT` | `Long` | 2.85 | 656.22 | +0.50830 | 0.26259 | +0.06527 | +0.99 | +0.18045 | +2.75 | +26.6% |
| `M0Gen2Sv` | `Control2000` | `UNIUSDT` | `Long` | 18.42 | 655.87 | +0.50220 | 0.26245 | +0.12704 | +1.94 | +0.11271 | +1.72 | +53.0% |
| `M0Gen2Sv` | `Micro64` | `LINKUSDT` | `Long` | 18.75 | 20.89 | +0.01400 | 0.00836 | +0.00406 | +1.95 | +0.00158 | +0.76 | +72.0% |
| `M0Gen2Sv` | `Micro64` | `NEARUSDT` | `Long` | 11.61 | 20.74 | +0.01420 | 0.00830 | +0.00203 | +0.98 | +0.00387 | +1.87 | +34.4% |
| `M0Gen2Sv` | `Control2000` | `SUIUSDT` | `Long` | 26.35 | 651.02 | +0.43200 | 0.26050 | +0.15499 | +2.38 | +0.01651 | +0.25 | +90.4% |
| `M0Gen2Sv` | `Micro64` | `XLMUSDT` | `Long` | 26.50 | 20.99 | +0.01670 | 0.00840 | +0.00609 | +2.90 | +0.00221 | +1.05 | +73.3% |
| `M0Gen2Sv` | `Micro64` | `DOTUSDT` | `Long` | 26.58 | 20.97 | +0.01552 | 0.00839 | +0.00608 | +2.90 | +0.00105 | +0.50 | +85.2% |
| `M0Gen2Sv` | `Control2000` | `DOGEUSDT` | `Short` | 1.44 | 656.23 | +0.52352 | 0.26239 | -0.06579 | -1.00 | +0.32693 | +4.98 | -25.2% |
| `M0Gen2Sv` | `Micro64` | `PENDLEUSDT` | `Short` | 0.41 | 20.84 | +0.01260 | 0.00833 | -0.00209 | -1.00 | +0.00635 | +3.05 | -48.9% |
| `M0Gen2Sv` | `Micro64` | `DOTUSDT` | `Long` | 1.47 | 20.96 | +0.01552 | 0.00839 | +0.00208 | +0.99 | +0.00505 | +2.41 | +29.2% |
| `M0Gen2Sv` | `Micro64` | `XRPUSDT` | `Short` | 2.76 | 7.93 | +0.00490 | 0.00317 | -0.00081 | -1.02 | +0.00254 | +3.20 | -46.7% |
| `M0Gen2Sv` | `Control2000` | `NEARUSDT` | `Short` | 4.30 | 656.20 | +0.46260 | 0.26239 | -0.06733 | -1.03 | +0.26754 | +4.08 | -33.6% |
| `M0Gen2Sv` | `Control2000` | `XLMUSDT` | `Short` | 16.13 | 656.18 | +0.54500 | 0.26236 | -0.13434 | -2.05 | +0.41698 | +6.35 | -47.5% |
| `M1AntiLossSv` | `Control2000` | `XLMUSDT` | `Long` | 0.15 | 656.19 | +0.53610 | 0.26258 | +0.06557 | +1.00 | +0.20795 | +3.17 | +24.0% |
| `M1AntiLossSv` | `Micro64` | `DOTUSDT` | `Long` | 0.11 | 20.96 | +0.01576 | 0.00839 | +0.00209 | +1.00 | +0.00528 | +2.52 | +28.4% |
| `M1AntiLossSv` | `Control2000` | `DOTUSDT` | `Long` | 0.11 | 507.22 | +0.38144 | 0.20296 | +0.05067 | +1.00 | +0.12780 | +2.52 | +28.4% |
| `M1AntiLossSv` | `Micro64` | `SUIUSDT` | `Short` | 0.26 | 17.70 | +0.01200 | 0.00708 | -0.00177 | -1.00 | +0.00670 | +3.78 | -36.0% |
| `M1AntiLossSv` | `Control2000` | `SUIUSDT` | `Short` | 0.26 | 70.79 | +0.04800 | 0.02831 | -0.00709 | -1.00 | +0.02679 | +3.78 | -36.0% |
| `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Long` | 3.40 | 18.02 | +0.01200 | 0.00721 | +0.00178 | +0.99 | +0.00300 | +1.67 | +37.3% |
| `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | 3.40 | 654.76 | +0.43600 | 0.26199 | +0.06484 | +0.99 | +0.10916 | +1.67 | +37.3% |
| `M1AntiLossSv` | `Micro64` | `UNIUSDT` | `Long` | 2.19 | 20.91 | +0.01590 | 0.00837 | +0.00208 | +0.99 | +0.00546 | +2.61 | +27.6% |
| `M1AntiLossSv` | `Control2000` | `UNIUSDT` | `Long` | 2.19 | 656.05 | +0.49890 | 0.26252 | +0.06512 | +0.99 | +0.17126 | +2.61 | +27.6% |
| `M1AntiLossSv` | `Micro64` | `XRPUSDT` | `Long` | 5.18 | 20.98 | +0.01315 | 0.00839 | +0.00151 | +0.72 | +0.00325 | +1.55 | +31.7% |
| `M1AntiLossSv` | `Micro64` | `LINKUSDT` | `Short` | 7.14 | 20.69 | +0.01400 | 0.00827 | -0.00207 | -1.00 | +0.00780 | +3.77 | -36.2% |
| `M1AntiLossSv` | `Control2000` | `LINKUSDT` | `Short` | 7.14 | 364.28 | +0.24650 | 0.14566 | -0.03653 | -1.00 | +0.13737 | +3.77 | -36.2% |
| `M1AntiLossSv` | `Control2000` | `ADAUSDT` | `Short` | 6.84 | 656.24 | +0.50950 | 0.26239 | -0.06573 | -1.00 | +0.31283 | +4.77 | -26.6% |
| `M1AntiLossSv` | `Control2000` | `DOGEUSDT` | `Short` | 11.62 | 656.23 | +0.40929 | 0.26241 | -0.04005 | -0.61 | +0.18693 | +2.85 | -27.3% |
| `M1AntiLossSv` | `Control2000` | `DOGEUSDT` | `Short` | 0.96 | 656.20 | +0.41064 | 0.26240 | -0.01374 | -0.21 | +0.16198 | +2.47 | -9.3% |
| `M1AntiLossSv` | `Micro64` | `XLMUSDT` | `Short` | 12.03 | 20.88 | +0.01720 | 0.00835 | -0.00420 | -2.01 | +0.01306 | +6.25 | -47.5% |
| `M1AntiLossSv` | `Micro64` | `PENDLEUSDT` | `Short` | 10.66 | 9.29 | +0.00600 | 0.00371 | -0.00188 | -2.02 | +0.00416 | +4.48 | -82.3% |
| `M1AntiLossSv` | `Micro64` | `DOGEUSDT` | `Long` | 2.70 | 20.98 | +0.01299 | 0.00840 | +0.00208 | +0.99 | +0.00252 | +1.20 | +45.2% |
| `M1AntiLossSv` | `Control2000` | `XRPUSDT` | `Long` | 3.33 | 656.18 | +0.41145 | 0.26255 | +0.06458 | +0.98 | +0.08431 | +1.28 | +43.4% |
| `M1AntiLossSv` | `Micro64` | `LINKUSDT` | `Long` | 3.18 | 20.66 | +0.01400 | 0.00827 | +0.00102 | +0.49 | +0.00471 | +2.28 | +17.8% |
| `M1AntiLossSv` | `Control2000` | `LINKUSDT` | `Long` | 3.28 | 655.99 | +0.44450 | 0.26249 | +0.06381 | +0.97 | +0.11820 | +1.80 | +35.1% |
| `M1AntiLossSv` | `Control2000` | `SUIUSDT` | `Long` | 3.41 | 65.20 | +0.04400 | 0.02609 | +0.00642 | +0.98 | +0.01149 | +1.76 | +35.8% |
| `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Long` | 5.79 | 18.18 | +0.01200 | 0.00727 | +0.00176 | +0.97 | +0.00296 | +1.63 | +37.3% |
| `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | 5.79 | 654.37 | +0.43200 | 0.26184 | +0.06346 | +0.97 | +0.10671 | +1.63 | +37.3% |
| `M1AntiLossSv` | `Control2000` | `SUIUSDT` | `Short` | 5.56 | 653.57 | +0.44400 | 0.26134 | -0.06265 | -0.96 | +0.24531 | +3.75 | -34.3% |
| `M1AntiLossSv` | `Micro64` | `NEARUSDT` | `Short` | 22.20 | 20.74 | +0.01440 | 0.00829 | -0.00633 | -3.05 | +0.01244 | +6.00 | -103.7% |
| `M1AntiLossSv` | `Control2000` | `NEARUSDT` | `Short` | 22.20 | 340.53 | +0.23640 | 0.13617 | -0.10393 | -3.05 | +0.20417 | +6.00 | -103.7% |
| `M1AntiLossSv` | `Control2000` | `DOGEUSDT` | `Short` | 10.98 | 0.29 | +0.00018 | 0.00011 | -0.00003 | -1.01 | +0.00009 | +3.28 | -44.8% |
| `M1AntiLossSv` | `Micro64` | `ADAUSDT` | `Long` | 9.42 | 20.90 | +0.01620 | 0.00836 | +0.00207 | +0.99 | +0.00577 | +2.76 | +26.4% |
| `M1AntiLossSv` | `Control2000` | `ADAUSDT` | `Long` | 9.42 | 31.22 | +0.02420 | 0.01249 | +0.00309 | +0.99 | +0.00862 | +2.76 | +26.4% |
| `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | 12.10 | 656.10 | +0.43200 | 0.26253 | +0.06445 | +0.98 | +0.10502 | +1.60 | +38.0% |
| `M1AntiLossSv` | `Control2000` | `NEARUSDT` | `Short` | 1.26 | 147.73 | +0.10440 | 0.05907 | -0.01493 | -1.01 | +0.06026 | +4.08 | -32.9% |
| `M1AntiLossSv` | `Micro64` | `NEARUSDT` | `Short` | 4.59 | 20.86 | +0.01480 | 0.00834 | -0.00212 | -1.01 | +0.00857 | +4.11 | -32.8% |
| `M1AntiLossSv` | `Control2000` | `XRPUSDT` | `Long` | 16.13 | 386.15 | +0.24050 | 0.15451 | +0.07626 | +1.97 | +0.00973 | +0.25 | +88.7% |
| `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Long` | 3.21 | 18.21 | +0.01200 | 0.00729 | +0.00181 | +0.99 | +0.00290 | +1.59 | +38.4% |
| `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Long` | 3.21 | 655.67 | +0.43200 | 0.26235 | +0.06507 | +0.99 | +0.10457 | +1.59 | +38.4% |
| `M1AntiLossSv` | `Control2000` | `ADAUSDT` | `Long` | 3.20 | 656.20 | +0.50750 | 0.26258 | +0.06516 | +0.99 | +0.17976 | +2.74 | +26.6% |
| `M1AntiLossSv` | `Micro64` | `DOGEUSDT` | `Long` | 16.17 | 0.34 | +0.00021 | 0.00014 | +0.00007 | +1.97 | +0.00000 | +0.11 | +94.5% |
| `M1AntiLossSv` | `Micro64` | `SUIUSDT` | `Long` | 18.52 | 5.96 | +0.00400 | 0.00239 | +0.00118 | +1.97 | +0.00044 | +0.73 | +73.0% |
| `M1AntiLossSv` | `Control2000` | `LINKUSDT` | `Long` | 18.75 | 15.67 | +0.01050 | 0.00627 | +0.00305 | +1.95 | +0.00118 | +0.76 | +72.0% |
| `M1AntiLossSv` | `Micro64` | `UNIUSDT` | `Long` | 25.71 | 20.71 | +0.01560 | 0.00829 | +0.00601 | +2.90 | +0.00130 | +0.63 | +82.2% |
| `M1AntiLossSv` | `Control2000` | `UNIUSDT` | `Long` | 26.16 | 621.99 | +0.46860 | 0.24889 | +0.18057 | +2.90 | +0.03914 | +0.63 | +82.2% |
| `M1AntiLossSv` | `Micro64` | `SUIUSDT` | `Short` | 3.11 | 17.95 | +0.01200 | 0.00718 | -0.00182 | -1.02 | +0.00665 | +3.70 | -37.8% |
| `M1AntiLossSv` | `Control2000` | `SOLUSDT` | `Short` | 4.29 | 654.55 | +0.42400 | 0.26174 | -0.06657 | -1.02 | +0.22883 | +3.50 | -41.0% |
| `M1AntiLossSv` | `Control2000` | `XRPUSDT` | `Short` | 3.44 | 656.25 | +0.40700 | 0.26242 | -0.06716 | -1.02 | +0.21175 | +3.23 | -46.5% |
| `M1AntiLossSv` | `Micro64` | `SOLUSDT` | `Short` | 4.34 | 12.33 | +0.00800 | 0.00493 | -0.00126 | -1.02 | +0.00433 | +3.51 | -40.9% |
| `M1AntiLossSv` | `Micro64` | `NEARUSDT` | `Short` | 7.08 | 20.90 | +0.01500 | 0.00836 | -0.00218 | -1.04 | +0.00883 | +4.22 | -32.9% |
| `M1AntiLossSv` | `Control2000` | `ADAUSDT` | `Short` | 6.40 | 1.68 | +0.00130 | 0.00067 | -0.00017 | -1.02 | +0.00080 | +4.74 | -27.4% |
| `M1AntiLossSv` | `Micro64` | `ADAUSDT` | `Short` | 9.75 | 0.38 | +0.00030 | 0.00015 | -0.00004 | -1.03 | +0.00019 | +4.86 | -27.0% |
| `M1AntiLossSv` | `Micro64` | `LINKUSDT` | `Short` | 9.98 | 21.00 | +0.01450 | 0.00840 | -0.00220 | -1.05 | +0.00831 | +3.96 | -36.1% |

</details>

### 3.3 Verificación del Bug `C03` en los `5` Cortes `08:00Z / 16:00Z / 00:00Z`

- **Saltos de `funding_e8` fuera de ventana (`00:00 / 08:00 / 16:00 UTC`)**: **`0`**.
- **Trades que cruzaron un corte sin recibir funding (o viceversa)**: **`0`**.
- **Explicación**: los `3` micro-cortes de WebSocket en `live_feeder_bybit.py` reportados en `pilot72h_final_audit.txt` ocurrieron a las `16:53:51Z`, `17:21:00Z` y `20:13:06Z` (ninguno cruzó un límite `00/08/16:00Z`), y los `12` pares mantuvieron una tasa de funding estable de **`+1.00 bps` (`+0.0001`)** en los `5` cortes, sin inversión ni salto brusco de tasa que disparara la asimetría del bug `C03`.

| Corte UTC | Pulso | Brazo | Tier | `ΔFunding Obs ($)` | `Esperado @ +1.0bp ($)` | `Tasa Implícita (bps)` |
|---|---:|---|---|---:|---:|---:|
| `2026-12-08 08:00Z` | 302 | `M0Gen2Sv` | `Micro64` | -0.00401 | -0.00401 | +0.9993 |
| `2026-12-08 08:00Z` | 302 | `M0Gen2Sv` | `Control2000` | +0.12620 | +0.12585 | +1.0028 |
| `2026-12-08 08:00Z` | 302 | `M1AntiLossSv` | `Micro64` | -0.00365 | -0.00365 | +0.9997 |
| `2026-12-08 08:00Z` | 302 | `M1AntiLossSv` | `Control2000` | +0.05273 | +0.05255 | +1.0034 |
| `2026-12-08 08:00Z` | 302 | `M2GreenOptSv` | `Micro64` | -0.00519 | -0.00518 | +1.0009 |
| `2026-12-08 08:00Z` | 302 | `M2GreenOptSv` | `Control2000` | -0.10266 | -0.10257 | +1.0008 |
| `2026-12-08 16:00Z` | 782 | `M0Gen2Sv` | `Micro64` | +0.00010 | +0.00009 | +1.0977 |
| `2026-12-08 16:00Z` | 782 | `M0Gen2Sv` | `Control2000` | +0.12565 | +0.12536 | +1.0023 |
| `2026-12-08 16:00Z` | 782 | `M1AntiLossSv` | `Micro64` | +0.00207 | +0.00206 | +1.0026 |
| `2026-12-08 16:00Z` | 782 | `M1AntiLossSv` | `Control2000` | +0.20934 | +0.20907 | +1.0013 |
| `2026-12-08 16:00Z` | 782 | `M2GreenOptSv` | `Micro64` | +0.00519 | +0.00518 | +1.0016 |
| `2026-12-08 16:00Z` | 782 | `M2GreenOptSv` | `Control2000` | +0.15305 | +0.15286 | +1.0013 |
| `2026-12-09 00:00Z` | 1262 | `M0Gen2Sv` | `Micro64` | +0.00035 | +0.00035 | +1.0130 |
| `2026-12-09 00:00Z` | 1262 | `M0Gen2Sv` | `Control2000` | -0.02475 | -0.02504 | +0.9884 |
| `2026-12-09 00:00Z` | 1262 | `M1AntiLossSv` | `Micro64` | +0.00290 | +0.00289 | +1.0034 |
| `2026-12-09 00:00Z` | 1262 | `M1AntiLossSv` | `Control2000` | +0.06864 | +0.06858 | +1.0009 |
| `2026-12-09 00:00Z` | 1262 | `M2GreenOptSv` | `Micro64` | -0.00019 | -0.00019 | +0.9900 |
| `2026-12-09 00:00Z` | 1262 | `M2GreenOptSv` | `Control2000` | +0.02171 | +0.02172 | +0.9997 |
| `2026-12-09 08:00Z` | 1742 | `M0Gen2Sv` | `Micro64` | +0.00430 | +0.00429 | +1.0009 |
| `2026-12-09 08:00Z` | 1742 | `M0Gen2Sv` | `Control2000` | +0.10515 | +0.10487 | +1.0026 |
| `2026-12-09 08:00Z` | 1742 | `M1AntiLossSv` | `Micro64` | +0.00260 | +0.00259 | +1.0028 |
| `2026-12-09 08:00Z` | 1742 | `M1AntiLossSv` | `Control2000` | +0.08058 | +0.08035 | +1.0029 |
| `2026-12-09 08:00Z` | 1742 | `M2GreenOptSv` | `Micro64` | +0.00162 | +0.00162 | +1.0028 |
| `2026-12-09 08:00Z` | 1742 | `M2GreenOptSv` | `Control2000` | +0.02380 | +0.02373 | +1.0027 |
| `2026-12-09 16:00Z` | 2222 | `M0Gen2Sv` | `Micro64` | -0.00274 | -0.00274 | +0.9982 |
| `2026-12-09 16:00Z` | 2222 | `M0Gen2Sv` | `Control2000` | -0.15076 | -0.15091 | +0.9990 |
| `2026-12-09 16:00Z` | 2222 | `M1AntiLossSv` | `Micro64` | -0.00140 | -0.00140 | +1.0029 |
| `2026-12-09 16:00Z` | 2222 | `M1AntiLossSv` | `Control2000` | -0.13303 | -0.13303 | +1.0001 |
| `2026-12-09 16:00Z` | 2222 | `M2GreenOptSv` | `Micro64` | -0.00561 | -0.00562 | +0.9986 |
| `2026-12-09 16:00Z` | 2222 | `M2GreenOptSv` | `Control2000` | -0.13673 | -0.13676 | +0.9998 |

---

## 4. AUDITORÍA #4 — Cuantificación de *Stub-Fill Slot Hijacking* (`< 15%` y `< 25%`)

### 4.1 Tabla Agregada de Secuestro de Slots (`M0 / M1 / M2`)

| Brazo | Tier | `N Total` | `Slot-Horas Totales` | `Stubs < 15%` | `SH < 15%` | `% SH < 15%` | `Net < 15% ($)` | `Stubs < 25%` | `SH < 25%` | `% SH < 25%` | `Net < 25% ($)` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0Gen2Sv` | `Micro64` | 485 | 418.71 | 1 | 0.00 | 0.00% | +0.0007 | 2 | 0.00 | 0.00% | +0.0021 |
| `M0Gen2Sv` | `Control2000` | 420 | 418.41 | 28 | 1.83 | 0.44% | +0.1389 | 37 | 2.46 | 0.59% | +0.4989 |
| `M1AntiLossSv` | `Micro64` | 441 | 356.73 | 8 | 25.97 | 7.28% | +0.0027 | 11 | 48.05 | 13.47% | +0.0049 |
| `M1AntiLossSv` | `Control2000` | 440 | 366.99 | 146 | 142.81 | 38.91% | -4.3858 | 173 | 152.65 | 41.60% | -5.9886 |
| `M2GreenOptSv` | `Micro64` | 196 | 202.72 | 3 | 1.99 | 0.98% | +0.0012 | 4 | 2.00 | 0.99% | +0.0076 |
| `M2GreenOptSv` | `Control2000` | 190 | 208.01 | 28 | 74.65 | 35.89% | +0.0744 | 35 | 76.26 | 36.66% | +0.7961 |

> **Diagnóstico crítico en `Control2000`**: en `M2 Control2000`, **`28` stubs `< 15%`** (apenas `14.7%` de los trades) secuestraron **`74.65` slot-horas = `35.89%`** del tiempo total ocupado de los `10` slots, generando **`+$0.0744`** neto (`+$0.0027` por stub; o **`-$0.6499`** en los `2` stubs atrapados al EOF frente a `+$0.7243` en los `26` TPs)! En `M1 Control2000`, `146` stubs secuestraron **`142.81` slot-horas (`38.91%`)** con pérdida neta `-$4.3858`.

### 4.2 Top `10` Peores Stubs `< 15%` en `M2 Control2000` (y los `3` casos de `M2 Micro64`)

| Tier | Símbolo | Lado | `Fill Ratio` | `Notional ($)` | `Hold` (`h`) | `Net ($)` | `Net (bps)` | `ExitReason` |
|---|---|---|---:|---:|---|---:|---:|---|
| `Control2000` | `PENDLEUSDT` | `Short` | 1.42% | 9.29 | `38h34m42s` (38.58h) | -0.4764 | -512.86 | `EndOfStreamMtm` |
| `Control2000` | `UNIUSDT` | `Long` | 0.96% | 6.28 | `19h01m00s` (19.02h) | +0.0027 | +4.22 | `TakeProfitSv` |
| `Control2000` | `XRPUSDT` | `Short` | 2.77% | 18.17 | `10h08m06s` (10.14h) | +0.0131 | +7.23 | `TakeProfitSv` |
| `Control2000` | `DOTUSDT` | `Long` | 10.08% | 66.16 | `01h57m23s` (1.96h) | -0.1735 | -26.22 | `EndOfStreamMtm` |
| `Control2000` | `DOGEUSDT` | `Short` | 0.11% | 0.70 | `01h46m26s` (1.77h) | +0.0008 | +11.04 | `TakeProfitSv` |
| `Control2000` | `SUIUSDT` | `Long` | 12.69% | 83.29 | `00h51m59s` (0.87h) | +0.0787 | +9.44 | `TakeProfitSv` |
| `Control2000` | `SOLUSDT` | `Long` | 3.78% | 24.82 | `00h48m44s` (0.81h) | +0.0181 | +7.28 | `TakeProfitSv` |
| `Control2000` | `DOTUSDT` | `Long` | 2.70% | 17.70 | `00h25m38s` (0.43h) | +0.0223 | +12.62 | `TakeProfitSv` |
| `Control2000` | `AVAXUSDT` | `Long` | 8.95% | 58.75 | `00h16m00s` (0.27h) | +0.0573 | +9.75 | `TakeProfitSv` |
| `Control2000` | `DOTUSDT` | `Long` | 0.02% | 0.11 | `00h12m33s` (0.21h) | +0.0001 | +9.24 | `TakeProfitSv` |
| `Micro64` | `DOGEUSDT` | `Short` | 3.33% | 0.70 | `01h46m26s` (1.77h) | +0.0008 | +11.04 | `TakeProfitSv` |
| `Micro64` | `DOTUSDT` | `Long` | 0.50% | 0.11 | `00h12m33s` (0.21h) | +0.0001 | +9.24 | `TakeProfitSv` |
| `Micro64` | `DOGEUSDT` | `Short` | 2.53% | 0.53 | `00h00m33s` (0.01h) | +0.0003 | +6.37 | `TakeProfitSv` |

### 4.3 Top `10` Global de Peores Stubs `< 15%` (`M0 / M1 / M2` combinados)

| # | Brazo | Tier | Símbolo | Lado | `Fill Ratio` | `Notional ($)` | `Hold` (`h`) | `Net ($)` | `ExitReason` |
|---:|---|---|---|---|---:|---:|---|---:|---|
| 1 | `M1AntiLossSv` | `Control2000` | `AVAXUSDT` | `Short` | 13.98% | 91.77 | `41h54m27s` (41.91h) | -3.4721 | `EndOfStreamMtm` |
| 2 | `M2GreenOptSv` | `Control2000` | `PENDLEUSDT` | `Short` | 1.42% | 9.29 | `38h34m42s` (38.58h) | -0.4764 | `EndOfStreamMtm` |
| 3 | `M1AntiLossSv` | `Control2000` | `DOTUSDT` | `Long` | 12.93% | 84.84 | `33h42m00s` (33.70h) | -1.5199 | `EndOfStreamMtm` |
| 4 | `M2GreenOptSv` | `Control2000` | `UNIUSDT` | `Long` | 0.96% | 6.28 | `19h01m00s` (19.02h) | +0.0027 | `TakeProfitSv` |
| 5 | `M1AntiLossSv` | `Control2000` | `LINKUSDT` | `Long` | 2.39% | 15.67 | `18h44m49s` (18.75h) | +0.0012 | `TakeProfitSv` |
| 6 | `M1AntiLossSv` | `Micro64` | `DOGEUSDT` | `Long` | 1.64% | 0.34 | `16h10m17s` (16.17h) | +0.0000 | `TakeProfitSv` |
| 7 | `M1AntiLossSv` | `Control2000` | `DOGEUSDT` | `Short` | 0.04% | 0.29 | `10h58m43s` (10.98h) | +0.0001 | `TakeProfitSv` |
| 8 | `M2GreenOptSv` | `Control2000` | `XRPUSDT` | `Short` | 2.77% | 18.17 | `10h08m06s` (10.14h) | +0.0131 | `TakeProfitSv` |
| 9 | `M1AntiLossSv` | `Micro64` | `ADAUSDT` | `Short` | 1.83% | 0.38 | `09h45m02s` (9.75h) | +0.0002 | `TakeProfitSv` |
| 10 | `M1AntiLossSv` | `Control2000` | `ADAUSDT` | `Long` | 4.76% | 31.22 | `09h25m12s` (9.42h) | +0.0086 | `TakeProfitSv` |

---

## 5. AUDITORÍA #5 — Desglose por Símbolo (`12` Pares) y Separador Físico (Sin Sobreajuste)

### 5.1 Desglose Completo de los `12` Símbolos en `M2GreenOptSv` (`Micro64` y `Control2000`)

#### `M2GreenOptSv — Micro64`

| Símbolo | `Tick (bps)` | `Freq (/h)` | `N_tp` | `N_eof` | `Net TP ($)` | `Net EOF ($)` | `Net Total ($)` | `Avg bps TP` | `Hmed` | `Hp95` | `MAE95 1m` | `Max MAE 1m` | `Mean Fill` | `Stubs<15%` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| `ADAUSDT` | 7.72 | 0.10 | 4 | 0 | +0.0922 | +0.0000 | +0.0922 | +11.01 | `00h02m21s` | `00h12m39s` | 19.9 | 23.4 | 99.7% | 0 |
| `AVAXUSDT` | 1.74 | 0.19 | 7 | 1 | +0.1143 | -0.4177 | -0.3035 | +7.83 | `00h09m26s` | `18h31m29s` | 405.1 | 409.1 | 99.2% | 0 |
| `DOGEUSDT` | 2.03 | 0.50 | 20 | 1 | +0.3526 | -0.3900 | -0.0374 | +9.31 | `00h01m55s` | `01h46m26s` | 230.4 | 253.6 | 90.7% | 2 |
| `DOTUSDT` | 1.89 | 0.43 | 17 | 1 | +0.3067 | -0.0550 | +0.2516 | +9.38 | `00h02m48s` | `05h30m17s` | 262.6 | 456.0 | 92.0% | 1 |
| `LINKUSDT` | 1.35 | 0.55 | 23 | 0 | +0.3908 | +0.0000 | +0.3908 | +8.53 | `00h00m52s` | `00h45m25s` | 130.1 | 338.7 | 94.9% | 0 |
| `NEARUSDT` | 3.47 | 0.50 | 21 | 0 | +0.3862 | +0.0000 | +0.3862 | +8.88 | `00h02m06s` | `10h28m04s` | 462.4 | 472.1 | 98.6% | 0 |
| `PENDLEUSDT` | 1.04 | 0.05 | 1 | 1 | +0.0088 | -0.4764 | -0.4676 | +6.83 | `19h23m09s` | `36h39m33s` | 720.8 | 757.8 | 52.9% | 0 |
| `SOLUSDT` | 1.65 | 0.50 | 21 | 0 | +0.3326 | +0.0000 | +0.3326 | +8.79 | `00h02m29s` | `00h52m06s` | 126.6 | 207.0 | 85.8% | 0 |
| `SUIUSDT` | 1.68 | 0.74 | 31 | 0 | +0.4814 | +0.0000 | +0.4814 | +8.68 | `00h01m41s` | `00h25m06s` | 70.0 | 179.9 | 85.2% | 0 |
| `UNIUSDT` | 2.57 | 0.31 | 12 | 1 | +0.1766 | -0.1321 | +0.0445 | +7.51 | `00h05m02s` | `10h21m24s` | 356.3 | 384.4 | 93.7% | 0 |
| `XLMUSDT` | 8.12 | 0.12 | 5 | 0 | +0.1275 | +0.0000 | +0.1275 | +12.18 | `00h04m58s` | `00h44m58s` | 108.1 | 131.0 | 99.7% | 0 |
| `XRPUSDT` | 1.24 | 0.69 | 28 | 1 | +0.4710 | -0.2576 | +0.2134 | +8.27 | `00h01m56s` | `02h38m21s` | 140.3 | 278.4 | 97.0% | 0 |

#### `M2GreenOptSv — Control2000`

| Símbolo | `Tick (bps)` | `Freq (/h)` | `N_tp` | `N_eof` | `Net TP ($)` | `Net EOF ($)` | `Net Total ($)` | `Avg bps TP` | `Hmed` | `Hp95` | `MAE95 1m` | `Max MAE 1m` | `Mean Fill` | `Stubs<15%` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| `ADAUSDT` | 7.72 | 0.10 | 4 | 0 | +3.4119 | +0.0000 | +3.4119 | +13.00 | `00h02m21s` | `00h12m39s` | 19.9 | 23.4 | 100.0% | 0 |
| `AVAXUSDT` | 1.74 | 0.17 | 6 | 1 | +2.5124 | -3.8192 | -1.3068 | +7.88 | `00h23m02s` | `19h37m18s` | 405.7 | 409.1 | 73.5% | 1 |
| `DOGEUSDT` | 2.03 | 0.50 | 20 | 1 | +10.0626 | -3.2314 | +6.8313 | +9.16 | `00h01m56s` | `01h46m26s` | 230.4 | 253.6 | 80.9% | 2 |
| `DOTUSDT` | 1.89 | 0.43 | 17 | 1 | +6.3959 | -0.1735 | +6.2224 | +9.38 | `00h02m50s` | `05h30m17s` | 262.6 | 456.0 | 58.3% | 5 |
| `LINKUSDT` | 1.35 | 0.45 | 18 | 1 | +6.8748 | -17.2433 | -10.3685 | +8.62 | `00h00m58s` | `01h34m01s` | 288.8 | 338.7 | 68.7% | 3 |
| `NEARUSDT` | 3.47 | 0.50 | 21 | 0 | +10.6833 | +0.0000 | +10.6833 | +8.75 | `00h02m09s` | `10h28m04s` | 462.4 | 472.1 | 88.6% | 2 |
| `PENDLEUSDT` | 1.04 | 0.05 | 1 | 1 | +0.0088 | -0.4764 | -0.4676 | +6.83 | `19h23m09s` | `36h39m33s` | 720.8 | 757.8 | 1.7% | 2 |
| `SOLUSDT` | 1.65 | 0.52 | 22 | 0 | +9.4683 | +0.0000 | +9.4683 | +8.68 | `00h02m45s` | `00h51m56s` | 124.2 | 207.0 | 75.5% | 3 |
| `SUIUSDT` | 1.68 | 0.78 | 33 | 0 | +13.5955 | +0.0000 | +13.5955 | +8.77 | `00h01m43s` | `00h24m22s` | 69.3 | 179.9 | 71.6% | 4 |
| `UNIUSDT` | 2.57 | 0.31 | 12 | 1 | +4.4865 | -3.9826 | +0.5039 | +7.24 | `00h05m02s` | `11h06m46s` | 418.3 | 469.1 | 80.3% | 2 |
| `XLMUSDT` | 8.12 | 0.12 | 5 | 0 | +3.4067 | +0.0000 | +3.4067 | +12.15 | `00h05m09s` | `00h45m23s` | 108.1 | 131.0 | 85.5% | 0 |
| `XRPUSDT` | 1.24 | 0.59 | 24 | 1 | +10.5772 | -7.6133 | +2.9639 | +8.37 | `00h04m09s` | `02h43m48s` | 210.5 | 278.4 | 80.8% | 4 |

### 5.2 Resumen de `M0Gen2Sv` y `M1AntiLossSv` por Símbolo (`Net Total $` / `N_tp` / `N_eof`)

| Símbolo | `Tick (bps)` | `M0 Micro64` | `M0 Control2000` | `M1 Micro64` | `M1 Control2000` |
|---|---:|---|---|---|---|
| `ADAUSDT` | 7.72 | $-0.711 (`8/1`) | $+11.925 (`58/1`) | $+0.058 (`22/1`) | $+3.127 (`23/0`) |
| `AVAXUSDT` | 1.74 | $-0.374 (`38/1`) | $-21.815 (`3/1`) | $-0.779 (`0/1`) | $-3.472 (`0/1`) |
| `DOGEUSDT` | 2.03 | $-0.443 (`32/1`) | $-5.389 (`22/1`) | $-0.559 (`41/1`) | $-17.291 (`16/1`) |
| `DOTUSDT` | 1.89 | $+0.306 (`44/0`) | $-1.619 (`31/1`) | $-0.281 (`15/1`) | $-0.055 (`17/1`) |
| `LINKUSDT` | 1.35 | $-0.381 (`59/1`) | $-15.896 (`41/1`) | $-0.415 (`34/1`) | $-15.364 (`34/1`) |
| `NEARUSDT` | 3.47 | $+0.318 (`54/0`) | $+9.473 (`49/0`) | $+0.290 (`46/0`) | $-41.569 (`64/1`) |
| `PENDLEUSDT` | 1.04 | $-0.094 (`56/1`) | $-31.681 (`24/1`) | $-0.308 (`51/1`) | $+1.502 (`65/1`) |
| `SOLUSDT` | 1.65 | $-0.847 (`29/1`) | $-30.571 (`30/1`) | $+0.297 (`70/1`) | $+7.957 (`64/1`) |
| `SUIUSDT` | 1.68 | $-0.381 (`28/1`) | $-16.158 (`21/1`) | $-0.195 (`66/1`) | $-17.148 (`30/1`) |
| `UNIUSDT` | 2.57 | $+0.107 (`54/1`) | $+9.105 (`47/1`) | $-0.307 (`25/1`) | $-0.148 (`24/1`) |
| `XLMUSDT` | 8.12 | $-0.364 (`23/1`) | $+6.801 (`30/0`) | $+0.099 (`11/0`) | $+2.996 (`13/0`) |
| `XRPUSDT` | 1.24 | $-0.398 (`50/1`) | $-8.752 (`54/1`) | $-0.279 (`50/1`) | $-2.874 (`80/1`) |

### 5.3 Correlación Empírica con Propiedades Físicas Estáticas (`tick_bps` y Frecuencia)

| Par de Variables (`N = 12` símbolos en `M2`) | `Micro64` Pearson `r` | `Micro64` Spearman `rho` | `Control2000` Pearson `r` | `Control2000` Spearman `rho` |
|---|---:|---:|---:|---:|
| `tick_bps` vs `avg_bps_tp` | +0.865 | +0.685 | +0.892 | +0.650 |
| `tick_bps` vs `net_total_usd` | +0.050 | -0.056 | +0.082 | +0.308 |
| `tick_bps` vs `freq_per_h` | -0.530 | -0.345 | -0.499 | -0.287 |
| `freq_per_h` vs `net_tp_usd` | +0.986 | +0.986 | +0.962 | +0.932 |
| `freq_per_h` vs `net_total_usd` | +0.729 | +0.739 | +0.488 | +0.560 |

- **Lectura física (sin sobreajuste ni listas negras sobre `42 h`)**:
  1. **`tick_bps` explica casi linealmente el margen unitario TP** (`r = +0.865` en `Micro64`, `r = +0.892` en `Control2000`): los pares con tick ancho (`XLMUSDT` `8.12 bps` -> `+12.15 bps`, `ADAUSDT` `7.72 bps` -> `+11.33 bps`) cobran un TP efectivo mucho mayor por cuantización `ceil`, pero a menor frecuencia (`r = -0.530` / `-0.499`).
  2. **La frecuencia gobierna la generación de alfa TP (`r = +0.986` / `+0.962`)**, mientras los outliers `EOF` (`LINKUSDT -$17.24` en `Control2000`, `PENDLEUSDT -$0.48`) son ruido de corte temporal en una muestra de apenas `42.04 h`. No procede excluir pares manualmente; el separador físico en V1.3 debe operar vía `tick_bps` / `fill_ratio` / gestión anti-stub.

---

## 6. AUDITORÍA #6 — Post-Mortem Definitivo de `M3` (`8,033` Trades) + Anomalía `< $4.20`

### 6.1 Desglose Completo de los `8,033` Cierres de `M3AntiLossSprtBounded`

#### `M3AntiLossSprtBounded — Micro64`

| `ExitReason` | `N` | `%` | `Gross ($)` | `Fees ($)` | `Funding ($)` | `Net ($)` | `Avg bps (pond.)` | `Hmed (s)` | `Hp95 (s)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `TrailingMfe` | 2,363 | 66.19% | +18.4978 | 27.6294 | -0.0035 | -9.1281 | -2.24 | 21.58 | 103.25 |
| `SprtAbort` | 1,132 | 31.71% | -35.8787 | 13.4797 | +0.0021 | -49.3605 | -25.28 | 38.53 | 125.47 |
| `Timeout180s` | 73 | 2.04% | -0.4442 | 0.9775 | +0.0000 | -1.4217 | -10.69 | 181.57 | 181.91 |
| `DynamicStop` | 1 | 0.03% | -0.0418 | 0.0153 | +0.0000 | -0.0571 | -27.91 | 63.29 | 63.29 |
| `EndOfStreamMtm` | 1 | 0.03% | -0.0154 | 0.0150 | +0.0000 | -0.0304 | -15.18 | 14.35 | 14.35 |

#### `M3AntiLossSprtBounded — Control2000`

| `ExitReason` | `N` | `%` | `Gross ($)` | `Fees ($)` | `Funding ($)` | `Net ($)` | `Avg bps (pond.)` | `Hmed (s)` | `Hp95 (s)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `TrailingMfe` | 3,003 | 67.29% | +483.5697 | 728.0046 | -0.1306 | -244.3043 | -2.30 | 20.29 | 98.46 |
| `SprtAbort` | 1,375 | 30.81% | -906.9034 | 334.0498 | +0.0584 | -1,241.0116 | -26.11 | 38.35 | 119.88 |
| `Timeout180s` | 81 | 1.81% | -13.1444 | 23.6452 | +0.0000 | -36.7896 | -11.52 | 181.56 | 181.90 |
| `EndOfStreamMtm` | 3 | 0.07% | -0.1134 | 1.4709 | +0.0000 | -1.5843 | -8.08 | 14.35 | 18.20 |
| `DynamicStop` | 1 | 0.02% | -0.5833 | 0.2139 | +0.0000 | -0.7972 | -27.91 | 63.29 | 63.29 |

- **Causa raíz de la destrucción en `M3`**:
  - `TrailingMfe` (`66.2%`–`67.3%` de cierres) solo genera `+4.48`–`+4.53 bps` brutos (`$18.50` / `$483.57`), insuficientes para cubrir **`7.50 bps` de fees Maker+Taker** (`2.0 + 5.5 bps`: `$27.63` / `$728.00`), cerrando en **`-$2.24` / `-$2.30 bps` netos** (`-$9.13` / `-$244.30`).
  - `SprtAbort` (`31.7%` / `30.8%`) realiza la cola negativa a **`-25.28` / `-26.11 bps` netos** (`-$49.36` / `-$1,241.01`). Entre ambos queman el `93.75%` del capital en `Micro64` (`$64 -> $4.0021`) y el `76.22%` en `Control2000` (`$2,000 -> $475.5130`).

### 6.2 Anomalía Exacta `20:53:41Z -> 21:00:21Z` (`M3 Micro64` operando bajo `$4.20`)

- **Explicación exacta en Rust (`file:line`)**:
  1. [`src/application/ablation_policy.rs:L246-L269`](../src/application/ablation_policy.rs#L246-L269): `try_entry_signal()` verifica `SlotCap` (`10/6/6`, sin ningún umbral mínimo en USD sobre `wallet`), lee `free = l.free_wallet_e8(pm)` ([`ablation_ledger.rs:L165-L169`](../src/application/ablation_ledger.rs#L165-L169)), y **encoge dinámicamente el nocional**: `cap = l.tier.target_clip_e8().min(free.saturating_mul(LEVERAGE_X))` (`L260`, `LEVERAGE_X = 5` en [`ablation_types.rs:L23`](../src/domain/signals/ablation_types.rs#L23)).
  2. Cuando `wallet` cayó a **`$4.185360`** (`20:53:41.877Z`, tras `DOGEUSDT Long`) con `0` posiciones abiertas (`free = $4.1854`), `free * 5 = $20.9268 >= min_notional (~$5.00)`, por lo que **pasó** `sp.meets_min_notional(px, q)` (`L264`, [`ablation_types.rs:L100-L104`](../src/domain/signals/ablation_types.rs#L100-L104)) y abrió `5` operaciones secuenciales adicionales (`XRPUSDT $20.87`, `AVAXUSDT $20.12`, `UNIUSDT $20.25`, `SUIUSDT $17.86`, `ADAUSDT $20.05` EOF), llevando el wallet final a **`$4.002125`**.
  3. Solo cuando había `1` posición abierta simultánea (`locked_margin ≈ $4.00`, `free * 5 < $5.00`) el motor bloqueaba nuevas entradas incrementando `skipped_min_notional_count` (`997,373` veces en `Micro64`), no `SlotCap`. La etiqueta `cap=0slots` de `pilot72h_final_audit.txt:L4` es únicamente un indicador visual externo (`floor(wallet / 4.20)`).

| Pulso | UTC | `Wallet ($)` | `MTM ($)` | `Abiertas` | `Resting` | `Cerradas` | `skipped_min_notional` | Posición Abierta |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 2512 | `2026-12-09 20:50:44Z` | 4.2284 | 4.2006 | 1 | 0 | 3562 | 964,491 | ADAUSDT Long ($21.00) |
| 2513 | `2026-12-09 20:51:44Z` | 4.2168 | 4.2168 | 0 | 0 | 3563 | 968,803 | — |
| 2514 | `2026-12-09 20:52:44Z` | 4.2011 | 4.2011 | 0 | 1 | 3564 | 970,767 | — |
| 2515 | `2026-12-09 20:53:44Z` | 4.1854 | 4.1854 | 0 | 1 | 3565 | 971,451 | — |
| 2516 | `2026-12-09 20:54:44Z` | 4.1854 | 4.1854 | 0 | 1 | 3565 | 972,934 | — |
| 2517 | `2026-12-09 20:55:44Z` | 4.1312 | 4.1312 | 0 | 1 | 3566 | 981,873 | — |
| 2518 | `2026-12-09 20:56:44Z` | 4.1272 | 4.1021 | 1 | 0 | 3566 | 987,401 | AVAXUSDT Short ($20.12) |
| 2519 | `2026-12-09 20:57:44Z` | 4.0916 | 4.0916 | 0 | 1 | 3567 | 989,824 | — |
| 2520 | `2026-12-09 20:58:44Z` | 4.0400 | 4.0400 | 0 | 1 | 3568 | 991,954 | — |
| 2521 | `2026-12-09 20:59:44Z` | 4.0364 | 4.0206 | 1 | 0 | 3568 | 994,249 | SUIUSDT Long ($17.86) |

| Entrada UTC | Cierre UTC | Símbolo | Lado | `Notional ($)` | `Margin ($)` | `Net ($)` | `Wallet After ($)` | `ExitReason` |
|---|---|---|---|---:|---:|---:|---:|---|
| `20:47:28.275Z` | `20:50:00.547Z` | `XRPUSDT` | `Long` | 20.95 | 4.190 | +0.007157 | 4.232586 | `TrailingMfe` |
| `20:50:00.726Z` | `20:51:43.774Z` | `ADAUSDT` | `Long` | 21.00 | 4.199 | -0.015746 | 4.216840 | `TrailingMfe` |
| `20:51:54.333Z` | `20:52:01.984Z` | `NEARUSDT` | `Short` | 20.98 | 4.195 | -0.015732 | 4.201108 | `TrailingMfe` |
| `20:53:03.443Z` | `20:53:41.876Z` | `DOGEUSDT` | `Long` | 21.00 | 4.199 | -0.015748 | 4.185360 | `TrailingMfe` |
| `20:55:13.080Z` | `20:55:36.307Z` | `XRPUSDT` | `Long` | 20.87 | 4.174 | -0.054180 | 4.131180 | `SprtAbort` |
| `20:55:52.816Z` | `20:57:33.966Z` | `AVAXUSDT` | `Short` | 20.12 | 4.024 | -0.039602 | 4.091578 | `SprtAbort` |
| `20:58:02.052Z` | `20:58:25.833Z` | `UNIUSDT` | `Short` | 20.25 | 4.051 | -0.051611 | 4.039967 | `SprtAbort` |
| `20:59:35.620Z` | `20:59:57.328Z` | `SUIUSDT` | `Long` | 17.86 | 3.571 | -0.007395 | 4.032572 | `TrailingMfe` |
| `21:00:06.874Z` | `21:00:21.221Z` | `ADAUSDT` | `Short` | 20.05 | 4.010 | -0.030447 | 4.002125 | `EndOfStreamMtm` |

---

## 7. Anexo Cuantitativo para Decidir el Diseño de V1.3 (Datos Reales de `M2`)

### 7.1 Distribución de Cola `MAE_1m` en `M2` vs Punto de Equilibrio `2.31%` a `-350 bps`

> *Nota de medición*: `MAE_1m` es la cota inferior causal muestreada cada 60s en `open_positions` (más el precio de salida), dentro de `-1.81` a `-5.38 bps` de `mae_p95_bps` exacto a nivel tick en `M2`.

#### `M2GreenOptSv — Micro64` (`N = 196` trades)

| Umbral `MAE_1m` | `N >= Umbral` | `Tasa (%)` | `vs BE 2.31%` | `Revirtieron a TakeProfitSv` | `Net TP ($)` | `Murieron en EOF` | `Net EOF ($)` | `Δ PnL Contrafactual Stop Duro ($)` |
|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `>= 200 bps` | 16 | 8.16% | 3.53x BE | 13 | +0.1670 | 3 | -0.9492 | -5.0767 |
| `>= 250 bps` | 12 | 6.12% | 2.65x BE | 10 | +0.1358 | 2 | -0.8942 | -4.9390 |
| `>= 300 bps` | 10 | 5.10% | 2.21x BE | 8 | +0.0984 | 2 | -0.8942 | -4.8099 |
| `>= 350 bps` | 8 | 4.08% | 1.77x BE | 6 | +0.0669 | 2 | -0.8942 | -4.2007 |
| `>= 400 bps` | 5 | 2.55% | 1.10x BE | 4 | +0.0488 | 1 | -0.4764 | -3.3611 |
| `>= 500 bps` | 1 | 0.51% | 0.22x BE | 0 | +0.0000 | 1 | -0.4764 | +0.0098 |

#### `M2GreenOptSv — Control2000` (`N = 190` trades)

| Umbral `MAE_1m` | `N >= Umbral` | `Tasa (%)` | `vs BE 2.31%` | `Revirtieron a TakeProfitSv` | `Net TP ($)` | `Murieron en EOF` | `Net EOF ($)` | `Δ PnL Contrafactual Stop Duro ($)` |
|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `>= 200 bps` | 18 | 9.47% | 4.10x BE | 13 | +3.9233 | 5 | -25.6950 | -120.9528 |
| `>= 250 bps` | 13 | 6.84% | 2.96x BE | 9 | +2.9107 | 4 | -25.5216 | -115.5151 |
| `>= 300 bps` | 10 | 5.26% | 2.28x BE | 7 | +2.1384 | 3 | -8.2782 | -119.9247 |
| `>= 350 bps` | 9 | 4.74% | 2.05x BE | 6 | +1.6287 | 3 | -8.2782 | -116.5463 |
| `>= 400 bps` | 6 | 3.16% | 1.37x BE | 4 | +1.1412 | 2 | -4.4590 | -102.5021 |
| `>= 500 bps` | 1 | 0.53% | 0.23x BE | 0 | +0.0000 | 1 | -0.4764 | +0.0098 |

- **Conclusión decisiva sobre el stop duro `-350 bps`**: aunque la frecuencia de visitas a `MAE >= 350 bps` (`4.08%` en `Micro64`, `4.74%` en `Control2000`) supera el `2.31%` teórico, **el `75.0%` (`6/8` en `Micro64`) y el `66.7%` (`6/9` en `Control2000`) revirtieron hasta `TakeProfitSv`**. Aplicar un stop duro a `-350 bps` habría destruido **`-$4.2007`** en `Micro64` (dejándolo negativo) y **`-$116.5463`** en `Control2000` (volviendo negativo `+44.94 -> -71.60`).

<details>
<summary>Detalle de los 16 trades en Micro64 y 18 en Control2000 con MAE_1m &gt;= 200 bps en M2</summary>

**`M2 Micro64` (`MAE_1m >= 200 bps`)**

| Símbolo | Lado | `MAE_1m (bps)` | `Hold (h)` | `Notional ($)` | `Net ($)` | `Net (bps)` | `ExitReason` |
|---|---|---:|---:|---:|---:|---:|---|
| `PENDLEUSDT` | `Short` | 757.80 | 38.58 | 9.29 | -0.4764 | -512.86 | `EndOfStreamMtm` |
| `NEARUSDT` | `Short` | 472.09 | 10.47 | 20.89 | +0.0175 | +8.36 | `TakeProfitSv` |
| `NEARUSDT` | `Short` | 462.39 | 10.97 | 20.87 | +0.0154 | +7.37 | `TakeProfitSv` |
| `DOTUSDT` | `Long` | 455.98 | 25.61 | 20.95 | +0.0089 | +4.25 | `TakeProfitSv` |
| `AVAXUSDT` | `Long` | 409.15 | 26.20 | 20.94 | +0.0071 | +3.39 | `TakeProfitSv` |
| `AVAXUSDT` | `Long` | 397.62 | 4.26 | 20.60 | -0.4177 | -202.80 | `EndOfStreamMtm` |
| `UNIUSDT` | `Long` | 384.42 | 19.02 | 6.28 | +0.0027 | +4.22 | `TakeProfitSv` |
| `NEARUSDT` | `Short` | 356.40 | 2.57 | 20.81 | +0.0154 | +7.39 | `TakeProfitSv` |
| `LINKUSDT` | `Short` | 338.66 | 3.06 | 20.83 | +0.0162 | +7.78 | `TakeProfitSv` |
| `UNIUSDT` | `Short` | 337.54 | 4.58 | 20.96 | +0.0154 | +7.33 | `TakeProfitSv` |
| `XRPUSDT` | `Short` | 278.42 | 10.14 | 18.17 | +0.0131 | +7.23 | `TakeProfitSv` |
| `DOGEUSDT` | `Short` | 253.64 | 11.63 | 20.97 | +0.0243 | +11.57 | `TakeProfitSv` |
| `DOGEUSDT` | `Short` | 230.41 | 1.77 | 0.70 | +0.0008 | +11.04 | `TakeProfitSv` |
| `DOTUSDT` | `Long` | 228.46 | 1.96 | 20.99 | -0.0550 | -26.22 | `EndOfStreamMtm` |
| `UNIUSDT` | `Long` | 226.35 | 3.46 | 20.84 | +0.0108 | +5.19 | `TakeProfitSv` |
| `SOLUSDT` | `Long` | 206.95 | 1.03 | 18.55 | +0.0196 | +10.55 | `TakeProfitSv` |

**`M2 Control2000` (`MAE_1m >= 200 bps`)**

| Símbolo | Lado | `MAE_1m (bps)` | `Hold (h)` | `Notional ($)` | `Net ($)` | `Net (bps)` | `ExitReason` |
|---|---|---:|---:|---:|---:|---:|---|
| `PENDLEUSDT` | `Short` | 757.80 | 38.58 | 9.29 | -0.4764 | -512.86 | `EndOfStreamMtm` |
| `NEARUSDT` | `Short` | 472.09 | 10.47 | 656.14 | +0.5484 | +8.36 | `TakeProfitSv` |
| `UNIUSDT` | `Long` | 469.14 | 5.84 | 656.10 | -3.9826 | -60.70 | `EndOfStreamMtm` |
| `NEARUSDT` | `Short` | 462.39 | 10.97 | 347.76 | +0.2562 | +7.37 | `TakeProfitSv` |
| `DOTUSDT` | `Long` | 455.98 | 25.61 | 268.44 | +0.1141 | +4.25 | `TakeProfitSv` |
| `AVAXUSDT` | `Long` | 409.15 | 26.20 | 656.16 | +0.2225 | +3.39 | `TakeProfitSv` |
| `AVAXUSDT` | `Long` | 397.62 | 4.26 | 188.32 | -3.8192 | -202.80 | `EndOfStreamMtm` |
| `UNIUSDT` | `Long` | 384.42 | 19.02 | 6.28 | +0.0027 | +4.22 | `TakeProfitSv` |
| `NEARUSDT` | `Short` | 356.40 | 2.57 | 656.03 | +0.4848 | +7.39 | `TakeProfitSv` |
| `LINKUSDT` | `Short` | 338.66 | 3.06 | 655.55 | +0.5097 | +7.78 | `TakeProfitSv` |
| `LINKUSDT` | `Short` | 283.23 | 1.40 | 592.79 | -17.2433 | -290.88 | `EndOfStreamMtm` |
| `XRPUSDT` | `Short` | 278.42 | 10.14 | 18.17 | +0.0131 | +7.23 | `TakeProfitSv` |
| `DOGEUSDT` | `Short` | 253.64 | 11.63 | 656.23 | +0.7592 | +11.57 | `TakeProfitSv` |
| `DOGEUSDT` | `Short` | 230.41 | 1.77 | 0.70 | +0.0008 | +11.04 | `TakeProfitSv` |
| `DOTUSDT` | `Long` | 228.46 | 1.96 | 66.16 | -0.1735 | -26.22 | `EndOfStreamMtm` |
| `UNIUSDT` | `Long` | 226.35 | 3.46 | 655.86 | +0.3402 | +5.19 | `TakeProfitSv` |
| `XRPUSDT` | `Short` | 225.60 | 2.01 | 656.23 | +0.5282 | +8.05 | `TakeProfitSv` |
| `SOLUSDT` | `Long` | 206.95 | 1.03 | 136.07 | +0.1435 | +10.55 | `TakeProfitSv` |

</details>

### 7.2 Frecuencia Real del Bug `C01` y Replay Causal del Tope Duro `3L / 3S`

| Métrica en `2,522` Pulsos de `M2` | `Micro64` | `Control2000` |
|---|---:|---:|
| `max(N_L)` / `max(N_S)` | `6` / `6` | `6` / `6` |
| Tiempo `\|N_L - N_S\| >= 3` | 32.32% (`815`) | 30.57% (`771`) |
| Tiempo `\|N_L - N_S\| >= 4` | 8.29% (`209`) | 5.23% (`132`) |
| Tiempo `\|N_L - N_S\| >= 5` | 3.21% (`81`) | 1.35% (`34`) |
| Histograma `\|N_L - N_S\|` (`0..6`) | `{'0': 565, '1': 396, '2': 746, '3': 606, '4': 128, '5': 80, '6': 1}` | `{'0': 578, '1': 409, '2': 764, '3': 639, '4': 98, '5': 34}` |

- **Impacto contrafactual de un tope duro `3L / 3S` (replay causal sobre intervalos exactos de `M2`)**:
  - **`Micro64`**: habría bloqueado **`80/196` (`40.8%`)** entradas (`79` `TakeProfitSv` por **`+$1.3848`** y solo `1` `EOF` por `$-0.1321`), reduciendo el neto final de `$+1.5117` a **`$+0.2591`** (destruyendo el **`82.9%`** del retorno neto).
  - **`Control2000`**: habría bloqueado **`81/190` (`42.6%`)** entradas (`80` `TakeProfitSv` por **`+$37.2154`** y `1` `EOF` por `$-7.6133`), reduciendo el neto final de `$+44.9443` a **`$+15.3422`** (destruyendo el **`65.9%`** del retorno neto).

### 7.3 Verificación de `Opción A+` y Poda Quirúrgica 1 a 1 sobre la Serie Real de `M2` (`42.04 h`)

> **Nota Metodológica Contrafactual**: `pilot72h_*` es una traza grabada sin re-simulación de libro L2 ni regeneración de entradas nuevas tras liberar slots; por tanto, toda evaluación de `Opción A+` (overlay contable exacto en `E8`) y de podas Nivel 0/1/2/Estrategia D es estrictamente **contrafactual/contable sobre la trayectoria observada**, distinguiendo explícitamente qué posiciones disparadas luego revirtieron a `TakeProfitSv` vs cuáles murieron atrapadas en `EndOfStreamMtm`.

#### A) Contabilidad `Opción A+` (Overlay Puro sobre `M2`, `drift == 0 E8`)

| Tier | Modo Consolidación | Momento | `OpWallet ($)` | `Sinking Fund ($)` | `B_mid / B_max ($)` | `Vault Pending ($)` | `Vault Locked ($)` | `Compound ($)` | `Sweeps` | `Realized Net ($)` | `Drift E8` |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `Micro64` | `Continuo/Exacto` | Pre-EOF (#2522) | 66.2567 | 1.6159 | 0.81 / 1.62 | 0.0000 | 0.9672 | 0.6408 | 56 | +3.2238 | `0` |
| `Micro64` | `Continuo/Exacto` | Post-EOF (42.04h) | 64.5362 | 0.0000 | 0.81 / 1.61 | 0.0000 | 0.9755 | 0.5362 | 57 | +1.5117 | `0` |
| `Micro64` | `Lote Discreto Live` | Pre-EOF (#2522) | 67.2238 | 1.6159 | 0.81 / 1.62 | 0.9672 | 0.0000 | 0.6408 | 0 | +3.2238 | `0` |
| `Micro64` | `Lote Discreto Live` | Post-EOF (42.04h) | 65.5117 | 0.0000 | 0.81 / 1.61 | 0.9755 | 0.0000 | 0.5362 | 0 | +1.5117 | `0` |
| `Control2000` | `Continuo/Exacto` | Pre-EOF (#2522) | 2,060.7809 | 50.2609 | 25.13 / 50.26 | 0.0000 | 20.6244 | 10.5200 | 84 | +81.4053 | `0` |
| `Control2000` | `Continuo/Exacto` | Post-EOF (42.04h) | 2,024.2812 | 13.7233 | 25.13 / 50.26 | 0.0000 | 20.6631 | 10.5579 | 85 | +44.9443 | `0` |
| `Control2000` | `Lote Discreto Live` | Pre-EOF (#2522) | 2,061.3934 | 50.2609 | 25.13 / 50.26 | 0.6125 | 20.0119 | 10.5200 | 1 | +81.4053 | `0` |
| `Control2000` | `Lote Discreto Live` | Post-EOF (42.04h) | 2,024.9324 | 13.7233 | 25.13 / 50.26 | 0.6512 | 20.0119 | 10.5579 | 1 | +44.9443 | `0` |

- **Comportamiento observado**:
  - En `Micro64`, `sinking_fund` alcanzó el tope `B_max = $1.6160` en el pre-EOF (`vault_locked = $0.9672` en modo continuo; **`$0.0000`** en lote discreto porque el umbral `max($1.00, 1% * W_0) = $1.00` superó por `$0.0245` el máximo acumulado `$0.9755`). El choque `EOF` de `-$1.7290` consumió el `sinking_fund` (`$1.6159 -> $0.0000`) y `$0.1131` de `compound`, pero protegió intactos los **`$0.9755`** ya barridos a `vault_locked` (modo continuo).
  - En `Control2000`, `sinking_fund` llenó `B_max = $50.26` y el modo lote discreto ejecutó **`1` sweep de `$20.0119`** a las `2026-12-09 20:37:44Z` (`pulso #2499`). Tras el `EOF` (`-$36.5397`), **`$13.7233` permanecieron en `sinking_fund`** y **`$20.0119`–`$20.6631`** asegurados en `vault_locked` sin tocar jamás el capital base `W_0`.

#### B) Poda Quirúrgica `Nivel 0` (Anti-Stub: `fill_ratio < 0.15`, `edad > 1,800 s`, `cost_i <= 0.15 * AVG_W`)

- **`M2 Micro64`**: **`1`** disparos sobre `3` stubs `< 15%` (el resto cerró `TakeProfitSv` antes de `30 min`).

| Pulso | Disparo UTC | Símbolo | Lado | `Fill Ratio` | `Notional ($)` | `Edad (s)` | `Cost ($)` | `0.15*AVG_W ($)` | `Slot-h Ahorradas` | `Destino Real` | `Net Real ($)` |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 2236 | `2026-12-09 16:14:44Z` | `DOGEUSDT` | `Short` | 3.33% | 0.70 | 5684.0 | 0.0023 | 0.0026 | 0.20h | `TakeProfitSv` | +0.0008 |

- **`M2 Control2000`**: **`7`** disparos sobre `28` stubs `< 15%` (el resto cerró `TakeProfitSv` antes de `30 min`).

| Pulso | Disparo UTC | Símbolo | Lado | `Fill Ratio` | `Notional ($)` | `Edad (s)` | `Cost ($)` | `0.15*AVG_W ($)` | `Slot-h Ahorradas` | `Destino Real` | `Net Real ($)` |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 263 | `2026-12-08 07:21:41Z` | `PENDLEUSDT` | `Short` | 1.42% | 9.29 | 3362.9 | 0.0661 | 0.0668 | 37.64h | `EndOfStreamMtm` | -0.4764 |
| 955 | `2026-12-08 18:53:42Z` | `UNIUSDT` | `Long` | 0.96% | 6.28 | 1807.8 | 0.0386 | 0.0668 | 18.51h | `TakeProfitSv` | +0.0027 |
| 1419 | `2026-12-09 02:37:43Z` | `XRPUSDT` | `Short` | 2.77% | 18.17 | 35084.5 | 0.0564 | 0.0668 | 0.39h | `TakeProfitSv` | +0.0131 |
| 2172 | `2026-12-09 15:10:44Z` | `DOGEUSDT` | `Short` | 0.11% | 0.70 | 1843.9 | 0.0119 | 0.0668 | 1.26h | `TakeProfitSv` | +0.0008 |
| 2332 | `2026-12-09 17:50:44Z` | `SOLUSDT` | `Long` | 3.78% | 24.82 | 1893.9 | 0.0616 | 0.0668 | 0.29h | `TakeProfitSv` | +0.0181 |
| 2469 | `2026-12-09 20:07:44Z` | `DOTUSDT` | `Long` | 10.08% | 66.16 | 3886.6 | 0.0488 | 0.0668 | 0.88h | `EndOfStreamMtm` | -0.1735 |
| 2521 | `2026-12-09 20:59:44Z` | `SUIUSDT` | `Long` | 12.69% | 83.29 | 3097.2 | 0.0318 | 0.0668 | 0.01h | `TakeProfitSv` | +0.0787 |

> **Impacto clave del `Nivel 0` en `Control2000`**: habría evacuado **`PENDLEUSDT Short` (`$9.29`, `1.42%` fill)** a los `56 min` (`07:21:41Z`) por solo **`-$0.0661`**, evitando `37.64` slot-horas muertas y una pérdida EOF de `-$0.4764` (`+$0.4103` netos salvados), y también habría evacuado `DOTUSDT Long` (`$66.16`) a `-$0.0488` en lugar de `-$0.1735` (`+$0.1247` salvados).

#### C) Poda Pasiva `Nivel 1` (`edad > 8 h` y `MAE_1m > 120 bps` -> Maker `+4 bps + funding` / `-10 bps @ 24 h`)

- **`M2 Micro64`**: **`8`** elegibles `> 8h` (`4` `> 12h`, `3` `> 24h`):

| Símbolo | Lado | `Max MAE 1m` | `Hold Real (h)` | `Destino Real` | `Net Real ($)` | `>12h` | `>24h` | `Tocó +4bp+Fund (>8h)` | `Tocó +4bp+Fund (>12h)` | `Tocó -10bp (>24h gross / net)` |
|---|---|---:|---:|---|---:|---|---|---|---|---|
| `DOGEUSDT` | `Short` | 253.6 | 11.63 | `TakeProfitSv` | +0.0243 | No | No | No | No | No / No |
| `NEARUSDT` | `Short` | 462.4 | 10.97 | `TakeProfitSv` | +0.0154 | No | No | No | No | No / No |
| `PENDLEUSDT` | `Short` | 757.8 | 38.58 | `EndOfStreamMtm` | -0.4764 | Sí | Sí | `2026-12-08 17:09:41Z` | No | No / No |
| `AVAXUSDT` | `Long` | 409.1 | 26.20 | `TakeProfitSv` | +0.0071 | Sí | Sí | No | No | 2026-12-09 14:05:44Z / No |
| `DOTUSDT` | `Long` | 456.0 | 25.61 | `TakeProfitSv` | +0.0089 | Sí | Sí | No | No | No / No |
| `NEARUSDT` | `Short` | 472.1 | 10.47 | `TakeProfitSv` | +0.0175 | No | No | `2026-12-09 02:14:43Z` | No | No / No |
| `XRPUSDT` | `Short` | 278.4 | 10.14 | `TakeProfitSv` | +0.0131 | No | No | No | No | No / No |
| `UNIUSDT` | `Long` | 384.4 | 19.02 | `TakeProfitSv` | +0.0027 | Sí | No | `2026-12-09 13:22:44Z` | `2026-12-09 13:22:44Z` | No / No |

- **`M2 Control2000`**: **`8`** elegibles `> 8h` (`4` `> 12h`, `3` `> 24h`):

| Símbolo | Lado | `Max MAE 1m` | `Hold Real (h)` | `Destino Real` | `Net Real ($)` | `>12h` | `>24h` | `Tocó +4bp+Fund (>8h)` | `Tocó +4bp+Fund (>12h)` | `Tocó -10bp (>24h gross / net)` |
|---|---|---:|---:|---|---:|---|---|---|---|---|
| `DOGEUSDT` | `Short` | 253.6 | 11.63 | `TakeProfitSv` | +0.7592 | No | No | No | No | No / No |
| `NEARUSDT` | `Short` | 462.4 | 10.97 | `TakeProfitSv` | +0.2562 | No | No | No | No | No / No |
| `PENDLEUSDT` | `Short` | 757.8 | 38.58 | `EndOfStreamMtm` | -0.4764 | Sí | Sí | `2026-12-08 17:09:41Z` | No | No / No |
| `AVAXUSDT` | `Long` | 409.1 | 26.20 | `TakeProfitSv` | +0.2225 | Sí | Sí | No | No | 2026-12-09 14:05:44Z / No |
| `DOTUSDT` | `Long` | 456.0 | 25.61 | `TakeProfitSv` | +0.1141 | Sí | Sí | No | No | No / No |
| `NEARUSDT` | `Short` | 472.1 | 10.47 | `TakeProfitSv` | +0.5484 | No | No | `2026-12-09 02:14:43Z` | No | No / No |
| `XRPUSDT` | `Short` | 278.4 | 10.14 | `TakeProfitSv` | +0.0131 | No | No | No | No | No / No |
| `UNIUSDT` | `Long` | 384.4 | 19.02 | `TakeProfitSv` | +0.0027 | Sí | No | `2026-12-09 13:22:44Z` | `2026-12-09 13:22:44Z` | No / No |

- **Lectura crítica `Nivel 1`**: **`7` de `8`** elegibles ya revirtieron espontáneamente a **`TakeProfitSv`** completo (`+10..16 bps`). El único candidato `EOF` (`PENDLEUSDT Short`) tocó `+8.61 bps` a las `10.73 h` (`17:09:41Z`), por lo que reducir a breakeven desde las **`8 h`** (y no esperar a `12 h`) lo habría liberado en ganancia, mientras que bajar a `-10 bps` a las `24 h` no habría capturado ni `DOTUSDT` (`max -26.06 bps`) ni `PENDLEUSDT` (`max -111.95 bps`).

#### D) Amputación Quirúrgica `Nivel 2` (`1 a 1`, financiada por `sinking_fund`, `cost_i <= SF` y `net_post > 0`)

- **`M2 Micro64` — Base (`edad >= 6h & MAE >= 350` o `DistLiq <= 13%`)**: **`6`** podas ejecutadas (`6` bloqueos previos por `cost > sinking_fund`). Neto real: **`$+1.5117`** -> Contrafactual con Nivel 2 Base: **`$+0.3426`** (`SF = $0.0000`, `VL = $0.2783`).
- **`M2 Micro64` — Sensibilidad (`edad >= 4h & MAE >= 300` o `DistLiq <= 13%`)**: **`8`** podas ejecutadas. Contrafactual con Nivel 2 Sensibilidad: **`$-0.0502`**.

| Variante (`Micro64`) | Poda UTC | Símbolo | Lado | `Edad (h)` | `MAE 1m` | `DistLiq` | `Cost ($)` | `SF Antes -> Después` | `Destino Real` | `Net Real ($)` |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|
| `Base 6h/350` | `2026-12-08 12:50:41Z` | `PENDLEUSDT` | `Short` | 6.42 | 541.4 | 14.36% | 0.4183 | $0.4204 -> $0.0021 | `EndOfStreamMtm` | -0.4764 |
| `Base 6h/350` | `2026-12-08 15:11:41Z` | `NEARUSDT` | `Short` | 10.56 | 462.4 | 18.55% | 0.1700 | $0.2006 -> $0.0307 | `TakeProfitSv` | +0.0154 |
| `Base 6h/350` | `2026-12-08 22:00:42Z` | `NEARUSDT` | `Short` | 6.23 | 472.1 | 17.86% | 0.2924 | $0.3049 -> $0.0124 | `TakeProfitSv` | +0.0175 |
| `Base 6h/350` | `2026-12-09 04:12:43Z` | `UNIUSDT` | `Long` | 9.82 | 384.4 | 17.45% | 0.1554 | $0.1601 -> $0.0047 | `TakeProfitSv` | +0.0027 |
| `Base 6h/350` | `2026-12-09 10:22:43Z` | `AVAXUSDT` | `Long` | 22.07 | 409.1 | 18.39% | 0.2814 | $0.3509 -> $0.0695 | `TakeProfitSv` | +0.0071 |
| `Base 6h/350` | `2026-12-09 13:06:43Z` | `DOTUSDT` | `Long` | 23.97 | 456.0 | 18.41% | 0.2766 | $0.3131 -> $0.0365 | `TakeProfitSv` | +0.0089 |
| `Sens 4h/300` | `2026-12-08 10:45:41Z` | `PENDLEUSDT` | `Short` | 4.33 | 418.7 | 15.77% | 0.3003 | $0.3291 -> $0.0288 | `EndOfStreamMtm` | -0.4764 |
| `Sens 4h/300` | `2026-12-08 14:47:41Z` | `NEARUSDT` | `Short` | 10.16 | 462.4 | 18.46% | 0.1844 | $0.2013 -> $0.0169 | `TakeProfitSv` | +0.0154 |
| `Sens 4h/300` | `2026-12-08 18:08:42Z` | `AVAXUSDT` | `Long` | 5.84 | 330.1 | 18.56% | 0.2382 | $0.2674 -> $0.0292 | `TakeProfitSv` | +0.0071 |
| `Sens 4h/300` | `2026-12-08 23:55:42Z` | `NEARUSDT` | `Short` | 8.15 | 472.1 | 18.26% | 0.2204 | $0.2235 -> $0.0031 | `TakeProfitSv` | +0.0175 |
| `Sens 4h/300` | `2026-12-09 07:08:43Z` | `UNIUSDT` | `Long` | 12.75 | 384.4 | 17.75% | 0.1330 | $0.1755 -> $0.0425 | `TakeProfitSv` | +0.0027 |
| `Sens 4h/300` | `2026-12-09 12:42:43Z` | `DOTUSDT` | `Long` | 23.57 | 456.0 | 17.70% | 0.4559 | $0.4632 -> $0.0073 | `TakeProfitSv` | +0.0089 |
| `Sens 4h/300` | `2026-12-09 18:30:44Z` | `UNIUSDT` | `Short` | 4.01 | 337.5 | 17.75% | 0.3141 | $0.8483 -> $0.5342 | `TakeProfitSv` | +0.0154 |
| `Sens 4h/300` | `2026-12-09 20:44:44Z` | `AVAXUSDT` | `Long` | 4.00 | 397.6 | 17.31% | 0.5430 | $1.0101 -> $0.4670 | `EndOfStreamMtm` | -0.4177 |

- **`M2 Control2000` — Base (`edad >= 6h & MAE >= 350` o `DistLiq <= 13%`)**: **`6`** podas ejecutadas (`5` bloqueos previos por `cost > sinking_fund`). Neto real: **`$+44.9443`** -> Contrafactual con Nivel 2 Base: **`$+4.7856`** (`SF = $0.0000`, `VL = $5.5196`).
- **`M2 Control2000` — Sensibilidad (`edad >= 4h & MAE >= 300` o `DistLiq <= 13%`)**: **`8`** podas ejecutadas. Contrafactual con Nivel 2 Sensibilidad: **`$+6.0268`**.

| Variante (`Control2000`) | Poda UTC | Símbolo | Lado | `Edad (h)` | `MAE 1m` | `DistLiq` | `Cost ($)` | `SF Antes -> Después` | `Destino Real` | `Net Real ($)` |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|
| `Base 6h/350` | `2026-12-08 12:05:41Z` | `NEARUSDT` | `Short` | 7.46 | 462.4 | 16.55% | 8.8360 | $9.0281 -> $0.1921 | `TakeProfitSv` | +0.2562 |
| `Base 6h/350` | `2026-12-08 13:15:41Z` | `PENDLEUSDT` | `Short` | 6.83 | 541.4 | 14.83% | 0.3783 | $0.5923 -> $0.2140 | `EndOfStreamMtm` | -0.4764 |
| `Base 6h/350` | `2026-12-08 21:53:42Z` | `NEARUSDT` | `Short` | 6.12 | 472.1 | 17.14% | 13.2557 | $13.5872 -> $0.3315 | `TakeProfitSv` | +0.5484 |
| `Base 6h/350` | `2026-12-09 02:44:43Z` | `UNIUSDT` | `Long` | 8.35 | 356.4 | 16.47% | 0.2273 | $2.5089 -> $2.2816 | `TakeProfitSv` | +0.0027 |
| `Base 6h/350` | `2026-12-09 08:18:43Z` | `DOTUSDT` | `Long` | 19.17 | 456.0 | 16.15% | 10.6834 | $10.8120 -> $0.1286 | `TakeProfitSv` | +0.1141 |
| `Base 6h/350` | `2026-12-09 12:38:43Z` | `AVAXUSDT` | `Long` | 24.34 | 409.1 | 18.73% | 6.1105 | $6.2401 -> $0.1295 | `TakeProfitSv` | +0.2225 |
| `Sens 4h/300` | `2026-12-08 10:25:41Z` | `PENDLEUSDT` | `Short` | 4.00 | 418.7 | 15.37% | 0.3333 | $5.3055 -> $4.9722 | `EndOfStreamMtm` | -0.4764 |
| `Sens 4h/300` | `2026-12-08 12:14:41Z` | `NEARUSDT` | `Short` | 7.61 | 462.4 | 16.67% | 8.4758 | $8.6949 -> $0.2190 | `TakeProfitSv` | +0.2562 |
| `Sens 4h/300` | `2026-12-08 18:06:42Z` | `AVAXUSDT` | `Long` | 5.81 | 330.1 | 18.29% | 9.6054 | $9.7112 -> $0.1058 | `TakeProfitSv` | +0.2225 |
| `Sens 4h/300` | `2026-12-09 00:59:42Z` | `NEARUSDT` | `Short` | 9.22 | 472.1 | 18.47% | 5.7903 | $6.1544 -> $0.3641 | `TakeProfitSv` | +0.5484 |
| `Sens 4h/300` | `2026-12-09 02:32:43Z` | `UNIUSDT` | `Long` | 8.15 | 310.6 | 16.86% | 0.1985 | $0.7742 -> $0.5756 | `TakeProfitSv` | +0.0027 |
| `Sens 4h/300` | `2026-12-09 08:44:43Z` | `DOTUSDT` | `Long` | 19.60 | 456.0 | 16.54% | 9.4850 | $9.9812 -> $0.4962 | `TakeProfitSv` | +0.1141 |
| `Sens 4h/300` | `2026-12-09 19:09:44Z` | `UNIUSDT` | `Long` | 4.00 | 396.4 | 16.75% | 7.1986 | $32.0522 -> $24.8536 | `EndOfStreamMtm` | -3.9826 |
| `Sens 4h/300` | `2026-12-09 20:44:44Z` | `AVAXUSDT` | `Long` | 4.00 | 397.6 | 17.31% | 4.9649 | $28.1844 -> $23.2195 | `EndOfStreamMtm` | -3.8192 |

> **Conclusión cuantitativa determinante sobre `Nivel 2`**: porque `sinking_fund` amortigua las podas sin reponer slots en la traza histórica, **`5/6` amputaciones Base en `Micro64` y `5/6` en `Control2000` cortaron posiciones que iban a revertir a `TakeProfitSv`**, colapsando el PnL neto de `+$44.94` a **`+$4.79`** en `Control2000` y de `+$1.51` a **`+$0.34`** en `Micro64` (y a **`-$0.05`** en `Micro64` bajo sensibilidad `4h/300 bps`). Si se conserva un Nivel 2 en V1.3, **no puede dispararse a `6h / 350 bps`** — debe reservarse únicamente para emergencia extrema (`Dist. Liq <= 8–10%` o `edad >= 24–36h`).

#### E) Comparativa Opcional — Estrategia D (`Equity Reset solo crónicos > 12 h` con `MTM >= W_0 * 1.015`)

- **`M2 Micro64`** (umbral `$64.96`): `252` pulsos sobre umbral, `1` posiciones crónicas (`> 12h`) evacuables:

| Primer Pulso | UTC | `MTM ($)` | Símbolo | Lado | `Edad al Disparo (h)` | `Cost ($)` | `Destino Real` | `Net Real ($)` |
|---:|---|---:|---|---|---:|---:|---|---:|
| 2248 | `2026-12-09 16:26:44Z` | 64.9670 | `PENDLEUSDT` | `Short` | 34.02 | 0.5814 | `EndOfStreamMtm` | -0.4764 |

- **`M2 Control2000`** (umbral `$2,030.00`): `357` pulsos sobre umbral, `4` posiciones crónicas (`> 12h`) evacuables:

| Primer Pulso | UTC | `MTM ($)` | Símbolo | Lado | `Edad al Disparo (h)` | `Cost ($)` | `Destino Real` | `Net Real ($)` |
|---:|---|---:|---|---|---:|---:|---|---:|
| 2029 | `2026-12-09 12:47:43Z` | 2,030.0014 | `AVAXUSDT` | `Long` | 24.49 | 5.7723 | `TakeProfitSv` | +0.2225 |
| 2029 | `2026-12-09 12:47:43Z` | 2,030.0014 | `DOTUSDT` | `Long` | 23.65 | 5.2408 | `TakeProfitSv` | +0.1141 |
| 2029 | `2026-12-09 12:47:43Z` | 2,030.0014 | `PENDLEUSDT` | `Short` | 30.37 | 0.3403 | `EndOfStreamMtm` | -0.4764 |
| 2029 | `2026-12-09 12:47:43Z` | 2,030.0014 | `UNIUSDT` | `Long` | 18.40 | 0.0578 | `TakeProfitSv` | +0.0027 |

---

## 8. Resumen Ejecutivo de Implicaciones para el Rediseño de V1.3

1. **Preservar intacto `M2_GREEN_OPT_SV` y el motor Dual-Clock `4.0 ms`**: el motor `FifoDualClockEngine` no tiene carrera temporal `hold=0s` (`LEGIT_SUBSECOND_WHIPSAW`, `0` trades `< 4.0 ms`), y `M2` es el único brazo ganador en ambos tiers (`+$1.5117` / `+2.36%` en `$64`; `+$44.9443` / `+2.25%` en `$2,000`, `MaxDD` de apenas `2.60%` / `2.15%`).
2. **Atacar el secuestro por *Stub-Fills* (`Nivel 0 Anti-Stub` + tamaño mínimo de fill en `Control2000`)**: es el mayor hallazgo estructural en `$2,000` (`28` stubs `< 15%` consumieron el **`35.89%`** de las slot-horas totales por `+$0.0744`, incluyendo el único zombi de `38.58 h` `PENDLEUSDT Short` a `1.42%` fill). `Nivel 0` habría evacuado `PENDLEUSDT` a los `56 min` por `-$0.066` y `DOTUSDT` por `-$0.049`.
3. **NO implementar Stop Duro `-350 bps`, tope duro `3L/3S` ni Poda `Nivel 2` agresiva (`6h/350 bps`)**: las tres medidas destruyen el core de mean-reversion de `M2` (`67%–75%` de los `>= 350 bps` y `79/80` entradas bloqueadas por `3L/3S` terminaron en `TakeProfitSv` ganador), recortando el neto en `66%–90%`. La protección contra zombis debe descansar en **`Nivel 0` Anti-Stub + `Nivel 1` breakeven-decay pasivo desde `8 h` (`+4 bps + funding`) + indexación del TP al funding acumulado (`Audit #3`)**, reservando `Nivel 2` únicamente para emergencia extrema de margen (`Dist. Liq <= 10%` o `edad >= 24h+`).
4. **Implementar `Opción A+` (`sinking_fund` + `vault_pending`/`vault_locked`) con umbral discreto ajustado al tier**: en `Control2000` el lote `$20` ya consolida ganancias reales (`$20.01` bloqueado antes de `EOF`), mientras en `Micro64` `$1.00` quedó a `2.5` centavos de disparar (`$0.9755`).
5. **Reemplazo obligatorio de `M3` (`m3_sprt_bounded.rs`) y ajuste de piso de capital en `ablation_policy.rs`**: el esquema activo `TrailingMfe`/`SprtAbort` de `M3` paga Taker `5.5 bps` sobre micro-movimientos y pierde `93.75%`/`76.22%`; además `try_entry_signal` necesita una compuerta explícita de salud/piso operativo en USD junto al encogimiento dinámico `free * 5`.
6. **No sobreajustar listas negras por símbolo en muestra de `42 h`**: `tick_bps` (`r = +0.86/+0.89`) y frecuencia (`r = +0.99/+0.96` con `net_tp`) rigen la física de forma continua; la selección/gestión en V1.3 (incluido `M4` de `18` pares) debe basarse en propiedades físicas continuas y control de stubs.
