# Module 5: Grounding the ADK Agent & Measuring "Before vs. After"

**Estimated Time:** 45 minutes *(Post-Curation Comparison)*

## Objectives
Prove measurable gains in **Query Accuracy**, **Agent Efficiency (turns/tokens/retries)**, and **Spanner Execution Efficiency (index usage)** across all 6 multi-modal manufacturing questions.

## Step 1: Side-by-Side Live Comparison in the GKE Web UI
1. Open your public HTTP UI: **`http://<EXTERNAL_IP>`**.
2. Switch the top-right toggle to **Side-by-Side**.
3. Click through **Q1 → Q6** and watch the **Live MCP Tool Traces** run in parallel:
   - **Left Pane (`baseline_spanner_agent`):** Non-deterministic exploratory probing (`spanner_get_database_ddl` + 4–25 trial-and-error SQL calls), staging-table probes, occasional retries, or `TableScan` fallbacks.
   - **Right Pane (`grounded_kc_spanner_agent`):** Deterministic **4-turn, 4-tool-call pipeline** (`kc_list_entries` + `spanner_create_session` → `kc_lookup_context` → `spanner_execute_sql_readonly` → final answer, with **0 retries** and 1–2 optimal queries) with index badges (**Secondary Index**, **Spanner Graph (GQL)**, **Search Index (FTS)**, **Vector Similarity**, **In-DB ML.PREDICT**).

> [!TIP]
> **Key Production Takeaway — Determinism & Predictable Cost:** Try running the same question (e.g., **Q1** or **Q4**) twice. Notice how the un-grounded **Baseline Agent** varies significantly across runs in turn count, tool calls, tokens, and even execution plans (`TableScan` vs. `Secondary Index`), while the **Knowledge-Catalog-Grounded Agent** consistently executes the exact same **4-turn, 0-retry** path—giving production teams predictable p95 latency and bounded LLM token budgets.

## Step 2: Run the Automated Side-by-Side Scorecard Benchmark
```bash
source ./env.sh
.venv/bin/python eval/run_benchmark.py --mode compare
cat eval/results/scorecard_compare.md
```
Inspect the side-by-side table comparing Baseline vs. Grounded accuracy, turns, retries, tokens, and Spanner `PLAN` operators!

---

⬅️ **Previous:** [Module 4: Curating an Agent-Ready Context Set in Knowledge Studio](../04-knowledge-studio-context/README.md) · 🏠 [Workshop Home](../../README.md) · ➡️ **Next:** [Module 6: Production Operations, IAM Governance & Cleanup](../06-production-operations/README.md)
