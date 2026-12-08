#!/usr/bin/env bash
# Verifies that Spanner's periodic automatic metadata sync (~6h) has populated @spanner entries.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"

echo "==> Checking Knowledge Catalog (@spanner) for ${SPANNER_INSTANCE}/${SPANNER_DATABASE} in ${KC_LOCATION}..."
gcloud dataplex entries search "system=CLOUD_SPANNER name:${SPANNER_DATABASE}" \
  --project="${GCP_PROJECT_ID}" \
  --limit=50
