import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AddJobPage } from "@/components/jobs/add-job-page";
import { ImportJobPage } from "@/components/jobs/import-job-page";
import { JobDetailsPage } from "@/components/jobs/job-details-page";
import { JobsPage } from "@/components/jobs/jobs-page";
import { SavedJobsPage } from "@/components/jobs/saved-jobs-page";
import type { ImportPreview, Job, SavedJob } from "@/types/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/jobs",
}));

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as unknown as Response;
}

function makeJob(overrides: Partial<Job> = {}): Job {
  return {
    id: 1,
    title: "Senior Data Engineer",
    company_name: "Acme Corp",
    company_website: "https://acme.example.com",
    company_location: null,
    job_location: "Austin, TX",
    country: "USA",
    employment_type: "full_time",
    workplace_type: "hybrid",
    experience_level: "Senior",
    minimum_experience_years: 4,
    maximum_experience_years: 8,
    salary_min: 120000,
    salary_max: 160000,
    salary_currency: "USD",
    salary_period: "year",
    description: "Build reliable data pipelines.",
    requirements: "Python and SQL",
    responsibilities: "Design pipelines",
    qualifications: "Bachelor degree",
    benefits: "Health insurance",
    application_url: "https://jobs.example.com/1",
    source_id: 1,
    source_name: "Manual Entry",
    source_type: "manual",
    source_job_id: null,
    external_job_id: null,
    posted_at: "2026-12-01T00:00:00Z",
    expires_at: "2027-01-31T00:00:00Z",
    discovered_at: "2026-12-01T10:00:00Z",
    last_seen_at: "2026-12-01T10:00:00Z",
    status: "NEW",
    content_hash: "a".repeat(64),
    is_saved: false,
    saved_at: null,
    notes: null,
    user_status: null,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
    ...overrides,
  };
}

function makeList(jobs: Job[], overrides: Record<string, unknown> = {}) {
  return {
    items: jobs,
    total: jobs.length,
    page: 1,
    page_size: 10,
    pages: jobs.length > 0 ? 1 : 0,
    sort: "newest",
    ...overrides,
  };
}

function makeSavedItem(job: Job, overrides: Partial<SavedJob> = {}): SavedJob {
  return {
    id: 100 + job.id,
    job_id: job.id,
    user_key: "local",
    saved_at: "2026-12-02T10:00:00Z",
    notes: "Referred by Sam",
    user_status: "SAVED",
    created_at: "2026-12-02T10:00:00Z",
    updated_at: "2026-12-02T10:00:00Z",
    job: { ...job, is_saved: true, status: "SAVED", notes: "Referred by Sam", user_status: "SAVED" },
    ...overrides,
  };
}

