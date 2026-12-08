# Module 3: Building the Semantic & Custom Multi-Modal Layer

**Estimated Time:** 45–60 minutes *(Session 2 — Hands-On in Knowledge Catalog UI)*

> [!TIP]
> **Reset or Fast-Forward Options:**
> - **Clean slate (preserve `@spanner` auto-harvested metadata only):**
>   ```bash
>   ./scripts/reset_knowledge_catalog.sh --dry-run   # preview only
>   ./scripts/reset_knowledge_catalog.sh             # interactive reset (type RESET to confirm)
>   ```
> - **Fast-forward (short on time or recreating after a reset):** Run `./scripts/populate_knowledge_catalog.sh --module3-only` (or without flags for Modules 3 + 4) to create all custom resources automatically via API.

---

## 1. Why Do We Need Custom Resources in Knowledge Catalog?

In **Module 2**, you saw that Cloud Spanner automatically populates the `@spanner` Entry Group with raw physical metadata (tables, columns, primary keys, and basic graph table mappings). However, **raw physical metadata cannot answer five critical questions an AI agent (or human engineer) faces on a multi-modal Spanner database**:

1. *Which table is authoritative vs. an uncleaned staging trap?* (`ProductionBatches` vs. `ProductionBatches_Staging`)
2. *What keys live inside an opaque `JSON` column, and what values mean an anomaly?* (`sensor_telemetry` → `$.spindle_metrics.vibration_peak_rms_mm_s > 4.5`)
3. *Which Search Index, Vector Index, or GQL edge labels must be used so queries don't fall back to slow `TableScan` or `LIKE '%...'`?*
4. *What non-harvested Spanner objects exist in the database?* (`TextEmbeddingModel` — Spanner `CREATE MODEL` remote ML models are **never** auto-harvested into `@spanner`!)
5. *What do business acronyms like **"First-Pass Yield (FPY)"** or **"Lot Genealogy"** mean mathematically in SQL?*

Knowledge Catalog solves these five gaps through **six custom resource types**. Here is what each one is and **why** you are creating it in this lab:

| Custom Resource | What It Is (Plain English) | Why You Must Create It in ApexForge |
| :--- | :--- | :--- |
| **1. Custom Aspect Type** | A **reusable typed metadata schema** (like a strongly typed form with required fields and dropdown enums). Can be scoped **`global`** (usable across all regions) or **regional** (`asia-southeast1`). | Unstructured text notes are inconsistent and hard to govern. Typed schemas enforce exact fields (e.g., `authoritative_status` MUST be one of `AUTHORITATIVE`, `STAGING_DO_NOT_USE`, `DEPRECATED`) across your whole organization. |
| **2. Custom Aspect** | A **filled-out instance of an Aspect Type** attached directly onto an existing catalog Entry (including auto-harvested `@spanner` tables and graphs!). | Lets you annotate `@spanner` entries (`ProductionBatches`, `ProductionBatches_Staging`, `MaintenanceLogs`, `DefectRootCauseLibrary`, `SupplyChainGraph`) with governance tags, JSON paths, index contracts, and GQL rules **without altering a single line of Spanner DDL**. |
| **3. Custom Entry Group** | A **regional folder & IAM security boundary** (`asia-southeast1`) that holds custom catalog entries you own. | The `@spanner` Entry Group is read-only and system-managed — Google Cloud does not allow users to create new entries inside `@spanner`. To catalog non-harvested Spanner assets like `TextEmbeddingModel`, you must create your own Custom Entry Group (`apexforge-multimodal-assets`). |
| **4. Custom Entry Type** | A **blueprint for a custom asset class** that specifies its system (`CLOUD_SPANNER`) and **required Aspect Types**. | Creating `spanner-remote-ml-model` with required aspect `multimodal-query-contract` guarantees that every remote ML model registered in your catalog documents its `ML.PREDICT` input/output contract and vector metric. |
| **5. Custom Entry** | A **first-class catalog card** representing an asset that auto-harvesting does not discover. | Registers `TextEmbeddingModel` (`text-embedding-model`) inside `apexforge-multimodal-assets` so both humans and AI agents can discover the in-database Vertex AI `text-embedding-005` model and its `ML.PREDICT` syntax. |
| **6. Business Glossary, Terms & Entry Links** | A **governed company dictionary** (`@dataplex`) + **typed semantic edges** (`synonym`, `definition`, `related`) connecting business vocabulary to physical Spanner tables/columns and custom entries. | Eliminates business-term ambiguity: links `FPY` ↔ `First-Pass Yield` (`synonym`), binds `ProductionBatches.units_first_pass_ok` → `First-Pass Yield` (`definition`), and links `text-embedding-model` ↔ `DefectRootCauseLibrary` (`related`). |

