"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Loader2,
  AlertTriangle,
  Sparkles,
} from "lucide-react";
import { motion } from "framer-motion";

import { Navbar } from "@/components/Navbar";
import { PipelineVisualizer } from "@/components/PipelineVisualizer";
import { ReportViewer } from "@/components/ReportViewer";
import { getJob, streamJob } from "@/lib/api";
import type { JobPublic } from "@/lib/types";

export default function JobPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [job, setJob] = useState<JobPublic | null>(null);
  const [streamError, setStreamError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getJob(id).then((j) => !cancelled && setJob(j)).catch((e) => {
      setStreamError(e instanceof Error ? e.message : "Failed to load job");
    });
    const close = streamJob(
      id,
      (j) => !cancelled && setJob(j),
      () => {},
      () => setStreamError("Connection to server lost. Refresh to retry."),
    );
    return () => {
      cancelled = true;
      close();
    };
  }, [id]);

  if (!job) {
    return (
      <>
        <Navbar />
        <main className="max-w-6xl mx-auto px-6 py-16">
          <div className="flex items-center gap-3 text-[color:var(--fg-muted)]">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading job {id}…
          </div>
          {streamError && (
            <div className="mt-4 text-[13px] text-[color:var(--danger)]">{streamError}</div>
          )}
        </main>
      </>
    );
  }

  const isActive = job.status === "queued" || job.status === "running";
  const isFail = job.status === "failed";

  return (
    <>
      <Navbar />
      <main className="max-w-6xl mx-auto px-6 py-10">
        <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-[13px] text-[color:var(--fg-muted)] hover:text-[color:var(--fg)]"
          >
            <ArrowLeft className="w-4 h-4" />
            New report
          </Link>
          <div className="flex items-center gap-2">
            <span className="text-[11.5px] text-[color:var(--fg-dim)] font-mono">
              {job.job_id}
            </span>
            {job.status === "completed" && (
              <span className="chip chip-success">
                <Sparkles className="w-3.5 h-3.5" />
                Completed
              </span>
            )}
            {isActive && (
              <span className="chip chip-accent">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {job.status === "running" ? "Running" : "Queued"}
              </span>
            )}
            {isFail && (
              <span className="chip chip-danger">
                <AlertTriangle className="w-3.5 h-3.5" />
                Failed
              </span>
            )}
          </div>
        </div>

        <div className="grid lg:grid-cols-[360px_1fr] gap-6 items-start">
          <aside className="lg:sticky lg:top-20 self-start space-y-4">
            <PipelineVisualizer
              progressLog={job.progress_log}
              error={job.error}
              currentNode={job.current_node}
            />
            {isFail && job.error && (
              <div className="card-elev p-4 border border-[rgba(255,92,108,0.25)]">
                <div className="text-[12px] uppercase tracking-wider text-[color:var(--danger)] font-semibold mb-1">
                  Error
                </div>
                <pre className="text-[12px] whitespace-pre-wrap font-mono leading-relaxed text-[color:var(--fg-muted)]">
                  {job.error}
                </pre>
              </div>
            )}
          </aside>

          <div>
            {job.status === "completed" && job.ddr ? (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4 }}
              >
                <ReportViewer job={job} />
              </motion.div>
            ) : isFail ? (
              <div className="card-elev p-8 text-center">
                <AlertTriangle className="w-10 h-10 text-[color:var(--danger)] mx-auto mb-3" />
                <h2 className="title-2 mb-2">Something broke mid-pipeline</h2>
                <p className="text-[13px] text-[color:var(--fg-muted)] max-w-md mx-auto">
                  Check the error panel on the left and retry with the same or corrected PDFs.
                </p>
                <Link href="/" className="btn btn-primary mt-5 inline-flex">
                  Start over
                </Link>
              </div>
            ) : (
              <div className="card-elev p-8">
                <div className="flex items-center gap-3 mb-6">
                  <div
                    className="w-10 h-10 rounded-xl grid place-items-center"
                    style={{ background: "var(--grad-1)" }}
                  >
                    <Loader2 className="w-5 h-5 text-white animate-spin" />
                  </div>
                  <div>
                    <h2 className="text-[17px] font-semibold tracking-tight">
                      Generating your DDR…
                    </h2>
                    <p className="text-[12.5px] text-[color:var(--fg-dim)]">
                      This typically takes 30–60 seconds.
                    </p>
                  </div>
                </div>
                <div className="space-y-3">
                  {[0, 1, 2, 3, 4].map((i) => (
                    <div key={i} className="skeleton h-14" />
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
    </>
  );
}
