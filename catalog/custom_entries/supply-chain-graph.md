# Custom Entry & Graph Enrichment Template (`TextEmbeddingModel` + `SupplyChainGraph`)

> [!NOTE]
> **Live `@spanner` Auto-Harvesting Behavior:** Cloud Spanner automatically harvests `SupplyChainGraph` into `@spanner` as a `cloud-spanner-graph` system entry (along with `cloud-spanner-graph-node` and `cloud-spanner-graph-edge` entries), recording the underlying table mappings in the built-in `graph-schema` aspect. However, Spanner **does NOT auto-harvest**:
> 1. **GQL edge labels, traversal directions, hop bounds, or example `GRAPH ... MATCH` patterns** on `SupplyChainGraph` → enrich the synced `@spanner` `SupplyChainGraph` entry directly by attaching our `property-graph-spec` custom aspect!
> 2. **Spanner Remote ML Models (`TextEmbeddingModel`)** → register `TextEmbeddingModel` as a **Custom Entry** using a **Custom Entry Type** (`spanner-remote-ml-model`) in our **Custom Entry Group** (`apexforge-multimodal-assets`), and link it (`related`) to `@spanner` `DefectRootCauseLibrary`.

## 1. Custom Entry Group (`apexforge-multimodal-assets`)
- **Entry Group ID:** `apexforge-multimodal-assets`
- **Display Name:** `ApexForge Multi-Modal Spanner Assets`
- **Location:** `asia-southeast1`
- **Description:** `Custom container for non-auto-harvested Spanner multi-modal constructs (Remote ML Models such as TextEmbeddingModel).`

## 2. Custom Entry Type (`spanner-remote-ml-model`)
- **Entry Type ID:** `spanner-remote-ml-model`
- **Display Name:** `Spanner Remote ML Model`
- **Location:** `asia-southeast1`
- **Platform / System:** `Google Cloud` / `CLOUD_SPANNER`
- **Required Aspect Type:** `projects/<PROJECT_ID>/locations/asia-southeast1/aspectTypes/multimodal-query-contract`

## 3. Custom Entry Values (`text-embedding-model`)
- **Entry ID:** `text-embedding-model`
- **Display Name:** `TextEmbeddingModel (Vertex AI text-embedding-005)`
- **Fully Qualified Name:** `custom:spanner:<PROJECT_ID>.apexforge-mfg-instance.apexforge_db.TextEmbeddingModel`
- **Required Aspect (`multimodal-query-contract`) Values:**
  - **`modality`:** `VECTOR_ML_HYBRID`
  - **`required_index_or_model`:** `MODEL TextEmbeddingModel (Vertex AI text-embedding-005 @ asia-southeast1, 768-dim FLOAT64)`
  - **`mandatory_predicate`:** `Pass (SELECT '<query>' AS content, 'RETRIEVAL_QUERY' AS task_type) and read embeddings.values`
  - **`anti_pattern_to_avoid`:** `Calling ML.PREDICT without task_type='RETRIEVAL_QUERY', or reading embeddings instead of embeddings.values`
  - **`golden_query_pattern`:** `WITH q AS (SELECT embeddings.values AS qvec FROM ML.PREDICT(MODEL TextEmbeddingModel, (SELECT 'micro-fractures during high-RPM titanium milling' AS content, 'RETRIEVAL_QUERY' AS task_type))) SELECT d.report_id, d.title, COSINE_DISTANCE(d.embedding, q.qvec) AS distance FROM DefectRootCauseLibrary AS d, q WHERE d.embedding IS NOT NULL ORDER BY distance ASC LIMIT 5`
- **Entry Link (`related`):**
  - `text-embedding-model` ↔ `@spanner` `DefectRootCauseLibrary` (`entryLinkType`: `projects/dataplex-types/locations/global/entryLinkTypes/related`)

## 4. Enrich Auto-Harvested `@spanner` `SupplyChainGraph` (`property-graph-spec` Aspect)
Locate the auto-harvested entry `SupplyChainGraph` (`cloud-spanner-graph`) inside `@spanner` (`asia-southeast1`) and attach the `property-graph-spec` aspect with:
- **`graph_name`:** `SupplyChainGraph`
- **`node_labels`:** `Supplier(supplier_id), ComponentLot(lot_id), SubAssembly(subassembly_id), FinishedUnit(unit_serial), Machine(machine_id), ProductionBatch(plant_id, line_id, work_order_id, batch_id)`
- **`edge_directions`:** `Supplier -[:SUPPLIES]-> ComponentLot -[:USED_IN]-> SubAssembly -[:ASSEMBLED_INTO]-> FinishedUnit; Machine -[:PRODUCED]-> ProductionBatch -[:CONSUMED]-> ComponentLot`
- **`recommended_hop_bounds`:** `1 to 4 hops (always bound variable-length paths)`
- **`gql_entry_pattern`:** `GRAPH SupplyChainGraph MATCH (l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit) RETURN DISTINCT u.unit_serial, u.customer_name, u.shipment_id`
