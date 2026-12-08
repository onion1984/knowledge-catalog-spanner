#!/usr/bin/env bash
# Shared environment loader sourced by all workshop scripts.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -f "${REPO_ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
else
  echo "ERROR: ${REPO_ROOT}/.env not found. Copy .env.example to .env and configure your GCP project." >&2
  exit 1
fi

export GOOGLE_CLOUD_PROJECT="${GCP_PROJECT_ID}"
if [[ -z "${GCP_PROJECT_NUMBER:-}" ]]; then
  GCP_PROJECT_NUMBER="$(gcloud projects describe "${GCP_PROJECT_ID}" --format="value(projectNumber)")"
  export GCP_PROJECT_NUMBER
fi
export GCP_SERVICE_ACCOUNT_EMAIL="${GCP_SERVICE_ACCOUNT_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
export SPANNER_SERVICE_AGENT="service-${GCP_PROJECT_NUMBER}@gcp-sa-spanner.iam.gserviceaccount.com"
export IMAGE_URI="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${ARTIFACT_REGISTRY_REPO}/${IMAGE_NAME}:${IMAGE_TAG}"
