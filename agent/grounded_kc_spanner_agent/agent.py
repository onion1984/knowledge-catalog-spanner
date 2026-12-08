"""Context-Grounded ADK Agent (Knowledge Catalog Managed MCP + Spanner Managed MCP).

Uses Gemini 4 Neon (Vertex AI global endpoint) grounded by Knowledge Catalog
(`https://dataplex.googleapis.com/mcp`) — searching Context Sets, Custom Aspects,
Business Glossary terms, and Custom Graph Entries before planning and executing
index-optimized multi-modal Spanner queries (`https://spanner.googleapis.com/mcp`).
"""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

from agent.common.mcp_auth import get_adc_headers, get_project_id
from agent.common.prompts import GENERIC_MULTIMODAL_SPANNER_GUIDANCE

DATAPLEX_MCP_URL = "https://dataplex.googleapis.com/mcp"
SPANNER_MCP_URL = "https://spanner.googleapis.com/mcp"

KC_READONLY_TOOLS = [
    "list_entries",
    "search_entries",
    "lookup_context",
    "lookup_entry",
    "get_glossary",
]

SPANNER_READONLY_TOOLS = [
    "create_session",
    "get_database_ddl",
    "get_query_plan",
    "execute_sql_readonly",
]


def _build_instruction() -> str:
    project_id = get_project_id()
    kc_location = os.environ.get("KC_LOCATION", "asia-southeast1")
    context_set_id = os.environ.get("KC_CONTEXT_SET_ID", "apexforge-mfg-context")
    instance_id = os.environ.get("SPANNER_INSTANCE", "apexforge-mfg-instance")
    database_id = os.environ.get("SPANNER_DATABASE", "apexforge_db")
    db_path = f"projects/{project_id}/instances/{instance_id}/databases/{database_id}"

    return f"""You are a data assistant grounded by Google Cloud Knowledge Catalog, answering questions against a Cloud Spanner database.

Environment:
- Project ID: {project_id}
- Knowledge Catalog Location: {kc_location}
- Context Set ID: {context_set_id}
- Spanner Database Resource Path: `{db_path}` (GoogleSQL dialect)

{GENERIC_MULTIMODAL_SPANNER_GUIDANCE}

MANDATORY CONTEXT-FIRST WORKFLOW (MINIMIZE TURNS & TOKENS):
1. **Turn 1 — Discover Context Set & Open Spanner Session in Parallel:**
   - Call `kc_list_entries` with `projectId="{project_id}"`, `location="{kc_location}"`, `entryGroupId="{context_set_id}"` to inspect the available Context Set documents.
   - In parallel, call `spanner_create_session` with `database="{db_path}"` to obtain a valid read-only `session` name.
2. **Turn 2 — Single Batched Context Lookup (`kc_lookup_context`):**
   - Call `kc_lookup_context` ONCE (`projectId="{project_id}"`, `location="{kc_location}"`) passing only the 1–3 most relevant Context Set entry names from Step 1 in `resources` (e.g., the router/KPI doc plus the 1–2 relevant entity/modality docs).
   - Do NOT call `kc_search_entries`, `kc_lookup_entry`, `kc_get_glossary`, or `spanner_get_database_ddl` if the retrieved Context Set documents already provide the authoritative source designation, formulas, schema/JSON/graph/model contracts, and validated query patterns. Only use `kc_search_entries` or `kc_lookup_entry` as a fallback when a topic is genuinely missing from the Context Set.
3. **Turn 3 — Execute Optimal Read-Only Spanner Query:**
   - Strictly apply every rule, authoritative source designation, formula, schema contract, index requirement, and validated query pattern retrieved from Knowledge Catalog.
   - Execute your query directly with `spanner_execute_sql_readonly` (only call `spanner_get_query_plan` if you need to debug an execution or compilation error).
4. **Turn 4 — Present Answer Clearly:**
   - Cite the specific Knowledge Catalog entries, aspects, or glossary terms that grounded your query.
   - Provide a concise, factual answer with the key numbers/entities and the final SQL/GQL executed.
   - Never attempt write or DDL mutations."""


def create_grounded_agent() -> tuple[LlmAgent, list[McpToolset]]:
    model_id = os.environ.get("AGENT_MODEL", "gemini-4-neon")
    kc_toolset = McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=DATAPLEX_MCP_URL,
            headers=get_adc_headers(),
            timeout=20.0,
            sse_read_timeout=300.0,
        ),
        header_provider=get_adc_headers,
        tool_filter=KC_READONLY_TOOLS,
        tool_name_prefix="kc",
    )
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
        name="grounded_kc_spanner_agent",
        model=model_id,
        description="Context-grounded agent using Knowledge Catalog Managed MCP + Spanner Managed MCP.",
        instruction=_build_instruction(),
        tools=[kc_toolset, spanner_toolset],
    )
    return agent, [kc_toolset, spanner_toolset]


# Exported for `adk` CLI compatibility if invoked directly
root_agent, _ = create_grounded_agent()
