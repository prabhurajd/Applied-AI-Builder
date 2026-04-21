"""Smoke-test: run extractors + render a stub DDR as PDF & DOCX.

No LLM calls. Proves the plumbing works.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.extractors.inspection import extract_inspection
from app.extractors.thermal import extract_thermal
from app.models.schema import DDRAreaObservation, DDRReport
from app.renderers.docx_renderer import render_ddr_docx
from app.renderers.pdf_renderer import render_ddr_pdf


def main():
    job_id = "smoke-test"
    storage = settings.storage_path
    insp = extract_inspection(
        "../Input docs/Sample Report.pdf", storage, job_id,
    )
    therm = extract_thermal(
        "../Input docs/Thermal Images.pdf", storage, job_id,
    )

    # Build a stub DDR from the raw parse (no LLM)
    area_obs = []
    for area in insp.areas:
        neg = area.negative
        pos = area.positive
        if not (neg or pos):
            continue
        name_parts = []
        if neg:
            name_parts.append(neg.description)
        if pos:
            name_parts.append(f"(+ve: {pos.description})")
        impacted = neg.description if neg else "Not Available"
        src = pos.description if pos else "Not Available"
        all_photos = (neg.photo_ids if neg else []) + (pos.photo_ids if pos else [])
        area_obs.append(DDRAreaObservation(
            area_name=(neg.description if neg else name_parts[0])[:60],
            impacted_description=impacted,
            probable_source=src,
            thermal_evidence="Not Available (stub)",
            image_ids=all_photos,
        ))

    ddr = DDRReport(
        property_issue_summary=(
            "Seven impacted areas identified across the flat with dampness at "
            "skirting level and ceiling, traceable to bathroom tile hollowness, "
            "concealed plumbing leakage, and external wall cracks. (stub)"
        ),
        area_observations=area_obs,
        probable_root_cause="Stub root cause.",
        severity_assessment="Stub severity reasoning.",
        severity_level="High",
        recommended_actions=["Stub action 1", "Stub action 2"],
        additional_notes=["Stub note"],
        missing_or_unclear=["Customer name not provided", "Area 7 positive side description cut off in source"],
        metadata={},
    )

    images_map = {i.id: i for i in insp.images + therm.images}
    metadata = {
        "customer_name": insp.customer_name or "Not Available",
        "property_type": insp.property_type,
        "floors": insp.floors,
        "inspection_date": insp.inspection_date,
        "inspected_by": insp.inspected_by,
        "impacted_rooms": insp.impacted_rooms,
        "flagged_items": insp.flagged_items,
    }

    out_dir = storage / "outputs" / job_id
    out_dir.mkdir(parents=True, exist_ok=True)

    pdf = render_ddr_pdf(ddr, images_map, metadata, out_dir / "DDR.pdf")
    docx = render_ddr_docx(ddr, images_map, metadata, out_dir / "DDR.docx")

    print(f"Wrote PDF:  {pdf} ({pdf.stat().st_size} bytes)")
    print(f"Wrote DOCX: {docx} ({docx.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