function makePreview(overrides: Partial<ImportPreview> = {}): ImportPreview {
  return {
    import_id: 42,
    input_url: "https://jobs.example.com/postings/JOB-123",
    source_id: 2,
    source_name: "URL Import",
    source_type: "url_import",
    extraction_method: "json_ld",
    status: "EXTRACTED",
    job: {
      title: "Senior Data Engineer",
      company_name: "Acme Corp",
      job_location: null,
      workplace_type: "remote",
      employment_type: "full_time",
      description: "Build pipelines.",
      external_job_id: "JOB-123",
      source_job_id: "JOB-123",
      application_url: "https://jobs.example.com/postings/JOB-123",
      salary_min: 120000,
      salary_max: 160000,
      salary_currency: "USD",
      salary_period: "year",
    },
    missing_fields: ["job_location"],
    notes: ["No structured JobPosting data was found. Review and complete the fields below."],
    duplicates: [],
    error_code: null,
    error_message: null,
    started_at: "2026-12-31T10:00:00Z",
    completed_at: "2026-12-31T10:00:01Z",
    ...overrides,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("jobs page", () => {
  it("shows loading then job listings with status badges and salary", async () => {
    const jobs = [
      makeJob(),
      makeJob({
        id: 2,
        title: "Data Analyst",
        company_name: "Beta LLC",
        job_location: "Remote",
        status: "SAVED",
        is_saved: true,
        user_status: "SAVED",
      }),
    ];
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse(makeList(jobs))));
    render(<JobsPage />);
    expect(screen.getByTestId("jobs-loading")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("job-item-1")).toBeInTheDocument());
    expect(screen.getByTestId("job-item-1")).toHaveTextContent("Senior Data Engineer");
    expect(screen.getByTestId("job-item-1")).toHaveTextContent("Acme Corp");
    expect(screen.getByTestId("job-item-1")).toHaveTextContent("USD 120,000 – 160,000 per year");
    expect(screen.getByTestId("job-item-2")).toHaveTextContent("Saved");
    expect(screen.getByTestId("jobs-pagination-summary")).toHaveTextContent("Page 1 of 1 (2 jobs)");
  });

  it("sends search, filters and sort to the backend", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(makeList([makeJob()])))
      .mockResolvedValueOnce(mockResponse(makeList([makeJob({ id: 3, title: "Filtered Job" })], { total: 1 })));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<JobsPage />);
    await waitFor(() => expect(screen.getByTestId("job-item-1")).toBeInTheDocument());

    await user.type(screen.getByLabelText("Search job titles"), "data engineer");
    await user.selectOptions(screen.getByLabelText("Workplace type"), "remote");
    await user.selectOptions(screen.getByLabelText("Sort by"), "company");
    await user.selectOptions(screen.getByLabelText("Saved status"), "true");
    await user.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => expect(screen.getByTestId("job-item-3")).toBeInTheDocument());
    const url = String(fetchMock.mock.calls[1][0]);
    expect(url).toContain("q=data+engineer");
    expect(url).toContain("workplace_type=remote");
    expect(url).toContain("sort=company");
    expect(url).toContain("saved=true");
    expect(url).toContain("page=1");
  });

  it("supports pagination and empty results", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockResponse(makeList([makeJob()], { page: 1, pages: 2, total: 11 })),
      )
      .mockResolvedValueOnce(
        mockResponse(makeList([makeJob({ id: 9, title: "Second Page Job" })], { page: 2, pages: 2, total: 11 })),
      );
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<JobsPage />);
    await waitFor(() => expect(screen.getByTestId("jobs-pagination-summary")).toHaveTextContent("Page 1 of 2"));
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Next page" }));
    await waitFor(() => expect(screen.getByTestId("job-item-9")).toBeInTheDocument());
    expect(String(fetchMock.mock.calls[1][0])).toContain("page=2");
    expect(screen.getByTestId("jobs-pagination-summary")).toHaveTextContent("Page 2 of 2");

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse(makeList([]))));
    render(<JobsPage />);
    await waitFor(() => expect(screen.getAllByTestId("jobs-empty").length).toBeGreaterThan(0));
  });

  it("shows API errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ error: { code: "internal_server_error", message: "Server error" } }, 500),
      ),
    );
    render(<JobsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Server error");
  });
});

