"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  ArrowRight,
  ClipboardList,
  FileSearch,
  GitMerge,
  Loader2,
  Sparkles,
  Thermometer,
} from "lucide-react";

import { Navbar } from "@/components/Navbar";
import { Dropzone } from "@/components/Dropzone";
import { generateReport } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [inspection, setInspection] = useState<File | null>(null);
  const [thermal, setThermal] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canSubmit = Boolean(inspection && thermal && !submitting);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!inspection || !thermal) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await generateReport(inspection, thermal);
      router.push(`/jobs/${res.job_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected error");
      setSubmitting(false);
    }
  }

  return (
    <>
      <Navbar />

      <main className="max-w-6xl mx-auto px-6 py-12 md:py-20">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="text-center max-w-3xl mx-auto"
        >
          <span className="chip chip-accent mb-5">
            <Sparkles className="w-3.5 h-3.5" />
            LangGraph · FastAPI · No vision required
          </span>
          <h1 className="title-1 mb-5">
            Turn <span className="grad-text">raw site inspections</span> into
            client‑ready diagnostic reports.
          </h1>
          <p className="text-[15px] md:text-[16px] text-[color:var(--fg-muted)] max-w-2xl mx-auto leading-relaxed">
            Upload an inspection PDF and its thermal scan. We extract the observations,
            merge the findings, flag missing data, and emit a structured 7‑section DDR
            with images placed under the right area — in PDF, DOCX and JSON.
          </p>
        </motion.div>

        {/* Upload */}
        <motion.form
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.15, duration: 0.5 }}
          onSubmit={onSubmit}
          className="mt-12 card-elev p-6 md:p-8"
        >
          <div className="grid md:grid-cols-2 gap-5">
            <Dropzone
              label="Inspection Report"
              accent="red"
              file={inspection}
              onFile={setInspection}
              description="UrbanRoof-style PDF with impacted areas, photos and checklists."
              icon={<FileSearch className="w-3.5 h-3.5" />}
            />
            <Dropzone
              label="Thermal Report"
              accent="orange"
              file={thermal}
              onFile={setThermal}
              description="Bosch-style PDF with per-page thermal + RGB image pairs."
              icon={<Thermometer className="w-3.5 h-3.5" />}
            />
          </div>

          {error && (
            <div className="mt-4 text-[13px] text-[color:var(--danger)] bg-[rgba(255,92,108,0.08)] border border-[rgba(255,92,108,0.25)] rounded-md px-3 py-2">
              {error}
            </div>
          )}

          <div className="mt-6 flex items-center justify-between flex-wrap gap-3">
            <div className="text-[12.5px] text-[color:var(--fg-dim)] flex items-center gap-4">
              <div className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[color:var(--accent)] pulse" />
                Gemini 2.0 Flash
              </div>
              <div>OpenRouter fallback</div>
              <div>Generation ~30-60s</div>
            </div>
            <button type="submit" className="btn btn-primary" disabled={!canSubmit}>
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Uploading…
                </>
              ) : (
                <>
                  Generate DDR
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>
        </motion.form>

        {/* How it works */}
        <section className="mt-20">
          <div className="text-center mb-8">
            <div className="text-[11px] uppercase tracking-[0.2em] text-[color:var(--fg-dim)] mb-2">
              Pipeline
            </div>
            <h2 className="title-2">Four stages, one grounded output</h2>
          </div>
          <div className="grid md:grid-cols-4 gap-3">
            {[
              {
                Icon: FileSearch,
                title: "Extract",
                text: "PyMuPDF parses the inspection & thermal PDFs with positional precision. Images pulled from the appendix, photo numbers aligned to areas.",
              },
              {
                Icon: Thermometer,
                title: "Temperatures",
                text: "Per-page hotspot / coldspot / emissivity captured from the thermal text layer — no OCR, no vision, no hallucinations.",
              },
              {
                Icon: GitMerge,
                title: "Merge",
                text: "LLM deduplicates area observations, links thermal findings by proportional doc order, preserves 'Not Available' where sources are silent.",
              },
              {
                Icon: ClipboardList,
                title: "Synthesize",
                text: "Root cause, severity with reasoning, recommended actions — written in plain client-facing language grounded in the sources.",
              },
            ].map((s) => (
              <div key={s.title} className="card p-5">
                <div className="w-9 h-9 rounded-lg bg-[color:var(--bg-elev-2)] border border-[color:var(--border-strong)] grid place-items-center text-[color:var(--accent)] mb-3">
                  <s.Icon className="w-4.5 h-4.5" />
                </div>
                <div className="text-[13.5px] font-semibold tracking-tight mb-1">
                  {s.title}
                </div>
                <p className="text-[12.5px] text-[color:var(--fg-muted)] leading-relaxed">
                  {s.text}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Principles */}
        <section className="mt-16">
          <div className="card-elev p-6 md:p-8">
            <div className="grid md:grid-cols-3 gap-6">
              {[
                ["Grounded only", "Nothing is invented. Missing data becomes \"Not Available\", conflicts are flagged explicitly."],
                ["Images in place", "Each area gets its photos from the source PDF. Thermal pairs are kept as evidence blocks."],
                ["Generalises", "Works on similar structured inspection reports; the graph is provider-agnostic."],
              ].map(([k, v]) => (
                <div key={k}>
                  <div className="text-[14px] font-semibold mb-1">{k}</div>
                  <p className="text-[12.5px] text-[color:var(--fg-muted)] leading-relaxed">
                    {v}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <footer className="mt-20 py-6 text-center text-[11.5px] text-[color:var(--fg-dim)]">
          Built for the Applied AI Builder assignment · LangGraph + FastAPI + Next.js
        </footer>
      </main>
    </>
  );
}
