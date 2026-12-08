# Detailed Implementation Plan: Knowledge Catalog with Multi-Modal Spanner Workshop

> **Target Repository:** `https://github.com/onion1984/knowlege-catalog-with-spanner`
> **Parent Blueprint:** [workshop-plan.md](./workshop-plan.md)
> **Demo Deployment Project:** `driven-rig-474510-s8` (Project Number: `379924935547`, via local gitignored `.env`)
> **Status:** Finalized After Design Review — **Awaiting Your Final Approval & IAM Authorization Before Implementation Starts.**

---

## 1. Deployment Target & Locked-In Implementation Specs

Read-only inspection of `driven-rig-474510-s8` confirmed the existing networking topology and pre-enabled APIs. All repository scripts and Kubernetes manifests will be parameterized via `.env.example` / `env.sh` + `envsubst` (with `driven-rig-474510-s8` configured in a local gitignored `.env`) so the public GitHub repository remains cleanly reusable by any customer.

| Parameter | Finalized Value (Demo `.env`) | Notes |
| :--- | :--- | :--- |
| **GCP Project ID / Number** | `driven-rig-474510-s8` / `379924935547` | Parameterized via `GCP_PROJECT_ID` in local `.env` |
| **Primary Data & Compute Region** | `asia-southeast1` (Singapore) | Aligns Spanner, Vertex AI Embeddings, `@spanner`, Custom Entry Group, Knowledge Studio Context Set, GKE Autopilot, and Artifact Registry |
| **Existing VPC & Subnet** | VPC `demo-vpc` (`REGIONAL`), Subnet `sg-gke-subnet` (`10.0.21.0/24`, `privateIpGoogleAccess: true`) | Adds explicit secondary IP ranges `gke-pods-range=10.40.0.0/17` and `gke-services-range=10.40.128.0/20` |
| **GKE Autopilot Cluster** | **Public GKE Autopilot** (`apexforge-adk-cluster`, `asia-southeast1`, `regular` channel) | Placed in `demo-vpc` / `sg-gke-subnet`; zero bastion or private control-plane complexity |
| **GKE Identity & IAM** | Dedicated GCP Service Account `adk-workshop-agent@driven-rig-474510-s8.iam.gserviceaccount.com` | Least-privilege IAM roles bound to K8s SA `apexforge/adk-workshop-sa` via GKE Workload Identity Federation (zero JSON keys) |
| **Web UI & Exposure** | **Custom Side-by-Side Comparison UI** (FastAPI + single-page HTML/JS) on **open public HTTP** (`http://<EXTERNAL_IP>`, K8s `Service type: LoadBalancer`, port `80` → `8000`) | Zero HTTPS/TLS, zero passcode or rate limiting; runs Baseline & Grounded ADK agents in-process with Q1–Q6 quick-run buttons, live MCP traces, turns/tokens, and Spanner `PLAN` side-by-side |
| **Spanner Instance & Database** | `apexforge-mfg-instance` (`regional-asia-southeast1`, `ENTERPRISE`, `100` PUs) / `apexforge_db` (`GOOGLE_SQL`) | Multi-modal: Relational/Interleaved, `SupplyChainGraph` (GQL), Search Indexes (FTS), Vector Index (ANN) + Remote ML Model, IoT `JSON` |
| **Spanner Service Agent** | `service-379924935547@gcp-sa-spanner.iam.gserviceaccount.com` | Granted `roles/aiplatform.user` for query-time in-database `ML.PREDICT` |
| **Agent LLM Model & Endpoint** | **`gemini-4-neon`** via Vertex AI **`global`** endpoint | `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_LOCATION=global` |
| **Embedding Model & Endpoint** | **`text-embedding-005`** via Vertex AI **`asia-southeast1`** endpoint | 768-dim `FLOAT32`; seeded in fast Python batches (`load_data.py`) + 1-row `ML.PREDICT` smoke test against Spanner `TextEmbeddingModel` |
| **MCP Integration** | **Google Cloud Managed MCP Servers** (`https://spanner.googleapis.com/mcp`, `https://dataplex.googleapis.com/mcp`) | Connected via ADK `McpToolset(..., header_provider=get_adc_headers)` for automatic per-call OAuth2 token refresh |
| **Catalog Authoring (`catalog/`)** | **Pure UI Templates Only** (copy-pasteable JSON/Markdown/SQL/GQL templates) | No automated Context Set push script; guides learners through Knowledge Catalog & Knowledge Studio UI directly |
| **Artifact Registry Repo** | `asia-southeast1-docker.pkg.dev/driven-rig-474510-s8/apexforge-workshop` | Dedicated Docker repository in `asia-southeast1` |
| **Pre-Enabled APIs** | `spanner`, `dataplex`, `aiplatform`, `container`, `artifactregistry`, `cloudbuild`, `compute`, `iam`, `iamcredentials` | **All verified already enabled** in `driven-rig-474510-s8` |

