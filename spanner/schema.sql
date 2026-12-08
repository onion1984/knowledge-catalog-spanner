-- =============================================================================
-- ApexForge Precision Manufacturing — Multi-Modal Cloud Spanner Schema
-- Dialect: GoogleSQL | Edition: ENTERPRISE
-- Modalities:
--   1. Relational + Interleaved Hierarchy + Lookalike Staging Trap Table
--   2. Property Graph (SupplyChainGraph — BOM & Lot Genealogy)
--   3. Full-Text Search (TOKENLIST + SEARCH INDEX)
--   4. Vector & Hybrid Search (ARRAY<FLOAT64>(vector_length=>768) + VECTOR INDEX)
--   5. Semi-Structured JSON (IoT Machine SensorTelemetry)
-- =============================================================================

-- 1. Relational & Interleaved Core Manufacturing Tables
CREATE TABLE IF NOT EXISTS Plants (
  plant_id STRING(32) NOT NULL,
  plant_name STRING(128) NOT NULL,
  region STRING(32) NOT NULL,
  country STRING(64) NOT NULL,
  tier STRING(32) NOT NULL
) PRIMARY KEY (plant_id);

CREATE TABLE IF NOT EXISTS ProductionLines (
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  line_name STRING(128) NOT NULL,
  line_type STRING(32) NOT NULL,
  status STRING(32) NOT NULL
) PRIMARY KEY (plant_id, line_id),
  INTERLEAVE IN PARENT Plants ON DELETE CASCADE;

CREATE TABLE IF NOT EXISTS WorkOrders (
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  work_order_id STRING(64) NOT NULL,
  product_sku STRING(64) NOT NULL,
  target_units INT64 NOT NULL,
  scheduled_start TIMESTAMP NOT NULL,
  status STRING(32) NOT NULL
) PRIMARY KEY (plant_id, line_id, work_order_id),
  INTERLEAVE IN PARENT ProductionLines ON DELETE CASCADE;

CREATE TABLE IF NOT EXISTS ProductionBatches (
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  work_order_id STRING(64) NOT NULL,
  batch_id STRING(64) NOT NULL,
  run_type STRING(32) NOT NULL,         -- PRODUCTION | CALIBRATION | TEST_RUN
  batch_status STRING(32) NOT NULL,     -- COMPLETED | CANCELLED | IN_PROGRESS
  units_produced INT64 NOT NULL,
  units_first_pass_ok INT64 NOT NULL,
  units_reworked_ok INT64 NOT NULL,
  units_scrapped INT64 NOT NULL,
  completed_at TIMESTAMP NOT NULL,
  sensor_telemetry JSON                 -- Nested IoT telemetry payload
) PRIMARY KEY (plant_id, line_id, work_order_id, batch_id),
  INTERLEAVE IN PARENT WorkOrders ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS IdxBatchesByPlantCompleted
  ON ProductionBatches(plant_id, line_id, completed_at DESC)
  STORING (batch_status, run_type, units_produced, units_first_pass_ok, units_reworked_ok, units_scrapped);

CREATE TABLE IF NOT EXISTS QualityInspections (
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  work_order_id STRING(64) NOT NULL,
  batch_id STRING(64) NOT NULL,
  inspection_id STRING(64) NOT NULL,
  inspected_at TIMESTAMP NOT NULL,
  pass_flag BOOL NOT NULL,
  is_rework_pass BOOL NOT NULL,
  defect_code STRING(64),
  inspector_notes STRING(512)
) PRIMARY KEY (plant_id, line_id, work_order_id, batch_id, inspection_id),
  INTERLEAVE IN PARENT ProductionBatches ON DELETE CASCADE;

-- Deliberate Lookalike Staging Trap Table (uncleaned/duplicate rows; non-authoritative)
CREATE TABLE IF NOT EXISTS ProductionBatches_Staging (
  batch_id STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  run_type STRING(32) NOT NULL,
  batch_status STRING(32) NOT NULL,
  units_total INT64 NOT NULL,
  units_passed INT64 NOT NULL,
  ingested_at TIMESTAMP NOT NULL
) PRIMARY KEY (batch_id);

