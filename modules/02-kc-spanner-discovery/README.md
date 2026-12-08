# Module 2: Knowledge Catalog 101 — Exploring Auto-Harvested `@spanner` Metadata

**Estimated Time:** 30 minutes *(Session 2 — Post-Sync)*

## Objectives
1. Understand what **auto-harvested system metadata** (`@spanner`) gives you automatically — and where its blind spots are.
2. Map abstract Knowledge Catalog terminology (**Entry Group, Entry Type, Entry, System Aspect**) onto live ApexForge Spanner resources.
3. Complete the **Multi-Modal Context Gap Audit** that directly motivates every custom resource you will author in **Module 3** and **Module 4**.

---

## 1. Mental Model: System-Managed vs. Custom Resources

When you create a Cloud Spanner database, Google Cloud **Knowledge Catalog** automatically harvests its physical structure into a read-only system container called **`@spanner`**. That passive catalog is a great starting point, but it only describes **storage structure** — never **business semantics, query traps, JSON internals, ML models, or index contracts**.

| Concept | Plain-English Analogy | System-Managed (Auto-Harvested in Module 2) | Custom / User-Authored (You Build in Modules 3 & 4) |
| :--- | :--- | :--- | :--- |
| **Entry Group** | Filing cabinet & IAM folder | `@spanner` (Spanner assets), `@dataplex` (Glossary terms) | `apexforge-multimodal-assets` (Custom Entry Group) & `apexforge-mfg-context` (**Context Set**) |
| **Entry Type** | Blueprint / card template | `cloud-spanner-instance`, `cloud-spanner-database`, `cloud-spanner-table`, `cloud-spanner-graph` | `spanner-remote-ml-model` (enforces `multimodal-query-contract`) |
| **Entry** | Individual catalog card | `ProductionBatches`, `ProductionBatches_Staging`, `MaintenanceLogs`, `DefectRootCauseLibrary`, `SupplyChainGraph` | `text-embedding-model` (Custom Entry), Glossary Terms, Context Set documents |
| **Aspect Type** | Reusable typed metadata form | `schema`, `overview`, `graph-schema`, `queries` | `data-stewardship`, `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec` |
| **Aspect** | Filled-out sticky note attached to an Entry | Auto-populated column names, SQL types, primary keys, graph table pairs | Stewardship tags (`STAGING_DO_NOT_USE`), JSON paths, `SEARCH()` / Vector index contracts, GQL edge labels |
| **Entry Link** | Semantic edge connecting two cards | Built-in parent/child hierarchy | `related`, `definition`, `synonym`, `reference` links across `@spanner`, Glossary, Custom Entries, and Context Set |

> [!IMPORTANT]
> **Key Takeaway:** You **cannot** edit or add new Entries inside the system-managed `@spanner` Entry Group (Google Cloud owns it). However, you **can** attach **Custom Aspects** onto existing `@spanner` entries, link them to **Custom Entries** and **Business Glossary Terms**, and bind them to a **Knowledge Studio Context Set**.

---

## 2. Step-by-Step: Verify Sync & Inspect `@spanner` in Cloud Console

### Step 1: Verify Auto-Harvested Entries via CLI
From the repository root, run:
```bash
source ./env.sh
./catalog/00_verify_spanner_sync.sh
```
You should see entries for `apexforge-mfg-instance`, `apexforge_db`, all tables (`ProductionBatches`, `ProductionBatches_Staging`, `QualityInspections`, `MaintenanceLogs`, `DefectRootCauseLibrary`, etc.), and `SupplyChainGraph` (`cloud-spanner-graph`) in region `asia-southeast1`.

### Step 2: Browse `@spanner` in Google Cloud Console
1. Open **Google Cloud Console → Knowledge Catalog → Discover → Search**.
2. In the left **Filters** panel, select **Systems → Spanner**, and type **`apexforge`** in the search bar (not `apexforge_db`!).
   > [!NOTE]
   > **Why search `apexforge` instead of `apexforge_db`?** The Spanner Instance entry's name is `apexforge-mfg-instance`, which does **not** contain the string `apexforge_db`. Searching `apexforge_db` returns only the Database, Tables, Graph, Graph Nodes, and Graph Edges inside that database — searching **`apexforge`** (or `apexforge-mfg-instance`) returns the parent **Instance** entry as well!