---

## 2. Step-by-Step Hands-On Lab

All copy-pasteable templates live under [`catalog/`](../../catalog/). Open **Google Cloud Console → Knowledge Catalog** (under Analytics / Dataplex Universal Catalog) in your target project (`$GCP_PROJECT_ID`).

---

### Step 1: Create the 4 Custom Aspect Types

**Why this comes first:** You must define the *form blueprint* (Aspect Type) before you can fill it out and attach it (Aspect) to any Spanner entry or require it in a Custom Entry Type.

Notice we intentionally use **one `global` Aspect Type** (`data-stewardship`, which applies to tables in *any* region) and **three regional Aspect Types** (`asia-southeast1`, matching our Spanner database region).

#### How to create each Aspect Type in Google Cloud Console:
1. In the left navigation menu, go to **Knowledge Catalog → Manage metadata → Aspect types**.
2. Click **+ Create aspect type**.
3. Fill in the **Display name**, **Aspect type ID**, **Location**, and **Description** from the table below.
4. Under **Template / Schema**, click **Edit as JSON** (or add fields via the UI builder) and paste the `metadataTemplate` fields from the corresponding file under `catalog/aspect_types/`:

| # | Aspect Type ID | Display Name | Location | Template File | Purpose |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `data-stewardship` | `Data Stewardship` | **`global`** | [`catalog/aspect_types/data-stewardship.json`](../../catalog/aspect_types/data-stewardship.json) | Marks entries as `AUTHORITATIVE` vs. `STAGING_DO_NOT_USE` with owner and KPI caveat notes. |
| 2 | `iot-json-schema` | `IoT JSON Telemetry Schema` | **`asia-southeast1`** | [`catalog/aspect_types/iot-json-schema.json`](../../catalog/aspect_types/iot-json-schema.json) | Documents nested JSON paths, units, and anomaly thresholds inside `sensor_telemetry`. |
| 3 | `multimodal-query-contract` | `Multi-Modal Query Contract` | **`asia-southeast1`** | [`catalog/aspect_types/multimodal-query-contract.json`](../../catalog/aspect_types/multimodal-query-contract.json) | Documents required Search Indexes, Vector Indexes, `WHERE` predicates, remote ML models, and anti-patterns. |
| 4 | `property-graph-spec` | `Spanner Property Graph Spec` | **`asia-southeast1`** | [`catalog/aspect_types/property-graph-spec.json`](../../catalog/aspect_types/property-graph-spec.json) | Documents `SupplyChainGraph` GQL node labels, directed edges, hop bounds, and recall pattern. |

5. Click **Create** for each of the 4 Aspect Types.

<details>
<summary>Optional: Verify all 4 Aspect Types via CLI</summary>

```bash
source ./env.sh
gcloud dataplex aspect-types list --project="${GCP_PROJECT_ID}" --location=global --filter="name:data-stewardship"
gcloud dataplex aspect-types list --project="${GCP_PROJECT_ID}" --location="${KC_LOCATION}"
```
</details>

---

### Step 2: Attach Custom Aspects to Auto-Harvested `@spanner` Entries

**Why this matters:** Here you enrich the **auto-harvested `@spanner` entries** in-place so anyone (or any MCP agent) inspecting those Spanner tables or graphs immediately sees the business rules and multi-modal query contracts.

For each of the **5 entries** below:
1. Go to **Knowledge Catalog → Search**, filter by **System: Cloud Spanner**, and open the target entry inside `apexforge_db`.
2. Open the **Details** (or **Aspects**) tab → click **+ Add** (under **Optional aspects**).
3. Select the Aspect Type listed below, paste the exact field values, and click **Save**.

#### 2A. `@spanner` Table: `ProductionBatches_Staging` *(Closes the Staging Trap!)*
- **Attach Aspect:** `data-stewardship` (`global`)
  - **`authoritative_status`:** `STAGING_DO_NOT_USE`
  - **`domain_owner`:** `mfg-data-eng@apexforge.example.com`
  - **`business_domain`:** `Production Yield`
  - **`caveat_notes`:** `DO NOT USE for KPIs or First-Pass Yield (FPY). Contains uncleaned/duplicate staging rows mixing rework and calibration runs. Query authoritative table ProductionBatches instead.`

