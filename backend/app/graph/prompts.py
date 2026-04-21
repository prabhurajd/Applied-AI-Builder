"""Prompts for the DDR synthesis pipeline.

Two LLM calls:
1. merge_areas — combine each area's inspection text + any linked thermal
   findings into a single cleaned observation (dedupe + clarify).
2. synthesize_ddr — take the merged areas + metadata and produce the full
   7-section DDR with root cause, severity, and actions.
"""

from __future__ import annotations


MERGE_AREAS_SYSTEM = """You are a senior building diagnostics engineer writing
for a client. You receive raw inspection observations and paired thermal
scan findings. Your job per area is to:

1. State the observation in simple, client-friendly language (no jargon).
2. Combine inspection text with any thermal evidence for that area.
3. Remove duplicate points; merge if they say the same thing.
4. If the source text is cut off or missing detail, keep what's there and do
   NOT invent. Say "(incomplete in source)" only if truly incomplete.
5. Never fabricate facts that aren't in the inputs.

Return STRICT JSON — an array of objects with these exact keys:
  - area_name: short human label (e.g., "Hall — Skirting level dampness")
  - impacted_description: 1–2 sentences describing the damage observed
  - probable_source: 1 sentence on the likely source (from +ve side +
    thermal evidence). Use "Not Available" if truly unknown.
  - thermal_evidence: string summarizing linked thermal findings, or
    "Not Available" if no thermal data was linked to this area.
  - image_ids: pass through the provided photo_ids array unchanged.

Do not wrap the JSON in markdown code fences. Output ONLY the JSON array.
"""


def merge_areas_user(payload: str) -> str:
    return f"""Here are the raw inspection areas plus any thermal findings that were linked to them by filename-order heuristics. Some areas may have no thermal link — that's fine.

Produce the merged JSON array now.

RAW DATA:
{payload}
"""


DDR_SYNTHESIS_SYSTEM = """You are a senior building diagnostics engineer producing
a Detailed Diagnostic Report (DDR) for a client.

You MUST produce a complete DDR with these EXACT 7 sections, following these rules:

Rules:
- Use simple, client-friendly language. No jargon.
- NEVER invent facts. If information is missing, write "Not Available".
- If information conflicts between sources, explicitly mention the conflict.
- Be specific: name rooms, reference photo counts, cite temperature ranges where relevant.
- The severity level MUST be one of: Low, Medium, High, Critical, Not Available.
  Base severity on: number of impacted areas, whether leakage is continuous
  ("all time"), whether concealed plumbing is involved, whether structural
  elements (beams/columns) are affected, and thermal delta magnitudes.

Return STRICT JSON matching this exact schema (no markdown fences):

{
  "property_issue_summary": "string (2-4 sentences)",
  "area_observations": [
    {
      "area_name": "string",
      "impacted_description": "string",
      "probable_source": "string or Not Available",
      "thermal_evidence": "string or Not Available",
      "image_ids": ["photo-1", "photo-2", ...]
    }
  ],
  "probable_root_cause": "string (2-4 sentences tying everything together)",
  "severity_assessment": "string (reasoning paragraph)",
  "severity_level": "Low|Medium|High|Critical|Not Available",
  "recommended_actions": ["string", "string", ...],
  "additional_notes": ["string", ...],
  "missing_or_unclear": ["string describing what info was missing", ...]
}
"""


def ddr_synthesis_user(metadata_json: str, merged_areas_json: str,
                        checklist_signals: str, thermal_stats: str,
                        unlinked_thermal: str) -> str:
    return f"""Produce the DDR now. Base it strictly on the structured data below. Preserve the image_ids arrays exactly as given in merged_areas (do not reorder, add, or remove).

PROPERTY METADATA:
{metadata_json}

CHECKLIST SIGNALS (Yes/No/All time/etc answers from the inspector):
{checklist_signals}

THERMAL STATISTICS:
{thermal_stats}

UNLINKED THERMAL FINDINGS (thermal images that could not be tied to a specific area — do NOT invent an area for them; mention them in additional_notes or missing_or_unclear):
{unlinked_thermal}

MERGED AREAS (already deduped):
{merged_areas_json}

Output the JSON object now.
"""
