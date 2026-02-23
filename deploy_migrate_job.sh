#!/usr/bin/env bash
set -euo pipefail

PROJECT="iron-entropy-458223-j8"
REGION="us-central1"
SERVICE="roamly"

DB_INSTANCE="roamly-sql"
DB_NAME="roamly"
DB_USER="roamly"

# Discover values from your current service/instance
DB_CONN="$(gcloud sql instances describe "$DB_INSTANCE" --format='value(connectionName)')"
IMAGE="$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(spec.template.spec.containers[0].image)')"
SA="$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(spec.template.spec.serviceAccountName)')"

# Make sure the service account can talk to Cloud SQL and secrets
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member="serviceAccount:$SA" --role="roles/cloudsql.client" --quiet
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor" --quiet

# Deploy the Cloud Run Job that runs migrations
gcloud run jobs deploy roamly-migrate \
  --region="$REGION" \
  --image="$IMAGE" \
  --service-account="$SA" \
  --set-cloudsql-instances="$DB_CONN" \
  --set-env-vars="DB_ENGINE=django.db.backends.postgresql,DB_NAME=$DB_NAME,DB_USER=$DB_USER,DB_HOST=/cloudsql/$DB_CONN,DB_PORT=5432" \
  --set-secrets="DB_PASSWORD=DB_PASSWORD:latest" \
  --command=python \
  --args="manage.py,migrate,--noinput" \
  --task-timeout=900

# Execute the job (stable first; fall back to beta if needed)
if ! gcloud run jobs execute roamly-migrate --region "$REGION" --wait; then
  gcloud beta run jobs execute roamly-migrate --region "$REGION" --wait
fi
