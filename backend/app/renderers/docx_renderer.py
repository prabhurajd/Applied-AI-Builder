"""Render a DDRReport to DOCX via python-docx."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.shared import Inches, Pt, RGBColor

from app.models.schema import DDRReport, ImageRef


_SEVERITY_COLORS = {
    "Low": RGBColor(0x16, 0x65, 0x34),
    "Medium": RGBColor(0x92, 0x40, 0x0E),
    "High": RGBColor(0x99, 0x1B, 0x1B),
    "Critical": RGBColor(0x7F, 0x1D, 0x1D),
    "Not Available": RGBColor(0x37, 0x41, 0x51),
}


def _add_heading(doc: Document, text: str, level: int = 1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
    return h


def _add_para(doc: Document, text: str, *, italic: bool = False, bold: bool = False, color: RGBColor | None = None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.italic = italic
    r.bold = bold
    if color is not None:
        r.font.color.rgb = color
    return p


def _add_meta_row(table, label: str, value: str):
    row = table.add_row().cells
    row[0].text = label
    row[1].text = value or "Not Available"
    for c in row:
        c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    # Style label
    row[0].paragraphs[0].runs[0].bold = True


def render_ddr_docx(ddr: DDRReport, images_map: dict[str, ImageRef], metadata: dict, out_path: Path) -> Path:
    doc = Document()

    # Cover
    title = doc.add_heading("Detailed Diagnostic Report", level=0)
    subtitle = doc.add_paragraph()
    sub_run = subtitle.add_run("Property Assessment Summary")
    sub_run.italic = True

    # Metadata table
    meta_table = doc.add_table(rows=0, cols=2)
    meta_table.style = "Light Grid Accent 1"
    _add_meta_row(meta_table, "Property Type", metadata.get("property_type") or "Not Available")
    _add_meta_row(meta_table, "Floors", str(metadata.get("floors") or "Not Available"))
    _add_meta_row(meta_table, "Inspection Date", metadata.get("inspection_date") or "Not Available")
    _add_meta_row(meta_table, "Inspected By", metadata.get("inspected_by") or "Not Available")
    _add_meta_row(meta_table, "Impacted Rooms", metadata.get("impacted_rooms") or "Not Available")
    _add_meta_row(meta_table, "Severity", ddr.severity_level or "Not Available")

    doc.add_paragraph()

    # 1. Summary
    _add_heading(doc, "1. Property Issue Summary", 1)
    doc.add_paragraph(ddr.property_issue_summary)

    # 2. Area-wise Observations
    _add_heading(doc, "2. Area-wise Observations", 1)
    for idx, area in enumerate(ddr.area_observations, 1):
        _add_heading(doc, f"{idx}. {area.area_name}", 2)
        p = doc.add_paragraph()
        p.add_run("What we observed: ").bold = True
        p.add_run(area.impacted_description)

        p = doc.add_paragraph()
        p.add_run("Probable source: ").bold = True
        p.add_run(area.probable_source or "Not Available")

        if area.thermal_evidence and area.thermal_evidence != "Not Available":
            p = doc.add_paragraph()
            run = p.add_run("Thermal evidence: ")
            run.bold = True
            run.font.color.rgb = RGBColor(0x99, 0x1B, 0x1B)
            p.add_run(area.thermal_evidence)

        # Images — add up to 6 in a 3-col table
        imgs = [images_map[i] for i in area.image_ids if i in images_map][:6]
        if imgs:
            img_table = doc.add_table(rows=0, cols=3)
            img_table.autofit = True
            for r_start in range(0, len(imgs), 3):
                row_imgs = imgs[r_start:r_start + 3]
                row = img_table.add_row().cells
                for ci, img in enumerate(row_imgs):
                    cell = row[ci]
                    try:
                        cell.paragraphs[0].add_run().add_picture(img.file_path, width=Inches(1.8))
                        cap_p = cell.add_paragraph(img.label or "")
                        cap_p.runs[0].font.size = Pt(7.5)
                        cap_p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
                    except Exception:
                        cell.text = "Image Not Available"
            if len(area.image_ids) > 6:
                p = doc.add_paragraph(f"+ {len(area.image_ids) - 6} more photo(s) on file.")
                p.runs[0].italic = True
                p.runs[0].font.size = Pt(8.5)
        else:
            _add_para(doc, "Image Not Available", italic=True, color=RGBColor(0x9C, 0xA3, 0xAF))

    # 3. Root Cause
    _add_heading(doc, "3. Probable Root Cause", 1)
    doc.add_paragraph(ddr.probable_root_cause)

    # 4. Severity
    _add_heading(doc, "4. Severity Assessment", 1)
    p = doc.add_paragraph()
    sev_run = p.add_run(f"Severity: {ddr.severity_level}")
    sev_run.bold = True
    sev_run.font.color.rgb = _SEVERITY_COLORS.get(ddr.severity_level, RGBColor(0, 0, 0))
    doc.add_paragraph(ddr.severity_assessment)

    # 5. Recommended Actions
    _add_heading(doc, "5. Recommended Actions", 1)
    if ddr.recommended_actions:
        for a in ddr.recommended_actions:
            doc.add_paragraph(a, style="List Number")
    else:
        _add_para(doc, "Not Available", italic=True)

    # 6. Additional Notes
    _add_heading(doc, "6. Additional Notes", 1)
    if ddr.additional_notes:
        for a in ddr.additional_notes:
            doc.add_paragraph(a, style="List Bullet")
    else:
        _add_para(doc, "None.", italic=True)

    # 7. Missing / Unclear
    _add_heading(doc, "7. Missing or Unclear Information", 1)
    if ddr.missing_or_unclear:
        for m in ddr.missing_or_unclear:
            doc.add_paragraph(m, style="List Bullet")
    else:
        _add_para(doc, "No gaps identified.", italic=True)

    # Footer note
    _add_para(
        doc,
        "This report was generated automatically from the provided inspection "
        "and thermal documents. Nothing has been inferred beyond what those "
        "sources stated explicitly.",
        italic=True,
        color=RGBColor(0x6B, 0x72, 0x80),
    )

    doc.save(str(out_path))
    return out_path
