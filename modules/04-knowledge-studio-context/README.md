# Module 4: Curating an Agent-Ready Context Set in Knowledge Studio

**Estimated Time:** 45–60 minutes *(Session 2 — Hands-On in Knowledge Studio UI)*

> [!TIP]
> **Fast-Forward Option:** If you want to recreate the Knowledge Studio Context Set, all 6 pages, golden queries, and Entry Links automatically instead of authoring them manually in the UI, run `./scripts/populate_knowledge_catalog.sh --module4-only` (or `./scripts/populate_knowledge_catalog.sh` for both Modules 3 & 4).

---

## 1. What Is a Context Set — and Why Create One After Module 3?

A very common question is: *"We already attached Custom Aspects, registered `TextEmbeddingModel`, and created a Business Glossary in Module 3. Why do we also need a **Context Set** in Knowledge Studio?"*

Think of the difference like a **Library vs. a Mission Dossier**:

- **Module 3 (Catalog Metadata & Governance)** enriches your entire enterprise library. In a real company, Knowledge Catalog holds **thousands** of tables across BigQuery, Spanner, Cloud SQL, and GCS. If an AI agent runs broad searches across the whole catalog on every question, it burns tens of thousands of tokens sifting through irrelevant tables and raw JSON metadata.
- **Module 4 (Knowledge Studio Context Set)** creates a **bounded, progressive-disclosure Mission Dossier** (`Entry Group` of `type="context-set"`) curated specifically for AI agents answering ApexForge manufacturing questions.

### How Each Context Set Building Block Works

| Resource Inside Knowledge Studio | What It Is | Why Our ADK Agent Needs It |
| :--- | :--- | :--- |
| **Context Set** (`apexforge-mfg-context`) | A special regional **Entry Group** (`type="context-set"`) in `asia-southeast1`. | Gives our grounded agent **one bounded entry point** (`kc_list_entries` on `apexforge-mfg-context`) instead of scanning the entire enterprise catalog. |
| **Root Router Document** (`agents`) | A concise table-of-contents page (`document.type = context-set`) that lists every sub-document and which modality/question it covers. | Enables **progressive disclosure**: the agent sees all 6 short page summaries in Turn 1, then calls `kc_lookup_context` ONCE on only the 1–3 relevant pages in Turn 2! |
| **Concept Document** (`yield-kpis-and-recall-sop`) | A business-domain SOP page (`document.type = concept`) holding cross-table rules (FPY formula, staging trap warning, recall SOP, vibration anomaly workflow). | Captures **multi-table business logic** that does not belong to any single table's schema. |
| **Table / Graph Context Documents** (`production-batches`, `supply-chain-graph`, `maintenance-logs`, `defect-root-cause-library`) | Focused asset guides (`document.type = table-context`) describing exact indexes, JSON paths, GQL edges, and `ML.PREDICT` rules for each Spanner modality. | Translates raw Spanner DDL into actionable query instructions so the agent writes the optimal query on **Attempt #1 (0 retries)**. |
| **Golden Queries** (`dataplex-types.global.queries` aspect) | Verified, copy-ready GoogleSQL & GQL query templates attached directly to each Table/Graph Context page. | Eliminates syntax guesswork (e.g., `@{FORCE_INDEX=...}`, `SEARCH(log_notes_tokens, ...)`, `GRAPH SupplyChainGraph MATCH ...`, `ML.PREDICT(MODEL TextEmbeddingModel, ...)`). |
| **`reference` Entry Links** | Directional links (`SOURCE` = Context Set doc → `TARGET` = `@spanner` Table or Graph Entry). | Binds your curated documentation to the live auto-harvested `@spanner` schema so `kc_lookup_context` merges curated rules with live column definitions automatically. |
| **`related` Entry Links** | Symmetric links connecting Context Set documents to one another (e.g., `production-batches` ↔ `supply-chain-graph` ↔ `defect-root-cause-library`). | Lets the agent traverse cross-modal workflows — such as **Q6** (*IoT JSON vibration → Graph Supplier-X lineage → Vector root-cause search*) — in a single context lookup! |

> [!IMPORTANT]
> **Result You Will Measure in Module 5:** With this 6-page Context Set live, our grounded ADK agent solves every question Q1–Q6 in **exactly 4 turns, 0 retries, and 1–2 Spanner queries** (cutting total tokens by >50% and Spanner queries by >85% compared to the un-grounded baseline!).

---

## 2. Step-by-Step Hands-On Lab