---

## 2. End-to-End Deployment Topology

```mermaid
flowchart TB
    USER["Workshop User / Browser\nhttp://&lt;EXTERNAL_LB_IP&gt; (Open HTTP :80)"]
    LB["External Network Load Balancer\n(K8s Service type: LoadBalancer :80 → :8000)"]

    subgraph VPC["Existing VPC: demo-vpc (driven-rig-474510-s8 • asia-southeast1)"]
        subgraph SUBNET["Subnet: sg-gke-subnet (10.0.21.0/24 + Pod/Svc Secondary Ranges)"]
            subgraph GKE["Public GKE Autopilot Cluster: apexforge-adk-cluster"]
                POD["Pod: apexforge-demo-ui (:8000)\nFastAPI + Side-by-Side Comparison UI\nK8s SA: apexforge/adk-workshop-sa\n(Workload Identity → adk-workshop-agent@...)"]
                A1["ADK Agent 1: baseline_spanner_agent\n(Spanner Managed MCP only)"]
                A2["ADK Agent 2: grounded_kc_spanner_agent\n(Knowledge Catalog MCP + Spanner MCP)"]
                POD --> A1
                POD --> A2
            end
        end
    end

    subgraph GCP["Google Cloud Managed Services"]
        VAI_LLM["Vertex AI Global Endpoint\nModel: gemini-4-neon"]
        KC_MCP["Knowledge Catalog Managed MCP\nhttps://dataplex.googleapis.com/mcp"]
        SP_MCP["Spanner Managed MCP\nhttps://spanner.googleapis.com/mcp"]

        subgraph KC["Knowledge Catalog & Knowledge Studio (asia-southeast1)"]
            SYS_EG["@spanner (Auto-Harvested ~6h)\nInstances, DBs, Tables, Views"]
            CUST_EG["Custom Entry Group:\napexforge-multimodal-assets\n(SupplyChainGraph Entry)"]
            GLOSS["@dataplex Business Glossary\n(FPY, Lot Genealogy, Scrap Rate)"]
            KS_CS["Knowledge Studio Context Set:\napexforge-mfg-context"]
        end

        SPANNER[("Spanner Enterprise (100 PUs)\napexforge-mfg-instance / apexforge_db\nregional-asia-southeast1\n• Relational + Interleaved\n• SupplyChainGraph (GQL)\n• Search Indexes (FTS)\n• Vector Index (ANN)\n• SensorTelemetry (JSON)")]
        VAI_EMB["Vertex AI Embedding Endpoint\ntext-embedding-005\n(locations/asia-southeast1)"]
    end

    USER -->|"Open HTTP :80"| LB
    LB --> POD
    A1 -->|"Streamable HTTP + header_provider ADC"| SP_MCP
    A2 -->|"Streamable HTTP + header_provider ADC"| KC_MCP
    A2 -->|"Streamable HTTP + header_provider ADC"| SP_MCP
    A1 & A2 -->|"Vertex AI SDK (global)"| VAI_LLM
    KC_MCP --> KC
    SP_MCP --> SPANNER
    SPANNER -. "Automatic Sync (~6h)" .-> SYS_EG
    SPANNER -->|"In-DB ML.PREDICT"| VAI_EMB
```

---

## 3. Phase 1: Multi-Modal Spanner Provisioning & Seed Data (`spanner/`)

### 3.1 Spanner Provisioning (`spanner/01_provision_spanner.sh`)
All scripts source `.env` (defaulting from `.env.example`) and run leaf-level validated `gcloud` commands with explicit `--project="${GCP_PROJECT_ID}"` and `--quiet`:
1. **Create Spanner Enterprise Instance (100 PUs, `asia-southeast1`):**
   - `gcloud spanner instances create "${SPANNER_INSTANCE}" --project="${GCP_PROJECT_ID}" --config="regional-${GCP_REGION}" --description="ApexForge Multi-Modal Manufacturing Workshop" --edition=ENTERPRISE --processing-units=100 --quiet`
2. **Create GoogleSQL Database:**
   - `gcloud spanner databases create "${SPANNER_DATABASE}" --instance="${SPANNER_INSTANCE}" --project="${GCP_PROJECT_ID}" --database-dialect=GOOGLE_SQL --quiet`
3. **Grant Vertex AI Access to Spanner Service Agent (Authorized in Section 9):**
   - Grant `roles/aiplatform.user` to `serviceAccount:service-${GCP_PROJECT_NUMBER}@gcp-sa-spanner.iam.gserviceaccount.com` on `${GCP_PROJECT_ID}` for `ML.PREDICT`.
