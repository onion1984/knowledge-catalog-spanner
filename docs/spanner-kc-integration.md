# Deep Dive: Cloud Spanner + Knowledge Catalog Integration

## 1. What Spanner Auto-Harvests into `@spanner` (and What It Doesn't)

When `dataplex.googleapis.com` is enabled in your project, Cloud Spanner automatically discovers and syncs metadata into the **`@spanner` System Entry Group** in the **default leader region** of your Spanner instance configuration (for `regional-asia-southeast1`, entries live in `asia-southeast1`).

| Spanner Resource / Capability | Auto-Harvested into `@spanner`? | How We Bridge the Gap in This Workshop |
| :--- | :---: | :--- |
| **Instances, Databases, Tables, Views** | **Yes** | Discovered automatically with `schema` aspect (columns, types, nullability, PKs). |
| **Property Graphs (`CREATE PROPERTY GRAPH`)** | **Partial** (`cloud-spanner-graph`, `graph-node`, `graph-edge` sync with `graph-schema` table pairs, but lack edge labels, hop bounds, & recall SOPs) | Enriched directly on `@spanner` `SupplyChainGraph` via `property-graph-spec` Custom Aspect + Knowledge Studio Graph Context doc (`reference` link) & golden GQL. |
| **In-DB Remote ML Models (`CREATE MODEL`)** | **No** | Registered as a **Custom Entry** (`text-embedding-model`) using Custom Entry Type `spanner-remote-ml-model` in Custom Entry Group `apexforge-multimodal-assets`, linked (`related`) to `@spanner` `DefectRootCauseLibrary`. |
| **Search Indexes (`TOKENLIST` / FTS)** | **No** | Documented via `multimodal-query-contract` Custom Aspect + Knowledge Studio Table Context (`SEARCH()` instead of `LIKE`). |
| **Vector Indexes (ANN)** | **No** | Documented via `multimodal-query-contract` Custom Aspect + Table Context (`WHERE embedding IS NOT NULL`, `APPROX_COSINE_DISTANCE` vs. `COSINE_DISTANCE`). |
| **Semi-Structured `JSON` Internal Paths** | **No** (shows only type `JSON`) | Documented via `iot-json-schema` Custom Aspect (`$.spindle_metrics.vibration_peak_rms_mm_s`, thresholds). |
| **Business KPIs & Lookalike Table Traps** | **No** | Documented via Business Glossary (`First-Pass Yield` / `FPY`), `data-stewardship` Aspect (`STAGING_DO_NOT_USE`), and Knowledge Studio Concept Docs. |

## 2. Sync Cadence (Typically 1–5 Minutes; Up to ~6 Hours Max)
- Newly created Cloud Spanner databases and tables typically appear automatically in `@spanner` within **1–5 minutes** (Property Graph entries such as `SupplyChainGraph` may take a few extra minutes after DDL completion).
- Google Cloud documents a periodic background sync cadence of **up to ~6 hours** with **no ad-hoc manual sync trigger**, so if your entries are not immediately visible, wait a few minutes and re-check.
- Verify sync readiness anytime with:
  ```bash
  ./catalog/00_verify_spanner_sync.sh
  ```

## 3. Location & EntryLink Compatibility Rules
- Regional Context Sets (`asia-southeast1`) and Custom Entry Groups (`asia-southeast1`) must reside in the **same region** as the `@spanner` entries they link to via `reference` or `backed-by-table` Entry Links.
- Global Business Glossary terms (`global`) or same-region Glossary terms (`asia-southeast1`) can be linked cleanly via `definition` links.

## 4. Crucial IAM Nuance: Catalog Roles vs. Knowledge Studio Context Set Roles
Standard Knowledge Catalog roles (`roles/dataplex.catalogAdmin`, `roles/dataplex.entryOwner`) do **not** include Knowledge Studio Context Set permissions!
- **For AI Agents reading both `@spanner` and Knowledge Studio Context Sets:** grant BOTH `roles/dataplex.catalogViewer` **and** `roles/dataplex.contentUser` (plus `roles/spanner.databaseReader`, `roles/aiplatform.user`, and `roles/serviceusage.serviceUsageConsumer` for Managed MCP attribution).
- **For Stewards authoring Context Sets in Knowledge Studio:** grant `roles/dataplex.contentCreator` / `roles/dataplex.contentEditor` / `roles/dataplex.contentAdmin`.

## 5. Preserving Custom Aspects During Spanner Instance Configuration Moves
Moving a Spanner instance to a different instance configuration deletes the source `@spanner` entries and attached aspects in Knowledge Catalog. In production:
1. **Export** custom aspects (`gcloud dataplex entries lookup --view=all` or metadata export job).
2. **Move** the Spanner instance and wait for destination `@spanner` sync to finish (typically a few minutes; up to ~6 hours documented max).
3. **Import** saved aspects back onto the destination `@spanner` entries (`gcloud dataplex entries update-aspects`).

---

🏠 [Back to Workshop Home](../README.md)
