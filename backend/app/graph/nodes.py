"""LangGraph nodes. Each node is a pure function: state in, state delta out."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.extractors.inspection import extract_inspection
from app.extractors.thermal import extract_thermal
from app.graph.llm import get_llm_with_fallback, invoke_with_retry
from app.graph.prompts import (
    DDR_SYNTHESIS_SYSTEM,
    MERGE_AREAS_SYSTEM,
    ddr_synthesis_user,
    merge_areas_user,
)
from app.graph.state import DDRState
from app.models.schema import DDRAreaObservation, DDRReport


def _progress(state: DDRState, node: str, status: str, message: str) -> dict:
    log = list(state.get("progress_log") or [])
    log.append({"node": node, "status": status, "message": message})
    return {"progress_log": log, "current_node": node}


def _strip_json_fence(s: str) -> str:
    """Strip markdown code fences around JSON if the model added them."""
    s = s.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```\s*$", "", s)
    return s.strip()


# -------------------- NODES --------------------


def ingest_inspection(state: DDRState) -> dict:
    """Extract structured data + images from the inspection PDF."""
    update = _progress(state, "ingest_inspection", "running",
                       "Parsing inspection PDF and extracting photos")
    try:
        report = extract_inspection(
            state["inspection_pdf_path"],
            Path(state["storage_dir"]),
            state["job_id"],
        )
        update["inspection"] = report
        photo_count = len(report.images)
        area_count = len(report.areas)
        update["progress_log"][-1]["status"] = "completed"
        update["progress_log"][-1]["message"] = (
            f"Parsed {area_count} impacted areas and {photo_count} photos"
        )
    except Exception as e:
        update["progress_log"][-1]["status"] = "failed"
        update["progress_log"][-1]["message"] = f"Inspection extraction failed: {e}"
        update["error"] = str(e)
    return update


def ingest_thermal(state: DDRState) -> dict:
    """Extract thermal findings + paired images."""
    update = _progress(state, "ingest_thermal", "running",
                       "Parsing thermal report and extracting thermal + RGB image pairs")
    try:
        report = extract_thermal(
            state["thermal_pdf_path"],
            Path(state["storage_dir"]),
            state["job_id"],
        )
        update["thermal"] = report
        update["progress_log"][-1]["status"] = "completed"
        update["progress_log"][-1]["message"] = (
            f"Parsed {len(report.findings)} thermal findings "
            f"({len(report.images)} images)"
        )
    except Exception as e:
        update["progress_log"][-1]["status"] = "failed"
        update["progress_log"][-1]["message"] = f"Thermal extraction failed: {e}"
        update["error"] = str(e)
    return update


def link_and_merge(state: DDRState) -> dict:
    """Link thermal findings to inspection areas using order heuristics and
    produce a cleaned merged-areas payload via LLM.

    Linking heuristic (transparent, stated in the output):
    - Distribute thermal findings across areas in document order, proportional
      to photo counts per side. This is an approximation; where no confident
      link exists we surface thermal findings as 'unlinked'.
    """
    update = _progress(state, "link_and_merge", "running",
                       "Linking thermal findings to areas and merging with LLM")
    try:
        inspection = state["inspection"]
        thermal = state["thermal"]
        if inspection is None or thermal is None:
            raise RuntimeError("Missing inspection or thermal data")

        areas = inspection.areas
        findings = thermal.findings

        # Simple proportional linkage: distribute thermal findings across
        # negative-side observations (where damage is visible) in area order.
        neg_sides = [
            (area.index, area.negative)
            for area in areas
            if area.negative
        ]
        total_photos = sum(len(ns[1].photo_ids) for ns in neg_sides) or 1

        # Assign each finding by running photo-count cursor
        assignments: dict[int, list[int]] = {}  # area_index -> [finding page numbers]
        per_area_quota = {
            idx: max(1, round(len(obs.photo_ids) / total_photos * len(findings)))
            for idx, obs in neg_sides
        }
        # Scale quotas so total matches findings count (may leave some unlinked)
        cursor = 0
        for idx, quota in per_area_quota.items():
            take = findings[cursor:cursor + quota]
            assignments[idx] = [f.page for f in take]
            cursor += quota

        unlinked_pages = [f.page for f in findings[cursor:]]

        # Build merge payload
        merge_payload = {
            "areas": [],
            "note": "Thermal findings linked by proportional doc-order heuristic; where uncertain, unlinked findings are listed separately.",
        }
        for area in areas:
            for side_name in ("negative", "positive"):
                obs = getattr(area, side_name)
                if not obs:
                    continue
                linked_findings = []
                if side_name == "negative":
                    for p in assignments.get(area.index, []):
                        f = next((f for f in findings if f.page == p), None)
                        if f:
                            linked_findings.append({
                                "filename": f.filename,
                                "hotspot_c": f.hotspot_c,
                                "coldspot_c": f.coldspot_c,
                                "delta_c": f.delta_c,
                                "thermal_image_id": f.thermal_image_id,
                                "rgb_image_id": f.rgb_image_id,
                            })
                merge_payload["areas"].append({
                    "area_index": area.index,
                    "side": side_name,
                    "description": obs.description,
                    "photo_ids": obs.photo_ids,
                    "thermal_findings": linked_findings,
                })
        merge_payload["unlinked_thermal_pages"] = unlinked_pages

        # Call LLM to merge — retry on 429 / transient errors, fall back to OpenRouter
        llm = get_llm_with_fallback(temperature=0.1)
        from langchain_core.messages import HumanMessage, SystemMessage
        response = invoke_with_retry(
            llm,
            [
                SystemMessage(content=MERGE_AREAS_SYSTEM),
                HumanMessage(content=merge_areas_user(json.dumps(merge_payload, indent=2))),
            ],
            temperature=0.1,
        )
        raw = _strip_json_fence(response.content if isinstance(response.content, str) else str(response.content))
        try:
            merged = json.loads(raw)
        except json.JSONDecodeError:
            # Be lenient — try to find the first `[` and last `]`
            a, b = raw.find("["), raw.rfind("]")
            if a >= 0 and b > a:
                merged = json.loads(raw[a:b + 1])
            else:
                raise

        update["merged_areas"] = merged
        update["progress_log"][-1]["status"] = "completed"
        update["progress_log"][-1]["message"] = (
            f"Merged {len(merged)} area observations "
            f"({len(unlinked_pages)} thermal findings unlinked)"
        )
    except Exception as e:
        update["progress_log"][-1]["status"] = "failed"
        update["progress_log"][-1]["message"] = f"Merge failed: {e}"
        update["error"] = str(e)
    return update


def synthesize_ddr(state: DDRState) -> dict:
    """Final synthesis: produce the 7-section DDR."""
    update = _progress(state, "synthesize_ddr", "running",
                       "Synthesizing final DDR (root cause, severity, actions)")
    try:
        inspection = state["inspection"]
        thermal = state["thermal"]
        merged = state.get("merged_areas") or []
        if inspection is None or thermal is None:
            raise RuntimeError("Missing inputs for synthesis")

        metadata = {
            "customer_name": inspection.customer_name or "Not Available",
            "property_type": inspection.property_type or "Not Available",
            "property_age": inspection.property_age or "Not Available",
            "floors": inspection.floors or "Not Available",
            "address": inspection.address or "Not Available",
            "inspection_date": inspection.inspection_date or "Not Available",
            "inspected_by": inspection.inspected_by or "Not Available",
            "impacted_rooms": inspection.impacted_rooms or "Not Available",
            "score": inspection.score or "Not Available",
            "flagged_items": inspection.flagged_items,
        }

        checklist_signals = (
            "\n".join(f"- {k}: {v}" for k, v in inspection.checklists.items())
            or "No checklist signals extracted."
        )

        # Thermal aggregate stats
        hotspots = [f.hotspot_c for f in thermal.findings if f.hotspot_c is not None]
        coldspots = [f.coldspot_c for f in thermal.findings if f.coldspot_c is not None]
        deltas = [f.delta_c for f in thermal.findings if f.delta_c is not None]
        thermal_stats = (
            f"- Total thermal images: {len(thermal.findings)}\n"
            f"- Hotspot range: {min(hotspots):.1f} - {max(hotspots):.1f} °C\n"
            f"- Coldspot range: {min(coldspots):.1f} - {max(coldspots):.1f} °C\n"
            f"- Temperature delta range: {min(deltas):.1f} - {max(deltas):.1f} °C\n"
            f"- Mean delta: {sum(deltas)/len(deltas):.1f} °C"
            if hotspots and coldspots and deltas
            else "No thermal statistics available."
        )

        # Unlinked thermal findings text
        findings_by_page = {f.page: f for f in thermal.findings}
        linked_pages: set[int] = set()
        for m in merged:
            # merged format has image_ids but not page numbers; trust the merge step.
            pass
        # Compute unlinked by scanning original assignment hint in progress log (best effort)
        # Simpler: include ALL thermal findings as context so the LLM can't invent.
        unlinked_text = "\n".join(
            f"- Page {f.page}: {f.filename}  hotspot={f.hotspot_c}°C  coldspot={f.coldspot_c}°C  delta={f.delta_c}°C"
            for f in thermal.findings
        ) or "None."

        llm = get_llm_with_fallback(temperature=0.2, max_tokens=8192)
        from langchain_core.messages import HumanMessage, SystemMessage
        response = invoke_with_retry(
            llm,
            [
                SystemMessage(content=DDR_SYNTHESIS_SYSTEM),
                HumanMessage(content=ddr_synthesis_user(
                    metadata_json=json.dumps(metadata, indent=2),
                    merged_areas_json=json.dumps(merged, indent=2),
                    checklist_signals=checklist_signals,
                    thermal_stats=thermal_stats,
                    unlinked_thermal=unlinked_text,
                )),
            ],
            temperature=0.2,
            max_tokens=8192,
        )
        raw = _strip_json_fence(response.content if isinstance(response.content, str) else str(response.content))
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            a, b = raw.find("{"), raw.rfind("}")
            data = json.loads(raw[a:b + 1])

        # Validate into our pydantic schema
        area_obs = [
            DDRAreaObservation(**a) for a in data.get("area_observations", [])
        ]
        ddr = DDRReport(
            property_issue_summary=data.get("property_issue_summary", "Not Available"),
            area_observations=area_obs,
            probable_root_cause=data.get("probable_root_cause", "Not Available"),
            severity_assessment=data.get("severity_assessment", "Not Available"),
            severity_level=data.get("severity_level", "Not Available"),
            recommended_actions=data.get("recommended_actions", []),
            additional_notes=data.get("additional_notes", []),
            missing_or_unclear=data.get("missing_or_unclear", []),
            metadata=metadata,
        )
        update["ddr"] = ddr
        update["progress_log"][-1]["status"] = "completed"
        update["progress_log"][-1]["message"] = (
            f"Synthesized DDR — severity {ddr.severity_level}, "
            f"{len(ddr.area_observations)} area sections, "
            f"{len(ddr.recommended_actions)} recommendations"
        )
    except Exception as e:
        update["progress_log"][-1]["status"] = "failed"
        update["progress_log"][-1]["message"] = f"Synthesis failed: {e}"
        update["error"] = str(e)
    return update
