# Grounding AI Agents on Multi-Modal Cloud Spanner with Knowledge Catalog

An end-to-end, self-paced Google Cloud workshop demonstrating how **Knowledge Catalog** (and **Knowledge Studio**) demystifies enterprise data semantics and empowers **Google ADK** AI agents to query a **multi-modal Cloud Spanner** database more **accurately** and **efficiently**.

## What You Will Learn
1. **Knowledge Catalog Terminologies Demystified:** Concrete, plain-English mental models for `Entry`, `Entry Group`, `Entry Type`, `Aspect`, `Aspect Type`, `Entry Link`, `Entry Link Type`, `Business Glossary`, `Context Set`, and `Active Context Graph`—see [docs/terminology-guide.md](./docs/terminology-guide.md).
2. **Knowledge Catalog + Multi-Modal Spanner:** What Spanner auto-harvests into `@spanner` (**Instances, Databases, Tables, Views, and Property Graph table mappings**) versus what it leaves invisible (**Remote ML Models like `TextEmbeddingModel`, Search Indexes, Vector Indexes, GQL edge labels/hop bounds, IoT JSON paths, and KPI/Staging rules**)—see [docs/spanner-kc-integration.md](./docs/spanner-kc-integration.md).
3. **Measurable Agent Accuracy & Efficiency Gains:** Compare an un-grounded **Baseline ADK Agent** (Spanner Managed MCP only) against a **Knowledge-Catalog-Grounded ADK Agent** (Knowledge Catalog Managed MCP + Spanner Managed MCP) on **6 multi-modal manufacturing questions** using a live Side-by-Side Web UI hosted on GKE Autopilot and an automated Scorecard benchmark.

## Scenario: ApexForge Precision Manufacturing
A single **Spanner Enterprise (100 PUs)** database (`apexforge_db`) combining all five modalities:
- **Relational + Interleaved Hierarchy + Staging Trap:** `Plants` → `ProductionLines` → `WorkOrders` → `ProductionBatches` → `QualityInspections`, plus lookalike trap table `ProductionBatches_Staging`.
- **Property Graph (GQL):** `SupplyChainGraph` (`Supplier -[:SUPPLIES]-> ComponentLot -[:USED_IN]-> SubAssembly -[:ASSEMBLED_INTO]-> FinishedUnit`, plus `Machine -[:PRODUCED]-> ProductionBatch -[:CONSUMED]-> ComponentLot`).
- **Full-Text Search:** `MaintenanceLogs` & `QualityIncidentReports` with `TOKENLIST` + `CREATE SEARCH INDEX`.
- **Vector & Hybrid Search + In-DB ML:** `DefectRootCauseLibrary` with 768-dim `text-embedding-005` embeddings, `CREATE VECTOR INDEX`, and in-database `TextEmbeddingModel` (`ML.PREDICT`).
- **Semi-Structured `JSON`:** `ProductionBatches.sensor_telemetry` nested IoT telemetry payloads.

## Database Schema & Multi-Modal Data Model

The full DDL lives in [`spanner/schema.sql`](./spanner/schema.sql) and [`spanner/model.sql.tmpl`](./spanner/model.sql.tmpl) (GoogleSQL dialect on **Cloud Spanner Enterprise**). All five modalities coexist in a single database (`apexforge_db`):

```mermaid
flowchart TD
    subgraph REL["1. Relational & Interleaved Hierarchy"]
        Plants["Plants (PK: plant_id)"] --> Lines["ProductionLines (INTERLEAVE)"]
        Lines --> WO["WorkOrders (INTERLEAVE)"]
        WO --> Batches["ProductionBatches (INTERLEAVE) + IoT JSON"]
        Batches --> QA["QualityInspections (INTERLEAVE)"]
        Trap["ProductionBatches_Staging (Lookalike Trap)"]
    end

    subgraph GRAPH["2. Spanner Property Graph: SupplyChainGraph (GQL)"]
        Sup["Suppliers (:Supplier)"] -->|":SUPPLIES"| Lot["ComponentLots (:ComponentLot)"]
        Lot -->|":USED_IN"| Sub["SubAssemblies (:SubAssembly)"]
        Sub -->|":ASSEMBLED_INTO"| Unit["FinishedUnits (:FinishedUnit)"]
        Mach["Machines (:Machine)"] -->|":PRODUCED"| Batches
        Batches -->|":CONSUMED"| Lot
    end

    subgraph FTS["3. Full-Text Search (TOKENLIST + SEARCH INDEX)"]
        MLogs["MaintenanceLogs + MaintenanceLogsSearchIdx"]
        QInc["QualityIncidentReports + QualityIncidentsSearchIdx"]
    end

    subgraph VEC["4. Vector / Hybrid Search + In-DB Remote ML"]
        RCA["DefectRootCauseLibrary (768-dim Vector + FTS)"]
        Model["TextEmbeddingModel (Vertex AI text-embedding-005)"]
        Model -.->|"ML.PREDICT()"| RCA
    end
```

