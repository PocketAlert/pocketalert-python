#!/usr/bin/env bash
# Starts a Prism mock of spec/openapi.json, runs the contract tests against it, stops Prism.
# PORT overrides the mock port (default 4012). Extra arguments are passed to pytest.
set -euo pipefail

PORT="${PORT:-4012}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PRISM_LOG="$(mktemp -t prism-pocketalert-python.XXXXXX)"
cd "$ROOT"

if command -v curl >/dev/null && curl -s -o /dev/null "http://127.0.0.1:${PORT}/"; then
  echo "Port ${PORT} is already in use; set PORT to a free port." >&2
  exit 1
fi

# Job control gives Prism its own process group, so stopping it also stops the node
# child that npx spawns.
set -m
npx -y @stoplight/prism-cli@5 mock --errors -h 127.0.0.1 -p "$PORT" spec/openapi.json \
  >"$PRISM_LOG" 2>&1 &
PRISM_PID=$!
set +m

stop_prism() {
  kill -TERM -- "-${PRISM_PID}" 2>/dev/null || kill -TERM "$PRISM_PID" 2>/dev/null || true
  wait "$PRISM_PID" 2>/dev/null || true
  rm -f "$PRISM_LOG"
}
trap stop_prism EXIT

echo "Waiting for Prism on port ${PORT}..."
for _ in $(seq 1 120); do
  if grep -q "Prism is listening" "$PRISM_LOG" 2>/dev/null; then
    break
  fi
  if ! kill -0 "$PRISM_PID" 2>/dev/null; then
    echo "Prism exited early:" >&2
    cat "$PRISM_LOG" >&2
    exit 1
  fi
  sleep 1
done
if ! grep -q "Prism is listening" "$PRISM_LOG"; then
  echo "Prism did not start in time:" >&2
  cat "$PRISM_LOG" >&2
  exit 1
fi

if command -v uv >/dev/null; then
  PYTEST=(uv run pytest)
else
  PYTEST=(python -m pytest)
fi

status=0
PRISM_URL="http://127.0.0.1:${PORT}" "${PYTEST[@]}" tests/contract -v "$@" || status=$?
if [ "$status" -ne 0 ]; then
  echo "--- Prism log ---" >&2
  cat "$PRISM_LOG" >&2
fi
exit "$status"
