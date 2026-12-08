"""Shared, domain-agnostic multi-modal Cloud Spanner guidance injected into both agents.

Kept strictly generic (zero hardcoded table, column, graph, index, or model names)
so both Baseline and Knowledge-Catalog-Grounded agents share identical general
Spanner capability awareness while Knowledge Catalog remains the sole A/B variable.
"""

GENERIC_MULTIMODAL_SPANNER_GUIDANCE = """Multi-Modal Cloud Spanner Query Selection Guidelines (General):
- **Relational & Indexed Queries (GoogleSQL):** Use standard GoogleSQL aggregations, joins, and leading primary-key or secondary-index filters for structured KPIs, metrics, and operational lookups.
- **Property Graph Search (GQL):** When tracing multi-hop relationships, lineage, hierarchies, dependencies, or upstream/downstream impact across connected entities, prefer native Spanner Graph (`GRAPH <graph_name> MATCH ...`) with explicit edge directions and bounded path lengths rather than deeply nested self-joins.
- **Full-Text Search (FTS):** When searching free-text logs, notes, or documents for keywords, phrases, or stemmed terms, prefer Spanner Full-Text Search (`SEARCH()` / `SCORE()` against `TOKENLIST` columns backed by Search Indexes) over unindexed `LIKE '%...%'` full-table scans.
- **Vector Search (Semantic Similarity):** When finding records semantically similar in meaning to a natural-language description, prefer vector similarity search (`COSINE_DISTANCE` or `APPROX_COSINE_DISTANCE` with a Vector Index, filtering out `NULL` embeddings) using an available remote embedding model (`ML.PREDICT`) when one exists in the database.
- **Hybrid & Cross-Modal Search:** When a question combines modalities (for example: keyword + semantic similarity, semantic similarity + structured date/category filters, nested `JSON` extraction via `JSON_VALUE`/`JSON_QUERY` + graph traversal + vector search), compose the appropriate Spanner capabilities cleanly rather than approximating everything with plain relational scans."""
