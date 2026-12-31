import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  confirmJobImport,
  createJob,
  deleteJob,
  getJob,
  getJobImport,
  listJobImports,
  listJobs,
  listSavedJobs,
  previewJobImport,
  removeSavedJob,
  saveJob,
  updateJob,
  updateJobNotes,
  updateJobStatus,
} from "@/lib/api-client";

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as unknown as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("phase 3 api client", () => {
  it("builds job search query parameters and skips empty values", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockResponse({ items: [], total: 0, page: 2, page_size: 10, pages: 0, sort: "company" }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const result = await listJobs({
      q: "data engineer",
      company: "Acme",
      workplace_type: "remote",
      min_salary: 100000,
      salary_currency: "",
      saved: true,
      sort: "company",
      page: 2,
      page_size: 10,
    });
    expect(result.page).toBe(2);
    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("/jobs?");
    expect(url).toContain("q=data+engineer");
    expect(url).toContain("company=Acme");
    expect(url).toContain("workplace_type=remote");
    expect(url).toContain("min_salary=100000");
    expect(url).toContain("saved=true");
    expect(url).toContain("sort=company");
    expect(url).toContain("page=2");
    expect(url).not.toContain("salary_currency");
  });

  it("creates jobs and supports explicit duplicate override", async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ id: 7, title: "Engineer" }, 201));
    vi.stubGlobal("fetch", fetchMock);
    const result = await createJob({ title: "Engineer", company_name: "Acme" });
    expect(result.id).toBe(7);
    expect(String(fetchMock.mock.calls[0][0])).toBe(
      "http://127.0.0.1:8000/api/v1/jobs",
    );
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "POST" });

    await createJob({ title: "Engineer", company_name: "Acme" }, true);
    expect(String(fetchMock.mock.calls[1][0])).toBe(
      "http://127.0.0.1:8000/api/v1/jobs?allow_duplicate=true",
    );
  });

  it("gets, updates and deletes a job", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ id: 3, title: "Job" })));
    expect(await getJob(3)).toMatchObject({ id: 3 });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ id: 3, title: "Updated" })));
    expect(await updateJob(3, { title: "Updated" })).toMatchObject({ title: "Updated" });
    const noContent = { ok: true, status: 204, json: async () => { throw new Error("empty"); } } as unknown as Response;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(noContent));
    await expect(deleteJob(3)).resolves.toBeNull();
  });

  it("previews and confirms URL imports and lists import records", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockResponse({ import_id: 11, status: "EXTRACTED", missing_fields: [], notes: [], duplicates: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const preview = await previewJobImport("https://jobs.example.com/1");
    expect(preview.import_id).toBe(11);
    expect(String(fetchMock.mock.calls[0][0])).toContain("/jobs/import/preview");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "POST" });

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ job: { id: 9 }, merged: false }, 201)));
    const confirmed = await confirmJobImport({
      import_id: 11,
      job: { title: "Engineer", company_name: "Acme" },
      allow_duplicate: true,
    });
    expect(confirmed.job.id).toBe(9);

    const listFetch = vi.fn().mockResolvedValue(mockResponse({ items: [], total: 0, page: 1, page_size: 20, pages: 0 }));
    vi.stubGlobal("fetch", listFetch);
    await listJobImports({ status: "FAILED", page: 1, page_size: 20 });
    expect(String(listFetch.mock.calls[0][0])).toContain("status=FAILED");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ id: 11, status: "FAILED" })));
    expect(await getJobImport(11)).toMatchObject({ status: "FAILED" });
  });

  it("saves, removes and tracks jobs with status and notes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ id: 1, job_id: 5 }, 201)));
    expect(await saveJob(5)).toMatchObject({ job_id: 5 });
    const noContent = { ok: true, status: 204, json: async () => { throw new Error("empty"); } } as unknown as Response;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(noContent));
    await expect(removeSavedJob(5)).resolves.toBeNull();

    const statusFetch = vi.fn().mockResolvedValue(mockResponse({ id: 5, status: "REVIEW_LATER" }));
    vi.stubGlobal("fetch", statusFetch);
    expect(await updateJobStatus(5, "REVIEW_LATER")).toMatchObject({ status: "REVIEW_LATER" });
    expect(String(statusFetch.mock.calls[0][0])).toContain("/jobs/5/status");

    const notesFetch = vi.fn().mockResolvedValue(mockResponse({ id: 5, notes: "Follow up" }));
    vi.stubGlobal("fetch", notesFetch);
    expect(await updateJobNotes(5, "Follow up")).toMatchObject({ notes: "Follow up" });
    expect(String(notesFetch.mock.calls[0][0])).toContain("/jobs/5/notes");
  });

  it("lists saved jobs with filters and propagates duplicate details", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockResponse({ items: [], total: 0, page: 1, page_size: 20, pages: 0 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await listSavedJobs({ status: "SAVED", q: "data", page: 1, page_size: 20 });
    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("/saved-jobs?");
    expect(url).toContain("status=SAVED");
    expect(url).toContain("q=data");

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse(
          {
            error: {
              code: "duplicate_job",
              message: "Duplicate.",
              details: { duplicates: [{ job_id: 1 }] },
            },
          },
          409,
        ),
      ),
    );
    await expect(
      createJob({ title: "Engineer", company_name: "Acme" }),
    ).rejects.toMatchObject({
      status: 409,
      code: "duplicate_job",
      details: { duplicates: [{ job_id: 1 }] },
    });
    const error = new ApiError("Duplicate.", 409, "duplicate_job", { duplicates: [] });
    expect(error.code).toBe("duplicate_job");
  });
});
