#!/usr/bin/env bash
set -Eeuo pipefail

# ====== EDIT THESE IF NEEDED ======
PROJECT="iron-entropy-458223-j8"
REGION="us-central1"
SERVICE="roamly"

# Cloud SQL instance connection name: <PROJECT>:<REGION>:<INSTANCE>
ICN="iron-entropy-458223-j8:us-central1:roamly-db"

# Secret that holds your DB password (key name on the service will be DB_PASSWORD)
DB_SECRET_NAME="DB_PASSWORD"

# DB settings
DB_ENGINE="django.db.backends.postgresql"
DB_NAME="roamly"
DB_USER="roamly"
# ==================================

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
IMAGE="gcr.io/${PROJECT}/${SERVICE}:${TIMESTAMP}"

log() { printf "\n\033[1;36m▶ %s\033[0m\n" "$*"; }
die() { printf "\n\033[0;31m✖ %s\033[0m\n" "$*" ; exit 1; }

trap 'echo ""; echo "Last command failed. Check Cloud Build / Cloud Run logs."; exit 1' ERR

# 1) Build & push image
log "Building container: ${IMAGE}"
gcloud builds submit . --project "${PROJECT}" --tag "${IMAGE}"

# 2) Update service with image + env + Cloud SQL + secret
log "Updating Cloud Run service: ${SERVICE}"
gcloud run services update "${SERVICE}" \
  --project "${PROJECT}" \
  --region "${REGION}" \
  --image "${IMAGE}" \
  --add-cloudsql-instances="${ICN}" \
  --set-env-vars="DB_ENGINE=${DB_ENGINE},DB_NAME=${DB_NAME},DB_USER=${DB_USER},DB_HOST=/cloudsql/${ICN},DEBUG=False" \
  --set-secrets="DB_PASSWORD=${DB_SECRET_NAME}:latest"

# 3) Grab service account used by the service (so the job can access Cloud SQL)
SVC_ACCT="$(gcloud run services describe "${SERVICE}" \
  --project "${PROJECT}" --region "${REGION}" \
  --format='value(spec.template.spec.serviceAccountName)')"

if [[ -z "${SVC_ACCT}" ]]; then
  die "Could not determine service account for ${SERVICE}"
fi
log "Service account: ${SVC_ACCT}"

# 4) Recreate migrations job using the SAME image we just built
log "Recreating migration job (django-migrate)"
gcloud run jobs delete django-migrate \
  --project "${PROJECT}" --region "${REGION}" --quiet || true

gcloud run jobs create django-migrate \
  --project "${PROJECT}" \
  --region "${REGION}" \
  --image "${IMAGE}" \
  --service-account "${SVC_ACCT}" \
  --set-cloudsql-instances "${ICN}" \
  --set-env-vars="DB_ENGINE=${DB_ENGINE},DB_NAME=${DB_NAME},DB_USER=${DB_USER},DB_HOST=/cloudsql/${ICN},DEBUG=False" \
  --set-secrets="DB_PASSWORD=${DB_SECRET_NAME}:latest" \
  --command bash \
  --args -lc,"python manage.py migrate --noinput"

# 5) Run migrations
log "Executing migrations job"
gcloud run jobs execute django-migrate \
  --project "${PROJECT}" --region "${REGION}" --wait

# 6) Sanity check static bundle
APP_URL="$(gcloud run services describe "${SERVICE}" \
  --project "${PROJECT}" --region "${REGION}" \
  --format='value(status.url)')"

if [[ -z "${APP_URL}" ]]; then
  die "Could not resolve service URL for ${SERVICE}"
fi

log "Service URL: ${APP_URL}"
log "Static bundle check (should be HTTP/2 200)"
curl -sSI "${APP_URL}/static/users/public_profile_editor/main.js" | head -n1 || true
curl -sSI "${APP_URL}/static/users/public_profile_editor/main.css" | head -n1 || true

log "Deploy complete ✔"
