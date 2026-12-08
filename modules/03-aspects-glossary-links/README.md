# Module 3: Building the Semantic & Custom Multi-Modal Layer

**Estimated Time:** 45–60 minutes *(Hands-On in Knowledge Catalog Console + CLI)*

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

| Custom Resource | What It Is (Plain English) | Why You Must Create It in ApexForge | Where You Create It |
| :--- | :--- | :--- | :--- |
| **1. Custom Aspect Type** | A **reusable typed metadata schema** (strongly typed form with required fields and enums). Can be **`global`** or **regional** (`asia-southeast1`). | Unstructured descriptions are inconsistent. Typed schemas enforce exact fields (e.g., `authoritative_status` MUST be `AUTHORITATIVE`, `STAGING_DO_NOT_USE`, or `DEPRECATED`). | Console (**Metadata types → Aspect types > Custom**) or `gcloud` |
| **2. Custom Aspect** | A **filled-out instance of an Aspect Type** attached directly onto an existing Entry or Column (including auto-harvested `@spanner` entries!). | Annotates `@spanner` entries (`ProductionBatches`, `ProductionBatches_Staging`, `MaintenanceLogs`, `DefectRootCauseLibrary`, `SupplyChainGraph`) **without altering Spanner DDL**. | Console (**Discover → Search → entry → Details → Optional aspects**) |
| **3. Custom Entry Group** | A **regional container & IAM security boundary** (`asia-southeast1`) for custom entries you own. | `@spanner` is read-only and system-managed — you cannot add new entries inside `@spanner`. Non-harvested assets like `TextEmbeddingModel` need your own Custom Entry Group (`apexforge-multimodal-assets`). | Console (**Metadata types → Entry groups > Custom**) |
| **4. Custom Entry Type** | A **blueprint for a custom asset class** specifying its system (`CLOUD_SPANNER`) and **required Aspect Types**. | Requiring `multimodal-query-contract` on `spanner-remote-ml-model` guarantees every registered ML model documents its `ML.PREDICT` signature and vector metric. | Console (**Metadata types → Entry types > Custom**) |
| **5. Custom Entry** | A **first-class catalog card** for an asset that auto-harvesting does not discover. | Registers `TextEmbeddingModel` (`text-embedding-model`) so humans and AI agents can discover the in-database Vertex AI `text-embedding-005` model. | **API / CLI only** *(not supported in Console UI)* |
| **6. Business Glossary, Terms & Entry Links** | A **governed company dictionary** (`@dataplex`) + **typed semantic edges** (`synonym`, `definition`, `related`). | Maps `FPY` ↔ `First-Pass Yield` (`synonym`), binds `ProductionBatches.units_first_pass_ok` → `First-Pass Yield` (`definition`), and links `text-embedding-model` ↔ `DefectRootCauseLibrary` (`related`). | Glossary/Synonyms/Column links in Console; custom `related` links via API/CLI |

---

## 2. Step-by-Step Hands-On Lab

All copy-pasteable templates live under [`catalog/`](../../catalog/). Open **Google Cloud Console → Knowledge Catalog** in your target project (`$GCP_PROJECT_ID`).

---

### Step 1: Create the 4 Custom Aspect Types

**Why this comes first:** You must define the *schema blueprint* (Aspect Type) before you can attach it (Aspect) to any Spanner entry or reference it as a required aspect on a Custom Entry Type.

Notice we use **one `global` Aspect Type** (`data-stewardship`, usable across all regions) and **three regional Aspect Types** (`asia-southeast1`, matching our Spanner region).

#### Option A — Google Cloud Console UI:
1. In the left navigation menu, go to **Knowledge Catalog → Manage metadata → Metadata types**.
2. Click the **`Aspect types > Custom`** tab, and then click **`Create aspect type`**.
3. In the **Details** section, enter **Display name**, **Aspect type ID**, **Description**, and **Location** from the table below.
4. In the **Template** section, click **`Add field`** for each field defined in the corresponding JSON file under `catalog/aspect_types/` (enter **Name**, **Display name**, **Description**, **Type** such as `Text` or `Enum`, check **Is required** where marked `"required": true`, and click **`Done`**).
5. Click **`Save`**. Repeat for all 4 Aspect Types:

