#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
source .venv/bin/activate

PORT="${PORT:-8000}"

if lsof -iTCP:"$PORT" -sTCP:LISTEN -P >/dev/null 2>&1; then
  echo "Port $PORT is already in use. Set PORT=<free-port> and re-run, e.g.:"
  echo "  PORT=8001 ./start_backend.sh"
  exit 1
fi

echo "Starting MedAssist backend API on http://localhost:$PORT ..."
echo "Docs:   http://localhost:$PORT/docs"
echo "Health: http://localhost:$PORT/health"
echo "(Needs the model server + frontend too — run ./start_server.sh in another terminal.)"
echo

# --reload forks its own worker subprocess; uvicorn handles Ctrl+C/SIGINT
# cleanly on both itself, so this needs none of start_server.sh's process-group
# cleanup — it's the one foreground process this script ever runs.
cd backend
exec uvicorn app.main:app --reload --port "$PORT"