4. **Apply Multi-Modal Schema & Remote Model (`spanner/schema.sql` + rendered `spanner/model.sql.tmpl`):**
   - `gcloud spanner databases ddl update "${SPANNER_DATABASE}" --instance="${SPANNER_INSTANCE}" --project="${GCP_PROJECT_ID}" --ddl-file=spanner/schema.sql --quiet`
   - Render `spanner/model.sql.tmpl` with `${GCP_PROJECT_ID}` and `${GCP_REGION}` (`asia-southeast1`) via `envsubst` and apply with `gcloud spanner databases ddl update`.

### 3.2 Complete Multi-Modal Schema Blueprint (`spanner/schema.sql` & `spanner/model.sql.tmpl`)

#### A. Relational & Interleaved Hierarchy + Trap Table
- **`Plants`** (`PK: plant_id`) — `plant_name`, `region`, `country`, `tier`.
- **`ProductionLines`** (`PK: plant_id, line_id`, **`INTERLEAVE IN PARENT Plants`**) — `line_name`, `line_type` (`CNC_MILLING`, `ROBOTIC_WELD`, `THERMAL_CURE`), `status`.
- **`WorkOrders`** (`PK: plant_id, line_id, work_order_id`, **`INTERLEAVE IN PARENT ProductionLines`**) — `product_sku`, `target_units`, `scheduled_start`, `status`.
- **`ProductionBatches`** (`PK: plant_id, line_id, work_order_id, batch_id`, **`INTERLEAVE IN PARENT WorkOrders`**) —
  - `run_type` (`PRODUCTION`, `CALIBRATION`, `TEST_RUN`), `batch_status` (`COMPLETED`, `CANCELLED`, `IN_PROGRESS`), `units_produced`, `units_first_pass_ok`, `units_reworked_ok`, `units_scrapped`, `completed_at`, **`sensor_telemetry JSON`**.
  - Secondary Index: `CREATE INDEX IdxBatchesByPlantCompleted ON ProductionBatches(plant_id, line_id, completed_at DESC) STORING (batch_status, run_type, units_produced, units_first_pass_ok);` (accelerates Q2 localized reads).
- **`QualityInspections`** (`PK: plant_id, line_id, work_order_id, batch_id, inspection_id`, **`INTERLEAVE IN PARENT ProductionBatches`**) — `inspected_at`, `pass_flag`, `is_rework_pass`, `defect_code`, `inspector_notes`.
- **`ProductionBatches_Staging` (Lookalike Trap Table)** (`PK: batch_id`) — uncleaned/duplicate staging rows with misleading `units_passed` columns that trap un-grounded agents on Q1.
- **`Suppliers`** (`PK: supplier_id`) — `supplier_name`, `country`, `tier`, `risk_rating`, `contract_pricing_usd`.

#### B. Property Graph Nodes, Edges & `SupplyChainGraph`
- **Node Tables:** `Suppliers`, `ComponentLots` (`PK: lot_id`), `SubAssemblies` (`PK: subassembly_id`), `FinishedUnits` (`PK: unit_serial`), `Machines` (`PK: machine_id`), `ProductionBatches`.
- **Edge Tables:**
  - `SupplierSuppliesLot` (`supplier_id`, `lot_id`, `shipped_date`) — label `SUPPLIES`
  - `LotUsedInSubAssembly` (`lot_id`, `subassembly_id`, `qty_used`) — label `USED_IN`
  - `SubAssemblyInFinishedUnit` (`subassembly_id`, `unit_serial`, `installed_at`) — label `ASSEMBLED_INTO`
  - `MachineProducedBatch` (`machine_id`, `plant_id`, `line_id`, `work_order_id`, `batch_id`) — label `PRODUCED`
  - `BatchConsumedLot` (`plant_id`, `line_id`, `work_order_id`, `batch_id`, `lot_id`, `qty_consumed`) — label `CONSUMED`
- **Property Graph DDL:** `CREATE PROPERTY GRAPH SupplyChainGraph` connecting all node & edge tables with explicit `SOURCE KEY` / `DESTINATION KEY` references.

#### C. Full-Text Search (Search Indexes)
- **`MaintenanceLogs`** (`PK: log_id`) — `plant_id`, `line_id`, `machine_id`, `logged_at`, `technician_id`, `severity`, `log_notes STRING(MAX)`, `log_notes_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(log_notes)) HIDDEN`.
  - `CREATE SEARCH INDEX MaintenanceLogsSearchIdx ON MaintenanceLogs(log_notes_tokens) PARTITION BY plant_id ORDER BY logged_at DESC;`
- **`QualityIncidentReports`** (`PK: incident_id`) — `plant_id`, `batch_id`, `iso_clause`, `summary STRING(MAX)`, `summary_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(summary)) HIDDEN`.
  - `CREATE SEARCH INDEX QualityIncidentsSearchIdx ON QualityIncidentReports(summary_tokens);`

