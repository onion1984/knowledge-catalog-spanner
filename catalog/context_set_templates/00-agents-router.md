# ApexForge Manufacturing Context Set (`agents` Root Router)

> **Knowledge Studio Entry Type:** Context Set Root (`agents`)
> **Context Set ID:** `apexforge-mfg-context` | **Location:** `asia-southeast1`

## Purpose
This Context Set provides authoritative business rules, multi-modal Cloud Spanner contracts, and compile-checked golden query patterns for **ApexForge Precision Manufacturing** (`apexforge-mfg-instance / apexforge_db`, GoogleSQL dialect).

## Routing Guide for AI Agents
- **Yield KPIs (FPY, Scrap Rate) & Staging Table Exclusions:** Read **Yield KPIs & Recall SOP** and **Table Context: ProductionBatches**. Never query `ProductionBatches_Staging`.
- **Interleaved & Indexed Production Lookups:** Read **Table Context: ProductionBatches** (`IdxBatchesByPlantCompleted` + interleaved `QualityInspections`).
- **BOM & Component Lot Recall Traceability:** Read **Graph Context: SupplyChainGraph** and use native Spanner Graph (`GRAPH SupplyChainGraph MATCH ...`).
- **Maintenance & ISO Compliance Keyword Search:** Read **Table Context: MaintenanceLogs** and always use `SEARCH(log_notes_tokens, ...)` instead of `LIKE`.
- **Historical Defect Similarity / Semantic Search:** Read **Table Context: DefectRootCauseLibrary** (`TextEmbeddingModel` + `ML.PREDICT` + `WHERE embedding IS NOT NULL`).
- **IoT Machine Sensor Telemetry (`JSON`):** Read **Table Context: ProductionBatches** for exact `sensor_telemetry` JSON paths and anomaly thresholds.
