# PHASE 4.3-H: Contadores de Ciclos, 50% Vault NET_50_50 en Target01, Stepper M4Manual ▲/▼, Visuales F1/5, Ordenamiento Universal, Uptime Continuo (--max-secs 0) y MODE-DRAIN Global

| Field | Value |
| --- | --- |
| **System / Phase** | `VORTEX-ALFA-4.3` — Phase `4.3-H` |
| **Repository / Branch / Base Commit** | `D:\Desarrollo\VORTEX-ALFA-4` \| `main` \| `51d1054` |
| **Execution Mode** | `LOCAL-ONLY / ZERO-DEPLOY` (no SSH, no remote `systemd`, no `git commit` / `git push`) |
| **Matrix Dimensions** | `14` arms (`M3 -> M5 -> M4`, `M4Manual` `#14`) x `4` tiers (`Tier100/200/1000/2000`) = `56` portfolios, `24` symbols |
| **Statistical & Accounting Invariants** | `M_CUM_REF = 342`, `t_crit_ref = 4.1793`, `25` causal diffs (`100` tuples), `global_max_abs_drift_e8 == 0` |
| **Exact `i128` E8 Identities** | `op_wallet_e8 + vault_locked_e8 + manual_reserve_e8 - w0_e8 == realized_net_e8`; `e_total_mtm_e8 == op_wallet_e8 + upnl_e8 + vault_locked_e8 + manual_reserve_e8` |
| **4 Leyes D & Web Compliance** | `TOTAL_SRC_RS = 86` (`MAX_SRC_LINES = 342 <= 350`), `scripts/web_observatory/*.py = 29` (`MAX_WEB_PY_LINES = 445 <= 450`, `30` incl. entrypoint), `FORBIDDEN_SRC_HITS = 0`, `UTF-8` no-BOM, LF |

---

## 1. Resumen Ejecutivo (7 Entregables Integrados)

1. **[1] Contadores de Ciclos Cerrados (`cycles_completed` + `cycle_totals`)**:
   - Rust expone `cycles_completed: u64` por cada uno de los `56` portafolios y `cycle_totals` (`global`, `by_group: { M3, M5, M4 }`, `by_arm: { ...14 arms... }`) en `latest_state.json`, `summary_all.json` y `live_matrix.json`.
   - Web Observatory (`/matrix` y `/`) muestra `"Cyc N"` por celda, subtotal por fila de brazo, subtotal en encabezados de grupo `M3/M5/M4` y contador global en cabecera superior (`ui_operator_controls.py`).
2. **[2] 50% Vault `NET_50_50` en Todos los Brazos con Ciclos (incl. `Target01`)**:
   - `M3Target01`, `M5HeavyTarget01` y `M4Target01` (`src/domain/arms/target01_ref_variants.rs`) activan `target_cycle_sweeps_vault() = true`, barriendo `50%` del neto realizable post-taker a `VaultLocked` (`Carve-Out + NET_50_50`) al disparar `+0.10%` (`Tier100`/`Tier200`) o `+0.07%` (`Tier1000`/`Tier2000`), manteniendo sus defensas base Ref puras (`VolCap=OFF`, `Hyper1200=OFF`, `A2.4=OFF`, `EXP_05=OFF`, `L0/L1/L2A=ON`, `OptA+=OFF`) y silencio en Telegram. Todos los `11` brazos con ciclos (`8` previos + `3` `Target01`) comparten `NET_50_50`.
3. **[3] Stepper `▲/▼` por Tier en `M4Manual` (`SetManualTarget`, `0..=590` bps)**:
   - Protocolo atomico `op = "set_target"` / `SetManualTarget { cmd_id, arm: "M4Manual", tier, target_bps }` (`0 = OFF` default al arrancar, `1..=590` = `+0.01%..+5.90%`, paso `1 bp` = `0.01%`) en el nuevo `src/application/ablation_operator_ctrl.rs` (`274 <= 280` L), preservando `ablation_manual_state.rs` intacto en `342 <= 350` L.
   - Evalua `E_realizable = op_wallet_e8 + sum(position_mtm_e8)` **excluyendo** `manual_reserve_e8` (Fondo `1/5` preservado 100% intacto), barre `50%` `NET_50_50` a `VaultLocked`, incrementa `cycles_completed`, mantiene armado para ciclos sucesivos y preserva `drift_e8 == 0`. En UI (`ui_operator_controls.py`), renderiza stepper `▲/▼` por tier (sin `<select>`), auto-repeat, debounce `450ms` y candado local anti-parpadeo `2.5s`.