describe("add job page", () => {
  it("validates required fields and salary ranges before calling the API", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<AddJobPage />);

    await user.click(screen.getByRole("button", { name: "Save job" }));
    expect(await screen.findByText("Job title is required.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("Job title *"), "Data Engineer");
    await user.type(screen.getByLabelText("Company name *"), "Acme Corp");
    await user.type(screen.getByLabelText("Minimum salary"), "200");
    await user.type(screen.getByLabelText("Maximum salary"), "100");
    await user.click(screen.getByRole("button", { name: "Save job" }));
    expect(await screen.findByText("Maximum salary cannot be less than minimum salary.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("creates a manual job and shows a success message", async () => {
    const created = makeJob({ id: 15, title: "Platform Engineer" });
    const fetchMock = vi.fn().mockResolvedValue(mockResponse(created, 201));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<AddJobPage />);

    await user.type(screen.getByLabelText("Job title *"), "Platform Engineer");
    await user.type(screen.getByLabelText("Company name *"), "Acme Corp");
    await user.type(screen.getByLabelText("Job location"), "Austin, TX");
    await user.selectOptions(screen.getByLabelText("Workplace type"), "remote");
    await user.selectOptions(screen.getByLabelText("Employment type"), "full_time");
    await user.type(screen.getByLabelText("Minimum salary"), "120000");
    await user.type(screen.getByLabelText("Maximum salary"), "150000");
    await user.type(screen.getByLabelText("Salary currency"), "usd");
    await user.selectOptions(screen.getByLabelText("Salary period"), "year");
    await user.type(screen.getByLabelText("Application URL"), "https://jobs.example.com/15");
    await user.type(screen.getByLabelText("Description"), "Build the platform.");
    await user.click(screen.getByRole("button", { name: "Save job" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Job saved.");
    expect(screen.getByRole("link", { name: "View job" })).toHaveAttribute("href", "/jobs/15");
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/jobs");
    expect(init.method).toBe("POST");
    const body = JSON.parse(String(init.body));
    expect(body).toMatchObject({
      title: "Platform Engineer",
      company_name: "Acme Corp",
      job_location: "Austin, TX",
      workplace_type: "remote",
      employment_type: "full_time",
      salary_min: 120000,
      salary_max: 150000,
      salary_currency: "USD",
      salary_period: "year",
      application_url: "https://jobs.example.com/15",
    });
  }, 20000);

  it("shows duplicate candidates and allows explicit override", async () => {
    const duplicate = {
      error: {
        code: "duplicate_job",
        message: "A duplicate or likely duplicate job already exists.",
        details: {
          duplicates: [
            {
              job_id: 1,
              title: "Data Engineer",
              company_name: "Acme Corp",
              job_location: "Austin, TX",
              application_url: null,
              source_id: 1,
              source_name: "Manual Entry",
              source_type: "manual",
              reasons: ["same_company_title_location"],
            },
          ],
        },
      },
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(duplicate, 409))
      .mockResolvedValueOnce(mockResponse(makeJob({ id: 2, title: "Data Engineer" }), 201));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<AddJobPage />);

    await user.type(screen.getByLabelText("Job title *"), "Data Engineer");
    await user.type(screen.getByLabelText("Company name *"), "Acme Corp");
    await user.click(screen.getByRole("button", { name: "Save job" }));

    const duplicatesBox = await screen.findByTestId("duplicate-candidates");
    expect(duplicatesBox).toHaveTextContent("Possible duplicate jobs found (1)");
    expect(duplicatesBox).toHaveTextContent("Same company, title and location");
    await user.click(screen.getByRole("button", { name: "Save as new job anyway" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Job saved."));
    expect(String(fetchMock.mock.calls[1][0])).toContain("allow_duplicate=true");
  });
});

describe("import job page", () => {
  it("previews an extracted URL, allows edits and confirms the import", async () => {
    const preview = makePreview();
    const confirmedJob = makeJob({ id: 21, title: "Senior Data Engineer (Edited)", source_name: "URL Import", source_type: "url_import" });
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(preview))
      .mockResolvedValueOnce(mockResponse({ job: confirmedJob, import_record: { id: 42, status: "IMPORTED" }, merged: false }, 201));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ImportJobPage />);

    await user.type(screen.getByLabelText("Job posting URL"), "https://jobs.example.com/postings/JOB-123");
    await user.click(screen.getByRole("button", { name: "Preview import" }));

    await waitFor(() => expect(screen.getByTestId("import-preview")).toBeInTheDocument());
    expect(screen.getByTestId("import-original-url")).toHaveTextContent(
      "https://jobs.example.com/postings/JOB-123",
    );
    expect(screen.getByTestId("import-status")).toHaveTextContent("EXTRACTED");
    expect(screen.getByTestId("import-missing-fields")).toHaveTextContent("Job location");
    expect(screen.getByLabelText("Job title *")).toHaveValue("Senior Data Engineer");
    expect(screen.getByLabelText("Application URL")).toHaveValue(
      "https://jobs.example.com/postings/JOB-123",
    );

    const titleInput = screen.getByLabelText("Job title *");
    await user.clear(titleInput);
    await user.type(titleInput, "Senior Data Engineer (Edited)");
    await user.click(screen.getByRole("button", { name: "Confirm import" }));

    await waitFor(() => expect(screen.getByText(/Import confirmed and job saved/)).toBeInTheDocument());
    expect(screen.getByRole("link", { name: "View job" })).toHaveAttribute("href", "/jobs/21");
    const [url, init] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(url).toContain("/jobs/import/confirm");
    const body = JSON.parse(String(init.body));
    expect(body.import_id).toBe(42);
    expect(body.job.title).toBe("Senior Data Engineer (Edited)");
    expect(body.job.external_job_id).toBe("JOB-123");
  });

  it("shows import errors and a manual-entry fallback link", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse(
          { error: { code: "blocked_address", message: "This address is not allowed." } },
          400,
        ),
      ),
    );
    const user = userEvent.setup();
    render(<ImportJobPage />);
    await user.type(screen.getByLabelText("Job posting URL"), "http://127.0.0.1/jobs");
    await user.click(screen.getByRole("button", { name: "Preview import" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This address is not allowed.");
    expect(screen.getByRole("link", { name: "enter the job manually" })).toHaveAttribute(
      "href",
      "/jobs/add",
    );
  });

  it("handles duplicate candidates on confirm and supports explicit new job", async () => {
    const preview = makePreview({
      duplicates: [
        {
          job_id: 1,
          title: "Senior Data Engineer",
          company_name: "Acme Corp",
          job_location: "Austin, TX",
          application_url: "https://jobs.example.com/postings/JOB-123",
          source_id: 1,
          source_name: "Manual Entry",
          source_type: "manual",
          reasons: ["same_application_url"],
        },
      ],
    });
    const duplicateError = {
      error: {
        code: "duplicate_job",
        message: "A duplicate or likely duplicate job already exists.",
        details: { duplicates: preview.duplicates },
      },
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(preview))
      .mockResolvedValueOnce(mockResponse(duplicateError, 409))
      .mockResolvedValueOnce(mockResponse({ job: makeJob({ id: 33 }), import_record: { id: 42 }, merged: false }, 201));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ImportJobPage />);

    await user.type(screen.getByLabelText("Job posting URL"), "https://jobs.example.com/postings/JOB-123");
    await user.click(screen.getByRole("button", { name: "Preview import" }));
    await waitFor(() => expect(screen.getByTestId("duplicate-candidates")).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Confirm import" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/duplicate/i);
    await user.click(screen.getByRole("button", { name: "Confirm as new job anyway" }));
    await waitFor(() => expect(screen.getByText(/Import confirmed and job saved/)).toBeInTheDocument());
    const body = JSON.parse(String((fetchMock.mock.calls[2] as [string, RequestInit])[1].body));
    expect(body.allow_duplicate).toBe(true);
  });

  it("merges an imported job into an existing duplicate", async () => {
    const preview = makePreview({
      duplicates: [
        {
          job_id: 1,
          title: "Senior Data Engineer",
          company_name: "Acme Corp",
          job_location: "Austin, TX",
          application_url: "https://jobs.example.com/postings/JOB-123",
          source_id: 1,
          source_name: "Manual Entry",
          source_type: "manual",
          reasons: ["same_application_url"],
        },
      ],
    });
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(preview))
      .mockResolvedValueOnce(mockResponse({ job: makeJob({ id: 1 }), import_record: { id: 42 }, merged: true }, 201));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ImportJobPage />);
    await user.type(screen.getByLabelText("Job posting URL"), "https://jobs.example.com/postings/JOB-123");
    await user.click(screen.getByRole("button", { name: "Preview import" }));
    await waitFor(() => expect(screen.getByTestId("duplicate-candidates")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Merge into this job" }));
    await waitFor(() => expect(screen.getByText(/Import confirmed and job saved/)).toBeInTheDocument());
    const body = JSON.parse(String((fetchMock.mock.calls[1] as [string, RequestInit])[1].body));
    expect(body.merge_into_job_id).toBe(1);
  });
});

describe("job details page", () => {
  it("shows job details and supports save, status and notes changes", async () => {
    const job = makeJob();
    const savedJob = { ...job, status: "SAVED", is_saved: true, user_status: "SAVED" };
    const updatedStatus = { ...savedJob, status: "REVIEW_LATER", user_status: "REVIEW_LATER" };
    const notedJob = { ...updatedStatus, notes: "Follow up on Friday." };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(job))
      .mockResolvedValueOnce(mockResponse({ ...makeSavedItem(job), job: savedJob }, 201))
      .mockResolvedValueOnce(mockResponse(updatedStatus))
      .mockResolvedValueOnce(mockResponse(notedJob));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<JobDetailsPage jobId={1} />);

    await waitFor(() => expect(screen.getByTestId("job-title")).toHaveTextContent("Senior Data Engineer"));
    expect(screen.getByTestId("job-description")).toHaveTextContent("Build reliable data pipelines.");
    expect(screen.getByTestId("job-requirements")).toHaveTextContent("Python and SQL");
    expect(screen.getByTestId("job-salary")).toHaveTextContent("USD 120,000 – 160,000 per year");
    expect(screen.getByTestId("job-source")).toHaveTextContent("Manual Entry (manual)");
    expect(screen.getByRole("link", { name: "https://jobs.example.com/1" })).toHaveAttribute(
      "href",
      "https://jobs.example.com/1",
    );

    await user.click(screen.getByRole("button", { name: "Save job" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Job saved.");
    expect(screen.getByRole("button", { name: "Remove saved job" })).toBeInTheDocument();
    expect(fetchMock.mock.calls[1][1]).toMatchObject({ method: "POST" });

    const statusSelect = screen.getByLabelText("Status");
    await user.selectOptions(statusSelect, "REVIEW_LATER");
    await user.click(screen.getByRole("button", { name: "Update status" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Status updated."));
    expect(JSON.parse(String((fetchMock.mock.calls[2] as [string, RequestInit])[1].body))).toEqual({
      status: "REVIEW_LATER",
    });
    expect(screen.getByTestId("job-status")).toHaveTextContent("Review later");

    await user.type(screen.getByLabelText("Private notes"), "Follow up on Friday.");
    await user.click(screen.getByRole("button", { name: "Save notes" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Notes saved."));
    expect(JSON.parse(String((fetchMock.mock.calls[3] as [string, RequestInit])[1].body))).toEqual({
      notes: "Follow up on Friday.",
    });

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 204, json: async () => { throw new Error("empty"); } } as unknown as Response));
    await user.click(screen.getByRole("button", { name: "Remove saved job" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Job removed from saved jobs."));
    expect(screen.getByRole("button", { name: "Save job" })).toBeInTheDocument();
  });

  it("shows a load error for missing jobs", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ error: { code: "job_not_found", message: "Job not found." } }, 404),
      ),
    );
    render(<JobDetailsPage jobId={999} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Job not found.");
    expect(screen.getByRole("link", { name: "Back to jobs" })).toHaveAttribute("href", "/jobs");
  });
});

describe("saved jobs page", () => {
  it("lists saved jobs, filters by status and search, and edits notes and status", async () => {
    const job = makeJob();
    const item = makeSavedItem(job);
    const listResponse = { items: [item], total: 1, page: 1, page_size: 10, pages: 1 };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(listResponse))
      .mockResolvedValueOnce(mockResponse(listResponse))
      .mockResolvedValueOnce(mockResponse({ ...job, notes: "Updated note", status: "SAVED", user_status: "SAVED", is_saved: true }))
      .mockResolvedValueOnce(mockResponse({ ...job, status: "ARCHIVED", user_status: "ARCHIVED", is_saved: true, notes: "Referred by Sam" }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => { throw new Error("empty"); } } as unknown as Response)
      .mockResolvedValueOnce(mockResponse({ items: [], total: 0, page: 1, page_size: 10, pages: 0 }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<SavedJobsPage />);

    await waitFor(() => expect(screen.getByTestId("saved-job-1")).toBeInTheDocument());
    expect(screen.getByTestId("saved-job-1")).toHaveTextContent("Senior Data Engineer");
    expect(screen.getByLabelText("Private notes for Senior Data Engineer")).toHaveValue("Referred by Sam");

    await user.type(screen.getByLabelText("Search saved jobs"), "data");
    await user.selectOptions(screen.getByLabelText("Filter by status"), "SAVED");
    await user.click(screen.getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(2));
    const filterUrl = String(fetchMock.mock.calls[1][0]);
    expect(filterUrl).toContain("q=data");
    expect(filterUrl).toContain("status=SAVED");

    const card = screen.getByTestId("saved-job-1");
    const notesInput = within(card).getByLabelText("Private notes for Senior Data Engineer");
    await user.clear(notesInput);
    await user.type(notesInput, "Updated note");
    await user.click(within(card).getByRole("button", { name: "Save notes" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Notes saved."));
    expect(JSON.parse(String((fetchMock.mock.calls[2] as [string, RequestInit])[1].body))).toEqual({
      notes: "Updated note",
    });

    await user.selectOptions(
      within(card).getByLabelText("Status for Senior Data Engineer"),
      "ARCHIVED",
    );
    await user.click(within(card).getByRole("button", { name: "Update status" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Status updated."));
    expect(JSON.parse(String((fetchMock.mock.calls[3] as [string, RequestInit])[1].body))).toEqual({
      status: "ARCHIVED",
    });

    await user.click(within(card).getByRole("button", { name: "Remove saved job" }));
    await waitFor(() => expect(screen.getByTestId("saved-jobs-empty")).toBeInTheDocument());
    expect(fetchMock.mock.calls[4][1]).toMatchObject({ method: "DELETE" });
  });

  it("shows API errors and empty state", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ items: [], total: 0, page: 1, page_size: 10, pages: 0 })));
    render(<SavedJobsPage />);
    await waitFor(() => expect(screen.getByTestId("saved-jobs-empty")).toBeInTheDocument());

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ error: { code: "internal_server_error", message: "Server error" } }, 500),
      ),
    );
    render(<SavedJobsPage />);
    await waitFor(() => expect(screen.getAllByRole("alert").length).toBeGreaterThan(0));
  });
});