#### D. Vector & Hybrid Search + In-Database Vertex AI Remote Model
- **Remote Model (`spanner/model.sql.tmpl`):**
  - `CREATE MODEL TextEmbeddingModel` with `INPUT(content STRING(MAX), task_type STRING(MAX))` and `OUTPUT(embeddings STRUCT<statistics STRUCT<truncated BOOL, token_count FLOAT64>, values ARRAY<FLOAT64>>)` pointing to `//aiplatform.googleapis.com/projects/${GCP_PROJECT_ID}/locations/${GCP_REGION}/publishers/google/models/text-embedding-005` (`asia-southeast1`).
- **`DefectRootCauseLibrary`** (`PK: report_id`) — `plant_id`, `recorded_at`, `failure_category`, `machine_type`, `title`, `narrative STRING(MAX)`, `narrative_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(narrative)) HIDDEN`, `embedding ARRAY<FLOAT32>(vector_length=>768)`.
  - `CREATE SEARCH INDEX DefectLibrarySearchIdx ON DefectRootCauseLibrary(narrative_tokens);`
  - `CREATE VECTOR INDEX DefectLibraryVectorIdx ON DefectRootCauseLibrary(embedding) STORING (plant_id, recorded_at, failure_category, title) WHERE embedding IS NOT NULL OPTIONS(distance_type = 'COSINE', tree_depth = 2, num_leaves = 10);`

#### E. Semi-Structured `JSON` (`ProductionBatches.sensor_telemetry`)
- Non-obvious nested IoT JSON contract invisible to raw DDL:
  - `$.spindle_metrics.vibration_peak_rms_mm_s` (anomaly threshold `> 4.5 mm/s`)
  - `$.thermal_profile.bearing_temp_celsius` (anomaly threshold `> 85.0 °C`)
  - `$.plc_diagnostics.active_fault_codes` (JSON string array)
  - `$.calibration_meta.sensor_firmware_rev`

### 3.3 Deterministic Medium-Scale Data Loader (`spanner/load_data.py`)
- Seeded deterministically (`random.seed(42)`) so Q1–Q6 have exact verifiable ground truth:
  - **4 Plants** (`Plant-A` Singapore, `Plant-B` Penang, `Plant-C` Tokyo, `Plant-D` Munich), **16 Production Lines**, **400 Work Orders**, **~6,000 `ProductionBatches`** (~8% `CALIBRATION`/`TEST_RUN`, ~5% `CANCELLED`), **~6,000 `QualityInspections`**, **~1,500 dirty/duplicate trap rows in `ProductionBatches_Staging`**.
  - **~3,000 `MaintenanceLogs`** + **~500 `QualityIncidentReports`** with planted *"spindle bearing chatter"* and *"thermal shutdown"* entries for Q4.
  - **~1,000 `DefectRootCauseLibrary`** reports: **embeddings generated in fast Python batches via Vertex AI `text-embedding-005` (`asia-southeast1`)** before writing directly to Spanner, followed by a **1-row `ML.PREDICT(MODEL TextEmbeddingModel, ...)` smoke test** verifying query-time in-database embedding inference works end-to-end.
  - **~2,000 Graph Nodes & Edges** including planted downstream recall chains (`Supplier-X` → `Lot-409` → `SubAssemblies` → `FinishedUnits` for Q3) and planted high-vibration (`> 4.5 mm/s`) batches consuming `Supplier-X` lots linked to bearing-failure cases (for Q6).

---

## 4. Phase 2: Knowledge Catalog & Knowledge Studio Pure UI Templates (`catalog/`)

Per your design decision, `catalog/` provides **pure copy-pasteable UI templates and reference definitions** (no automated Context Set push script), ensuring learners experience Knowledge Catalog and **Knowledge Studio** UI directly while eliminating typos and guesswork:

1. **Sync Verification Check (`catalog/00_verify_spanner_sync.sh`):**
   - Verifies `@spanner` entries in `${GCP_REGION}` (`asia-southeast1`) have synced via `gcloud dataplex entries search 'system=CLOUD_SPANNER' --project="${GCP_PROJECT_ID}" --limit=50`.
2. **Copy-Pasteable Custom Aspect Type Templates (`catalog/aspect_types/`):**
   - `data-stewardship.json` (Global — `authoritative_status`, `domain_owner`, `business_domain`, `caveat_notes`)
   - `iot-json-schema.json` (Regional `asia-southeast1` — `json_column`, `schema_paths`, `engineering_units`, `anomaly_thresholds`)
   - `multimodal-query-contract.json` (Regional `asia-southeast1` — `modality`, `index_name`, `required_sql_filter`, `remote_model_name`, `distance_metric`, `recommended_function`)
   - `property-graph-spec.json` (Regional `asia-southeast1` — `graph_name`, `node_labels`, `edge_directions`, `recommended_hop_bounds`, `gql_entry_pattern`)
3. **Copy-Pasteable Custom Entry, Glossary & Entry Link Reference (`catalog/custom_entries/` & `catalog/glossary/`):**
   - Custom Entry Group (`apexforge-multimodal-assets`), Custom Entry Type (`spanner-property-graph`), Custom Entry (`supply-chain-graph`), Custom Entry Link Type (`backed-by-table`), and Business Glossary terms (`First-Pass Yield`, `FPY` synonym, `Lot Genealogy`, `Scrap Rate`, `Critical Non-Conformance`) with exact UI field values.
