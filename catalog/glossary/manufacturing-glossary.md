# Business Glossary Template: `apexforge-mfg-glossary`

Create this Business Glossary in **Knowledge Catalog → Manage metadata → Glossaries** (Location: `asia-southeast1`) and link the terms to physical `@spanner` columns using **`definition`** Entry Links and to each other using **`synonym`** Entry Links.

## Glossary Metadata
- **Glossary ID:** `apexforge-mfg-glossary`
- **Display Name:** `ApexForge Manufacturing Glossary`
- **Description:** `Authoritative business definitions, KPI formulas, and quality engineering terminology for ApexForge smart factories.`

## Categories & Terms

### Category 1: Production & Yield KPIs
1. **Term: `First-Pass Yield`**
   - **Overview / Formula:** Percentage of manufactured units passing quality inspection on the first attempt without rework or scrap.
   - **Exact Calculation Rule:** `ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2)` from authoritative table `ProductionBatches` ONLY, filtered strictly to `run_type = 'PRODUCTION'` AND `batch_status = 'COMPLETED'`. Never include `CALIBRATION`, `TEST_RUN`, `CANCELLED`, or `units_reworked_ok`. Never query `ProductionBatches_Staging`.
   - **Entry Links:**
     - `synonym` ↔ Term `FPY`
     - `definition` ← `@spanner` `ProductionBatches` (column `units_first_pass_ok` and table entry)
2. **Term: `FPY`**
   - **Overview:** Standard shop-floor abbreviation for **First-Pass Yield**.
   - **Entry Links:** `synonym` ↔ Term `First-Pass Yield`
3. **Term: `Scrap Rate`**
   - **Overview:** Percentage of units permanently rejected (`SUM(units_scrapped) / NULLIF(SUM(units_produced), 0)`) on completed `PRODUCTION` batches.
   - **Entry Links:** `definition` ← `@spanner` `ProductionBatches.units_scrapped`

### Category 2: Supply Chain & Quality Traceability
4. **Term: `Lot Genealogy`**
   - **Overview:** End-to-end Bill of Materials (BOM) and component lot lineage connecting upstream raw material suppliers (`Supplier`) through `ComponentLot` and `SubAssembly` to shipped `FinishedUnit` serials. Modeled in Cloud Spanner as `SupplyChainGraph`.
   - **Entry Links:** `related` ↔ `@spanner` `SupplyChainGraph`
5. **Term: `Critical Non-Conformance`**
   - **Overview:** Any batch or maintenance event breaching ISO/AS9100 operational tolerances, including spindle vibration `> 4.5 mm/s RMS`, bearing temperature `> 85.0 °C`, or `CRITICAL` maintenance logs documenting spindle chatter or thermal shutdown.
   - **Entry Links:** `definition` ← `@spanner` `QualityIncidentReports` & `MaintenanceLogs`
