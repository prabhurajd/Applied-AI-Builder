"""Extract structured data from an UrbanRoof-style inspection PDF.

Strategy: parse text blocks with positions (no vision). The PDF is structurally
self-labeling — 'Impacted Area N', 'Negative/Positive side Description',
'Photo N' labels are all text we can read. Images are extracted from the
Appendix section (pages after the 'Appendix' header) since those are
full-size photos.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF

from app.models.schema import (
    ImageRef,
    InspectionArea,
    InspectionObservation,
    InspectionReport,
)


AREA_HEADER = re.compile(r"^Impacted Area\s+(\d+)\s*$", re.IGNORECASE)
SIDE_DESC_HEADER = re.compile(
    r"^(Negative|Positive)\s+side\s+Description\b(.*)$", re.IGNORECASE
)
SIDE_PHOTOS_HEADER = re.compile(
    r"^(Negative|Positive)\s+side\s+photographs", re.IGNORECASE
)
PHOTO_NUM = re.compile(r"Photo\s+(\d+)", re.IGNORECASE)

# Right-column threshold: description text sits roughly at x >= 350
RIGHT_COL_X = 340

STOP_TOKENS = {
    "Site Details",
    "Impacted Area",
    "Checklist:",
    "Checklists",
    "Inspection Checklists",
    "SUMMARY TABLE",
    "Appendix",
    "Stuctural Condition of RCC Members",
    "Structural Condition of RCC Members",
}


def _flatten(text: str) -> str:
    return " ".join(s.strip() for s in text.split("\n") if s.strip())


# ------------------------- METADATA -------------------------

_META_KEYS = [
    ("customer_name", "Customer Name"),
    ("mobile", "Mobile:"),
    ("email", "Email:"),
    ("address", "Address:"),
    ("property_age", "Property Age (In years):"),
    ("property_type", "Property Type:"),
    ("floors", "Floors:"),
    ("inspection_date", "Inspection Date and Time:"),
    ("inspected_by", "Inspected By:"),
]


def _parse_metadata(doc: fitz.Document) -> dict:
    """Walk page 1 blocks and map each known key block to its value block."""
    if len(doc) == 0:
        return {}
    page = doc[0]
    blocks = page.get_text("blocks")
    # Normalize
    items = []
    for b in blocks:
        x0, y0, x1, y1, text, *_ = b
        flat = _flatten(text)
        if flat:
            items.append((y0, x0, x1, flat))
    items.sort(key=lambda i: (i[0], i[1]))

    meta: dict = {}

    # Some keys have value inline after "|" in the same block
    # Others have value on a separate block to the right.
    for y0, x0, x1, text in items:
        for attr, key in _META_KEYS:
            if attr in meta:
                continue
            if text.startswith(key):
                after = text[len(key):].strip()
                if after.startswith("|"):
                    after = after[1:].strip()
                if after:
                    meta[attr] = after
                else:
                    # Look for the nearest block to the right at similar y
                    candidates = [
                        (abs(y0 - y), t)
                        for (y, xx0, xx1, t) in items
                        if y0 - 3 <= y <= y0 + 24 and xx0 > x1 - 5 and t != text and not any(t.startswith(k[1]) for k in _META_KEYS)
                    ]
                    if candidates:
                        candidates.sort()
                        meta[attr] = candidates[0][1]

    # Score / flagged items (page 1 header row)
    for y0, x0, x1, text in items:
        if "Score" in text and "%" in text:
            # block like: "Score  | 85.71%  | Flagged items  | 1 Actions  | 0"
            m_score = re.search(r"Score\s*\|?\s*([\d.]+%)", text)
            if m_score:
                meta["score"] = m_score.group(1)
            m_flag = re.search(r"Flagged items\s*\|?\s*(\d+)", text)
            if m_flag:
                meta["flagged_items"] = int(m_flag.group(1))
            break

    # Impacted Areas/Rooms — multi-line value
    impacted = _find_impacted_rooms(doc)
    if impacted:
        meta["impacted_rooms"] = impacted
    return meta


def _find_impacted_rooms(doc: fitz.Document) -> Optional[str]:
    """The 'Impacted Areas/Rooms' field appears on page 3 typically, as a label
    on the left and a multi-line list on the right."""
    for pnum in range(min(len(doc), 5)):
        page = doc[pnum]
        blocks = page.get_text("blocks")
        items = [(b[1], b[0], b[2], _flatten(b[4])) for b in blocks if _flatten(b[4])]
        items.sort(key=lambda i: (i[0], i[1]))
        label_y = None
        label_x1 = None
        for y0, x0, x1, text in items:
            if text.startswith("Impacted Areas/Rooms"):
                label_y = y0
                label_x1 = x1
                # maybe value is on the same block after newline
                rest = text.replace("Impacted Areas/Rooms", "").strip()
                if rest:
                    return rest
                break
        if label_y is None:
            continue
        # Collect blocks to the right within a vertical range
        vals = []
        for y0, x0, x1, text in items:
            if label_y - 20 <= y0 <= label_y + 40 and x0 > (label_x1 or 0) - 5:
                if text.startswith("Impacted Areas/Rooms"):
                    continue
                vals.append(text)
        if vals:
            # Strip trailing commas/spaces from each fragment so joining
            # doesn't produce ",," artifacts.
            cleaned = [v.rstrip(",. ").strip() for v in vals if v.strip(",. ")]
            return ", ".join(cleaned)
    return None


# ------------------------- AREAS -------------------------


def _find_appendix_page(doc: fitz.Document) -> Optional[int]:
    for pnum in range(len(doc)):
        txt = doc[pnum].get_text("text")
        if re.search(r"^\s*Appendix\s*$", txt, re.MULTILINE) or txt.strip().startswith("Appendix"):
            if "Impacted Area" not in txt:
                return pnum
    return None


def _find_summary_page(doc: fitz.Document) -> Optional[int]:
    for pnum in range(len(doc)):
        txt = doc[pnum].get_text("text")
        if "SUMMARY TABLE" in txt:
            return pnum
    return None


def _parse_areas(doc: fitz.Document) -> list[InspectionArea]:
    """Walk area pages and collect areas with descriptions + photo numbers.

    Each block is represented as (page, y0, x0, x1, flat_text). We first
    locate anchor blocks (area header, side description header, side photos
    header). For each 'side Description' anchor, we:
      - take any trailing text in the same block after 'Description'
      - plus all right-column (x0 >= RIGHT_COL_X) blocks between this anchor
        and the NEXT anchor (photos/desc/area), joined as description.
    For each 'side photographs' anchor, we collect all Photo N labels until
    the next anchor.
    """
    appendix = _find_appendix_page(doc) or len(doc)
    summary = _find_summary_page(doc) or len(doc)

    # Collect blocks from area pages only (those containing 'Impacted Area')
    all_blocks: list[tuple[int, float, float, float, str]] = []  # (page, y0, x0, x1, text)
    for pnum in range(min(appendix, summary)):
        page = doc[pnum]
        txt = page.get_text("text")
        if "Impacted Area" not in txt:
            continue
        for b in page.get_text("blocks"):
            x0, y0, x1, y1, text, *_ = b
            flat = _flatten(text)
            if flat:
                all_blocks.append((pnum, y0, x0, x1, flat))
    all_blocks.sort(key=lambda b: (b[0], b[1], b[2]))

    # Identify anchors
    anchors: list[tuple[int, str, int]] = []  # (block_index, kind, extra)
    for i, (page, y, x0, x1, text) in enumerate(all_blocks):
        m_area = AREA_HEADER.match(text)
        if m_area:
            anchors.append((i, "area", int(m_area.group(1))))
            continue
        m_desc = SIDE_DESC_HEADER.match(text)
        if m_desc:
            side = m_desc.group(1).lower()
            anchors.append((i, f"desc-{side}", i))
            continue
        m_photos = SIDE_PHOTOS_HEADER.match(text)
        if m_photos:
            side = m_photos.group(1).lower()
            anchors.append((i, f"photos-{side}", i))
            continue

    # Build area list by walking anchors sequentially
    areas: list[InspectionArea] = []
    current_area: Optional[InspectionArea] = None
    current_obs: Optional[InspectionObservation] = None
    current_obs_side: Optional[str] = None

    def attach_obs():
        nonlocal current_obs, current_obs_side
        if current_area and current_obs:
            current_obs.description = re.sub(r"\s+", " ", current_obs.description).strip()
            if current_obs_side == "negative":
                current_area.negative = current_obs
            else:
                current_area.positive = current_obs
        current_obs = None
        current_obs_side = None

    def flush_area():
        nonlocal current_area
        if current_area:
            attach_obs()
            areas.append(current_area)
            current_area = None

    for ai, (block_idx, kind, extra) in enumerate(anchors):
        next_block_idx = (
            anchors[ai + 1][0] if ai + 1 < len(anchors) else len(all_blocks)
        )
        page, y, x0, x1, text = all_blocks[block_idx]

        if kind == "area":
            flush_area()
            current_area = InspectionArea(index=extra)
            continue

        if kind.startswith("desc-"):
            attach_obs()
            side = kind.split("-")[1]
            if current_area is None:
                continue
            # Trailing text after "Description" in the same block
            m = SIDE_DESC_HEADER.match(text)
            trailing = (m.group(2) or "").strip() if m else ""

            # Find previous anchor block index to bound backward lookup
            prev_anchor_block_idx = (
                anchors[ai - 1][0] if ai >= 1 else -1
            )

            # Collect right-column blocks between PREV anchor and NEXT anchor.
            # Some descriptions start with a fragment rendered just above the
            # 'Positive side Description' label (e.g. 'Common Bathroom tile'
            # sitting a few pixels above the header line in the right column).
            before_parts: list[str] = []
            after_parts: list[str] = [trailing] if trailing else []

            for bi in range(prev_anchor_block_idx + 1, next_block_idx):
                if bi == block_idx:
                    continue
                bp, by, bx0, bx1, btext = all_blocks[bi]
                if bp != page:
                    continue
                if bx0 < RIGHT_COL_X:
                    continue
                if any(btext.startswith(stop) for stop in STOP_TOKENS):
                    continue
                # Before the anchor: require close vertical proximity
                if bi < block_idx:
                    if y - by <= 20:
                        before_parts.append(btext)
                else:
                    after_parts.append(btext)

            desc = " ".join(p for p in (before_parts + after_parts) if p).strip()
            current_obs = InspectionObservation(
                area_index=current_area.index,
                side=side,  # type: ignore
                description=desc,
            )
            current_obs_side = side
            continue

        if kind.startswith("photos-"):
            # Collect photo numbers between this anchor and next anchor
            if current_obs is None:
                continue
            for bi in range(block_idx + 1, next_block_idx):
                bp, by, bx0, bx1, btext = all_blocks[bi]
                for n in PHOTO_NUM.findall(btext):
                    pid = f"photo-{int(n)}"
                    if pid not in current_obs.photo_ids:
                        current_obs.photo_ids.append(pid)
            continue

    flush_area()
    return areas


# ------------------------- IMAGES -------------------------


def _extract_appendix_images(
    doc: fitz.Document, storage_dir: Path, job_id: str
) -> list[ImageRef]:
    """Extract full-size appendix images in document order, numbering them
    sequentially as Photo 1, Photo 2, ...

    Rationale: the source PDF has inconsistent label positioning (above/below
    images across pages), but photos are always placed in reading order. We
    filter out the header logo by aspect ratio and size. Deduping by
    (xref, bbox) removes accidental repeated placements of the same image.
    """
    appendix_start = _find_appendix_page(doc)
    images: list[ImageRef] = []
    if appendix_start is None:
        return images

    out_dir = storage_dir / "jobs" / job_id / "inspection_photos"
    out_dir.mkdir(parents=True, exist_ok=True)

    photo_counter = 0

    for pnum in range(appendix_start, len(doc)):
        page = doc[pnum]
        infos = page.get_image_info(xrefs=True)

        # Filter: drop header logo (wide banner) and tiny icons
        candidates = []
        for i in infos:
            w = i.get("width", 0)
            h = i.get("height", 0)
            if w < 200 or h < 200:
                continue
            ar = w / h if h else 0
            if ar < 0.3 or ar > 3.0:
                continue
            candidates.append(i)

        # Dedupe by (xref, rounded bbox-top-left) within a page
        seen_keys = set()
        unique = []
        for i in candidates:
            key = (i["xref"], round(i["bbox"][0]), round(i["bbox"][1]))
            if key in seen_keys:
                continue
            seen_keys.add(key)
            unique.append(i)

        # Row-major order: (y, x)
        unique.sort(key=lambda i: (i["bbox"][1], i["bbox"][0]))

        for img in unique:
            photo_counter += 1
            img_id = f"photo-{photo_counter}"
            try:
                pix = fitz.Pixmap(doc, img["xref"])
                if pix.n - pix.alpha > 3:
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                out_path = out_dir / f"{img_id}.png"
                pix.save(out_path)
                images.append(
                    ImageRef(
                        id=img_id,
                        source="inspection",
                        page=pnum + 1,
                        label=f"Photo {photo_counter}",
                        file_path=str(out_path),
                        width=pix.width,
                        height=pix.height,
                    )
                )
                pix = None
            except Exception:
                continue

    return images


# ------------------------- SUMMARY TABLE + CHECKLISTS -------------------------


def _extract_summary_table_text(doc: fitz.Document) -> list[dict]:
    """Reconstruct the SUMMARY TABLE by walking text blocks in reading order."""
    summary_page = _find_summary_page(doc)
    if summary_page is None:
        return []
    page = doc[summary_page]
    # Use dict extraction for better structure
    text = page.get_text("text")
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    # Locate table after "SUMMARY TABLE" and "Exposed area (+ve side)"
    try:
        start = lines.index("Exposed area (+ve side)") + 1
    except ValueError:
        return []
    body = lines[start:]

    # Row pattern: <point_no>, <impacted desc (multi-line)>, <point_no.1>, <exposed desc (multi-line)>
    # Easier heuristic: detect integers as primary points, decimals as sub-points.
    rows = []
    buf = []
    point_no = None
    sub_point = None
    impacted_parts: list[str] = []
    exposed_parts: list[str] = []
    collecting = "impacted"

    def commit():
        nonlocal point_no, sub_point, impacted_parts, exposed_parts, collecting
        if point_no and (impacted_parts or exposed_parts):
            rows.append({
                "point_no": point_no,
                "impacted": " ".join(impacted_parts).strip(),
                "sub_point": sub_point,
                "exposed": " ".join(exposed_parts).strip(),
            })
        point_no = None
        sub_point = None
        impacted_parts = []
        exposed_parts = []
        collecting = "impacted"

    for line in body:
        if re.match(r"^\d+$", line):
            commit()
            point_no = line
            collecting = "impacted"
        elif re.match(r"^\d+\.\d+$", line):
            sub_point = line
            collecting = "exposed"
        else:
            if collecting == "impacted":
                impacted_parts.append(line)
            else:
                exposed_parts.append(line)
    commit()
    return rows


def _extract_checklists_text(doc: fitz.Document) -> dict[str, str]:
    """Checklist pages between page 8 and SUMMARY TABLE. Walk blocks and pair
    question-text with the short colored value (Yes/No/Moderate/N/A/All time/Not sure).
    """
    summary = _find_summary_page(doc) or len(doc)
    appendix = _find_appendix_page(doc) or len(doc)
    end = min(summary, appendix)

    VALUES = {"yes", "no", "n/a", "moderate", "all time", "not sure"}
    result: dict[str, str] = {}

    for pnum in range(1, end):
        page = doc[pnum]
        txt = page.get_text("text")
        if "Impacted Area" in txt:
            continue
        blocks = page.get_text("blocks")
        items = [(b[1], b[0], b[2], _flatten(b[4])) for b in blocks if _flatten(b[4])]
        items.sort(key=lambda i: (i[0], i[1]))

        # Identify value blocks (short, right-side, matches a known value)
        value_blocks = [
            (y0, x0, x1, text) for (y0, x0, x1, text) in items
            if text.lower() in VALUES
        ]
        # Identify question blocks (text that ends with '?' OR is sufficiently long)
        for vy, vx0, vx1, vtext in value_blocks:
            # Find closest question-like block to the left at similar y
            candidates = [
                (abs(vy - qy) + (1 if qx1 > vx0 else 0), qtext)
                for (qy, qx0, qx1, qtext) in items
                if abs(qy - vy) < 25 and qx1 <= vx0 + 5 and qtext.lower() not in VALUES
                and len(qtext) > 10
            ]
            if candidates:
                candidates.sort()
                question = candidates[0][1].rstrip(":").rstrip("?").strip()
                result[question] = vtext
    return result


def _fill_photo_gaps(areas: list[InspectionArea], total_photos: int) -> None:
    """Some sides have missing 'Photo N' labels in the source PDF (e.g., Area 2
    negative side skips labels 12-14). Infer gap photos by continuity: any photo
    number not present in any side, that falls between the last photo of the
    prior side and the first photo of the next side, is attributed to the gap's
    owning side.
    """
    # Build ordered list of (area_idx, side, photo_ids)
    sides = []
    for area in areas:
        if area.negative:
            sides.append((area.index, "negative", area.negative))
        if area.positive:
            sides.append((area.index, "positive", area.positive))

    # Collect all referenced photo numbers
    referenced: set[int] = set()
    for _, _, obs in sides:
        for pid in obs.photo_ids:
            try:
                referenced.add(int(pid.split("-")[1]))
            except (IndexError, ValueError):
                pass

    # Walk adjacent side pairs; fill gaps
    for i, (aidx, side, obs) in enumerate(sides):
        if not obs.photo_ids:
            # Try to infer by the gap between prior side's last photo and
            # the next side's first photo.
            prior_last = 0
            if i > 0:
                prior = sides[i - 1][2]
                if prior.photo_ids:
                    prior_last = int(prior.photo_ids[-1].split("-")[1])
            next_first = total_photos + 1
            for j in range(i + 1, len(sides)):
                nxt = sides[j][2]
                if nxt.photo_ids:
                    next_first = int(nxt.photo_ids[0].split("-")[1])
                    break
            gap = [n for n in range(prior_last + 1, next_first) if n not in referenced]
            for n in gap:
                obs.photo_ids.append(f"photo-{n}")
                referenced.add(n)


# ------------------------- ENTRY POINT -------------------------


def extract_inspection(pdf_path: str, storage_dir: Path, job_id: str) -> InspectionReport:
    doc = fitz.open(pdf_path)
    try:
        meta = _parse_metadata(doc)
        # Map meta to schema fields (our model has fewer keys than the raw ones)
        report_kwargs = {}
        for k in ("customer_name", "property_type", "property_age", "floors",
                  "inspection_date", "inspected_by", "address", "impacted_rooms",
                  "score", "flagged_items"):
            if k in meta:
                report_kwargs[k] = meta[k]

        areas = _parse_areas(doc)
        summary_table = _extract_summary_table_text(doc)
        checklists = _extract_checklists_text(doc)
        images = _extract_appendix_images(doc, storage_dir, job_id)
        _fill_photo_gaps(areas, total_photos=len(images))

        return InspectionReport(
            **report_kwargs,
            areas=areas,
            summary_table=summary_table,
            checklists=checklists,
            images=images,
        )
    finally:
        doc.close()
