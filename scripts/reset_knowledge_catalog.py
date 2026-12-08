#!/usr/bin/env python3
"""Reset user-authored Knowledge Catalog & Knowledge Studio resources while preserving @spanner auto-harvested metadata.

Deletes ONLY custom workshop artifacts created in Modules 3 & 4:
  1. Custom Aspects attached to @spanner entries (tables/graphs themselves are NEVER deleted)
  2. Custom Entry Links (reference, related, definition, synonym, backed-by-table)
  3. Knowledge Studio Context Set (`KC_CONTEXT_SET_ID`) and all its documents
  4. Custom Entry Group (`KC_CUSTOM_ENTRY_GROUP`) and all its custom entries
  5. Custom Entry Types (`spanner-remote-ml-model`, `spanner-property-graph`)
  6. Custom Aspect Types (`data-stewardship`, `iot-json-schema`, `multimodal-query-contract`, `property-graph-spec`)
  7. Business Glossary (`KC_GLOSSARY_ID`), its categories, and its terms

Usage:
  source ./env.sh
  .venv/bin/python scripts/reset_knowledge_catalog.py --dry-run   # preview only (safe, read-only)
  .venv/bin/python scripts/reset_knowledge_catalog.py             # interactive confirmation
  .venv/bin/python scripts/reset_knowledge_catalog.py --yes       # non-interactive reset
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any
from urllib.parse import quote

import google.auth
import google.auth.transport.requests
import httpx

BASE_REST = "https://dataplex.googleapis.com/v1"

CUSTOM_ASPECT_TYPE_IDS = [
    ("global", "data-stewardship"),
    ("regional", "iot-json-schema"),
    ("regional", "multimodal-query-contract"),
    ("regional", "property-graph-spec"),
]

CUSTOM_ENTRY_TYPE_IDS = [
    "spanner-remote-ml-model",
    "spanner-property-graph",
]

CUSTOM_ASPECT_SUFFIXES = (
    ".data-stewardship",
    ".iot-json-schema",
    ".multimodal-query-contract",
    ".property-graph-spec",
)


class DataplexResetClient:
    def __init__(self, project_id: str, project_number: str, location: str, dry_run: bool) -> None:
        self.project_id = project_id
        self.project_number = project_number
        self.location = location
        self.dry_run = dry_run
        self.creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        self.creds.refresh(google.auth.transport.requests.Request())
        self.http = httpx.Client(timeout=30.0)

    def _headers(self) -> dict[str, str]:
        if not self.creds.valid or self.creds.expired:
            self.creds.refresh(google.auth.transport.requests.Request())
        return {
            "Authorization": f"Bearer {self.creds.token}",
            "x-goog-user-project": self.project_id,
            "Content-Type": "application/json",
        }

    @staticmethod
    def _safe_json(r: httpx.Response) -> dict[str, Any]:
        if not r.content:
            return {}
        try:
            return r.json()
        except Exception:
            return {"raw": r.text[:300]}

    def get(self, path: str, params: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        r = self.http.get(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), params=params)
        return r.status_code, self._safe_json(r)

    def post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        r = self.http.post(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), json=body)
        return r.status_code, self._safe_json(r)

    def patch(self, path: str, body: dict[str, Any], params: list[tuple[str, str]] | None = None) -> tuple[int, dict[str, Any]]:
        r = self.http.patch(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), params=params, json=body)
        return r.status_code, self._safe_json(r)

    def delete(self, path: str, params: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        r = self.http.delete(f"{BASE_REST}/{path.lstrip('/')}", headers=self._headers(), params=params)
        return r.status_code, self._safe_json(r)

    def wait_lro(self, op: dict[str, Any], label: str) -> None:
        op_name = op.get("name")
        if not op_name or op.get("done"):
            return
        for _ in range(45):
            status, data = self.get(op_name)
            if status >= 400:
                print(f"    [WARN] Polling {label} returned HTTP {status}: {data}")
                return
            if data.get("done"):
                if "error" in data:
                    print(f"    [WARN] Operation failed for {label}: {data['error']}")
                return
            time.sleep(2)
        print(f"    [WARN] Timed out waiting for operation {op_name}")

    def list_entries(self, location: str, entry_group_id: str) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        page_token: str | None = None
        parent = f"projects/{self.project_id}/locations/{location}/entryGroups/{entry_group_id}/entries"
        while True:
            params: dict[str, Any] = {"pageSize": 100}
            if page_token:
                params["pageToken"] = page_token
            status, data = self.get(parent, params=params)
            if status == 404:
                return []
            if status >= 400:
                print(f"    [WARN] list_entries({entry_group_id}) HTTP {status}: {data.get('error', {}).get('message', data)}")
                return entries
            entries.extend(data.get("entries", []))
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return entries

    def lookup_entry(self, location: str, entry_name: str) -> dict[str, Any] | None:
        status, data = self.get(
            f"projects/{self.project_id}/locations/{location}:lookupEntry",
            params={"entry": entry_name, "view": "ALL"},
        )
        if status == 200:
            return data
        return None

    def lookup_entry_links(self, location: str, entry_name: str) -> list[dict[str, Any]]:
        links: list[dict[str, Any]] = []
        page_token: str | None = None
        while True:
            params: dict[str, Any] = {"entry": entry_name, "pageSize": 100}
            if page_token:
                params["pageToken"] = page_token
            status, data = self.get(f"projects/{self.project_id}/locations/{location}:lookupEntryLinks", params=params)
            if status != 200:
                return links
            links.extend(data.get("entryLinks", []))
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return links


def resolve_project_number(project_id: str) -> str:
    env_num = os.environ.get("GCP_PROJECT_NUMBER", "").strip()
    if env_num:
        return env_num
    import subprocess

    out = subprocess.check_output(
        ["gcloud", "projects", "describe", project_id, "--format=value(projectNumber)"],
        text=True,
    ).strip()
    return out


def collect_plan(
    client: DataplexResetClient,
    instance_id: str,
    database_id: str,
    custom_eg: str,
    context_set_id: str,
    glossary_id: str,
) -> dict[str, Any]:
    loc = client.location
    spanner_prefix = f"spanner.googleapis.com/projects/{client.project_id}/instances/{instance_id}/databases/{database_id}"

    # 1. Discover @spanner entries for this DB & find attached custom aspects
    spanner_entries = [
        e for e in client.list_entries(loc, "@spanner") if spanner_prefix in e.get("name", "")
    ]
    custom_aspects_to_detach: list[tuple[str, list[str]]] = []
    links_to_delete: dict[str, dict[str, Any]] = {}

    for e in spanner_entries:
        ename = e["name"]
        full = client.lookup_entry(loc, ename)
        if full:
            matched_keys = [
                k for k in (full.get("aspects") or {}).keys()
                if any(k.endswith(sfx) or f"{sfx}@" in k for sfx in CUSTOM_ASPECT_SUFFIXES)
            ]
            if matched_keys:
                custom_aspects_to_detach.append((ename, sorted(matched_keys)))
        for link in client.lookup_entry_links(loc, ename):
            # Only collect links outside Context Sets (Context Set links are auto-removed with their entries)
            refs_str = " ".join(r.get("name", "") for r in link.get("entryReferences", []))
            lname = link.get("name", "")
            if f"/entryGroups/{context_set_id}/" in lname:
                continue
            if any(tok in refs_str or tok in lname for tok in (custom_eg, glossary_id)):
                links_to_delete[lname] = link

    # 2. Context Set entries (deleting Context Set entries automatically removes their links)
    cs_entries = client.list_entries(loc, context_set_id)
    cs_exists = client.get(f"projects/{client.project_id}/locations/{loc}/entryGroups/{context_set_id}")[0] == 200

    # 3. Custom Entry Group entries & links (exclude system-managed `<eg>_entry` root marker)
    custom_entries = [
        e for e in client.list_entries(loc, custom_eg)
        if not e.get("name", "").endswith(f"/{custom_eg}_entry")
    ]
    for e in custom_entries:
        for link in client.lookup_entry_links(loc, e["name"]):
            links_to_delete[link["name"]] = link
    custom_eg_exists = client.get(f"projects/{client.project_id}/locations/{loc}/entryGroups/{custom_eg}")[0] == 200

    # 4. Custom Entry Types
    entry_types_to_delete: list[str] = []
    for et_id in CUSTOM_ENTRY_TYPE_IDS:
        path = f"projects/{client.project_id}/locations/{loc}/entryTypes/{et_id}"
        if client.get(path)[0] == 200:
            entry_types_to_delete.append(path)

    # 5. Custom Aspect Types
    aspect_types_to_delete: list[str] = []
    for scope, at_id in CUSTOM_ASPECT_TYPE_IDS:
        at_loc = "global" if scope == "global" else loc
        path = f"projects/{client.project_id}/locations/{at_loc}/aspectTypes/{at_id}"
        if client.get(path)[0] == 200:
            aspect_types_to_delete.append(path)

    # 6. Business Glossary, Terms, Categories & Glossary Entry Links
    glossary_path = f"projects/{client.project_id}/locations/{loc}/glossaries/{glossary_id}"
    glossary_exists = client.get(glossary_path)[0] == 200
    glossary_terms: list[str] = []
    glossary_categories: list[str] = []
    if glossary_exists:
        st_t, dt_t = client.get(f"{glossary_path}/terms", params={"pageSize": 100})
        if st_t == 200:
            for t in dt_t.get("terms", []):
                tname = t["name"]
                glossary_terms.append(tname)
                # Glossary terms also exist as entries in @dataplex; check for synonym/definition links
                dp_entry = (
                    f"projects/{client.project_number}/locations/{loc}/entryGroups/@dataplex/entries/"
                    f"{tname.replace(client.project_id, client.project_number, 1)}"
                )
                for link in client.lookup_entry_links(loc, dp_entry):
                    links_to_delete[link["name"]] = link
        st_c, dt_c = client.get(f"{glossary_path}/categories", params={"pageSize": 100})
        if st_c == 200:
            glossary_categories = [c["name"] for c in dt_c.get("categories", [])]

    return {
        "spanner_entries_preserved": len(spanner_entries),
        "custom_aspects_to_detach": custom_aspects_to_detach,
        "links_to_delete": sorted(links_to_delete.keys()),
        "cs_entries": cs_entries,
        "cs_exists": cs_exists,
        "cs_path": f"projects/{client.project_id}/locations/{loc}/entryGroups/{context_set_id}",
        "custom_entries": custom_entries,
        "custom_eg_exists": custom_eg_exists,
        "custom_eg_path": f"projects/{client.project_id}/locations/{loc}/entryGroups/{custom_eg}",
        "entry_types_to_delete": entry_types_to_delete,
        "aspect_types_to_delete": aspect_types_to_delete,
        "glossary_exists": glossary_exists,
        "glossary_path": glossary_path,
        "glossary_terms": glossary_terms,
        "glossary_categories": glossary_categories,
    }


def print_plan(plan: dict[str, Any]) -> None:
    print("\n======================================================================")
    print("  Knowledge Catalog Custom Resource Reset Plan")
    print("======================================================================")
    print(f"  [PRESERVED] Auto-harvested @spanner entries (untouched): {plan['spanner_entries_preserved']}")
    print("----------------------------------------------------------------------")
    print(f"  1. Custom Aspects to DETACH from @spanner entries: {len(plan['custom_aspects_to_detach'])} entries")
    for ename, keys in plan["custom_aspects_to_detach"]:
        print(f"       - {ename.split('/')[-1]}: {', '.join(k.split('.')[-1] for k in keys)}")
    print(f"  2. Custom Entry Links to DELETE:                   {len(plan['links_to_delete'])}")
    for l in plan["links_to_delete"]:
        print(f"       - {l.split('/entryGroups/')[-1]}")
    print(f"  3. Context Set Entries to DELETE:                  {len(plan['cs_entries'])}")
    for e in plan["cs_entries"]:
        print(f"       - {e['name'].split('/')[-1]}")
    print(f"     Context Set Entry Group to DELETE:              {'YES (' + plan['cs_path'].split('/')[-1] + ')' if plan['cs_exists'] else 'none'}")
    print(f"  4. Custom Entries to DELETE:                       {len(plan['custom_entries'])}")
    for e in plan["custom_entries"]:
        print(f"       - {e['name'].split('/')[-1]}")
    print(f"     Custom Entry Group to DELETE:                   {'YES (' + plan['custom_eg_path'].split('/')[-1] + ')' if plan['custom_eg_exists'] else 'none'}")
    print(f"  5. Custom Entry Types to DELETE:                   {len(plan['entry_types_to_delete'])}")
    for et in plan["entry_types_to_delete"]:
        print(f"       - {et.split('/')[-1]}")
    print(f"  6. Custom Aspect Types to DELETE:                  {len(plan['aspect_types_to_delete'])}")
    for at in plan["aspect_types_to_delete"]:
        parts = at.split("/")
        print(f"       - {parts[-1]} ({parts[3]})")
    print(f"  7. Glossary Terms / Categories to DELETE:          {len(plan['glossary_terms'])} terms, {len(plan['glossary_categories'])} categories")
    for t in plan["glossary_terms"]:
        print(f"       - term: {t.split('/')[-1]}")
    print(f"     Business Glossary to DELETE:                    {'YES (' + plan['glossary_path'].split('/')[-1] + ')' if plan['glossary_exists'] else 'none'}")
    print("======================================================================\n")


def execute_reset(client: DataplexResetClient, plan: dict[str, Any]) -> None:
    # Step 1: Detach custom aspects from @spanner entries (NEVER delete the @spanner entries)
    if plan["custom_aspects_to_detach"]:
        print("==> Step 1/7: Detaching custom aspects from @spanner entries...")
        for ename, keys in plan["custom_aspects_to_detach"]:
            params = [("updateMask", "aspects")] + [("aspectKeys", k) for k in keys]
            status, data = client.patch(ename, {"aspects": {}}, params=params)
            short = ename.split("/")[-1]
            if status == 200:
                print(f"    [OK] Detached {len(keys)} custom aspect(s) from @spanner/{short}")
            else:
                print(f"    [WARN] Failed to detach from {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")

    # Step 2: Delete Entry Links
    if plan["links_to_delete"]:
        print("==> Step 2/7: Deleting custom Entry Links...")
        for lname in plan["links_to_delete"]:
            status, data = client.delete(lname)
            short = lname.split("/entryGroups/")[-1]
            if status in (200, 204, 404):
                print(f"    [OK] Deleted link {short}")
            else:
                print(f"    [WARN] Failed to delete link {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")

    # Step 3: Delete Context Set entries (children before root `agents`) & Context Set Entry Group
    if plan["cs_entries"] or plan["cs_exists"]:
        print("==> Step 3/7: Deleting Knowledge Studio Context Set entries & Entry Group...")
        ordered_cs = sorted(plan["cs_entries"], key=lambda e: 1 if e["name"].endswith("/agents") else 0)
        for e in ordered_cs:
            status, data = client.delete(e["name"])
            short = e["name"].split("/")[-1]
            if status in (200, 204, 404):
                print(f"    [OK] Deleted Context Set doc: {short}")
            else:
                print(f"    [WARN] Failed to delete doc {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")
        if plan["cs_exists"]:
            status, data = client.delete(plan["cs_path"])
            if status in (200, 204):
                client.wait_lro(data, plan["cs_path"])
                print(f"    [OK] Deleted Context Set Entry Group: {plan['cs_path'].split('/')[-1]}")
            elif status != 404:
                print(f"    [WARN] Failed to delete Context Set (HTTP {status}): {data.get('error', {}).get('message', data)}")

    # Step 4: Delete Custom Entries & Custom Entry Group
    if plan["custom_entries"] or plan["custom_eg_exists"]:
        print("==> Step 4/7: Deleting Custom Entries & Custom Entry Group...")
        for e in plan["custom_entries"]:
            status, data = client.delete(e["name"])
            short = e["name"].split("/")[-1]
            if status in (200, 204, 404):
                print(f"    [OK] Deleted custom entry: {short}")
            else:
                print(f"    [WARN] Failed to delete custom entry {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")
        if plan["custom_eg_exists"]:
            status, data = client.delete(plan["custom_eg_path"])
            if status in (200, 204):
                client.wait_lro(data, plan["custom_eg_path"])
                print(f"    [OK] Deleted Custom Entry Group: {plan['custom_eg_path'].split('/')[-1]}")
            elif status != 404:
                print(f"    [WARN] Failed to delete Custom Entry Group (HTTP {status}): {data.get('error', {}).get('message', data)}")

    # Step 5: Delete Custom Entry Types
    if plan["entry_types_to_delete"]:
        print("==> Step 5/7: Deleting Custom Entry Types...")
        for et in plan["entry_types_to_delete"]:
            status, data = client.delete(et)
            short = et.split("/")[-1]
            if status in (200, 204):
                client.wait_lro(data, short)
                print(f"    [OK] Deleted Custom Entry Type: {short}")
            elif status != 404:
                print(f"    [WARN] Failed to delete Entry Type {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")

    # Step 6: Delete Custom Aspect Types
    if plan["aspect_types_to_delete"]:
        print("==> Step 6/7: Deleting Custom Aspect Types...")
        for at in plan["aspect_types_to_delete"]:
            status, data = client.delete(at)
            short = at.split("/")[-1]
            if status in (200, 204):
                client.wait_lro(data, short)
                print(f"    [OK] Deleted Custom Aspect Type: {short}")
            elif status != 404:
                print(f"    [WARN] Failed to delete Aspect Type {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")

    # Step 7: Delete Business Glossary Terms, Categories, and Glossary
    if plan["glossary_exists"]:
        print("==> Step 7/7: Deleting Business Glossary terms, categories, and glossary...")
        for t in plan["glossary_terms"]:
            status, data = client.delete(t)
            short = t.split("/")[-1]
            if status in (200, 204, 404):
                print(f"    [OK] Deleted Glossary Term: {short}")
            else:
                print(f"    [WARN] Failed to delete Term {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")
        for c in plan["glossary_categories"]:
            status, data = client.delete(c)
            short = c.split("/")[-1]
            if status in (200, 204, 404):
                print(f"    [OK] Deleted Glossary Category: {short}")
            else:
                print(f"    [WARN] Failed to delete Category {short} (HTTP {status}): {data.get('error', {}).get('message', data)}")
        status, data = client.delete(plan["glossary_path"])
        if status in (200, 204):
            client.wait_lro(data, plan["glossary_path"])
            print(f"    [OK] Deleted Business Glossary: {plan['glossary_path'].split('/')[-1]}")
        elif status != 404:
            print(f"    [WARN] Failed to delete Glossary (HTTP {status}): {data.get('error', {}).get('message', data)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reset custom Knowledge Catalog & Knowledge Studio resources while preserving @spanner auto-harvested metadata."
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview resources to reset without deleting anything.")
    parser.add_argument("--yes", action="store_true", help="Skip interactive confirmation prompt.")
    args = parser.parse_args()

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

    client = DataplexResetClient(project_id, project_number, location, args.dry_run)
    print(f"Scanning Knowledge Catalog in project={project_id}, location={location}...")
    plan = collect_plan(client, instance_id, database_id, custom_eg, context_set_id, glossary_id)
    print_plan(plan)

    total_items = (
        len(plan["custom_aspects_to_detach"])
        + len(plan["links_to_delete"])
        + len(plan["cs_entries"])
        + (1 if plan["cs_exists"] else 0)
        + len(plan["custom_entries"])
        + (1 if plan["custom_eg_exists"] else 0)
        + len(plan["entry_types_to_delete"])
        + len(plan["aspect_types_to_delete"])
        + len(plan["glossary_terms"])
        + len(plan["glossary_categories"])
        + (1 if plan["glossary_exists"] else 0)
    )

    if total_items == 0:
        print("Nothing to delete — Knowledge Catalog already contains only auto-harvested @spanner metadata!")
        return

    if args.dry_run:
        print("[DRY RUN] No changes were made. Re-run without --dry-run to execute this reset.")
        return

    if not args.yes:
        confirm = input("Type RESET to delete ONLY the custom Knowledge Catalog resources listed above: ").strip()
        if confirm != "RESET":
            print("Aborted — no changes were made.")
            return

    execute_reset(client, plan)

    # Post-reset verification: confirm @spanner auto-harvested entries are untouched
    spanner_prefix = f"spanner.googleapis.com/projects/{project_id}/instances/{instance_id}/databases/{database_id}"
    remaining_spanner = [
        e for e in client.list_entries(location, "@spanner") if spanner_prefix in e.get("name", "")
    ]
    print(f"\n==> Reset complete! Verified {len(remaining_spanner)} auto-harvested @spanner entries remain intact.")
    print("    You can now walk through Module 3 and Module 4 manually from a clean slate.")


if __name__ == "__main__":
    main()
