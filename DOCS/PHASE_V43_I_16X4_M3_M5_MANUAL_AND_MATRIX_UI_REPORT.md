# PHASE 4.3-I: Expansion Canonica 16x4 = 64 (`M3Manual` & `M5Manual` Opcion A), `open_positions` 1 Hz RAM, Hover Zoom y Panel Inferior `/matrix` (Dell U2722DE `1440x2560`)

| Field | Value |
| --- | --- |
| **System / Phase** | `VORTEX-ALFA-4.3` — Phase `4.3-I` |
| **Repository / Branch / Base Commit** | `D:\Desarrollo\VORTEX-ALFA-4` \| `main` (post-`4.3-CLEAN-2`) \| `c6850f7` |
| **Execution Mode** | `LOCAL-ONLY / ZERO-DEPLOY` (`CARGO_DIFF_BYTES=0`, `FEEDER_DIFF_BYTES=0`, `DATA_LOCAL_DIFF_BYTES=0`, `RESEARCH_DIFF_BYTES=0`; no SSH, no remote `systemd`, no `git commit`/`git push`) |
| **Matrix Dimensions** | `16` arms (`M3 -> M5 -> M4`, `M3Manual #5`, `M5Manual #10`, `M4Manual #16`) x `4` tiers (`Tier100/200/1000/2000`) = `64` portfolios, `24` WS symbols (`BTCUSDT` oracle + `23` operable) |
| **Statistical & Accounting Invariants** | `ArmId::COUNT = 16`, `M_CUM_REF = 344`, `t_crit_ref = 4.1806` (Acklam `inv_norm_cdf(1 - 0.005/344) = 4.18063382`), `29` causal differentials (`116` tuples), `global_max_abs_drift_e8 == 0` |
| **Exact `i128` E8 Identities** | `op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8 == realized_net_e8`; `e_total_mtm_e8 == op_wallet_e8 + upnl_e8 + vault_locked_e8 + manual_reserve_e8` |
| **Fixed Memory & Cgroup Bounds** | `ManualReserveState == 64 B`, `[ManualReserveState; 4] == 256 B`, `[[ManualReserveState; 4]; 3] == 768 B` (`#[repr(C)]`), `[Bg01ArmTray; 16] <= 327_680 B`, `ShieldVetoDedup` `16/16`, `MemoryHigh=832M / MemoryMax=1024M` |
| **4 Leyes D & Web Compliance** | `92` `src/**/*.rs` (`18,012` L, `MAX_SRC_LINES = 323 <= 350` at `ablation_vault.rs`, `FILES_OVER_350 = 0`, `0` `let _ =`); `39` `scripts/web_observatory/*.py` (`9,722` L, `MAX_WEB_PY_LINES = 386 <= 400` at `ui_common_js.py`, `WEB_OVER_400 = 0`), `vortex_paper_ablation_web.py = 390 L <= 400`; UTF-8 no-BOM, LF |

---

## 1. Resumen Ejecutivo (6 Entregables Integrados)

1. **Expansion Canonica `14x4 = 56` -> `16x4 = 64` (`M3 -> M5 -> M4`, `24` simbolos WS)**:
   - Se incorporan `#5 M3Manual` (`M3M` / `M3_MANUAL` / `M3_Manual` sobre `M3_11`, `11` pares) y `#10 M5Manual` (`M5M` / `M5_MANUAL` / `M5_Manual` sobre `M5_HEAVY_17`, `17` pares; nombre canonico literal `M5Manual`, **no** `M5HeavyManual`), manteniendo 100% intacto `#16 M4Manual` (`M4M` / `M4_MANUAL` / `M4_Manual` sobre `UNIVERSE_18`, `18` pares) y las `13` ramas autonomas.
   - `M3Manual` y `M5Manual` implementan **Opcion A exacta** (`VolCap 120 = ON`, `Hyper1200 = ON`, `L0/L1 = ON`; `A2.4 = OFF`, `EXP_05 = OFF`, `CycleV2 = OFF`, `L2A/L2B = OFF`, `OptA+ = OFF`), verificada `1:1` entre `src/domain/arms/manual_variant.rs` (`275` L) y los `16/16` tooltips de `scripts/web_observatory/ui_arm_tooltips.py` (`262` L).
