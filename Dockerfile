# ---------------------------
# 1) FRONTEND BUILD (Vite)
# ---------------------------
FROM node:20-alpine AS frontend
WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ---------------------------
# 2) PYTHON RUNTIME (Django)
# ---------------------------
FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=roamly_project.settings \
    DEBUG=False

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Frontend assets
COPY --from=frontend /app/frontend/dist ./frontend/dist
COPY --from=frontend /app/static/users/public_profile_editor ./static/users/public_profile_editor

# ✅ THIS is what fixes admin in prod
RUN python manage.py collectstatic --noinput

EXPOSE 8080

CMD ["gunicorn", "roamly_project.wsgi:application", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "4"]