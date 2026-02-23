FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    WEB_CONCURRENCY=2 \
    TIMEOUT=120 \
    DJANGO_SETTINGS_MODULE=roamly_project.settings \
    PYTHONPATH=/app

WORKDIR /app

# System deps for WeasyPrint & fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
    libcairo2 \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    fonts-dejavu \
    fonts-liberation \
    shared-mime-info \
 && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN python -m pip install --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# App code
COPY . .

# Pre-build static files; don’t fail if env/creds aren’t present
RUN mkdir -p /app/staticfiles \
 && python -m django collectstatic --noinput || true

EXPOSE 8080
CMD ["bash", "-lc", "gunicorn roamly_project.wsgi:application --bind :${PORT:-8080} --workers ${WEB_CONCURRENCY} --timeout ${TIMEOUT}"]