2. **Arquitectura 3-Manual Aislada (`3 x 4 = 12` Portafolios) & Hard-Lock `13` Brazos Autonomos**:
   - Cada uno de los `12` portafolios manuales (`M3Manual`, `M5Manual`, `M4Manual` x `4` tiers) opera su propio `ManualReserveState` (`64` B `#[repr(C)]`, `[ManualReserveState; 4] == 256` B, `[[ManualReserveState; 4]; 3] == 768` B) con Fondo `1/5`, candado `1-a-1` + cooldown `30m` + reembolso `1:1`, Stepper `0..=590` bps `NET_50_50` preservando `F1/5`, `ManualCycleFlush` y visuales dorados `F1/5` a `4` decimales.
   - Hard-lock estricto en HTTP (`manual_cmd.py` `325` L -> `HTTP 400` / `503`) y Rust (`ablation_manual_cmd.rs` `309` L -> `manual_command_rejected` `arm_not_manual`) contra los `13` brazos autonomos.
3. **Contrato `open_positions` 1 Hz RAM (`live_matrix.json`) + Paridad `vault_fallback`**:
   - Nuevo modulo `src/application/ablation_live_matrix_pos.rs` (`155` L) + `ablation_live_matrix.rs` (`236` L) con `pos_pool` O(1) (`64` vectores reutilizables de capacidad `MAX_TOTAL_SLOTS`) y `json_buf` de `131 KiB` (`131_072` B), publicando `open_positions` por portafolio en cada snapshot `1 Hz` sin asignaciones crecientes ni lecturas de bovedas en disco.
   - `scripts/web_observatory/live_matrix_reader.py` (`226` L) normaliza identico contrato en `ram_1hz` y `vault_fallback`, alimentando `/matrix` sin ningun `fetch` adicional.
4. **Hover Zoom en `/matrix` + Panel Inferior `"Posiciones Abiertas (N/10)"` (Dell U2722DE `1440x2560`)**:
   - `ui_matrix_css.py` (`166` L) y `ui_matrix.py` (`271` L) habilitan zoom sin reflow (`td.mx-cell:hover` / `:focus-within` -> `transform: scale(1.38)`, `z-index: 40`, fondo opaco `#0b1220` via `--mx-bg`, halo `#38bdf8` autonomo / `#fbbf24` 3 manuales, `transform-origin` de `9` zonas con `data-col` + `data-row-edge`, `0` parpadeo a `1 Hz`, `0` colision con `#mxArmTip`).
   - Nuevo modulo `scripts/web_observatory/ui_matrix_open_panel.py` (`233` L): seleccion directa `.mx-cell-sel` sin salir de `/matrix` (default `M4Manual · Tier200` persistido en `sessionStorage`), badge dorado `F1/5` a `4` decimales, enlace discreto `Abrir en / ↗`, `6` columnas ordenables via `ui_table_sort.py` (`Par`, `Lado`, `uPnL ($)`, `%Cap`, `Edad`, `Accion`), cierre directo `1-a-1` (`POST /api/manual/close-position`) y tipografia `14px` calibrada para `1440x2560` vertical.
5. **Telegram `Tier200` Split `8/8` (`scripts/vortex_alfa4_telegram.py`, `2,513` L)**:
   - `DEFAULT_INCLUDE_TP_ARMS` y `deploy/v4/vortex-alfa4-tg.service` mantienen **exactamente los `8` brazos activos** (`M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual`).
   - `8` brazos silenciados por defecto: `3` Ref + `3` Target01 + `2` nuevos manuales (`SILENCED_MANUAL_ARMS = {M3Manual, M5Manual}`), con soporte completo opt-in `F1/5` cuando se nombran explicitamente o con `--include-tp-arm ALL`.
