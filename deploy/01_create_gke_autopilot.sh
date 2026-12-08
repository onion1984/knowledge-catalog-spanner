#!/usr/bin/env bash
# Creates the public GKE Autopilot cluster in the existing VPC & subnet.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

echo "==> Ensuring required GKE, Artifact Registry, Cloud Build, and IAM APIs are enabled..."
gcloud services enable \
  container.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  compute.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  --project="${GCP_PROJECT_ID}" --quiet

echo "==> Checking secondary IP ranges on subnet ${GKE_SUBNET} (${GCP_REGION})..."
EXISTING_RANGES="$(gcloud compute networks subnets describe "${GKE_SUBNET}" \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --format="value(secondaryIpRanges[].rangeName)")"

if [[ "${EXISTING_RANGES}" != *"${GKE_PODS_RANGE_NAME}"* ]]; then
  echo "==> Adding secondary ranges (${GKE_PODS_RANGE_NAME}=${GKE_PODS_CIDR}, ${GKE_SERVICES_RANGE_NAME}=${GKE_SERVICES_CIDR}) to ${GKE_SUBNET}..."
  gcloud compute networks subnets update "${GKE_SUBNET}" \
    --project="${GCP_PROJECT_ID}" \
    --region="${GCP_REGION}" \
    --add-secondary-ranges="${GKE_PODS_RANGE_NAME}=${GKE_PODS_CIDR},${GKE_SERVICES_RANGE_NAME}=${GKE_SERVICES_CIDR}" \
    --quiet
else
  echo "==> Secondary ranges already configured on ${GKE_SUBNET}."
fi

if gcloud container clusters describe "${GKE_CLUSTER_NAME}" \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" >/dev/null 2>&1; then
  echo "==> GKE Autopilot cluster ${GKE_CLUSTER_NAME} already exists."
else
  echo "==> Creating GKE Autopilot cluster ${GKE_CLUSTER_NAME} (private nodes, public control plane) in ${VPC_NAME}/${GKE_SUBNET}..."
  gcloud container clusters create-auto "${GKE_CLUSTER_NAME}" \
    --project="${GCP_PROJECT_ID}" \
    --region="${GCP_REGION}" \
    --network="${VPC_NAME}" \
    --subnetwork="${GKE_SUBNET}" \
    --cluster-secondary-range-name="${GKE_PODS_RANGE_NAME}" \
    --services-secondary-range-name="${GKE_SERVICES_RANGE_NAME}" \
    --enable-private-nodes \
    --release-channel=regular \
    --quiet
fi

echo "==> Fetching kubeconfig credentials..."
gcloud container clusters get-credentials "${GKE_CLUSTER_NAME}" \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --quiet