4. **Copy-Pasteable Knowledge Studio Context Set Templates (`catalog/context_set_templates/`):**
   - Ready-to-paste Markdown pages and **Spanner `PLAN`-verified golden queries** (GoogleSQL, bounded GQL, FTS `SEARCH()`, Hybrid `ML.PREDICT` + `APPROX_COSINE_DISTANCE` + `IS NOT NULL`, and JSON) for creating `apexforge-mfg-context` (`asia-southeast1`) directly in **Knowledge Studio UI**:
     - `00-agents-router.md`
     - `01-concept-yield-kpis-and-recall-sop.md`
     - `02-table-context-production-batches.md` (with golden Relational + JSON queries)
     - `03-graph-context-supply-chain-graph.md` (with golden bounded GQL recall query)
     - `04-table-context-maintenance-logs.md` (with golden FTS `SEARCH()` query)
     - `05-table-context-defect-root-cause-library.md` (with golden Hybrid `ML.PREDICT` + ANN `WHERE embedding IS NOT NULL` query)

---

## 5. Phase 3: ADK Agents, Dynamic Managed MCP Auth & Side-by-Side Web UI (`agent/` & `ui/`)

### 5.1 Dual ADK Agents (`agent/`)
Both agents use **`gemini-4-neon`** via Vertex AI **`global`** endpoint (`GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_LOCATION=global`) and share the dynamic ADC `header_provider`:

1. **`agent/common/mcp_auth.py` (Dynamic Refreshing `header_provider`):**
   - Uses ADK's official `McpToolset(..., header_provider=get_adc_headers)` callback.
   - Calls `google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])`, checks token validity/expiry on every MCP tool invocation, refreshes Workload Identity credentials transparently from the GKE metadata server, and returns `{"Authorization": f"Bearer {token}", "x-goog-user-project": project_id, "Accept": "application/json, text/event-stream"}`.
2. **`agent/common/telemetry.py`:**
   - Captures per-run structured metrics from ADK runner events: LLM turn count, input/output tokens, elapsed latency, chronological MCP tool-call trace (tool name, arguments, truncated output, error status), SQL/GQL queries executed, retry count, and Spanner `PLAN` execution-operator classification (`IndexScan` / `SearchIndex` / `VectorIndex` / `GraphScan` vs `TableScan`).
3. **`agent/baseline_spanner_agent/agent.py`:**
   - Wired **only** to **Spanner Managed MCP** (`https://spanner.googleapis.com/mcp`) via `StreamableHTTPConnectionParams` + `header_provider`.
   - Minimal system prompt specifying `${GCP_PROJECT_ID}`, `${SPANNER_INSTANCE}`, `${SPANNER_DATABASE}` with no domain rules, no JSON paths, no graph topology, and no Knowledge Catalog access.
4. **`agent/grounded_kc_spanner_agent/agent.py`:**
   - Wired to **both** **Knowledge Catalog Managed MCP** (`https://dataplex.googleapis.com/mcp`) and **Spanner Managed MCP** (`https://spanner.googleapis.com/mcp`) via `StreamableHTTPConnectionParams` + `header_provider`.
   - System prompt enforces the **Context-First Workflow**: search Context Set (`parent_entrygroup_type=context-set`) + broad catalog search (`search_entries`) → `lookup_context` (with `location="${GCP_REGION}"`) → apply KPI rules, JSON paths, FTS/ANN/`ML.PREDICT` contracts, and bounded GQL → validate via Spanner `PLAN` → execute.

### 5.2 Custom Side-by-Side Comparison Web UI (`ui/`)
A clean, self-contained **FastAPI + single-page HTML/CSS/JS** web application served on port `8000`:
- **Backend (`ui/app.py`):**
  - Hosts both ADK agents in-process via ADK `Runner` + `InMemorySessionService`.
  - Endpoints:
    - `GET /` — Serves the interactive Side-by-Side Comparison UI.
    - `GET /api/questions` — Returns pre-loaded **Q1–Q6** manufacturing prompts & modality badges from `eval/questions.yaml`.
    - `POST /api/run` (SSE streaming) — Runs `baseline_spanner_agent`, `grounded_kc_spanner_agent`, or **both in parallel**, streaming live tool-call traces, generated SQL/GQL, Spanner `PLAN` index-usage badges, turns/tokens/retries/latency, and final answers to the browser in real time.
    - `GET /healthz` — Kubernetes readiness/liveness probe endpoint.