6. **Estadistica (`M_CUM_REF = 344`), Sensores `16/16` y Systemd `MemoryHigh=832M`**:
   - `M_CUM_REF = 344` (`t_crit_ref = 4.1806`), `29` diferenciales causales = `116` tuplas (`+4`: `m3_manual_minus_m3_ref`, `m3_manual_minus_m3_v2`, `m5_manual_minus_m5_heavy_ref`, `m5_manual_minus_m5_heavy_v2`).
   - `[Bg01ArmTray; 16] <= 327_680 B` (`BG-01 [1T]` en `Tier100` sobre `16/16`), `ShieldVetoDedup` `16/16`, y `deploy/v4/vortex-alfa4-168h.service` actualizado a `MemoryHigh=832M` (desde `768M`), `MemoryMax=1024M`, `VORTEX_MAX_SECS=0`, `Restart=no`, unidad deshabilitada, `KillMode=mixed`, `KillSignal=SIGINT`.

---

## 2. Tabla Canonica `16x4 = 64` Portafolios (`M3 -> M5 -> M4`)

Orden canonico inmutable en `ArmId` (`ArmId::COUNT = 16`), `ACTIVE_ARMS`, Web Observatory y `vortex_alfa4_telegram.py` sobre `24` simbolos WS (`BTCUSDT` oraculo + `23` operables):

