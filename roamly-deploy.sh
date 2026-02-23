#!/usr/bin/env bash
set -euo pipefail

# --- config ---
PROJECT="iron-entropy-458223-j8"
REGION="us-central1"
SERVICE="roamly"
INSTANCE="iron-entropy-458223-j8:us-central1:roamly-db"
IMAGE="us-central1-docker.pkg.dev/$PROJECT/roamly/roamly:latest"
ENV_FILE="run-env.yaml"

log() { printf "\n\033[1;36m%s\033[0m\n" "$*"; }

# --- build container ---
log "Building image: $IMAGE"
gcloud builds submit --tag "$IMAGE" --project "$PROJECT"

# --- make sure static files are collected (job may exist; if not, skip) ---
log "Running collectstatic job (if it exists)"
gcloud run jobs execute roamly-collectstatic \
  --region "$REGION" --project "$PROJECT" --wait || true

# --- run migrations (job exists from earlier) ---
log "Running migrations"
gcloud run jobs execute roamly-migrate \
  --region "$REGION" --project "$PROJECT" --wait || true

# --- update Cloud Run service ---
log "Updating Cloud Run service: $SERVICE"
gcloud run services update "$SERVICE" \
  --region "$REGION" \
  --project "$PROJECT" \
  --image "$IMAGE" \
  --env-vars-file "$ENV_FILE" \
  --set-secrets SECRET_KEY=DJANGO_SECRET_KEY:latest,DB_PASSWORD=DB_PASSWORD:latest \
  --set-cloudsql-instances "$INSTANCE"

# --- show URL + quick health ping (non-fatal) ---
URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --project "$PROJECT" --format='value(status.url)')"
log "Deployed! Service URL: $URL"
curl -fsS --max-time 10 -I "$URL" >/dev/null && echo "✅ Health check: OK" || echo "⚠️  Health check: non-200 (auth/CSRF might be in play)"
