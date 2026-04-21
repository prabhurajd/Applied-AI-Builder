import type { JobPublic } from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/+$/, "") || "http://localhost:8000";

export async function generateReport(inspection: File, thermal: File) {
  const fd = new FormData();
  fd.append("inspection", inspection);
  fd.append("thermal", thermal);
  const res = await fetch(`${API_BASE}/api/generate`, {
    method: "POST",
    body: fd,
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => "");
    throw new Error(`Upload failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<{ job_id: string; status: string }>;
}

export async function getJob(jobId: string): Promise<JobPublic> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}`);
  if (!res.ok) throw new Error(`Job fetch failed: ${res.status}`);
  return res.json();
}

export function streamJob(
  jobId: string,
  onUpdate: (job: JobPublic) => void,
  onDone?: () => void,
  onError?: (e: Event) => void,
): () => void {
  const es = new EventSource(`${API_BASE}/api/jobs/${jobId}/stream`);
  es.addEventListener("update", (ev: MessageEvent) => {
    try {
      const job = JSON.parse(ev.data) as JobPublic;
      onUpdate(job);
      if (job.status === "completed" || job.status === "failed") {
        es.close();
        onDone?.();
      }
    } catch {
      // ignore malformed frames
    }
  });
  es.onerror = (e) => {
    onError?.(e);
  };
  return () => es.close();
}

export function reportUrl(jobId: string, fmt: "pdf" | "docx" | "json") {
  return `${API_BASE}/api/jobs/${jobId}/report/${fmt}`;
}

export function imageUrl(jobId: string, imageId: string) {
  return `${API_BASE}/api/jobs/${jobId}/images/${imageId}`;
}
