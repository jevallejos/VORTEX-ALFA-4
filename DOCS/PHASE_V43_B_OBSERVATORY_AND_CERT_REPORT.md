# VORTEX-ALFA-4.3 — Fase 4.3-B Web Observatory (:8794 UI-01), V4.3 Telemetry & E2E Offline Certification Report

> **Status**: **CERTIFIED LOCAL-ONLY / ZERO-DEPLOY** (`0` SSH, `0` network, `0` git commits/push, `0` changes to Rust `src/**`, `tests/**`, `Cargo.toml`, `Cargo.lock`, `live_feeder_bybit.py`, `vortex_alfa4_telegram.py`, `deploy/**`, `scripts/research/**`, or `data_local/**`) | **Branch / Scope**: `feat/v43-chassis` (`VORTEX-ALFA-4.3`, Fase 4.3-B) | **Invariants**: `M_CUM_REF = 329`, `t_crit = 4.1705`, `11 × 4 = 44` portfolios, `global_max_abs_drift_e8 == 0`, pure Python 3 stdlib (`0` pip, `0` external CDNs) | **Module Ceiling**: `18` files in `scripts/web_observatory/*.py` (`MAX_PY_LINES = 429 <= 450`) | **RAM Bounds**: `tracemalloc peak = 5.337 MiB` (full V4.2.1 stress) & `1.450 MiB` (V4.3 `BG-01` + `flight_blackbox_60s` + `BV-01` + `BV-06` stress), both `< 25 MiB`

---

## 1. Executive Verdict & Scope Isolation

Fase 4.3-B upgrades the read-only Web Observatory (`:8794`) to full-history server-side filtering and sorting (`UI-01` across both Tab 4 and `/legacy`), adds bounded-RAM V4.3 telemetry ingestion and exposure (`BV-01`, `BV-06`, `BG-01 [1T]`, `BV-04`), decomposes `vault_store.py`, `ui_app_js.py`, and `ui_templates.py` strictly under the `<= 450`-line maintainability cap, expands `scripts/tools/test_v4_web_observatory.py`, and passes end-to-end offline + Chaos certification (`certify_v4_e2e.py --offline-only`) without touching any Rust, feeder, Telegram, deploy, or research artifacts.

- **Allowed Write Surface Respected**: Only `scripts/web_observatory/*.py`, `scripts/tools/test_v4_web_observatory.py`, `DOCS/PHASE_V43_B_OBSERVATORY_AND_CERT_REPORT.md`, and `+1` row in `DOCS/INDEX.md` (`certify_v4_e2e.py` required zero edits and passed unchanged).
- **No Aggregate Contamination**: `resolve_arm_strict` and `resolve_tier_strict` reject `"ALL"`, `"Todos"`, `"todas"`, `"*"` and purged V4.0 identifiers with `HTTP 400`; Brazo and Capital selectors contain zero aggregate options.
- **Zero External CDNs / Offline Self-Containment**: `CDN_HITS = 0` (`0` `http://`/`https://` references in `ui_*.py`), `BOM_HITS = 0`, `CR_HITS = 0`, `PYCACHE_DIRS = 0`.

---

## 2. `scripts/web_observatory/*.py` Module Table (`18` Modules, `MAX_PY_LINES = 429 <= 450`)

