"use client";

import Link from "next/link";
import { useState } from "react";

import { DuplicateList } from "@/components/jobs/job-badges";
import { JobForm, EMPTY_JOB_FORM } from "@/components/jobs/job-form";
import { JobsNav } from "@/components/jobs/jobs-nav";
import { Button } from "@/components/ui/button";
import { SuccessMessage } from "@/components/ui/field";
import { createJob } from "@/lib/api-client";
import {
  apiErrorMessage,
  duplicateCandidatesFromError,
} from "@/lib/job-errors";
import type { DuplicateCandidate, Job, JobPayload } from "@/types/api";

export function AddJobPage() {
  const [error, setError] = useState<string | null>(null);
  const [duplicates, setDuplicates] = useState<DuplicateCandidate[]>([]);
  const [pendingPayload, setPendingPayload] = useState<JobPayload | null>(null);
  const [successJob, setSuccessJob] = useState<Job | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(payload: JobPayload, allowDuplicate: boolean) {
    setError(null);
    setDuplicates([]);
    setPendingPayload(null);
    try {
      const job = await createJob(payload, allowDuplicate);
      setSuccessJob(job);
    } catch (submitError) {
      setError(apiErrorMessage(submitError, "Unable to save job."));
      const candidates = duplicateCandidatesFromError(submitError);
      setDuplicates(candidates);
      if (candidates.length > 0) setPendingPayload(payload);
    }
  }

  async function handleFormSubmit(payload: JobPayload) {
    setSuccessJob(null);
    await submit(payload, false);
  }

  async function handleSaveAnyway() {
    if (!pendingPayload) return;
    setBusy(true);
    try {
      await submit(pendingPayload, true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Add a job</h1>
        <p className="mt-1 text-sm text-slate-500">
          Enter the job details manually. Missing information stays empty.
        </p>
      </div>

      <JobsNav />

      {successJob ? (
        <SuccessMessage>
          Job saved.{" "}
          <Link href={`/jobs/${successJob.id}`} className="font-medium underline">
            View job
          </Link>{" "}
          or{" "}
          <Link href="/jobs" className="font-medium underline">
            browse all jobs
          </Link>
          .
        </SuccessMessage>
      ) : null}

      {duplicates.length > 0 ? (
        <div className="space-y-3">
          <DuplicateList duplicates={duplicates} />
          <Button variant="outline" onClick={handleSaveAnyway} disabled={busy || !pendingPayload}>
            {busy ? "Saving..." : "Save as new job anyway"}
          </Button>
        </div>
      ) : null}

      <JobForm
        initialValues={{ ...EMPTY_JOB_FORM }}
        submitLabel="Save job"
        onSubmit={handleFormSubmit}
        error={error}
        onPayloadChange={setPendingPayload}
        formTestId="add-job-form"
      />
    </div>
  );
}
