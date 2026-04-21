from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ImageRef(BaseModel):
    """A single image extracted from a source PDF."""

    id: str
    source: Literal["inspection", "thermal"]
    page: int
    label: Optional[str] = None
    file_path: str
    width: int
    height: int
    caption: Optional[str] = None


class InspectionObservation(BaseModel):
    """One side (negative / positive) of an Impacted Area in the inspection report."""

    area_index: int
    side: Literal["negative", "positive"]
    description: str
    photo_ids: list[str] = Field(default_factory=list)


class InspectionArea(BaseModel):
    """A single Impacted Area in the inspection report."""

    index: int
    negative: Optional[InspectionObservation] = None
    positive: Optional[InspectionObservation] = None


class InspectionReport(BaseModel):
    """Parsed inspection report."""

    customer_name: Optional[str] = None
    property_type: Optional[str] = None
    property_age: Optional[str] = None
    floors: Optional[str] = None
    inspection_date: Optional[str] = None
    inspected_by: Optional[str] = None
    address: Optional[str] = None
    impacted_rooms: Optional[str] = None

    score: Optional[str] = None
    flagged_items: Optional[int] = None

    areas: list[InspectionArea] = Field(default_factory=list)
    summary_table: list[dict] = Field(default_factory=list)
    checklists: dict[str, str] = Field(default_factory=dict)
    images: list[ImageRef] = Field(default_factory=list)


class ThermalFinding(BaseModel):
    """One thermal image and its metadata."""

    page: int
    filename: str
    date: Optional[str] = None
    device: Optional[str] = None
    hotspot_c: Optional[float] = None
    coldspot_c: Optional[float] = None
    emissivity: Optional[float] = None
    reflected_temp_c: Optional[float] = None
    thermal_image_id: Optional[str] = None
    rgb_image_id: Optional[str] = None

    @property
    def delta_c(self) -> Optional[float]:
        if self.hotspot_c is not None and self.coldspot_c is not None:
            return round(self.hotspot_c - self.coldspot_c, 2)
        return None


class ThermalReport(BaseModel):
    findings: list[ThermalFinding] = Field(default_factory=list)
    images: list[ImageRef] = Field(default_factory=list)


# ---------- DDR Output Schema ----------


class DDRAreaObservation(BaseModel):
    """One area section in the Area-wise Observations of the DDR."""

    area_name: str
    impacted_description: str
    probable_source: Optional[str] = None
    thermal_evidence: Optional[str] = None
    image_ids: list[str] = Field(default_factory=list)


class DDRReport(BaseModel):
    """Final Detailed Diagnostic Report structure matching the 7 task sections."""

    property_issue_summary: str
    area_observations: list[DDRAreaObservation] = Field(default_factory=list)
    probable_root_cause: str
    severity_assessment: str
    severity_level: Literal["Low", "Medium", "High", "Critical", "Not Available"] = "Not Available"
    recommended_actions: list[str] = Field(default_factory=list)
    additional_notes: list[str] = Field(default_factory=list)
    missing_or_unclear: list[str] = Field(default_factory=list)

    metadata: dict = Field(default_factory=dict)


# ---------- Job state ----------


class JobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    current_node: Optional[str] = None
    progress: int = 0
    error: Optional[str] = None
    report: Optional[DDRReport] = None
    outputs: dict[str, str] = Field(default_factory=dict)