- **Frontend (`ui/static/index.html`, `styles.css`, `app.js`):**
  - Clean executive/engineering dark-and-light responsive layout:
    - Top header showing live target (`apexforge_db @ asia-southeast1`, `gemini-4-neon @ global`) + **Before vs. After Delta Bar** (Turns saved, Retries eliminated, Index utilization).
    - **Q1–Q6 Quick-Run Bar** (clickable pills for Relational KPI, Interleaved Read, Spanner Graph GQL, Full-Text Search, Hybrid Vector + `ML.PREDICT`, and Cross-Modal JSON+Graph+Vector) + free-form question input + toggle to run *Baseline Only* (ideal for Session 1 testing before the ~6h sync!) or *Side-by-Side* (Session 2 post-sync!).
    - Two synchronized panes (**Baseline: Spanner MCP Only** on left vs. **Grounded: Knowledge Catalog + Spanner MCP** on right) with expandable MCP Tool Traces, syntax-highlighted SQL/GQL, Spanner `PLAN` operator badges, and Markdown-rendered final answers.

---

## 6. Phase 4: Public GKE Autopilot & Open HTTP Load Balancer Deployment (`deploy/`)

### 6.1 Subnet Secondary Ranges & Public GKE Autopilot Cluster (`deploy/01_create_gke_autopilot.sh`)
1. **Add Non-Overlapping Secondary IP Ranges to Existing `sg-gke-subnet` (`demo-vpc`, `asia-southeast1`):**
   - `gcloud compute networks subnets update "${GKE_SUBNET}" --project="${GCP_PROJECT_ID}" --region="${GCP_REGION}" --add-secondary-ranges="gke-pods-range=${GKE_PODS_CIDR},gke-services-range=${GKE_SERVICES_CIDR}" --quiet`
   - Default CIDRs: `GKE_PODS_CIDR=10.40.0.0/17`, `GKE_SERVICES_CIDR=10.40.128.0/20` (verified non-overlapping with existing `10.0.1.0/24`, `10.0.11.0/24`, `10.0.21.0/24`).
2. **Create Public GKE Autopilot Cluster inside `demo-vpc` / `sg-gke-subnet`:**
   - `gcloud container clusters create-auto "${GKE_CLUSTER_NAME}" --project="${GCP_PROJECT_ID}" --region="${GCP_REGION}" --network="${VPC_NAME}" --subnetwork="${GKE_SUBNET}" --cluster-secondary-range-name=gke-pods-range --services-secondary-range-name=gke-services-range --release-channel=regular --quiet`
   - Fetch credentials: `gcloud container clusters get-credentials "${GKE_CLUSTER_NAME}" --project="${GCP_PROJECT_ID}" --region="${GCP_REGION}" --quiet`

### 6.2 Dedicated GCP Service Account & Least-Privilege IAM (`deploy/02_setup_iam.sh`)
*(Explicitly authorized in Section 9 before execution)*
1. Create GCP Service Account: `adk-workshop-agent@${GCP_PROJECT_ID}.iam.gserviceaccount.com`.
2. Grant minimal project IAM roles to `adk-workshop-agent`:
   - `roles/spanner.databaseReader` (read-only Spanner SQL/GQL, `PLAN`/`PROFILE`, `ML.PREDICT`)
   - `roles/dataplex.catalogViewer` (Knowledge Catalog discovery/lookup)
   - `roles/dataplex.contentUser` (read Knowledge Studio Context Set)
   - `roles/aiplatform.user` (call `gemini-4-neon` on Vertex AI `global` endpoint)
   - `roles/serviceusage.serviceUsageConsumer` (`x-goog-user-project` quota attribution for Managed MCP)
3. Bind Kubernetes SA `apexforge/adk-workshop-sa` → `adk-workshop-agent` via `roles/iam.workloadIdentityUser` (`serviceAccount:${GCP_PROJECT_ID}.svc.id.goog[apexforge/adk-workshop-sa]`).

### 6.3 Container Image Build & Kubernetes Manifests (`deploy/`)
- **Artifact Registry (`deploy/03_build_push.sh`):** Create Docker repo `apexforge-workshop` in `asia-southeast1` and build/push `deploy/Dockerfile` (`python:3.12-slim` + `uvicorn ui.app:app --host 0.0.0.0 --port 8000`) via Cloud Build.
- **Parameterized K8s Manifests (`deploy/k8s/*.yaml.tmpl`, rendered via `envsubst` by `deploy/04_deploy_k8s.sh`):**
  - `namespace.yaml` (`apexforge`)
  - `serviceaccount.yaml.tmpl` (`adk-workshop-sa` annotated with `iam.gserviceaccount.com/gcp-service-account: adk-workshop-agent@${GCP_PROJECT_ID}.iam.gserviceaccount.com`)
  - `deployment.yaml.tmpl` (Autopilot requests: `cpu: 500m`, `memory: 1Gi`, `ephemeral-storage: 1Gi`; env vars `GCP_PROJECT_ID`, `GOOGLE_CLOUD_LOCATION=global`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `AGENT_MODEL=gemini-4-neon`, `SPANNER_INSTANCE`, `SPANNER_DATABASE`, `KC_LOCATION=asia-southeast1`, `KC_CONTEXT_SET_ID=apexforge-mfg-context`; `/healthz` probes)
  - `service.yaml` (**Open Public HTTP Load Balancer**: `type: LoadBalancer`, `port: 80` → `targetPort: 8000`, TCP/HTTP only, zero HTTPS, zero passcode/IP restriction — directly accessible at `http://<EXTERNAL_IP>`).

