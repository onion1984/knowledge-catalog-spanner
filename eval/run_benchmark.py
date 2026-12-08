#!/usr/bin/env python3
"""Automated 6-Question Multi-Modal Benchmark Runner & Scorecard Generator.

Usage:
  source ./env.sh
  .venv/bin/python eval/run_benchmark.py --mode baseline
  .venv/bin/python eval/run_benchmark.py --mode grounded
  .venv/bin/python eval/run_benchmark.py --mode compare
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import yaml
from google.cloud import spanner

from agent.baseline_spanner_agent import create_baseline_agent
from agent.common.telemetry import stream_agent_run
from agent.grounded_kc_spanner_agent import create_grounded_agent

QUESTIONS_PATH = REPO_ROOT / "eval" / "questions.yaml"
RESULTS_DIR = REPO_ROOT / "eval" / "results"


def compute_ground_truth(questions: list[dict[str, Any]]) -> dict[str, list[list[Any]]]:
    project_id = os.environ["GCP_PROJECT_ID"]
    instance_id = os.environ["SPANNER_INSTANCE"]
    database_id = os.environ["SPANNER_DATABASE"]
    db = spanner.Client(project=project_id).instance(instance_id).database(database_id)
    gt: dict[str, list[list[Any]]] = {}
    for q in questions:
        try:
            with db.snapshot() as snap:
                rows = [list(r) for r in snap.execute_sql(q["ground_truth_sql"])]
            gt[q["id"]] = rows
        except Exception as exc:
            gt[q["id"]] = [[f"GT_ERROR: {exc}"]]
    return gt


def evaluate_run(q: dict[str, Any], metrics: dict[str, Any]) -> dict[str, Any]:
    answer = metrics.get("final_answer") or ""
    sql_joined = "\n".join(metrics.get("sql_queries") or [])
    param_blobs: list[str] = []
    for step in metrics.get("tool_trace") or []:
        if step.get("kind") == "tool_call" and str(step.get("tool", "")).startswith("spanner_"):
            params = (step.get("args") or {}).get("parameters")
            if params:
                param_blobs.append(json.dumps(params, default=str))
    sql_with_params = sql_joined + ("\n" + "\n".join(param_blobs) if param_blobs else "")
    signals = q.get("expected_plan_signals") or {}

    entity_hits = [e for e in (q.get("expected_entities") or []) if e.lower() in answer.lower()]
    entity_total = len(q.get("expected_entities") or [])

    forbidden_hits = [
        p for p in (signals.get("forbidden_patterns") or []) if re.search(re.escape(p), sql_joined, re.I)
    ]
    required_hits = [
        p for p in (signals.get("required_patterns") or []) if re.search(re.escape(p), sql_with_params, re.I)
    ]
    required_total = len(signals.get("required_patterns") or [])

    passed_entities = entity_total == 0 or len(entity_hits) == entity_total
    passed_sql = len(forbidden_hits) == 0 and len(required_hits) == required_total
    no_error = not metrics.get("error")

    status = "PASS" if (no_error and passed_entities and passed_sql) else (
        "PARTIAL" if (no_error and passed_entities) else "FAIL"
    )
    return {
        "status": status,
        "entity_score": f"{len(entity_hits)}/{entity_total}",
        "sql_signal_score": f"{len(required_hits)}/{required_total}",
        "forbidden_hits": forbidden_hits,
    }


async def run_single(agent_label: str, builder, prompt: str) -> dict[str, Any]:
    final_metrics: dict[str, Any] = {}
    async for ev in stream_agent_run(agent_label, builder, prompt):
        if ev.get("type") == "complete":
            final_metrics = ev["metrics"]
    return final_metrics


async def run_suite(mode: str, only_ids: set[str] | None = None) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    spec = yaml.safe_load(QUESTIONS_PATH.read_text(encoding="utf-8"))
    questions = [q for q in spec["questions"] if not only_ids or q["id"] in only_ids]

    print("Computing deterministic Spanner ground truth for Q1–Q6...")
    ground_truth = compute_ground_truth(questions)

    modes_to_run = ["baseline", "grounded"] if mode == "compare" else [mode]
    all_runs: dict[str, dict[str, Any]] = {m: {} for m in modes_to_run}

    for m in modes_to_run:
        builder = create_baseline_agent if m == "baseline" else create_grounded_agent
        print(f"\n=== Running {m.upper()} agent ({len(questions)} questions) ===")
        for q in questions:
            qid = q["id"]
            print(f"  -> {qid} ({q['modality']}): {q['title']}...", flush=True)
            metrics = await run_single(m, builder, q["prompt"])
            score = evaluate_run(q, metrics)
            all_runs[m][qid] = {"metrics": metrics, "score": score, "ground_truth_rows": len(ground_truth[qid])}
            badges = ", ".join(metrics.get("spanner_plan", {}).get("badges", []))
            print(
                f"     [{score['status']}] turns={metrics.get('turns')} tools={metrics.get('tool_calls')} "
                f"retries={metrics.get('retries')} tokens={metrics.get('total_tokens')} "
                f"latency={metrics.get('latency_ms', 0)/1000:.1f}s plan=[{badges}]"
            )

    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    md_lines = [
        f"# ApexForge Multi-Modal Benchmark Scorecard ({mode.upper()})",
        "",
        f"- **Timestamp:** {ts}",
        f"- **Project:** `{os.environ.get('GCP_PROJECT_ID')}`",
        f"- **Spanner:** `{os.environ.get('SPANNER_INSTANCE')}/{os.environ.get('SPANNER_DATABASE')}` (`{os.environ.get('GCP_REGION')}`)",
        f"- **Model:** `{os.environ.get('AGENT_MODEL', 'gemini-4-neon')}` (`{os.environ.get('GOOGLE_CLOUD_LOCATION', 'global')}`)",
        "",
    ]

    if mode == "compare":
        md_lines.append("| Q# | Modality | Baseline Status | Grounded Status | Turns (B→G) | SQLs (B→G) | Retries (B→G) | Tokens (B→G) | Latency (B→G) | Baseline PLAN | Grounded PLAN |")
        md_lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
        for q in questions:
            qid = q["id"]
            b = all_runs["baseline"][qid]
            g = all_runs["grounded"][qid]
            bm, gm = b["metrics"], g["metrics"]
            bp = ", ".join(bm.get("spanner_plan", {}).get("badges", [])) or "—"
            gp = ", ".join(gm.get("spanner_plan", {}).get("badges", [])) or "—"
            b_sqls = len(bm.get("sql_queries") or [])
            g_sqls = len(gm.get("sql_queries") or [])
            md_lines.append(
                f"| **{qid}** | {q['modality']} | {b['score']['status']} | {g['score']['status']} | "
                f"{bm['turns']} → {gm['turns']} | {b_sqls} → {g_sqls} | {bm['retries']} → {gm['retries']} | "
                f"{bm['total_tokens']:,} → {gm['total_tokens']:,} | {bm['latency_ms']/1000:.1f}s → {gm['latency_ms']/1000:.1f}s | {bp} | {gp} |"
            )
    else:
        m = modes_to_run[0]
        md_lines.append("| Q# | Modality | Status | Entities | SQL Signals | Turns | Tool Calls | Retries | Tokens | Latency | Spanner PLAN Badges |")
        md_lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | ---: | ---: | :--- |")
        for q in questions:
            qid = q["id"]
            rec = all_runs[m][qid]
            rm, sc = rec["metrics"], rec["score"]
            badges = ", ".join(rm.get("spanner_plan", {}).get("badges", [])) or "—"
            md_lines.append(
                f"| **{qid}** | {q['modality']} | {sc['status']} | {sc['entity_score']} | {sc['sql_signal_score']} | "
                f"{rm['turns']} | {rm['tool_calls']} | {rm['retries']} | {rm['total_tokens']:,} | "
                f"{rm['latency_ms']/1000:.1f}s | {badges} |"
            )

    scorecard_file = RESULTS_DIR / f"scorecard_{mode}.md"
    trace_file = RESULTS_DIR / f"trace_{mode}.json"
    scorecard_file.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    trace_file.write_text(json.dumps(all_runs, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved scorecard -> {scorecard_file}")
    print(f"Saved trace     -> {trace_file}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ApexForge 6-question multi-modal Spanner benchmark.")
    parser.add_argument("--mode", choices=["baseline", "grounded", "compare"], default="baseline")
    parser.add_argument("--questions", nargs="*", help="Optional subset of question IDs, e.g. Q1 Q3")
    args = parser.parse_args()
    asyncio.run(run_suite(args.mode, set(args.questions) if args.questions else None))


if __name__ == "__main__":
    main()
