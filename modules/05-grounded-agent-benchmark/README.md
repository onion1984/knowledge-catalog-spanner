# Module 5: Grounding the ADK Agent & Measuring "Before vs. After"

**Estimated Time:** 45 minutes *(Post-Curation Comparison)*

## Quick Recap: What You Built in Modules 3 & 4

Before benchmarking the grounded agent, here is the one-line rule of thumb summarizing how each Knowledge Catalog building block from Modules 3 and 4 fits together:

| Concept | Exact Job | Plain-English Analogy | ApexForge Example |
| :--- | :--- | :--- | :--- |
| **Custom Aspect** | Add **typed metadata fields** to an **existing** Entry or Column | A typed sticky note stuck onto an existing catalog card | `data-stewardship` (`STAGING_DO_NOT_USE`), `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec` on `@spanner` tables & `SupplyChainGraph` |
| **Custom Entry** | Register a **non-auto-harvested asset** (inside or outside GCP) | Creating a brand-new catalog card from scratch | `text-embedding-model` (`TextEmbeddingModel`, Spanner Remote ML Model) |
| **Entry Link** | Connect **any two Entries** semantically (`definition`, `synonym`, `related`, `reference`) | A labeled thread tying two cards together | `FPY ↔ First-Pass Yield`, `ProductionBatches.units_first_pass_ok → First-Pass Yield`, `text-embedding-model ↔ DefectRootCauseLibrary` |
| **Context Set** | Package a **bounded, IAM-controlled dossier** of docs, golden queries, and links for an **AI agent** | A curated mission binder handed to one specific agent | `apexforge-mfg-context` (6 progressive-disclosure pages + golden SQL/GQL + `reference`/`related` links) |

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