| # | Aspect Type ID | Display Name | Location | Field Definition File | Fields to Add |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `data-stewardship` | `Data Stewardship` | **`global`** | [`data-stewardship.json`](../../catalog/aspect_types/data-stewardship.json) | `authoritative_status` (Enum, required: `AUTHORITATIVE`, `STAGING_DO_NOT_USE`, `DEPRECATED`), `domain_owner` (Text, required), `business_domain` (Text), `caveat_notes` (Text) |
| 2 | `iot-json-schema` | `IoT JSON Telemetry Schema` | **`asia-southeast1`** | [`iot-json-schema.json`](../../catalog/aspect_types/iot-json-schema.json) | `json_column` (Text, required), `schema_paths` (Text, required), `engineering_units` (Text), `anomaly_thresholds` (Text) |
| 3 | `multimodal-query-contract` | `Multi-Modal Query Contract` | **`asia-southeast1`** | [`multimodal-query-contract.json`](../../catalog/aspect_types/multimodal-query-contract.json) | `modality` (Enum, required), `index_name` (Text), `required_sql_filter` (Text), `remote_model_name` (Text), `distance_metric` (Text), `recommended_pattern` (Text, required) |
| 4 | `property-graph-spec` | `Spanner Property Graph Spec` | **`asia-southeast1`** | [`property-graph-spec.json`](../../catalog/aspect_types/property-graph-spec.json) | `graph_name` (Text, required), `node_labels` (Text, required), `edge_directions` (Text, required), `recommended_hop_bounds` (Text), `gql_entry_pattern` (Text, required) |

#### Option B — Import the JSON Templates Directly via `gcloud` CLI (Faster & Typo-Free):
```bash
source ./env.sh
gcloud dataplex aspect-types create data-stewardship --project="${GCP_PROJECT_ID}" --location=global \
  --display-name="Data Stewardship" --metadata-template-file-name=catalog/aspect_types/data-stewardship.json
gcloud dataplex aspect-types create iot-json-schema --project="${GCP_PROJECT_ID}" --location="${KC_LOCATION}" \
  --display-name="IoT JSON Telemetry Schema" --metadata-template-file-name=catalog/aspect_types/iot-json-schema.json
gcloud dataplex aspect-types create multimodal-query-contract --project="${GCP_PROJECT_ID}" --location="${KC_LOCATION}" \
  --display-name="Multi-Modal Query Contract" --metadata-template-file-name=catalog/aspect_types/multimodal-query-contract.json
gcloud dataplex aspect-types create property-graph-spec --project="${GCP_PROJECT_ID}" --location="${KC_LOCATION}" \
  --display-name="Spanner Property Graph Spec" --metadata-template-file-name=catalog/aspect_types/property-graph-spec.json
```
Verify all 4 appear under **Knowledge Catalog → Manage metadata → Metadata types → `Aspect types > Custom`** (toggle **Show from all projects** off to see only your project).

---

### Step 2: Attach Custom Aspects to Auto-Harvested `@spanner` Entries

**Why this matters:** You enrich the **auto-harvested `@spanner` entries** in-place so analysts and MCP agents immediately see governance warnings, IoT JSON paths, index contracts, and GQL rules.

For each of the **5 entries** below:
1. Go to **Knowledge Catalog → Discover → Search**.
2. Under **Filters → Systems**, select **`Spanner`**, search **`apexforge`**, and click the target entry.
3. Click the **`Details`** tab → in the **`Aspects`** section under **`Optional aspects`**, click **`Add`**.
4. Search for and select the Aspect Type listed below, fill in the exact field values, and click **`Save`**.

#### 2A. `@spanner` Table: `ProductionBatches_Staging` *(Closes the Staging Trap!)*
- **Attach Aspect:** `Data Stewardship` (`data-stewardship`, `global`)
  - **`authoritative_status`:** `STAGING_DO_NOT_USE`
  - **`domain_owner`:** `mfg-data-eng@apexforge.example.com`
  - **`business_domain`:** `Production Yield`
  - **`caveat_notes`:** `DO NOT USE for KPIs or First-Pass Yield (FPY). Contains uncleaned/duplicate staging rows mixing rework and calibration runs. Query authoritative table ProductionBatches instead.`

#### 2B. `@spanner` Table: `ProductionBatches` *(Authoritative KPIs + IoT JSON + Interleaved Index)*
Attach **3 Optional Aspects** to `ProductionBatches`:
1. **`Data Stewardship`** (`data-stewardship`, `global`):
   - **`authoritative_status`:** `AUTHORITATIVE`
   - **`domain_owner`:** `mfg-ops-steward@apexforge.example.com`
   - **`business_domain`:** `Production Yield`
   - **`caveat_notes`:** `Authoritative shop-floor ledger. For First-Pass Yield (FPY), filter strictly to run_type='PRODUCTION' AND batch_status='COMPLETED' and compute ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2).`
