# Module 4: Curating an Agent-Ready Context Set in Knowledge Studio

**Estimated Time:** 30–45 minutes *(Knowledge Studio Console + API/CLI)*

> [!TIP]
> **Fast-Forward Option:** Run `./scripts/populate_knowledge_catalog.sh --module4-only` (or `./scripts/populate_knowledge_catalog.sh` for both Modules 3 & 4) to create and populate the entire Knowledge Studio Context Set, all 6 pages, golden queries, and Entry Links automatically.

---

## 1. What Is a Context Set — and Why Create One After Module 3?

A common question is: *"We already attached Custom Aspects, registered `TextEmbeddingModel`, and created a Business Glossary in Module 3. Why do we also need a **Context Set** in Knowledge Studio?"*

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

All Markdown source documents and golden queries live under [`catalog/context_set_templates/`](../../catalog/context_set_templates/).

### Step 1: Create the Context Set Container in Google Cloud Console

You can create the Context Set container from either **Knowledge Studio** or **Metadata types**:

- **Option A — Knowledge Studio (Recommended):**
  1. In Google Cloud Console, go to **Knowledge Catalog → Studio** *(top item in the left navigation pane)*.
  2. In the Knowledge Studio navigation pane, select **`Context sets`**.
  3. Click **`Create context set`**.
- **Option B — Metadata types:**
  1. Go to **Knowledge Catalog → Manage metadata → Metadata types**.
  2. Click **`Entry groups > Context set`**, then click **`Create`**.

In the **Create context set** pane, fill in:
- **Display name:** `ApexForge Manufacturing Context`
- **Context set ID:** `apexforge-mfg-context` *(cannot be changed after creation)*
- **Region:** **`asia-southeast1`**
  > **Why `asia-southeast1`?** Regional `reference` Entry Links can only connect entries in the **same region**. Because your Spanner database and `@spanner` entries live in `asia-southeast1`, your Context Set must also be in `asia-southeast1`.
- **Description:** `Bounded multi-modal Spanner context set for ApexForge Precision Manufacturing AI agents.`

Click **`Create`**.

---

### Step 2: Populate the 6 Spanner Context Set Pages, Golden Queries & Entry Links

> [!NOTE]
> **Why API / CLI for Cloud Spanner Context Set Pages?**
> Knowledge Studio's built-in automated enrichment tasks in the Console currently target **BigQuery and Lakehouse** tables. For **Cloud Spanner**, official Knowledge Catalog documentation recommends populating Context Set Document entries (`agents`, `concept`, `table-context`, `queries` aspect, and `reference`/`related` Entry Links) via **programmatic APIs / CLI** or **Data Agent Kit**.

First, review the 6 curated source templates in [`catalog/context_set_templates/`](../../catalog/context_set_templates/) to see exactly what gets published into `apexforge-mfg-context`:

| # | Entry ID | `document.type` | Source Template | Linked `@spanner` Asset (`reference` link) | Golden Queries (`queries` aspect) |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `agents` | `context-set` | [`00-agents-router.md`](../../catalog/context_set_templates/00-agents-router.md) | *(Root router)* | — |
| 2 | `yield-kpis-and-recall-sop` | `concept` | [`01-concept-yield-kpis-and-recall-sop.md`](../../catalog/context_set_templates/01-concept-yield-kpis-and-recall-sop.md) | *(Cross-table SOP)* | — |
| 3 | `production-batches` | `table-context` | [`02-table-context-production-batches.md`](../../catalog/context_set_templates/02-table-context-production-batches.md) | `@spanner` `ProductionBatches` | 3 SQL queries (FPY Q3 2026, `FORCE_INDEX` latest 20 batches, IoT JSON vibration > 4.5 + Supplier-X) |
| 4 | `supply-chain-graph` | `table-context` | [`03-graph-context-supply-chain-graph.md`](../../catalog/context_set_templates/03-graph-context-supply-chain-graph.md) | `@spanner` `SupplyChainGraph` | 1 GQL query (downstream recall blast radius for `Lot-409`) |
| 5 | `maintenance-logs` | `table-context` | [`04-table-context-maintenance-logs.md`](../../catalog/context_set_templates/04-table-context-maintenance-logs.md) | `@spanner` `MaintenanceLogs` | 1 FTS query (`SEARCH(m.log_notes_tokens, ...)` on CNC milling lines) |
| 6 | `defect-root-cause-library` | `table-context` | [`05-table-context-defect-root-cause-library.md`](../../catalog/context_set_templates/05-table-context-defect-root-cause-library.md) | `@spanner` `DefectRootCauseLibrary` | 1 Vector + In-DB ML query (`ML.PREDICT(MODEL TextEmbeddingModel, ...)` + `COSINE_DISTANCE` + `WHERE embedding IS NOT NULL`) |

