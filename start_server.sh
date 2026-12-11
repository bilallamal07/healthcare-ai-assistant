#!/usr/bin/env bash
set -euo pipefail
set -m # each `&` background job gets its own process group, so `kill -- -PID`
       # below can reach a job's children too (npm run dev's own child process)
       # instead of leaving them orphaned holding :3000 after Ctrl+C.

cd "$(dirname "$0")"
source .venv/bin/activate

MODEL="mlx-community/medgemma-27b-it-4bit"   # multimodal (text + image)
PORT="${PORT:-8081}"                          # Docker Desktop holds 8080

if lsof -iTCP:"$PORT" -sTCP:LISTEN -P >/dev/null 2>&1; then
  echo "Port $PORT is already in use. Set PORT=<free-port> and re-run, e.g.:"
  echo "  PORT=8082 ./start_server.sh"
  exit 1
fi

# Loopback-only: the FastAPI backend runs on the host and reaches this at
# 127.0.0.1. Do NOT use --host 0.0.0.0 (that would expose the model to the LAN).
echo "Starting mlx_vlm.server for $MODEL on 127.0.0.1:$PORT ..."
echo "Backend AI base URL: http://127.0.0.1:$PORT/v1"
echo "(Opening this address in a browser shows a status page; the app itself is http://localhost:3000.)"

# Frontend dev server runs alongside the model server so one command + one
# terminal covers both (the backend still needs its own terminal — it restarts
# on every code change via --reload, which doesn't mix well with a long-lived
# background job). Output interleaves with the model server's own logs below.
FRONTEND_LOG="$(mktemp "${TMPDIR:-/tmp/}"medassist-frontend.XXXXXX)" # -t doesn't
  # substitute XXXXXX on macOS's BSD mktemp; an explicit path template does.
echo "Starting frontend dev server (npm run dev) — log: $FRONTEND_LOG"
(cd frontend && npm run dev > "$FRONTEND_LOG" 2>&1) &
FRONTEND_PID=$!

# Print a ready banner once the model answers, since the server below holds the
# terminal and its own log never says what to do next.
(
  for _ in $(seq 1 900); do
    if curl -sf "http://127.0.0.1:$PORT/v1/models" >/dev/null 2>&1; then
      echo
      echo "==> Model server READY on http://127.0.0.1:$PORT"
      echo "    Frontend is starting in the background (log: $FRONTEND_LOG)."
      echo "    Start the backend in another terminal, then open the app:"
      echo "      ./start_backend.sh"
      echo "    App UI:      http://localhost:3000  (falls back to :3001, etc. if taken)"
      echo "    Backend API: http://localhost:8000/docs   (health: /health)"
      echo
      exit 0
    fi
    sleep 1
  done
) &
WAITER=$!

# Print a second banner once the frontend answers, in case it comes up after
# the model (a cold Next.js build can take longer than the model reload).
(
  for _ in $(seq 1 300); do
    if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
      echo
      echo "==> Frontend dev server exited early — check $FRONTEND_LOG"
      echo "    (common cause: 'cd frontend && npm install' was never run)"
      echo
      exit 0
    fi
    if curl -sf "http://127.0.0.1:3000" >/dev/null 2>&1; then
      echo
      echo "==> Frontend READY on http://localhost:3000"
      echo
      exit 0
    fi
    sleep 1
  done
) &
FRONTEND_WAITER=$!

cleanup() {
  # Negative PID = kill the whole process group (npm run dev's child `next
  # dev`/Turbopack process included), not just the direct child bash started.
  kill -- -"$WAITER" -"$FRONTEND_WAITER" -"$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup EXIT

# backend/model_server.py = mlx_vlm.server + a status page at "/" (same app, same args).
python3 backend/model_server.py --model "$MODEL" --host 127.0.0.1 --port "$PORT"