All copy-pasteable markdown pages and golden queries live under [`catalog/context_set_templates/`](../../catalog/context_set_templates/).

### Step 1: Create the Context Set (`apexforge-mfg-context`)
1. In Google Cloud Console, navigate to **Knowledge Catalog → Knowledge Studio → Context sets**.
2. Click **+ Create context set**.
3. Enter:
   - **Display name:** `ApexForge Manufacturing Context`
   - **Context set ID:** `apexforge-mfg-context`
   - **Location:** **`asia-southeast1`**
     > **Why `asia-southeast1`?** Regional `reference` Entry Links can only connect entries in the **same region**. Because your Spanner instance and `@spanner` entries live in `asia-southeast1`, your Context Set must also be in `asia-southeast1`.
   - **Description:** `Bounded multi-modal Spanner context set for ApexForge Precision Manufacturing AI agents.`
4. Click **Create**.

---

### Step 2: Author the 6 Progressive-Disclosure Pages & Golden Queries

Open your new **`ApexForge Manufacturing Context`** Context Set. Create each of the 6 pages below by copying the markdown from `catalog/context_set_templates/` into the page editor, attaching the **Reference link** to the matching `@spanner` asset, and adding the **Golden Queries** listed under each page.

#### Page 1 — Root Router (`agents`)
- **Entry ID / Page Slug:** `agents`
- **Document Type:** `context-set` *(Root page)*
- **Display Name:** `ApexForge Manufacturing Context Set`
- **Summary:** `Root router for ApexForge multi-modal Cloud Spanner rules, KPIs, Graph, FTS, Vector, and JSON contracts.`
- **Content:** Paste [`catalog/context_set_templates/00-agents-router.md`](../../catalog/context_set_templates/00-agents-router.md)

#### Page 2 — Concept SOP (`yield-kpis-and-recall-sop`)
- **Entry ID / Page Slug:** `yield-kpis-and-recall-sop`
- **Parent Page:** `agents`
- **Document Type:** `concept`
- **Display Name:** `Manufacturing Yield KPIs & Recall SOP`
- **Summary:** `Authoritative First-Pass Yield (FPY) formula, staging-table exclusion, recall graph directionality, and cross-modal vibration SOP.`
- **Content:** Paste [`catalog/context_set_templates/01-concept-yield-kpis-and-recall-sop.md`](../../catalog/context_set_templates/01-concept-yield-kpis-and-recall-sop.md)

#### Page 3 — Table Context: `ProductionBatches` (`production-batches`)
- **Entry ID / Page Slug:** `production-batches`
- **Parent Page:** `agents`
- **Document Type:** `table-context`
- **Display Name:** `Table Context: ProductionBatches (Interleaved + IoT JSON)`
- **Linked `@spanner` Resource (`reference` link):** `@spanner` → `apexforge_db` → **`ProductionBatches`**
- **Content:** Paste [`catalog/context_set_templates/02-table-context-production-batches.md`](../../catalog/context_set_templates/02-table-context-production-batches.md)
- **Golden Queries (`queries` aspect — add all 3 SQL queries from the bottom of that file):**
  1. *First-Pass Yield (FPY) by Plant Q3 2026* (enforces `run_type='PRODUCTION' AND batch_status='COMPLETED'` on `ProductionBatches`, avoiding `ProductionBatches_Staging`)
  2. *Latest 20 Completed Batches with Inspection Defects* (uses `@{FORCE_INDEX=IdxBatchesByPlantCompleted}` + full 4-key interleaved join to `QualityInspections`)
  3. *High-Vibration Batches (JSON) Consuming Supplier-X Lots* (uses `CAST(JSON_VALUE(sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5`)

#### Page 4 — Graph Context: `SupplyChainGraph` (`supply-chain-graph`)
- **Entry ID / Page Slug:** `supply-chain-graph`
- **Parent Page:** `agents`
- **Document Type:** `table-context`
- **Display Name:** `Graph Context: SupplyChainGraph (BOM & Lot Genealogy GQL)`
- **Linked `@spanner` Resource (`reference` link):** `@spanner` → `apexforge_db` → **`SupplyChainGraph`** *(auto-harvested `cloud-spanner-graph` entry)*
- **Content:** Paste [`catalog/context_set_templates/03-graph-context-supply-chain-graph.md`](../../catalog/context_set_templates/03-graph-context-supply-chain-graph.md)
- **Golden Query (`queries` aspect):**
  1. *Downstream Recall Blast Radius for Lot-409* (`GRAPH SupplyChainGraph MATCH (l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit) RETURN DISTINCT u.unit_serial, u.customer_name, u.shipment_id ORDER BY u.unit_serial`)

