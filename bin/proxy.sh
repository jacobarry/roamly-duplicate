#!/usr/bin/env bash
set -euo pipefail
INSTANCE="${INSTANCE:-iron-entropy-458223-j8:us-central1:roamly-db}"
PORT="${PORT:-6543}"

if pgrep -f "cloud-sql-proxy .*${INSTANCE}" >/dev/null; then
  echo "✓ Cloud SQL Proxy already running on ${PORT}"
else
  echo "▶ Starting Cloud SQL Proxy on ${PORT}…"
  cloud-sql-proxy "$INSTANCE" --address 127.0.0.1 --port "$PORT" &
  sleep 1
fi