#### 2B. `@spanner` Table: `ProductionBatches` *(Authoritative KPIs + IoT JSON + Interleaved Index)*
Attach **3 Custom Aspects** to `ProductionBatches`:
1. **`data-stewardship`** (`global`):
   - **`authoritative_status`:** `AUTHORITATIVE`
   - **`domain_owner`:** `mfg-ops-steward@apexforge.example.com`
   - **`business_domain`:** `Production Yield`
   - **`caveat_notes`:** `Authoritative shop-floor ledger. For First-Pass Yield (FPY), filter strictly to run_type='PRODUCTION' AND batch_status='COMPLETED' and compute ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2).`
2. **`iot-json-schema`** (`asia-southeast1`):
   - **`json_column`:** `sensor_telemetry`
   - **`schema_paths`:** `$.spindle_metrics.vibration_peak_rms_mm_s (FLOAT64), $.spindle_metrics.rpm_avg (INT64), $.thermal_profile.bearing_temp_celsius (FLOAT64), $.plc_diagnostics.active_fault_codes (ARRAY<STRING>)`
   - **`engineering_units`:** `vibration: mm/s RMS; temperature: degrees Celsius; speed: RPM`
   - **`anomaly_thresholds`:** `High spindle vibration: CAST(JSON_VALUE(sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5; Over-temperature: > 85.0 C`
3. **`multimodal-query-contract`** (`asia-southeast1`):
   - **`modality`:** `INTERLEAVED_INDEX`
   - **`index_name`:** `IdxBatchesByPlantCompleted`
   - **`required_sql_filter`:** `Filter by leading keys (plant_id, line_id) and use @{FORCE_INDEX=IdxBatchesByPlantCompleted} for latest-batch lookups; join interleaved child QualityInspections on all 4 keys (plant_id, line_id, work_order_id, batch_id).`
   - **`remote_model_name`:** `N/A`
   - **`distance_metric`:** `N/A`
   - **`recommended_pattern`:** `FROM ProductionBatches@{FORCE_INDEX=IdxBatchesByPlantCompleted} AS b LEFT JOIN QualityInspections AS i ON b.plant_id=i.plant_id AND b.line_id=i.line_id AND b.work_order_id=i.work_order_id AND b.batch_id=i.batch_id`

#### 2C. `@spanner` Table: `MaintenanceLogs` *(Closes the Full-Text Search `LIKE` Trap!)*
- **Attach Aspect:** `multimodal-query-contract` (`asia-southeast1`)
  - **`modality`:** `FULL_TEXT_SEARCH`
  - **`index_name`:** `MaintenanceLogsSearchIdx`
  - **`required_sql_filter`:** `Use SEARCH(log_notes_tokens, '<terms>') on hidden TOKENLIST column log_notes_tokens.`
  - **`remote_model_name`:** `N/A`
  - **`distance_metric`:** `TOKENIZE_FULLTEXT / SCORE()`
  - **`recommended_pattern`:** `NEVER use LIKE '%...%' full scans. Always use SEARCH(m.log_notes_tokens, 'spindle bearing chatter') OR SEARCH(m.log_notes_tokens, 'thermal shutdown') joined to ProductionLines WHERE line_type='CNC_MILLING'.`

#### 2D. `@spanner` Table: `DefectRootCauseLibrary` *(Closes the Vector / In-DB ML Contract!)*
- **Attach Aspect:** `multimodal-query-contract` (`asia-southeast1`)
  - **`modality`:** `HYBRID_FTS_VECTOR`
  - **`index_name`:** `DefectLibraryVectorIdx (ANN COSINE) & DefectLibrarySearchIdx (FTS)`
  - **`required_sql_filter`:** `WHERE embedding IS NOT NULL (mandatory for Vector Index)`
  - **`remote_model_name`:** `TextEmbeddingModel (INPUT: content STRING, task_type STRING='RETRIEVAL_QUERY' -> OUTPUT: embeddings.values ARRAY<FLOAT64>)`
  - **`distance_metric`:** `COSINE (COSINE_DISTANCE with inline ML.PREDICT; APPROX_COSINE_DISTANCE with constant/param vector)`
  - **`recommended_pattern`:** `WITH q AS (SELECT embeddings.values AS qvec FROM ML.PREDICT(MODEL TextEmbeddingModel, (SELECT '<query>' AS content, 'RETRIEVAL_QUERY' AS task_type))) SELECT ... COSINE_DISTANCE(d.embedding, q.qvec) AS dist FROM DefectRootCauseLibrary AS d, q WHERE d.embedding IS NOT NULL ORDER BY dist ASC LIMIT 5`