#### Page 5 — Table Context: `MaintenanceLogs` (`maintenance-logs`)
- **Entry ID / Page Slug:** `maintenance-logs`
- **Parent Page:** `agents`
- **Document Type:** `table-context`
- **Display Name:** `Table Context: MaintenanceLogs (Full-Text Search Index)`
- **Linked `@spanner` Resource (`reference` link):** `@spanner` → `apexforge_db` → **`MaintenanceLogs`**
- **Content:** Paste [`catalog/context_set_templates/04-table-context-maintenance-logs.md`](../../catalog/context_set_templates/04-table-context-maintenance-logs.md)
- **Golden Query (`queries` aspect):**
  1. *Full-Text Search on CNC Maintenance Logs* (uses `SEARCH(m.log_notes_tokens, ...)` joined to `ProductionLines WHERE line_type = 'CNC_MILLING'` instead of `LIKE`)

#### Page 6 — Table Context: `DefectRootCauseLibrary` (`defect-root-cause-library`)
- **Entry ID / Page Slug:** `defect-root-cause-library`
- **Parent Page:** `agents`
- **Document Type:** `table-context`
- **Display Name:** `Table Context: DefectRootCauseLibrary (Vector + ML.PREDICT)`
- **Linked `@spanner` Resource (`reference` link):** `@spanner` → `apexforge_db` → **`DefectRootCauseLibrary`**
- **Content:** Paste [`catalog/context_set_templates/05-table-context-defect-root-cause-library.md`](../../catalog/context_set_templates/05-table-context-defect-root-cause-library.md)
- **Golden Query (`queries` aspect):**
  1. *Semantic Search via In-DB TextEmbeddingModel* (single-statement `ML.PREDICT(MODEL TextEmbeddingModel, ...)` + `COSINE_DISTANCE` + mandatory `WHERE d.embedding IS NOT NULL`)

---

### Step 3: Wire Cross-Document `related` Links for Multi-Modal Discovery

**Why:** Linking your Context Set documents via **`related`** Entry Links creates a connected subgraph inside Knowledge Studio so both humans and agents see how KPIs, IoT batches, Supply Chain Graph lineage, and Vector root-cause investigations reinforce one another:

- Link **`agents`** ↔ each of the 5 child docs (`yield-kpis-and-recall-sop`, `production-batches`, `supply-chain-graph`, `maintenance-logs`, `defect-root-cause-library`).
- Link **`yield-kpis-and-recall-sop`** ↔ `production-batches` and `supply-chain-graph`.
- Link **`production-batches`** ↔ `supply-chain-graph` and `defect-root-cause-library` *(supports cross-modal Q6!)*.

---

### Step 4: Inspect the Active Context Graph, Verify IAM & Test Live!

1. **Inspect Visually:** In Knowledge Studio, open **`ApexForge Manufacturing Context`** and view the **Context Graph / Relationships** view. Confirm you can visually trace:
   - `agents` → `yield-kpis-and-recall-sop` → `production-batches` → `@spanner ProductionBatches`
   - `agents` → `supply-chain-graph` → `@spanner SupplyChainGraph`
   - `agents` → `defect-root-cause-library` → `@spanner DefectRootCauseLibrary` ↔ `text-embedding-model`
2. **Verify Agent IAM Access:** Open the Context Set's **Permissions / IAM** tab and confirm your Workload Identity service account (`adk-workshop-agent@<GCP_PROJECT_ID>.iam.gserviceaccount.com`) has **`roles/dataplex.contentUser`** (already granted project-wide by `./deploy/02_setup_iam.sh`, or grant directly on the Context Set for least privilege).
3. **Verify via Reset Dry-Run Scanner (Read-Only):**
   ```bash
   ./scripts/reset_knowledge_catalog.sh --dry-run
   ```
   Confirm it detects all **6 Context Set entries** under `apexforge-mfg-context` plus your **`reference`** and **`related`** Entry Links!
4. **Live Smoke Test in the Comparison UI:** Open your hosted Side-by-Side Comparison UI (`http://<EXTERNAL_IP>`), click **Q1** (or **Q3** / **Q4**), and click **Run Comparison**. Watch the **Grounded Agent** panel call `kc_list_entries` → `kc_lookup_context` → execute **1 optimal Spanner query** in **4 turns with 0 retries**!

➡️ **Next:** [Module 5: Grounded Agent & Before/After Benchmark](../05-grounded-agent-benchmark/README.md)
