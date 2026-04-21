"""FastAPI routes: upload PDFs, get job status, stream SSE progress, download outputs."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sse_starlette.sse import EventSourceResponse

from app.api.jobs import registry, run_pipeline
from app.config import settings


router = APIRouter()


@router.get("/health")
async def health():
    return {"ok": True}


@router.post("/generate")
async def generate(
    inspection: UploadFile = File(...),
    thermal: UploadFile = File(...),
):
    """Accept two PDFs, kick off the pipeline in the background, return job_id."""
    if not inspection.filename or not inspection.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Inspection file must be a PDF")
    if not thermal.filename or not thermal.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Thermal file must be a PDF")

    job = registry.create()
    job_dir = settings.storage_path / "jobs" / job.id
    job_dir.mkdir(parents=True, exist_ok=True)

    inspection_path = job_dir / "inspection.pdf"
    thermal_path = job_dir / "thermal.pdf"
    inspection_path.write_bytes(await inspection.read())
    thermal_path.write_bytes(await thermal.read())

    asyncio.create_task(run_pipeline(job, inspection_path, thermal_path))
    return {"job_id": job.id, "status": job.status}


@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    job = registry.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job.to_public()


@router.get("/jobs/{job_id}/stream")
async def stream_job(job_id: str):
    """SSE endpoint that emits a message every time the job state changes.
    Terminates when job is completed or failed."""
    job = registry.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    async def event_generator():
        # Emit initial state
        yield {"event": "update", "data": json.dumps(job.to_public())}
        while True:
            try:
                await asyncio.wait_for(job.event.wait(), timeout=30)
            except asyncio.TimeoutError:
                # Heartbeat so the connection stays warm on Railway
                yield {"event": "heartbeat", "data": "{}"}
                continue
            yield {"event": "update", "data": json.dumps(job.to_public())}
            if job.status in ("completed", "failed"):
                break

    return EventSourceResponse(event_generator())


@router.get("/jobs/{job_id}/report/{fmt}")
async def download_report(job_id: str, fmt: str):
    job = registry.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if fmt not in job.outputs:
        raise HTTPException(404, f"Output format '{fmt}' not available yet")
    path = settings.storage_path / job.outputs[fmt]
    if not path.exists():
        raise HTTPException(500, "Output file missing on disk")
    media = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "json": "application/json",
    }[fmt]
    return FileResponse(str(path), media_type=media, filename=path.name)


@router.get("/jobs/{job_id}/images/{image_id}")
async def get_image(job_id: str, image_id: str):
    """Serve an extracted image so the frontend can preview the report inline."""
    job = registry.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    img = job.images_map.get(image_id)
    if not img:
        raise HTTPException(404, "Image not found")
    path = Path(img.file_path)
    if not path.exists():
        raise HTTPException(404, "Image file missing on disk")
    return FileResponse(str(path), media_type="image/png")
