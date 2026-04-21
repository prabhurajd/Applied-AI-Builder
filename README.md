# DDR Report Generator

Convert raw site inspection + thermal scan PDFs into a structured, client-ready **Detailed Diagnostic Report (DDR)**.

Built for the **Applied AI Builder** assessment (AI Generalist track).

![Tech](https://img.shields.io/badge/Stack-LangGraph%20%7C%20FastAPI%20%7C%20Next.js%2015-ff4a6b)

---

## What it does

Given two PDFs:
1. An **Inspection Report** (UrbanRoof-style: impacted areas, photos, checklists)
2. A **Thermal Scan Report** (Bosch GTC 400 C-style: per-page thermal + RGB pairs with temperatures)

The system produces a polished **DDR** in PDF, DOCX and JSON containing the 7 mandated sections:

1. Property Issue Summary
2. Area-wise Observations (with photos grouped per area)
3. Probable Root Cause
4. Severity Assessment (with reasoning)
5. Recommended Actions
6. Additional Notes
7. Missing or Unclear Information

## Design principles

| Principle | How it's enforced |
|-----------|-------------------|
| **Grounded only** | Nothing invented. "Not Available" where sources are silent; conflicts flagged explicitly. |
| **No vision needed** | PDF text layer + positional parsing beats OCR/vision for this data. Cheaper, faster, impossible to hallucinate image content. |
| **Images in place** | Each area renders with its photos (from the PDF's Appendix), not random. Thermal evidence tagged separately per area with source filename. |
| **Reliable merging** | LangGraph orchestrates extract → link → merge → synthesize with per-node progress streaming. |
| **Generalises** | Works on any inspection/thermal PDF that follows a similar structure. |

## Why LangGraph (not plain LangChain)

The flow has clear stateful stages with conditional routing (if extraction fails, skip synthesis; different merge payloads for each area; retries on 429). LangGraph is built for exactly this; plain chains become awkward.

```
START ─► ingest_inspection ─► ingest_thermal ─► link_and_merge ─► synthesize_ddr ─► END
                   │                 │                  │                   │
                   └───── on error ──┴──────────────────┴───────────────────┴──► END
```

## Repository layout

```
.
├── backend/                       FastAPI + LangGraph pipeline
│   ├── app/
│   │   ├── main.py                FastAPI entrypoint
│   │   ├── config.py              env-backed settings
│   │   ├── api/
│   │   │   ├── routes.py          /generate, /jobs/{id}, SSE stream, downloads
│   │   │   └── jobs.py            in-memory job registry + background runner
│   │   ├── extractors/
│   │   │   ├── inspection.py      PyMuPDF parser for inspection PDF (no vision)
│   │   │   └── thermal.py         PyMuPDF parser for thermal PDF (no vision)
│   │   ├── graph/
│   │   │   ├── state.py           LangGraph TypedDict state
│   │   │   ├── llm.py             Gemini / OpenRouter factory + retry with backoff
│   │   │   ├── prompts.py         Two prompts: merge + synthesize
│   │   │   ├── nodes.py           4 node functions
│   │   │   └── pipeline.py        Graph wiring
│   │   ├── renderers/
│   │   │   ├── templates.py       Jinja2 HTML template
│   │   │   ├── pdf_renderer.py    WeasyPrint HTML→PDF
│   │   │   └── docx_renderer.py   python-docx DOCX
│   │   └── models/schema.py       Pydantic schemas for everything
│   ├── storage/                   generated per-job files (gitignored)
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/                      Next.js 15 UI (App Router, TS, Tailwind 4)
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx           Landing with dropzones
│   │   │   ├── jobs/[id]/page.tsx Live pipeline + report viewer
│   │   │   ├── layout.tsx, globals.css
│   │   ├── components/            Dropzone, PipelineVisualizer, ReportViewer, SeverityBadge, Navbar
│   │   └── lib/                   API client, types, utils
│   └── package.json
│
└── Input docs/                    Sample PDFs used during development
    ├── Sample Report.pdf
    └── Thermal Images.pdf
```

## Running locally

### Prerequisites
- Python 3.12
- Node.js 20+
- A [Gemini API key](https://aistudio.google.com/apikey) (free tier works fine)
- Optional: an [OpenRouter key](https://openrouter.ai/keys) for fallback

### Backend

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env
# Paste your GOOGLE_API_KEY; keep GEMINI_MODEL=gemini-2.5-flash-lite
```

Start it:
```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check: `curl http://127.0.0.1:8000/api/health` → `{"ok":true}`.

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local   # NEXT_PUBLIC_API_BASE=http://localhost:8000
npm run dev
```

Visit **http://localhost:3000** and drop in both PDFs.

## Pipeline details

### 1. Inspection extraction
- Parses each Impacted Area via text-block position (no regex-on-whole-text)
- Handles right-column description text and fragments appearing above the label
- Gap-fills missing `Photo N` labels by number continuity (Area 2 in the sample is missing labels 12–14 in the source)
- Sequentially numbers 64 appendix images in document reading order, one per photo slot

### 2. Thermal extraction
- Per page: filename, hotspot, coldspot, emissivity, reflected temp, date — all from the PDF text layer
- Two large images per page (thermal + RGB) identified by size + y-position, filtered to strip header logos

### 3. Link & merge
- Proportional doc-order heuristic: each area's share of thermal findings ≈ its share of photos
- Findings that don't confidently link are surfaced in `additional_notes` / `missing_or_unclear` — never silently attributed
- LLM call #1 merges each side into a clean client-facing description with `Not Available` preserved

### 4. Synthesis
- LLM call #2 consumes merged areas + full checklist signals + thermal statistics to produce the final 7-section DDR
- Strict JSON output validated against pydantic schemas

### Reliability
- `invoke_with_retry` in `app/graph/llm.py` honours server-suggested retry delays, exponential backoff, and falls over to the other provider (Gemini ↔ OpenRouter) if the primary exhausts its quota

## API reference

```
POST   /api/generate                   upload 2 PDFs, returns job_id
GET    /api/jobs/{id}                  current job state (poll-friendly)
GET    /api/jobs/{id}/stream           SSE: live node-by-node updates
GET    /api/jobs/{id}/report/{pdf|docx|json}  download final report
GET    /api/jobs/{id}/images/{image_id}       serve extracted image
```

## Deployment

### Backend → Railway or Render

```bash
# Procfile (or Railway "Start Command"):
web: uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Environment variables on the platform:
- `GOOGLE_API_KEY`
- `OPENROUTER_API_KEY` (optional)
- `GEMINI_MODEL=gemini-2.5-flash-lite`
- `CORS_ORIGINS=https://<your-vercel-url>`
- `STORAGE_DIR=/tmp/ddr-storage`

System packages needed for WeasyPrint on Railway/Render:
```
apt-get install -y libpango-1.0-0 libpangoft2-1.0-0 libjpeg-dev libopenjp2-7
```
(add via `nixpacks.toml` or a `Dockerfile`)

### Frontend → Vercel

1. Push `frontend/` to GitHub
2. Import into Vercel
3. Set env `NEXT_PUBLIC_API_BASE=https://<your-backend>.up.railway.app`
4. Deploy

## Task mapping

| Task requirement | Where it's met |
|------------------|----------------|
| Extract textual observations | `extractors/inspection.py` |
| Extract images from sources | Both extractors save PNGs to `storage/jobs/{id}/` |
| Combine information logically | `nodes.link_and_merge` + LLM merge prompt |
| Avoid duplicate points | Same node (dedup rule in `MERGE_AREAS_SYSTEM`) |
| Handle missing/conflicting | `Not Available` returned; conflicts flagged in DDR section 7 |
| Client‑friendly language | Both prompts enforce "no jargon" |
| 7 output sections | `DDRReport` schema + `DDR_SYNTHESIS_SYSTEM` prompt |
| Images under appropriate observation | Rendered inline in PDF/DOCX via `image_ids` preserved through pipeline |
| "Image Not Available" | Template fallback in `templates.py` |
| Generalises to similar reports | No hardcoded area names; only structural regex patterns |

## Known limitations

1. **Thermal-to-area linking is heuristic**. The source thermal PDF has no textual links to rooms, so we distribute findings by proportional doc order. In a production deployment, a human-in-the-loop review step or a vision-based photo similarity match would be a clean upgrade.
2. **PDF structure assumptions.** Works on UrbanRoof-style inspection + Bosch-style thermal. Other formats may need template tweaks — the extractors would be the module to adjust.
3. **In-memory job registry.** Jobs are lost on backend restart. For production, swap `JobRegistry` to use SQLite/Postgres.

## How I'd improve it

- **Multi-document batch input** — let the user upload a folder of N inspection PDFs at once
- **Editable DDR preview** — the frontend already shows each section, add inline editing before PDF download
- **Vision as an optional "strict-match" mode** — if user opts in, use vision to match thermal photos to inspection photos for higher-confidence linking
- **Observability** — LangSmith tracing on every pipeline run
- **Persisted jobs** with a 24h TTL for recent-report history