---

## 7. Phase 5: Automated 6-Question Benchmark Harness (`eval/`)

- **`eval/questions.yaml`**: Exact definitions of **Q1–Q6** (Relational KPI + trap table, Interleaved localized read, Spanner Graph bounded recall, Full-Text Search, Hybrid Vector + `ML.PREDICT`, Cross-Modal JSON + Graph + Vector), ground-truth verification queries, and expected Spanner `PLAN` index-operator rules.
- **`eval/run_benchmark.py`**:
  - Supports `--mode baseline` (Session 1 immediate baseline test), `--mode grounded`, or `--mode compare` (Session 2 full side-by-side Scorecard).
  - Outputs `eval/results/scorecard.md` and `eval/results/trace.json` comparing Ground-Truth Accuracy, LLM Turns, MCP Tool Calls, SQL/GQL Error Retries, Input/Output Tokens, Latency, and Spanner `PLAN`/`PROFILE` Index Usage.

---

## 8. Complete Planned Repository Structure

```text
knowlege-catalog-with-spanner/
├── .env.example                               # Parameterized template (project, region, VPC, subnet, model)
├── .gitignore                                 # Ignores .env, venv, eval/results, rendered temp files
├── env.sh                                     # Helper sourcing .env & exporting defaults
├── README.md                                  # Workshop overview, 2-session self-paced roadmap & quickstart
├── docs/
│   ├── workshop-plan.md                       # High-level conceptual blueprint
│   ├── implementation-plan.md                 # This finalized implementation plan
│   ├── terminology-guide.md                   # Visual reference: KC terms, analogies & ApexForge mapping
│   └── spanner-kc-integration.md              # Deep dive: @spanner auto-sync (~6h), regions, IAM & lifecycle
├── modules/
│   ├── 00-setup/README.md                     # Spanner Enterprise (asia-southeast1), Remote Model, Data & GKE UI deploy
│   ├── 01-baseline-agent/README.md            # Testing Baseline Agent via GKE HTTP UI + automated benchmark
│   ├── 02-kc-spanner-discovery/README.md      # ~6h Sync Checkpoint, @spanner tour & Context Gap Audit
│   ├── 03-aspects-glossary-links/README.md    # Pure UI walkthrough: Aspects, Custom Graph Entry, Glossary & Links
│   ├── 04-knowledge-studio-context/README.md  # Pure UI walkthrough: Knowledge Studio Context Set curation
│   ├── 05-grounded-agent-benchmark/README.md  # Side-by-Side GKE UI + Before/After Scorecard comparison
│   └── 06-production-operations/README.md     # Knowledge Studio IAM, instance moves & full teardown
├── spanner/
│   ├── 01_provision_spanner.sh                # gcloud Spanner Enterprise (100 PU, asia-southeast1) + DDL
│   ├── schema.sql                             # Interleaved tables, trap table, SupplyChainGraph, Search & Vector indexes
│   ├── model.sql.tmpl                         # CREATE MODEL TextEmbeddingModel (text-embedding-005 @ asia-southeast1)
│   └── load_data.py                           # Deterministic data loader + Vertex AI batch embedder + ML.PREDICT smoke test
├── catalog/
│   ├── 00_verify_spanner_sync.sh              # Checks @spanner sync readiness in asia-southeast1
│   ├── aspect_types/                          # 4 copy-pasteable Aspect Type JSON templates
│   ├── custom_entries/                        # Copy-pasteable SupplyChainGraph Custom Entry & Link specs
│   ├── glossary/                              # Copy-pasteable Manufacturing Glossary terms & definitions
│   └── context_set_templates/                 # Copy-pasteable Knowledge Studio Context Set Markdown & golden queries
├── agent/
│   ├── requirements.txt
│   ├── common/
│   │   ├── mcp_auth.py                        # ADK McpToolset header_provider with dynamic ADC/WI token refresh
│   │   └── telemetry.py                       # ADK event telemetry & Spanner PLAN operator classifier
│   ├── baseline_spanner_agent/
│   │   ├── __init__.py
│   │   └── agent.py                           # gemini-4-neon (global) + Spanner Managed MCP only
│   └── grounded_kc_spanner_agent/
│       ├── __init__.py
│       └── agent.py                           # gemini-4-neon (global) + Knowledge Catalog MCP + Spanner MCP
├── ui/
│   ├── app.py                                 # FastAPI SSE backend hosting Baseline & Grounded ADK agents
│   └── static/
│       ├── index.html                         # Side-by-Side Comparison Web UI (Q1-Q6 quick-run + custom prompt)
│       ├── styles.css
│       └── app.js
├── deploy/
│   ├── Dockerfile                             # Container running FastAPI Side-by-Side UI (:8000)
│   ├── 01_create_gke_autopilot.sh             # Adds secondary ranges to sg-gke-subnet & creates public Autopilot cluster
│   ├── 02_setup_iam.sh                        # Creates adk-workshop-agent SA + least-privilege IAM + WI binding
│   ├── 03_build_push.sh                       # Creates AR repo & runs Cloud Build
│   ├── 04_deploy_k8s.sh                       # Renders templates with envsubst & applies K8s manifests
│   └── k8s/
│       ├── namespace.yaml
│       ├── serviceaccount.yaml.tmpl
│       ├── deployment.yaml.tmpl
│       └── service.yaml                       # Open Public HTTP LoadBalancer (:80 -> :8000)
├── eval/
│   ├── questions.yaml                         # Q1-Q6 definitions, ground truth & Spanner PLAN checks
│   └── run_benchmark.py                       # Automated Baseline / Grounded / Compare Scorecard runner
└── scripts/
    └── cleanup.sh                             # Interactive teardown of GKE, LB, Spanner, AR & custom KC resources
```

