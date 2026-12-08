# Table Context: `ProductionBatches` (Interleaved Relational + IoT JSON)

> **Knowledge Studio Entry Type:** Table Context
> **Reference Link (`reference`):** `@spanner` `ProductionBatches` entry (`asia-southeast1`)

## Overview & Physical Interleaving
- `ProductionBatches` is the authoritative shop-floor production ledger interleaved under `Plants -> ProductionLines -> WorkOrders`, with child table `QualityInspections` interleaved underneath it.
- **Secondary Index:** `IdxBatchesByPlantCompleted ON ProductionBatches(plant_id, line_id, completed_at DESC)` stores `batch_status, run_type, units_produced, units_first_pass_ok`. Always filter by leading keys `(plant_id, line_id)` and join `QualityInspections` on all 4 shared interleaved key columns `(plant_id, line_id, work_order_id, batch_id)`.

## IoT `sensor_telemetry` JSON Schema Contract
- `$.spindle_metrics.vibration_peak_rms_mm_s` — Peak RMS spindle vibration in **mm/s** (`FLOAT64`). **Anomaly threshold: `> 4.5`**.
- `$.spindle_metrics.rpm_avg` — Average spindle speed in RPM (`INT64`).
- `$.thermal_profile.bearing_temp_celsius` — Spindle bearing temperature in **°C** (`FLOAT64`). **Anomaly threshold: `> 85.0`**.
- `$.plc_diagnostics.active_fault_codes` — JSON array of active PLC fault code strings.

## Golden Queries (Paste into Knowledge Studio `queries` Aspect — `GOOGLE_SQL`)

### Golden Query 1: First-Pass Yield (FPY) by Plant for Q3 2026
```sql
SELECT
  plant_id,
  SUM(units_produced) AS total_units,
  SUM(units_first_pass_ok) AS first_pass_ok,
  ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2) AS fpy_pct
FROM ProductionBatches
WHERE run_type = 'PRODUCTION'
  AND batch_status = 'COMPLETED'
  AND completed_at >= TIMESTAMP '2026-07-01 00:00:00 UTC'
  AND completed_at < TIMESTAMP '2026-10-01 00:00:00 UTC'
GROUP BY plant_id
ORDER BY plant_id;
```

### Golden Query 2: Latest 20 Completed Batches & Inspection Defects (Index + Interleaved Join)
```sql
SELECT
  b.batch_id,
  b.work_order_id,
  b.completed_at,
  b.units_produced,
  b.units_first_pass_ok,
  i.defect_code
FROM ProductionBatches@{FORCE_INDEX=IdxBatchesByPlantCompleted} AS b
LEFT JOIN QualityInspections AS i
  ON b.plant_id = i.plant_id
  AND b.line_id = i.line_id
  AND b.work_order_id = i.work_order_id
  AND b.batch_id = i.batch_id
WHERE b.plant_id = 'Plant-A'
  AND b.line_id = 'Line-3'
  AND b.batch_status = 'COMPLETED'
ORDER BY b.completed_at DESC
LIMIT 20;
```

### Golden Query 3: High-Vibration Batches (`JSON`) Consuming `Supplier-X` Lots
```sql
SELECT
  b.batch_id,
  b.plant_id,
  b.line_id,
  CAST(JSON_VALUE(b.sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) AS vibration_rms_mm_s,
  CAST(JSON_VALUE(b.sensor_telemetry, '$.thermal_profile.bearing_temp_celsius') AS FLOAT64) AS bearing_temp_c,
  bc.lot_id
FROM ProductionBatches AS b
JOIN BatchConsumedLot AS bc
  ON b.plant_id = bc.plant_id
  AND b.line_id = bc.line_id
  AND b.work_order_id = bc.work_order_id
  AND b.batch_id = bc.batch_id
JOIN SupplierSuppliesLot AS ssl
  ON bc.lot_id = ssl.lot_id
WHERE b.batch_status = 'COMPLETED'
  AND ssl.supplier_id = 'Supplier-X'
  AND CAST(JSON_VALUE(b.sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5
ORDER BY vibration_rms_mm_s DESC;
```
