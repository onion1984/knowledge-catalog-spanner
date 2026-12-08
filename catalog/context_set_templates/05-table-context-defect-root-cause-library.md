# Table Context: `DefectRootCauseLibrary` (Vector & Hybrid Search + In-DB `ML.PREDICT`)

> **Knowledge Studio Entry Type:** Table Context
> **Reference Link (`reference`):** `@spanner` `DefectRootCauseLibrary` entry (`asia-southeast1`)

## Vector, Hybrid & Remote ML Contract
- **Embedding Column:** `embedding ARRAY<FLOAT64>(vector_length=>768)` generated with `text-embedding-005` (`asia-southeast1`).
- **In-Database Remote Model:** `TextEmbeddingModel` — input `(content STRING(MAX), task_type STRING(MAX))`, output `embeddings.values` (`ARRAY<FLOAT64>`). Use `task_type = 'RETRIEVAL_QUERY'` at query time.
- **ANN Vector Index:** `DefectLibraryVectorIdx` (`COSINE` distance, `WHERE embedding IS NOT NULL`).
- **Search Index:** `DefectLibrarySearchIdx` on hidden `narrative_tokens` (`TOKENIZE_FULLTEXT(narrative)`).
- **Important Spanner Vector Rules:**
  1. Always include `WHERE embedding IS NOT NULL`.
  2. For single-statement inline `ML.PREDICT` queries, use `COSINE_DISTANCE(d.embedding, q.qvec)` (exact KNN).
  3. For ANN Vector Index acceleration (`APPROX_COSINE_DISTANCE`), Spanner requires the query vector to be a constant/parameter rather than an inline `ML.PREDICT` expression: generate the query vector first with `ML.PREDICT(MODEL TextEmbeddingModel, ...)`, then pass it into `APPROX_COSINE_DISTANCE(embedding, [...], options => JSON '{"num_leaves_to_search": 5}')` with `@{FORCE_INDEX=DefectLibraryVectorIdx}` and `WHERE embedding IS NOT NULL`.

## Golden Queries (Paste into Knowledge Studio `queries` Aspect — `GOOGLE_SQL`)

### Golden Query 1: Single-Statement Semantic Search via In-Database `ML.PREDICT` + Date Filter
```sql
WITH q AS (
  SELECT embeddings.values AS qvec
  FROM ML.PREDICT(
    MODEL TextEmbeddingModel,
    (SELECT 'micro-fractures during high-RPM titanium milling' AS content, 'RETRIEVAL_QUERY' AS task_type)
  )
)
SELECT
  d.report_id,
  d.plant_id,
  d.recorded_at,
  d.failure_category,
  d.title,
  COSINE_DISTANCE(d.embedding, q.qvec) AS cosine_distance
FROM DefectRootCauseLibrary AS d, q
WHERE d.embedding IS NOT NULL
  AND d.recorded_at >= TIMESTAMP '2025-01-01 00:00:00 UTC'
ORDER BY cosine_distance ASC
LIMIT 5;
```

### Golden Query 2: Two-Step ANN Vector Index Pattern (Using `DefectLibraryVectorIdx`)
```sql
-- Step 1: Retrieve 768-dim vector from TextEmbeddingModel
SELECT embeddings.values
FROM ML.PREDICT(
  MODEL TextEmbeddingModel,
  (SELECT 'spindle bearing vibration anomaly' AS content, 'RETRIEVAL_QUERY' AS task_type)
);

-- Step 2: Query ANN Vector Index with the returned constant array (WHERE embedding IS NOT NULL is mandatory)
-- SELECT report_id, plant_id, title,
--        APPROX_COSINE_DISTANCE(embedding, [<768 floats>], options => JSON '{"num_leaves_to_search": 5}') AS dist
-- FROM DefectRootCauseLibrary@{FORCE_INDEX=DefectLibraryVectorIdx}
-- WHERE embedding IS NOT NULL
-- ORDER BY dist ASC
-- LIMIT 5;
```
