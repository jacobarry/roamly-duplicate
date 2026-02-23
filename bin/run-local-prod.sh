#!/usr/bin/env bash
set -euo pipefail
cd "$(cd "$(dirname "$0")/.."; pwd)"

# Ensure the proxy is up
./bin/proxy.sh

# Allow hitting http://0.0.0.0:8000 locally
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-127.0.0.1,localhost,0.0.0.0}"

echo "✓ Running against PROD DB via ${DB_HOST:-127.0.0.1}:${DB_PORT:-6543}"
python manage.py runserver 0.0.0.0:8000