| Module | Lines | Role & Responsibility |
|---|---:|---|
| [`__init__.py`](../scripts/web_observatory/__init__.py) | `165` | Canonical constants (`M_CUM_V4=329`, `T_CRIT_V4=4.1705`), `11` arms (`M1->M3->M4`), `4` tiers, universes, strict arm/tier resolvers |
| [`goal_metrics.py`](../scripts/web_observatory/goal_metrics.py) | `218` | Observational `Tier100` `$100 -> $150` (`+50.00%`) streaming curve compressor and ETA tracker |
| [`http_server.py`](../scripts/web_observatory/http_server.py) | `344` | HTTP API router (`/`, `/matrix`, `/legacy`, `/health`, `/api/status`, `/api/audit`, `/api/vault/*`, `/api/klines`, `/api/trades`) with `2.0s` TTL + `stat` cache, V4.3 fields in `/api/audit`, and strict `HTTP 400` mapping for `UI-01` params |
| [`klines_cache.py`](../scripts/web_observatory/klines_cache.py) | `317` | Thread-safe LRU Bybit V5 linear kline cache with deterministic `1 MiB` tail `market_1m.jsonl` / `regime_1m.jsonl` offline fallback |
| [`ui_app_js.py`](../scripts/web_observatory/ui_app_js.py) | `273` | 5-tab SPA state controller (`ST`), Tab 4 `UI-01` filter/sort bindings (`loadTrades`, `clearTradesFilters`), Tab 5 V4.3 telemetry cards, re-exporting `COMMON_JS` & `LEGACY_JS` |
| [`ui_charts_js.py`](../scripts/web_observatory/ui_charts_js.py) | `373` | Offline HTML5 `<canvas>` engine for OHLC + `ENTRY`/`TP`/`SL`/`LIQ 5x`, FIFO capacity, and `$100 -> $150` curves |
| [`ui_common_js.py`](../scripts/web_observatory/ui_common_js.py) | `350` | Shared vanilla JS helpers: `normTrade` (V4.3 fields), `fetchVaultTrades`, `syncSortHeaders`, `nextSortState`, `updatePagerUi`, `renderServerHealthHtml` |
| [`ui_legacy_js.py`](../scripts/web_observatory/ui_legacy_js.py) | `83` | `/legacy` state controller (`LEG`) wired to server-side `UI-01` filters, `Limpiar filtros`, and `100%`-history header sorting |
| [`ui_legacy_template.py`](../scripts/web_observatory/ui_legacy_template.py) | `189` | Shared HTML primitives (`_head`, `_time_progress_bar`, `_sort_th`, `_trade_filter_controls`) and `/legacy` view renderer |
| [`ui_matrix.py`](../scripts/web_observatory/ui_matrix.py) | `347` | Standalone fullscreen `100vw × 100vh` `/matrix` command grid (`M1 -> M3 -> M4`, `OpW`, `Vault`, `% Cap`, `A2.4`) |
| [`ui_styles.py`](../scripts/web_observatory/ui_styles.py) | `219` | Dark monospace CSS tokens plus accessible `.th-sort` / `.sort-btn` (`aria-sort`) and `.btn-clear` styles |
| [`ui_templates.py`](../scripts/web_observatory/ui_templates.py) | `245` | Main 5-tab observatory HTML renderer (`/`) with Tab 4 `UI-01` filters, `Limpiar filtros`, and `aria-sort` columns (`re-exports render_legacy_html`) |
| [`vault_arm_cache.py`](../scripts/web_observatory/vault_arm_cache.py) | `258` | Per-arm bounded-RAM `_ArmVaultCache` (`deque` caps, `fast-skip` for `flight_blackbox_60s` & `post_tp_first_hit_60s`, `BV-06` RSS tracking) |
| [`vault_builders.py`](../scripts/web_observatory/vault_builders.py) | `219` | Anti-double-count `_build_portfolio_row`, `_build_open_position`, and plain-text `build_audit_text` with `V43_TELEMETRY` header |
| [`vault_payload.py`](../scripts/web_observatory/vault_payload.py) | `234` | `assemble_audit_payload` aggregating `11×4` portfolios, `12×4=48` diffs, `l5_bv01_*`, `rss_kib`, `bg01_events`, and `flight_bb` |
| [`vault_records.py`](../scripts/web_observatory/vault_records.py) | `375` | Slotted `_TradeRec` (with optional V4.3 fields), `_EventRec`, `_MarketBar1m`, `_RegimePoint`, `_FifoAccum`, `_JsonlTail` |
| [`vault_store.py`](../scripts/web_observatory/vault_store.py) | `429` | Thread-safe `VaultObservatoryStore` facade, `market_1m.jsonl` `BV-01` tracker, systemd/host health (`_V4_SVCS`), and public re-exports |
| [`vault_trades_query.py`](../scripts/web_observatory/vault_trades_query.py) | `301` | Strict `UI-01` query validators (`HTTP 400`), streaming disk fallback when `trades_total > 2000`, and `None`-safe deterministic global sorting |

---

