# Module 0: Environment, Multi-Modal Spanner & GKE UI Setup

**Estimated Time:** 25 minutes

## Objectives
1. Configure `.env` for your Google Cloud project and region (`asia-southeast1` default).
2. Provision the **Spanner Enterprise (100 PUs)** multi-modal manufacturing database (`apexforge_db`) and seed it—triggering Cloud Spanner's automatic metadata sync to Knowledge Catalog (`@spanner`, typically **1–5 minutes** for new tables; up to ~6 hours documented max).
3. Deploy the **Side-by-Side Comparison Web UI** to a public **GKE Autopilot** cluster exposed over HTTP (`http://<EXTERNAL_IP>`).

## Step 1: Configure Environment Variables
```bash
cp .env.example .env
# Edit .env with your GCP_PROJECT_ID, VPC_NAME, and GKE_SUBNET
source ./env.sh
```

## Step 2: Provision & Seed Multi-Modal Spanner (Start Automatic `@spanner` Sync First)
```bash
./spanner/01_provision_spanner.sh

# Create local Python virtual environment and seed medium-scale data (~2-3 min)
uv venv .venv && uv pip install --default-index https://pypi.org/simple --python .venv/bin/python -r requirements.txt
.venv/bin/python spanner/load_data.py
```
Verify the script outputs:
- 6,000 `ProductionBatches`, 6,000 `QualityInspections`, 1,500 `ProductionBatches_Staging`
- ~2,800 `SupplyChainGraph` nodes/edges (including `Supplier-X -> Lot-409` recall chain)
- 3,000 `MaintenanceLogs`, 500 `QualityIncidentReports`
- 1,000 embedded `DefectRootCauseLibrary` reports + **`[OK] ML.PREDICT smoke test passed: [[768, ...]]`**

## Step 3: Deploy the Side-by-Side Comparison UI to GKE Autopilot
```bash
./deploy/01_create_gke_autopilot.sh
./deploy/02_setup_iam.sh
./deploy/03_build_push.sh
./deploy/04_deploy_k8s.sh
```
Save the printed **`http://<EXTERNAL_IP>`** URL for Module 1 and Module 5!

---

🏠 [Workshop Home](../../README.md) · ➡️ **Next:** [Module 1: Baseline Agent](../01-baseline-agent/README.md)
