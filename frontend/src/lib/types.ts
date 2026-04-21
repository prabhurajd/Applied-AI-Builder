export type Severity = "Low" | "Medium" | "High" | "Critical" | "Not Available";

export interface ImageRef {
  id: string;
  source: "inspection" | "thermal";
  page: number;
  label?: string | null;
  file_path: string;
  width: number;
  height: number;
  caption?: string | null;
}

export interface DDRAreaObservation {
  area_name: string;
  impacted_description: string;
  probable_source?: string | null;
  thermal_evidence?: string | null;
  image_ids: string[];
}

export interface DDRReport {
  property_issue_summary: string;
  area_observations: DDRAreaObservation[];
  probable_root_cause: string;
  severity_assessment: string;
  severity_level: Severity;
  recommended_actions: string[];
  additional_notes: string[];
  missing_or_unclear: string[];
  metadata: Record<string, string | number | null>;
}

export interface ProgressLogEntry {
  node: string;
  status: "pending" | "running" | "completed" | "failed";
  message: string;
}

export interface JobPublic {
  job_id: string;
  status: "queued" | "running" | "completed" | "failed";
  current_node: string | null;
  error: string | null;
  progress_log: ProgressLogEntry[];
  outputs: Record<string, string>;
  ddr: DDRReport | null;
  images_map: Record<string, ImageRef>;
  metadata: Record<string, string | number | null>;
}