## 3. Deliverable 1 (`UI-01`) — Full-History Filters & Global Sorting Contract

### 3.1 `GET /api/vault/<arm>/trades` (and `/api/trades`) Backend Contract

Filters and global sorting are applied across **100% of closed trades** for `(arm, tier)` **before** applying `offset`/`limit` pagination. When a vault exceeds the `2,000`-record in-RAM tail buffer (`trades_total > len(c.trades)`), `vault_trades_query.py` streams `trades.jsonl` directly from disk, recording `unfiltered_total`, `available_symbols`, and `available_reasons` over the complete history while instantiating `_TradeRec` objects strictly for matching rows.

- **Filter Query Parameters** (all invalid or wildcard values raise `ValueError` -> `HTTP 400`):
  - `tier`: required strict tier (`Tier100`, `Tier200`, `Tier1000`, `Tier2000`).
  - `symbol`: exact symbol match (rejects `ALL`/`Todos`/`*`).
  - `side`: `""` | `"Long"` | `"Short"` (case-insensitive; any other non-empty value -> `HTTP 400`).
  - `reason` (alias `exit_reason`): exact match on `exit_reason` (conflicting non-empty `reason != exit_reason` or `ALL`/`Todos` -> `HTTP 400`).
  - `pnl`: `""` | `"pos"` (`net_e8 > 0`) | `"neg"` (`net_e8 < 0`) | `"zero"` (`net_e8 == 0`) (invalid -> `HTTP 400`).
  - `stub`: `""` | `"only"` (`is_stub_fill == True`) | `"exclude"` (`is_stub_fill == False`) (invalid -> `HTTP 400`).
- **Global Sorting Parameters**:
  - `sort_by`: strict whitelist `{ts, symbol, side, fill_ratio, gross, fees, net_bps, net, hold_s, reason, mae_bps, mfe_bps, queue_wait_ms}` (default `"ts"`; outside whitelist -> `HTTP 400`).
  - `sort_dir`: `"desc"` | `"asc"` (default `"desc"`; invalid -> `HTTP 400`).
  - Deterministic tie-breaking by `(close_ts_ns, trade_id)` with `None`-safe partitioning (records with `queue_wait_ms = None` sort cleanly at the end in both `asc` and `desc`).
- **Response Fields**:
  - Preserves all legacy keys (`arm`, `tier`, `total`, `total_matched`, `limit`, `offset`, `totals`, `by_reason`, `by_symbol`, `items`, `vault_dir`).
  - Adds `filtered_total`, `unfiltered_total`, `sort_by`, `sort_dir`, `applied_filters`, `available_symbols`, `available_reasons`.
  - Serializes optional V4.3 item fields (`None` when absent in V4.1/V4.2.1): `queue_wait_ms`, `l1_ratio_at_fill`, `vetoes_caused_while_open`, `tp_clamped_16`, `age_at_max_mae_s`.

### 3.2 Synchronized Tab 4 & `/legacy` Frontend

- Both views expose identical trade filter controls (`Par`, `Lado`, `Razon`, `PnL`, `Stub`, `Filas`) plus `Limpiar filtros` (`btnTrClear` / `btnLegClear`), resetting filters to empty, `offset=0`, `sort_by="ts"`, and `sort_dir="desc"`.
- Clickable `<th>` column headers host full-cell `<button type="button" class="sort-btn">` controls with `aria-sort="ascending|descending|none"` on `<th data-sort="...">` and visual `▲`/`▼`/`⇅` indicators; every click requests server-side sorting across 100% of filtered history (zero client-side page sorting).
- Range status displays `"Mostrando X–Y de Z filtrados (de N totales)"`.

---

## 4. Deliverable 2 — V4.3 Telemetry (`BV-01`, `BV-06`, `BG-01`, `BV-04`), `tracemalloc` & Retrocompatibility

### 4.1 `fast-skip` RAM Protection & Parity Exposure