2. **`IoT JSON Telemetry Schema`** (`iot-json-schema`, `asia-southeast1`):
   - **`json_column`:** `sensor_telemetry`
   - **`schema_paths`:** `$.spindle_metrics.vibration_peak_rms_mm_s (FLOAT64), $.spindle_metrics.rpm_avg (INT64), $.thermal_profile.bearing_temp_celsius (FLOAT64), $.plc_diagnostics.active_fault_codes (ARRAY<STRING>)`
   - **`engineering_units`:** `vibration: mm/s RMS; temperature: degrees Celsius; speed: RPM`
   - **`anomaly_thresholds`:** `High spindle vibration: CAST(JSON_VALUE(sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5; Over-temperature: > 85.0 C`
3. **`Multi-Modal Query Contract`** (`multimodal-query-contract`, `asia-southeast1`):
   - **`modality`:** `INTERLEAVED_INDEX`
   - **`index_name`:** `IdxBatchesByPlantCompleted`
   - **`required_sql_filter`:** `Filter by leading keys (plant_id, line_id) and use @{FORCE_INDEX=IdxBatchesByPlantCompleted} for latest-batch lookups; join interleaved child QualityInspections on all 4 keys (plant_id, line_id, work_order_id, batch_id).`
   - **`remote_model_name`:** `N/A`
   - **`distance_metric`:** `N/A`
   - **`recommended_pattern`:** `FROM ProductionBatches@{FORCE_INDEX=IdxBatchesByPlantCompleted} AS b LEFT JOIN QualityInspections AS i ON b.plant_id=i.plant_id AND b.line_id=i.line_id AND b.work_order_id=i.work_order_id AND b.batch_id=i.batch_id`

#### 2C. `@spanner` Table: `MaintenanceLogs` *(Closes the Full-Text Search `LIKE` Trap!)*
- **Attach Aspect:** `Multi-Modal Query Contract` (`multimodal-query-contract`, `asia-southeast1`)
  - **`modality`:** `FULL_TEXT_SEARCH`
  - **`index_name`:** `MaintenanceLogsSearchIdx`
  - **`required_sql_filter`:** `Use SEARCH(log_notes_tokens, '<terms>') on hidden TOKENLIST column log_notes_tokens.`
  - **`remote_model_name`:** `N/A`
  - **`distance_metric`:** `TOKENIZE_FULLTEXT / SCORE()`
  - **`recommended_pattern`:** `NEVER use LIKE '%...%' full scans. Always use SEARCH(m.log_notes_tokens, 'spindle bearing chatter') OR SEARCH(m.log_notes_tokens, 'thermal shutdown') joined to ProductionLines WHERE line_type='CNC_MILLING'.`

#### 2D. `@spanner` Table: `DefectRootCauseLibrary` *(Closes the Vector / In-DB ML Contract!)*
- **Attach Aspect:** `Multi-Modal Query Contract` (`multimodal-query-contract`, `asia-southeast1`)
  - **`modality`:** `HYBRID_FTS_VECTOR`
  - **`index_name`:** `DefectLibraryVectorIdx (ANN COSINE) & DefectLibrarySearchIdx (FTS)`
  - **`required_sql_filter`:** `WHERE embedding IS NOT NULL (mandatory for Vector Index)`
  - **`remote_model_name`:** `TextEmbeddingModel (INPUT: content STRING, task_type STRING='RETRIEVAL_QUERY' -> OUTPUT: embeddings.values ARRAY<FLOAT64>)`
  - **`distance_metric`:** `COSINE (COSINE_DISTANCE with inline ML.PREDICT; APPROX_COSINE_DISTANCE with constant/param vector)`
  - **`recommended_pattern`:** `WITH q AS (SELECT embeddings.values AS qvec FROM ML.PREDICT(MODEL TextEmbeddingModel, (SELECT '<query>' AS content, 'RETRIEVAL_QUERY' AS task_type))) SELECT ... COSINE_DISTANCE(d.embedding, q.qvec) AS dist FROM DefectRootCauseLibrary AS d, q WHERE d.embedding IS NOT NULL ORDER BY dist ASC LIMIT 5`

