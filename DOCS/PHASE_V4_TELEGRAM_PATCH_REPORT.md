# Informe Forense — Micro-Parche V4-TG (`VORTEX-ALFA-4` Notificador Dedicado Telegram Anti-Spam)

> **Veredicto**: **`GO — CERTIFICADO LOCAL`** | **Rama**: `main` (sobre `9c0f70c`, sin commit automático) | **Congelado Rust (`0` bytes de diff)**: `git diff -- src/ Cargo.toml Cargo.lock tests/` 100% vacío (`70/70` tests en `12` suites) | **Python**: `21/21` `py_compile`, `--self-test` `exit 0`, `40/40` `unittest` (`6` suites, `0` red) | **`deploy/v4/`**: `bash -n` `exit 0` + `--dry-run` `exit 0` (`3` unidades `systemd` + validación `.env` modo `600`) | **Higiene**: `100%` UTF-8 sin BOM, LF puro (`0` CRLF), `0` `__pycache__/`, `0` secretos hardcodeados

---

## 1. Resumen Ejecutivo e Inventario Exacto de Cambios

El micro-parche **V4-TG** incorpora un notificador Telegram dedicado, desacoplado y estricto en política anti-spam ([`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py)) sobre los **9 baúles aislados** de `VORTEX-ALFA-4` (`data_local/vault_v4_168h`), sin modificar un solo byte del motor Rust certificado (`src/`, `Cargo.toml`, `Cargo.lock`, `tests/`).

### 1.1 Garantía de Congelado Rust (`0` Bytes)

- **Rutas congeladas verificadas**: `src/`, `Cargo.toml`, `Cargo.lock`, `tests/`.
- **Comando de cierre**: `git diff -- src/ Cargo.toml Cargo.lock tests/` $\rightarrow$ salida vacía (`0` bytes).
- **Regresión Rust**: `cargo test --all-targets` $\rightarrow$ **`70 passed; 0 failed; 0 ignored`** across all `12` suites.

### 1.2 Inventario de Archivos Creados (`3` archivos) y Modificados (`4` archivos de código/ops + `3` docs)

| Archivo | Acción | Líneas | Responsabilidad Exacta |
|---|---|---:|---|
| [`scripts/vortex_alfa4_telegram.py`](../scripts/vortex_alfa4_telegram.py) | Creado | `1,490` | Notificador Telegram puro Python 3 stdlib (`0` deps externas), política anti-spam, 9 baúles, anti-doble-conteo MTM, heartbeat 4h + EOF, persistencia atómica y `--self-test` offline |
| [`deploy/v4/vortex-alfa4-tg.service`](../deploy/v4/vortex-alfa4-tg.service) | Creado | `30` | Unidad `systemd` dedicada (`WorkingDirectory=/home/ubuntu/vortex-alfa-4`, `EnvironmentFile=.../.env`, `MemoryHigh=96M`, `MemoryMax=128M`, `Nice=15`, `IOSchedulingClass=idle`, `Restart=on-failure`, `RestartSec=5s`) |
| [`scripts/tools/test_v4_telegram.py`](../scripts/tools/test_v4_telegram.py) | Creado | `731` | Suite `unittest` 100% offline (`8` pruebas): `CycleFlushV1..V3`, `V3 ARMED/DISARMED`, `IsolatedLiquidation`, `PruneEmergency` 2A/2B, `VaultSweep`, `$64->$95` anti-doble-conteo, silencio `TakeProfitSv`/`PruneAntiStub`, heartbeat 4h, EOF, HTTP 429 + redacción y reinicio sin duplicados |
| [`deploy/v4/install_v4_tokio.sh`](../deploy/v4/install_v4_tokio.sh) | Modificado | `313` | Paso `[4/6]` valida `.env` en modo `600` con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` (sin imprimir valores, saltando solo con `[DRY-RUN][WARN]` en `--dry-run`, sin tocar ni sobrescribir `.env`), instala las `3` unidades sin `systemctl enable` |
| [`scripts/web_observatory/vault_store.py`](../scripts/web_observatory/vault_store.py) | Modificado | `466` | Agrega `vortex-alfa4-tg.service` a `_V4_SVCS` y al resumen `SERVICES:` de `build_audit_text()` (Tab 5 `/api/audit` y UI `#srvHealthBox` lo muestran dinámicamente) |
| [`scripts/tools/test_v4_integration.py`](../scripts/tools/test_v4_integration.py) | Modificado | `741` | Actualiza `test_deploy_v4_static_and_dry_run_contracts` (las `3` unidades + chequeo modo `600`) y reemplaza la regla anterior de purga por `test_v4_telegram_security_and_zero_legacy_or_hardcoded_secrets` |
| [`scripts/tools/test_v4_web_observatory.py`](../scripts/tools/test_v4_web_observatory.py) | Modificado | `587` | Verifica que `server_health.services` en `/api/audit` y `/api/audit?format=text` incluya `vortex-alfa4-tg.service` junto a `168h` y `web` |
| [`DOCS/PHASE_V4_TELEGRAM_PATCH_REPORT.md`](./PHASE_V4_TELEGRAM_PATCH_REPORT.md) | Creado | — | Este informe forense de cierre del micro-parche V4-TG |
| [`DOCS/INDEX.md`](./INDEX.md) | Modificado | — | Registra `PHASE_V4_TELEGRAM_PATCH_REPORT.md`, `vortex_alfa4_telegram.py`, `vortex-alfa4-tg.service`, `test_v4_telegram.py` y baseline Python `40/40` |
| [`scripts/tools/README.md`](./../scripts/tools/README.md) | Modificado | — | Actualiza inventario y conteos de líneas exactos de `scripts/`, `web_observatory/`, `tools/` y `deploy/v4/` |

---

## 2. Arquitectura Anti-Spam, Invariantes y Detección de Eventos

### 2.1 Seguridad de Credenciales y Rate-Limiting Anti-429

- **Lectura estricta de entorno**: `vortex_alfa4_telegram.py` lee únicamente `os.environ.get("TELEGRAM_BOT_TOKEN")` y `os.environ.get("TELEGRAM_CHAT_ID")` (`0` flags `--env-file`, `0` lectura de `.env` en Python, `0` secretos en código). En modo live sin `--dry-run` / `--self-test`, la ausencia de cualquiera de las dos variables falla limpio con `exit 2`.
- **Redacción garantizada**: `redact_secrets()` enmascara token, `bot<token>`, `chat_id` y patrones `bot\d+:[A-Za-z0-9_-]{8,}` antes de emitir logs en `stderr`.
- **Transporte `TelegramSender`**: divide mensajes `> 4096` caracteres respetando saltos de línea, aplica intervalo mínimo (`1.1s` entre mensajes reales) y ante `HTTP 429` respeta `parameters.retry_after` / cabecera `Retry-After` más `0.5s` de resguardo.

### 2.2 Política de Silencio y Alertas Inmediatas (`🧬 [VORTEX-ALFA-4 | CICLOS $0]`)

| Fuente / Evento | Política V4-TG | Deduplicación y Alcance |
|---|---|---|
| `TakeProfitSv` (`trades.jsonl`) | **SILENCIADO** por defecto (`--include-tp-arm` opt-in apagado) | Cero ruido por cierres individuales en los 9 brazos |
| `PruneAntiStub` (`events.jsonl` / `trades.jsonl`), `BreakevenDecay`, `markout_update`, `queue_abort`, `funding_settlement`, `feeder_status` | **SILENCIADO** siempre | Protege contra saturación HTTP 429 con 9 brazos en paralelo |
| `cycle_flush` (`events.jsonl`) | **INMEDIATA** (`CycleFlushV1` / `CycleFlushV2` / `CycleFlushV3`) | Todos los tiers; muestra duración (h), `G_ciclo`, costo real de rojas (`$` y `%`), `VaultLocked` transferido (`50%`/HWM), `Capital` compuesto, rojas cerradas (`maker`/`taker`) y `drift_e8` |
| Transiciones V3 `ARMED` / `DISARMED` (`regime_1m.jsonl` + `latest_state.json`) | **INMEDIATA** (`CycleFlex-Ratchet`) | `M1CycleV3` / `M4CycleV3`, todos los tiers; incluye `r(t)` vs `theta_v3`, `r_min`, `entry_freeze`; suprime falso `DISARMED` cuando `ARMED -> LOCKED_24H` incrementa `cycles_completed` |
| `IsolatedLiquidation` (`events.jsonl` `liquidation` / `trades.jsonl` `IsolatedLiquidation`) | **INMEDIATA** (`-19.45%` 5x) | Todos los 9 brazos y tiers; deduplicación cruzada por `trade_id` (`liq:{arm}:{tier}:tid:{tid}`) |
| `PruneEmergency` (`events.jsonl` `prune_action` `Emergency` / `trades.jsonl` `PruneEmergency`) | **INMEDIATA** (`Nivel 2A` / `Nivel 2B`) | Restringida a `M3Ref`, `M1Ref`, `M4Ref`; deduplicación cruzada evento/trade en ventana `15s` (`PRUNE_EMG_DEDUP_WINDOW_NS`) |
| `vault_sweep` (`events.jsonl`) | **INMEDIATA** (`VAULT SWEEP Opción A+`) | Restringida a `M3Ref`, `M1Ref`, `M4Ref` (todos los tiers) |
| Primer cruce **`Meta $64 -> $95`** (`Micro64`) | **INMEDIATA** (1 sola vez por brazo persistida en `hit_95_arms`) | Usa identidad anti-doble-conteo `E_total_MTM_e8 = op_wallet_e8 + upnl_e8 + vault_locked_e8` (ignora `equity_mtm_e8` si hay `vault_locked_e8` explícito) |
| **Heartbeat `4h` (`--heartbeat-secs 14400`) + `EOF` (`summary_all.json`)** | **COMPACTA COMPARATIVA** | Tabla de los **9 brazos** (`E_MTM`, `VaultLocked`, `uPnL`, estado/reloj/ratio del ciclo) + **6 diferenciales** `M1CycleV{1,2,3} - M1Ref` y `M4CycleV{1,2,3} - M4Ref`; `EOF` único por `run_id` |

---

## 3. Evidencia Verbatim de Compuertas Bloqueantes

```text
1) Congelado Rust:
   git diff -- src/ Cargo.toml Cargo.lock tests/   -> (vacío, 0 bytes)
   cargo test --all-targets                       -> 70 passed; 0 failed; 0 ignored (12 suites)

2) Compilación Python e higiene:
   python -B -m py_compile (21 archivos .py bajo scripts/) -> PY_COMPILE_OK count=21 (limpieza posterior -> 0 __pycache__)
   UTF-8 sin BOM + LF puro (`\n`) en todos los archivos creados/modificados -> 0 BOM, 0 CRLF

3) Self-test y Dry-Run CLI del Notificador:
   python -B scripts/vortex_alfa4_telegram.py --self-test
     -> SELF-TEST PASS (12 immediate+HB + 2 DISARMED+EOF + 0 restart duplicates, 0 network calls)
   python -B scripts/vortex_alfa4_telegram.py --dry-run --once --vault-dir data_local/vault_v4_168h --state-file <tmp>
     -> DRY_RUN_ONCE_EXIT=0

4) Suite Python Unittest Completa (0 red):
   python -B -m unittest discover -s scripts/tools -p "test_*.py" -v
     -> Ran 40 tests in 9.358s — OK
     (test_py_c02_c03_fixes: 7, test_record_raw_tape: 8, test_select_v13_universe: 7,
      test_v4_integration: 7, test_v4_telegram: 8, test_v4_web_observatory: 3)

5) Validación deploy/v4/:
   bash -n deploy/v4/install_v4_tokio.sh deploy/v4/run_v4_168h.sh deploy/v4/run_v4_web.sh -> BASH_SYNTAX_OK (exit 0)
   bash deploy/v4/install_v4_tokio.sh --dry-run --repo-dir . --skip-build -> exit 0
     [4/6] Checking .env presence, mode 600, and Telegram keys (values never printed)...
     [DRY-RUN][WARN] Missing .../VORTEX-ALFA-4/.env (live install requires .env mode 600 with TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
     render ... vortex-alfa4-168h.service, vortex-alfa4-web.service, vortex-alfa4-tg.service
```

---

## 4. Runbook Actualizado en `sniper-tokio-v4` (`.env` Modo `600` + `3` Unidades `systemd`)

> [!CAUTION]
> **Regla Single-Shot `168 h` y Protección de `.env`**: **NUNCA** ejecutar `systemctl enable` sobre `vortex-alfa4-168h.service`, y **NUNCA** guardar `.env` con permisos distintos de `600` ni versionarlo en Git. `install_v4_tokio.sh` únicamente verifica `.env` (no lo crea ni sobrescribe).

```bash
# 1. Crear manualmente .env en el host remoto con modo estricto 600 (sin comillas extra si no hace falta)
cd /home/ubuntu/vortex-alfa-4
umask 077
cat > .env <<'EOF'
TELEGRAM_BOT_TOKEN=<TU_BOT_TOKEN>
TELEGRAM_CHAT_ID=<TU_CHAT_ID>
EOF
chmod 600 .env

# 2. Compilar binario release (-j 1), validar NTP, disco (>= 5 GiB), .env 600 e instalar las 3 unidades (sin enable)
bash deploy/v4/install_v4_tokio.sh --repo-dir /home/ubuntu/vortex-alfa-4 --min-free-gb 5

# 3. Arranque manual de las 3 unidades (motor single-shot 168h + observatorio :8794 + notificador Telegram)
sudo systemctl start vortex-alfa4-168h.service
sudo systemctl start vortex-alfa4-web.service vortex-alfa4-tg.service

# 4. Monitoreo de salud y logs
systemctl status vortex-alfa4-168h.service vortex-alfa4-web.service vortex-alfa4-tg.service --no-pager
journalctl -u vortex-alfa4-tg.service -f -n 50
curl -fsS http://127.0.0.1:8794/api/audit | python3 -m json.tool | head -n 45

# 5. Parada limpia anticipada (cierra Telegram + Web + envía SIGINT solo al feeder para EOF limpio del motor)
sudo systemctl stop vortex-alfa4-tg.service vortex-alfa4-web.service vortex-alfa4-168h.service
```
