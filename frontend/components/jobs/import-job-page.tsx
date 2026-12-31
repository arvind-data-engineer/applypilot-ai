"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { DuplicateList } from "@/components/jobs/job-badges";
import { JobForm, jobSourceToFormValues, missingFieldLabels } from "@/components/jobs/job-form";
import { JobsNav } from "@/components/jobs/jobs-nav";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorMessage, Field, Input, SuccessMessage } from "@/components/ui/field";
import { confirmJobImport, previewJobImport } from "@/lib/api-client";
import {
  apiErrorMessage,
  duplicateCandidatesFromError,
} from "@/lib/job-errors";
import type {
  DuplicateCandidate,
  ImportPreview,
  Job,
  JobPayload,
} from "@/types/api";

const EXTRACTION_METHOD_LABELS: Record<string, string> = {
  json_ld: "Structured JobPosting data (JSON-LD)",
  opengraph: "Page preview metadata (Open Graph)",
  html: "Basic HTML metadata",
  manual: "Manual entry",
};

export function ImportJobPage() {
  const [url, setUrl] = useState("");
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jobError, setJobError] = useState<string | null>(null);
  const [duplicates, setDuplicates] = useState<DuplicateCandidate[]>([]);
  const [pendingPayload, setPendingPayload] = useState<JobPayload | null>(null);
  const [successJob, setSuccessJob] = useState<Job | null>(null);
  const [confirming, setConfirming] = useState(false);

  async function handlePreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setJobError(null);
    setPreview(null);
    setDuplicates([]);
    setSuccessJob(null);
    setPendingPayload(null);
    if (!url.trim()) {
      setError("Enter a job posting URL.");
      return;
    }
    setLoading(true);
    try {
      const result = await previewJobImport(url.trim());
      setPreview(result);
      setDuplicates(result.duplicates);
    } catch (previewError) {
      setError(apiErrorMessage(previewError, "Unable to import this URL."));
    } finally {
      setLoading(false);
    }
  }

  function buildPayload(payload: JobPayload): JobPayload {
    return {
      ...payload,
      external_job_id: preview?.job?.external_job_id ?? null,
      source_job_id: preview?.job?.source_job_id ?? null,
    };
  }

  async function confirm(
    payload: JobPayload,
    options: { allowDuplicate?: boolean; mergeIntoJobId?: number } = {},
  ) {
    if (!preview) return;
    setJobError(null);
    setError(null);
    setConfirming(true);
    try {
      const result = await confirmJobImport({
        import_id: preview.import_id,
        job: buildPayload(payload),
        allow_duplicate: options.allowDuplicate ?? false,
        merge_into_job_id: options.mergeIntoJobId ?? null,
      });
      setSuccessJob(result.job);
      setDuplicates([]);
      setJobError(null);
    } catch (submitError) {
      setJobError(apiErrorMessage(submitError, "Unable to save imported job."));
      const candidates = duplicateCandidatesFromError(submitError);
      if (candidates.length > 0) setDuplicates(candidates);
    } finally {
      setConfirming(false);
    }
  }

  async function handleConfirm(payload: JobPayload) {
    setSuccessJob(null);
    await confirm(payload);
  }

  async function handleMerge(candidate: DuplicateCandidate) {
    if (!pendingPayload) return;
    await confirm(pendingPayload, { mergeIntoJobId: candidate.job_id });
  }

  async function handleAllowDuplicate() {
    if (!pendingPayload) return;
    await confirm(pendingPayload, { allowDuplicate: true });
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Import a job from a URL
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Paste a public job posting URL. The page is fetched once, parsed for
          structured job data, and shown for review before anything is saved.
        </p>
      </div>

      <JobsNav />

      <Card>
        <CardHeader>
          <CardTitle>Job posting URL</CardTitle>
          <CardDescription>
            Only public HTTP and HTTPS pages work. Login-only, paywalled and
            protected pages are not supported. Review the preview before you
            confirm.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handlePreview} className="space-y-3" data-testid="import-url-form">
            <Field label="Job posting URL" htmlFor="import-url">
              <Input
                id="import-url"
                type="url"
                placeholder="https://jobs.example.com/posting/123"
                value={url}
                onChange={(event) => setUrl(event.target.value)}
              />
            </Field>
            <Button type="submit" disabled={loading}>
              {loading ? "Fetching preview..." : "Preview import"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {error ? (
        <div className="space-y-2">
          <ErrorMessage>{error}</ErrorMessage>
          <p className="text-sm text-slate-600">
            If this page cannot be imported, you can{" "}
            <Link href="/jobs/add" className="font-medium text-blue-700 underline">
              enter the job manually
            </Link>{" "}
            instead.
          </p>
        </div>
      ) : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="import-loading" className="text-sm text-slate-500">
              Fetching and parsing the page...
            </p>
          </CardContent>
        </Card>
      ) : null}

      {successJob ? (
        <SuccessMessage>
          Import confirmed and job saved.{" "}
          <Link href={`/jobs/${successJob.id}`} className="font-medium underline">
            View job
          </Link>
          .
        </SuccessMessage>
      ) : null}

      {preview ? (
        <>
          <Card data-testid="import-preview">
            <CardHeader>
              <CardTitle>Import preview</CardTitle>
              <CardDescription>
                Extracted information is unverified until you confirm it.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <dl className="grid gap-3 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-xs font-medium text-slate-500">Original URL</dt>
                  <dd className="break-all text-slate-800" data-testid="import-original-url">
                    {preview.input_url}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">Source</dt>
                  <dd className="text-slate-800">
                    {preview.source_name} ({preview.source_type})
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">Extraction status</dt>
                  <dd className="mt-1" data-testid="import-status">
                    <Badge variant={preview.status === "EXTRACTED" ? "success" : "danger"}>
                      {preview.status}
                    </Badge>
                    {preview.status === "EXTRACTED" ? null : (
                      <span className="ml-2 text-xs text-red-700">
                        {preview.error_message ?? "Extraction failed."}
                      </span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">Extraction method</dt>
                  <dd className="text-slate-800">
                    {preview.extraction_method
                      ? EXTRACTION_METHOD_LABELS[preview.extraction_method] ??
                        preview.extraction_method
                      : "—"}
                  </dd>
                </div>
              </dl>

              {preview.notes.length > 0 ? (
                <div className="rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-800">
                  <ul className="list-disc space-y-1 pl-4">
                    {preview.notes.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {preview.missing_fields.length > 0 ? (
                <div data-testid="import-missing-fields" className="space-y-1">
                  <p className="text-xs font-medium text-slate-500">
                    Fields that could not be identified
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {missingFieldLabels(preview.missing_fields).map((label) => (
                      <Badge key={label} variant="warning">
                        {label}
                      </Badge>
                    ))}
                  </div>
                  <p className="text-xs text-slate-500">
                    Add these fields below if you know them. Missing values stay empty.
                  </p>
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  All key fields were identified. Review them before confirmation.
                </p>
              )}
            </CardContent>
          </Card>

          {duplicates.length > 0 ? (
            <DuplicateList
              duplicates={duplicates}
              actionLabel="Merge into this job"
              onAction={handleMerge}
              busy={confirming || !pendingPayload}
            />
          ) : null}

          <JobForm
            key={preview.import_id}
            initialValues={jobSourceToFormValues(preview.job)}
            missingFields={preview.missing_fields}
            submitLabel="Confirm import"
            onSubmit={handleConfirm}
            error={jobError}
            onPayloadChange={setPendingPayload}
            formTestId="import-job-form"
            extraActions={
              duplicates.length > 0 ? (
                <Button
                  variant="outline"
                  onClick={handleAllowDuplicate}
                  disabled={confirming || !pendingPayload}
                >
                  {confirming ? "Saving..." : "Confirm as new job anyway"}
                </Button>
              ) : undefined
            }
          />
        </>
      ) : null}
    </div>
  );
}
