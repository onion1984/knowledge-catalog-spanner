#!/usr/bin/env bash
# Reset ONLY user-authored Knowledge Catalog & Knowledge Studio resources
# (Custom Aspects, Custom Entries/Types/Groups, Business Glossary, Entry Links, Context Set)
# while preserving all auto-harvested @spanner metadata intact.
#
# Usage:
#   ./scripts/reset_knowledge_catalog.sh --dry-run   # preview only
#   ./scripts/reset_knowledge_catalog.sh             # interactive confirmation
#   ./scripts/reset_knowledge_catalog.sh --yes       # non-interactive reset
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${REPO_ROOT}/env.sh"

PY_BIN="${REPO_ROOT}/.venv/bin/python"
if [[ ! -x "${PY_BIN}" ]]; then
  PY_BIN="python3"
fi

exec "${PY_BIN}" "${REPO_ROOT}/scripts/reset_knowledge_catalog.py" "$@"