#### 2E. `@spanner` Graph Entry: `SupplyChainGraph` *(Enriches Auto-Harvested Property Graph!)*
- Search for **`SupplyChainGraph`** (Type: **`Graph`**) and attach:
- **Attach Aspect:** `Spanner Property Graph Spec` (`property-graph-spec`, `asia-southeast1`)
  - **`graph_name`:** `SupplyChainGraph`
  - **`node_labels`:** `Supplier(supplier_id), ComponentLot(lot_id), SubAssembly(subassembly_id), FinishedUnit(unit_serial), Machine(machine_id), ProductionBatch(plant_id, line_id, work_order_id, batch_id)`
  - **`edge_directions`:** `(Supplier)-[:SUPPLIES]->(ComponentLot)-[:USED_IN]->(SubAssembly)-[:ASSEMBLED_INTO]->(FinishedUnit); (Machine)-[:PRODUCED]->(ProductionBatch)-[:CONSUMED]->(ComponentLot)`
  - **`recommended_hop_bounds`:** `1 to 4 hops (always bound paths)`
  - **`gql_entry_pattern`:** `GRAPH SupplyChainGraph MATCH (l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit) RETURN DISTINCT u.unit_serial, u.customer_name, u.shipment_id ORDER BY u.unit_serial`

---

### Step 3: Register Non-Harvested `TextEmbeddingModel` as a Custom Entry & Link It

**Why this step is necessary:** Spanner's in-database Remote ML Model (`CREATE MODEL TextEmbeddingModel ... REMOTE`) is **not** auto-harvested into `@spanner`. Because `@spanner` is read-only, we create our own **Custom Entry Group** and **Custom Entry Type** in the Console, then register the **Custom Entry** and its **`related` Entry Link** via API/CLI.

Reference template: [`catalog/custom_entries/supply-chain-graph.md`](../../catalog/custom_entries/supply-chain-graph.md).

#### 3A. Create Custom Entry Group (`apexforge-multimodal-assets`) — Console UI
1. Go to **Knowledge Catalog → Manage metadata → Metadata types**.
2. Click the **`Entry groups > Custom`** tab, and then click **`Create`**.
3. In the **Create entry group** window, enter:
   - **Display name:** `ApexForge Multi-Modal Spanner Assets`
   - **Entry group ID:** `apexforge-multimodal-assets`
   - **Description:** `Custom container for non-auto-harvested Spanner multi-modal constructs (Remote ML Models such as TextEmbeddingModel).`
   - **Location:** `asia-southeast1` *(must match `@spanner` so regional Entry Links work)*
4. Click **`Save`**.

#### 3B. Create Custom Entry Type (`spanner-remote-ml-model`) — Console UI
1. On **Knowledge Catalog → Manage metadata → Metadata types**, click the **`Entry types > Custom`** tab, and then click **`Create`**.
2. In the **Create entry type** window, enter:
   - **Display name:** `Spanner Remote ML Model`
   - **Entry type ID:** `spanner-remote-ml-model`
   - **Description:** `Blueprint for Cloud Spanner CREATE MODEL remote ML models (e.g., Vertex AI embeddings).`
   - **System:** `CLOUD_SPANNER`
   - **Platform:** `Google Cloud`
   - **Location:** `asia-southeast1`
3. Under **Required aspect types**, click **`Choose aspect type`** → select **`Multi-Modal Query Contract`** (`multimodal-query-contract`) → click **`Select`**.
4. Click **`Save`**.

#### 3C & 3D. Create Custom Entry (`text-embedding-model`) & `related` Link — API / CLI

> [!NOTE]
> **Why CLI/API here?** Creating individual custom entries and custom `related` Entry Links is **not supported in the Google Cloud console UI** — Google Cloud Knowledge Catalog requires the API or CLI for custom entry ingestion.

Run this command to create `text-embedding-model` inside `apexforge-multimodal-assets` and wire its `related` Entry Link to `@spanner` `DefectRootCauseLibrary` (idempotent — it will skip resources you already created in the Console):
```bash
./scripts/populate_knowledge_catalog.sh --module3-only
```
Then **verify in Console**: go to **Knowledge Catalog → Discover → Search**, search **`TextEmbeddingModel`**, and open the entry to inspect its required `Multi-Modal Query Contract` aspect and link to `DefectRootCauseLibrary`! *(You can also view it under **Metadata types → Entry groups > Custom → `apexforge-multimodal-assets` → Sample entries**.)*

---

### Step 4: Create the Business Glossary & `synonym` / `definition` Entry Links

**Why this step is necessary:** Executives and shop-floor engineers speak in business terms (`"FPY"`, `"First-Pass Yield"`, `"Lot Genealogy"`, `"Critical Non-Conformance"`), not Spanner column names (`units_first_pass_ok`). A **Business Glossary** defines these terms once and links them directly to physical Spanner columns so definitions never drift.

