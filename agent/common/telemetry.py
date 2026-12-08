"""ADK agent execution runner with turn-grouped paired telemetry & plain-English Spanner PLAN analysis."""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.cloud import spanner
from google.cloud.spanner_v1 import param_types
from google.genai import types

_SPANNER_DB = None

_PARAM_TYPE_MAP = {
    "STRING": param_types.STRING,
    "INT64": param_types.INT64,
    "FLOAT64": param_types.FLOAT64,
    "BOOL": param_types.BOOL,
    "TIMESTAMP": param_types.TIMESTAMP,
    "DATE": param_types.DATE,
    "JSON": param_types.JSON,
}


def _get_spanner_database():
    global _SPANNER_DB
    if _SPANNER_DB is None:
        project_id = os.environ.get("GCP_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")
        instance_id = os.environ.get("SPANNER_INSTANCE", "apexforge-mfg-instance")
        database_id = os.environ.get("SPANNER_DATABASE", "apexforge_db")
        client = spanner.Client(project=project_id)
        _SPANNER_DB = client.instance(instance_id).database(database_id)
    return _SPANNER_DB


def _convert_mcp_params(raw_params: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Convert Spanner MCP parameter payloads into google-cloud-spanner params/param_types."""
    if not raw_params:
        return None, None
    params: dict[str, Any] = {}
    ptypes: dict[str, Any] = {}

    if isinstance(raw_params, list):
        for item in raw_params:
            if not isinstance(item, dict) or "name" not in item:
                continue
            name = str(item["name"])
            val = item.get("value")
            code = ""
            tinfo = item.get("type")
            if isinstance(tinfo, dict):
                code = str(tinfo.get("code", "")).upper()
            elif isinstance(tinfo, str):
                code = tinfo.upper()
            if code in _PARAM_TYPE_MAP:
                ptypes[name] = _PARAM_TYPE_MAP[code]
                if code == "INT64" and val is not None:
                    val = int(val)
                elif code == "FLOAT64" and val is not None:
                    val = float(val)
                elif code == "BOOL" and isinstance(val, str):
                    val = val.lower() == "true"
            params[name] = val
    elif isinstance(raw_params, dict):
        for k, v in raw_params.items():
            params[str(k)] = v
            if isinstance(v, str):
                ptypes[str(k)] = param_types.STRING
            elif isinstance(v, bool):
                ptypes[str(k)] = param_types.BOOL
            elif isinstance(v, int):
                ptypes[str(k)] = param_types.INT64
            elif isinstance(v, float):
                ptypes[str(k)] = param_types.FLOAT64

    return (params or None), (ptypes or None)


def inspect_spanner_plan(sql: str, raw_params: Any = None) -> dict[str, Any]:
    """Run Spanner PLAN mode (zero rows read) and produce both layman summary & clean relational ops."""
    if not sql or not sql.strip():
        return {
            "status": "skipped",
            "efficiency": "neutral",
            "layman_summary": "No Spanner SQL or GQL query was executed.",
            "operators": [],
            "badges": [],
        }
    try:
        db = _get_spanner_database()
        params, ptypes = _convert_mcp_params(raw_params)
        with db.snapshot() as snapshot:
            rs = snapshot.execute_sql(sql, params=params, param_types=ptypes, query_mode="PLAN")
            list(rs)
            plan_nodes = rs.stats.query_plan.plan_nodes if rs.stats and rs.stats.query_plan else []

            relational_ops: list[str] = []
            scans: list[dict[str, str]] = []
            raw_meta_blobs: list[str] = []

            for node in plan_nodes:
                # node.kind == 1 is RELATIONAL (filters out noisy scalar Reference/Constant nodes)
                meta = dict(node.metadata) if node.metadata else {}
                if meta:
                    raw_meta_blobs.append(json.dumps(meta, default=str))
                if int(getattr(node, "kind", 0)) == 1:
                    disp = node.display_name or "Operator"
                    target = meta.get("scan_target") or meta.get("table") or meta.get("index") or ""
                    scan_type = meta.get("scan_type") or ""
                    label = disp
                    if target:
                        label += f" [{target}]"
                    if scan_type:
                        label += f" ({scan_type})"
                    relational_ops.append(label)
                    if "Scan" in disp or scan_type:
                        scans.append({"op": disp, "target": str(target), "scan_type": str(scan_type)})

            plan_text = " ".join(raw_meta_blobs) + " " + " ".join(relational_ops) + " " + sql
            badges: list[str] = []
            explanations: list[str] = []
            efficiency = "optimal"

            uses_vector_idx = bool(re.search(r"VectorIndex|DefectLibraryVectorIdx|APPROX_COSINE_DISTANCE", plan_text, re.I))
            uses_exact_vector = bool(re.search(r"\bCOSINE_DISTANCE\s*\(", sql, re.I)) and not uses_vector_idx
            uses_search_idx = bool(re.search(r"SearchIndex|MaintenanceLogsSearchIdx|QualityIncidentsSearchIdx|DefectLibrarySearchIdx|\bSEARCH\(", plan_text, re.I))
            uses_graph = bool(re.search(r"GRAPH\s+SupplyChainGraph|GraphScan", plan_text, re.I))
            uses_sec_idx = bool(re.search(r"IndexScan|IdxBatchesByPlantCompleted", plan_text, re.I))
            uses_ml = bool(re.search(r"ML\.PREDICT|TextEmbeddingModel", sql, re.I))
            uses_like_scan = bool(re.search(r"LIKE\s+['\"]%", sql, re.I))
            uses_staging_trap = bool(re.search(r"ProductionBatches_Staging", sql, re.I))
            has_table_scan = any("TableScan" in s["scan_type"] for s in scans)

            if uses_vector_idx:
                badges.append("ANN Vector Index")
                explanations.append("Used Spanner's ANN Vector Index (`DefectLibraryVectorIdx`) to jump straight to semantically similar reports.")
            if uses_exact_vector:
                badges.append("Vector Similarity")
                explanations.append("Computed exact vector `COSINE_DISTANCE` over filtered 768-dim embeddings in Spanner.")
            if uses_search_idx:
                badges.append("Search Index (FTS)")
                explanations.append("Used Spanner's tokenized Full-Text Search Index (`SEARCH()`) instead of scanning raw text strings.")
            if uses_graph:
                badges.append("Spanner Graph (GQL)")
                explanations.append("Traversed supply-chain relationships natively via `SupplyChainGraph` (GQL).")
            if uses_sec_idx:
                badges.append("Secondary Index")
                explanations.append("Used a Secondary Index (`IndexScan`) to jump directly to matching rows by key order.")
            if uses_ml:
                badges.append("In-DB ML.PREDICT")
                explanations.append("Generated query embeddings natively inside Spanner via Vertex AI `TextEmbeddingModel`.")

            if uses_staging_trap:
                badges.append("TRAP: Staging Table")
                efficiency = "warning"
                explanations.append("Warning: Query hit the uncleaned `ProductionBatches_Staging` trap table instead of authoritative `ProductionBatches`.")
            if uses_like_scan:
                badges.append("WARN: Full-Scan LIKE")
                efficiency = "warning"
                explanations.append("Slow path: Leading-wildcard `LIKE '%...'` forces Spanner to scan text rows without a Search Index.")

            if not explanations:
                if has_table_scan:
                    badges.append("TableScan")
                    efficiency = "moderate"
                    targets = sorted({s["target"] for s in scans if s["target"]})
                    t_str = ", ".join(f"`{t}`" for t in targets[:3]) if targets else "the target table"
                    explanations.append(
                        f"Scanned {t_str} directly via primary-key TableScan (acceptable for full-period aggregations, slower than an index for targeted lookups)."
                    )
                else:
                    badges.append("Compiled OK")
                    explanations.append("Query compiled cleanly in Spanner PLAN mode without reading any rows.")

            return {
                "status": "ok",
                "efficiency": efficiency,
                "layman_summary": " ".join(explanations),
                "operators": relational_ops[:20],
                "badges": badges,
            }
    except Exception as exc:
        return {
            "status": "error",
            "efficiency": "warning",
            "layman_summary": f"Spanner could not generate an execution plan for the last query ({str(exc)[:180]}).",
            "error": str(exc)[:300],
            "operators": [],
            "badges": ["PLAN Error"],
        }


@dataclass
class RunMetrics:
    agent_name: str
    prompt: str
    turns: int = 0
    tool_calls: int = 0
    kc_tool_calls: int = 0
    spanner_tool_calls: int = 0
    retries: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    sql_queries: list[str] = field(default_factory=list)
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    final_answer: str = ""
    spanner_plan: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_name": self.agent_name,
            "prompt": self.prompt,
            "turns": self.turns,
            "tool_calls": self.tool_calls,
            "kc_tool_calls": self.kc_tool_calls,
            "spanner_tool_calls": self.spanner_tool_calls,
            "retries": self.retries,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "latency_ms": self.latency_ms,
            "sql_queries": self.sql_queries,
            "tool_trace": self.tool_trace,
            "final_answer": self.final_answer,
            "spanner_plan": self.spanner_plan,
            "error": self.error,
        }


def _extract_sql_from_args(args: Any) -> str | None:
    if not isinstance(args, dict):
        return None
    for key in ("sql", "query", "statement"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _extract_tables(sql: str) -> list[str]:
    matches = re.findall(r"\b(?:FROM|JOIN)\s+`?([A-Za-z_][A-Za-z0-9_]*)`?", sql, re.I)
    seen: list[str] = []
    for m in matches:
        if m.upper() not in ("UNNEST", "ML", "SELECT") and m not in seen:
            seen.append(m)
    return seen[:4]


def explain_tool_call(tool_name: str, args: dict[str, Any], sql: str | None) -> tuple[str, str]:
    """Return (category_tag, plain_english_purpose) explaining why the agent ran this tool/SQL."""
    if tool_name == "kc_search_entries":
        q = str(args.get("query", ""))
        if "context-set" in q.lower():
            return ("Context Discovery", "Searching Knowledge Studio Context Set for authoritative KPI formulas, SOPs, and verified queries.")
        return ("Catalog Search", f"Searching Knowledge Catalog entries (`{q[:70]}`) to locate relevant tables, graphs, and glossary terms.")
    if tool_name == "kc_lookup_context":
        return ("Context Grounding", "Loading bounded business rules, column semantics, JSON contracts, and golden queries from Knowledge Catalog.")
    if tool_name in ("kc_lookup_entry", "kc_lookup_entry_links", "kc_list_entries", "kc_get_glossary"):
        return ("Metadata Lookup", "Inspecting catalog entry metadata, attached custom aspects, glossary definitions, or semantic links.")
    if tool_name == "spanner_get_database_ddl":
        return ("Schema Discovery", "Fetching raw Spanner database DDL to inspect table, index, graph, and model definitions.")
    if tool_name == "spanner_create_session":
        return ("Session Setup", "Opening a read-only Spanner query session.")
    if tool_name in ("spanner_list_instances", "spanner_list_databases"):
        return ("Resource Discovery", "Listing available Spanner instances or databases in the project.")
    if tool_name == "spanner_get_query_plan":
        return ("Plan Validation", "Dry-running the query in Spanner PLAN mode (0 rows read) to verify compilation and index usage.")

    if sql:
        tables = _extract_tables(sql)
        tbl_str = ", ".join(f"`{t}`" for t in tables) if tables else "Spanner"

        if re.search(r"INFORMATION_SCHEMA", sql, re.I):
            return ("Schema Probe", "Querying Spanner `INFORMATION_SCHEMA` to discover columns, indexes, or property graphs.")
        if re.search(r"ProductionBatches_Staging", sql, re.I):
            return ("Staging Trap Query", "Querying `ProductionBatches_Staging` (⚠ uncleaned staging trap table with inflated/duplicate counts).")
        if re.search(r"\bGRAPH\s+SupplyChainGraph\b", sql, re.I):
            target = "Lot-409" if "Lot-409" in sql else ("Supplier-X" if "Supplier-X" in sql else "supply chain")
            return ("Graph Traversal (GQL)", f"Traversing `SupplyChainGraph` via native GQL to trace {target} bill-of-materials & lot genealogy.")
        if re.search(r"ML\.PREDICT|TextEmbeddingModel", sql, re.I):
            if re.search(r"COSINE_DISTANCE|APPROX_COSINE_DISTANCE", sql, re.I):
                return ("Vector Semantic Search", f"Embedding the search phrase via in-DB `TextEmbeddingModel` (`ML.PREDICT`) and ranking closest matches in {tbl_str}.")
            return ("In-DB Embedding", "Calling in-database `TextEmbeddingModel` (`ML.PREDICT`) to generate a 768-dim query embedding vector.")
        if re.search(r"APPROX_COSINE_DISTANCE|COSINE_DISTANCE", sql, re.I):
            return ("Vector Similarity Search", f"Computing vector cosine similarity over {tbl_str} embeddings.")
        if re.search(r"\bSEARCH\s*\(", sql, re.I):
            return ("Full-Text Search", f"Running tokenized Full-Text Search (`SEARCH()`) using a Spanner Search Index on {tbl_str}.")
        if re.search(r"\bLIKE\s+['\"]%", sql, re.I):
            return ("Full-Scan Keyword Search", f"Searching text in {tbl_str} with wildcard `LIKE '%...'` (slower full-scan fallback without Search Index).")
        if re.search(r"SELECT\s+DISTINCT\b", sql, re.I) or re.search(r"\bLIMIT\s+[1-5]\b", sql, re.I) and not re.search(r"ORDER BY.*(distance|score|vib)", sql, re.I):
            if re.search(r"sensor_telemetry", sql, re.I) and not re.search(r"JSON_VALUE", sql, re.I):
                return ("Exploratory JSON Probe", f"Sampling raw `sensor_telemetry` JSON rows from {tbl_str} to inspect hidden nested key names.")
            return ("Exploratory Data Probe", f"Sampling distinct values or example rows from {tbl_str} to verify filter values and data shape.")
        if re.search(r"JSON_VALUE|JSON_QUERY", sql, re.I):
            return ("IoT JSON Query", f"Extracting nested machine telemetry fields from `sensor_telemetry` JSON on {tbl_str}.")
        if re.search(r"units_first_pass_ok|SAFE_DIVIDE", sql, re.I):
            return ("KPI Aggregation", f"Calculating First-Pass Yield (FPY) / production KPIs from {tbl_str}.")
        if re.search(r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(", sql, re.I):
            return ("Aggregate Query", f"Running summary aggregation/check query over {tbl_str}.")
        return ("Data Query", f"Querying {tbl_str} to retrieve matching operational records.")

    return ("Tool Call", f"Invoking `{tool_name}`.")


def summarize_turn(turn_kind: str, call_purposes: list[tuple[str, str]]) -> str:
    """Produce a concise plain-English summary of what an entire LLM turn accomplished."""
    if turn_kind == "final_answer":
        return "Synthesizing all gathered tool outputs into the final answer."
    if not call_purposes:
        return "Reasoning step."
    cats = list(dict.fromkeys(cat for cat, _ in call_purposes))
    if len(call_purposes) == 1:
        cat, purpose = call_purposes[0]
        return f"{cat}: {purpose}"
    joined_cats = " + ".join(cats[:3])
    return f"{joined_cats} ({len(call_purposes)} parallel calls): " + " | ".join(p for _, p in call_purposes[:2]) + (
        f" (+{len(call_purposes) - 2} more)" if len(call_purposes) > 2 else ""
    )


def _truncate(val: Any, limit: int = 900) -> str:
    if isinstance(val, dict) and "content" in val and isinstance(val["content"], list):
        texts = [c.get("text", "") for c in val["content"] if isinstance(c, dict) and c.get("text")]
        if texts:
            text = "\n".join(texts)
            return text if len(text) <= limit else text[:limit] + "\n...[truncated]"
    text = val if isinstance(val, str) else json.dumps(val, indent=2, default=str)
    return text if len(text) <= limit else text[:limit] + "\n...[truncated]"


async def stream_agent_run(
    agent_name: str,
    agent_builder: Callable[[], tuple[Any, list[Any]]],
    prompt: str,
) -> AsyncIterator[dict[str, Any]]:
    """Run an ADK agent and yield turn-grouped, call_id-paired telemetry events."""
    metrics = RunMetrics(agent_name=agent_name, prompt=prompt)
    t0 = time.perf_counter()
    agent, toolsets = agent_builder()
    session_service = InMemorySessionService()
    session_id = f"sess-{uuid.uuid4().hex[:10]}"
    user_id = "workshop-user"
    app_name = f"apexforge-{agent_name}"

    await session_service.create_session(app_name=app_name, user_id=user_id, session_id=session_id)
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)

    pending_by_id: dict[str, dict[str, Any]] = {}
    pending_by_name: dict[str, deque[str]] = {}
    last_sql_with_params: tuple[str, Any] | None = None

    yield {"type": "start", "agent": agent_name, "prompt": prompt}

    try:
        user_msg = types.Content(role="user", parts=[types.Part(text=prompt)])
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=user_msg,
        ):
            turn_in_tokens = 0
            turn_out_tokens = 0
            usage = getattr(event, "usage_metadata", None)
            if usage:
                turn_in_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
                turn_out_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
                metrics.input_tokens += turn_in_tokens
                metrics.output_tokens += turn_out_tokens

            content = getattr(event, "content", None)
            if not content or not getattr(content, "parts", None):
                continue

            role = getattr(content, "role", "")
            fcs = [p.function_call for p in content.parts if getattr(p, "function_call", None)]
            frs = [p.function_response for p in content.parts if getattr(p, "function_response", None)]
            texts = [p.text for p in content.parts if getattr(p, "text", None)]

            if role == "model" and (fcs or texts):
                metrics.turns += 1
                current_turn = metrics.turns
                turn_kind = "tool_calls" if fcs else "final_answer"

                prepared_calls: list[dict[str, Any]] = []
                call_purposes: list[tuple[str, str]] = []
                for fc in fcs:
                    metrics.tool_calls += 1
                    fname = fc.name or "unknown_tool"
                    fargs = dict(fc.args) if getattr(fc, "args", None) else {}
                    call_id = getattr(fc, "id", None) or f"call-{metrics.tool_calls}-{uuid.uuid4().hex[:6]}"
                    service = "Knowledge Catalog" if fname.startswith("kc_") else "Spanner"
                    sql = None

                    if fname.startswith("kc_"):
                        metrics.kc_tool_calls += 1
                    elif fname.startswith("spanner_"):
                        metrics.spanner_tool_calls += 1
                        sql = _extract_sql_from_args(fargs)
                        if sql:
                            metrics.sql_queries.append(sql)
                            last_sql_with_params = (sql, fargs.get("parameters"))

                    category, purpose = explain_tool_call(fname, fargs, sql)
                    call_purposes.append((category, purpose))
                    prepared_calls.append({
                        "kind": "tool_call",
                        "turn": current_turn,
                        "call_index": metrics.tool_calls,
                        "call_id": call_id,
                        "service": service,
                        "tool": fname,
                        "category": category,
                        "purpose": purpose,
                        "args": fargs,
                        "sql": sql,
                    })

                turn_explanation = summarize_turn(turn_kind, call_purposes)
                yield {
                    "type": "turn_start",
                    "agent": agent_name,
                    "turn": current_turn,
                    "turn_kind": turn_kind,
                    "turn_tool_count": len(fcs),
                    "turn_tokens": turn_in_tokens + turn_out_tokens,
                    "turn_explanation": turn_explanation,
                }

                for step in prepared_calls:
                    pending_by_id[step["call_id"]] = {
                        "started_at": time.perf_counter(),
                        "turn": current_turn,
                        "call_index": step["call_index"],
                    }
                    pending_by_name.setdefault(step["tool"], deque()).append(step["call_id"])
                    metrics.tool_trace.append(step)
                    yield {"type": "tool_call", "agent": agent_name, **step}

                if texts:
                    metrics.final_answer = "\n".join(texts)

                yield {
                    "type": "metrics_update",
                    "agent": agent_name,
                    "turns": metrics.turns,
                    "tool_calls": metrics.tool_calls,
                    "retries": metrics.retries,
                    "total_tokens": metrics.input_tokens + metrics.output_tokens,
                }

            for fr in frs:
                fname = fr.name or "unknown_tool"
                call_id = getattr(fr, "id", None)
                if not call_id or call_id not in pending_by_id:
                    q = pending_by_name.get(fname)
                    call_id = q.popleft() if q else f"unmatched-{fname}"
                elif fname in pending_by_name and call_id in pending_by_name[fname]:
                    pending_by_name[fname].remove(call_id)

                meta = pending_by_id.pop(call_id, {})
                duration_ms = int((time.perf_counter() - meta.get("started_at", time.perf_counter())) * 1000)

                raw_resp = getattr(fr, "response", "")
                resp_preview = _truncate(raw_resp)
                is_err = bool(
                    (isinstance(raw_resp, dict) and raw_resp.get("isError"))
                    or re.search(r"\b(error|exception|invalid|failed|not found|syntax error)\b", resp_preview[:300], re.I)
                )
                if is_err and fname.startswith("spanner_"):
                    metrics.retries += 1

                step = {
                    "kind": "tool_result",
                    "turn": meta.get("turn", metrics.turns),
                    "call_index": meta.get("call_index"),
                    "call_id": call_id,
                    "tool": fname,
                    "preview": resp_preview,
                    "is_error": is_err,
                    "duration_ms": duration_ms,
                }
                metrics.tool_trace.append(step)
                yield {"type": "tool_result", "agent": agent_name, **step}
                yield {
                    "type": "metrics_update",
                    "agent": agent_name,
                    "turns": metrics.turns,
                    "tool_calls": metrics.tool_calls,
                    "retries": metrics.retries,
                    "total_tokens": metrics.input_tokens + metrics.output_tokens,
                }

        if last_sql_with_params:
            sql_text, raw_params = last_sql_with_params
            metrics.spanner_plan = await asyncio.to_thread(inspect_spanner_plan, sql_text, raw_params)
    except Exception as exc:
        metrics.error = str(exc)
        yield {"type": "error", "agent": agent_name, "error": str(exc)}
    finally:
        metrics.latency_ms = int((time.perf_counter() - t0) * 1000)
        for ts in toolsets:
            try:
                await ts.close()
            except Exception:
                pass

    yield {"type": "complete", "agent": agent_name, "metrics": metrics.to_dict()}
