#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export SEOWIZ_DATA_DIR="${SEOWIZ_DATA_DIR:-$HOME/.seowiz-data}"

ENGINE_BIN="$REPO_ROOT/services/engine/.venv/bin/seowiz"
if [ ! -x "$ENGINE_BIN" ]; then
  echo "Engine venv not found at $ENGINE_BIN. Follow docs/SETUP_NEW_MACHINE.md first." >&2
  exit 1
fi

echo "Using SEOWIZ_DATA_DIR=$SEOWIZ_DATA_DIR"
"$ENGINE_BIN" serve --host 127.0.0.1 --port 8787 &
ENGINE_PID=$!
npm --prefix "$REPO_ROOT/apps/web" run dev &
WEB_PID=$!

trap 'kill "$ENGINE_PID" "$WEB_PID" 2>/dev/null || true' EXIT INT TERM
echo "SEOWiz running: UI http://127.0.0.1:5173 | Engine http://127.0.0.1:8787"
wait
