# Graph Context: `SupplyChainGraph` (Spanner Graph / GQL)

> **Knowledge Studio Entry Type:** Table / Asset Context
> **Reference Link (`reference`):** `@spanner` `SupplyChainGraph` entry (`asia-southeast1`)

## Graph Topology
- **Graph Name:** `SupplyChainGraph`
- **Node Labels:** `Supplier`, `ComponentLot`, `SubAssembly`, `FinishedUnit`, `Machine`, `ProductionBatch`
- **Directed Edges:**
  - `(Supplier)-[:SUPPLIES]->(ComponentLot)`
  - `(ComponentLot)-[:USED_IN]->(SubAssembly)`
  - `(SubAssembly)-[:ASSEMBLED_INTO]->(FinishedUnit)`
  - `(Machine)-[:PRODUCED]->(ProductionBatch)`
  - `(ProductionBatch)-[:CONSUMED]->(ComponentLot)`

## Querying Rules
- Always start GQL statements with `GRAPH SupplyChainGraph`.
- Always respect edge direction: downstream recall flows `ComponentLot -[:USED_IN]-> SubAssembly -[:ASSEMBLED_INTO]-> FinishedUnit`.
- Never write unbounded variable-length paths (`->*`); bound hops explicitly (`1` to `4` hops).

## Golden Queries (Paste into Knowledge Studio `queries` Aspect — `GOOGLE_SQL`)

### Golden Query 1: Downstream Recall Blast Radius for Defective Component Lot (`Lot-409`)
```sql
GRAPH SupplyChainGraph
MATCH (s:Supplier)-[:SUPPLIES]->(l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit)
RETURN DISTINCT
  s.supplier_id,
  l.lot_id,
  u.unit_serial,
  u.product_sku,
  u.customer_name,
  u.shipment_id
ORDER BY u.unit_serial;
```

### Golden Query 2: Production Batches Consuming Lots from `Supplier-X`
```sql
GRAPH SupplyChainGraph
MATCH (b:ProductionBatch)-[:CONSUMED]->(l:ComponentLot)<-[:SUPPLIES]-(s:Supplier {supplier_id: 'Supplier-X'})
RETURN
  b.batch_id,
  b.plant_id,
  b.line_id,
  l.lot_id,
  CAST(JSON_VALUE(b.sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) AS vibration_rms_mm_s
ORDER BY vibration_rms_mm_s DESC;
```
