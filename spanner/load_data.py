#!/usr/bin/env python3
"""Deterministic medium-scale multi-modal manufacturing data loader for ApexForge.

Populates:
  - 4 Plants, 16 ProductionLines, 400 WorkOrders
  - ~6,000 ProductionBatches (with nested IoT JSON SensorTelemetry & realistic CALIBRATION/TEST_RUN/CANCELLED rows)
  - ~6,000 QualityInspections
  - ~1,500 dirty/duplicate trap rows in ProductionBatches_Staging
  - ~2,000 SupplyChainGraph nodes & edges (including planted Supplier-X -> Lot-409 recall tree & Q6 smoking gun)
  - ~3,000 MaintenanceLogs & ~500 QualityIncidentReports (with Search Indexes)
  - ~1,000 DefectRootCauseLibrary reports embedded in batches via Vertex AI text-embedding-005 (asia-southeast1)
  - Runs a 1-row ML.PREDICT(MODEL TextEmbeddingModel, ...) smoke test at the end.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import sys
import time
from typing import Iterable, Sequence

from google import genai
from google.genai import types
from google.cloud import spanner

SEED = 42
BATCH_WRITE_SIZE = 500
EMBED_BATCH_SIZE = 50


def chunked(seq: Sequence, size: int) -> Iterable[Sequence]:
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def write_batches(database, table: str, columns: list[str], rows: list[tuple]) -> None:
    total = 0
    for chunk in chunked(rows, BATCH_WRITE_SIZE):
        with database.batch() as batch:
            batch.insert_or_update(table=table, columns=columns, values=list(chunk))
        total += len(chunk)
    print(f"  [OK] {table}: {total:,} rows")


def generate_embeddings(
    project_id: str, location: str, model_name: str, texts: list[str]
) -> list[list[float]]:
    client = genai.Client(vertexai=True, project=project_id, location=location)
    embeddings: list[list[float]] = []
    for i, batch_texts in enumerate(chunked(texts, EMBED_BATCH_SIZE)):
        resp = client.models.embed_content(
            model=model_name,
            contents=list(batch_texts),
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=768,
            ),
        )
        for emb in resp.embeddings:
            embeddings.append([float(v) for v in emb.values])
        if (i + 1) % 5 == 0 or (i + 1) * EMBED_BATCH_SIZE >= len(texts):
            print(f"  [Embed] {min((i + 1) * EMBED_BATCH_SIZE, len(texts))}/{len(texts)} reports embedded")
    return embeddings


def main() -> None:
    project_id = os.environ["GCP_PROJECT_ID"]
    instance_id = os.environ["SPANNER_INSTANCE"]
    database_id = os.environ["SPANNER_DATABASE"]
    embed_location = os.environ.get("EMBEDDING_LOCATION", "asia-southeast1")
    embed_model = os.environ.get("EMBEDDING_MODEL", "text-embedding-005")

    rng = random.Random(SEED)
    # Fixed reference clock in Q4 2026 so "last quarter" (Q3 2026: Jul-Sep 2026) is deterministic
    now_utc = dt.datetime(2026, 11, 15, 0, 0, 0, tzinfo=dt.timezone.utc)

    print(f"Connecting to Spanner {project_id}/{instance_id}/{database_id}...")
    spanner_client = spanner.Client(project=project_id)
    instance = spanner_client.instance(instance_id)
    database = instance.database(database_id)

    # 1. Plants & ProductionLines & Machines
    plants = [
        ("Plant-A", "ApexForge Singapore Precision Hub", "APAC", "Singapore", "TIER_1"),
        ("Plant-B", "ApexForge Penang Advanced Machining", "APAC", "Malaysia", "TIER_1"),
        ("Plant-C", "ApexForge Tokyo Micro-Robotics", "APAC", "Japan", "TIER_1"),
        ("Plant-D", "ApexForge Munich Aerospace Works", "EMEA", "Germany", "TIER_2"),
    ]
    write_batches(database, "Plants", ["plant_id", "plant_name", "region", "country", "tier"], plants)

    line_types = ["CNC_MILLING", "CNC_MILLING", "ROBOTIC_WELD", "THERMAL_CURE"]
    lines = []
    machines = []
    machine_idx = 1
    for plant_id, _, _, _, _ in plants:
        for li in range(1, 5):
            line_id = f"Line-{li}"
            ltype = line_types[li - 1]
            lines.append((plant_id, line_id, f"{plant_id} {line_id} ({ltype})", ltype, "ACTIVE"))
            for mi in range(1, 4):
                m_id = f"MCH-{machine_idx:03d}"
                model_map = {
                    "CNC_MILLING": "Haas-UMC-1000-5X",
                    "ROBOTIC_WELD": "Fanuc-ArcMate-120iD",
                    "THERMAL_CURE": "Despatch-LBB2-27",
                }
                machines.append((m_id, plant_id, line_id, model_map[ltype], ltype))
                machine_idx += 1

    write_batches(database, "ProductionLines", ["plant_id", "line_id", "line_name", "line_type", "status"], lines)
    write_batches(database, "Machines", ["machine_id", "plant_id", "line_id", "machine_model", "machine_type"], machines)

    # 2. Suppliers
    suppliers = [
        ("Supplier-X", "ApexAlloy Corp", "Japan", "TIER_1", "HIGH", 142.50),
        ("Supplier-Y", "NordicTitan Metals", "Sweden", "TIER_1", "LOW", 168.00),
        ("Supplier-Z", "Pacific Precision Bearings", "Taiwan", "TIER_2", "MEDIUM", 84.75),
        ("Supplier-W", "RheinMetallurgy GmbH", "Germany", "TIER_1", "LOW", 155.20),
        ("Supplier-V", "Kansai MicroSensors KK", "Japan", "TIER_2", "MEDIUM", 62.10),
        ("Supplier-U", "DeltaFasteners SG", "Singapore", "TIER_3", "LOW", 21.40),
    ]
    write_batches(
        database,
        "Suppliers",
        ["supplier_id", "supplier_name", "country", "tier", "risk_rating", "contract_pricing_usd"],
        suppliers,
    )

    # 3. WorkOrders, ProductionBatches (with nested IoT JSON), QualityInspections, Staging Trap
    skus = ["AF-TURBINE-700", "AF-ROTOR-X4", "AF-ACTUATOR-90", "AF-HOUSING-TI6", "AF-VALVE-HP2"]
    work_orders = []
    batches = []
    inspections = []
    staging_rows = []
    machine_batch_edges = []

    plant_machines: dict[tuple[str, str], list[str]] = {}
    for m_id, p_id, l_id, _, _ in machines:
        plant_machines.setdefault((p_id, l_id), []).append(m_id)

    # Track specific batches for Q6 smoking-gun linkage
    planted_q6_batches: list[tuple[str, str, str, str]] = []

    wo_counter = 1
    batch_counter = 1
    insp_counter = 1

    for plant_id, line_id, _, ltype, _ in lines:
        for _ in range(25):  # 16 lines * 25 = 400 WorkOrders
            wo_id = f"WO-{wo_counter:04d}"
            sku = rng.choice(skus)
            days_ago = rng.randint(5, 240)
            sched_start = now_utc - dt.timedelta(days=days_ago, hours=rng.randint(0, 23))
            work_orders.append((plant_id, line_id, wo_id, sku, rng.randint(100, 300), sched_start, "CLOSED"))

            for bi in range(15):  # 400 * 15 = 6,000 ProductionBatches
                b_id = f"BATCH-{batch_counter:05d}"
                r = rng.random()
                if r < 0.05:
                    run_type = "CALIBRATION"
                elif r < 0.09:
                    run_type = "TEST_RUN"
                else:
                    run_type = "PRODUCTION"

                bs = "CANCELLED" if rng.random() < 0.05 else "COMPLETED"
                units_prod = rng.randint(80, 200)

                # Deliberately vary plant FPY realistically
                plant_fpy_base = {"Plant-A": 0.962, "Plant-B": 0.918, "Plant-C": 0.974, "Plant-D": 0.941}[plant_id]
                if run_type != "PRODUCTION":
                    fpy_ratio = rng.uniform(0.55, 0.75)
                else:
                    fpy_ratio = min(0.995, max(0.75, rng.gauss(plant_fpy_base, 0.018)))

                first_pass = int(round(units_prod * fpy_ratio))
                rem = units_prod - first_pass
                reworked = int(round(rem * rng.uniform(0.3, 0.6)))
                scrapped = rem - reworked
                completed_at = sched_start + dt.timedelta(hours=bi * 3 + rng.randint(1, 4))

                # Plant 12 high-vibration batches on CNC_MILLING lines for Q6 smoking gun
                is_q6_target = (
                    ltype == "CNC_MILLING"
                    and run_type == "PRODUCTION"
                    and bs == "COMPLETED"
                    and len(planted_q6_batches) < 12
                    and plant_id in ("Plant-A", "Plant-B")
                    and completed_at >= dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc)
                )
                if is_q6_target:
                    vib_rms = round(rng.uniform(5.2, 7.4), 2)
                    bearing_temp = round(rng.uniform(89.0, 102.5), 1)
                    faults = ["PLC-ERR-402-SPINDLE-VIB", "PLC-WARN-88-BEARING-TEMP"]
                    planted_q6_batches.append((plant_id, line_id, wo_id, b_id))
                else:
                    vib_rms = round(rng.uniform(0.8, 3.6), 2)
                    bearing_temp = round(rng.uniform(48.0, 76.0), 1)
                    faults = [] if rng.random() < 0.93 else ["PLC-INFO-104-COOLANT-LOW"]

                telemetry = {
                    "spindle_metrics": {
                        "vibration_peak_rms_mm_s": vib_rms,
                        "rpm_avg": rng.randint(8500, 14500) if ltype == "CNC_MILLING" else 0,
                    },
                    "thermal_profile": {
                        "bearing_temp_celsius": bearing_temp,
                        "ambient_temp_celsius": round(rng.uniform(21.0, 25.5), 1),
                    },
                    "plc_diagnostics": {
                        "active_fault_codes": faults,
                        "cycle_time_sec": round(rng.uniform(18.0, 45.0), 1),
                    },
                    "calibration_meta": {
                        "sensor_firmware_rev": "fw-4.12.2",
                    },
                }

                batches.append((
                    plant_id, line_id, wo_id, b_id,
                    run_type, bs,
                    units_prod, first_pass, reworked, scrapped,
                    completed_at, json.dumps(telemetry),
                ))

                # Machine -> Batch edge (subset to keep graph edges ~2,000 total)
                if batch_counter <= 600 or is_q6_target:
                    m_id = rng.choice(plant_machines[(plant_id, line_id)])
                    machine_batch_edges.append((m_id, plant_id, line_id, wo_id, b_id))

                # QualityInspection row (1 per batch)
                insp_id = f"INSP-{insp_counter:05d}"
                pass_flag = scrapped <= 2 and not is_q6_target
                is_rework_pass = (not pass_flag) and reworked > 0
                defect_code = (
                    "DEF-VIB-MICROFRACTURE"
                    if is_q6_target
                    else (None if pass_flag else rng.choice(["DEF-DIM-TOL", "DEF-SURF-BURR", "DEF-WELD-POROSITY"]))
                )
                note = (
                    "Excessive spindle vibration RMS above 4.5 mm/s; micro-fracture traces on titanium housing"
                    if is_q6_target
                    else ("Passed optical metrology gate" if pass_flag else f"Flagged for {defect_code}")
                )
                inspections.append((
                    plant_id, line_id, wo_id, b_id, insp_id,
                    completed_at + dt.timedelta(minutes=25),
                    pass_flag, is_rework_pass, defect_code, note,
                ))

                # Populate Staging trap table with deliberately inflated/unfiltered numbers (1,500 rows)
                if batch_counter <= 1500:
                    staging_rows.append((
                        f"STG-{b_id}", plant_id, line_id, run_type, bs,
                        units_prod, first_pass + reworked, completed_at,
                    ))

                batch_counter += 1
                insp_counter += 1
            wo_counter += 1

    write_batches(database, "WorkOrders", ["plant_id", "line_id", "work_order_id", "product_sku", "target_units", "scheduled_start", "status"], work_orders)
    write_batches(
        database,
        "ProductionBatches",
        [
            "plant_id", "line_id", "work_order_id", "batch_id",
            "run_type", "batch_status",
            "units_produced", "units_first_pass_ok", "units_reworked_ok", "units_scrapped",
            "completed_at", "sensor_telemetry",
        ],
        batches,
    )
    write_batches(
        database,
        "QualityInspections",
        [
            "plant_id", "line_id", "work_order_id", "batch_id", "inspection_id",
            "inspected_at", "pass_flag", "is_rework_pass", "defect_code", "inspector_notes",
        ],
        inspections,
    )
    write_batches(
        database,
        "ProductionBatches_Staging",
        ["batch_id", "plant_id", "line_id", "run_type", "batch_status", "units_total", "units_passed", "ingested_at"],
        staging_rows,
    )

    # 4. SupplyChainGraph Nodes & Edges (including planted Lot-409 recall tree & Q6 smoking gun)
    component_lots = []
    subassemblies = []
    finished_units = []
    sup_lot_edges = []
    lot_sub_edges = []
    sub_unit_edges = []
    batch_lot_edges = []

    # Planted defective alloy lot: Supplier-X -> Lot-409 -> 4 SubAssemblies -> 10 FinishedUnits
    lot409_time = dt.datetime(2026, 8, 12, 9, 0, 0, tzinfo=dt.timezone.utc)
    component_lots.append(("Lot-409", "Supplier-X", "TI-BILLET-6AL4V", "Ti-6Al-4V-Batch409", lot409_time, "RECALL_QUARANTINE"))
    sup_lot_edges.append(("Supplier-X", "Lot-409", dt.date(2026, 8, 10)))

    recall_customers = ["AeroDynamics Global", "Helios Robotics", "Vanguard Propulsion", "Stratos Aviation", "Orbital Systems"]
    unit_num = 1
    for sa_i in range(1, 5):
        sa_id = f"SA-409-{sa_i:02d}"
        subassemblies.append((sa_id, "ASM-TURBINE-CORE", "Plant-A" if sa_i <= 2 else "Plant-B", lot409_time + dt.timedelta(days=sa_i * 2)))
        lot_sub_edges.append(("Lot-409", sa_id, 12))
        for _ in range(2 if sa_i <= 2 else 3):  # 2+2+3+3 = 10 affected FinishedUnits
            u_serial = f"UNIT-409-{unit_num:03d}"
            finished_units.append((
                u_serial, "AF-TURBINE-700", recall_customers[(unit_num - 1) % len(recall_customers)],
                f"SHIP-2026-{900 + unit_num}", lot409_time + dt.timedelta(days=10 + unit_num),
            ))
            sub_unit_edges.append((sa_id, u_serial, lot409_time + dt.timedelta(days=8 + unit_num)))
            unit_num += 1

    # Link all 12 planted Q6 high-vibration batches to Supplier-X lots (Lot-409 and Lot-410)
    component_lots.append(("Lot-410", "Supplier-X", "TI-BILLET-6AL4V", "Ti-6Al-4V-Batch410", lot409_time + dt.timedelta(days=3), "UNDER_REVIEW"))
    sup_lot_edges.append(("Supplier-X", "Lot-410", dt.date(2026, 8, 13)))
    for idx, (p_id, l_id, wo_id, b_id) in enumerate(planted_q6_batches):
        target_lot = "Lot-409" if idx < 7 else "Lot-410"
        batch_lot_edges.append((p_id, l_id, wo_id, b_id, target_lot, rng.randint(15, 40)))

    # Background SupplyChainGraph data (~200 lots, ~250 subassemblies, ~350 finished units)
    supplier_ids = [s[0] for s in suppliers]
    alloy_grades = ["Ti-6Al-4V", "Inconel-718", "Al-7075-T6", "SS-316L"]
    part_codes = ["TI-BILLET-6AL4V", "BRG-CERAMIC-90", "SHAFT-INC718", "HSG-AL7075", "SNS-VIB-3X"]

    bg_lot_ids = []
    for li in range(1, 201):
        l_id = f"Lot-{500 + li}"
        s_id = rng.choice(supplier_ids)
        recv = now_utc - dt.timedelta(days=rng.randint(15, 220))
        component_lots.append((l_id, s_id, rng.choice(part_codes), rng.choice(alloy_grades), recv, "APPROVED"))
        sup_lot_edges.append((s_id, l_id, (recv - dt.timedelta(days=2)).date()))
        bg_lot_ids.append(l_id)

    bg_sa_ids = []
    for si in range(1, 251):
        sa_id = f"SA-{si:04d}"
        built = now_utc - dt.timedelta(days=rng.randint(10, 200))
        subassemblies.append((sa_id, rng.choice(["ASM-TURBINE-CORE", "ASM-ACTUATOR-DRIVE", "ASM-ROTOR-HUB"]), rng.choice(["Plant-A", "Plant-B", "Plant-C", "Plant-D"]), built))
        for chosen_lot in rng.sample(bg_lot_ids, 2):
            lot_sub_edges.append((chosen_lot, sa_id, rng.randint(4, 20)))
        bg_sa_ids.append(sa_id)

    for ui in range(1, 351):
        u_serial = f"UNIT-{ui:05d}"
        shipped = now_utc - dt.timedelta(days=rng.randint(1, 180))
        finished_units.append((u_serial, rng.choice(skus), rng.choice(recall_customers), f"SHIP-2026-{ui:04d}", shipped))
        for chosen_sa in rng.sample(bg_sa_ids, 2):
            sub_unit_edges.append((chosen_sa, u_serial, shipped - dt.timedelta(days=2)))

    # Link 300 normal batches to background lots
    for b_row in batches[:300]:
        p_id, l_id, wo_id, b_id = b_row[0], b_row[1], b_row[2], b_row[3]
        if (p_id, l_id, wo_id, b_id) not in planted_q6_batches:
            batch_lot_edges.append((p_id, l_id, wo_id, b_id, rng.choice(bg_lot_ids), rng.randint(10, 30)))

    write_batches(database, "ComponentLots", ["lot_id", "supplier_id", "part_code", "alloy_grade", "received_at", "qa_status"], component_lots)
    write_batches(database, "SubAssemblies", ["subassembly_id", "assembly_code", "plant_id", "built_at"], subassemblies)
    write_batches(database, "FinishedUnits", ["unit_serial", "product_sku", "customer_name", "shipment_id", "shipped_at"], finished_units)
    write_batches(database, "SupplierSuppliesLot", ["supplier_id", "lot_id", "shipped_date"], sup_lot_edges)
    write_batches(database, "LotUsedInSubAssembly", ["lot_id", "subassembly_id", "qty_used"], lot_sub_edges)
    write_batches(database, "SubAssemblyInFinishedUnit", ["subassembly_id", "unit_serial", "installed_at"], sub_unit_edges)
    write_batches(database, "MachineProducedBatch", ["machine_id", "plant_id", "line_id", "work_order_id", "batch_id"], machine_batch_edges)
    write_batches(database, "BatchConsumedLot", ["plant_id", "line_id", "work_order_id", "batch_id", "lot_id", "qty_consumed"], batch_lot_edges)

    # 5. MaintenanceLogs (3,000 rows) & QualityIncidentReports (500 rows) — FTS
    maint_templates = [
        "Routine preventive lubrication completed on axis-Z ball screw; coolant pressure nominal.",
        "Replaced worn hydraulic seal on clamp fixture; verified zero leakage under 120 bar test.",
        "Calibrated laser tool setter and updated spindle offset table after shift handover.",
        "Cleaned chip conveyor auger and flushed filtration sump; no alarm codes present.",
        "Inspected pneumatic gripper jaws and tightened manifold fittings on robotic cell.",
        "Firmware patch applied to PLC controller; verified emergency stop interlock latency.",
    ]
    planted_fts_notes = [
        "Detected severe spindle bearing chatter at 13,200 RPM during titanium roughing pass; scheduled emergency bearing replacement.",
        "CNC spindle experienced acute bearing chatter and harmonic resonance; vibration exceeded 5.4 mm/s RMS.",
        "Unplanned thermal shutdown triggered on CNC milling head after bearing housing reached 96 C.",
        "Automated thermal shutdown engaged by PLC interlock due to coolant pump cavitation on CNC line.",
        "Operator reported intermittent spindle bearings chattering under heavy axial feed load.",
    ]
    maint_rows = []
    for i in range(1, 3001):
        m_id, p_id, l_id, _, m_type = rng.choice(machines)
        logged_at = now_utc - dt.timedelta(days=rng.randint(1, 240), hours=rng.randint(0, 23))
        if i <= 45 and m_type == "CNC_MILLING":
            note = planted_fts_notes[i % len(planted_fts_notes)]
            sev = "CRITICAL"
        else:
            note = rng.choice(maint_templates)
            sev = rng.choice(["LOW", "MEDIUM"])
        maint_rows.append((f"LOG-{i:05d}", p_id, l_id, m_id, logged_at, f"TECH-{rng.randint(101, 145)}", sev, note))

    write_batches(
        database,
        "MaintenanceLogs",
        ["log_id", "plant_id", "line_id", "machine_id", "logged_at", "technician_id", "severity", "log_notes"],
        maint_rows,
    )

    incident_rows = []
    iso_clauses = ["ISO-9001:8.7", "ISO-9001:8.5.2", "AS9100D:8.5.1", "IATF-16949:10.2.3"]
    incident_templates = [
        "Non-conforming titanium billet hardness variance quarantined per lot traceability protocol.",
        "Surface roughness Ra exceeded 0.8 um specification on turbine housing flange.",
        "Calibration drift detected on CMM probe; re-verified prior 12 units with zero escapes.",
        "Supplier certificate of conformance missing heat-treat lot signature; batch placed on hold.",
    ]
    for i in range(1, 501):
        b_row = rng.choice(batches[:1000])
        incident_rows.append((
            f"INC-{i:04d}", b_row[0], b_row[3], rng.choice(iso_clauses),
            b_row[10] + dt.timedelta(hours=2), rng.choice(incident_templates),
        ))
    write_batches(
        database,
        "QualityIncidentReports",
        ["incident_id", "plant_id", "batch_id", "iso_clause", "recorded_at", "summary"],
        incident_rows,
    )

    # 6. DefectRootCauseLibrary (1,000 rows) + Vertex AI text-embedding-005 batch embeddings
    print("Generating 1,000 DefectRootCauseLibrary failure reports and embeddings...")
    planted_reports = [
        (
            "RCA-0001", "Plant-B", dt.datetime(2026, 4, 18, tzinfo=dt.timezone.utc),
            "SPINDLE_MICRO_FRACTURE", "CNC_MILLING",
            "High-RPM Titanium Milling Micro-Fractures Linked to Spindle Bearing Wear",
            "Root cause investigation confirmed intermittent micro-fractures along Ti-6Al-4V turbine ribs milled above 12,000 RPM. Accelerometer telemetry showed spindle vibration RMS spiking above 5.0 mm/s caused by premature ceramic bearing spalling and resonant chatter.",
        ),
        (
            "RCA-0002", "Plant-A", dt.datetime(2026, 6, 9, tzinfo=dt.timezone.utc),
            "SPINDLE_MICRO_FRACTURE", "CNC_MILLING",
            "Subsurface Cracking in Titanium Alloy Housings During High-Speed Finish Cuts",
            "Metallurgical inspection of scrapped Ti-6Al-4V housings revealed hairline stress micro-fractures initiated by high-frequency tool chatter at 13,500 RPM. Excess alloy hardness variation from supplier billet Lot-388 accelerated bearing degradation and thermal spikes.",
        ),
        (
            "RCA-0003", "Plant-A", dt.datetime(2025, 11, 22, tzinfo=dt.timezone.utc),
            "BEARING_FAILURE", "CNC_MILLING",
            "Ceramic Spindle Bearing Cage Fatigue and Vibration Anomaly on Haas UMC-1000",
            "Sustained spindle vibration exceeding 4.8 mm/s RMS paired with bearing temperatures above 90 C led to catastrophic bearing failure and dimensional chatter marks across titanium batches.",
        ),
        (
            "RCA-0004", "Plant-B", dt.datetime(2025, 8, 14, tzinfo=dt.timezone.utc),
            "SPINDLE_MICRO_FRACTURE", "CNC_MILLING",
            "Thermal Shock Micro-Cracking in Titanium Milling Under Degraded Coolant Flow",
            "Intermittent coolant starvation during high-RPM titanium pocket milling induced localized thermal gradients and microscopic surface fractures along thin-walled actuator flanges.",
        ),
        (
            "RCA-0005", "Plant-C", dt.datetime(2026, 2, 3, tzinfo=dt.timezone.utc),
            "BEARING_FAILURE", "CNC_MILLING",
            "Harmonic Vibration Chatter from Worn Spindle Bearings Producing Micro-Cracks",
            "Acoustic emission logs isolated worn angular-contact spindle bearings generating severe vibration spikes above 5.5 mm/s and microscopic edge fractures on precision titanium components.",
        ),
    ]

    bg_categories = [
        ("WELD_POROSITY", "ROBOTIC_WELD", "Shielding Gas Contamination Causing Weld Bead Porosity", "Argon shielding gas regulator leak introduced atmospheric nitrogen into robotic TIG weld pool causing subsurface gas pores."),
        ("THERMAL_WARPAGE", "THERMAL_CURE", "Uneven Oven Airflow Resulting in Composite Cure Warpage", "Blocked baffle damper in curing oven zone-3 created a 14 C gradient that warped thermoset actuator brackets during ramp-down."),
        ("FIXTURE_CLAMP_DRIFT", "CNC_MILLING", "Hydraulic Workholding Pressure Drop Inducing Bore Concentricity Drift", "Internal bypass in hydraulic accumulator lowered clamping force by 18%, allowing slight workpiece shift during boring operations."),
        ("SENSOR_CALIBRATION", "ROBOTIC_WELD", "Optical Seam Tracker Lens Fouling Causing Weld Path Offset", "Weld spatter accumulated on optical seam-tracking protective glass causing a 0.4 mm lateral path offset on housing seams."),
        ("COATING_DELAMINATION", "THERMAL_CURE", "Pre-Treatment Degreasing Residue Leading to Anodized Layer Peeling", "Elevated surfactant concentration in ultrasonic rinse tank left trace organic film causing localized coating delamination after thermal cycling."),
        ("TOOL_FLANK_WEAR", "CNC_MILLING", "Accelerated Carbide Insert Flank Wear on Inconel Turning", "Exceeded recommended insert life by 40 parts on Inconel-718 shaft turning, producing burrs and elevated cutting torque."),
    ]

    rca_meta = list(planted_reports)
    for i in range(len(planted_reports) + 1, 1001):
        cat, mtype, title_base, narr_base = bg_categories[i % len(bg_categories)]
        p_id = rng.choice(["Plant-A", "Plant-B", "Plant-C", "Plant-D"])
        rec_at = now_utc - dt.timedelta(days=rng.randint(5, 700))
        rca_meta.append((
            f"RCA-{i:04d}", p_id, rec_at, cat, mtype,
            f"{title_base} (Case #{i})",
            f"{narr_base} Observed at {p_id} on {mtype} cell during shift {rng.randint(1, 3)}; corrective action CAPA-{i:04d} verified.",
        ))

    texts_to_embed = [f"{r[5]}. {r[6]}" for r in rca_meta]
    t0 = time.time()
    vectors = generate_embeddings(project_id, embed_location, embed_model, texts_to_embed)
    print(f"  [OK] Embedded 1,000 reports in {time.time() - t0:.1f}s using {embed_model} @ {embed_location}")

    rca_rows = [(*meta, vec) for meta, vec in zip(rca_meta, vectors)]
    write_batches(
        database,
        "DefectRootCauseLibrary",
        ["report_id", "plant_id", "recorded_at", "failure_category", "machine_type", "title", "narrative", "embedding"],
        rca_rows,
    )

    # 7. Smoke-test query-time in-database ML.PREDICT on TextEmbeddingModel
    print("Running 1-row in-database ML.PREDICT smoke test against TextEmbeddingModel...")
    smoke_sql = """
    SELECT
      ARRAY_LENGTH(embeddings.values) AS vector_dim,
      embeddings.statistics.token_count AS token_count
    FROM ML.PREDICT(
      MODEL TextEmbeddingModel,
      (SELECT 'micro-fractures during high-RPM titanium milling' AS content, 'RETRIEVAL_QUERY' AS task_type)
    )
    """
    with database.snapshot() as snapshot:
        results = list(snapshot.execute_sql(smoke_sql))
    print(f"  [OK] ML.PREDICT smoke test passed: {results}")
    print("\nAll multi-modal ApexForge data seeded successfully!")


if __name__ == "__main__":
    main()
