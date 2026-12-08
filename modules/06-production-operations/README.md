# Module 6: Production Operations, IAM Governance & Resource Cleanup

**Estimated Time:** 20 minutes

## 1. Production IAM Architecture Checklist
- **Least-Privilege Agent Service Account (`adk-workshop-agent` via GKE Workload Identity):**
  - `roles/mcp.toolUser` (required for `mcp.googleapis.com/tools.call` on Google Cloud Managed MCP servers)
  - `roles/spanner.viewer` + `roles/spanner.databaseReader` (strictly read-only DDL inspection + SQL/GQL execution — blocks DML/DDL writes!)
  - `roles/dataplex.catalogViewer` (reads `@spanner`, custom entries, aspects, glossary)
  - `roles/dataplex.contentUser` (reads Knowledge Studio Context Sets — **note:** not included in `roles/dataplex.catalogAdmin`!)
  - `roles/aiplatform.user` (calls `gemini-4-neon` on Vertex AI `global` endpoint)
  - `roles/serviceusage.serviceUsageConsumer` (`x-goog-user-project` quota attribution for Managed MCP)
- **Dynamic Token Refresh:** Always use ADK's `McpToolset(..., header_provider=get_adc_headers)` rather than static startup headers so long-running GKE pods never hit 60-minute OAuth2 token expiration.

## 2. Lifecycle & Spanner Schema Evolution
- **Automatic `@spanner` Sync Window:** Newly created Spanner tables typically appear in `@spanner` within **1–5 minutes** (Property Graph entries may take slightly longer; Google Cloud's documented periodic sync window is up to **~6 hours**). After Spanner DDL changes, verify updates appear in `@spanner` (`./catalog/00_verify_spanner_sync.sh`) before linking new columns.
- **Spanner Instance Configuration Moves:** Moving a Spanner instance deletes source `@spanner` entries and aspects. Always **Export** custom aspects (`gcloud dataplex entries lookup --view=all`) → **Move** → wait for destination `@spanner` sync → **Import** (`gcloud dataplex entries update-aspects`).
- **Continuous Context Governance:** Re-run `eval/run_benchmark.py --mode compare` in CI whenever schemas or Context Set rules change.

## 3. Tear Down Workshop Resources (Stop Billing)
When you are finished with the workshop, remove custom Knowledge Catalog resources first (optional, preserves `@spanner` until Spanner itself is deleted) and then tear down the GCP infrastructure:
```bash
./scripts/reset_knowledge_catalog.sh   # removes Context Set, Glossary, Custom Aspects/Entries/Types
./scripts/cleanup.sh                   # removes GKE Autopilot, Spanner Enterprise, Artifact Registry, SA
```

---

⬅️ **Previous:** [Module 5: Grounded Agent & Before/After Benchmark](../05-grounded-agent-benchmark/README.md) · 🏠 [Workshop Home](../../README.md)
