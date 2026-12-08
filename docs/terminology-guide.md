# Knowledge Catalog Terminology Guide (Demystified for Spanner Teams)

Google Cloud **Knowledge Catalog** (formerly *Dataplex Universal Catalog*) turns passive database metadata into an **Active Context Graph** for AI agents. Because the official terminology can feel abstract at first, this guide maps every concept to a plain-English analogy and its exact role in the **ApexForge Precision Manufacturing** Spanner database.

## 1. Quick-Reference Translation Table

| Term | Plain-English Analogy | System-Managed (Built-In) | Custom (User-Authored) | Concrete ApexForge Spanner Example |
| :--- | :--- | :--- | :--- | :--- |
| **Entry** | A **Catalog Card** for one asset or document | Spanner Instances, Databases, Tables, Views, Property Graphs (`@spanner`) | Custom Entries (`TextEmbeddingModel`), Glossary Terms, Context Set docs | `ProductionBatches` & `SupplyChainGraph` (system entries) & `text-embedding-model` (custom entry) |
| **Entry Group** | A **Filing Cabinet & IAM Folder** in a region | `@spanner`, `@dataplex` | Custom groups (`apexforge-multimodal-assets`) & **Context Sets** (`apexforge-mfg-context`) | Regional security boundary controlling who can read or edit entries |
| **Entry Type** | A **Card Blueprint** enforcing mandatory Aspects | Spanner table, database, view, `cloud-spanner-graph` types | `spanner-remote-ml-model` | Guarantees every cataloged Spanner Remote ML Model entry carries `multimodal-query-contract` |
| **Aspect Type** | A **Reusable Typed Form / Schema** | `schema`, `overview`, `contacts`, `queries`, `graph-schema` | `data-stewardship` (global), `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec` | Defines exact fields, enums, and required validation rules |
| **Aspect** | A **Filled-Out Sticky Note** attached to an Entry or Column | Auto-populated column types, PKs, nullability, graph node/edge table mappings | Attached by stewards or Knowledge Studio | Marks `ProductionBatches_Staging` as `STAGING_DO_NOT_USE`; enriches `SupplyChainGraph` with GQL edge labels & hop bounds; documents `sensor_telemetry` JSON paths |
| **Entry Link Type** | A **Connector Rule** (directional vs. symmetric) | `definition`, `synonym`, `related`, `reference`, `schema-join` | Custom directional link types (if needed) | Defines how two entries relate semantically |
| **Entry Link** | The **Actual Thread / Edge** connecting two entries | Instantiated from System or Custom link types | Links assets across `@spanner`, `@dataplex`, custom groups, and Context Sets | `text-embedding-model` ↔ `DefectRootCauseLibrary` (`related`); `FPY` ↔ `First-Pass Yield` (`synonym`); Context Set → `@spanner` (`reference`) |
| **Business Glossary** | The **Company Dictionary** (`@dataplex`) | System entry group `@dataplex` | Glossaries, Categories, Terms | Authoritative formula for **First-Pass Yield (FPY)** |
| **Context Set** | A **Bounded Mission Dossier** for AI agents | Entry Group of `type="context-set"` | Curated in **Knowledge Studio** | `apexforge-mfg-context`: progressive-disclosure router, SOP docs, Table/Graph Context & golden SQL/GQL |
| **Active Context Graph** | The **Living Knowledge Web** | Unifies Entries + Aspects + Links + Context Sets | Explored visually in Knowledge Studio & queried via Managed MCP | Lets the ADK agent resolve business meaning → exact Spanner modality & index in 1–2 calls |

## 2. Four Common Confusions Cleared Up

1. **Why do APIs and MCP URLs still say `dataplex`?**
   Knowledge Catalog evolved from Dataplex Universal Catalog. While the product UI is **Knowledge Catalog** and **Knowledge Studio**, APIs (`dataplex.googleapis.com`), the Managed MCP server (`https://dataplex.googleapis.com/mcp`), IAM roles (`roles/dataplex.*`), and `gcloud dataplex` commands keep the `dataplex` namespace for backward compatibility.
2. **Global vs. Regional Aspect Types:**
   - **Global** Aspect Types (like `data-stewardship`) can be attached to entries in *any* region.
   - **Regional** Aspect Types (like `iot-json-schema` in `asia-southeast1`) keep metadata schemas confined to a specific region and attach only to entries in that region.
3. **Where can Custom Aspect Types attach?**
   Custom Aspect Types attach to **Entries** and **Schema Columns**—not to Entry Links (which support specific built-in system aspect types).
4. **Why create a Context Set if `@spanner` already has Aspects?**
   Enterprise catalogs hold thousands of tables across many projects. A **Context Set** (`type="context-set"`) gives your AI agent a bounded, progressive-disclosure container (`agents` router → concept SOPs → Table/Graph Context + compile-checked golden queries in the `queries` aspect) so the agent gets high-signal grounding in minimal tokens without catalog noise.

---

🏠 [Back to Workshop Home](../README.md)
