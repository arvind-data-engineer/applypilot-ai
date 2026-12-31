"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { JobStatusBadge } from "@/components/jobs/job-badges";
import { JobsNav } from "@/components/jobs/jobs-nav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import {
  ErrorMessage,
  Field,
  Input,
  Select,
  SuccessMessage,
  Textarea,
} from "@/components/ui/field";
import {
  listSavedJobs,
  removeSavedJob,
  updateJobNotes,
  updateJobStatus,
} from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import { formatDateTime, formatSalary, JOB_STATUS_OPTIONS } from "@/lib/job-labels";
import type { JobStatus, SavedJob, SavedJobListResponse } from "@/types/api";

export function SavedJobsPage() {
  const [qInput, setQInput] = useState("");
  const [statusInput, setStatusInput] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<SavedJobListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [notesDrafts, setNotesDrafts] = useState<Record<number, string>>({});
  const [statusDrafts, setStatusDrafts] = useState<Record<number, JobStatus>>({});
  const [reloadToken, setReloadToken] = useState(0);

  const applyLoadedData = useCallback((result: SavedJobListResponse) => {
    setData(result);
    setNotesDrafts((previous) => {
      const next: Record<number, string> = {};
      for (const item of result.items) {
        next[item.job_id] = item.notes ?? previous[item.job_id] ?? "";
      }
      return next;
    });
    setStatusDrafts((previous) => {
      const next: Record<number, JobStatus> = {};
      for (const item of result.items) {
        next[item.job_id] = previous[item.job_id] ?? item.user_status;
      }
      return next;
    });
  }, []);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const result = await listSavedJobs({
          q: q.trim() || undefined,
          status: (status || undefined) as JobStatus | undefined,
          page,
          page_size: 10,
        });
        if (!active) return;
        applyLoadedData(result);
      } catch (loadError) {
        if (!active) return;
        setError(apiErrorMessage(loadError, "Unable to load saved jobs."));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [q, status, page, reloadToken, applyLoadedData]);

  function handleApply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setQ(qInput);
    setStatus(statusInput);
  }

  async function handleSaveNotes(item: SavedJob) {
    setError(null);
    setSuccess(null);
    setBusyId(item.job_id);
    try {
      const draft = notesDrafts[item.job_id] ?? "";
      const updated = await updateJobNotes(item.job_id, draft.trim() ? draft : null);
      setData((previous) =>
        previous
          ? {
              ...previous,
              items: previous.items.map((entry) =>
                entry.job_id === item.job_id
                  ? {
                      ...entry,
                      notes: updated.notes,
                      user_status: (updated.user_status as JobStatus) ?? entry.user_status,
                      job: updated,
                    }
                  : entry,
              ),
            }
          : previous,
      );
      setNotesDrafts((previous) => ({ ...previous, [item.job_id]: updated.notes ?? "" }));
      setSuccess("Notes saved.");
    } catch (notesError) {
      setError(apiErrorMessage(notesError, "Unable to save notes."));
    } finally {
      setBusyId(null);
    }
  }

  async function handleStatusUpdate(item: SavedJob) {
    setError(null);
    setSuccess(null);
    setBusyId(item.job_id);
    try {
      const target = statusDrafts[item.job_id] ?? item.user_status;
      const updated = await updateJobStatus(item.job_id, target);
      setData((previous) =>
        previous
          ? {
              ...previous,
              items: previous.items.map((entry) =>
                entry.job_id === item.job_id
                  ? {
                      ...entry,
                      user_status: (updated.user_status as JobStatus) ?? target,
                      job: updated,
                    }
                  : entry,
              ),
            }
          : previous,
      );
      setSuccess("Status updated.");
    } catch (statusError) {
      setError(apiErrorMessage(statusError, "Unable to update status."));
    } finally {
      setBusyId(null);
    }
  }

  async function handleRemove(item: SavedJob) {
    setError(null);
    setSuccess(null);
    setBusyId(item.job_id);
    try {
      await removeSavedJob(item.job_id);
      setSuccess(`Removed “${item.job.title}” from saved jobs.`);
      setReloadToken((token) => token + 1);
    } catch (removeError) {
      setError(apiErrorMessage(removeError, "Unable to remove saved job."));
    } finally {
      setBusyId(null);
    }
  }

  const items = data?.items ?? [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Saved jobs</h1>
        <p className="mt-1 text-sm text-slate-500">
          Saved jobs, workflow statuses and private notes for the local user.
        </p>
      </div>

      <JobsNav />

      <Card>
        <CardContent>
          <form onSubmit={handleApply} className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1">
              <Field label="Search saved jobs" htmlFor="saved-search">
                <Input
                  id="saved-search"
                  placeholder="Title, company or notes"
                  value={qInput}
                  onChange={(event) => setQInput(event.target.value)}
                />
              </Field>
            </div>
            <div className="sm:w-56">
              <Field label="Filter by status" htmlFor="saved-status-filter">
                <Select
                  id="saved-status-filter"
                  value={statusInput}
                  onChange={(event) => setStatusInput(event.target.value)}
                >
                  <option value="">All statuses</option>
                  {JOB_STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>
            <Button type="submit">Apply</Button>
          </form>
        </CardContent>
      </Card>

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="saved-jobs-loading" className="text-sm text-slate-500">
              Loading saved jobs...
            </p>
          </CardContent>
        </Card>
      ) : items.length === 0 && !error ? (
        <Card>
          <CardContent>
            <p data-testid="saved-jobs-empty" className="text-sm text-slate-500">
              No saved jobs yet. Open a job and choose “Save job” to add it here.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id} data-testid={`saved-job-${item.job_id}`}>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <Link
                      href={`/jobs/${item.job_id}`}
                      className="text-base font-semibold text-blue-700 hover:underline"
                    >
                      {item.job.title}
                    </Link>
                    <p className="text-sm text-slate-600">
                      {item.job.company_name}
                      {item.job.job_location ? ` · ${item.job.job_location}` : ""}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatSalary(item.job)} · Saved {formatDateTime(item.saved_at)}
                    </p>
                  </div>
                  <JobStatusBadge status={item.user_status} />
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label={`Status for ${item.job.title}`} htmlFor={`saved-status-${item.id}`}>
                    <Select
                      id={`saved-status-${item.id}`}
                      value={statusDrafts[item.job_id] ?? item.user_status}
                      onChange={(event) =>
                        setStatusDrafts((previous) => ({
                          ...previous,
                          [item.job_id]: event.target.value as JobStatus,
                        }))
                      }
                    >
                      {JOB_STATUS_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <div className="flex items-end">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyId === item.job_id}
                      onClick={() => handleStatusUpdate(item)}
                    >
                      Update status
                    </Button>
                  </div>
                </div>
                <Field label={`Private notes for ${item.job.title}`} htmlFor={`saved-notes-${item.id}`}>
                  <Textarea
                    id={`saved-notes-${item.id}`}
                    value={notesDrafts[item.job_id] ?? item.notes ?? ""}
                    onChange={(event) =>
                      setNotesDrafts((previous) => ({
                        ...previous,
                        [item.job_id]: event.target.value,
                      }))
                    }
                  />
                </Field>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busyId === item.job_id}
                    onClick={() => handleSaveNotes(item)}
                  >
                    Save notes
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    className="border-red-200 text-red-700 hover:bg-red-50"
                    disabled={busyId === item.job_id}
                    onClick={() => handleRemove(item)}
                  >
                    Remove saved job
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {data ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500" data-testid="saved-pagination-summary">
            Page {data.pages === 0 ? 0 : data.page} of {data.pages} ({data.total} saved jobs)
          </p>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={loading || page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Previous page
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={loading || page >= data.pages}
              onClick={() => setPage((current) => current + 1)}
            >
              Next page
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
