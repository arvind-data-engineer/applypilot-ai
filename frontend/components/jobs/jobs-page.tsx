"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { JobStatusBadge } from "@/components/jobs/job-badges";
import { JobsNav } from "@/components/jobs/jobs-nav";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ErrorMessage, Field, Input, Select } from "@/components/ui/field";
import { listJobs } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import {
  EMPLOYMENT_TYPE_OPTIONS,
  formatDateTime,
  formatSalary,
  WORKPLACE_TYPE_OPTIONS,
} from "@/lib/job-labels";
import type { JobListResponse, JobSearchParams, JobSort } from "@/types/api";

interface FilterState {
  q: string;
  company: string;
  location: string;
  country: string;
  workplace_type: string;
  employment_type: string;
  experience_level: string;
  min_salary: string;
  max_salary: string;
  salary_currency: string;
  source_type: string;
  saved: string;
  sort: JobSort;
}

const EMPTY_FILTERS: FilterState = {
  q: "",
  company: "",
  location: "",
  country: "",
  workplace_type: "",
  employment_type: "",
  experience_level: "",
  min_salary: "",
  max_salary: "",
  salary_currency: "",
  source_type: "",
  saved: "",
  sort: "newest",
};

function toSearchParams(filters: FilterState, page: number): JobSearchParams {
  const params: JobSearchParams = { page, page_size: 10, sort: filters.sort };
  if (filters.q.trim()) params.q = filters.q.trim();
  if (filters.company.trim()) params.company = filters.company.trim();
  if (filters.location.trim()) params.location = filters.location.trim();
  if (filters.country.trim()) params.country = filters.country.trim();
  if (filters.workplace_type) {
    params.workplace_type = filters.workplace_type as JobSearchParams["workplace_type"];
  }
  if (filters.employment_type) {
    params.employment_type = filters.employment_type as JobSearchParams["employment_type"];
  }
  if (filters.experience_level.trim()) params.experience_level = filters.experience_level.trim();
  if (filters.min_salary.trim()) params.min_salary = Number(filters.min_salary);
  if (filters.max_salary.trim()) params.max_salary = Number(filters.max_salary);
  if (filters.salary_currency.trim()) {
    params.salary_currency = filters.salary_currency.trim().toUpperCase();
  }
  if (filters.source_type) params.source_type = filters.source_type;
  if (filters.saved === "true") params.saved = true;
  if (filters.saved === "false") params.saved = false;
  return params;
}

