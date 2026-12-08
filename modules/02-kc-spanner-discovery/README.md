# Module 2: Knowledge Catalog 101 — Exploring Auto-Harvested `@spanner` Metadata

**Estimated Time:** 30 minutes *(Session 2 — Post-Sync)*

## Objectives
1. Verify `@spanner` auto-harvested entries in `asia-southeast1`.
2. Connect abstract Knowledge Catalog terms (**Entry Group, Entry Type, Entry, System Aspect**) to live ApexForge Spanner resources.
3. Complete the **Multi-Modal Context Gap Audit**.

## Step 1: Verify Sync & Browse `@spanner`
Run `./catalog/00_verify_spanner_sync.sh`, then open **Google Cloud Console → Knowledge Catalog → Search**:
1. Filter by **System: Spanner** and search for `apexforge_db`.
2. Drill down through the hierarchy:
   - **Instance Entry:** `apexforge-mfg-instance` (lives in System Entry Group `@spanner`, region `asia-southeast1`)
   - **Database Entry:** `apexforge_db`
   - **Table Entries:** `ProductionBatches`, `ProductionBatches_Staging`, `MaintenanceLogs`, `DefectRootCauseLibrary`, `ComponentLots`
3. Open `ProductionBatches` → **Schema** tab and **Details → Aspects** tab to inspect built-in **System Aspects** (`schema`, primary keys, nullability).

## Step 2: Multi-Modal Context Gap Audit
Notice what passive auto-harvesting **did** vs. **did NOT** capture:
- [x] **Tables & Property Graph structure:** `@spanner` auto-harvests tables plus `SupplyChainGraph` (`cloud-spanner-graph` with `graph-schema` table pairs) and its node/edge entries.
- [ ] **Graph edge labels, hop bounds & recall SOP:** Does `graph-schema` tell an agent the exact GQL edge labels (`SUPPLIES`, `USED_IN`, `ASSEMBLED_INTO`), downstream recall direction, or safe hop bounds? *(No — only raw underlying table pairs!)*
- [ ] **In-DB Remote ML Model (`TextEmbeddingModel`):** Is `TextEmbeddingModel` listed in `@spanner`? *(No — Remote ML Models are not auto-harvested!)*
- [ ] **Search & Vector Indexes:** Are `MaintenanceLogsSearchIdx` or `DefectLibraryVectorIdx` listed? *(No!)*
- [ ] **IoT JSON Paths:** Does `ProductionBatches.sensor_telemetry` explain its nested JSON paths (`$.spindle_metrics.vibration_peak_rms_mm_s`)? *(No — only type `JSON`!)*
- [ ] **Business KPIs & Traps:** Does `@spanner` warn agents NOT to query `ProductionBatches_Staging` or explain the **First-Pass Yield (FPY)** formula? *(No!)*

See [docs/terminology-guide.md](../../docs/terminology-guide.md) and [docs/spanner-kc-integration.md](../../docs/spanner-kc-integration.md) for reference.

➡️ **Next:** [Module 3: Custom Aspects, Custom Graph Entry, Glossary & Entry Links](../03-aspects-glossary-links/README.md)
