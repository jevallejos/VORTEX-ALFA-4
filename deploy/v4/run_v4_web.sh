#!/usr/bin/env bash
set -euo pipefail
# VORTEX-ALFA-4.3 Loopback Web Observatory (24 Symbols, 16 Arms, 4 Tiers, 64 Portfolios, 16 Vaults + market_1m.jsonl, /, /matrix, /legacy)

PY="${VORTEX_PYTHON:-python3}"
SCRIPT="${VORTEX_WEB_SCRIPT:-scripts/vortex_paper_ablation_web.py}"
HOST="${VORTEX_WEB_HOST:-127.0.0.1}"
PORT="${VORTEX_WEB_PORT:-8794}"
VAULT_DIR="${VORTEX_VAULT_DIR:-data_local/vault_v4_168h}"
MANUAL_CMD_DIR="${VORTEX_MANUAL_CMD_DIR:-data_local/v4_manual_cmds}"
LIVE_MATRIX_PATH="${VORTEX_LIVE_MATRIX_PATH:-/dev/shm/vortex_alfa4/live_matrix.json}"
SUMMARY_JSON="${VORTEX_SUMMARY_JSON:-data_local/v4_168h_summary.json}"
EVENTS_JSONL="${VORTEX_EVENTS_JSONL:-}"
TRADES_JSONL="${VORTEX_TRADES_JSONL:-}"

case "$PORT" in
    ''|*[!0-9]*)
        echo "[run_v4_web] ERROR: VORTEX_WEB_PORT must be a positive integer in 1..65535, got '${PORT}'" >&2
        exit 2
        ;;
esac
if [ "$PORT" -lt 1 ] || [ "$PORT" -gt 65535 ]; then
    echo "[run_v4_web] ERROR: VORTEX_WEB_PORT must be in 1..65535, got '${PORT}'" >&2
    exit 2
fi
if [ ! -f "$SCRIPT" ]; then
    echo "[run_v4_web] ERROR: web observatory script not found: $SCRIPT" >&2
    exit 1
fi
if ! command -v "$PY" >/dev/null 2>&1 && [ ! -x "$PY" ]; then
    echo "[run_v4_web] ERROR: python executable not found: $PY" >&2
    exit 1
fi

HELP_OUT="$("$PY" -B "$SCRIPT" --help 2>&1)"

ARGS=(
    --host "$HOST"
    --port "$PORT"
    --summary-json "$SUMMARY_JSON"
)

if [ -n "$EVENTS_JSONL" ]; then
    ARGS+=(--events-jsonl "$EVENTS_JSONL")
fi
if [ -n "$TRADES_JSONL" ]; then
    ARGS+=(--trades-jsonl "$TRADES_JSONL")
fi

case "$HELP_OUT" in
    *--vault-dir*)
        if [ -n "$VAULT_DIR" ]; then
            ARGS+=(--vault-dir "$VAULT_DIR")
        fi
        ;;
esac
case "$HELP_OUT" in
    *--manual-cmd-dir*)
        if [ -n "$MANUAL_CMD_DIR" ]; then
            if [ ! -d "$MANUAL_CMD_DIR" ]; then mkdir -p "$MANUAL_CMD_DIR"; fi
            ARGS+=(--manual-cmd-dir "$MANUAL_CMD_DIR")
        fi
        ;;
esac
case "$HELP_OUT" in
    *--live-matrix-path*)
        if [ -n "$LIVE_MATRIX_PATH" ]; then
            ARGS+=(--live-matrix-path "$LIVE_MATRIX_PATH")
        fi
        ;;
esac

exec "$PY" -u -B "$SCRIPT" "${ARGS[@]}"