4. **[4] Integracion Permanente de Visuales Fondo `1/5` (4 Decimales + `/legacy`)**:
   - Vault de `M4Manual` muestra `VaultLocked + F1/5` a `4` decimales destacado en dorado (`.mx-vl-f15` / `.f15-hi` / `.f15-val`), pildora dorada `F1/5` a `4` decimales con contador `(w/5)`, `"Cerrar (Falta $X.XXXX)"` a `4` decimales y en `/legacy` tarjetas dedicadas `"Vault (VL + F1/5)"` (4 decimales) y `"Fondo 1/5 (Asistido)"`. Tooltips (`ui_arm_tooltips.py`) alineados `14/14` 1:1 con Rust (`M3T1`, `M5T1`, `M4T1` con `50% Vault NET_50_50` y `M4M` documentando stepper `▲/▼`).
5. **[5] Motor Universal de Ordenamiento de Cabeceras de Tablas (`ui_table_sort.py`)**:
   - Nuevo modulo `scripts/web_observatory/ui_table_sort.py` (`162 <= 230` L) que habilita click en cabeceras `<th>` de listas de `/` y `/legacy` (`tblArms`, `tblCycles`, `tblDiffs`, `tblOpen`, `tblEvents`, `tblFifo`, `tblVaults`, `tblMarket`, `tblLegOpen`), alternando Mayor->Menor / Menor->Mayor y A->Z / Z->A, enviando `"-" / "N/A"` al final y persistiendo estado `{ col, dir }` entre recargas automaticas, sin interferir con el ordenamiento server-side `UI-01` de Trades Cerrados (`tblTrades`, `tblLegTrades`, `data-server-sort="1"`).
6. **[6] Widget Uptime Continuo `Xd Yh Zm` sin Limite de 7 Dias (`--max-secs 0`)**:
   - `scripts/live_feeder_bybit.py` soporta `--max-secs 0` como modo continuo sin deadline hasta `SIGINT`/`SIGTERM` (rechazando valores `< 0` o no finitos; manteniendo 100% intacto `--max-secs > 0`), y `deploy/v4/` fija `VORTEX_MAX_SECS=0` por defecto (mantenimiento manual mediante `MODE-DRAIN` + `SIGINT`, conservando EOF MTM flush).
   - Se elimina la barra `168h` de `/matrix`, `/` y `/legacy`, reemplazada por el widget `Uptime Xd Yh Zm` + pill `"ACTIVO · CONTINUO"` (verde pulsante) o `"DETENIDO (EOF)"`.
7. **[7] Boton Global `MODE-DRAIN` (`SetGlobalDrain { cmd_id, enabled: bool }`)**:
   - Control global sobre `56/56` portafolios (`POST /api/system/drain-mode` -> cola atomica `op="set_global_drain"`). Cuando `enabled=true`, cancela todas las ordenes limite de entrada pendientes en la cola FIFO (`pending_entries_cancelled`), bloquea nuevas entradas en los `14x4` portafolios sin debilitar el hard-lock `arm == "M4Manual"` de cierres manuales, y deja vivas las posiciones abiertas ("zombis") hasta su cierre natural (`TakeProfitSv`, `Hyper1200`, `L0/L1/L2A/L2B`, `CycleV2`, `TargetMtmAll`, `M4Manual`, funding o liquidacion aislada), reportando `global_drain_mode` y `total_open_positions` exactos hasta `0` abiertas y revirtiendo limpiamente con `enabled=false`.

---

## 2. Tabla Canonica Actualizada 14x4 = 56 Portafolios (`M3 -> M5 -> M4`)

