"""In-memory job registry + background runner for the DDR pipeline.

For a 24-hour prototype, persistence is intentionally out of scope (user
confirmed: no database). If the process restarts, jobs are lost — that's fine.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from app.config import settings
from app.graph.pipeline import ddr_graph
from app.models.schema import DDRReport, ImageRef
from app.renderers.docx_renderer import render_ddr_docx
from app.renderers.pdf_renderer import render_ddr_pdf


class Job:
    def __init__(self, job_id: str):
        self.id = job_id
        self.status: str = "queued"
        self.current_node: Optional[str] = None
        self.error: Optional[str] = None
        self.progress_log: list[dict] = []
        self.ddr: Optional[DDRReport] = None
        self.images_map: Dict[str, ImageRef] = {}
        self.metadata: Dict[str, Any] = {}
        self.outputs: Dict[str, str] = {}  # "pdf" | "docx" | "json" -> relative path
        # Async primitive so SSE consumers can wait for updates
        self.event = asyncio.Event()

    def emit(self):
        self.event.set()
        self.event = asyncio.Event()

    def to_public(self) -> dict:
        return {
            "job_id": self.id,
            "status": self.status,
            "current_node": self.current_node,
            "error": self.error,
            "progress_log": self.progress_log,
            "outputs": self.outputs,
            "ddr": self.ddr.model_dump() if self.ddr else None,
            "images_map": {k: v.model_dump() for k, v in self.images_map.items()},
            "metadata": self.metadata,
        }


class JobRegistry:
    def __init__(self):
        self._jobs: Dict[str, Job] = {}

    def create(self) -> Job:
        job = Job(job_id=uuid.uuid4().hex[:12])
        self._jobs[job.id] = job
        return job

    def get(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)


registry = JobRegistry()


async def run_pipeline(job: Job, inspection_path: Path, thermal_path: Path):
    """Run the LangGraph pipeline in a background task, streaming progress
    events onto the job object."""
    job.status = "running"
    job.emit()
    try:
        loop = asyncio.get_event_loop()

        initial_state = {
            "job_id": job.id,
            "inspection_pdf_path": str(inspection_path),
            "thermal_pdf_path": str(thermal_path),
            "storage_dir": str(settings.storage_path),
            "progress_log": [],
        }

        # Stream state updates via astream
        async for state_update in ddr_graph.astream(initial_state):
            # state_update is dict of {node_name: partial_state}
            for node_name, partial in state_update.items():
                if "progress_log" in partial:
                    job.progress_log = partial["progress_log"]
                if "current_node" in partial:
                    job.current_node = partial["current_node"]
                if "error" in partial and partial["error"]:
                    job.error = partial["error"]
                    job.status = "failed"
                    job.emit()
                    return
                if "inspection" in partial and partial["inspection"]:
                    insp = partial["inspection"]
                    for img in insp.images:
                        job.images_map[img.id] = img
                    job.metadata.update({
                        "customer_name": insp.customer_name or "Not Available",
                        "property_type": insp.property_type or "Not Available",
                        "property_age": insp.property_age or "Not Available",
                        "floors": insp.floors or "Not Available",
                        "address": insp.address or "Not Available",
                        "inspection_date": insp.inspection_date or "Not Available",
                        "inspected_by": insp.inspected_by or "Not Available",
                        "impacted_rooms": insp.impacted_rooms or "Not Available",
                        "score": insp.score or "Not Available",
                        "flagged_items": insp.flagged_items,
                    })
                if "thermal" in partial and partial["thermal"]:
                    for img in partial["thermal"].images:
                        job.images_map[img.id] = img
                if "ddr" in partial and partial["ddr"]:
                    job.ddr = partial["ddr"]
                job.emit()

        if job.error:
            job.status = "failed"
        else:
            # Render outputs
            if job.ddr is None:
                job.status = "failed"
                job.error = "Pipeline completed without producing a DDR"
            else:
                out_dir = settings.storage_path / "outputs" / job.id
                out_dir.mkdir(parents=True, exist_ok=True)
                pdf_path = out_dir / "DDR.pdf"
                docx_path = out_dir / "DDR.docx"
                json_path = out_dir / "DDR.json"

                def _render():
                    render_ddr_pdf(job.ddr, job.images_map, job.metadata, pdf_path)
                    render_ddr_docx(job.ddr, job.images_map, job.metadata, docx_path)
                    json_path.write_text(json.dumps(job.ddr.model_dump(), indent=2))

                await loop.run_in_executor(None, _render)

                rel_out = lambda p: str(p.relative_to(settings.storage_path))
                job.outputs = {
                    "pdf": rel_out(pdf_path),
                    "docx": rel_out(docx_path),
                    "json": rel_out(json_path),
                }
                job.status = "completed"
                job.progress_log.append({
                    "node": "render",
                    "status": "completed",
                    "message": "Rendered PDF, DOCX and JSON outputs",
                })
        job.emit()
    except Exception as e:
        job.error = str(e)
        job.status = "failed"
        job.progress_log.append({
            "node": "pipeline",
            "status": "failed",
            "message": str(e),
        })
        job.emit()
