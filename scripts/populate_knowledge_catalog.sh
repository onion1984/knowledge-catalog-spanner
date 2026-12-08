#!/usr/bin/env bash
# Fast-forward script to populate all custom Knowledge Catalog & Knowledge Studio
# resources for Modules 3 & 4 (idempotent; requires @spanner sync to be complete).
#
# Usage:
#   ./scripts/populate_knowledge_catalog.sh                  # populate Modules 3 & 4
#   ./scripts/populate_knowledge_catalog.sh --module3-only   # populate Module 3 only
#   ./scripts/populate_knowledge_catalog.sh --module4-only   # populate Module 4 only
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${REPO_ROOT}/env.sh"

PY_BIN="${REPO_ROOT}/.venv/bin/python"
if [[ ! -x "${PY_BIN}" ]]; then
  PY_BIN="python3"
fi

exec "${PY_BIN}" "${REPO_ROOT}/scripts/populate_knowledge_catalog.py" "$@"
