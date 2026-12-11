#!/usr/bin/env bash
# One command for "is this change safe": backend tests, frontend typecheck/lint,
# and the E2E suite — instead of remembering to run each by hand and writing the
# results into tasks/todo.md.
#
# E2E reuses your already-running backend on :8000 if it's up (it's a stateless
# API, safe to share). The frontend is always a fresh production build+start on
# its own port instead: a long-lived `next dev` can quietly stop hydrating new
# page loads (confirmed by hand while building this — HMR websocket kept failing
# and the page never attached React event handlers), so "reachable over HTTP"
# isn't proof it's actually interactive. `next build && next start` sidesteps
# both that and Next's one-dev-server-per-project lock. The test deletes the
# case it creates via the API either way, so it never leaves junk behind in
# your real medassist.db.
#
# Usage: ./scripts/check.sh          (runs everything)
#        ./scripts/check.sh --fast   (skips E2E — backend/typecheck/lint only)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

RUN_E2E=1
if [[ "${1:-}" == "--fast" ]]; then
  RUN_E2E=0
fi

echo "== backend: pytest =="
source .venv/bin/activate
(cd backend && python -m pytest)

echo
echo "== frontend: tsc --noEmit =="
(cd frontend && npx tsc --noEmit)

echo
echo "== frontend: eslint =="
(cd frontend && npm run lint)

if [[ "$RUN_E2E" -eq 0 ]]; then
  echo
  echo "== skipping E2E (--fast) =="
  echo
  echo "All fast checks passed."
  exit 0
fi

echo
echo "== E2E: locating backend + frontend =="

BACKEND_URL=""
FRONTEND_URL=""
BACKEND_PID=""
FRONTEND_PID=""
E2E_DIR="$(mktemp -d)"

cleanup() {
  [[ -n "$BACKEND_PID" ]] && kill "$BACKEND_PID" 2>/dev/null || true
  [[ -n "$FRONTEND_PID" ]] && kill "$FRONTEND_PID" 2>/dev/null || true
  rm -rf "$E2E_DIR"
}
trap cleanup EXIT

if curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1; then
  echo "Reusing backend already running on :8000"
  BACKEND_URL="http://127.0.0.1:8000"
else
  echo "No backend on :8000 — starting a throwaway instance"
  export MEDASSIST_DB="$E2E_DIR/e2e.db"
  export MEDASSIST_STORAGE="$E2E_DIR/storage"
  (cd backend && uvicorn app.main:app --port 8000 >"$E2E_DIR/backend.log" 2>&1) &
  BACKEND_PID=$!
  BACKEND_URL="http://127.0.0.1:8000"
fi

FRONTEND_PORT=3100
FRONTEND_URL="http://127.0.0.1:$FRONTEND_PORT"
echo "Building frontend for E2E (production mode, avoids a stuck-hydration dev server)..."
(cd frontend && NEXT_PUBLIC_API_URL="$BACKEND_URL" npm run build >"$E2E_DIR/frontend-build.log" 2>&1) \
  || { echo "Frontend build failed:"; cat "$E2E_DIR/frontend-build.log"; exit 1; }

(cd frontend && npm run start -- --port "$FRONTEND_PORT" >"$E2E_DIR/frontend.log" 2>&1) &
FRONTEND_PID=$!

echo "Waiting for backend ($BACKEND_URL/health) and frontend ($FRONTEND_URL)..."
for i in $(seq 1 60); do
  BACKEND_UP=0
  FRONTEND_UP=0
  curl -sf "$BACKEND_URL/health" >/dev/null 2>&1 && BACKEND_UP=1
  curl -sf "$FRONTEND_URL" >/dev/null 2>&1 && FRONTEND_UP=1
  if [[ "$BACKEND_UP" -eq 1 && "$FRONTEND_UP" -eq 1 ]]; then
    break
  fi
  if [[ "$i" -eq 60 ]]; then
    echo "Backend or frontend never came up. Logs (if we started them):"
    [[ -f "$E2E_DIR/backend.log" ]] && { echo "--- backend.log ---"; cat "$E2E_DIR/backend.log"; }
    [[ -f "$E2E_DIR/frontend.log" ]] && { echo "--- frontend.log ---"; cat "$E2E_DIR/frontend.log"; }
    exit 1
  fi
  sleep 1
done

echo "== frontend: playwright e2e =="
(cd frontend && MEDASSIST_FRONTEND_URL="$FRONTEND_URL" MEDASSIST_BACKEND_URL="$BACKEND_URL" npx playwright test)

echo
echo "All checks passed."
