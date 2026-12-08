# Module 4: Curating an Agent-Ready Context Set in Knowledge Studio

**Estimated Time:** 45 minutes *(Session 2 — Knowledge Studio UI)*

## Objectives
Package bounded, progressive-disclosure domain context and verified multi-modal golden queries into a **Knowledge Studio Context Set** (`apexforge-mfg-context`) that grounds our ADK agent with minimal tokens and zero hallucinations.

## Step 1: Create the Context Set in Knowledge Studio
1. In Google Cloud Console, open **Knowledge Catalog → Knowledge Studio → Context sets**.
2. Click **Create context set**:
   - **Display name:** `ApexForge Manufacturing Context`
   - **Context set ID:** `apexforge-mfg-context`
   - **Location:** `asia-southeast1` *(matches `@spanner` and `apexforge-multimodal-assets` for regional `reference` Entry Links)*

## Step 2: Populate Progressive-Disclosure Pages & Golden Queries
Copy-paste the verified templates from `catalog/context_set_templates/` into Knowledge Studio:
1. **Root Router (`agents`):** [00-agents-router.md](../../catalog/context_set_templates/00-agents-router.md)
2. **Concept Doc (`Yield KPIs & Recall SOP`):** [01-concept-yield-kpis-and-recall-sop.md](../../catalog/context_set_templates/01-concept-yield-kpis-and-recall-sop.md)
3. **Table Context (`ProductionBatches`):** [02-table-context-production-batches.md](../../catalog/context_set_templates/02-table-context-production-batches.md) — link via `reference` to `@spanner` `ProductionBatches` and add the 3 golden SQL/JSON queries.
4. **Graph Context (`SupplyChainGraph`):** [03-graph-context-supply-chain-graph.md](../../catalog/context_set_templates/03-graph-context-supply-chain-graph.md) — link via `reference` to `apexforge-multimodal-assets / supply-chain-graph` and add the golden GQL queries.
5. **Table Context (`MaintenanceLogs`):** [04-table-context-maintenance-logs.md](../../catalog/context_set_templates/04-table-context-maintenance-logs.md) — link via `reference` to `@spanner` `MaintenanceLogs` and add the golden FTS `SEARCH()` query.
6. **Table Context (`DefectRootCauseLibrary`):** [05-table-context-defect-root-cause-library.md](../../catalog/context_set_templates/05-table-context-defect-root-cause-library.md) — link via `reference` to `@spanner` `DefectRootCauseLibrary` and add the golden `ML.PREDICT` + Vector queries.

## Step 3: Visually Inspect the Active Context Graph & Grant Agent Read Access
1. Open **Knowledge Studio → New chat** and inspect the visual **Context Graph** connecting your Context Set docs, `@spanner` tables, `SupplyChainGraph`, and Glossary terms.
2. Verify that `adk-workshop-agent@<GCP_PROJECT_ID>.iam.gserviceaccount.com` has **`roles/dataplex.contentUser`** on `apexforge-mfg-context` (already granted at project level in Module 0, or grant directly on the Context Set IAM tab).

➡️ **Next:** [Module 5: Grounded Agent & Before/After Benchmark](../05-grounded-agent-benchmark/README.md)
