#!/usr/bin/env bash
# Provisions Spanner Enterprise (100 PUs), creates apexforge_db,
# grants Vertex AI access to the Spanner service agent, and applies multi-modal DDL.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

echo "==> Ensuring required APIs (Spanner, Vertex AI, Knowledge Catalog) are enabled..."
gcloud services enable \
  spanner.googleapis.com \
  aiplatform.googleapis.com \
  dataplex.googleapis.com \
  --project="${GCP_PROJECT_ID}" --quiet

if gcloud spanner instances describe "${SPANNER_INSTANCE}" \
  --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "==> Spanner instance ${SPANNER_INSTANCE} already exists."
else
  echo "==> Creating Spanner Enterprise instance ${SPANNER_INSTANCE} (100 PUs, regional-${GCP_REGION})..."
  gcloud spanner instances create "${SPANNER_INSTANCE}" \
    --project="${GCP_PROJECT_ID}" \
    --config="regional-${GCP_REGION}" \
    --description="ApexForge Mfg Workshop" \
    --edition="${SPANNER_EDITION}" \
    --processing-units="${SPANNER_PROCESSING_UNITS}" \
    --quiet
fi

if gcloud spanner databases describe "${SPANNER_DATABASE}" \
  --instance="${SPANNER_INSTANCE}" \
  --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "==> Spanner database ${SPANNER_DATABASE} already exists."
else
  echo "==> Creating GoogleSQL database ${SPANNER_DATABASE}..."
  gcloud spanner databases create "${SPANNER_DATABASE}" \
    --instance="${SPANNER_INSTANCE}" \
    --project="${GCP_PROJECT_ID}" \
    --database-dialect=GOOGLE_STANDARD_SQL \
    --quiet
fi

echo "==> Ensuring Spanner service agent exists and granting roles/aiplatform.user (${SPANNER_SERVICE_AGENT})..."
gcloud beta services identity create \
  --service=spanner.googleapis.com \
  --project="${GCP_PROJECT_ID}" >/dev/null 2>&1 || true
gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
  --member="serviceAccount:${SPANNER_SERVICE_AGENT}" \
  --role="roles/aiplatform.user" \
  --condition=None \
  --quiet >/dev/null

echo "==> Applying multi-modal schema (spanner/schema.sql)..."
gcloud spanner databases ddl update "${SPANNER_DATABASE}" \
  --instance="${SPANNER_INSTANCE}" \
  --project="${GCP_PROJECT_ID}" \
  --ddl-file="${REPO_ROOT}/spanner/schema.sql" \
  --quiet

echo "==> Rendering and applying TextEmbeddingModel DDL (${EMBEDDING_MODEL} @ ${EMBEDDING_LOCATION})..."
envsubst < "${REPO_ROOT}/spanner/model.sql.tmpl" > "${REPO_ROOT}/spanner/model.sql"
gcloud spanner databases ddl update "${SPANNER_DATABASE}" \
  --instance="${SPANNER_INSTANCE}" \
  --project="${GCP_PROJECT_ID}" \
  --ddl-file="${REPO_ROOT}/spanner/model.sql" \
  --quiet

echo "==> Spanner provisioning complete! Timestamp (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "    Note: Cloud Spanner syncs metadata to Knowledge Catalog (@spanner) automatically (~6h cadence)."
