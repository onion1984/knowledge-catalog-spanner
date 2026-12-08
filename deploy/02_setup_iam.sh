#!/usr/bin/env bash
# Creates the dedicated GCP Service Account with least-privilege IAM roles
# and binds it to the Kubernetes ServiceAccount via Workload Identity Federation.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

if gcloud iam service-accounts describe "${GCP_SERVICE_ACCOUNT_EMAIL}" \
  --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  echo "==> Service account ${GCP_SERVICE_ACCOUNT_EMAIL} already exists."
else
  echo "==> Creating GCP Service Account ${GCP_SERVICE_ACCOUNT_EMAIL}..."
  gcloud iam service-accounts create "${GCP_SERVICE_ACCOUNT_NAME}" \
    --project="${GCP_PROJECT_ID}" \
    --display-name="ApexForge ADK Workshop Agent" \
    --description="Least-privilege SA for GKE-hosted ADK agents querying Spanner and Knowledge Catalog" \
    --quiet
  echo "==> Waiting briefly for new service account to propagate..."
  sleep 8
fi

ROLES=(
  "roles/mcp.toolUser"
  "roles/spanner.viewer"
  "roles/spanner.databaseReader"
  "roles/dataplex.catalogViewer"
  "roles/dataplex.contentUser"
  "roles/aiplatform.user"
  "roles/serviceusage.serviceUsageConsumer"
)

K8S_WI_PRINCIPAL="principal://iam.googleapis.com/projects/${GCP_PROJECT_NUMBER}/locations/global/workloadIdentityPools/${GCP_PROJECT_ID}.svc.id.goog/subject/ns/${K8S_NAMESPACE}/sa/${K8S_SERVICE_ACCOUNT}"

for ROLE in "${ROLES[@]}"; do
  echo "==> Granting ${ROLE} to ${GCP_SERVICE_ACCOUNT_EMAIL} and GKE WI principal..."
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member="serviceAccount:${GCP_SERVICE_ACCOUNT_EMAIL}" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member="${K8S_WI_PRINCIPAL}" \
    --role="${ROLE}" \
    --condition=None \
    --quiet >/dev/null
done

echo "==> Binding Kubernetes SA ${K8S_NAMESPACE}/${K8S_SERVICE_ACCOUNT} via Workload Identity..."
gcloud iam service-accounts add-iam-policy-binding "${GCP_SERVICE_ACCOUNT_EMAIL}" \
  --project="${GCP_PROJECT_ID}" \
  --member="serviceAccount:${GCP_PROJECT_ID}.svc.id.goog[${K8S_NAMESPACE}/${K8S_SERVICE_ACCOUNT}]" \
  --role="roles/iam.workloadIdentityUser" \
  --quiet >/dev/null

echo "==> IAM & Workload Identity setup complete."