#### 2E. `@spanner` Graph Entry: `SupplyChainGraph` *(Enriches Auto-Harvested Property Graph!)*
- **Why:** `@spanner` already auto-harvests `SupplyChainGraph` (`cloud-spanner-graph`) with raw node/edge table names, so we enrich it directly with GQL edge labels, directionality, and hop bounds!
- **Attach Aspect:** `property-graph-spec` (`asia-southeast1`)
  - **`graph_name`:** `SupplyChainGraph`
  - **`node_labels`:** `Supplier(supplier_id), ComponentLot(lot_id), SubAssembly(subassembly_id), FinishedUnit(unit_serial), Machine(machine_id), ProductionBatch(plant_id, line_id, work_order_id, batch_id)`
  - **`edge_directions`:** `(Supplier)-[:SUPPLIES]->(ComponentLot)-[:USED_IN]->(SubAssembly)-[:ASSEMBLED_INTO]->(FinishedUnit); (Machine)-[:PRODUCED]->(ProductionBatch)-[:CONSUMED]->(ComponentLot)`
  - **`recommended_hop_bounds`:** `1 to 4 hops (always bound paths)`
  - **`gql_entry_pattern`:** `GRAPH SupplyChainGraph MATCH (l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit) RETURN DISTINCT u.unit_serial, u.customer_name, u.shipment_id ORDER BY u.unit_serial`

---

### Step 3: Register Non-Harvested `TextEmbeddingModel` as a Custom Entry & Link It

**Why this step is necessary:** In **Module 2**, you confirmed that Spanner's in-database Remote ML Model (`CREATE MODEL TextEmbeddingModel ... REMOTE`) is **not** auto-harvested into `@spanner`. Because `@spanner` is read-only, we create our own **Custom Entry Group**, **Custom Entry Type**, and **Custom Entry**, then wire a **`related` Entry Link** connecting `text-embedding-model` to `@spanner` `DefectRootCauseLibrary`.

Reference template: [`catalog/custom_entries/supply-chain-graph.md`](../../catalog/custom_entries/supply-chain-graph.md).

#### 3A. Create Custom Entry Group (`apexforge-multimodal-assets`)
1. Go to **Knowledge Catalog → Manage metadata → Entry groups** → click **+ Create entry group**.
2. Enter:
   - **Display name:** `ApexForge Multi-Modal Spanner Assets`
   - **Entry group ID:** `apexforge-multimodal-assets`
   - **Location:** `asia-southeast1` *(MUST match `@spanner` so regional Entry Links work!)*
   - **Description:** `Custom container for non-auto-harvested Spanner multi-modal constructs (Remote ML Models such as TextEmbeddingModel).`
3. Click **Create**.

#### 3B. Create Custom Entry Type (`spanner-remote-ml-model`)
1. Go to **Knowledge Catalog → Manage metadata → Entry types** → click **+ Create entry type**.
2. Enter:
   - **Display name:** `Spanner Remote ML Model`
   - **Entry type ID:** `spanner-remote-ml-model`
   - **Location:** `asia-southeast1`
   - **Platform:** `Google Cloud`
   - **System:** `CLOUD_SPANNER`
   - **Required aspects:** Select **`multimodal-query-contract`** (`asia-southeast1`)
3. Click **Create**.

#### 3C. Create Custom Entry (`text-embedding-model`)
1. Open **Entry groups → `apexforge-multimodal-assets`** → click **+ Create entry** (or use `gcloud`/API if the Console UI hides custom entry creation in your project).
2. Enter:
   - **Entry ID:** `text-embedding-model`
   - **Display name:** `TextEmbeddingModel (Spanner Remote Vertex AI Model)`
   - **Entry type:** `spanner-remote-ml-model` (`asia-southeast1`)
   - **Fully qualified name:** `custom:spanner:<GCP_PROJECT_ID>.apexforge-mfg-instance.apexforge_db.TextEmbeddingModel`
   - **Description:** `In-database Cloud Spanner CREATE MODEL backed by Vertex AI text-embedding-005 (asia-southeast1, 768 dims) used for semantic vector search on DefectRootCauseLibrary.`
   - **Required Aspect (`multimodal-query-contract`):**
     - `modality`: `VECTOR_ANN`
     - `index_name`: `DefectLibraryVectorIdx`
     - `required_sql_filter`: `WHERE embedding IS NOT NULL`
     - `remote_model_name`: `TextEmbeddingModel`
     - `distance_metric`: `COSINE (768-dim FLOAT64)`
     - `recommended_pattern`: `ML.PREDICT(MODEL TextEmbeddingModel, (SELECT '<text>' AS content, 'RETRIEVAL_QUERY' AS task_type)) -> embeddings.values`
3. Click **Create**.

