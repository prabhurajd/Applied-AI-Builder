import { cn } from "@/lib/utils";
import type { Severity } from "@/lib/types";
import { AlertTriangle, AlertOctagon, CheckCircle2, HelpCircle, ShieldAlert } from "lucide-react";

const STYLES: Record<Severity, { cls: string; Icon: React.ComponentType<{ className?: string }> }> = {
  Low: { cls: "chip-success", Icon: CheckCircle2 },
  Medium: { cls: "chip-warning", Icon: AlertTriangle },
  High: { cls: "chip-danger", Icon: ShieldAlert },
  Critical: { cls: "chip-danger", Icon: AlertOctagon },
  "Not Available": { cls: "", Icon: HelpCircle },
};

export function SeverityBadge({
  level,
  size = "md",
}: {
  level: Severity;
  size?: "sm" | "md" | "lg";
}) {
  const s = STYLES[level] ?? STYLES["Not Available"];
  const sizeCls =
    size === "sm"
      ? "text-[10.5px] py-0.5 px-2"
      : size === "lg"
        ? "text-[13px] py-1.5 px-3"
        : "";
  return (
    <span className={cn("chip", s.cls, sizeCls, "font-semibold uppercase tracking-wider")}>
      <s.Icon className={size === "lg" ? "w-4 h-4" : "w-3.5 h-3.5"} />
      {level}
    </span>
  );
}