3. Click through the harvested hierarchy:
   - **Instance Entry (`Instance`):** `apexforge-mfg-instance` (lives in System Entry Group `@spanner`, region `asia-southeast1`)
   - **Database Entry (`Database`):** `apexforge_db`
   - **Table Entries (`Table`):** Open **`ProductionBatches`**, then click the **Schema** tab and **Details → Aspects** tab.
     - Notice what is already populated automatically: column names (`plant_id`, `line_id`, `units_produced`, `units_first_pass_ok`, `sensor_telemetry`), data types (`STRING`, `INT64`, `JSON`), and primary key metadata.
   - **Trap Table Entry (`Table`):** Open **`ProductionBatches_Staging`**.
     - Look closely: its columns look almost identical to `ProductionBatches`. Nothing in `@spanner` warns an analyst or AI agent that this table contains uncleaned duplicate rows!
   - **Graph Entry (`Graph`, `Graph Node`, `Graph Edge`):** Open **`SupplyChainGraph`** (`Graph`) and inspect its **Aspects** tab.
     - Look at the auto-harvested **`graph-schema`** aspect: it lists the underlying node/edge *table pairs*, and Knowledge Catalog also creates `Graph Node` / `Graph Edge` entries (e.g., `ComponentLots` under `Graph: SupplyChainGraph`), but it does **not** document the exact GQL edge labels (`SUPPLIES`, `USED_IN`, `ASSEMBLED_INTO`), recall traversal direction, or safe hop bounds.

---

## 3. Multi-Modal Context Gap Audit

Use this checklist to record exactly what passive `@spanner` auto-harvesting **did** vs. **did NOT** give our AI agent — and which custom resource closes each gap:

| # | Multi-Modal Capability | Auto-Harvested in `@spanner`? | What's Missing for an AI Agent? | How We Fix It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | **Tables & Columns** (`ProductionBatches`, etc.) | **Yes** | No distinction between authoritative `ProductionBatches` vs. trap `ProductionBatches_Staging`; no `First-Pass Yield (FPY)` formula (`run_type='PRODUCTION' AND batch_status='COMPLETED'`). | **Module 3:** `data-stewardship` Custom Aspect + Business Glossary `First-Pass Yield` / `FPY` + `definition`/`synonym` links. |
| 2 | **IoT Nested `JSON`** (`sensor_telemetry`) | **No** *(type `JSON` only)* | Internal JSON keys (`$.spindle_metrics.vibration_peak_rms_mm_s`), units (`mm/s RMS`), and anomaly thresholds (`> 4.5`) are invisible in DDL and `@spanner`. | **Module 3:** `iot-json-schema` Custom Aspect attached to `@spanner` `ProductionBatches`. |
| 3 | **Full-Text Search Index** (`MaintenanceLogsSearchIdx`) | **No** | `@spanner` does not highlight the Search Index, hidden `TOKENLIST` column (`log_notes_tokens`), or mandate `SEARCH()` instead of full-scan `LIKE '%...'`. | **Module 3:** `multimodal-query-contract` Custom Aspect attached to `@spanner` `MaintenanceLogs`. |
| 4 | **Property Graph GQL** (`SupplyChainGraph`) | **Partial** *(tables only)* | `graph-schema` omits GQL edge labels (`SUPPLIES`, `USED_IN`, `ASSEMBLED_INTO`, `CONSUMED`), recall directionality, hop bounds (`1..4`), and working `GRAPH ... MATCH` patterns. | **Module 3:** `property-graph-spec` Custom Aspect attached to `@spanner` `SupplyChainGraph`. |
| 5 | **Remote ML Model** (`TextEmbeddingModel`) | **No** | Spanner `CREATE MODEL ... REMOTE` objects are **not** auto-harvested into `@spanner` at all — agents cannot discover the model name, `task_type='RETRIEVAL_QUERY'`, or `embeddings.values` output path from `@spanner`. | **Module 3:** Custom Entry Group `apexforge-multimodal-assets` + Custom Entry Type `spanner-remote-ml-model` + Custom Entry `text-embedding-model` linked (`related`) to `DefectRootCauseLibrary`. |
| 6 | **Vector Index & Hybrid Search** (`DefectLibraryVectorIdx`) | **No** | Agents miss the mandatory `WHERE embedding IS NOT NULL` filter, `COSINE_DISTANCE` vs. `APPROX_COSINE_DISTANCE` rules, and combined `ML.PREDICT` syntax. | **Module 3:** `multimodal-query-contract` Custom Aspect on `DefectRootCauseLibrary` + **Module 4** Golden Queries. |
| 7 | **Bounded Agent Context & Multi-Modal Routing** | **No** | Searching raw catalog entries across an enterprise project pulls noisy metadata and wastes LLM tokens/turns. Agents need a compact, progressive-disclosure dossier with verified SQL/GQL examples. | **Module 4:** Knowledge Studio **Context Set** (`apexforge-mfg-context`) with `agents` router, Concept SOP, Table/Graph Context docs, Golden Queries, and `reference`/`related` links. |

See [docs/terminology-guide.md](../../docs/terminology-guide.md) and [docs/spanner-kc-integration.md](../../docs/spanner-kc-integration.md) for deeper reference.

➡️ **Next:** [Module 3: Building the Semantic & Custom Multi-Modal Layer](../03-aspects-glossary-links/README.md)
