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

## Self-Paced 2-Session Roadmap

> **Sync Timing Note:** Cloud Spanner automatically syncs technical metadata to Knowledge Catalog (`@spanner`) on a periodic **~6-hour cadence** (there is no manual ad-hoc sync trigger). Complete **Session 1 (Modules 0–1)** immediately, then resume **Session 2 (Modules 2–6)** after the sync checkpoint.

| Session | Module | Focus |
| :--- | :--- | :--- |
| **Session 1 (Immediate)** | [Module 0: Setup](./modules/00-setup/README.md) | Configure `.env`, provision Spanner Enterprise (`asia-southeast1`), seed multi-modal data (starts ~6h sync), and deploy the Side-by-Side UI to GKE Autopilot behind an HTTP LoadBalancer. |
| **Session 1 (Immediate)** | [Module 1: Baseline Agent](./modules/01-baseline-agent/README.md) | Watch the un-grounded Baseline ADK Agent struggle in the live UI and run `eval/run_benchmark.py --mode baseline`. |
| **⏳ Sync Checkpoint** | Wait ~6 hours | Run `./catalog/00_verify_spanner_sync.sh` to confirm `@spanner` entries have landed. |
| **Session 2 (Post-Sync)** | [Module 2: KC + `@spanner` Discovery](./modules/02-kc-spanner-discovery/README.md) | Inspect auto-harvested `@spanner` entries and complete the Multi-Modal Context Gap Audit. |
| **Session 2 (Post-Sync)** | [Module 3: Aspects, Custom Entry, Glossary & Links](./modules/03-aspects-glossary-links/README.md) | Create Custom Aspect Types, enrich `@spanner` tables & `SupplyChainGraph`, register `TextEmbeddingModel` as a Custom Entry, build the Manufacturing Glossary, and connect Entry Links in the UI. |
| **Session 2 (Post-Sync)** | [Module 4: Knowledge Studio Context Set](./modules/04-knowledge-studio-context/README.md) | Curate the bounded `apexforge-mfg-context` Context Set with domain SOPs and compile-checked golden queries in **Knowledge Studio**. |
| **Session 2 (Post-Sync)** | [Module 5: Grounded Agent & Before/After Benchmark](./modules/05-grounded-agent-benchmark/README.md) | Run Q1–Q6 side-by-side in the GKE Web UI and generate the automated Before vs. After Scorecard (`--mode compare`). |
| **Session 2 (Post-Sync)** | [Module 6: Production Ops & Cleanup](./modules/06-production-operations/README.md) | Review Knowledge Studio IAM boundaries, Spanner instance-move aspect export/import, and tear down workshop resources cleanly. |

## Quickstart
```bash
cp .env.example .env
# Edit .env with your GCP_PROJECT_ID, GCP_PROJECT_NUMBER, VPC_NAME, and GKE_SUBNET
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
