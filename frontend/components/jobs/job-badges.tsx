import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { duplicateReasonLabel, JOB_STATUS_LABELS, jobStatusVariant } from "@/lib/job-labels";
import type { DuplicateCandidate } from "@/types/api";

export function JobStatusBadge({ status }: { status: string }) {
  const label = JOB_STATUS_LABELS[status as keyof typeof JOB_STATUS_LABELS] ?? status;
  return <Badge variant={jobStatusVariant(status)}>{label}</Badge>;
}

export function DuplicateList({
  duplicates,
  actionLabel,
  onAction,
  busy = false,
}: {
  duplicates: DuplicateCandidate[];
  actionLabel?: string;
  onAction?: (candidate: DuplicateCandidate) => void;
  busy?: boolean;
}) {
  if (duplicates.length === 0) return null;
  return (
    <div
      data-testid="duplicate-candidates"
      className="space-y-2 rounded-md border border-amber-200 bg-amber-50 p-3"
    >
      <p className="text-sm font-medium text-amber-900">
        Possible duplicate jobs found ({duplicates.length})
      </p>
      <ul className="space-y-2">
        {duplicates.map((candidate) => (
          <li
            key={candidate.job_id}
            className="flex flex-col gap-2 rounded-md border border-amber-200 bg-white p-3 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="space-y-1">
              <Link
                href={`/jobs/${candidate.job_id}`}
                className="text-sm font-medium text-blue-700 hover:underline"
              >
                {candidate.title}
              </Link>
              <p className="text-xs text-slate-600">
                {candidate.company_name}
                {candidate.job_location ? ` · ${candidate.job_location}` : ""}
                {candidate.source_name ? ` · Source: ${candidate.source_name}` : ""}
              </p>
              <p className="text-xs text-amber-800">
                Match: {candidate.reasons.map(duplicateReasonLabel).join(", ")}
              </p>
            </div>
            {actionLabel && onAction ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => onAction(candidate)}
                className="inline-flex h-8 items-center justify-center rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
              >
                {actionLabel}
              </button>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
