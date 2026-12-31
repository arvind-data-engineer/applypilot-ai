"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { JobStatusBadge } from "@/components/jobs/job-badges";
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
import {
  ErrorMessage,
  Field,
  Select,
  SuccessMessage,
  Textarea,
} from "@/components/ui/field";
import {
  getJob,
  removeSavedJob,
  saveJob,
  updateJobNotes,
  updateJobStatus,
} from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import {
  EMPLOYMENT_TYPE_LABELS,
  formatDateTime,
  formatSalary,
  JOB_STATUS_OPTIONS,
  WORKPLACE_TYPE_LABELS,
} from "@/lib/job-labels";
import type { Job, JobStatus } from "@/types/api";

function DescriptionSection({
  title,
  text,
  testId,
}: {
  title: string;
  text: string | null;
  testId: string;
}) {
  if (!text) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <p data-testid={testId} className="whitespace-pre-wrap text-sm text-slate-700">
          {text}
        </p>
      </CardContent>
    </Card>
  );
}

export function JobDetailsPage({ jobId }: { jobId: number }) {
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusValue, setStatusValue] = useState<JobStatus>("NEW");
  const [notesValue, setNotesValue] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await getJob(jobId);
        if (!active) return;
        setJob(data);
        setStatusValue(data.status);
        setNotesValue(data.notes ?? "");
      } catch (loadError) {
        if (!active) return;
        setError(apiErrorMessage(loadError, "Unable to load job."));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [jobId]);

  async function handleSaveToggle() {
    if (!job) return;
    setActionError(null);
    setSuccess(null);
    setBusy(true);
    try {
      if (job.is_saved) {
        await removeSavedJob(job.id);
        const updated: Job = {
          ...job,
          is_saved: false,
          status: "NEW",
          saved_at: null,
          notes: null,
          user_status: null,
        };
        setJob(updated);
        setStatusValue("NEW");
        setNotesValue("");
        setSuccess("Job removed from saved jobs.");
      } else {
        const saved = await saveJob(job.id);
        setJob(saved.job);
        setStatusValue(saved.job.status);
        setNotesValue(saved.job.notes ?? "");
        setSuccess("Job saved.");
      }
    } catch (saveError) {
      setActionError(apiErrorMessage(saveError, "Unable to update saved state."));
    } finally {
      setBusy(false);
    }
  }

  async function handleStatusUpdate() {
    if (!job) return;
    setActionError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const updated = await updateJobStatus(job.id, statusValue);
      setJob(updated);
      setStatusValue(updated.status);
      setSuccess("Status updated.");
    } catch (statusError) {
      setActionError(apiErrorMessage(statusError, "Unable to update status."));
    } finally {
      setBusy(false);
    }
  }

  async function handleNotesSave() {
    if (!job) return;
    setActionError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const updated = await updateJobNotes(job.id, notesValue.trim() ? notesValue : null);
      setJob(updated);
      setNotesValue(updated.notes ?? "");
      setStatusValue(updated.status);
      setSuccess("Notes saved.");
    } catch (notesError) {
      setActionError(apiErrorMessage(notesError, "Unable to save notes."));
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-5">
        <JobsNav />
        <Card>
          <CardContent>
            <p data-testid="job-loading" className="text-sm text-slate-500">
              Loading job...
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="space-y-5">
        <JobsNav />
        <ErrorMessage>{error ?? "Job not found."}</ErrorMessage>
        <Link href="/jobs" className="text-sm font-medium text-blue-700 hover:underline">
          Back to jobs
        </Link>
      </div>
    );
  }

  const hasAnyDescription =
    job.description || job.responsibilities || job.requirements || job.qualifications || job.benefits;

  return (
    <div className="space-y-5">
      <JobsNav />

      <div className="flex flex-col justify-between gap-5 border-b border-[#e8eae4] pb-6 sm:flex-row sm:items-start">
        <div className="space-y-1">
          <p className="mb-2 text-[9px] font-bold uppercase tracking-[0.2em] text-emerald-700">JOB POSTING</p>
          <h1 data-testid="job-title" className="max-w-3xl text-[28px] font-semibold leading-tight tracking-[-0.045em] text-slate-950 sm:text-[32px]">
            {job.title}
          </h1>
          <p className="text-sm text-slate-600">
            {job.company_name}
            {job.job_location ? ` · ${job.job_location}` : ""}
            {job.country ? ` · ${job.country}` : ""}
          </p>
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span data-testid="job-status">
              <JobStatusBadge status={job.status} />
            </span>
            {job.is_saved ? <Badge variant="success">Saved</Badge> : null}
            <Badge variant="info">Source: {job.source_name ?? "Unknown"}</Badge>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={handleSaveToggle} disabled={busy}>
            {job.is_saved ? "Remove saved job" : "Save job"}
          </Button>
          <Link
            href={`/jobs/${job.id}/match`}
            className="inline-flex h-10 items-center rounded-xl bg-emerald-950 px-4 text-sm font-semibold text-white hover:bg-emerald-800"
          >
            Match
          </Link>
          <Link
            href="/jobs"
            className="inline-flex h-10 items-center rounded-xl border border-[#e5e8df] bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-[#f8faf3]"
          >
            Back to jobs
          </Link>
        </div>
      </div>

      {actionError ? <ErrorMessage>{actionError}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Job information</CardTitle>
            <CardDescription>Stored details from the job posting.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <dl className="grid gap-3 sm:grid-cols-2">
              <div>
                <dt className="text-xs font-medium text-slate-500">Company</dt>
                <dd className="text-slate-800">{job.company_name}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Company website</dt>
                <dd className="break-all text-slate-800">
                  {job.company_website ? (
                    <a
                      href={job.company_website}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-700 hover:underline"
                    >
                      {job.company_website}
                    </a>
                  ) : (
                    "—"
                  )}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Job location</dt>
                <dd className="text-slate-800">{job.job_location ?? "—"}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Workplace type</dt>
                <dd className="text-slate-800">
                  {WORKPLACE_TYPE_LABELS[job.workplace_type] ?? job.workplace_type}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Employment type</dt>
                <dd className="text-slate-800">
                  {job.employment_type
                    ? EMPLOYMENT_TYPE_LABELS[job.employment_type] ?? job.employment_type
                    : "—"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Experience</dt>
                <dd className="text-slate-800" data-testid="job-experience">
                  {job.experience_level ? `${job.experience_level} · ` : ""}
                  {job.minimum_experience_years !== null || job.maximum_experience_years !== null
                    ? `${job.minimum_experience_years ?? "?"}–${job.maximum_experience_years ?? "?"} years`
                    : "Not specified"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Salary</dt>
                <dd className="text-slate-800" data-testid="job-salary">
                  {formatSalary(job)}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Posted</dt>
                <dd className="text-slate-800">{formatDateTime(job.posted_at)}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Expires</dt>
                <dd className="text-slate-800">{formatDateTime(job.expires_at)}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Application URL</dt>
                <dd className="break-all text-slate-800">
                  {job.application_url ? (
                    <a
                      href={job.application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-700 hover:underline"
                    >
                      {job.application_url}
                    </a>
                  ) : (
                    "—"
                  )}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Original source</dt>
                <dd className="text-slate-800" data-testid="job-source">
                  {job.source_name ?? "Unknown"}
                  {job.source_type ? ` (${job.source_type})` : ""}
                  {job.external_job_id ? ` · ID ${job.external_job_id}` : ""}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Discovered</dt>
                <dd className="text-slate-800">{formatDateTime(job.discovered_at)}</dd>
              </div>
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Tracking</CardTitle>
            <CardDescription>Status and private notes for this local user.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Field label="Status" htmlFor="job-status-select">
              <Select
                id="job-status-select"
                value={statusValue}
                onChange={(event) => setStatusValue(event.target.value as JobStatus)}
              >
                {JOB_STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </Field>
            <Button
              variant="outline"
              onClick={handleStatusUpdate}
              disabled={busy || statusValue === job.status}
            >
              Update status
            </Button>
            <Field label="Private notes" htmlFor="job-notes">
              <Textarea
                id="job-notes"
                value={notesValue}
                onChange={(event) => setNotesValue(event.target.value)}
              />
            </Field>
            <Button variant="outline" onClick={handleNotesSave} disabled={busy}>
              Save notes
            </Button>
          </CardContent>
        </Card>
      </div>

      <DescriptionSection title="Job description" text={job.description} testId="job-description" />
      <DescriptionSection
        title="Responsibilities"
        text={job.responsibilities}
        testId="job-responsibilities"
      />
      <DescriptionSection title="Requirements" text={job.requirements} testId="job-requirements" />
      <DescriptionSection
        title="Qualifications"
        text={job.qualifications}
        testId="job-qualifications"
      />
      <DescriptionSection title="Benefits" text={job.benefits} testId="job-benefits" />
      {!hasAnyDescription ? (
        <Card>
          <CardContent>
            <p className="text-sm text-slate-500">No description was provided for this job.</p>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
