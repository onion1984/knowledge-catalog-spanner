# Concept Document: Manufacturing Yield KPIs & Recall SOP

> **Knowledge Studio Entry Type:** Concept / Knowledge Base Document
> **Parent:** `documents` | **Related Links:** `ProductionBatches`, `SupplyChainGraph`, `DefectRootCauseLibrary`

## 1. Authoritative Source Rule (Staging Exclusion)
- **Authoritative production table:** `ProductionBatches` (interleaved under `Plants -> ProductionLines -> WorkOrders`).
- **DO NOT USE:** `ProductionBatches_Staging` contains uncleaned, duplicate ingestion records with inflated `units_passed` counts that mix reworked units and calibration runs.

## 2. First-Pass Yield (FPY) Formula
- **Definition:** Proportion of units produced in completed production runs that pass inspection on the first pass (excluding rework).
- **Mandatory Filters:**
  - `run_type = 'PRODUCTION'` (ALWAYS exclude `CALIBRATION` and `TEST_RUN`)
  - `batch_status = 'COMPLETED'` (ALWAYS exclude `CANCELLED` and `IN_PROGRESS`)
- **Formula:**
  ```sql
  ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2) AS fpy_pct
  ```
- **Quarter Definition:** Q3 2026 spans `TIMESTAMP '2026-07-01 00:00:00 UTC'` (inclusive) to `TIMESTAMP '2026-10-01 00:00:00 UTC'` (exclusive).

## 3. Supply Chain Recall Directionality SOP
- **Downstream Recall Blast Radius (Supplier / Lot → Finished Units):** Follow edges **forward (`->`)** in `SupplyChainGraph`:
  `(s:Supplier)-[:SUPPLIES]->(l:ComponentLot)-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit)`
- **Upstream Root Cause (Finished Unit → Supplier):** Follow edges **backward (`<-`)**.
- **Cross-Modal Vibration + Supplier Investigation:** Join high-vibration `ProductionBatches` (`CAST(JSON_VALUE(sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5`) through `BatchConsumedLot` and `SupplierSuppliesLot` (or `GRAPH SupplyChainGraph MATCH (b:ProductionBatch)-[:CONSUMED]->(l:ComponentLot)<-[:SUPPLIES]-(s:Supplier)`), then semantically query `DefectRootCauseLibrary` via `TextEmbeddingModel`.
