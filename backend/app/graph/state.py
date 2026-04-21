from __future__ import annotations

from typing import Optional, TypedDict

from app.models.schema import DDRReport, InspectionReport, ThermalReport


class DDRState(TypedDict, total=False):
    """LangGraph pipeline state. Keys are optional because they're added as
    nodes execute. The `messages` and `progress_log` keys are used to stream
    progress to the frontend via SSE.
    """

    job_id: str
    inspection_pdf_path: str
    thermal_pdf_path: str
    storage_dir: str

    inspection: Optional[InspectionReport]
    thermal: Optional[ThermalReport]
    merged_areas: Optional[list[dict]]  # intermediate: merged inspection+thermal per area
    ddr: Optional[DDRReport]

    error: Optional[str]
    current_node: Optional[str]
    progress_log: list[dict]  # each entry: {"node": str, "status": str, "message": str}