| # | Code | `ArmId` / Policy Name | `VaultDir` | Universe (`N`) | Cycle / Target / Treasury Mode (`4.3-H`) | Exact Defenses (`1:1` Rust) | TG Tier200 |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | `M3R` | `M3Ref` / `M3_REF` | `M3_Ref` | `M3_11` (`11`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 2 | `M3V2` | `M3CycleV2` / `M3_CYCLE_V2` | `M3_CycleV2` | `M3_11` (`11`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 3 | `M3V3` | `M3TargetV3` / `M3_TARGET_V3` | `M3_TargetV3` | `M3_11` (`11`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 4 | `M3T1` | `M3Target01` / `M3_TARGET_01` | `M3_Target01` | `M3_11` (`11`) | `TargetMtmAll +0.10%/+0.07%` (`NET_50_50` 50% Vault) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 5 | `M5R` | `M5HeavyRef` / `M5_HEAVY_REF` | `M5_Heavy_Ref` | `M5_HEAVY_17` (`17`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 6 | `M5V2` | `M5HeavyCycleV2` / `M5_HEAVY_CYCLE_V2` | `M5_Heavy_CycleV2` | `M5_HEAVY_17` (`17`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 7 | `M5V3` | `M5HeavyTargetV3` / `M5_HEAVY_TARGET_V3` | `M5_Heavy_TargetV3` | `M5_HEAVY_17` (`17`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `L0`, `L1`; sin `L2A/L2B`, `A2.4`, `EXP_05` | `ON` |
| 8 | `M5T1` | `M5HeavyTarget01` / `M5_HEAVY_TARGET_01` | `M5_Heavy_Target01` | `M5_HEAVY_17` (`17`) | `TargetMtmAll +0.10%/+0.07%` (`NET_50_50` 50% Vault) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 9 | `M4R` | `M4Ref` / `M4_REF` | `M4_Ref` | `UNIVERSE_18` (`18`) | `OptA+` + `Sinking Fund` (sin Cycle) | `L0`, `L1`, `L2A/L2B`; sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 10 | `M4F3` | `M4FortressV3` / `M4_FORTRESS_V3` | `M4_FortressV3` | `UNIVERSE_18` (`18`) | `CycleV2` (`24h`, `10%->35%`, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `L0`, `L1`; sin `L2A/L2B`, `EXP_05` | `ON` |
| 11 | `M4V3` | `M4TargetV3` / `M4_TARGET_V3` | `M4_TargetV3` | `UNIVERSE_18` (`18`) | `TargetMtmAll +1.0%` (`100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `L2A/L2B` | `ON` |
| 12 | `M4V4` | `M4TargetV4` / `M4_TARGET_V4` | `M4_TargetV4` | `UNIVERSE_18` (`18`) | `TargetMtmAll +3.0%/+1.0%` (`300/100` bps, `NET_50_50`) | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`, `L0`, `L1`; sin `L2A/L2B` | `ON` |
| 13 | `M4T1` | `M4Target01` / `M4_TARGET_01` | `M4_Target01` | `UNIVERSE_18` (`18`) | `TargetMtmAll +0.10%/+0.07%` (`NET_50_50` 50% Vault) | `L0`, `L1`, `L2A` (`L2B=0`, `OptA+=OFF`); sin `VolCap`, `Hyper1200`, `A2.4`, `EXP_05` | `OFF` |
| 14 | `M4M` | `M4Manual` / `M4_MANUAL` | `M4_Manual` | `UNIVERSE_18` (`18`) | Manual `1-a-1` (`30m` cd) + Stepper `▲/▼` (`0..590` bp, `NET_50_50`) + `F1/5` + `ManualCycleFlush` | `VolCap 120`, `Hyper1200`, `A2.4`, `EXP_05`; sin `CycleV2`/`L2` | `ON` |

---

## 3. Contratos de Operador, Modo Continuo & Salud de Archivos

### 3.1 `SetManualTarget` (`POST /api/manual/set-target`, cola atomica `op = "set_target"`)
- **Payload**: `{ cmd_id, arm: "M4Manual", tier, target_bps }` (`POST` acepta `{ arm, tier, target_bps }` y genera `cmd_id` atomico).
- **Hard-Lock**: `arm == "M4Manual"` obligatorio y `target_bps` entero en `0..=590` (`0 = OFF`, `1..=590` = `+0.01%..+5.90%`). HTTP `400` en rango/brazo/tier invalido; `503` sin `cmd_dir`; `202` si encolado. Rust rechaza cualquier `arm != "M4Manual"` (`arm_not_manual`) o `target_bps > 590` (`target_bps_out_of_range`) emitiendo `manual_command_rejected` sin mutar estado.
- **Disparo Causal e Invariancia `F1/5`**: Usa `E_realizable = op_wallet_e8 + sum(position_mtm_e8)` (`manual_reserve_e8` excluido del denominador/numerador). Al cruzar `>= W_base + floor(W_base * target_bps / 10_000)`, cierra el 100% (`ExitReason::CycleTargetFlush`, `exit_queue_wait_ms = 0`), aplica `Carve-Out + NET_50_50` (`50%` a `VaultLocked`), mantiene `manual_reserve_e8` 100% intacto, incrementa `cycles_completed += 1` y permanece armado.

### 3.2 `SetGlobalDrain` (`POST /api/system/drain-mode`, cola atomica `op = "set_global_drain"`)
- **Payload**: `{ enabled: true | false }` (`bool` estricto en Python y `Value::as_bool` en Rust; strings como `"true"` son rechazadas con HTTP `400` / rechazo Rust).
- **Efecto en `enabled = true`**: Fija `global_drain_mode = true` en `56/56` portafolios, cancela todas las ordenes limite pendientes en FIFO (`pending_entries_cancelled`, `0` fills / `0` drift), bloquea nuevas entradas en los `14` brazos (incl. `Ref` y `M4Manual`), preserva 100% vivas todas las posiciones abiertas ("zombis") hasta su cierre natural, emite `global_drain_mode_changed` y flushea `latest_state.json` + `live_matrix.json` de inmediato. Con `enabled = false`, reanuda entradas normalmente.

### 3.3 Modo Continuo `--max-secs 0` y Despliegue (`deploy/v4/`)
- `scripts/live_feeder_bybit.py`: `--max-secs 0` ejecuta sin fecha de corte hasta `SIGINT`/`SIGTERM` (conservando deadline acotado para `--max-secs > 0` y rechazando `< 0` o no-finito).
- `deploy/v4/`: `run_v4_168h.sh` y `vortex-alfa4-168h.service` fijan `VORTEX_MAX_SECS=0` por defecto; unidad `vortex-alfa4-168h.service` permanece **deshabilitada** (`MemoryHigh=768M`, `MemoryMax=1024M`, `KillMode=mixed`, `KillSignal=SIGINT`). Para cierre ordenado: activar `MODE-DRAIN` en Web, esperar `0` abiertas y ejecutar `sudo systemctl stop vortex-alfa4-168h.service` para disparar `SIGINT` -> `close_all_eof_mtm()`.

### 3.4 Conteos de Lineas (4 Leyes D y Python Web)
- **Rust (`src/**/*.rs`)**: `86` archivos, **`MAX_SRC_LINES = 342 <= 350`**, `FILES_OVER_350 = 0`, `ablation_operator_ctrl.rs = 274 <= 280` L, `ablation_manual_state.rs = 342` L (intacto), `ablation_manual_cmd.rs = 317` L.
- **Web Observatory (`scripts/web_observatory/*.py`)**: `29` archivos internos (`30` con `vortex_paper_ablation_web.py`), **`MAX_WEB_PY_LINES = 445 <= 450`** (`test_v4_web_observatory.py`), `WEB_OVER_450 = 0`, `ui_operator_controls.py = 295` L, `ui_table_sort.py = 162` L, `test_v4_phase43h.py = 206` L, `http_server.py = 416` L.

---

## 4. Evidencia de Verificacion (Gates 1, 2 y 3 — PASS)

- **GATE 1 (Rust completo, exit `0`)**: `cargo fmt --all -- --check && cargo clippy --all-targets -- -D warnings && cargo test --all-targets && cargo build --release --bin vortex-alfa` -> **`27` binarios / `155` tests passed (`0` failed, `0` ignored)**, incluyendo `v43_h_stepper_vault50_drain_tests` (`3/3` OK), `v43_g` (`4/4`), `v43_f` (`4/4`), `v43_e` (`6/6`), `v43_d` (`6/6`). Build release compilado en `24.36s`.
- **GATE 2 (Python + Telegram + Certificador E2E/Chaos, exit `0`)**:
  - `python -B scripts/vortex_alfa4_telegram.py --self-test` -> `SELF-TEST PASS (13 Tier200 alerts incl. M4Manual F1/5 + TargetMtmAll + 14 arms + 0 Ref/Target01 leaks + 0 Tier100/1000/2000 leaks + 0 HB/EOF by default + 0 restart duplicates, 0 network calls)`.
  - `python -B -m unittest discover -s scripts/tools -p "test_*.py" -v` -> **`56` tests in `39.494s` OK** (`[RAM_BOUNDS] peak_mib=5.609 MiB`, `[RAM_BOUNDS_V43] peak_mib=1.481 MiB`).
  - `python -B -m unittest discover -s scripts/web_observatory -p "test_*.py" -v` -> **`12` tests in `10.228s` OK** (`[TRACEMALLOC] V4.3 Web Observatory peak=2.959 MiB (< 25 MiB limit)`).
  - `python -B scripts/tools/certify_v4_e2e.py --offline-only` -> `[CERT A PASS]` (`portfolios: 56`, `m_cum_ref: 342`, `target_mtm_flushes: 16`, `target01_flushes: 12`, `tracemalloc_peak_mib: 2.132`) y `[CERT C PASS]` (`chaos_1..4`, `eof_closes_total: 136`, `arms_with_eof_mtm: 14`, `drift_e8: 0`, `git_archive_entries: 282`, `forbidden_archive_entries: 0`).
- **GATE 3 (4 Leyes D + Higiene + Scope)**: `TOTAL_SRC_RS=86`, `MAX_SRC_LINES=342<=350`, `FILES_OVER_350=0`, `WEB_PY_FILES=29`, `MAX_WEB_PY_LINES=445<=450`, `WEB_OVER_450=0`, `FORBIDDEN_SRC_HITS=0`, `CARGO_DIFF_BYTES=0`, `DATA_LOCAL_DIFF_BYTES=0`, `RESEARCH_DIFF_BYTES=0`, `SNIPER_DIFF_BYTES=0`, `BOM=0`, `CRLF=0`, `PYCACHE=0`, `HEAD=51d1054`, `0` `git commit` / `0` `git push`.
