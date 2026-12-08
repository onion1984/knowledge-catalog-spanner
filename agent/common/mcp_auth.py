"""Dynamic ADC / GKE Workload Identity OAuth2 header provider for Google Cloud Managed MCP Servers.

Google Cloud Managed MCP endpoints (https://spanner.googleapis.com/mcp and
https://dataplex.googleapis.com/mcp) authenticate via OAuth2 Bearer tokens +
x-goog-user-project. Because ADC / Workload Identity tokens expire after 60 minutes,
this module refreshes credentials transparently on every MCP tool invocation via
ADK's `McpToolset(..., header_provider=...)` callback.
"""

from __future__ import annotations

import os
import threading
from typing import Any

import google.auth
import google.auth.transport.requests

_CRED_LOCK = threading.Lock()
_CACHED_CREDS = None


def get_project_id() -> str:
    return os.environ.get("GCP_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT", "")


def get_adc_headers(_readonly_context: Any = None) -> dict[str, str]:
    """Return fresh OAuth2 headers for Google Cloud Managed MCP Servers."""
    global _CACHED_CREDS
    with _CRED_LOCK:
        if _CACHED_CREDS is None:
            _CACHED_CREDS, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
        if not _CACHED_CREDS.valid or _CACHED_CREDS.expired or not _CACHED_CREDS.token:
            _CACHED_CREDS.refresh(google.auth.transport.requests.Request())
        token = _CACHED_CREDS.token

    project_id = get_project_id()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if project_id:
        headers["x-goog-user-project"] = project_id
    return headers
