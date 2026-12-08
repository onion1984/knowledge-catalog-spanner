# Workshop Plan: Grounding AI Agents on Multi-Modal Spanner with Knowledge Catalog

> **Target Repository:** `https://github.com/onion1984/knowlege-catalog-with-spanner`
> **Document Stage:** Finalized High-Level Workshop Blueprint (Ready for Implementation — No Implementation Code Yet)

---

## 1. Mission & Problem Statement

Enterprise customers increasingly adopt **Cloud Spanner** as a unified, **multi-modal operational database**—combining relational tables, property graphs (Spanner Graph), full-text search, vector similarity search (with in-database Vertex AI remote models), and semi-structured JSON in a single strongly consistent engine.

When customers connect AI agents directly to Spanner, they quickly hit two walls:
1. **Low Accuracy:** Raw database schemas (`INFORMATION_SCHEMA` / DDL) lack business semantics, KPI formulas, lookalike-table disambiguation, JSON telemetry structures, GQL edge directionality (upstream vs. downstream traceability), in-database ML model contracts, and ANN/FTS index rules. Agents guess—and hallucinate.
2. **Poor Efficiency (Agent & Database):** Agents burn excessive LLM turns and tokens introspecting tables and retrying syntax/logic errors, while generating inefficient Spanner queries (e.g., `LIKE '%...%'` full scans instead of Search Indexes, brute-force KNN or missing `IS NOT NULL` ANN filters instead of Vector Indexes, unbounded graph traversals, or ignoring interleaved primary key layouts).

**Google Cloud Knowledge Catalog** (formerly Dataplex Universal Catalog) is Google Cloud's ontology and active context layer designed to solve this. However, customers face two adoption barriers:
- **Abstract Terminology:** Core concepts (`Entry Group`, `Entry Type`, `Entry`, `Aspect Type`, `Aspect`, `Entry Link Type`, `Entry Link`, `Context Set`) are often explained in isolation without a concrete, relatable mental model.
- **Fragmented Guidance:** Documentation for Spanner metadata integration, multi-modal query best practices, Knowledge Studio curation, and AI agent grounding via MCP is scattered across separate product areas.

### Workshop Aims
Using one cohesive, end-to-end **manufacturing** scenario, this self-paced workshop teaches participants:
1. **Knowledge Catalog Demystified:** What each Knowledge Catalog construct means in plain language, how both **system-managed** and **custom** elements of the metamodel fit together, and why every single construct solves a real problem in a multi-modal Spanner database.
2. **Knowledge Catalog + Spanner Integration:** What Spanner automatically harvests into `@spanner` (**Instances, Databases, Tables, and Views**), what it does **not** harvest (**Property Graphs, Search Indexes, Vector Indexes, Remote ML Models, and JSON internal schemas**), and how to bridge that gap using Custom Entry Types, Custom Aspects, Business Glossary, Entry Links, and **Knowledge Studio Context Sets**.
3. **Accurate & Efficient Multi-Modal Agent Querying:** How an **ADK (Agent Development Kit)** agent using **Google Cloud Managed MCP Servers** (`spanner.googleapis.com/mcp` + `dataplex.googleapis.com/mcp`) dynamically retrieves bounded, trusted context to generate higher-accuracy, lower-latency, index-optimized queries—proven with a measurable **Before vs. After** benchmark.

---

## 2. Locked-In Architecture & Workshop Specifications

