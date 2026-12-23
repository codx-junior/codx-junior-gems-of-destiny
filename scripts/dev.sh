#!/usr/bin/env bash
# Local development server. Usage: ./scripts/dev.sh (PORT=8080 by default)
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import fastapi, uvicorn, httpx, pydantic" >/dev/null 2>&1; then
  .venv/bin/pip install -r requirements-dev.txt
fi

# Load local/deployment settings (accounts, provider keys) when present.
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

exec .venv/bin/uvicorn app.main:app \
  --reload \
  --host "${HOST:-127.0.0.1}" \
  --port "${PORT:-8080}"

