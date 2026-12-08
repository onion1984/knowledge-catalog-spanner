# Module 1: The Baseline — Watching an Un-Grounded ADK Agent Struggle

**Estimated Time:** 30 minutes *(No Knowledge Catalog Curation Yet)*

## Objectives
Experience firsthand why giving an LLM raw Spanner DDL (`get_database_ddl`) without Knowledge Catalog produces low accuracy, high LLM turn counts, and inefficient Spanner query plans.

## Step 1: Test the Baseline Agent in the Public HTTP Side-by-Side UI
1. Open **`http://<EXTERNAL_IP>`** in your browser.
2. In the top-right execution toggle, select **Baseline Only** (since Knowledge Catalog has not synced or been curated yet).
3. Click **Q1 (Relational KPI + Trap Table)**, **Q3 (Spanner Graph GQL)**, and **Q6 (JSON + Graph + Vector)**.
4. Observe the **Live MCP Tool Trace** and **Spanner Execution Plan Operators**:
   - Does it fall for `ProductionBatches_Staging` or include `CALIBRATION`/`TEST_RUN` batches?
   - Does it struggle to discover `SupplyChainGraph` edge directions or `sensor_telemetry` JSON paths?
   - Does it fall back to `LIKE '%...%'` full-table scans on `MaintenanceLogs` (Q4)?

## Step 2: Capture Your Automated Baseline Scorecard
Run the 6-question automated benchmark against the Baseline Agent:
```bash
source ./env.sh
.venv/bin/python eval/run_benchmark.py --mode baseline
cat eval/results/scorecard_baseline.md
```
Keep `eval/results/scorecard_baseline.md`—you will compare against it directly in Module 5!

## ⏳ Sync Checkpoint (Typically 1–5 Minutes; Up to ~6 Hours Max)
Newly created Cloud Spanner tables typically appear automatically in Knowledge Catalog (`@spanner`) within **1–5 minutes** (so by the time you finish Module 1, your tables are usually already synced!). Property Graph entries (`SupplyChainGraph`) can take slightly longer, and Google Cloud's documented periodic sync cadence is up to **~6 hours** with no manual trigger. Check readiness before starting Module 2:
```bash
./catalog/00_verify_spanner_sync.sh
```
Once `@spanner` entries for `apexforge_db` tables appear, continue directly to **Module 2**.

---

⬅️ **Previous:** [Module 0: Setup](../00-setup/README.md) · 🏠 [Workshop Home](../../README.md) · ➡️ **Next:** [Module 2: Knowledge Catalog 101 & `@spanner` Discovery](../02-kc-spanner-discovery/README.md)