---

## 9. Uninterrupted Session 1 Execution Sequence (Pending Your Final Approval)

Once you approve this plan and authorize the GCP resource & IAM operations below, I will execute **Session 1 end-to-end without pausing**:

1. **Generate Full Local Repository:** Create `.env.example`, local gitignored `.env` (`driven-rig-474510-s8`), all Spanner DDL/loader files, pure-UI `catalog/` templates, ADK agents (`gemini-4-neon` + Managed MCP `header_provider`), Custom Side-by-Side Comparison FastAPI UI, GKE deployment scripts/manifests, `eval/` benchmark harness, `docs/` reference guides, `modules/00..06/` READMEs, and `scripts/cleanup.sh`.
2. **Provision & Seed Multi-Modal Spanner (Starts ~6h Sync Clock First!):**
   - Create `apexforge-mfg-instance` (`regional-asia-southeast1`, `ENTERPRISE`, `100` PUs) and `apexforge_db`.
   - Grant `roles/aiplatform.user` to `service-379924935547@gcp-sa-spanner.iam.gserviceaccount.com`.
   - Apply `spanner/schema.sql` + `TextEmbeddingModel` (`text-embedding-005` @ `asia-southeast1`).
   - Run `spanner/load_data.py` (~6,000 batches, ~3,000 logs, ~1,000 embedded failure reports, ~2,000 graph nodes/edges) + `ML.PREDICT` smoke test.
3. **Provision Public GKE Autopilot & Deploy Side-by-Side UI:**
   - Add `gke-pods-range=10.40.0.0/17` and `gke-services-range=10.40.128.0/20` to `demo-vpc / sg-gke-subnet`.
   - Create public GKE Autopilot cluster `apexforge-adk-cluster` (`asia-southeast1`).
   - Create GCP Service Account `adk-workshop-agent@driven-rig-474510-s8.iam.gserviceaccount.com`, grant the 5 least-privilege IAM roles (`spanner.databaseReader`, `dataplex.catalogViewer`, `dataplex.contentUser`, `aiplatform.user`, `serviceusage.serviceUsageConsumer`), and bind `apexforge/adk-workshop-sa` via `roles/iam.workloadIdentityUser`.
   - Create Artifact Registry repo `apexforge-workshop`, build & push container via Cloud Build, apply K8s manifests, and wait for the public HTTP LoadBalancer IP (`http://<EXTERNAL_IP>`).
4. **Verify Baseline Agent & Live UI (Session 1 Verification):**
   - Smoke-test the public HTTP UI (`GET /healthz`, `GET /api/questions`, and live Baseline Agent query through `/api/run`).
   - Run `eval/run_benchmark.py --mode baseline` to record your Baseline Scorecard (`eval/results/scorecard_baseline.md`).
   - Report the live `http://<EXTERNAL_IP>` URL, Spanner sync start timestamp, and exact Session 2 verification command for your post-sync end-to-end test (~6 hours later).

### Explicit Authorization Requested Before Starting
Please reply to approve this finalized implementation plan and authorize:
1. Provisioning **Spanner Enterprise (100 PUs)**, **Public GKE Autopilot**, **Artifact Registry**, and **External HTTP Load Balancer** in `driven-rig-474510-s8` (`asia-southeast1`), plus adding secondary IP ranges to `sg-gke-subnet`.
2. Applying the **IAM bindings** listed in Sections 3.1 and 6.2 (`roles/aiplatform.user` on Spanner service agent; creating `adk-workshop-agent` SA with the 5 least-privilege roles + Workload Identity binding).
