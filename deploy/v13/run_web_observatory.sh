#!/usr/bin/env bash
set -euo pipefail

PY="${VORTEX_PYTHON:-python3}"
SCRIPT="${VORTEX_WEB_SCRIPT:-scripts/vortex_paper_ablation_web.py}"
HOST="${VORTEX_WEB_HOST:-127.0.0.1}"
PORT="${VORTEX_WEB_PORT:-8793}"
SUMMARY_JSON="${VORTEX_SUMMARY_JSON:-data_local/pilot168h_summary.json}"
EVENTS_JSONL="${VORTEX_EVENTS_JSONL:-${VORTEX_OUT_JSONL:-data_local/pilot168h_events.jsonl}}"
TRADES_JSONL="${VORTEX_TRADES_JSONL:-data_local/pilot168h_trades.jsonl}"
VAULT_DIR="${VORTEX_VAULT_DIR:-data_local/vault_168h}"

if [ ! -f "$SCRIPT" ]; then
    echo "[run_web_observatory] ERROR: web observatory script not found: $SCRIPT" >&2
    exit 1
fi
if ! command -v "$PY" >/dev/null 2>&1 && [ ! -x "$PY" ]; then
    echo "[run_web_observatory] ERROR: python executable not found: $PY" >&2
    exit 1
fi

HELP_OUT="$("$PY" -B "$SCRIPT" --help 2>&1)"

ARGS=(
    --host "$HOST"
    --port "$PORT"
    --summary-json "$SUMMARY_JSON"
    --events-jsonl "$EVENTS_JSONL"
    --trades-jsonl "$TRADES_JSONL"
)

case "$HELP_OUT" in
    *--vault-dir*)
        if [ -n "$VAULT_DIR" ]; then
            ARGS+=(--vault-dir "$VAULT_DIR")
        fi
        ;;
esac

exec "$PY" -u -B "$SCRIPT" "${ARGS[@]}"