export function JobsPage() {
  const [filters, setFilters] = useState<FilterState>({ ...EMPTY_FILTERS });
  const [appliedFilters, setAppliedFilters] = useState<FilterState>({ ...EMPTY_FILTERS });
  const [page, setPage] = useState(1);
  const [data, setData] = useState<JobListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const result = await listJobs(toSearchParams(appliedFilters, page));
        if (!active) return;
        setData(result);
      } catch (loadError) {
        if (!active) return;
        setError(apiErrorMessage(loadError, "Unable to load jobs."));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [appliedFilters, page]);

  function updateFilter(field: keyof FilterState, value: string) {
    setFilters((previous) => ({ ...previous, [field]: value }));
  }

  function handleApply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setAppliedFilters({ ...filters });
  }

  function handleClear() {
    setFilters({ ...EMPTY_FILTERS });
    setAppliedFilters({ ...EMPTY_FILTERS });
    setPage(1);
  }

  const jobs = data?.items ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Jobs</h1>
          <p className="mt-1 text-sm text-slate-500">
            Browse, search and filter saved job postings. No AI matching is used here.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/jobs/add"
            className="inline-flex h-8 items-center rounded-md bg-blue-600 px-3 text-xs font-medium text-white hover:bg-blue-700"
          >
            Add job
          </Link>
          <Link
            href="/jobs/import"
            className="inline-flex h-8 items-center rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            Import job
          </Link>
        </div>
      </div>

      <JobsNav />

      <Card>
        <CardContent>
          <form onSubmit={handleApply} className="space-y-4" data-testid="jobs-filter-form">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="sm:col-span-2">
                <Field label="Search job titles" htmlFor="jobs-search">
                  <Input
                    id="jobs-search"
                    placeholder="e.g. data engineer"
                    value={filters.q}
                    onChange={(event) => updateFilter("q", event.target.value)}
                  />
                </Field>
              </div>
              <Field label="Company" htmlFor="jobs-company">
                <Input
                  id="jobs-company"
                  value={filters.company}
                  onChange={(event) => updateFilter("company", event.target.value)}
                />
              </Field>
              <Field label="Location" htmlFor="jobs-location">
                <Input
                  id="jobs-location"
                  value={filters.location}
                  onChange={(event) => updateFilter("location", event.target.value)}
                />
              </Field>
              <Field label="Country" htmlFor="jobs-country">
                <Input
                  id="jobs-country"
                  value={filters.country}
                  onChange={(event) => updateFilter("country", event.target.value)}
                />
              </Field>
              <Field label="Workplace type" htmlFor="jobs-workplace">
                <Select
                  id="jobs-workplace"
                  value={filters.workplace_type}
                  onChange={(event) => updateFilter("workplace_type", event.target.value)}
                >
                  <option value="">Any</option>
                  {WORKPLACE_TYPE_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Employment type" htmlFor="jobs-employment">
                <Select
                  id="jobs-employment"
                  value={filters.employment_type}
                  onChange={(event) => updateFilter("employment_type", event.target.value)}
                >
                  <option value="">Any</option>
                  {EMPLOYMENT_TYPE_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Experience level" htmlFor="jobs-experience">
                <Input
                  id="jobs-experience"
                  value={filters.experience_level}
                  onChange={(event) => updateFilter("experience_level", event.target.value)}
                />
              </Field>
              <Field label="Minimum salary" htmlFor="jobs-min-salary">
                <Input
                  id="jobs-min-salary"
                  type="number"
                  min={0}
                  step="any"
                  value={filters.min_salary}
                  onChange={(event) => updateFilter("min_salary", event.target.value)}
                />
              </Field>
              <Field label="Maximum salary" htmlFor="jobs-max-salary">
                <Input
                  id="jobs-max-salary"
                  type="number"
                  min={0}
                  step="any"
                  value={filters.max_salary}
                  onChange={(event) => updateFilter("max_salary", event.target.value)}
                />
              </Field>
              <Field label="Currency" htmlFor="jobs-currency">
                <Input
                  id="jobs-currency"
                  maxLength={3}
                  placeholder="USD"
                  value={filters.salary_currency}
                  onChange={(event) => updateFilter("salary_currency", event.target.value)}
                />
              </Field>
              <Field label="Source" htmlFor="jobs-source">
                <Select
                  id="jobs-source"
                  value={filters.source_type}
                  onChange={(event) => updateFilter("source_type", event.target.value)}
                >
                  <option value="">Any</option>
                  <option value="manual">Manual entry</option>
                  <option value="url_import">URL import</option>
                </Select>
              </Field>
              <Field label="Saved status" htmlFor="jobs-saved">
                <Select
                  id="jobs-saved"
                  value={filters.saved}
                  onChange={(event) => updateFilter("saved", event.target.value)}
                >
                  <option value="">Any</option>
                  <option value="true">Saved only</option>
                  <option value="false">Not saved</option>
                </Select>
              </Field>
              <Field label="Sort by" htmlFor="jobs-sort">
                <Select
                  id="jobs-sort"
                  value={filters.sort}
                  onChange={(event) => updateFilter("sort", event.target.value)}
                >
                  <option value="newest">Newest first</option>
                  <option value="oldest">Oldest first</option>
                  <option value="company">Company name</option>
                  <option value="title">Job title</option>
                </Select>
              </Field>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit">Apply filters</Button>
              <Button variant="outline" onClick={handleClear}>
                Clear filters
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="jobs-loading" className="text-sm text-slate-500">
              Loading jobs...
            </p>
          </CardContent>
        </Card>
      ) : jobs.length === 0 && !error ? (
        <Card>
          <CardContent>
            <p data-testid="jobs-empty" className="text-sm text-slate-500">
              No jobs match these filters. Add a job manually or import one from a URL.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <Card key={job.id} data-testid={`job-item-${job.id}`}>
              <CardContent className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <Link
                      href={`/jobs/${job.id}`}
                      className="text-base font-semibold text-blue-700 hover:underline"
                    >
                      {job.title}
                    </Link>
                    <p className="text-sm text-slate-700">
                      {job.company_name}
                      {job.job_location ? ` · ${job.job_location}` : ""}
                      {job.country ? ` · ${job.country}` : ""}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <JobStatusBadge status={job.status} />
                    {job.is_saved ? <Badge variant="success">Saved</Badge> : null}
                  </div>
                </div>
                <p className="text-sm text-slate-600">
                  {formatSalary(job)}
                  {job.workplace_type ? ` · ${job.workplace_type}` : ""}
                  {job.employment_type ? ` · ${job.employment_type}` : ""}
                </p>
                <p className="text-xs text-slate-500">
                  Source: {job.source_name ?? "Unknown"}
                  {job.posted_at ? ` · Posted ${formatDateTime(job.posted_at)}` : ""}
                  {` · Discovered ${formatDateTime(job.discovered_at)}`}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {data ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500" data-testid="jobs-pagination-summary">
            Page {data.pages === 0 ? 0 : data.page} of {data.pages} ({data.total} jobs)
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
