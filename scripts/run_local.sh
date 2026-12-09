#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
DEFAULT_DATA="$ROOT/data"
if ! mkdir -p "$DEFAULT_DATA/storage" 2>/dev/null; then
  DEFAULT_DATA="/tmp/inrealm2-data"
  mkdir -p "$DEFAULT_DATA/storage"
fi
export INREALM_DATA_DIR="${INREALM_DATA_DIR:-$DEFAULT_DATA}"

if [[ -z "${INREALM_OWNER_API_KEY:-}" ]]; then
  if ! command -v openssl >/dev/null 2>&1; then
    echo "Set INREALM_OWNER_API_KEY to a strong secret (32+ characters)." >&2
    exit 1
  fi
  export INREALM_OWNER_API_KEY="$(openssl rand -hex 32)"
  echo "Generated one-time local Owner API key: $INREALM_OWNER_API_KEY"
fi

export INREALM_PUBLIC_BASE_URL="${INREALM_PUBLIC_BASE_URL:-http://127.0.0.1:8000}"

if [[ ! -d "$ROOT/.venv" ]]; then
  python3 -m venv "$ROOT/.venv"
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
  pip install -U pip
  pip install -r "$ROOT/backend/requirements.txt"
else
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
fi

echo "Starting InRealm2 on http://127.0.0.1:8000"
echo "API docs:   http://127.0.0.1:8000/docs"
echo "Owner UI:   http://127.0.0.1:8000/owner/"
echo "Data dir:   $INREALM_DATA_DIR"
exec uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
