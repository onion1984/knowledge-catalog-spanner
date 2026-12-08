"""Baseline ADK Agent (Un-Grounded: Spanner Managed MCP Only).

Uses Gemini 4 Neon (Vertex AI global endpoint) with raw schema introspection
against Cloud Spanner — no Knowledge Catalog, no Context Set, no Business Glossary.
"""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

from agent.common.mcp_auth import get_adc_headers, get_project_id
from agent.common.prompts import GENERIC_MULTIMODAL_SPANNER_GUIDANCE

SPANNER_MCP_URL = "https://spanner.googleapis.com/mcp"
SPANNER_READONLY_TOOLS = [
    "create_session",
    "list_instances",
    "list_databases",
    "get_database_ddl",
    "get_query_plan",
    "execute_sql_readonly",
]


def _build_instruction() -> str:
    project_id = get_project_id()
    instance_id = os.environ.get("SPANNER_INSTANCE", "apexforge-mfg-instance")
    database_id = os.environ.get("SPANNER_DATABASE", "apexforge_db")
    db_path = f"projects/{project_id}/instances/{instance_id}/databases/{database_id}"
    return f"""You are a database assistant answering questions against Cloud Spanner.

Target database:
- Database resource path: `{db_path}` (GoogleSQL dialect)

{GENERIC_MULTIMODAL_SPANNER_GUIDANCE}

Instructions:
1. Inspect the database schema using `spanner_get_database_ddl` (passing `database="{db_path}"`) if needed.
2. Call `spanner_create_session` (passing `database="{db_path}"`) once to obtain a valid `session` name.
3. Write read-only SQL/GQL queries and execute them with `spanner_execute_sql_readonly` using that `session` name.
4. Present a concise, factual answer with the key numbers/entities and the final SQL/GQL query you executed.
5. Never attempt write or DDL mutations."""


def create_baseline_agent() -> tuple[LlmAgent, list[McpToolset]]:
    model_id = os.environ.get("AGENT_MODEL", "gemini-4-neon")
    spanner_toolset = McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=SPANNER_MCP_URL,
            headers=get_adc_headers(),
            timeout=20.0,
            sse_read_timeout=300.0,
        ),
        header_provider=get_adc_headers,
        tool_filter=SPANNER_READONLY_TOOLS,
        tool_name_prefix="spanner",
    )
    agent = LlmAgent(
        name="baseline_spanner_agent",
        model=model_id,
        description="Un-grounded baseline agent using only Cloud Spanner Managed MCP.",
        instruction=_build_instruction(),
        tools=[spanner_toolset],
    )
    return agent, [spanner_toolset]


# Exported for `adk` CLI compatibility if invoked directly
root_agent, _ = create_baseline_agent()