### How the 9 Cross-Document `related` Entry Links (and 4 `reference` Links) Are Wired

In Knowledge Catalog, a Context Set is not just a flat folder of Markdown files—it is a **connected subgraph** inside the `apexforge-mfg-context` Entry Group. [`scripts/populate_knowledge_catalog.py`](../../scripts/populate_knowledge_catalog.py) wires two distinct built-in system **Entry Link Types** inside `projects/<PROJECT_ID>/locations/asia-southeast1/entryGroups/apexforge-mfg-context/entryLinks/<link_id>`:

1. **4 Directional `reference` Entry Links** (`projects/dataplex-types/locations/global/entryLinkTypes/reference`):
   - Connect each Table/Graph Context page (`type: "SOURCE"`) to its live auto-harvested `@spanner` asset (`type: "TARGET"`): `production-batches → @spanner/ProductionBatches`, `supply-chain-graph → @spanner/SupplyChainGraph`, `maintenance-logs → @spanner/MaintenanceLogs`, `defect-root-cause-library → @spanner/DefectRootCauseLibrary`.
   - This binds curated query rules and golden SQL/GQL directly to live Spanner column schemas.
2. **9 Symmetric `related` Entry Links** (`projects/dataplex-types/locations/global/entryLinkTypes/related`):
   - Connect Context Set documents to **each other** (both endpoints use `type: "UNSPECIFIED"` because `related` is symmetric):
     - **Hub-and-spoke router links (5):** `agents` ↔ `yield-kpis-and-recall-sop`, `production-batches`, `supply-chain-graph`, `maintenance-logs`, `defect-root-cause-library`.
     - **SOP-to-asset links (2):** `yield-kpis-and-recall-sop` ↔ `production-batches` (FPY formula & staging exclusion) and `supply-chain-graph` (recall directionality).
     - **Cross-modal workflow links (2):** `production-batches` ↔ `supply-chain-graph` and `production-batches` ↔ `defect-root-cause-library` — enabling cross-modal **Q6** (*IoT JSON vibration on `ProductionBatches` → Supplier-X lot lineage in `SupplyChainGraph` → semantic root-cause match in `DefectRootCauseLibrary`*).

```mermaid
flowchart LR
    Agents["agents (Router)"]
    SOP["yield-kpis-and-recall-sop"]
    Batches["production-batches"]
    Graph["supply-chain-graph"]
    FTS["maintenance-logs"]
    Vec["defect-root-cause-library"]

    Agents <-->|related| SOP
    Agents <-->|related| Batches
    Agents <-->|related| Graph
    Agents <-->|related| FTS
    Agents <-->|related| Vec
    SOP <-->|related| Batches
    SOP <-->|related| Graph
    Batches <-->|"related (Q6)"| Graph
    Batches <-->|"related (Q6)"| Vec

    Batches -.->|reference| SpB["@spanner ProductionBatches"]
    Graph -.->|reference| SpG["@spanner SupplyChainGraph"]
    FTS -.->|reference| SpM["@spanner MaintenanceLogs"]
    Vec -.->|reference| SpD["@spanner DefectRootCauseLibrary"]
```

**Under the hood (exact API / Managed MCP call):** Each link is created via Knowledge Catalog Managed MCP `upsert_entry_link` (backed by Dataplex API `projects.locations.entryGroups.entryLinks.create`) inside the `apexforge-mfg-context` Entry Group:

```json
{
  "name": "projects/<PROJECT_ID>/locations/asia-southeast1/entryGroups/apexforge-mfg-context/entryLinks/rel-batches-graph",
  "allowMissing": true,
  "entryLinkType": "projects/dataplex-types/locations/global/entryLinkTypes/related",
  "entryReferences": [
    {
      "name": "projects/<PROJECT_ID>/locations/asia-southeast1/entryGroups/apexforge-mfg-context/entries/production-batches",
      "type": "UNSPECIFIED"
    },
    {
      "name": "projects/<PROJECT_ID>/locations/asia-southeast1/entryGroups/apexforge-mfg-context/entries/supply-chain-graph",
      "type": "UNSPECIFIED"
    }
  ]
}
```
*(For directional `reference` links, `entryLinkType` is `.../entryLinkTypes/reference` and the two `entryReferences` specify `"type": "SOURCE"` for the Context Set doc and `"type": "TARGET"` for the `@spanner` entry.)*

