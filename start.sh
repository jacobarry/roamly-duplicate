#!/usr/bin/env sh
set -e

# Collect static assets into STATIC_ROOT for Whitenoise
python manage.py collectstatic --noinput

# Run DB migrations (SQLite will live at /tmp/db.sqlite3 on Cloud Run)
python manage.py migrate --noinput

# Start Gunicorn
exec gunicorn roamly_project.wsgi:application \
  --bind 0.0.0.0:${PORT:-8080} \
  --workers 3