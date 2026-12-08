#!/usr/bin/env bash
# Interactive cleanup script to remove workshop GCP resources and stop billing.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

echo "=================================================================="
echo "WARNING: This will DELETE the following resources in ${GCP_PROJECT_ID}:"
echo "  1. GKE Autopilot cluster & LoadBalancer: ${GKE_CLUSTER_NAME} (${GCP_REGION})"
echo "  2. Spanner Enterprise instance & DB:     ${SPANNER_INSTANCE} (${GCP_REGION})"
echo "  3. Artifact Registry repository:         ${ARTIFACT_REGISTRY_REPO} (${GCP_REGION})"
echo "  4. GCP Service Account:                  ${GCP_SERVICE_ACCOUNT_EMAIL}"
echo "  (Delete Knowledge Studio Context Set & custom KC resources in Cloud Console)"
echo "=================================================================="
read -r -p "Type DELETE to confirm teardown: " CONFIRM
if [[ "${CONFIRM}" != "DELETE" ]]; then
  echo "Aborted."
  exit 0
fi

echo "==> Deleting Kubernetes Service/Deployment first so External LoadBalancer cleans up cleanly..."
kubectl delete namespace "${K8S_NAMESPACE}" --ignore-not-found=true || true

echo "==> Deleting GKE Autopilot cluster ${GKE_CLUSTER_NAME}..."
gcloud container clusters delete "${GKE_CLUSTER_NAME}" \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --quiet || true

echo "==> Deleting Spanner Enterprise instance ${SPANNER_INSTANCE}..."
gcloud spanner instances delete "${SPANNER_INSTANCE}" \
  --project="${GCP_PROJECT_ID}" \
  --quiet || true

echo "==> Deleting Artifact Registry repo ${ARTIFACT_REGISTRY_REPO}..."
gcloud artifacts repositories delete "${ARTIFACT_REGISTRY_REPO}" \
  --project="${GCP_PROJECT_ID}" \
  --location="${GCP_REGION}" \
  --quiet || true

echo "==> Deleting GCP Service Account ${GCP_SERVICE_ACCOUNT_EMAIL}..."
gcloud iam service-accounts delete "${GCP_SERVICE_ACCOUNT_EMAIL}" \
  --project="${GCP_PROJECT_ID}" \
  --quiet || true

echo "==> Cleanup complete."