- **`BG-01 [1T]` (`post_tp_first_hit_60s`)**: Increments per-arm counters (`bg01_post_tp_count`, `bg01_plus20`, `bg01_minus10`, `bg01_timeout`) and keeps a bounded `deque(maxlen=25)` of lightweight metadata without storing records in `c.events`.
- **`BV-04` (`flight_blackbox_60s`)**: Increments `flight_bb_total` and per-trigger counters (`fast_dd_500bp`, `near_liq_10pct`, `isolated_liquidation`) while discarding the heavy 60-element `samples[]` payload immediately.
- **`BV-01` (`min_bid_l5_e8` / `min_ask_l5_e8`)**: Counts non-null L5 depth coverage across `market_1m.jsonl` symbol rows and exposes `l5_bv01_present` and `l5_bv01_total` at top level and inside `mid_e8_coverage` in `/api/status` and `/api/audit`.
- **`BV-06` (`engine_rss_kib` / `feeder_rss_kib`)**: Extracts the latest RSS values from `feeder_status` events and exposes `rss_kib: {"engine_rss_kib": ..., "feeder_rss_kib": ...}` at top level and inside `feeder_health`.
- **`/api/audit?format=text` Header Line**: Emits right below `FEEDER:` before `[1/4]`:
  ```text
  V43_TELEMETRY: L5_BV01=<present>/<total> | rss_kib(eng=<eng>,feed=<feed>) | BG01_1T=<tot> (+20=<p20>/-10=<m10>/to=<to>) | flight_bb(fast500=<f500>,near10=<n10>,liq=<liq>)
  ```

### 4.2 `tracemalloc` Peak RAM & V4.1 / V4.2.1 Retrocompatibility

- **V4.2.1 Heavy Stream (`test_ram_bounds_streaming_and_status_cache_ttl`)**: `5,000` trades, `25,000` `queue_abort`, `5,000` `post_close_update`, `10,000` `slot_veto_signal`, `2,500` `markout_update`, `1,500` `cycle_flush`, `500` `flight_blackbox_60s` (`60` samples each), `5,000` `shield_veto_signal`, and `2,500 × 24` `market_1m.jsonl` pulses -> **`tracemalloc` `cur = 4.875 MiB`, `peak = 5.337 MiB`** (`< 25 MiB`).
- **V4.3 Heavy Telemetry (`test_v43_telemetry_bv01_bv06_bg01_bv04_and_ram_under_25_mib`)**: `3,000` `post_tp_first_hit_60s` + `1,000` `flight_blackbox_60s` (`60` samples each) + `1,000` `market_1m` slots (`BV-01`) + `feeder_status` (`BV-06`) -> **`tracemalloc` `cur = 0.625 MiB`, `peak = 1.450 MiB`** (`< 25 MiB`).
- **V4.1 & V4.2.1 Retrocompatibility**: Verified across `test_v41_9_vault_retrocompat_without_market_1m` and `test_retrocompat_v41_v421_zero_errors_and_sort_none_safe` (`0` errors, `l5_bv01_present = 0`, `rss_kib = (0, 0)`, `bg01_events.total = 0`, `HTTP 200` on `sort_by=queue_wait_ms` `asc`/`desc` with `None` fields).

---

## 5. Verification Gates 1–5 Summary

All five blocking gates passed after completion of implementation and testing:
- **Gate 1**: `py_compile` exit `0`, `MAX_PY_LINES = 429 <= 450`, `BOM_HITS = 0`, `CR_HITS = 0`, `CDN_HITS = 0`, `PYCACHE_DIRS = 0`.
- **Gate 2**: `31/31` Python `unittest` tests PASS (`test_v4_web_observatory.py`, `test_v4_telegram.py`, `test_v4_integration.py`) with `tracemalloc` peak `5.337 MiB` and `1.450 MiB` (`< 25 MiB`).
- **Gate 3**: `certify_v4_e2e.py --offline-only` -> `CERT A PASS`, `CERT C PASS` (Chaos 1..4), `CERTIFY_EXIT=0`, `drift_e8 = 0`, `m_cum = 329`, `portfolios = 44`.
- **Gate 4**: `git diff --stat -- src tests Cargo.toml Cargo.lock scripts/live_feeder_bybit.py scripts/vortex_alfa4_telegram.py deploy scripts/research` -> 100% empty.
- **Gate 5**: `cargo test --test v43_chassis_telemetry_tests` -> `10/10` OK.
