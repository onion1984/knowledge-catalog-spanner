# Module 3: Building the Semantic & Custom Multi-Modal Layer

**Estimated Time:** 45 minutes *(Session 2 — Pure UI Templates under `catalog/`)*

## Objectives
Close every gap found in Module 2 by authoring **Custom Aspect Types**, **Aspects**, a **Custom Entry Group / Entry Type / Entry** for `SupplyChainGraph`, a **Business Glossary**, and **Entry Links** in the Knowledge Catalog UI.

## Step 1: Create Custom Aspect Types (Knowledge Catalog → Aspect Types)
Use the copy-pasteable templates under `catalog/aspect_types/`:
1. **`data-stewardship`** *(Location: `global`)* — from [catalog/aspect_types/data-stewardship.json](../../catalog/aspect_types/data-stewardship.json)
2. **`iot-json-schema`** *(Location: `asia-southeast1`)* — from [catalog/aspect_types/iot-json-schema.json](../../catalog/aspect_types/iot-json-schema.json)
3. **`multimodal-query-contract`** *(Location: `asia-southeast1`)* — from [catalog/aspect_types/multimodal-query-contract.json](../../catalog/aspect_types/multimodal-query-contract.json)
4. **`property-graph-spec`** *(Location: `asia-southeast1`)* — from [catalog/aspect_types/property-graph-spec.json](../../catalog/aspect_types/property-graph-spec.json)

Attach Aspects to `@spanner` entries in the UI:
- **`ProductionBatches_Staging`:** attach `data-stewardship` with `authoritative_status = STAGING_DO_NOT_USE`.
- **`ProductionBatches`:** attach `data-stewardship` (`AUTHORITATIVE`) + `iot-json-schema` documenting `$.spindle_metrics.vibration_peak_rms_mm_s` (`> 4.5 mm/s`), `$.thermal_profile.bearing_temp_celsius` (`> 85.0 °C`), and `$.plc_diagnostics.active_fault_codes`.
- **`MaintenanceLogs`:** attach `multimodal-query-contract` (`FULL_TEXT_SEARCH`, `MaintenanceLogsSearchIdx`, `SEARCH(log_notes_tokens, ...)`, avoid `LIKE`).
- **`DefectRootCauseLibrary`:** attach `multimodal-query-contract` (`HYBRID_FTS_VECTOR`, `DefectLibraryVectorIdx`, `WHERE embedding IS NOT NULL`, `TextEmbeddingModel`, `COSINE`).
- **`SupplyChainGraph` (`@spanner` graph entry):** attach `property-graph-spec` documenting the exact GQL edge labels (`SUPPLIES`, `USED_IN`, `ASSEMBLED_INTO`, `PRODUCED`, `CONSUMED`), hop bounds (`1..4`), and recall directionality.

## Step 2: Register `TextEmbeddingModel` as a Custom Entry & Link to `@spanner`
Because Spanner remote ML models (`CREATE MODEL`) are not auto-harvested into `@spanner`, register `TextEmbeddingModel` using a Custom Entry Group and Custom Entry Type:
1. Create Custom Entry Group `apexforge-multimodal-assets` (`asia-southeast1`).
2. Create Custom Entry Type `spanner-remote-ml-model` (`asia-southeast1`) requiring `multimodal-query-contract`.
3. Create Custom Entry `text-embedding-model` documenting the `ML.PREDICT` input/output signature (`text-embedding-005 @ asia-southeast1`).
4. Link `text-embedding-model` ↔ `@spanner` `DefectRootCauseLibrary` via a `related` Entry Link.

## Step 3: Create the Manufacturing Business Glossary & `definition` / `synonym` Links
Follow [catalog/glossary/manufacturing-glossary.md](../../catalog/glossary/manufacturing-glossary.md):
1. Create Glossary `apexforge-mfg-glossary` and add terms **`First-Pass Yield`**, **`FPY`**, **`Lot Genealogy`**, **`Scrap Rate`**, and **`Critical Non-Conformance`**.
2. Link `FPY` ↔ `First-Pass Yield` with a **`synonym`** Entry Link.
3. Link `@spanner` `ProductionBatches.units_first_pass_ok` → `First-Pass Yield` with a **`definition`** Entry Link.

➡️ **Next:** [Module 4: Curating an Agent-Ready Context Set in Knowledge Studio](../04-knowledge-studio-context/README.md)