Publish all 6 pages, golden queries, and all Entry Links into your newly created `apexforge-mfg-context` Context Set:
```bash
./scripts/populate_knowledge_catalog.sh --module4-only
```

---

### Step 3: Inspect the Context Set, Verify Permissions & Test Live in Console

1. **Inspect Entries & Linked Assets in Knowledge Studio:**
   - Go to **Knowledge Catalog → Studio → `Context sets`** (or **Manage metadata → Metadata types → `Entry groups > Context set`**).
   - Click **`ApexForge Manufacturing Context`** (`apexforge-mfg-context`).
   - Review the **Container metadata** (`asia-southeast1`) and the **Entries table** listing all 6 documents (`agents`, `yield-kpis-and-recall-sop`, `production-batches`, `supply-chain-graph`, `maintenance-logs`, `defect-root-cause-library`) along with their **Entry type** (`document`) and **Linked assets** (`ProductionBatches`, `SupplyChainGraph`, `MaintenanceLogs`, `DefectRootCauseLibrary`).
2. **Verify Agent IAM Permissions:**
   - In the Context Set top action bar, click **`Permissions`** and confirm your Workload Identity service account (`adk-workshop-agent@<GCP_PROJECT_ID>.iam.gserviceaccount.com`) has **`roles/dataplex.contentUser`** (already granted at project level by `./deploy/02_setup_iam.sh`, or grant it directly here for least-privilege scoping).
3. **Verify via Read-Only Scanner:**
   ```bash
   ./scripts/reset_knowledge_catalog.sh --dry-run
   ```
   Confirm it detects all **6 Context Set entries**, **4 `reference` links**, and **9 `related` links** under `apexforge-mfg-context`.
4. **Live Smoke Test in the Comparison UI:**
   - Open your hosted Side-by-Side Comparison UI (`http://<EXTERNAL_IP>`), click **Q1** (or **Q3** / **Q4**), and click **Run Comparison**.
   - Watch the **Grounded Agent** call `kc_list_entries` → `kc_lookup_context` → execute **1 optimal Spanner query** in **4 turns with 0 retries**!

---

## 3. Production Pattern: Multi-Agent to Multi-Context-Set Mapping

In production, you typically run **multiple specialized agents** (for example, a `yield-ops-agent`, a `recall-supplychain-agent`, and a `maintenance-rca-agent`), each with different responsibilities and data-access boundaries. Because every Context Set is backed by a Knowledge Catalog **Entry Group** (`type="context-set"`), you map each agent to its own Context Set using **two layers**:

1. **Logical Routing (Config / Agent Factory):**
   - Pass each agent its target Context Set via `KC_CONTEXT_SET_ID` (already parameterized in [`agent/grounded_kc_spanner_agent/agent.py`](../../agent/grounded_kc_spanner_agent/agent.py) and [`deploy/k8s/deployment.yaml.tmpl`](../../deploy/k8s/deployment.yaml.tmpl)), or parameterize an ADK multi-agent hierarchy so each sub-agent scopes `kc_list_entries` / `kc_lookup_context` to its own Context Set (e.g., `apexforge-yield-context`, `apexforge-recall-context`, `apexforge-maintenance-context`). Multiple Context Sets can safely `reference` the same underlying `@spanner` tables while exposing different rules and golden queries.
2. **Hard Security Boundary (Per-Context-Set IAM):**
   - Instead of granting `roles/dataplex.contentUser` at the project level (as done in Module 0 for workshop simplicity), give each agent a **dedicated GCP Service Account** (via GKE Workload Identity) and grant `roles/dataplex.contentUser` **only on its assigned Context Set Entry Group**—either via **Knowledge Catalog → Studio → `Context sets` → `<Context Set>` → `Permissions`** or via CLI:
     ```bash
     gcloud dataplex entry-groups add-iam-policy-binding <CONTEXT_SET_ID> \
       --project="${GCP_PROJECT_ID}" \
       --location="${KC_LOCATION}" \
       --role="roles/dataplex.contentUser" \
       --member="serviceAccount:<AGENT_SA_NAME>@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
     ```
   - Knowledge Catalog enforces IAM at the Entry Group boundary, ensuring one agent cannot read or be prompt-injected into accessing another domain's Context Set.

---

⬅️ **Previous:** [Module 3: Building the Semantic & Custom Multi-Modal Layer](../03-aspects-glossary-links/README.md) · 🏠 [Workshop Home](../../README.md) · ➡️ **Next:** [Module 5: Grounded Agent & Before/After Benchmark](../05-grounded-agent-benchmark/README.md)