### Modality-by-Modality Schema Reference

| Modality | Tables / Objects | Primary Key & Indexes / Graph / ML Details | Purpose in Workshop |
| :--- | :--- | :--- | :--- |
| **1. Relational & Interleaved** | `Plants` → `ProductionLines` → `WorkOrders` → `ProductionBatches` → `QualityInspections` | 5-level `INTERLEAVE IN PARENT ... ON DELETE CASCADE` hierarchy; covering index `IdxBatchesByPlantCompleted(plant_id, line_id, completed_at DESC)` | Authoritative shop-floor ledger for First-Pass Yield (**Q1**: `run_type='PRODUCTION' AND batch_status='COMPLETED'`) and co-located latest-batch + inspection lookups (**Q2**). |
| **Lookalike Trap** | `ProductionBatches_Staging` | `PK (batch_id)` with lookalike columns (`units_total`, `units_passed`) | Deliberate non-authoritative staging table with uncleaned/duplicate rows to test whether an agent obeys `data-stewardship` governance (**Q1**). |
| **2. Semi-Structured IoT `JSON`** | `ProductionBatches.sensor_telemetry` | `JSON` column containing nested keys: `$.spindle_metrics.vibration_peak_rms_mm_s`, `$.spindle_metrics.rpm_avg`, `$.thermal_profile.bearing_temp_celsius`, `$.plc_diagnostics.active_fault_codes` | Hidden nested JSON keys invisible in raw DDL; queried via `CAST(JSON_VALUE(...) AS FLOAT64) > 4.5` (**Q6**). |
| **3. Property Graph (GQL)** | `SupplyChainGraph` over **6 Node tables** (`Suppliers`, `ComponentLots`, `SubAssemblies`, `FinishedUnits`, `Machines`, `ProductionBatches`) and **5 Edge tables** (`SupplierSuppliesLot`, `LotUsedInSubAssembly`, `SubAssemblyInFinishedUnit`, `MachineProducedBatch`, `BatchConsumedLot`) | Directed edges: `(Supplier)-[:SUPPLIES]->(ComponentLot)-[:USED_IN]->(SubAssembly)-[:ASSEMBLED_INTO]->(FinishedUnit)` and `(Machine)-[:PRODUCED]->(ProductionBatch)-[:CONSUMED]->(ComponentLot)` | Multi-hop downstream recall blast-radius tracing for defective `Lot-409` (**Q3**) and Supplier-X batch lineage (**Q6**). |
| **4. Full-Text Search** | `MaintenanceLogs`, `QualityIncidentReports` | Hidden generated `TOKENLIST` columns (`log_notes_tokens`, `summary_tokens`) backed by `MaintenanceLogsSearchIdx` (partitioned by `plant_id`) and `QualityIncidentsSearchIdx` | Indexed tokenized search using `SEARCH(log_notes_tokens, ...)` instead of slow full-scan `LIKE '%...'` (**Q4**). |
| **5. Vector / Hybrid Search + In-DB ML** | `DefectRootCauseLibrary` + Remote ML Model `TextEmbeddingModel` | `embedding ARRAY<FLOAT64>(vector_length=>768)`, `DefectLibraryVectorIdx` (`COSINE`, `WHERE embedding IS NOT NULL`), `DefectLibrarySearchIdx`, and `CREATE MODEL TextEmbeddingModel` backed by Vertex AI `text-embedding-005` | Single-statement semantic search combining in-database `ML.PREDICT(MODEL TextEmbeddingModel, ...)` with `COSINE_DISTANCE` / `APPROX_COSINE_DISTANCE` (**Q5** & **Q6**). |

