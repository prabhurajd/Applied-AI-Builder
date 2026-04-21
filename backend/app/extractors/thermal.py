"""Extract structured data from a Bosch GTC 400 C-style thermal report PDF.

Each page has one thermal finding with a highly uniform layout:
  Thermal image : <FILENAME>.JPG
  Device : <DEVICE>  |  Serial Number : <SN>
  [thermal false-color image]   [metadata table]
  [paired RGB photo]              Hotspot : X.Y °C
                                  Coldspot : X.Y °C
                                  Emissivity : 0.94
                                  Reflected temperature : 23 °C
                                  <date>

No vision needed — everything except the images is text.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import fitz

from app.models.schema import ImageRef, ThermalFinding, ThermalReport


FILENAME_RE = re.compile(r"Thermal image\s*:\s*(\S+)", re.IGNORECASE)
DEVICE_RE = re.compile(r"Device\s*:\s*(.+?)(?:\s+Serial Number|$)", re.IGNORECASE)
HOTSPOT_RE = re.compile(r"Hotspot\s*:\s*([\d.]+)\s*°?\s*C", re.IGNORECASE)
COLDSPOT_RE = re.compile(r"Coldspot\s*:\s*([\d.]+)\s*°?\s*C", re.IGNORECASE)
EMISSIVITY_RE = re.compile(r"Emissivity\s*:\s*([\d.]+)", re.IGNORECASE)
REFL_TEMP_RE = re.compile(r"Reflected temperature\s*:\s*([\d.]+)\s*°?\s*C", re.IGNORECASE)
DATE_RE = re.compile(r"\b(\d{1,2}/\d{1,2}/\d{2,4})\b")


def _float_or_none(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_page_text(text: str) -> dict:
    """Extract fields from a thermal page's concatenated text."""
    out: dict = {}
    m = FILENAME_RE.search(text)
    if m:
        out["filename"] = m.group(1).strip()
    m = DEVICE_RE.search(text)
    if m:
        out["device"] = m.group(1).strip()
    m = HOTSPOT_RE.search(text)
    if m:
        out["hotspot_c"] = _float_or_none(m.group(1))
    m = COLDSPOT_RE.search(text)
    if m:
        out["coldspot_c"] = _float_or_none(m.group(1))
    m = EMISSIVITY_RE.search(text)
    if m:
        out["emissivity"] = _float_or_none(m.group(1))
    m = REFL_TEMP_RE.search(text)
    if m:
        out["reflected_temp_c"] = _float_or_none(m.group(1))
    m = DATE_RE.search(text)
    if m:
        out["date"] = m.group(1).strip()
    return out


def extract_thermal(pdf_path: str, storage_dir: Path, job_id: str) -> ThermalReport:
    """Parse every page of a thermal report.

    Per page: extract text fields, then the two large images (thermal + RGB).
    The thermal image sits in the upper half, the RGB photo in the lower half
    — identified by y-position.
    """
    out_dir = storage_dir / "jobs" / job_id / "thermal_images"
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf_path)
    findings: list[ThermalFinding] = []
    image_refs: list[ImageRef] = []

    try:
        for pnum in range(len(doc)):
            page = doc[pnum]
            text = page.get_text("text")
            if "Thermal image" not in text and "Hotspot" not in text:
                continue  # not a thermal finding page

            fields = _parse_page_text(text)
            fields.setdefault("filename", f"page-{pnum+1}")

            # Extract two big images. Filter by minimum dimension.
            infos = page.get_image_info(xrefs=True)
            big = [
                i for i in infos
                if i.get("width", 0) >= 300 and i.get("height", 0) >= 200
            ]
            # Dedupe by (xref, rounded bbox origin)
            seen = set()
            unique = []
            for i in big:
                key = (i["xref"], round(i["bbox"][0]), round(i["bbox"][1]))
                if key in seen:
                    continue
                seen.add(key)
                unique.append(i)
            # Sort by y-position (thermal is top, RGB is bottom)
            unique.sort(key=lambda i: i["bbox"][1])

            thermal_id = None
            rgb_id = None
            stem = fields["filename"].rsplit(".", 1)[0]
            for idx, img in enumerate(unique[:2]):
                role = "thermal" if idx == 0 else "rgb"
                img_id = f"{stem}-{role}"
                try:
                    pix = fitz.Pixmap(doc, img["xref"])
                    if pix.n - pix.alpha > 3:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    out_path = out_dir / f"{img_id}.png"
                    pix.save(out_path)
                    image_refs.append(
                        ImageRef(
                            id=img_id,
                            source="thermal",
                            page=pnum + 1,
                            label=f"{stem} ({role})",
                            file_path=str(out_path),
                            width=pix.width,
                            height=pix.height,
                        )
                    )
                    pix = None
                    if role == "thermal":
                        thermal_id = img_id
                    else:
                        rgb_id = img_id
                except Exception:
                    continue

            findings.append(ThermalFinding(
                page=pnum + 1,
                filename=fields.get("filename", ""),
                date=fields.get("date"),
                device=fields.get("device"),
                hotspot_c=fields.get("hotspot_c"),
                coldspot_c=fields.get("coldspot_c"),
                emissivity=fields.get("emissivity"),
                reflected_temp_c=fields.get("reflected_temp_c"),
                thermal_image_id=thermal_id,
                rgb_image_id=rgb_id,
            ))

    finally:
        doc.close()

    return ThermalReport(findings=findings, images=image_refs)