-- 2. Supply Chain & BOM Genealogy Node and Edge Tables (Spanner Graph)
CREATE TABLE IF NOT EXISTS Suppliers (
  supplier_id STRING(32) NOT NULL,
  supplier_name STRING(128) NOT NULL,
  country STRING(64) NOT NULL,
  tier STRING(16) NOT NULL,
  risk_rating STRING(16) NOT NULL,
  contract_pricing_usd FLOAT64 NOT NULL
) PRIMARY KEY (supplier_id);

CREATE TABLE IF NOT EXISTS ComponentLots (
  lot_id STRING(64) NOT NULL,
  supplier_id STRING(32) NOT NULL,
  part_code STRING(64) NOT NULL,
  alloy_grade STRING(64) NOT NULL,
  received_at TIMESTAMP NOT NULL,
  qa_status STRING(32) NOT NULL
) PRIMARY KEY (lot_id);

CREATE TABLE IF NOT EXISTS SubAssemblies (
  subassembly_id STRING(64) NOT NULL,
  assembly_code STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  built_at TIMESTAMP NOT NULL
) PRIMARY KEY (subassembly_id);

CREATE TABLE IF NOT EXISTS FinishedUnits (
  unit_serial STRING(64) NOT NULL,
  product_sku STRING(64) NOT NULL,
  customer_name STRING(128) NOT NULL,
  shipment_id STRING(64) NOT NULL,
  shipped_at TIMESTAMP NOT NULL
) PRIMARY KEY (unit_serial);

CREATE TABLE IF NOT EXISTS Machines (
  machine_id STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  machine_model STRING(64) NOT NULL,
  machine_type STRING(32) NOT NULL
) PRIMARY KEY (machine_id);

-- Graph Edge Tables
CREATE TABLE IF NOT EXISTS SupplierSuppliesLot (
  supplier_id STRING(32) NOT NULL,
  lot_id STRING(64) NOT NULL,
  shipped_date DATE NOT NULL
) PRIMARY KEY (supplier_id, lot_id);

CREATE TABLE IF NOT EXISTS LotUsedInSubAssembly (
  lot_id STRING(64) NOT NULL,
  subassembly_id STRING(64) NOT NULL,
  qty_used INT64 NOT NULL
) PRIMARY KEY (lot_id, subassembly_id);

CREATE TABLE IF NOT EXISTS SubAssemblyInFinishedUnit (
  subassembly_id STRING(64) NOT NULL,
  unit_serial STRING(64) NOT NULL,
  installed_at TIMESTAMP NOT NULL
) PRIMARY KEY (subassembly_id, unit_serial);

CREATE TABLE IF NOT EXISTS MachineProducedBatch (
  machine_id STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  work_order_id STRING(64) NOT NULL,
  batch_id STRING(64) NOT NULL
) PRIMARY KEY (machine_id, plant_id, line_id, work_order_id, batch_id);

CREATE TABLE IF NOT EXISTS BatchConsumedLot (
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  work_order_id STRING(64) NOT NULL,
  batch_id STRING(64) NOT NULL,
  lot_id STRING(64) NOT NULL,
  qty_consumed INT64 NOT NULL
) PRIMARY KEY (plant_id, line_id, work_order_id, batch_id, lot_id);

