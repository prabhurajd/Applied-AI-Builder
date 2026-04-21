"use client";

import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { FileText, X, CheckCircle2 } from "lucide-react";
import { cn, formatBytes } from "@/lib/utils";

interface DropzoneProps {
  label: string;
  description: string;
  accent: "red" | "orange";
  file: File | null;
  onFile: (f: File | null) => void;
  icon?: React.ReactNode;
}

export function Dropzone({ label, description, accent, file, onFile, icon }: DropzoneProps) {
  const onDrop = useCallback(
    (accepted: File[]) => {
      if (accepted[0]) onFile(accepted[0]);
    },
    [onFile],
  );

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: 1,
    multiple: false,
  });

  const borderClass =
    isDragReject
      ? "border-[color:var(--danger)]"
      : isDragActive
        ? accent === "red"
          ? "border-[color:var(--accent)]"
          : "border-[color:var(--thermal)]"
        : "border-[color:var(--border-strong)] hover:border-[color:var(--fg-dim)]";

  return (
    <div className="w-full">
      <div className="flex items-center gap-2 mb-2">
        <span
          className={cn(
            "chip",
            accent === "red" ? "chip-accent" : "chip-thermal",
          )}
        >
          {icon}
          {label}
        </span>
      </div>

      {!file ? (
        <div
          {...getRootProps()}
          className={cn(
            "card-elev p-6 py-10 border-dashed border-2 cursor-pointer transition-colors text-center",
            borderClass,
          )}
        >
          <input {...getInputProps()} />
          <div className="flex flex-col items-center gap-2">
            <div
              className="w-12 h-12 rounded-xl grid place-items-center"
              style={{
                background:
                  accent === "red"
                    ? "rgba(255,74,107,0.1)"
                    : "rgba(255,140,66,0.1)",
                color: accent === "red" ? "var(--accent)" : "var(--thermal)",
              }}
            >
              <FileText className="w-6 h-6" />
            </div>
            <div className="text-[15px] font-medium">
              {isDragActive ? "Drop the PDF here…" : "Drop PDF or click to browse"}
            </div>
            <div className="text-[12.5px] text-[color:var(--fg-dim)] max-w-md">
              {description}
            </div>
          </div>
        </div>
      ) : (
        <div className="card-elev p-4 flex items-center gap-3">
          <div
            className="w-10 h-10 rounded-lg grid place-items-center shrink-0"
            style={{
              background:
                accent === "red"
                  ? "rgba(255,74,107,0.12)"
                  : "rgba(255,140,66,0.12)",
              color: accent === "red" ? "var(--accent)" : "var(--thermal)",
            }}
          >
            <FileText className="w-5 h-5" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="text-[14px] font-medium truncate">{file.name}</div>
            <div className="text-[12px] text-[color:var(--fg-dim)]">
              {formatBytes(file.size)}
            </div>
          </div>
          <CheckCircle2 className="w-5 h-5 text-[color:var(--success)]" />
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onFile(null);
            }}
            className="p-2 rounded-lg text-[color:var(--fg-dim)] hover:text-[color:var(--fg)] hover:bg-[color:var(--bg-elev-2)]"
            aria-label="Remove file"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}