| Dimension | Finalized Decision |
| :--- | :--- |
| **Target Audience** | Database Specialists, Cloud Architects, Data Engineers, AI/Agent Engineers, and Enterprise Operators (Level 300 / Level 400 depth) |
| **Delivery Format** | **Self-paced workshop** (3–4 hours active hands-on time, split across Spanner's ~6-hour automatic metadata sync window) |
| **Business Domain** | **Manufacturing** — *ApexForge Precision Manufacturing* (Smart Factory Operations, BOM & Lot Genealogy, Quality Intelligence) |
| **Spanner Tier & Region** | **Spanner Enterprise edition (100 Processing Units)** in a regional configuration (default `regional-us-central1` → `@spanner` entries in `us-central1`) |
| **Synthetic Dataset Scale** | **Medium workshop scale** (~5,000–10,000 production batches/logs, ~1,000 embedded failure reports, ~2,000 graph nodes/edges): loads in ~2–3 min, pennies to embed, and unmistakably exposes index vs. full-scan differences in Spanner `PLAN` / `PROFILE` |
| **Vector Embedding Strategy** | **In-database Vertex AI Remote Model** in Spanner (`CREATE MODEL` + `ML.PREDICT`) so the agent executes single-statement native Spanner SQL/Hybrid queries and learns the model contract from Knowledge Catalog |
| **Non-Auto-Harvested Spanner Assets** | Model `SupplyChainGraph` as a **Custom Entry** (using a **Custom Entry Type** in a **Custom Entry Group**) linked to its `@spanner` node/edge tables via a **Custom Entry Link Type**; document Search Indexes, Vector Indexes, Remote ML Model, and JSON schema via **Custom Aspects** on `@spanner` tables + **Knowledge Studio Context Set** pages |
| **Catalog Authoring Experience** | **Guided UI-first** in **Knowledge Studio** / Cloud Console for one representative instance of each core construct + an **optional Fast-Forward helper script** to populate remaining repetitive aspects/links cleanly for Module 5 |
| **AI Agent & MCP Stack** | **Google ADK** connected directly to **Google Cloud Managed MCP Servers** (`https://spanner.googleapis.com/mcp` + `https://dataplex.googleapis.com/mcp`) over Streamable HTTP |
| **Benchmark & Evaluation** | **Both** interactive **ADK Web UI (`adk web`)** for live tool-trace inspection + an **automated benchmark runner** executing all **6 multi-modal accuracy & efficiency questions** against Baseline and Grounded agents to produce a side-by-side Scorecard (governance & IAM covered conceptually in Module 6) |
| **Provisioning & Cleanup** | **Pure `gcloud` CLI + Python scripts** (Cloud Shell friendly, zero Terraform state overhead, one-command teardown) |
| **Spanner → KC Sync** | Spanner syncs metadata to `@spanner` automatically on a periodic **~6-hour cadence** (no ad-hoc manual sync trigger exists). Session 1 completes Modules 0–1 immediately; Session 2 resumes after a **Sync Checkpoint** for Modules 2–6. |

---

## 3. End-to-End Business Scenario: ApexForge Precision Manufacturing

The workshop centers on one operational database for **ApexForge**, a global precision industrial components manufacturer operating multiple smart factories. Plant Operations, Quality Engineering, and Supply Chain teams want an AI agent to investigate production yields, component lot genealogy, equipment failures, and supplier risks over live operational data.

### Why Manufacturing Naturally Exercises All 5 Spanner Modalities

| Spanner Modality | ApexForge Data Assets (Conceptual) | Auto-Harvested by `@spanner`? | Why Raw Schema Alone Fails AI Agents |
| :--- | :--- | :--- | :--- |
| **Relational (GoogleSQL)** | `Plants`, `ProductionLines`, `WorkOrders`, `ProductionBatches` (interleaved), `QualityInspections`, `Suppliers`, plus a staging trap table (`ProductionBatches_Staging`) | **Yes** (Tables, Columns, PKs) | Agent picks `ProductionBatches_Staging`, miscomputes *First-Pass Yield (FPY)* (forgetting to exclude `CALIBRATION`/`TEST_RUN` batches or reworked passes), or writes queries ignoring interleaved primary-key locality. |
| **Property Graph (Spanner Graph / GQL)** | `SupplyChainGraph` modeling **BOM & Lot Genealogy**: `Supplier` → `SUPPLIES` → `ComponentLot` → `USED_IN` → `SubAssembly` → `ASSEMBLED_INTO` → `FinishedUnit`, plus `Machine` → `PRODUCED` → `ProductionBatch` → `CONSUMED` → `ComponentLot` | **No** (Only underlying relational tables sync; graph definition does not) | Agent cannot discover `SupplyChainGraph` from `@spanner` alone; reverses upstream (`<-`) vs. downstream recall (`->`) directions, omits hop bounds (`{1,4}`), or writes broken multi-way relational self-joins. |
| **Full-Text Search (FTS)** | `MaintenanceLogs` & `QualityIncidentReports` (shift notes, machine alarms, ISO audit remarks) backed by Spanner Search Indexes | **Partial** (Table syncs; Search Index & token-list usage do not) | Agent defaults to unindexed `LIKE '%bearing%'` full-table scans instead of tokenized `SEARCH()` / `SCORE()`, missing stemmed matches and wasting Spanner CPU. |
| **Vector & Hybrid Search + In-DB ML** | `DefectRootCauseLibrary` with semantic embeddings + ANN Vector Index + in-database Vertex AI Remote Model (`TextEmbeddingModel`) | **Partial** (Embedding column shows as `ARRAY<FLOAT32>`; Vector Index & Remote Model do not sync) | Agent has no visibility into `TextEmbeddingModel` (`ML.PREDICT` signature), distance metric (`COSINE`), ANN function (`APPROX_COSINE_DISTANCE`), or the mandatory `WHERE embedding IS NOT NULL` ANN index filter. |
| **Semi-Structured `JSON`** | `SensorTelemetry` JSON column on `ProductionBatches` (heterogeneous IoT machine payloads: vibration RMS, spindle temperature, PLC fault codes) | **Partial** (Column shows only as opaque type `JSON`) | Agent has zero visibility into nested JSON keys, units, or anomaly thresholds, causing hallucinated JSON paths and `NULL` results. |

---

## 4. Demystifying Knowledge Catalog Terminology

Because `@spanner` automatically harvests only **Instances, Databases, Tables, and Views**, bridging Spanner's multi-modal gap naturally motivates **every single Knowledge Catalog construct**—nothing feels artificial or redundant.

### Core Metamodel Translation Table

| Knowledge Catalog Term | Plain-English Analogy | System-Managed vs. Custom | Concrete Role in ApexForge Workshop |
| :--- | :--- | :--- | :--- |
| **Entry** | A **Catalog Card** representing a single asset or knowledge page | **System:** Auto-harvested Spanner instances, databases, tables, views.<br>**Custom:** `SupplyChainGraph` custom entry, Business Glossary terms, Context Set docs. | Represents `apexforge.ProductionBatches` (system), `SupplyChainGraph` (custom), Glossary term *"First-Pass Yield"*, and *"Recall Traceability SOP"* doc. |
| **Entry Group** | A **Filing Cabinet / Security Folder** holding entries and controlling IAM in a region | **System:** `@spanner`, `@dataplex`.<br>**Custom:** User-created containers (`apexforge-multimodal-assets`) and **Context Sets** (`apexforge-mfg-context`). | `@spanner` holds auto-harvested tables; `apexforge-multimodal-assets` holds custom Spanner Graph entries; `apexforge-mfg-context` holds the agent's bounded Context Set. |
| **Entry Type** | A **Card Template** defining what an Entry is and which Aspects are mandatory | **System:** Predefined Spanner table, database, instance, view types.<br>**Custom:** User-defined template (`spanner-property-graph`). | `spanner-property-graph` enforces that every cataloged Property Graph entry carries mandatory graph-topology & GQL-guidance aspects. |
| **Aspect Type** | A **Reusable Form / Sticky-Note Schema** defining typed metadata fields & validation | **System:** `schema`, `overview`, `contacts`, `queries`, `data-quality-scorecard`.<br>**Custom:** Global/regional schemas (`data-stewardship`, `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec`). | Defines structured schemas for marking authoritative vs. staging tables, IoT JSON paths, Search/ANN Vector index rules, and `TextEmbeddingModel` signatures. |
| **Aspect** | A **Filled-Out Sticky Note** (actual metadata values) attached atomically to an Entry or Column | **System:** Auto-populated table schema, column types, primary keys.<br>**Custom:** Attached by stewards/engineers via Console or helper script. | Attached to `ProductionBatches.SensorTelemetry` documenting exact JSON paths/thresholds, and to `DefectRootCauseLibrary` specifying ANN index + `ML.PREDICT` + `IS NOT NULL` filter rules. |
| **Entry Link Type** | A **Typed Connector Rule** defining how two entries relate (directional vs. symmetric) | **System:** `definition`, `synonym`, `related`, `schema-join`, `reference`.<br>**Custom:** User-defined directional link (`backed-by-table`). | `backed-by-table` models how `SupplyChainGraph` maps onto its underlying `@spanner` node/edge tables; `definition` maps columns to Glossary terms; `reference` binds Context Set pages to assets. |
| **Entry Link** | The **Actual Thread / Edge** linking two specific entries (or columns) | Instantiated from either System or Custom Entry Link Types. | Connects `SupplyChainGraph` → `@spanner` tables (`backed-by-table`), `QualityInspections.pass_flag` → *"First-Pass Yield"* (`definition`), and Context Set pages → `@spanner` & graph entries (`reference`). |
| **Business Glossary** | The **Company Dictionary** of authoritative terms & synonyms | Lives under `@dataplex` system entry group (Glossary → Categories → Terms). | Standardizes manufacturing vocabulary (*First-Pass Yield*, *Scrap Rate*, *Lot Genealogy*, *Critical Non-Conformance*) and synonyms (*FPY* ↔ *First-Pass Yield*). |
| **Context Set** | A **Curated Mission Dossier** (an Entry Group of type `context-set`) scoped for AI agents | Created and managed visually in **Knowledge Studio** with a progressive-disclosure hierarchy. | Packages ApexForge's rules, Table/Graph Context docs, and compile-checked golden queries into a bounded container so the ADK agent avoids noisy enterprise-wide searches. |
| **Active Context Graph** | The **Living Knowledge Web** formed by Entries + Aspects + Entry Links + Context Sets | Visualized interactively in **Knowledge Studio**; queried live via Knowledge Catalog Managed MCP (`dataplex.googleapis.com/mcp`). | Enables the ADK agent to navigate from a plant engineer's question straight to the right Spanner modality, index, remote model, and verified query pattern. |

### Key "Gotchas" Clarified Upfront in the Workshop
- **Naming Alignment:** Why the product is called **Knowledge Catalog** (and **Knowledge Studio** for the active context UI) while underlying APIs, Managed MCP URL (`dataplex.googleapis.com/mcp`), IAM roles, and system namespaces still carry `dataplex` identifiers.
- **What `@spanner` Does (and Does Not) Auto-Harvest:** Explicitly showing that only **Instances, Databases, Tables, and Views** sync automatically—making Custom Entry Types and Custom Aspects essential for Spanner Graph, Search Indexes, Vector Indexes, Remote ML Models, and JSON contracts.
- **Scoping & Region Alignment:** *Global vs. Regional* Aspect Types and matching `us-central1` across the Spanner regional instance config (`regional-us-central1`), Custom Entry Group, and Knowledge Studio Context Set so regional `EntryLink` targets validate cleanly.
- **Custom Aspect Boundary:** Custom Aspect Types attach to Entries and Columns (not Entry Links, which support specific system aspect types).

### Conceptual Metamodel Diagram

```mermaid
flowchart TB
    subgraph SYS["System Entry Group: @spanner (us-central1 — Auto-Harvested)"]
        ST1["Entry: ProductionBatches\n(System Aspect: schema, PK)"]
        ST2["Entry: DefectRootCauseLibrary\n(System Aspect: schema)"]
        ST3["Entry: ComponentLots & Edges\n(System Aspect: schema)"]
        A1["Custom Aspects Attached:\n• data-stewardship (authoritative vs staging)\n• iot-json-schema (SensorTelemetry paths)\n• multimodal-query-contract (FTS, ANN, ML.PREDICT)"]
        A1 -. "attached to" .-> ST1
        A1 -. "attached to" .-> ST2
    end

    subgraph CUST["Custom Entry Group: apexforge-multimodal-assets (us-central1)"]
        SG1["Custom Entry: SupplyChainGraph\n(Custom Entry Type: spanner-property-graph\n+ Aspect: property-graph-spec)"]
    end

    subgraph GLOSS["System Entry Group: @dataplex (Business Glossary)"]
        G1["Term: First-Pass Yield"]
        G2["Term: FPY"]
        G3["Term: Lot Genealogy"]
        G1 <-->|"System Link: synonym"| G2
    end

    subgraph CS["Knowledge Studio Context Set: apexforge-mfg-context (type: context-set)"]
        R["Root Entry: agents\n(Progressive-Disclosure Router)"]
        D1["Concept Doc: Yield KPIs & Recall SOP"]
        T1["Table Context: ProductionBatches\n(+ queries Aspect: Golden SQL & JSON)"]
        T2["Graph Context: SupplyChainGraph\n(+ queries Aspect: Golden GQL)"]
        T3["Table Context: DefectRootCauseLibrary\n(+ queries Aspect: Hybrid ML.PREDICT + ANN + FTS)"]
        R <-->|"related"| D1
        R <-->|"related"| T1
        R <-->|"related"| T2
        R <-->|"related"| T3
        D1 <-->|"related"| T1
        D1 <-->|"related"| T2
    end

    SG1 -->|"Custom Entry Link: backed-by-table"| ST3
    ST1 -->|"System Link: definition"| G1
    T1 -->|"System Link: reference"| ST1
    T2 -->|"System Link: reference"| SG1
    T3 -->|"System Link: reference"| ST2
    D1 -->|"System Link: definition"| G3
```

---

## 5. End-to-End Architecture: ADK + Managed MCP Servers + Multi-Modal Spanner

The workshop contrasts two ADK agents side-by-side against the exact same ApexForge Spanner Enterprise database using **Google Cloud Managed MCP Servers** (Streamable HTTP, zero local proxy binary):

```mermaid
flowchart LR
    U["Plant / Quality Engineer\n(ADK Web UI or Benchmark Runner)"] --> AG1["Baseline ADK Agent\n(Spanner Managed MCP Only)"]
    U --> AG2["Context-Grounded ADK Agent\n(Knowledge Catalog MCP + Spanner MCP)"]

    subgraph BASE["Path A: Baseline (Un-Grounded)"]
        AG1 -->|"Blind DDL /\nINFORMATION_SCHEMA calls\n(spanner.googleapis.com/mcp)"| SP1[("Multi-Modal Spanner Enterprise\n100 PUs • us-central1\n(Tables, Graph, FTS, Vector+ML.PREDICT, JSON)")]
        SP1 -->|"Ambiguous schema;\nretries & full scans"| AG1
        AG1 --> OUT1["Result:\n• Staging table or wrong FPY formula\n• Broken GQL / missing ML.PREDICT / bad JSON\n• High LLM turns & full-scan Spanner plans"]
    end

    subgraph GROUNDED["Path B: Active Context Grounding"]
        AG2 -->|"1. Discover Context Set & Assets\n(dataplex.googleapis.com/mcp: search_entries)"| KC["Knowledge Catalog &\nKnowledge Studio Context Set"]
        KC -->|"2. Retrieve Bounded Context\n(dataplex.googleapis.com/mcp: lookup_context)"| AG2
        AG2 -->|"3. Plan-Validate & Execute\n(spanner.googleapis.com/mcp: query plan + SQL/GQL)"| SP2[("Multi-Modal Spanner Enterprise\n100 PUs • us-central1\n(Tables, Graph, FTS, Vector+ML.PREDICT, JSON)")]
        SP2 -->|"Fast, index-accelerated results"| AG2
        AG2 --> OUT2["Result:\n• Authoritative tables & exact KPIs\n• Valid GQL, JSON, ML.PREDICT + ANN & FTS\n• Minimal LLM turns & optimal Spanner plan"]
    end
```

### The Three Dimensions of Improvement Measured in the Workshop

1. **Query Accuracy (Semantic & Structural Correctness)**
   - **Authoritative Source Selection:** Avoids `ProductionBatches_Staging` via Context Set guidance and `data-stewardship` aspects.
   - **Business Logic Grounding:** Applies verified manufacturing KPI definitions (*First-Pass Yield*, exclusion of `CALIBRATION`/`TEST_RUN` runs) linked via Business Glossary and Concept Docs.
   - **Multi-Modal Syntax Precision:** Discovers `SupplyChainGraph` topology & bounded GQL directionality, exact `SensorTelemetry` JSON paths, and the `TextEmbeddingModel` `ML.PREDICT` + `IS NOT NULL` ANN contract.

2. **Agent-Side Efficiency (Fewer Turns, Lower Token Cost, Faster Time-to-Answer)**
   - **Progressive Disclosure via Context Sets:** Resolves domain rules and target assets in 1–2 Knowledge Catalog Managed MCP tool calls (`search_entries` → `lookup_context`) instead of multi-turn `INFORMATION_SCHEMA` fishing loops.
   - **Elimination of Retry Loops:** Grounded golden patterns and explicit caveats sharply cut failed Spanner query attempts and LLM self-correction turns.

3. **Spanner Database-Side Efficiency (Execution Plan & Cost Optimization)**
   - **Relational Efficiency:** Exploits interleaved parent-child locality (`Plants` → `WorkOrders` → `ProductionBatches`) and secondary indexes.
   - **Graph Efficiency:** Enforces bounded GQL traversals (`->{1,4}`) instead of unbounded recursion or multi-way SQL self-joins.
   - **Search & Vector Efficiency:** Invokes Spanner **Search Indexes** (`SEARCH()`) instead of `LIKE '%...%'` full scans, and **ANN Vector Indexes** (`APPROX_COSINE_DISTANCE` + `WHERE embedding IS NOT NULL`) instead of brute-force exact KNN scans.
   - **Pre-Flight Plan Validation:** Inspects Spanner `PLAN` / `PROFILE` execution plans to verify index utilization and measure rows scanned.

---

## 6. Self-Paced Workshop Curriculum (6 Progressive Modules)

> **Self-Paced Timing & Sync Note:** Cloud Spanner automatically syncs metadata to Knowledge Catalog (`@spanner`) on a periodic **~6-hour cadence**; there is currently no ad-hoc/manual sync trigger. The workshop is sequenced so learners finish **Session 1 (Modules 0–1)** immediately, pause at a **Sync Checkpoint**, and complete **Session 2 (Modules 2–6)** once `@spanner` entries are visible.

### Session 1 (Immediate — ~55 min)

#### Module 0: Environment & Multi-Modal Spanner Setup (25 min)
- **Goal:** Provision the ApexForge multi-modal Spanner Enterprise database (100 PUs, `regional-us-central1`) using `gcloud` CLI and Python scripts so the ~6-hour Knowledge Catalog sync clock starts immediately.
- **Key Topics:**
  - Enabling required APIs (`spanner`, `dataplex`, `aiplatform`, managed MCP endpoints) and IAM bindings (including Vertex AI permissions for the Spanner service agent).
  - Provisioning the Spanner Enterprise (100 PU) instance, multi-modal schema (interleaved tables, `ProductionBatches_Staging` trap table, `SupplyChainGraph`, Search Indexes, ANN Vector Index, and in-database `TextEmbeddingModel` remote model).
  - Running the Python synthetic data loader at medium workshop scale (~5,000–10,000 batches/logs, ~1,000 embedded failure reports, ~2,000 graph nodes/edges) in ~2–3 minutes.

#### Module 1: The Baseline — Watching an Un-Grounded ADK Agent Struggle (30 min)
- **Goal:** Experience and measure the baseline pain points before Knowledge Catalog is introduced.
- **Activities:**
  - Explore 1–2 questions live in **ADK Web UI (`adk web`)** with the **Baseline ADK Agent** (connected only to `https://spanner.googleapis.com/mcp`) to observe blind schema probing and query failures firsthand.
  - Run the **automated 6-question benchmark runner** against the Baseline Agent to capture the baseline Scorecard: **Accuracy**, **LLM Turns**, **MCP Tool Calls**, **Failed/Retried Queries**, **Token Footprint**, and **Spanner `PLAN`/`PROFILE` Operators** (index scan vs. full scan).

---

### ⏳ Self-Paced Sync Checkpoint (~6 Hours)
- **What Happens Here:** Spanner's periodic automatic discovery syncs ApexForge's Instance, Database, Tables, and Views into the `@spanner` system entry group in `us-central1`.
- **Verification Gate:** Run a quick Knowledge Catalog Search check (`system=CLOUD_SPANNER`) in the console or CLI to verify `@spanner` entries have landed before starting Module 2.

---

### Session 2 (Post-Sync — ~2.5–3 hours)

#### Module 2: Knowledge Catalog 101 — Exploring `@spanner` Auto-Harvested Metadata (30 min)
- **Goal:** Demystify core Knowledge Catalog terminology by inspecting live ApexForge `@spanner` entries.
- **Activities:**
  - Navigate the `@spanner` **System Entry Group** (`us-central1`) and drill down: **Instance → Database → Tables / Views → Columns**.
  - Inspect built-in **Entry Types** and auto-populated **System Aspects** (schema, primary keys, nullability, labels).
  - Conduct the **"Multi-Modal Context Gap Audit"**: confirm firsthand that `SupplyChainGraph`, Search Indexes, Vector Indexes, `TextEmbeddingModel`, `SensorTelemetry` JSON keys, and FPY KPI rules are **absent** from passive auto-harvested metadata.

#### Module 3: Building the Semantic & Custom Multi-Modal Layer (45 min)
- **Goal:** Bridge the passive-metadata gap using custom Knowledge Catalog constructs—learning every term hands-on without tedious repetition.
- **Activities (Guided UI-First + Optional Fast-Forward Script):**
  - **Custom Aspect Types & Aspects:** Create one custom Aspect Type (`iot-json-schema` or `data-stewardship`) and attach it to a `@spanner` table/column in the Cloud Console UI.
  - **Custom Entry Group, Entry Type & Entry:** Create the custom `spanner-property-graph` Entry Type and register `SupplyChainGraph` as a Custom Entry in `apexforge-multimodal-assets`.
  - **Business Glossary & Entry Links:** Create the ApexForge Manufacturing Glossary with *First-Pass Yield* + synonym *FPY*, attach a `definition` Entry Link to `QualityInspections`, and connect `SupplyChainGraph` to its underlying `@spanner` tables via the custom `backed-by-table` Entry Link Type.
  - **Optional Fast-Forward Script:** Run an idempotent helper script to populate the remaining repetitive Aspects and Entry Links (e.g., `multimodal-query-contract` for Search Index, ANN Vector Index, and `TextEmbeddingModel`) cleanly so every learner enters Module 4 with complete metadata.
  - Visually inspect the interconnected **Active Context Graph** on the **Knowledge Studio** canvas.

#### Module 4: Curating an Agent-Ready Context Set in Knowledge Studio (45 min)
- **Goal:** Package bounded, progressive-disclosure manufacturing context tailored for AI agent consumption in **Knowledge Studio**.
- **Activities (Guided UI-First + Optional Fast-Forward Script):**
  - Create the `apexforge-mfg-context` **Context Set** (`type="context-set"`, region `us-central1`) in **Knowledge Studio**.
  - Author the root router, one Concept Doc (*First-Pass Yield & Recall SOP*), and one Table/Graph Context page with a `reference` Entry Link to `@spanner` / `SupplyChainGraph` and a verified golden query in Knowledge Studio UI.
  - Optionally run the Fast-Forward helper to complete the remaining Table/Graph Context pages and compile-checked golden queries across all 5 modalities (GoogleSQL, bounded GQL, FTS `SEARCH()`, Hybrid `ML.PREDICT` + `APPROX_COSINE_DISTANCE` + `IS NOT NULL`, and JSON).
  - Test natural-language discovery in **Knowledge Studio's New chat** and overview **Enrichments** (AI-assisted metadata proposals with human-in-the-loop review).

#### Module 5: Grounding the ADK Agent & Measuring "Before vs. After" (45 min)
- **Goal:** Prove measurable accuracy and efficiency improvements across all 6 multi-modal manufacturing questions.
- **Activities:**
  - Launch the **Context-Grounded ADK Agent** wired to both **Knowledge Catalog Managed MCP** (`https://dataplex.googleapis.com/mcp`) and **Spanner Managed MCP** (`https://spanner.googleapis.com/mcp`).
  - Inspect 1–2 questions live in **ADK Web UI (`adk web`)** to watch the grounded reasoning flow:
    1. Search Context Set & catalog assets (`search_entries`).
    2. Retrieve bounded rules, Glossary terms, Custom Aspects, and golden multi-modal patterns (`lookup_context`).
    3. Plan-validate and execute the index-optimized Spanner query (`PLAN` + execute).
  - Run the **automated 6-question benchmark runner** against the Grounded Agent and generate the side-by-side **Before vs. After Scorecard** comparing Accuracy, ADK Turns, Tool Calls, Retries, Token Footprint, and Spanner `PLAN`/`PROFILE` Index Usage.

#### Module 6: Production Operations, IAM Governance & Cleanup (20 min)
- **Goal:** Prepare architects and operators for production adoption and cleanly tear down workshop resources.
- **Key Topics:**
  - **IAM & Security Boundaries:** Separating standard Knowledge Catalog roles (`catalogViewer`, `catalogAdmin`, `entryOwner`) from **Knowledge Studio Context Set roles** (`contentCreator`, `contentViewer`, `contentUser`, `contentEditor`, `contentAdmin`), plus least-privilege read-only Spanner IAM for agents.
  - **Lifecycle & Schema Evolution:** Managing Spanner DDL changes across the ~6-hour sync window, and preserving custom aspects (export → move → wait for sync → import) during Spanner instance configuration moves.
  - **Human-in-the-Loop Governance & Teardown:** Reviewing Knowledge Studio enrichment proposals, keeping golden queries compile-checked, and executing the one-command `gcloud` cleanup script to remove the Spanner Enterprise instance and stop billing.

---

## 7. The 6-Question Multi-Modal Evaluation Suite (Before vs. After Proof)

| # | Modality Tested | Sample Manufacturing Question | Typical Baseline Failure (Without KC) | Knowledge Catalog Construct That Fixes It | Measured Gains (Accuracy & Efficiency) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Q1** | **Relational + Business KPI + Trap Table** | *"What was our First-Pass Yield (FPY) by plant last quarter?"* | Queries `ProductionBatches_Staging`, includes `CALIBRATION`/`TEST_RUN` runs, or miscounts reworked passes. | Business Glossary (`FPY` `synonym` + `definition` link), Context Set KPI Doc, `data-stewardship` Aspect. | **Accuracy:** Authoritative table & exact FPY.<br>**Efficiency:** Eliminates table-probing turns. |
| **Q2** | **Relational + Spanner Physical Layout** | *"Fetch the latest 20 completed batches and inspection defects for Plant-A Line-3."* | Full table scan or inefficient join ignoring interleaved parent-child hierarchy and secondary index leading keys. | Table Context (interleaving & key-order guidance) + Golden SQL in `queries` aspect. | **Efficiency:** Localized interleaved/index scan in Spanner `PLAN`/`PROFILE`. |
| **Q3** | **Spanner Graph (GQL)** | *"Supplier X reported a bad alloy shipment (`Lot-409`): trace downstream 1–4 hops to find every affected finished unit."* | Cannot find `SupplyChainGraph` (not auto-harvested), reverses edge direction (`<-` vs `->`), writes unbounded recursion or broken SQL self-joins. | Custom Entry (`SupplyChainGraph`) + `backed-by-table` Entry Links + Graph Context doc + Golden bounded GQL. | **Accuracy:** Exact recall blast radius.<br>**Efficiency:** Bounded native GQL plan. |
| **Q4** | **Full-Text Search (FTS)** | *"Search maintenance logs for 'spindle bearing chatter' or 'thermal shutdown' across CNC lines."* | Uses `WHERE LOWER(notes) LIKE '%spindle bearing%'` causing a full-table scan and missing tokenized/stemmed variants. | `multimodal-query-contract` Aspect + Table Context specifying Search Index & `SEARCH()` / `SCORE()`. | **Accuracy:** Tokenized search recall.<br>**Efficiency:** Spanner Search Index scan vs. full scan. |
| **Q5** | **Vector & Hybrid Search + In-DB `ML.PREDICT`** | *"Find historical root-cause investigations semantically similar to 'micro-fractures during high-RPM titanium milling' recorded since 2025."* | Doesn't know `TextEmbeddingModel` exists (`ML.PREDICT`), omits `WHERE embedding IS NOT NULL` ANN requirement, or runs brute-force KNN. | `multimodal-query-contract` Aspect + Golden Hybrid Query (`ML.PREDICT` + `APPROX_COSINE_DISTANCE` + `IS NOT NULL` + date filter). | **Accuracy:** Single-statement native vector/hybrid match.<br>**Efficiency:** ANN Vector Index plan. |
| **Q6** | **JSON + Cross-Modal Investigation** | *"Which high-vibration batches (`JSON` telemetry > threshold) consumed components from Supplier X (`Graph`) and match prior bearing-failure cases (`Vector`)?"* | Hallucinates JSON keys (`$.vibration.rms` instead of exact nested path) and fails to orchestrate JSON + Graph + Vector cleanly. | `iot-json-schema` Aspect + Context Set cross-asset `related` links + cross-modal investigation SOP. | **Accuracy:** Exact JSON paths & cohesive root-cause answer.<br>**Efficiency:** Minimal ADK turns via progressive disclosure. |

---

## 8. Planned GitHub Repository Structure

```text
knowlege-catalog-with-spanner/
├── README.md                        # Workshop overview, self-paced 2-session roadmap & prerequisites
├── docs/
│   ├── workshop-plan.md             # This finalized blueprint document
│   ├── terminology-guide.md         # Visual reference guide to Knowledge Catalog terms & analogies
│   └── spanner-kc-integration.md    # Deep dive: @spanner auto-harvesting, ~6h sync, regions & IAM
├── modules/
│   ├── 00-setup/                    # Spanner Enterprise (100 PU), APIs, Remote Model & data setup
│   ├── 01-baseline-agent/           # Un-grounded ADK Web UI + baseline 6-question benchmark
│   ├── 02-kc-spanner-discovery/     # Post-sync checkpoint, @spanner tour & Multi-Modal Context Gap Audit
│   ├── 03-aspects-glossary-links/   # Guided UI-first Aspects, Custom Graph Entry, Glossary & Links + Fast-Forward
│   ├── 04-knowledge-studio-context/ # Guided Knowledge Studio Context Set curation + Fast-Forward
│   ├── 05-grounded-agent-benchmark/ # Grounded ADK Web UI + automated Before vs. After Scorecard
│   └── 06-production-operations/    # Knowledge Studio IAM, instance moves & one-command cleanup
├── spanner/                         # Multi-modal DDL, remote model setup, synthetic data loader & cleanup scripts
├── catalog/                         # Custom Aspect/Entry/Link definitions & optional Fast-Forward helper scripts
├── agent/                           # Baseline & Knowledge-Catalog-grounded ADK agents (Managed MCP configs)
└── eval/                            # Automated 6-question manufacturing benchmark runner & Scorecard generator
```
