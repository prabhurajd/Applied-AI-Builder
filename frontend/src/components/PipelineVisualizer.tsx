"use client";

import { motion, AnimatePresence } from "framer-motion";
import {
  FileSearch,
  Thermometer,
  GitMerge,
  FileOutput,
  Sparkles,
  Check,
  Loader2,
  AlertCircle,
  Clock,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { ProgressLogEntry } from "@/lib/types";

interface Stage {
  key: string;
  title: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
}

const STAGES: Stage[] = [
  {
    key: "ingest_inspection",
    title: "Parse Inspection PDF",
    description: "Extract areas, observations, checklists, and photos",
    icon: FileSearch,
  },
  {
    key: "ingest_thermal",
    title: "Parse Thermal Report",
    description: "Extract temperature readings and thermal/RGB pairs",
    icon: Thermometer,
  },
  {
    key: "link_and_merge",
    title: "Link & Merge",
    description: "Combine inspection + thermal findings, dedupe with LLM",
    icon: GitMerge,
  },
  {
    key: "synthesize_ddr",
    title: "Synthesize DDR",
    description: "Root cause, severity assessment, and recommendations",
    icon: Sparkles,
  },
  {
    key: "render",
    title: "Render Outputs",
    description: "Generate PDF and DOCX with inline images",
    icon: FileOutput,
  },
];

function stageStatus(
  stageKey: string,
  progressLog: ProgressLogEntry[],
): ProgressLogEntry["status"] | "pending" {
  const entries = progressLog.filter((p) => p.node === stageKey);
  if (!entries.length) return "pending";
  return entries[entries.length - 1].status;
}

function latestMessage(stageKey: string, progressLog: ProgressLogEntry[]) {
  const entries = progressLog.filter((p) => p.node === stageKey);
  return entries.length ? entries[entries.length - 1].message : "";
}

export function PipelineVisualizer({
  progressLog,
  error,
  currentNode,
}: {
  progressLog: ProgressLogEntry[];
  error: string | null;
  currentNode: string | null;
}) {
  return (
    <div className="card-elev p-6">
      <div className="flex items-center justify-between mb-5">
        <div>
          <h3 className="text-[15px] font-semibold tracking-tight">Pipeline</h3>
          <p className="text-[12.5px] text-[color:var(--fg-dim)]">
            LangGraph nodes executing in sequence
          </p>
        </div>
        {error && (
          <span className="chip chip-danger">
            <AlertCircle className="w-3.5 h-3.5" />
            Error
          </span>
        )}
      </div>

      <ol className="relative space-y-1">
        {STAGES.map((stage, i) => {
          const status = stageStatus(stage.key, progressLog);
          const isActive = currentNode === stage.key || status === "running";
          const isDone = status === "completed";
          const isFail = status === "failed";

          const Icon = stage.icon;
          const message = latestMessage(stage.key, progressLog);

          return (
            <li key={stage.key} className="relative">
              {i < STAGES.length - 1 && (
                <svg
                  className="absolute left-[22px] top-[46px] h-[calc(100%-20px)] w-[2px]"
                  aria-hidden
                >
                  <line
                    x1="1"
                    x2="1"
                    y1="0"
                    y2="100%"
                    stroke={isDone ? "var(--accent)" : "var(--border-strong)"}
                    strokeWidth="2"
                    className={isActive ? "dash" : ""}
                  />
                </svg>
              )}
              <div className="flex items-start gap-3 py-2">
                <div
                  className={cn(
                    "relative w-11 h-11 rounded-xl grid place-items-center shrink-0 border transition-colors",
                    isDone && "bg-[color:var(--accent-soft)] border-[color:var(--accent)] text-[color:var(--accent)]",
                    isActive && !isDone && "bg-[color:var(--bg-elev-2)] border-[color:var(--accent)] text-[color:var(--accent)] pulse",
                    isFail && "bg-[rgba(255,92,108,0.1)] border-[color:var(--danger)] text-[color:var(--danger)]",
                    !isDone && !isActive && !isFail && "bg-[color:var(--bg-elev)] border-[color:var(--border-strong)] text-[color:var(--fg-dim)]",
                  )}
                >
                  <AnimatePresence mode="wait" initial={false}>
                    {isDone ? (
                      <motion.div
                        key="done"
                        initial={{ scale: 0, rotate: -90 }}
                        animate={{ scale: 1, rotate: 0 }}
                        exit={{ scale: 0 }}
                      >
                        <Check className="w-5 h-5" />
                      </motion.div>
                    ) : isActive ? (
                      <motion.div key="act" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                        <Loader2 className="w-5 h-5 animate-spin" />
                      </motion.div>
                    ) : isFail ? (
                      <motion.div key="fail" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                        <AlertCircle className="w-5 h-5" />
                      </motion.div>
                    ) : (
                      <motion.div key="pend" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                        <Icon className="w-5 h-5" />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
                <div className="flex-1 pt-1">
                  <div className="flex items-center gap-2">
                    <div
                      className={cn(
                        "text-[14px] font-medium tracking-tight",
                        !isActive && !isDone && !isFail && "text-[color:var(--fg-muted)]",
                      )}
                    >
                      {stage.title}
                    </div>
                    {isActive && !isDone && (
                      <span className="chip chip-accent text-[10.5px] py-0.5 px-2">Running</span>
                    )}
                    {status === "pending" && (
                      <span className="chip text-[10.5px] py-0.5 px-2">
                        <Clock className="w-3 h-3" />
                        Pending
                      </span>
                    )}
                  </div>
                  <div className="text-[12.5px] text-[color:var(--fg-dim)] mt-0.5">
                    {message || stage.description}
                  </div>
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