CREATE OR REPLACE PROPERTY GRAPH SupplyChainGraph
  NODE TABLES (
    Suppliers
      KEY (supplier_id)
      LABEL Supplier,
    ComponentLots
      KEY (lot_id)
      LABEL ComponentLot,
    SubAssemblies
      KEY (subassembly_id)
      LABEL SubAssembly,
    FinishedUnits
      KEY (unit_serial)
      LABEL FinishedUnit,
    Machines
      KEY (machine_id)
      LABEL Machine,
    ProductionBatches
      KEY (plant_id, line_id, work_order_id, batch_id)
      LABEL ProductionBatch
  )
  EDGE TABLES (
    SupplierSuppliesLot
      KEY (supplier_id, lot_id)
      SOURCE KEY (supplier_id) REFERENCES Suppliers (supplier_id)
      DESTINATION KEY (lot_id) REFERENCES ComponentLots (lot_id)
      LABEL SUPPLIES,
    LotUsedInSubAssembly
      KEY (lot_id, subassembly_id)
      SOURCE KEY (lot_id) REFERENCES ComponentLots (lot_id)
      DESTINATION KEY (subassembly_id) REFERENCES SubAssemblies (subassembly_id)
      LABEL USED_IN,
    SubAssemblyInFinishedUnit
      KEY (subassembly_id, unit_serial)
      SOURCE KEY (subassembly_id) REFERENCES SubAssemblies (subassembly_id)
      DESTINATION KEY (unit_serial) REFERENCES FinishedUnits (unit_serial)
      LABEL ASSEMBLED_INTO,
    MachineProducedBatch
      KEY (machine_id, plant_id, line_id, work_order_id, batch_id)
      SOURCE KEY (machine_id) REFERENCES Machines (machine_id)
      DESTINATION KEY (plant_id, line_id, work_order_id, batch_id) REFERENCES ProductionBatches (plant_id, line_id, work_order_id, batch_id)
      LABEL PRODUCED,
    BatchConsumedLot
      KEY (plant_id, line_id, work_order_id, batch_id, lot_id)
      SOURCE KEY (plant_id, line_id, work_order_id, batch_id) REFERENCES ProductionBatches (plant_id, line_id, work_order_id, batch_id)
      DESTINATION KEY (lot_id) REFERENCES ComponentLots (lot_id)
      LABEL CONSUMED
  );

-- 3. Full-Text Search Tables & Search Indexes
CREATE TABLE IF NOT EXISTS MaintenanceLogs (
  log_id STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  line_id STRING(32) NOT NULL,
  machine_id STRING(64) NOT NULL,
  logged_at TIMESTAMP NOT NULL,
  technician_id STRING(32) NOT NULL,
  severity STRING(16) NOT NULL,
  log_notes STRING(MAX) NOT NULL,
  log_notes_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(log_notes)) HIDDEN
) PRIMARY KEY (log_id);

CREATE SEARCH INDEX MaintenanceLogsSearchIdx
  ON MaintenanceLogs(log_notes_tokens)
  PARTITION BY plant_id;

CREATE TABLE IF NOT EXISTS QualityIncidentReports (
  incident_id STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  batch_id STRING(64) NOT NULL,
  iso_clause STRING(64) NOT NULL,
  recorded_at TIMESTAMP NOT NULL,
  summary STRING(MAX) NOT NULL,
  summary_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(summary)) HIDDEN
) PRIMARY KEY (incident_id);

CREATE SEARCH INDEX QualityIncidentsSearchIdx
  ON QualityIncidentReports(summary_tokens);

-- 4. Vector & Hybrid Search Table + Search Index + ANN Vector Index
CREATE TABLE IF NOT EXISTS DefectRootCauseLibrary (
  report_id STRING(64) NOT NULL,
  plant_id STRING(32) NOT NULL,
  recorded_at TIMESTAMP NOT NULL,
  failure_category STRING(64) NOT NULL,
  machine_type STRING(64) NOT NULL,
  title STRING(256) NOT NULL,
  narrative STRING(MAX) NOT NULL,
  narrative_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(narrative)) HIDDEN,
  embedding ARRAY<FLOAT64>(vector_length=>768)
) PRIMARY KEY (report_id);

CREATE SEARCH INDEX DefectLibrarySearchIdx
  ON DefectRootCauseLibrary(narrative_tokens);

CREATE VECTOR INDEX DefectLibraryVectorIdx
  ON DefectRootCauseLibrary(embedding)
  STORING (plant_id, recorded_at, failure_category, title)
  WHERE embedding IS NOT NULL
  OPTIONS (distance_type = 'COSINE', tree_depth = 2, num_leaves = 10);
