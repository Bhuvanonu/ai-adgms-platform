import { cn } from "@/utils/cn.ts";

const STYLES: Record<string, string> = {
  DRAFT: "bg-slate-100 text-slate-700 border-slate-200",
  SUBMITTED: "bg-blue-50 text-blue-700 border-blue-200",
  UNDER_REVIEW: "bg-amber-50 text-amber-700 border-amber-200",
  CHANGES_REQUESTED: "bg-orange-50 text-orange-700 border-orange-200",
  APPROVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  REJECTED: "bg-rose-50 text-rose-700 border-rose-200",
  ready: "bg-emerald-50 text-emerald-700 border-emerald-200",
  needs_data: "bg-amber-50 text-amber-700 border-amber-200",
  manual_optional: "bg-sky-50 text-sky-700 border-sky-200",
  valid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warnings: "bg-amber-50 text-amber-700 border-amber-200",
  invalid: "bg-rose-50 text-rose-700 border-rose-200",
};

const LABELS: Record<string, string> = {
  DRAFT: "Draft",
  SUBMITTED: "Submitted",
  UNDER_REVIEW: "Under Review",
  CHANGES_REQUESTED: "Changes Requested",
  APPROVED: "Approved",
  REJECTED: "Rejected",
  ready: "Ready",
  needs_data: "Needs Data",
  manual_optional: "Optional Upload",
  valid: "Valid",
  warnings: "Warnings",
  invalid: "Critical Errors",
};

export function StatusBadge({ value }: { value: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap",
        STYLES[value] || "bg-slate-100 text-slate-700 border-slate-200"
      )}
    >
      {LABELS[value] || value}
    </span>
  );
}