#### 3D. Create a `related` Entry Link (`text-embedding-model` ↔ `DefectRootCauseLibrary`)
- **Why:** Entry Links build the **Active Context Graph**. Linking `text-embedding-model` to `@spanner` `DefectRootCauseLibrary` lets anyone (or an agent) viewing the defect library discover which ML model generates its 768-dim query vectors.
- Open **`text-embedding-model`** → **Entry links / Related entries** → click **+ Add link**:
  - **Link type:** `related` (`projects/dataplex-types/locations/global/entryLinkTypes/related`)
  - **Target entry:** `@spanner` → `apexforge_db` → `DefectRootCauseLibrary`
  - Save the link.

---

### Step 4: Create the Business Glossary & `synonym` / `definition` Entry Links

**Why this step is necessary:** Executives and shop-floor engineers speak in business terms (`"FPY"`, `"First-Pass Yield"`, `"Lot Genealogy"`, `"Critical Non-Conformance"`), not Spanner column names (`units_first_pass_ok`). A **Business Glossary** defines these terms once and binds them directly to physical Spanner columns so definitions never drift across teams or AI agents.

Reference template: [`catalog/glossary/manufacturing-glossary.md`](../../catalog/glossary/manufacturing-glossary.md).

#### 4A. Create the Glossary (`apexforge-mfg-glossary`)
1. Go to **Knowledge Catalog → Manage metadata → Glossaries** → click **+ Create glossary**.
2. Enter:
   - **Display name:** `ApexForge Manufacturing Glossary`
   - **Glossary ID:** `apexforge-mfg-glossary`
   - **Location:** `asia-southeast1`
   - **Description:** `Authoritative manufacturing KPIs, yield formulas, and traceability vocabulary.`
3. Click **Create**.

#### 4B. Add the 5 Manufacturing Terms
Open **`ApexForge Manufacturing Glossary`** and click **+ Create term** for each row:

| Term ID | Display Name | Description (Copy-Paste) |
| :--- | :--- | :--- |
| `first-pass-yield` | `First-Pass Yield` | `Percentage of units passing inspection on the first pass without rework or scrap. Formula: ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2) from authoritative ProductionBatches WHERE run_type='PRODUCTION' AND batch_status='COMPLETED'. Never query ProductionBatches_Staging.` |
| `fpy` | `FPY` | `Standard abbreviation (synonym) for First-Pass Yield.` |
| `lot-genealogy` | `Lot Genealogy` | `End-to-end BOM and component lot traceability from Supplier -> ComponentLot -> SubAssembly -> FinishedUnit in SupplyChainGraph.` |
| `scrap-rate` | `Scrap Rate` | `Percentage of produced units scrapped after failing inspection: ROUND(SAFE_DIVIDE(SUM(units_scrapped), SUM(units_produced)) * 100.0, 2) from ProductionBatches WHERE run_type='PRODUCTION' AND batch_status='COMPLETED'.` |
| `critical-non-conformance` | `Critical Non-Conformance` | `Manufacturing defect or machine telemetry anomaly: spindle vibration > 4.5 mm/s RMS ($.spindle_metrics.vibration_peak_rms_mm_s), bearing temp > 85 C, or CRITICAL maintenance logs.` |

#### 4C. Wire `synonym` and `definition` Entry Links
1. Open the **`FPY`** term → **Synonyms / Related terms** → link **`First-Pass Yield`** as a **`synonym`** (`FPY ↔ First-Pass Yield`).
2. Open **`@spanner` → `ProductionBatches` → Schema tab** → select the **`units_first_pass_ok`** column → click **Attach glossary term** → select **`First-Pass Yield`** (this creates a **`definition`** Entry Link binding the business KPI directly to the physical column).

---

## 3. Module 3 Verification Checkpoint

Run the read-only dry-run scanner to confirm all of your custom Module 3 resources are live and properly attached (while `@spanner` entries remain preserved):
```bash
./scripts/reset_knowledge_catalog.sh --dry-run
```
Verify you see:
- **5 `@spanner` entries** with custom aspects attached (`ProductionBatches_Staging`, `ProductionBatches`, `MaintenanceLogs`, `DefectRootCauseLibrary`, `SupplyChainGraph`)
- **4 Custom Aspect Types** (`data-stewardship` in `global`; `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec` in `asia-southeast1`)
- **1 Custom Entry Group** (`apexforge-multimodal-assets`), **1 Custom Entry Type** (`spanner-remote-ml-model`), **1 Custom Entry** (`text-embedding-model`) + **`related` Entry Link**
- **1 Business Glossary** (`apexforge-mfg-glossary`) with your manufacturing terms

➡️ **Next:** [Module 4: Curating an Agent-Ready Context Set in Knowledge Studio](../04-knowledge-studio-context/README.md)
