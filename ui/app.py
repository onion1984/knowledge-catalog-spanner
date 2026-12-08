"""FastAPI backend hosting Baseline vs. Knowledge-Catalog-Grounded ADK agents side-by-side."""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any, Literal

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent.baseline_spanner_agent import create_baseline_agent
from agent.common.telemetry import stream_agent_run
from agent.grounded_kc_spanner_agent import create_grounded_agent

REPO_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
QUESTIONS_PATH = REPO_ROOT / "eval" / "questions.yaml"

app = FastAPI(title="ApexForge: Knowledge Catalog + Multi-Modal Spanner Demo")


@app.middleware("http")
async def no_stale_static_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class RunRequest(BaseModel):
    prompt: str
    mode: Literal["baseline", "grounded", "both"] = "both"


# In-memory store for resilient background runs (immune to 60s HTTP proxy / NAT stream resets)
_RUNS: dict[str, dict[str, Any]] = {}
_MAX_RUNS = 50
_RUN_TTL_SECONDS = 1800.0


def _prune_old_runs() -> None:
    now = time.perf_counter()
    expired = [rid for rid, r in _RUNS.items() if r.get("done") and (now - r["started_at"]) > _RUN_TTL_SECONDS]
    for rid in expired:
        _RUNS.pop(rid, None)
    if len(_RUNS) > _MAX_RUNS:
        oldest = sorted(_RUNS.items(), key=lambda kv: kv[1]["started_at"])[: len(_RUNS) - _MAX_RUNS]
        for rid, _ in oldest:
            _RUNS.pop(rid, None)


@app.post("/api/runs")
async def start_run(req: RunRequest) -> dict[str, Any]:
    """Start Baseline/Grounded agents in a background task and return a run_id immediately (<20ms)."""
    _prune_old_runs()
    run_id = uuid.uuid4().hex[:12]
    run_state: dict[str, Any] = {
        "run_id": run_id,
        "mode": req.mode,
        "started_at": time.perf_counter(),
        "events": [],
        "done": False,
    }
    _RUNS[run_id] = run_state

    async def _run_agent(name: str, builder) -> None:
        try:
            async for ev in stream_agent_run(name, builder, req.prompt):
                run_state["events"].append(ev)
        except Exception as exc:
            run_state["events"].append({"type": "error", "agent": name, "error": str(exc)})

    async def _orchestrate() -> None:
        tasks: list[asyncio.Task] = []
        if req.mode in ("baseline", "both"):
            tasks.append(asyncio.create_task(_run_agent("baseline", create_baseline_agent)))
        if req.mode in ("grounded", "both"):
            tasks.append(asyncio.create_task(_run_agent("grounded", create_grounded_agent)))
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            run_state["events"].append({"type": "all_done"})
            run_state["done"] = True

    asyncio.create_task(_orchestrate())
    return {"run_id": run_id, "mode": req.mode}


@app.get("/api/runs/{run_id}")
async def poll_run(run_id: str, after: int = 0) -> dict[str, Any]:
    """Return incremental events since `after` immediately (<10ms) so proxies never time out."""
    run_state = _RUNS.get(run_id)
    if not run_state:
        raise HTTPException(status_code=404, detail="Run not found or expired")
    events = run_state["events"]
    start_idx = max(0, min(after, len(events)))
    new_events = events[start_idx:]
    return {
        "run_id": run_id,
        "events": new_events,
        "next_index": len(events),
        "done": run_state["done"],
        "elapsed_ms": int((time.perf_counter() - run_state["started_at"]) * 1000),
    }


def _load_questions() -> list[dict[str, Any]]:
    if not QUESTIONS_PATH.exists():
        return []
    data = yaml.safe_load(QUESTIONS_PATH.read_text(encoding="utf-8")) or {}
    return [
        {
            "id": q["id"],
            "title": q["title"],
            "modality": q["modality"],
            "prompt": q["prompt"],
        }
        for q in data.get("questions", [])
    ]


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    return {
        "status": "ok",
        "project": os.environ.get("GCP_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
        "spanner_instance": os.environ.get("SPANNER_INSTANCE", "apexforge-mfg-instance"),
        "spanner_database": os.environ.get("SPANNER_DATABASE", "apexforge_db"),
        "kc_location": os.environ.get("KC_LOCATION", "asia-southeast1"),
        "kc_context_set_id": os.environ.get("KC_CONTEXT_SET_ID", "apexforge-mfg-context"),
        "agent_model": os.environ.get("AGENT_MODEL", "gemini-4-neon"),
    }


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/questions")
async def get_questions() -> dict[str, Any]:
    return {
        "config": await healthz(),
        "questions": _load_questions(),
    }


@app.post("/api/run")
async def run_agents(req: RunRequest) -> StreamingResponse:
    """Stream SSE events for baseline, grounded, or both ADK agents running in parallel."""

    async def event_generator():
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        tasks: list[asyncio.Task] = []

        async def pump(name: str, builder):
            try:
                async for ev in stream_agent_run(name, builder, req.prompt):
                    await queue.put(ev)
            except Exception as exc:
                await queue.put({"type": "error", "agent": name, "error": str(exc)})

        if req.mode in ("baseline", "both"):
            tasks.append(asyncio.create_task(pump("baseline", create_baseline_agent)))
        if req.mode in ("grounded", "both"):
            tasks.append(asyncio.create_task(pump("grounded", create_grounded_agent)))

        async def wait_done():
            await asyncio.gather(*tasks, return_exceptions=True)
            await queue.put(None)

        watcher = asyncio.create_task(wait_done())
        started_at = time.perf_counter()
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=5.0)
                except asyncio.TimeoutError:
                    elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                    yield f": keepalive\ndata: {json.dumps({'type': 'heartbeat', 'elapsed_ms': elapsed_ms})}\n\n"
                    continue
                if item is None:
                    break
                yield f"data: {json.dumps(item, default=str)}\n\n"
            yield f"data: {json.dumps({'type': 'all_done'})}\n\n"
        finally:
            watcher.cancel()
            for t in tasks:
                if not t.done():
                    t.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
