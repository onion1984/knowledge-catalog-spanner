#!/usr/bin/env bash
# Creates Artifact Registry Docker repo and builds/pushes the UI container via Cloud Build.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

if gcloud artifacts repositories describe "${ARTIFACT_REGISTRY_REPO}" \
  --project="${GCP_PROJECT_ID}" \
  --location="${GCP_REGION}" >/dev/null 2>&1; then
  echo "==> Artifact Registry repo ${ARTIFACT_REGISTRY_REPO} already exists."
else
  echo "==> Creating Artifact Registry repo ${ARTIFACT_REGISTRY_REPO} in ${GCP_REGION}..."
  gcloud artifacts repositories create "${ARTIFACT_REGISTRY_REPO}" \
    --project="${GCP_PROJECT_ID}" \
    --location="${GCP_REGION}" \
    --repository-format=docker \
    --description="ApexForge Knowledge Catalog + Spanner Workshop Images" \
    --quiet
fi

echo "==> Building and pushing ${IMAGE_URI} via Cloud Build..."
gcloud builds submit "${REPO_ROOT}" \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --config="${REPO_ROOT}/deploy/cloudbuild.yaml" \
  --substitutions="_IMAGE_URI=${IMAGE_URI}" \
  --quiet