## Self-Paced Workshop Roadmap

> **Spanner → Knowledge Catalog Sync Timing:** Newly provisioned Spanner tables typically appear automatically in Knowledge Catalog (`@spanner`) within **1–5 minutes** (so you can usually complete Modules 0–6 in **one continuous session**). Property Graph entries (`SupplyChainGraph`) may take slightly longer, and Google Cloud's documented periodic sync window is **up to ~6 hours** with no manual sync trigger—run `./catalog/00_verify_spanner_sync.sh` after Module 1 to confirm readiness before starting Module 2.

| Step | Module | Focus |
| :--- | :--- | :--- |
| **Start Here** | [Module 0: Setup](./modules/00-setup/README.md) | Configure `.env`, provision Spanner Enterprise (`asia-southeast1`), seed multi-modal data (starts automatic `@spanner` sync), and deploy the Side-by-Side UI to GKE Autopilot behind an HTTP LoadBalancer. |
| **Baseline** | [Module 1: Baseline Agent](./modules/01-baseline-agent/README.md) | Watch the un-grounded Baseline ADK Agent probe raw DDL in the live UI and run `eval/run_benchmark.py --mode baseline`. |
| **Sync Check** | Verify `@spanner` (~1–5 min typical; up to 6h max) | Run `./catalog/00_verify_spanner_sync.sh` to confirm `@spanner` entries have landed. |
| **Discovery** | [Module 2: KC + `@spanner` Discovery](./modules/02-kc-spanner-discovery/README.md) | Inspect auto-harvested `@spanner` entries and complete the Multi-Modal Context Gap Audit. |
| **Semantic Layer** | [Module 3: Aspects, Custom Entry, Glossary & Links](./modules/03-aspects-glossary-links/README.md) | Create Custom Aspect Types, enrich `@spanner` tables & `SupplyChainGraph`, register `TextEmbeddingModel` as a Custom Entry, build the Manufacturing Glossary, and connect Entry Links. |
| **Context Set** | [Module 4: Knowledge Studio Context Set](./modules/04-knowledge-studio-context/README.md) | Curate the bounded `apexforge-mfg-context` Context Set with domain SOPs, golden SQL/GQL queries, and cross-document Entry Links in **Knowledge Studio**. |
| **Benchmark** | [Module 5: Grounded Agent & Before/After Benchmark](./modules/05-grounded-agent-benchmark/README.md) | Run Q1–Q6 side-by-side in the GKE Web UI and generate the automated Before vs. After Scorecard (`--mode compare`). |
| **Ops & Cleanup** | [Module 6: Production Ops & Cleanup](./modules/06-production-operations/README.md) | Review Knowledge Studio IAM boundaries, Spanner instance-move aspect export/import, and tear down workshop resources cleanly. |

## Quickstart
```bash
cp .env.example .env
# Edit .env with your GCP_PROJECT_ID, VPC_NAME, and GKE_SUBNET
source ./env.sh
./spanner/01_provision_spanner.sh
.venv/bin/python spanner/load_data.py
```

## Reset or Fast-Forward Populate Knowledge Catalog (Modules 3 & 4)
To delete **only** user-authored Knowledge Catalog & Knowledge Studio resources while keeping all auto-harvested `@spanner` metadata untouched (so you can walk through Modules 3 & 4 manually):
```bash
./scripts/reset_knowledge_catalog.sh --dry-run   # preview only (read-only)
./scripts/reset_knowledge_catalog.sh             # interactive reset (type RESET to confirm)
```

To **fast-forward / quickly recreate** all Module 3 & 4 custom resources (4 Aspect Types, 5 `@spanner` aspect attachments, Custom Entry `text-embedding-model`, Business Glossary + 5 terms, Knowledge Studio Context Set `apexforge-mfg-context` + 6 pages + golden queries + Entry Links):
```bash
./scripts/populate_knowledge_catalog.sh                  # populate Modules 3 & 4 (idempotent)
./scripts/populate_knowledge_catalog.sh --module3-only   # populate Module 3 only
./scripts/populate_knowledge_catalog.sh --module4-only   # populate Module 4 only
```

See [docs/workshop-plan.md](./docs/workshop-plan.md) and [docs/implementation-plan.md](./docs/implementation-plan.md) for the full architectural blueprints.
