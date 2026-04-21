"use client";

import { useState } from "react";
import Image from "next/image";
import {
  Download,
  FileText,
  FileCode,
  Camera,
  ChevronDown,
  Thermometer,
  CircleAlert,
  AlertTriangle,
  ClipboardCheck,
  StickyNote,
  HelpCircle,
  Home,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import { imageUrl, reportUrl } from "@/lib/api";
import { SeverityBadge } from "./SeverityBadge";
import type { JobPublic } from "@/lib/types";

function SectionHeader({
  number,
  title,
  icon: Icon,
}: {
  number: number;
  title: string;
  icon: React.ComponentType<{ className?: string }>;
}) {
  return (
    <div className="flex items-center gap-3 mb-4">
      <div className="w-9 h-9 rounded-lg grid place-items-center bg-[color:var(--bg-elev-2)] border border-[color:var(--border-strong)] text-[color:var(--accent)]">
        <Icon className="w-4.5 h-4.5" />
      </div>
      <div>
        <div className="text-[10.5px] uppercase tracking-[0.2em] text-[color:var(--fg-dim)]">
          Section {number}
        </div>
        <h2 className="text-[17px] font-semibold tracking-tight">{title}</h2>
      </div>
    </div>
  );
}

function AreaCard({
  idx,
  area,
  jobId,
  images,
}: {
  idx: number;
  area: JobPublic["ddr"] extends null ? never : NonNullable<JobPublic["ddr"]>["area_observations"][number];
  jobId: string;
  images: Record<string, JobPublic["images_map"][string]>;
}) {
  const [open, setOpen] = useState(true);
  const visibleImages = area.image_ids
    .map((id) => images[id])
    .filter(Boolean);

  return (
    <div className="card p-5 border border-[color:var(--border-strong)]">
      <button
        className="flex items-start justify-between w-full text-left"
        onClick={() => setOpen(!open)}
      >
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono text-[color:var(--fg-dim)]">
              {String(idx + 1).padStart(2, "0")}
            </span>
            <div className="text-[15px] font-semibold tracking-tight">
              {area.area_name}
            </div>
          </div>
          <p className="text-[13.5px] text-[color:var(--fg-muted)] mt-1 leading-relaxed">
            {area.impacted_description}
          </p>
        </div>
        <ChevronDown
          className={cn(
            "w-5 h-5 text-[color:var(--fg-dim)] transition-transform shrink-0 mt-1",
            open && "rotate-180",
          )}
        />
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="mt-4 space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="card bg-[color:var(--bg-elev-2)] p-3">
                  <div className="text-[11px] uppercase tracking-wider text-[color:var(--fg-dim)] mb-1">
                    Probable Source
                  </div>
                  <div className="text-[13.5px]">
                    {area.probable_source && area.probable_source !== "Not Available" ? (
                      area.probable_source
                    ) : (
                      <span className="text-[color:var(--fg-dim)] italic">Not Available</span>
                    )}
                  </div>
                </div>
                <div className="card bg-[color:var(--bg-elev-2)] p-3">
                  <div className="text-[11px] uppercase tracking-wider text-[color:var(--fg-dim)] mb-1 flex items-center gap-1.5">
                    <Thermometer className="w-3 h-3" />
                    Thermal Evidence
                  </div>
                  <div className="text-[13.5px]">
                    {area.thermal_evidence && area.thermal_evidence !== "Not Available" ? (
                      area.thermal_evidence
                    ) : (
                      <span className="text-[color:var(--fg-dim)] italic">Not Available</span>
                    )}
                  </div>
                </div>
              </div>

              {visibleImages.length > 0 ? (
                <div>
                  <div className="flex items-center gap-2 text-[11.5px] text-[color:var(--fg-dim)] mb-2">
                    <Camera className="w-3.5 h-3.5" />
                    {visibleImages.length} photo{visibleImages.length === 1 ? "" : "s"}
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
                    {visibleImages.slice(0, 8).map((img) => (
                      <a
                        key={img.id}
                        href={imageUrl(jobId, img.id)}
                        target="_blank"
                        rel="noreferrer"
                        className="group relative aspect-[4/3] overflow-hidden rounded-md border border-[color:var(--border-strong)] bg-[color:var(--bg-elev-2)]"
                      >
                        <Image
                          src={imageUrl(jobId, img.id)}
                          alt={img.label || img.id}
                          fill
                          sizes="(max-width:768px) 50vw, 200px"
                          className="object-cover transition-transform group-hover:scale-105"
                          unoptimized
                        />
                        <div className="absolute bottom-0 inset-x-0 px-2 py-1 text-[10.5px] text-white bg-black/55 backdrop-blur-sm opacity-0 group-hover:opacity-100 transition-opacity">
                          {img.label || img.id}
                        </div>
                      </a>
                    ))}
                    {visibleImages.length > 8 && (
                      <div className="aspect-[4/3] rounded-md border border-dashed border-[color:var(--border-strong)] grid place-items-center text-[color:var(--fg-dim)] text-[12.5px]">
                        + {visibleImages.length - 8} more
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="text-[12.5px] text-[color:var(--fg-dim)] italic flex items-center gap-1.5">
                  <Camera className="w-3.5 h-3.5" />
                  Image Not Available
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function ReportViewer({ job }: { job: JobPublic }) {
  const ddr = job.ddr;
  if (!ddr) return null;

  const meta = job.metadata;

  return (
    <div className="space-y-6">
      {/* Header band */}
      <div className="card-elev p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="text-[11px] uppercase tracking-[0.2em] text-[color:var(--fg-dim)] mb-2">
              Detailed Diagnostic Report
            </div>
            <h1 className="title-2">Property Assessment Summary</h1>
            <div className="mt-3 flex flex-wrap gap-2">
              <SeverityBadge level={ddr.severity_level} size="lg" />
              <span className="chip">
                <Home className="w-3.5 h-3.5" />
                {meta.property_type || "Not Available"}
              </span>
              <span className="chip">
                {meta.inspection_date || "Not Available"}
              </span>
              {typeof meta.flagged_items === "number" && (
                <span className="chip chip-warning">
                  {meta.flagged_items} flagged
                </span>
              )}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <a
              href={reportUrl(job.job_id, "pdf")}
              className="btn btn-primary"
              download
            >
              <Download className="w-4 h-4" />
              PDF
            </a>
            <a
              href={reportUrl(job.job_id, "docx")}
              className="btn btn-ghost"
              download
            >
              <FileText className="w-4 h-4" />
              DOCX
            </a>
            <a
              href={reportUrl(job.job_id, "json")}
              className="btn btn-ghost"
              download
            >
              <FileCode className="w-4 h-4" />
              JSON
            </a>
          </div>
        </div>

        <hr className="divider" />

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            ["Property", meta.property_type],
            ["Floors", meta.floors],
            ["Inspected By", meta.inspected_by],
            ["Impacted Rooms", meta.impacted_rooms],
          ].map(([k, v]) => (
            <div key={k as string}>
              <div className="text-[10.5px] uppercase tracking-wider text-[color:var(--fg-dim)] mb-1">
                {k}
              </div>
              <div className="text-[13px] font-medium">
                {v || <span className="text-[color:var(--fg-dim)] italic">Not Available</span>}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 1. Summary */}
      <section className="card-elev p-6">
        <SectionHeader number={1} title="Property Issue Summary" icon={ClipboardCheck} />
        <p className="text-[14px] leading-relaxed text-[color:var(--fg)]">
          {ddr.property_issue_summary}
        </p>
      </section>

      {/* 2. Area-wise Observations */}
      <section className="card-elev p-6">
        <SectionHeader number={2} title="Area-wise Observations" icon={Camera} />
        <div className="space-y-3">
          {ddr.area_observations.map((area, i) => (
            <AreaCard key={i} idx={i} area={area} jobId={job.job_id} images={job.images_map} />
          ))}
        </div>
      </section>

      {/* 3. Root Cause */}
      <section className="card-elev p-6">
        <SectionHeader number={3} title="Probable Root Cause" icon={CircleAlert} />
        <p className="text-[14px] leading-relaxed">{ddr.probable_root_cause}</p>
      </section>

      {/* 4. Severity */}
      <section className="card-elev p-6">
        <SectionHeader number={4} title="Severity Assessment" icon={AlertTriangle} />
        <div className="mb-3">
          <SeverityBadge level={ddr.severity_level} size="lg" />
        </div>
        <p className="text-[14px] leading-relaxed">{ddr.severity_assessment}</p>
      </section>

      {/* 5. Recommendations */}
      <section className="card-elev p-6">
        <SectionHeader number={5} title="Recommended Actions" icon={ClipboardCheck} />
        {ddr.recommended_actions.length ? (
          <ol className="space-y-2">
            {ddr.recommended_actions.map((a, i) => (
              <li key={i} className="flex gap-3 text-[14px]">
                <span className="text-[color:var(--accent)] font-mono text-[12px] mt-0.5 min-w-[28px]">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span className="flex-1">{a}</span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-[color:var(--fg-dim)] italic">Not Available</p>
        )}
      </section>

      {/* 6. Additional Notes */}
      <section className="card-elev p-6">
        <SectionHeader number={6} title="Additional Notes" icon={StickyNote} />
        {ddr.additional_notes.length ? (
          <ul className="space-y-2">
            {ddr.additional_notes.map((n, i) => (
              <li key={i} className="flex gap-2 text-[14px]">
                <span className="text-[color:var(--fg-dim)]">•</span>
                <span className="flex-1">{n}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-[color:var(--fg-dim)] italic">None.</p>
        )}
      </section>

      {/* 7. Missing / Unclear */}
      <section className="card-elev p-6">
        <SectionHeader number={7} title="Missing or Unclear Information" icon={HelpCircle} />
        {ddr.missing_or_unclear.length ? (
          <div className="rounded-lg border border-[rgba(255,92,108,0.25)] bg-[rgba(255,92,108,0.05)] p-4">
            <ul className="space-y-2">
              {ddr.missing_or_unclear.map((m, i) => (
                <li key={i} className="flex gap-2 text-[13.5px]">
                  <span className="text-[color:var(--danger)]">!</span>
                  <span className="flex-1">{m}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-[color:var(--fg-dim)] italic">No gaps identified.</p>
        )}
      </section>

      <p className="text-[11.5px] text-center text-[color:var(--fg-dim)] italic pt-2">
        Generated automatically from provided inspection and thermal documents. Nothing has been inferred beyond what those sources stated explicitly.
      </p>
    </div>
  );
}