Reference template: [`catalog/glossary/manufacturing-glossary.md`](../../catalog/glossary/manufacturing-glossary.md).

#### 4A. Create the Glossary (`apexforge-mfg-glossary`) — Console UI
1. Go to **Knowledge Catalog → Manage metadata → Glossaries**.
2. Click **`Create business glossary`**.
3. Enter:
   - **Name:** `ApexForge Manufacturing Glossary` *(set Glossary ID to `apexforge-mfg-glossary` if editing ID)*
   - **Location:** `asia-southeast1`
4. Click **`Create`**, then optionally click **`Edit`** next to **Description** to add `Authoritative manufacturing KPIs, yield formulas, and traceability vocabulary.` and click **`Save`**.

#### 4B. Add the 5 Manufacturing Terms — Console UI
Select **`ApexForge Manufacturing Glossary`** and click **`Create term`** for each row below (click **`Create`**, then click **`Edit`** next to **Description** → paste the description → click **`Save`**):

| Term Name | Description (Copy-Paste) |
| :--- | :--- |
| `First-Pass Yield` | `Percentage of units passing inspection on the first pass without rework or scrap. Formula: ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2) from authoritative ProductionBatches WHERE run_type='PRODUCTION' AND batch_status='COMPLETED'. Never query ProductionBatches_Staging.` |
| `FPY` | `Standard abbreviation (synonym) for First-Pass Yield.` |
| `Lot Genealogy` | `End-to-end BOM and component lot traceability from Supplier -> ComponentLot -> SubAssembly -> FinishedUnit in SupplyChainGraph.` |
| `Scrap Rate` | `Percentage of produced units scrapped after failing inspection: ROUND(SAFE_DIVIDE(SUM(units_scrapped), SUM(units_produced)) * 100.0, 2) from ProductionBatches WHERE run_type='PRODUCTION' AND batch_status='COMPLETED'.` |
| `Critical Non-Conformance` | `Manufacturing defect or machine telemetry anomaly: spindle vibration > 4.5 mm/s RMS ($.spindle_metrics.vibration_peak_rms_mm_s), bearing temp > 85 C, or CRITICAL maintenance logs.` |

#### 4C. Wire `synonym` and `definition` Entry Links — Console UI
1. **Create `synonym` link (`FPY` ↔ `First-Pass Yield`):**
   - On **Knowledge Catalog → Manage metadata → Glossaries**, expand **`ApexForge Manufacturing Glossary`** and click **`FPY`**.
   - Click **`Edit`** next to **`Synonym terms`**.
   - Search for and select **`First-Pass Yield`** (links immediately), then click **`Close`**.
2. **Create `definition` link (`ProductionBatches.units_first_pass_ok` → `First-Pass Yield`):**
   - Go to **Knowledge Catalog → Discover → Search**, filter **Systems → `Spanner`**, search **`apexforge`**, and open **`ProductionBatches`**.
   - Click the **`Schema`** tab, select the **`units_first_pass_ok`** column, and click **`Add business term`**.
   - Search for and select **`First-Pass Yield`**, then click **`Close`**.

---

## 3. Module 3 Verification Checkpoint

Run the read-only dry-run scanner to confirm all of your Module 3 custom resources are live while `@spanner` auto-harvested entries remain intact:
```bash
./scripts/reset_knowledge_catalog.sh --dry-run
```
Confirm you see:
- **5 `@spanner` entries** with custom aspects attached (`ProductionBatches_Staging`, `ProductionBatches`, `MaintenanceLogs`, `DefectRootCauseLibrary`, `SupplyChainGraph`)
- **4 Custom Aspect Types** (`data-stewardship` in `global`; `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec` in `asia-southeast1`)
- **1 Custom Entry Group** (`apexforge-multimodal-assets`), **1 Custom Entry Type** (`spanner-remote-ml-model`), **1 Custom Entry** (`text-embedding-model`) + **`related` Entry Link**
- **1 Business Glossary** (`apexforge-mfg-glossary`) with your 5 manufacturing terms and `synonym`/`definition` links

---

⬅️ **Previous:** [Module 2: Knowledge Catalog 101 & `@spanner` Discovery](../02-kc-spanner-discovery/README.md) · 🏠 [Workshop Home](../../README.md) · ➡️ **Next:** [Module 4: Curating an Agent-Ready Context Set in Knowledge Studio](../04-knowledge-studio-context/README.md)
