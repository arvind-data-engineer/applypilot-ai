import { ApiError } from "@/lib/api-client";
import type { DuplicateCandidate } from "@/types/api";

/** Extract duplicate candidate details from a duplicate_job API error. */
export function duplicateCandidatesFromError(error: unknown): DuplicateCandidate[] {
  if (!(error instanceof ApiError) || error.code !== "duplicate_job") return [];
  const details = error.details as { duplicates?: unknown } | undefined;
  if (!details || !Array.isArray(details.duplicates)) return [];
  return details.duplicates.filter(
    (item): item is DuplicateCandidate =>
      typeof item === "object" &&
      item !== null &&
      typeof (item as DuplicateCandidate).job_id === "number",
  );
}

export function apiErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}
