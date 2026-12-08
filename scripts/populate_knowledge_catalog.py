#!/usr/bin/env python3
"""Fast-forward script to populate all custom Knowledge Catalog & Knowledge Studio resources
for Modules 3 & 4 (idempotent; preserves existing @spanner auto-harvested metadata).

Creates / updates:
  Module 3:
    1. 4 Custom Aspect Types (`data-stewardship` @ global; `iot-json-schema`,
       `multimodal-query-contract`, `property-graph-spec` @ KC_LOCATION)
    2. Custom Aspects attached onto 5 auto-harvested `@spanner` entries
       (`ProductionBatches_Staging`, `ProductionBatches`, `MaintenanceLogs`,
       `DefectRootCauseLibrary`, `SupplyChainGraph`)
    3. Custom Entry Group (`apexforge-multimodal-assets`), Custom Entry Type
       (`spanner-remote-ml-model`), Custom Entry (`text-embedding-model`), and
       `related` Entry Link to `@spanner` `DefectRootCauseLibrary`
    4. Business Glossary (`apexforge-mfg-glossary`), 5 manufacturing terms,
       and `synonym` / `definition` Entry Links
  Module 4:
    5. Knowledge Studio Context Set (`apexforge-mfg-context`, type="context-set"),
       6 progressive-disclosure pages from `catalog/context_set_templates/`,
       golden SQL/GQL queries (`dataplex-types.global.queries`), 4 `reference`
       Entry Links to `@spanner`, and 9 cross-document `related` Entry Links

Usage:
  ./scripts/populate_knowledge_catalog.sh                  # populate Modules 3 & 4
  ./scripts/populate_knowledge_catalog.sh --module3-only   # populate Module 3 only
  ./scripts/populate_knowledge_catalog.sh --module4-only   # populate Module 4 only
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import google.auth
import google.auth.transport.requests
import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_REST = "https://dataplex.googleapis.com/v1"
MCP_URL = "https://dataplex.googleapis.com/mcp"

ASPECT_TYPE_SPECS = [
    (
        "global",
        "data-stewardship",
        "Data Stewardship",
        "Marks entries as AUTHORITATIVE vs. STAGING_DO_NOT_USE with domain owner and KPI caveat notes.",
        "data-stewardship.json",
    ),
    (
        "regional",
        "iot-json-schema",
        "IoT JSON Telemetry Schema",
        "Documents nested JSON paths, engineering units, and anomaly thresholds inside sensor_telemetry.",
        "iot-json-schema.json",
    ),
    (
        "regional",
        "multimodal-query-contract",
        "Multi-Modal Query Contract",
        "Documents required Spanner Search/Vector indexes, predicates, remote ML models, and query anti-patterns.",
        "multimodal-query-contract.json",
    ),
    (
        "regional",
        "property-graph-spec",
        "Spanner Property Graph Spec",
        "Documents GQL node labels, directed edges, hop bounds, and recall patterns for Spanner Property Graphs.",
        "property-graph-spec.json",
    ),
]


def resolve_project_number(project_id: str) -> str:
    env_num = os.environ.get("GCP_PROJECT_NUMBER", "").strip()
    if env_num:
        return env_num
    return subprocess.check_output(
        ["gcloud", "projects", "describe", project_id, "--format=value(projectNumber)"],
        text=True,
    ).strip()


class DataplexPopulator:
    def __init__(self, project_id: str, project_number: str, location: str, instance_id: str, database_id: str) -> None:
        self.project_id = project_id
        self.project_number = project_number
        self.location = location
        self.instance_id = instance_id
        self.database_id = database_id
        self.creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        self.creds.refresh(google.auth.transport.requests.Request())
        self.http = httpx.Client(timeout=30.0)

    def _headers(self, mcp: bool = False) -> dict[str, str]:
        if not self.creds.valid or self.creds.expired:
            self.creds.refresh(google.auth.transport.requests.Request())
        hdrs = {
            "Authorization": f"Bearer {self.creds.token}",
            "x-goog-user-project": self.project_id,
            "Content-Type": "application/json",
        }
        if mcp:
            hdrs["Accept"] = "application/json, text/event-stream"
        return hdrs

    @staticmethod
    def _safe_json(r: httpx.Response) -> dict[str, Any]:
        if not r.content:
            return {}
        try:
            return r.json()
        except Exception:
            return {"raw": r.text[:400]}

    def rest_get(self, path: str, params: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        r = self.http.get(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), params=params)
        return r.status_code, self._safe_json(r)

    def rest_post(self, path: str, body: dict[str, Any], params: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        r = self.http.post(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), params=params, json=body)
        return r.status_code, self._safe_json(r)

    def rest_patch(self, path: str, body: dict[str, Any], params: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        r = self.http.patch(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), params=params, json=body)
        return r.status_code, self._safe_json(r)

    def wait_rest_lro(self, op: dict[str, Any], label: str) -> None:
        op_name = op.get("name")
        if not op_name or op.get("done"):
            return
        for _ in range(120):
            st, data = self.rest_get(op_name)
            if st >= 400:
                raise RuntimeError(f"Failed polling LRO {label} (HTTP {st}): {data}")
            if data.get("done"):
                if "error" in data:
                    raise RuntimeError(f"LRO {label} failed: {data['error']}")
                return
            time.sleep(2)
        raise TimeoutError(f"Timed out waiting for LRO {label}: {op_name}")

    def mcp_call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "jsonrpc": "2.0",
            "id": int(time.time() * 1000) % 1000000,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
        r = self.http.post(MCP_URL, headers=self._headers(mcp=True), json=payload)
        if r.status_code >= 400:
            raise RuntimeError(f"MCP {tool_name} HTTP {r.status_code}: {r.text[:500]}")
        body = self._safe_json(r)
        res = body.get("result", {})
        if res.get("isError"):
            raise RuntimeError(f"MCP {tool_name} error: {res}")
        return res

    def spanner_table_entry(self, table: str) -> str:
        return (
            f"projects/{self.project_number}/locations/{self.location}/entryGroups/@spanner/entries/"
            f"spanner.googleapis.com/projects/{self.project_id}/instances/{self.instance_id}/databases/{self.database_id}/tables/{table}"
        )

    def spanner_graph_entry(self, graph: str) -> str:
        return (
            f"projects/{self.project_number}/locations/{self.location}/entryGroups/@spanner/entries/"
            f"spanner.googleapis.com/projects/{self.project_id}/instances/{self.instance_id}/databases/{self.database_id}/graphs/{graph}"
        )

    @staticmethod
    def _aspect_type_path(aspect_key: str) -> str:
        p, loc, tid = aspect_key.split(".", 2)
        tid = tid.split("@")[0]
        return f"projects/{p}/locations/{loc}/aspectTypes/{tid}"

    def entry_exists(self, entry_name: str) -> bool:
        st, _ = self.rest_get(
            f"projects/{self.project_id}/locations/{self.location}:lookupEntry",
            params={"entry": entry_name},
        )
        return st == 200

    def verify_spanner_sync(self) -> None:
        check_entry = self.spanner_table_entry("ProductionBatches")
        if not self.entry_exists(check_entry):
            print(
                f"ERROR: Auto-harvested @spanner entry for ProductionBatches was not found in {self.location}.\n"
                "Cloud Spanner metadata sync to Knowledge Catalog has not completed yet.\n"
                "Run `./catalog/00_verify_spanner_sync.sh` to check sync status first.",
                file=sys.stderr,
            )
            sys.exit(1)

    def patch_spanner_aspects(self, entry_name: str, aspects: dict[str, dict[str, Any]]) -> None:
        body = {
            "aspects": {
                k: {"aspectType": self._aspect_type_path(k), "data": v}
                for k, v in aspects.items()
            }
        }
        for attempt in range(5):
            st, data = self.rest_patch(entry_name, body, params={"updateMask": "aspects"})
            if st < 400:
                print(f"  [OK] Attached {len(aspects)} aspect(s) -> @spanner/{entry_name.split('/')[-1]}")
                return
            msg = str(data.get("error", {}).get("message", data))
            if st == 400 and "Unknown property" in msg and attempt < 4:
                print(f"  [WAIT] Waiting for updated global Aspect Type schema to propagate ({attempt + 1}/4)...")
                time.sleep(5)
                continue
            raise RuntimeError(f"PATCH {entry_name} failed (HTTP {st}): {data}")

    # ------------------------------------------------------------------
    # MODULE 3: Custom Aspect Types, Aspects, Custom Entry, Glossary
    # ------------------------------------------------------------------
    def populate_module3(self, custom_eg: str, glossary_id: str) -> None:
        print("\n=== MODULE 3 — Step 1: Create 4 Custom Aspect Types ===")
        at_dir = REPO_ROOT / "catalog" / "aspect_types"
        for scope, at_id, display_name, desc, filename in ASPECT_TYPE_SPECS:
            at_loc = "global" if scope == "global" else self.location
            template = json.loads((at_dir / filename).read_text(encoding="utf-8"))
            at_path = f"projects/{self.project_id}/locations/{at_loc}/aspectTypes/{at_id}"
            st, data = self.rest_post(
                f"projects/{self.project_id}/locations/{at_loc}/aspectTypes",
                {
                    "displayName": display_name,
                    "description": desc,
                    "metadataTemplate": template,
                },
                params={"aspectTypeId": at_id},
            )
            if st in (200, 201):
                self.wait_rest_lro(data, f"aspectType/{at_id}")
                print(f"  [OK] Created Aspect Type: {at_id} ({at_loc})")
            elif st == 409:
                # Check if an existing (e.g. manually created) Aspect Type is missing fields from our template
                gst, existing = self.rest_get(at_path)
                if gst == 200:
                    cur_tpl = existing.get("metadataTemplate") or {}
                    cur_fields = list(cur_tpl.get("recordFields") or [])
                    cur_names = {f.get("name") for f in cur_fields}
                    missing = [f for f in template.get("recordFields", []) if f.get("name") not in cur_names]
                    if missing:
                        next_idx = max((int(f.get("index", 0)) for f in cur_fields), default=0) + 1
                        for mf in missing:
                            field_copy = json.loads(json.dumps(mf))
                            field_copy["index"] = next_idx
                            # Adding new required fields to an existing Aspect Type is rejected by Dataplex;
                            # keep newly merged fields optional for backward-compatible schema evolution.
                            if "constraints" in field_copy:
                                field_copy["constraints"]["required"] = False
                            cur_fields.append(field_copy)
                            next_idx += 1
                        merged_tpl = {
                            "name": cur_tpl.get("name") or template.get("name", at_id),
                            "type": cur_tpl.get("type", "record"),
                            "recordFields": cur_fields,
                        }
                        pst, pdata = self.rest_patch(
                            at_path,
                            {
                                "displayName": existing.get("displayName") or display_name,
                                "description": existing.get("description") or desc,
                                "metadataTemplate": merged_tpl,
                            },
                            params={"updateMask": "metadataTemplate,displayName,description"},
                        )
                        if pst in (200, 201):
                            self.wait_rest_lro(pdata, f"patch aspectType/{at_id}")
                            added = ", ".join(m["name"] for m in missing)
                            print(f"  [OK] Updated existing Aspect Type {at_id} ({at_loc}) with missing field(s): {added}")
                        else:
                            raise RuntimeError(
                                f"Existing Aspect Type '{at_id}' ({at_loc}) is missing fields {[m['name'] for m in missing]} "
                                f"and could not be auto-patched (HTTP {pst}): {pdata.get('error', {}).get('message', pdata)}\n"
                                "Run `./scripts/reset_knowledge_catalog.sh` first to recreate it cleanly."
                            )
                    else:
                        print(f"  [OK] Aspect Type already exists (schema complete): {at_id} ({at_loc})")
                else:
                    print(f"  [OK] Aspect Type already exists: {at_id} ({at_loc})")
            else:
                raise RuntimeError(f"Failed creating Aspect Type {at_id} (HTTP {st}): {data}")

        print("\n=== MODULE 3 — Step 2: Attach Custom Aspects to Auto-Harvested @spanner Entries ===")
        pnum = self.project_number
        loc = self.location
        self.patch_spanner_aspects(
            self.spanner_table_entry("ProductionBatches_Staging"),
            {
                f"{pnum}.global.data-stewardship": {
                    "authoritative_status": "STAGING_DO_NOT_USE",
                    "domain_owner": "mfg-data-eng@apexforge.example.com",
                    "business_domain": "Production Yield",
                    "caveat_notes": "DO NOT USE for KPIs or First-Pass Yield (FPY). Contains uncleaned/duplicate staging rows mixing rework and calibration runs. Query authoritative table ProductionBatches instead.",
                }
            },
        )
        self.patch_spanner_aspects(
            self.spanner_table_entry("ProductionBatches"),
            {
                f"{pnum}.global.data-stewardship": {
                    "authoritative_status": "AUTHORITATIVE",
                    "domain_owner": "mfg-ops-steward@apexforge.example.com",
                    "business_domain": "Production Yield",
                    "caveat_notes": "Authoritative shop-floor ledger. For First-Pass Yield (FPY), filter strictly to run_type='PRODUCTION' AND batch_status='COMPLETED' and compute ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2).",
                },
                f"{pnum}.{loc}.iot-json-schema": {
                    "json_column": "sensor_telemetry",
                    "schema_paths": "$.spindle_metrics.vibration_peak_rms_mm_s (FLOAT64), $.spindle_metrics.rpm_avg (INT64), $.thermal_profile.bearing_temp_celsius (FLOAT64), $.plc_diagnostics.active_fault_codes (ARRAY<STRING>)",
                    "engineering_units": "vibration: mm/s RMS; temperature: degrees Celsius; speed: RPM",
                    "anomaly_thresholds": "High spindle vibration: CAST(JSON_VALUE(sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5; Over-temperature: > 85.0 C",
                },
                f"{pnum}.{loc}.multimodal-query-contract": {
                    "modality": "INTERLEAVED_INDEX",
                    "index_name": "IdxBatchesByPlantCompleted",
                    "required_sql_filter": "Filter by leading keys (plant_id, line_id) and use @{FORCE_INDEX=IdxBatchesByPlantCompleted} for latest-batch lookups; join interleaved child QualityInspections on all 4 keys (plant_id, line_id, work_order_id, batch_id).",
                    "remote_model_name": "N/A",
                    "distance_metric": "N/A",
                    "recommended_pattern": "FROM ProductionBatches@{FORCE_INDEX=IdxBatchesByPlantCompleted} AS b LEFT JOIN QualityInspections AS i ON b.plant_id=i.plant_id AND b.line_id=i.line_id AND b.work_order_id=i.work_order_id AND b.batch_id=i.batch_id",
                },
            },
        )
        self.patch_spanner_aspects(
            self.spanner_table_entry("MaintenanceLogs"),
            {
                f"{pnum}.{loc}.multimodal-query-contract": {
                    "modality": "FULL_TEXT_SEARCH",
                    "index_name": "MaintenanceLogsSearchIdx",
                    "required_sql_filter": "Use SEARCH(log_notes_tokens, '<terms>') on hidden TOKENLIST column log_notes_tokens.",
                    "remote_model_name": "N/A",
                    "distance_metric": "TOKENIZE_FULLTEXT / SCORE()",
                    "recommended_pattern": "NEVER use LIKE '%...%' full scans. Always use SEARCH(m.log_notes_tokens, 'spindle bearing chatter') OR SEARCH(m.log_notes_tokens, 'thermal shutdown') joined to ProductionLines WHERE line_type='CNC_MILLING'.",
                }
            },
        )
        self.patch_spanner_aspects(
            self.spanner_table_entry("DefectRootCauseLibrary"),
            {
                f"{pnum}.{loc}.multimodal-query-contract": {
                    "modality": "HYBRID_FTS_VECTOR",
                    "index_name": "DefectLibraryVectorIdx (ANN COSINE) & DefectLibrarySearchIdx (FTS)",
                    "required_sql_filter": "WHERE embedding IS NOT NULL (mandatory for Vector Index)",
                    "remote_model_name": "TextEmbeddingModel (INPUT: content STRING, task_type STRING='RETRIEVAL_QUERY' -> OUTPUT: embeddings.values ARRAY<FLOAT64>)",
                    "distance_metric": "COSINE (COSINE_DISTANCE with inline ML.PREDICT; APPROX_COSINE_DISTANCE with constant/param vector)",
                    "recommended_pattern": "WITH q AS (SELECT embeddings.values AS qvec FROM ML.PREDICT(MODEL TextEmbeddingModel, (SELECT '<query>' AS content, 'RETRIEVAL_QUERY' AS task_type))) SELECT ... COSINE_DISTANCE(d.embedding, q.qvec) AS dist FROM DefectRootCauseLibrary AS d, q WHERE d.embedding IS NOT NULL ORDER BY dist ASC LIMIT 5",
                }
            },
        )
        graph_entry = self.spanner_graph_entry("SupplyChainGraph")
        if self.entry_exists(graph_entry):
            self.patch_spanner_aspects(
                graph_entry,
                {
                    f"{pnum}.{loc}.property-graph-spec": {
                        "graph_name": "SupplyChainGraph",
                        "node_labels": "Supplier(supplier_id), ComponentLot(lot_id), SubAssembly(subassembly_id), FinishedUnit(unit_serial), Machine(machine_id), ProductionBatch(plant_id, line_id, work_order_id, batch_id)",
                        "edge_directions": "(Supplier)-[:SUPPLIES]->(ComponentLot)-[:USED_IN]->(SubAssembly)-[:ASSEMBLED_INTO]->(FinishedUnit); (Machine)-[:PRODUCED]->(ProductionBatch)-[:CONSUMED]->(ComponentLot)",
                        "recommended_hop_bounds": "1 to 4 hops (always bound paths)",
                        "gql_entry_pattern": "GRAPH SupplyChainGraph MATCH (l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit) RETURN DISTINCT u.unit_serial, u.customer_name, u.shipment_id ORDER BY u.unit_serial",
                    }
                },
            )
        else:
            print("  [INFO] @spanner/SupplyChainGraph has not finished syncing yet — skipped property-graph-spec attachment (re-run later once graph sync lands).")

        print("\n=== MODULE 3 — Step 3: Create Custom Entry Group, Entry Type, Custom Entry & Link ===")
        st, data = self.rest_post(
            f"projects/{self.project_id}/locations/{loc}/entryGroups",
            {
                "displayName": "ApexForge Multi-Modal Spanner Assets",
                "description": "Custom container for non-auto-harvested Spanner multi-modal constructs (Remote ML Models such as TextEmbeddingModel).",
            },
            params={"entryGroupId": custom_eg},
        )
        if st in (200, 201):
            self.wait_rest_lro(data, f"entryGroup/{custom_eg}")
            print(f"  [OK] Created Custom Entry Group: {custom_eg} ({loc})")
        elif st == 409:
            print(f"  [OK] Custom Entry Group already exists: {custom_eg}")
        else:
            raise RuntimeError(f"Failed creating Custom Entry Group {custom_eg} (HTTP {st}): {data}")

        et_id = "spanner-remote-ml-model"
        st, data = self.rest_post(
            f"projects/{self.project_id}/locations/{loc}/entryTypes",
            {
                "displayName": "Spanner Remote ML Model",
                "description": "Blueprint for Cloud Spanner CREATE MODEL remote ML models (e.g., Vertex AI embeddings).",
                "platform": "Google Cloud",
                "system": "CLOUD_SPANNER",
                "requiredAspects": [
                    {"type": f"projects/{self.project_id}/locations/{loc}/aspectTypes/multimodal-query-contract"}
                ],
            },
            params={"entryTypeId": et_id},
        )
        if st in (200, 201):
            self.wait_rest_lro(data, f"entryType/{et_id}")
            print(f"  [OK] Created Custom Entry Type: {et_id} ({loc})")
        elif st == 409:
            print(f"  [OK] Custom Entry Type already exists: {et_id}")
        else:
            raise RuntimeError(f"Failed creating Custom Entry Type {et_id} (HTTP {st}): {data}")

        custom_model_entry = f"projects/{self.project_id}/locations/{loc}/entryGroups/{custom_eg}/entries/text-embedding-model"
        self.mcp_call(
            "upsert_entry",
            {
                "name": custom_model_entry,
                "allowMissing": True,
                "entryType": f"projects/{self.project_id}/locations/{loc}/entryTypes/{et_id}",
                "displayName": "TextEmbeddingModel (Spanner Remote Vertex AI Model)",
                "description": "In-database Cloud Spanner CREATE MODEL backed by Vertex AI text-embedding-005 (asia-southeast1, 768 dims) used for semantic vector search on DefectRootCauseLibrary.",
                "platform": "Google Cloud",
                "system": "CLOUD_SPANNER",
                "fullyQualifiedName": f"custom:spanner:{self.project_id}.{self.instance_id}.{self.database_id}.TextEmbeddingModel",
                "aspects": {
                    f"{self.project_id}.{loc}.multimodal-query-contract": {
                        "modality": "VECTOR_ANN",
                        "index_name": "DefectLibraryVectorIdx",
                        "required_sql_filter": "WHERE embedding IS NOT NULL",
                        "remote_model_name": "TextEmbeddingModel",
                        "distance_metric": "COSINE (768-dim FLOAT64)",
                        "recommended_pattern": "ML.PREDICT(MODEL TextEmbeddingModel, (SELECT '<text>' AS content, 'RETRIEVAL_QUERY' AS task_type)) -> embeddings.values",
                    }
                },
            },
        )
        print("  [OK] Upserted Custom Entry: text-embedding-model")

        self.mcp_call(
            "upsert_entry_link",
            {
                "name": f"projects/{self.project_id}/locations/{loc}/entryGroups/{custom_eg}/entryLinks/model-embeds-defect-library",
                "allowMissing": True,
                "entryLinkType": "projects/dataplex-types/locations/global/entryLinkTypes/related",
                "entryReferences": [
                    {"name": custom_model_entry, "type": "UNSPECIFIED"},
                    {"name": self.spanner_table_entry("DefectRootCauseLibrary"), "type": "UNSPECIFIED"},
                ],
            },
        )
        print("  [OK] Linked text-embedding-model <-> @spanner DefectRootCauseLibrary (related)")

        print("\n=== MODULE 3 — Step 4: Create Business Glossary, 5 Terms & Links ===")
        st, data = self.rest_post(
            f"projects/{self.project_id}/locations/{loc}/glossaries",
            {
                "displayName": "ApexForge Manufacturing Glossary",
                "description": "Authoritative manufacturing KPIs, yield formulas, and traceability vocabulary.",
            },
            params={"glossaryId": glossary_id},
        )
        if st in (200, 201):
            self.wait_rest_lro(data, f"glossary/{glossary_id}")
            print(f"  [OK] Created Business Glossary: {glossary_id}")
        elif st == 409:
            print(f"  [OK] Business Glossary already exists: {glossary_id}")
        else:
            raise RuntimeError(f"Failed creating Glossary {glossary_id} (HTTP {st}): {data}")

        glossary_path = f"projects/{self.project_id}/locations/{loc}/glossaries/{glossary_id}"
        terms = [
            (
                "first-pass-yield",
                "First-Pass Yield",
                "Percentage of units passing inspection on the first pass without rework or scrap. Formula: ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2) from authoritative ProductionBatches WHERE run_type='PRODUCTION' AND batch_status='COMPLETED'. Never query ProductionBatches_Staging.",
            ),
            ("fpy", "FPY", "Standard abbreviation (synonym) for First-Pass Yield."),
            (
                "lot-genealogy",
                "Lot Genealogy",
                "End-to-end BOM and component lot traceability from Supplier -> ComponentLot -> SubAssembly -> FinishedUnit in SupplyChainGraph.",
            ),
            (
                "scrap-rate",
                "Scrap Rate",
                "Percentage of produced units scrapped after failing inspection: ROUND(SAFE_DIVIDE(SUM(units_scrapped), SUM(units_produced)) * 100.0, 2) from ProductionBatches WHERE run_type='PRODUCTION' AND batch_status='COMPLETED'.",
            ),
            (
                "critical-non-conformance",
                "Critical Non-Conformance",
                "Manufacturing defect or machine telemetry anomaly: spindle vibration > 4.5 mm/s RMS ($.spindle_metrics.vibration_peak_rms_mm_s), bearing temp > 85 C, or CRITICAL maintenance logs.",
            ),
        ]
        for tid, dname, desc in terms:
            st, data = self.rest_post(
                f"{glossary_path}/terms",
                {"displayName": dname, "description": desc, "parent": glossary_path},
                params={"termId": tid},
            )
            if st in (200, 201, 409) or "already exists" in str(data.get("error", {}).get("message", "")).lower():
                print(f"  [OK] Glossary term ready: {tid}")
            else:
                print(f"  [WARN] Term {tid} returned HTTP {st}: {data.get('error', {}).get('message', data)}")

        # Wire synonym link (fpy <-> first-pass-yield in @dataplex) & definition link (ProductionBatches -> first-pass-yield in @spanner)
        time.sleep(3)
        fpy_entry = f"projects/{pnum}/locations/{loc}/entryGroups/@dataplex/entries/projects/{pnum}/locations/{loc}/glossaries/{glossary_id}/terms/fpy"
        yield_entry = f"projects/{pnum}/locations/{loc}/entryGroups/@dataplex/entries/projects/{pnum}/locations/{loc}/glossaries/{glossary_id}/terms/first-pass-yield"
        for link_eg, link_id, link_type, refs in [
            (
                "@dataplex",
                "syn-fpy-first-pass-yield",
                "projects/dataplex-types/locations/global/entryLinkTypes/synonym",
                [{"name": fpy_entry, "type": "UNSPECIFIED"}, {"name": yield_entry, "type": "UNSPECIFIED"}],
            ),
            (
                "@spanner",
                "def-production-batches-fpy",
                "projects/dataplex-types/locations/global/entryLinkTypes/definition",
                [
                    {"name": self.spanner_table_entry("ProductionBatches"), "path": "Schema.units_first_pass_ok", "type": "SOURCE"},
                    {"name": yield_entry, "type": "TARGET"},
                ],
            ),
        ]:
            try:
                self.mcp_call(
                    "upsert_entry_link",
                    {
                        "name": f"projects/{self.project_id}/locations/{loc}/entryGroups/{link_eg}/entryLinks/{link_id}",
                        "allowMissing": True,
                        "entryLinkType": link_type,
                        "entryReferences": refs,
                    },
                )
                print(f"  [OK] Glossary link ready: {link_eg}/{link_id}")
            except Exception as exc:
                print(f"  [INFO] Skipped optional glossary link {link_id} ({str(exc)[:140]})")

    # ------------------------------------------------------------------
    # MODULE 4: Knowledge Studio Context Set, Docs, Golden Queries & Links
    # ------------------------------------------------------------------
    def populate_module4(self, context_set_id: str) -> None:
        print("\n=== MODULE 4 — Step 1: Create Knowledge Studio Context Set ===")
        loc = self.location
        try:
            op_res = self.mcp_call(
                "create_entry_group",
                {
                    "projectId": self.project_id,
                    "location": loc,
                    "entryGroupId": context_set_id,
                    "displayName": "ApexForge Manufacturing Context",
                    "description": "Bounded multi-modal Spanner context set for ApexForge Precision Manufacturing AI agents.",
                    "type": "context-set",
                },
            )
            txt = op_res.get("content", [{}])[0].get("text", "{}")
            op_data = json.loads(txt) if txt.startswith("{") else {}
            if op_data.get("name"):
                self.wait_rest_lro(op_data, f"contextSet/{context_set_id}")
            print(f"  [OK] Created Context Set: {context_set_id} ({loc})")
        except Exception as exc:
            if "already exists" in str(exc).lower() or "409" in str(exc):
                print(f"  [OK] Context Set already exists: {context_set_id}")
            else:
                raise

        print("\n=== MODULE 4 — Step 2: Upsert 6 Context Set Pages & Golden Queries ===")
        cs_prefix = f"projects/{self.project_id}/locations/{loc}/entryGroups/{context_set_id}/entries"
        tpl_dir = REPO_ROOT / "catalog" / "context_set_templates"

        def upsert_cs_doc(
            entry_id: str,
            title: str,
            doc_type: str,
            summary: str,
            md_file: str,
            parent_id: str | None = None,
            resource: str | None = None,
            queries: list[dict[str, str]] | None = None,
        ) -> str:
            name = f"{cs_prefix}/{entry_id}"
            aspects: dict[str, Any] = {
                "dataplex-types.global.document": {"type": doc_type},
                "dataplex-types.global.overview": {"content": (tpl_dir / md_file).read_text(encoding="utf-8")},
            }
            if queries:
                aspects["dataplex-types.global.queries"] = {
                    "userManaged": True,
                    "queries": [
                        {
                            "description": f"{q['title']}: {q['description']}",
                            "sql": q["query"],
                            "source": "USER",
                            "sqlDialect": "GOOGLE_SQL",
                        }
                        for q in queries
                    ],
                }
            args: dict[str, Any] = {
                "name": name,
                "allowMissing": True,
                "entryType": "projects/dataplex-types/locations/global/entryTypes/document",
                "displayName": title,
                "description": summary,
                "aspects": aspects,
            }
            if parent_id:
                args["parentEntry"] = f"{cs_prefix}/{parent_id}"
            if resource:
                args["resource"] = resource
            self.mcp_call("upsert_entry", args)
            print(f"  [OK] Context Set page: {entry_id}")
            return name

        e_agents = upsert_cs_doc(
            "agents",
            "ApexForge Manufacturing Context Set",
            "context-set",
            "Root router for ApexForge multi-modal Cloud Spanner rules, KPIs, Graph, FTS, Vector, and JSON contracts.",
            "00-agents-router.md",
        )
        e_sop = upsert_cs_doc(
            "yield-kpis-and-recall-sop",
            "Manufacturing Yield KPIs & Recall SOP",
            "concept",
            "Authoritative First-Pass Yield (FPY) formula, staging-table exclusion, recall graph directionality, and cross-modal vibration SOP.",
            "01-concept-yield-kpis-and-recall-sop.md",
            parent_id="agents",
        )
        e_batches = upsert_cs_doc(
            "production-batches",
            "Table Context: ProductionBatches (Interleaved + IoT JSON)",
            "table-context",
            "Authoritative production ledger, IdxBatchesByPlantCompleted index, QualityInspections interleaved join, and sensor_telemetry JSON paths.",
            "02-table-context-production-batches.md",
            parent_id="agents",
            resource=self.spanner_table_entry("ProductionBatches"),
            queries=[
                {
                    "title": "First-Pass Yield (FPY) by Plant Q3 2026",
                    "description": "Authoritative FPY calculation excluding CALIBRATION, TEST_RUN, CANCELLED, and ProductionBatches_Staging.",
                    "query": "SELECT plant_id, SUM(units_produced) AS total_units, SUM(units_first_pass_ok) AS first_pass_ok, ROUND(SAFE_DIVIDE(SUM(units_first_pass_ok), SUM(units_produced)) * 100.0, 2) AS fpy_pct FROM ProductionBatches WHERE run_type = 'PRODUCTION' AND batch_status = 'COMPLETED' AND completed_at >= TIMESTAMP '2026-07-01 00:00:00 UTC' AND completed_at < TIMESTAMP '2026-10-01 00:00:00 UTC' GROUP BY plant_id ORDER BY plant_id",
                },
                {
                    "title": "Latest 20 Completed Batches with Inspection Defects",
                    "description": "Index-optimized lookup on IdxBatchesByPlantCompleted joined with interleaved QualityInspections.",
                    "query": "SELECT b.batch_id, b.work_order_id, b.completed_at, b.units_produced, b.units_first_pass_ok, i.defect_code FROM ProductionBatches@{FORCE_INDEX=IdxBatchesByPlantCompleted} AS b LEFT JOIN QualityInspections AS i ON b.plant_id = i.plant_id AND b.line_id = i.line_id AND b.work_order_id = i.work_order_id AND b.batch_id = i.batch_id WHERE b.plant_id = 'Plant-A' AND b.line_id = 'Line-3' AND b.batch_status = 'COMPLETED' ORDER BY b.completed_at DESC LIMIT 20",
                },
                {
                    "title": "High-Vibration Batches (JSON) Consuming Supplier-X Lots",
                    "description": "Extracts $.spindle_metrics.vibration_peak_rms_mm_s > 4.5 joined with Supplier-X component lots.",
                    "query": "SELECT b.batch_id, b.plant_id, b.line_id, CAST(JSON_VALUE(b.sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) AS vibration_rms_mm_s, bc.lot_id FROM ProductionBatches AS b JOIN BatchConsumedLot AS bc ON b.plant_id = bc.plant_id AND b.line_id = bc.line_id AND b.work_order_id = bc.work_order_id AND b.batch_id = bc.batch_id JOIN SupplierSuppliesLot AS ssl ON bc.lot_id = ssl.lot_id WHERE b.batch_status = 'COMPLETED' AND ssl.supplier_id = 'Supplier-X' AND CAST(JSON_VALUE(b.sensor_telemetry, '$.spindle_metrics.vibration_peak_rms_mm_s') AS FLOAT64) > 4.5 ORDER BY vibration_rms_mm_s DESC",
                },
            ],
        )
        graph_synced = self.entry_exists(self.spanner_graph_entry("SupplyChainGraph"))
        e_graph = upsert_cs_doc(
            "supply-chain-graph",
            "Graph Context: SupplyChainGraph (BOM & Lot Genealogy GQL)",
            "table-context",
            "Native Spanner Graph GQL topology, directed recall edges, hop bounds (1..4), and golden GQL queries.",
            "03-graph-context-supply-chain-graph.md",
            parent_id="agents",
            resource=self.spanner_graph_entry("SupplyChainGraph") if graph_synced else None,
            queries=[
                {
                    "title": "Downstream Recall Blast Radius for Lot-409",
                    "description": "Traces ComponentLot -> SubAssembly -> FinishedUnit using native GQL on SupplyChainGraph.",
                    "query": "GRAPH SupplyChainGraph MATCH (l:ComponentLot {lot_id: 'Lot-409'})-[:USED_IN]->(sa:SubAssembly)-[:ASSEMBLED_INTO]->(u:FinishedUnit) RETURN DISTINCT u.unit_serial, u.customer_name, u.shipment_id ORDER BY u.unit_serial",
                }
            ],
        )
        e_fts = upsert_cs_doc(
            "maintenance-logs",
            "Table Context: MaintenanceLogs (Full-Text Search Index)",
            "table-context",
            "Tokenized Full-Text Search contract using SEARCH(log_notes_tokens, ...) on MaintenanceLogsSearchIdx instead of LIKE.",
            "04-table-context-maintenance-logs.md",
            parent_id="agents",
            resource=self.spanner_table_entry("MaintenanceLogs"),
            queries=[
                {
                    "title": "Full-Text Search on CNC Maintenance Logs",
                    "description": "Uses MaintenanceLogsSearchIdx via SEARCH() instead of full-scan LIKE.",
                    "query": "SELECT m.log_id, m.plant_id, m.line_id, m.machine_id, m.logged_at, m.severity, m.log_notes FROM MaintenanceLogs AS m JOIN ProductionLines AS pl ON m.plant_id = pl.plant_id AND m.line_id = pl.line_id WHERE pl.line_type = 'CNC_MILLING' AND (SEARCH(m.log_notes_tokens, 'spindle bearing chatter') OR SEARCH(m.log_notes_tokens, 'thermal shutdown')) ORDER BY m.logged_at DESC LIMIT 10",
                }
            ],
        )
        e_vec = upsert_cs_doc(
            "defect-root-cause-library",
            "Table Context: DefectRootCauseLibrary (Vector + ML.PREDICT)",
            "table-context",
            "Semantic vector search contract using in-database TextEmbeddingModel (ML.PREDICT), COSINE_DISTANCE / APPROX_COSINE_DISTANCE, and mandatory WHERE embedding IS NOT NULL.",
            "05-table-context-defect-root-cause-library.md",
            parent_id="agents",
            resource=self.spanner_table_entry("DefectRootCauseLibrary"),
            queries=[
                {
                    "title": "Semantic Search via In-DB TextEmbeddingModel",
                    "description": "Single-statement ML.PREDICT + COSINE_DISTANCE with mandatory WHERE embedding IS NOT NULL.",
                    "query": "WITH q AS (SELECT embeddings.values AS qvec FROM ML.PREDICT(MODEL TextEmbeddingModel, (SELECT 'micro-fractures during high-RPM titanium milling' AS content, 'RETRIEVAL_QUERY' AS task_type))) SELECT d.report_id, d.plant_id, d.recorded_at, d.failure_category, d.title, COSINE_DISTANCE(d.embedding, q.qvec) AS distance FROM DefectRootCauseLibrary AS d, q WHERE d.embedding IS NOT NULL AND d.recorded_at >= TIMESTAMP '2025-01-01 00:00:00 UTC' ORDER BY distance ASC LIMIT 5",
                }
            ],
        )

        print("\n=== MODULE 4 — Step 3: Wire Context Set `reference` & `related` Entry Links ===")
        link_prefix = f"projects/{self.project_id}/locations/{loc}/entryGroups/{context_set_id}/entryLinks"
        ref_links = [
            ("ref-production-batches", e_batches, self.spanner_table_entry("ProductionBatches")),
            ("ref-maintenance-logs", e_fts, self.spanner_table_entry("MaintenanceLogs")),
            ("ref-defect-library", e_vec, self.spanner_table_entry("DefectRootCauseLibrary")),
        ]
        if graph_synced:
            ref_links.insert(1, ("ref-supply-chain-graph", e_graph, self.spanner_graph_entry("SupplyChainGraph")))
        else:
            print("  [INFO] Skipped ref-supply-chain-graph link until @spanner/SupplyChainGraph finishes syncing.")
        for lid, src, tgt in ref_links:
            self.mcp_call(
                "upsert_entry_link",
                {
                    "name": f"{link_prefix}/{lid}",
                    "allowMissing": True,
                    "entryLinkType": "projects/dataplex-types/locations/global/entryLinkTypes/reference",
                    "entryReferences": [{"name": src, "type": "SOURCE"}, {"name": tgt, "type": "TARGET"}],
                },
            )
            print(f"  [OK] reference link: {lid}")

        rel_links = [
            ("rel-agents-sop", e_agents, e_sop),
            ("rel-agents-batches", e_agents, e_batches),
            ("rel-agents-graph", e_agents, e_graph),
            ("rel-agents-fts", e_agents, e_fts),
            ("rel-agents-vec", e_agents, e_vec),
            ("rel-sop-batches", e_sop, e_batches),
            ("rel-sop-graph", e_sop, e_graph),
            ("rel-batches-graph", e_batches, e_graph),
            ("rel-batches-vec", e_batches, e_vec),
        ]
        for lid, a, b in rel_links:
            self.mcp_call(
                "upsert_entry_link",
                {
                    "name": f"{link_prefix}/{lid}",
                    "allowMissing": True,
                    "entryLinkType": "projects/dataplex-types/locations/global/entryLinkTypes/related",
                    "entryReferences": [{"name": a, "type": "UNSPECIFIED"}, {"name": b, "type": "UNSPECIFIED"}],
                },
            )
        print(f"  [OK] Created/verified {len(rel_links)} related links inside {context_set_id}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fast-forward populate custom Knowledge Catalog & Knowledge Studio resources for Modules 3 & 4."
    )
    parser.add_argument("--module3-only", action="store_true", help="Only populate Module 3 (Aspect Types, Aspects, Custom Entry, Glossary).")
    parser.add_argument("--module4-only", action="store_true", help="Only populate Module 4 (Knowledge Studio Context Set, Docs, Golden Queries, Links).")
    args = parser.parse_args()

    if args.module3_only and args.module4_only:
        print("ERROR: Choose at most one of --module3-only or --module4-only.", file=sys.stderr)
        sys.exit(1)

    project_id = os.environ.get("GCP_PROJECT_ID")
    if not project_id:
        print("ERROR: GCP_PROJECT_ID is not set. Run `source ./env.sh` first.", file=sys.stderr)
        sys.exit(1)

    project_number = resolve_project_number(project_id)
    location = os.environ.get("KC_LOCATION", os.environ.get("GCP_REGION", "asia-southeast1"))
    instance_id = os.environ.get("SPANNER_INSTANCE", "apexforge-mfg-instance")
    database_id = os.environ.get("SPANNER_DATABASE", "apexforge_db")
    custom_eg = os.environ.get("KC_CUSTOM_ENTRY_GROUP", "apexforge-multimodal-assets")
    context_set_id = os.environ.get("KC_CONTEXT_SET_ID", "apexforge-mfg-context")
    glossary_id = os.environ.get("KC_GLOSSARY_ID", "apexforge-mfg-glossary")

    print(f"Populating Knowledge Catalog custom resources in project={project_id}, location={location}...")
    pop = DataplexPopulator(project_id, project_number, location, instance_id, database_id)
    pop.verify_spanner_sync()

    if not args.module4_only:
        pop.populate_module3(custom_eg, glossary_id)
    if not args.module3_only:
        pop.populate_module4(context_set_id)

    print("\n==> Done! All requested Knowledge Catalog & Knowledge Studio custom resources are live.")
    print("    Verify anytime with: ./scripts/reset_knowledge_catalog.sh --dry-run")


if __name__ == "__main__":
    main()