| # | Code | `ArmId` / Policy Name | `VaultDir` | Universe (`N`) | Cycle / Target / Treasury Mode (`4.3-I`) | Exact Defenses (`1:1` Rust & Tooltips) | TG Tier200 |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | `M3R` | `M3Ref` / `M3_REF` | `M3_Ref` | `M3_11` (`11`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 2 | `M3V2` | `M3CycleV2` / `M3_CYCLE_V2` | `M3_CycleV2` | `M3_11` (`11`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 3 | `M3V3` | `M3TargetV3` / `M3_TARGET_V3` | `M3_TargetV3` | `M3_11` (`11`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 4 | `M3T1` | `M3Target01` / `M3_TARGET_01` | `M3_Target01` | `M3_11` (`11`) | `TargetMtmAll +0.10%/+0.07%` (`NET_50_50` 50% Vault) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 5 | `M3M` | `M3Manual` / `M3_MANUAL` | `M3_Manual` | `M3_11` (`11`) | Manual `1-a-1` (`30m` cd) + Stepper `▲/▼` (`0..590` bp, `NET_50_50`) + `F1/5` + `ManualCycleFlush` | **Opcion A**: `VolCap 120`, `Hyper1200`, `L0`, `L1`; `A2.4=OFF`, `EXP_05=OFF`, `CycleV2=OFF`, `L2A/L2B=OFF`, `OptA+=OFF` | `OFF` (opt-in) |
| 6 | `M5R` | `M5HeavyRef` / `M5_HEAVY_REF` | `M5_Heavy_Ref` | `M5_HEAVY_17` (`17`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 7 | `M5V2` | `M5HeavyCycleV2` / `M5_HEAVY_CYCLE_V2` | `M5_Heavy_CycleV2` | `M5_HEAVY_17` (`17`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 8 | `M5V3` | `M5HeavyTargetV3` / `M5_HEAVY_TARGET_V3` | `M5_Heavy_TargetV3` | `M5_HEAVY_17` (`17`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 9 | `M5T1` | `M5HeavyTarget01` / `M5_HEAVY_TARGET_01` | `M5_Heavy_Target01` | `M5_HEAVY_17` (`17`) | `TargetMtmAll +0.10%/+0.07%` (`NET_50_50` 50% Vault) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 10 | `M5M` | `M5Manual` / `M5_MANUAL` | `M5_Manual` | `M5_HEAVY_17` (`17`) | Manual `1-a-1` (`30m` cd) + Stepper `▲/▼` (`0..590` bp, `NET_50_50`) + `F1/5` + `ManualCycleFlush` | **Opcion A**: `VolCap 120`, `Hyper1200`, `L0`, `L1`; `A2.4=OFF`, `EXP_05=OFF`, `CycleV2=OFF`, `L2A/L2B=OFF`, `OptA+=OFF` | `OFF` (opt-in) |
| 11 | `M4R` | `M4Ref` / `M4_REF` | `M4_Ref` | `UNIVERSE_18` (`18`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 12 | `M4F3` | `M4FortressV3` / `M4_FORTRESS_V3` | `M4_FortressV3` | `UNIVERSE_18` (`18`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `L0`, `L1`; sin `L2A/L2B`, `EXP_05` | `ON` |
| 13 | `M4V3` | `M4TargetV3` / `M4_TARGET_V3` | `M4_TargetV3` | `UNIVERSE_18` (`18`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `L2A/L2B` | `ON` |
| 14 | `M4V4` | `M4TargetV4` / `M4_TARGET_V4` | `M4_TargetV4` | `UNIVERSE_18` (`18`) | `TargetMtmAll +3.0%/+1.0%` (`300/100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `L2A/L2B` | `ON` |
| 15 | `M4T1` | `M4Target01` / `M4_TARGET_01` | `M4_Target01` | `UNIVERSE_18` (`18`) | `TargetMtmAll +0.10%/+0.07%` (`NET_50_50` 50% Vault) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 16 | `M4M` | `M4Manual` / `M4_MANUAL` | `M4_Manual` | `UNIVERSE_18` (`18`) | Manual `1-a-1` (`30m` cd) + Stepper `▲/▼` (`0..590` bp, `NET_50_50`) + `F1/5` + `ManualCycleFlush` | **Intacto**: `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `CycleV2`/`L2` | `ON` |

---

## 3. Arquitectura 3-Manual Aislada (`12` Portafolios) y Hard-Lock

### 3.1 Defensas Opcion A (`M3Manual` & `M5Manual`) vs `M4Manual`
- `src/domain/arms/manual_variant.rs` (`275` L) define `M3ManualPolicy` (`M3_11`) y `M5ManualPolicy` (`M5_HEAVY_17`) sobre `M2SteroidsConfig::{m3_11_cycle, m5_heavy_17_cycle}` con `is_manual_arm() = true`, manteniendo `VolCap 120 = ON`, `Hyper1200 = ON`, `L0/L1 = ON` y desactivando explicitamente `uses_storm_shield_a24() = false`, `uses_dir_drift_exp05() = false`, `cycle_flush_variant() = None`, `target_cycle_bps_for_tier() = None`, `uses_emergency_pruning_2a_2b() = false` y `uses_treasury_option_a_plus() = false`.
- `M4ManualPolicy` permanece 100% intacto sobre `UNIVERSE_18` con `VolCap 120 = ON`, `Hyper1200 = ON`, `A2.4 = ON`, `EXP_05 = ON`, `L0/L1 = ON` y sin `CycleV2`/`L2`.

### 3.2 Aislamiento Contable `3 x 4 = 12`, Memoria Fija y Hard-Lock
- **Aserciones en tiempo de compilacion (`#[repr(C)]`)**:
  - `ablation_manual_reserve.rs`: `size_of::<ManualReserveState>() == 64`, `size_of::<[ManualReserveState; 4]>() == 256`, `size_of::<[[ManualReserveState; 4]; ArmId::MANUAL_COUNT]>() == 768` (`MANUAL_COUNT = 3`).
  - `ablation_bg01_tracker.rs`: `size_of::<Bg01ArmTray>() <= 20_480` y `size_of::<[Bg01ArmTray; 16]>() <= 327_680 B` (`BG-01 [1T]` activo en `Tier100` para `16/16` brazos); `ShieldVetoDedup` escalado `16/16`.
- **Fondo `1/5`, Stepper `0..=590` bps y `ManualCycleFlush`**: cada uno de los `12` portafolios manuales acumula su propio `ManualReserveState` (deposito `1/5` por trade ganador neto, contador `win_mod5`, candado duro de cierre `1-a-1` si `loss_e8 > manual_reserve_e8`, reembolso `1:1` a `op_wallet_e8`, cooldown `30m` por simbolo/lado), su propio `manual_auto_target_bps` (`0 = OFF`, `1..=590` bps `NET_50_50` sobre `E_realizable` **excluyendo** `manual_reserve_e8`, preservando `F1/5` intacto) y su propio `ManualCycleFlush`.
- **Candado duro `13/13` brazos autonomos**: `POST /api/manual/close-position`, `POST /api/manual/close-cycle` y `POST /api/manual/set-target` validan `arm in {"M3Manual", "M5Manual", "M4Manual"}` en Python (`manual_cmd.py` -> `HTTP 400`, `HTTP 503` sin `cmd_dir`, `HTTP 202` valido) y `arm.is_manual()` en Rust (`ablation_manual_cmd.rs` -> emite `manual_command_rejected` con `reason = "arm_not_manual"` sin mutar estado de ninguno de los `13` brazos autonomos). `MODE-DRAIN` (`SetGlobalDrain`) sigue operando globalmente sobre `64/64` portafolios sin debilitar el hard-lock manual.

---

## 4. Contrato JSON `open_positions` 1 Hz RAM y `vault_fallback`

### 4.1 Productor O(1) en Rust (`ablation_live_matrix_pos.rs` + `ablation_live_matrix.rs`)
- `LiveMatrixWriter` (`src/application/ablation_live_matrix.rs`, `236` L) preasigna `portfolios_buf` (`64`), `pos_pool` (`64` vectores con capacidad `MAX_TOTAL_SLOTS = 10`) y `json_buf` (`131_072` B = `131 KiB`). En cada flush `1 Hz`, drena y recicla los `Vec<LiveMatrixOpenPosition>` via `pos_pool` (`0` reasignaciones crecientes) y persiste atomicamente `<path>.tmp -> rename` en `/dev/shm/vortex_alfa4/live_matrix.json`.
- `fill_open_positions_into` (`src/application/ablation_live_matrix_pos.rs`, `155` L) ordena deterministicamente por `(upnl_e8, symbol)` ascendente (peor rojo primero) y emite por cada posicion abierta:

| Campo JSON (`open_positions[]`) | Tipo | Presencia | Semantica |
| --- | --- | --- | --- |
| `symbol`, `side` | `string`, `"Long"\|"Short"` | `64/64` | Par y direccion de la posicion abierta |
| `upnl_e8`, `upnl_usd` | `i128`, `f64` | `64/64` | MTM neto de cierre taker en escala `E8` y USD |
| `upnl_pct_cap` | `f64` | `64/64` | `(upnl_e8 / max(w_op_e8, w0_e8)) * 100.0` |
| `age_secs` | `f64` | `64/64` | Edad causal `(ts_ns - entry_ts_ns) * 1e-9 >= 0` |
| `close_cost_taker_e8` | `i128` | Solo `3` manuales (`12/64`) | `max(0, -upnl_e8)` costo taker de cierre `1-a-1` |
| `reserve_covered` | `bool` | Solo `3` manuales (`12/64`) | `close_cost_taker_e8 <= max(0, manual_reserve_e8)` |
| `reserve_shortfall_e8` | `i128` | Solo `3` manuales (`12/64`) | `max(0, close_cost_taker_e8 - avail_reserve_e8)` |

### 4.2 Paridad de Lector (`scripts/web_observatory/live_matrix_reader.py`, `226` L)
- `_normalize_open_positions()` proyecta exactamente los mismos campos y orden `(upnl_e8, symbol, side)` tanto desde `live_source = "ram_1hz"` (`live_matrix.json`) como desde `live_source = "vault_fallback"` (proyeccion de `/api/status` cuando no hay snapshot RAM fresco o existe `summary_all.json`). `/matrix` consume el panel inferior directamente del payload `GET /api/matrix` a `1 Hz` con `0` llamadas HTTP extra.

---

## 5. `/matrix`: Hover Zoom, Panel `"Posiciones Abiertas (N/10)"` y Calibracion Dell U2722DE (`1440x2560`)

### 5.1 Hover Zoom sin Reflow ni Colision (`ui_matrix_css.py` `166` L + `ui_matrix.py` `271` L)
- `td.mx-cell:hover` y `td.mx-cell:focus-within` escalan la celda con `transform: scale(1.38)`, `z-index: 40`, fondo opaco `#0b1220` (evitando transparencia sobre celdas vecinas; reposo usa `var(--mx-bg, #0f172a)`), `border-radius: 8px` y halo luminoso `0 0 0 2px #38bdf8` (brazos autonomos) o `0 0 0 2px #fbbf24` (los `3` brazos manuales `.mx-cell-manual`).
- **Anclaje de 9 zonas (`transform-origin`)**: `data-col="0"` / `"3"` (bordes izq./der.) combinados con `data-row-edge="top"` (filas `0..1`) y `"bottom"` (ultimas `2` filas) garantizan que ninguna celda ampliada se recorte contra los bordes de pantalla ni cause reflow de tabla (`0` jitter/parpadeo en parches DOM `1 Hz` de `MX.cells`, `0` colision con `#mxArmTip` flotante sobre encabezados de brazo).

### 5.2 Panel Inferior `"Posiciones Abiertas (N/10)"` (`ui_matrix_open_panel.py`, `233` L)
- **Seleccion directa sin salir de `/matrix`**: click o `Enter`/`Space` sobre cualquier celda `td.mx-cell` (ignorando clicks en botones/steppers `.stp-box`) marca `.mx-cell-sel`, persiste `{ arm, tier }` en `sessionStorage["vortex_mx_sel"]` (default `M4Manual · Tier200`) y actualiza el panel en vivo a `1 Hz`.
- **Cabecera & 6 Columnas Ordenables (`ui_table_sort.py`)**: muestra contador `(N/10)`, badge de variante del portafolio seleccionado, pildora dorada `F1/5` a `4` decimales en brazos manuales (`hidden` en autonomos), enlace discreto `Abrir en / ↗`, y tabla `#tblMxOpen` (`data-sortable="1"`) con columnas `Par`, `Lado`, `uPnL ($)`, `%Cap`, `Edad`, `Accion`.
- **Accion directa `1-a-1`**:
  - Brazos manuales (`M3Manual`, `M5Manual`, `M4Manual`): `<span class="badge b-cov">CUBIERTO F1/5</span>` + boton `Cerrar` (`POST /api/manual/close-position`), o boton deshabilitado `Cerrar (Falta $X.XXXX)` a `4` decimales cuando el Fondo `1/5` no cubre la perdida taker.
  - Los `13` brazos autonomos: badge `<span class="badge b-univ">Auto</span>` (solo lectura).
- **Calibracion vertical Dell U2722DE (`1440x2560`, 100% / 125% zoom)**:
  - Tipografia de lectura a distancia (`14px` celdas, `13.5px` cabeceras sticky, `14.5px` titulo).
  - Presupuesto vertical en `2560 px`: `~110 px` cabecera/barra operador + `~1,620 px` matriz `16x4` dejan `~700–830 px` libres debajo para desplegar `10/10` posiciones abiertas completas sin scroll al `100%`, degradando limpiamente con `max-height: min(640px, 46vh); overflow-y: auto` al `125%`.

---

## 6. Estadistica (`M_CUM_REF = 344`), Telegram `8/8` y Systemd (`MemoryHigh=832M`)

- **Multiple Testing y Diferenciales Causales (`ablation_runner.rs`, `ablation_metrics_diffs.rs` `188` L)**:
  - `ArmId::COUNT = 16`, `M_CUM_REF = 344` (`+2` brazos sobre `342`), `t_crit_ref = 4.1806` (Acklam `inv_norm_cdf(1 - 0.005/344) = 4.18063382`).
  - `29` diferenciales causales x `4` tiers = `116` tuplas (`+4` nuevos: `m3_manual_minus_m3_ref`, `m3_manual_minus_m3_v2`, `m5_manual_minus_m5_heavy_ref`, `m5_manual_minus_m5_heavy_v2`).
- **Telegram `Tier200` (`scripts/vortex_alfa4_telegram.py`, `2,513` L; `deploy/v4/vortex-alfa4-tg.service`, `31` L)**:
  - `8` brazos activos por defecto (`DEFAULT_INCLUDE_TP_ARMS` y `ExecStart`): `M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual`.
  - `8` brazos silenciados por defecto: `3` Ref (`M3Ref`, `M5HeavyRef`, `M4Ref`) + `3` Target01 (`M3Target01`, `M5HeavyTarget01`, `M4Target01`) + `2` nuevos manuales (`SILENCED_MANUAL_ARMS = {M3Manual, M5Manual}`). Si el operador pasa `--include-tp-arm M3Manual,M5Manual` o `ALL`, ambos emiten la suite completa de alertas `Tier200` incluyendo reembolso y saldo `Fondo 1/5`.
- **Unidad Systemd (`deploy/v4/vortex-alfa4-168h.service`, `35` L & `install_v4_tokio.sh`, `323` L)**:
  - Cgroup ajustado a `MemoryHigh=832M` (subiendo desde `768M` por la expansion `56 -> 64` portafolios y `16` bovedas) y `MemoryMax=1024M`, manteniendo `VORTEX_MAX_SECS=0`, `Restart=no`, unidad **deshabilitada**, `KillMode=mixed` y `KillSignal=SIGINT`.

---

## 7. Metricas de Codigo y Evidencia de Verificacion (Waves 1–3 — PASS)

| Dimension / Gate | Resultado Verificado | Detalle Clave |
| --- | --- | --- |
| **Rust `src/**/*.rs` (4 Leyes D)** | **PASS** (`92` archivos, `18,012` L) | `MAX_SRC_LINES = 323 <= 350` (`ablation_vault.rs`), `FILES_OVER_350 = 0`, `0` `let _ =`, `global_max_abs_drift_e8 = 0`, nuevo `ablation_live_matrix_pos.rs` (`155` L), `ablation_live_matrix.rs` (`236` L) |
| **Rust Tests (`cargo test --all-targets`)** | **PASS** (`164/164` en `29` binarios) | `27` suites integracion (`36,683` L) + `2` unitarios; incluye nueva `tests/v43_i_16x4_m3_m5_manual_and_matrix_pos_tests.rs` (`2,067` L, `6/6` tests: 16x4/Option A/`344`/`4.1806`/`29` diffs, F1/5 `12` portafolios, Stepper+Flush, Hard-Lock `13` auto, layouts `64/256/768 B` + `BG-01 [16]`, `open_positions` `1 Hz`) |
| **Web Observatory (`scripts/web_observatory/*.py`)** | **PASS** (`39` archivos, `9,722` L) | `MAX_WEB_PY_LINES = 386 <= 400` (`ui_common_js.py`), `WEB_OVER_400 = 0`, `ui_matrix_open_panel.py = 233` L, `test_v4_phase43i.py = 295` L, `live_matrix_reader.py = 226` L, `vortex_paper_ablation_web.py = 390` L `<= 400` |
| **Web Observatory Unit Suite** | **PASS** (`20/20` tests) | Incluye `test_v4_phase43i.py` (`4/4` tests: endpoints 3 manual `202`/13 auto `400`, `/api/matrix` `64` `open_positions` RAM+fallback, Hover Zoom + panel 6 cols + runtime Node, 16 tooltips + TG + deploy + AST `<= 400` L); `tracemalloc` O1 peak `18.576 MiB < 25 MiB` |
| **Tools Suite (`scripts/tools`)** | **PASS** (`56/56` tests) | Integracion, Telegram, Web Observatory, universo y tape recorder 100% en verde sobre `16x4 = 64` |
| **Telegram `--self-test`** | **PASS** (`8` activos / `8` silenciados) | `scripts/vortex_alfa4_telegram.py` (`2,513` L): `13` alertas `Tier200`, `0` fugas Ref/Target01/M3Manual/M5Manual, opt-in `M3Manual`/`M5Manual` `F1/5` verificado, `0` llamadas de red |
| **Certificador Offline (`certify_v4_e2e.py --offline-only`)** | **PASS** (`CERT A` + `CERT C`) | `64` portafolios, `M_CUM_REF = 344`, Chaos `1..4`, `drift_e8 = 0`, `0` tokens prohibidos |
| **Aislamiento Zero-Deploy & Higiene** | **PASS** | `CARGO_DIFF_BYTES = 0`, `FEEDER_DIFF_BYTES = 0`, `DATA_LOCAL_DIFF_BYTES = 0`, `RESEARCH_DIFF_BYTES = 0`; `0` BOM, `0` CRLF, `0` `git commit`/`git push` |
