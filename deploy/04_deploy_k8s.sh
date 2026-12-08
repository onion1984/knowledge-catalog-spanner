#!/usr/bin/env bash
# Renders parameterized K8s manifests via envsubst and deploys the Side-by-Side UI to GKE Autopilot.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

RENDERED_DIR="${REPO_ROOT}/deploy/k8s/rendered"
mkdir -p "${RENDERED_DIR}"

envsubst < "${REPO_ROOT}/deploy/k8s/namespace.yaml" > "${RENDERED_DIR}/namespace.yaml"
envsubst < "${REPO_ROOT}/deploy/k8s/serviceaccount.yaml.tmpl" > "${RENDERED_DIR}/serviceaccount.yaml"
envsubst < "${REPO_ROOT}/deploy/k8s/deployment.yaml.tmpl" > "${RENDERED_DIR}/deployment.yaml"
envsubst < "${REPO_ROOT}/deploy/k8s/service.yaml" > "${RENDERED_DIR}/service.yaml"

echo "==> Applying Kubernetes manifests to cluster ${GKE_CLUSTER_NAME}..."
kubectl apply -f "${RENDERED_DIR}/namespace.yaml"
kubectl apply -f "${RENDERED_DIR}/serviceaccount.yaml"
kubectl apply -f "${RENDERED_DIR}/deployment.yaml"
kubectl apply -f "${RENDERED_DIR}/service.yaml"

echo "==> Waiting for deployment rollout..."
kubectl rollout status deployment/apexforge-demo-ui -n "${K8S_NAMESPACE}" --timeout=300s

echo "==> Waiting for External HTTP LoadBalancer IP..."
for i in $(seq 1 40); do
  EXT_IP="$(kubectl get svc apexforge-demo-ui -n "${K8S_NAMESPACE}" -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || true)"
  if [[ -n "${EXT_IP}" ]]; then
    echo "==> Public HTTP UI is live at: http://${EXT_IP}"
    exit 0
  fi
  sleep 5
done

echo "WARNING: LoadBalancer IP still pending. Check with: kubectl get svc apexforge-demo-ui -n ${K8S_NAMESPACE}"
