import { afterEach, describe, expect, it, vi } from "vitest";

import {
  activateResume,
  confirmExtraction,
  createExperience,
  createSkill,
  deleteResume,
  extractResume,
  getExtraction,
  getProfile,
  getResume,
  listResumes,
  listSkills,
  updateEducation,
  updateProfile,
  uploadResume,
} from "@/lib/api-client";

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const emptyResponse = {
  ok: true,
  status: 204,
  json: async () => {
    throw new Error("no content");
  },
} as unknown as Response;

afterEach(() => {
  vi.useRealTimers();
});

describe("phase 2 api client", () => {
  it("throws profile_not_found for a missing profile", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse(
          { error: { code: "profile_not_found", message: "Profile not found." } },
          404,
        ),
      ),
    );
    await expect(getProfile()).rejects.toMatchObject({
      status: 404,
      code: "profile_not_found",
    });
  });

  it("updates a profile with a JSON body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockResponse({ id: 1, full_name: "Ada", email: null }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const result = await updateProfile({ full_name: "Ada" });
    expect(result).toMatchObject({ full_name: "Ada" });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/profile",
      expect.objectContaining({ method: "PUT" }),
    );
  });

  it("creates an experience", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(mockResponse({ id: 5, company_name: "Acme" })),
    );
    const result = await createExperience({
      company_name: "Acme",
      job_title: "Engineer",
      start_date: "2024-01-01",
    });
    expect(result.id).toBe(5);
  });

  it("updates education", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(mockResponse({ id: 2, institution_name: "Uni" })),
    );
    const result = await updateEducation(2, { degree: "MS" });
    expect(result.id).toBe(2);
  });

  it("creates a skill", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(mockResponse({ id: 3, name: "Python" })),
    );
    const result = await createSkill({ name: "Python", category: "programming_languages" });
    expect(result.name).toBe("Python");
  });

  it("lists skills", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([{ id: 1, name: "Go" }])));
    const result = await listSkills();
    expect(result).toHaveLength(1);
  });

  it("uploads a resume using FormData", async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ id: 9, original_filename: "r.pdf" }));
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["x"], "r.pdf", { type: "application/pdf" });
    const result = await uploadResume(file);
    expect(result.id).toBe(9);
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.body).toBeInstanceOf(FormData);
  });

  it("lists, gets and deletes resumes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([{ id: 1 }])));
    expect(await listResumes()).toHaveLength(1);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ id: 1 })));
    expect(await getResume(1)).toMatchObject({ id: 1 });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(emptyResponse));
    await expect(deleteResume(1)).resolves.toBeNull();
  });

  it("activates and extracts a resume", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ id: 1, is_active: true })));
    expect(await activateResume(1)).toMatchObject({ is_active: true });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ resume_id: 1, status: "COMPLETED" })));
    expect(await extractResume(1)).toMatchObject({ status: "COMPLETED" });
  });

  it("gets extraction and confirms items", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(mockResponse({ resume_id: 1, status: "COMPLETED", items: [] })),
    );
    expect(await getExtraction(1)).toMatchObject({ resume_id: 1 });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(mockResponse({ processed: 1, applied: 1, skipped: [], items: [] })),
    );
    const result = await confirmExtraction(1, [{ item_id: 2, action: "confirm" }]);
    expect(result.applied).toBe(1);
  });

  it("propagates conflict details on 409", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse(
          {
            error: {
              code: "profile_conflict",
              message: "Conflict.",
              details: { field: "email" },
            },
          },
          409,
        ),
      ),
    );
    await expect(
      confirmExtraction(1, [{ item_id: 2, action: "confirm", overwrite_existing: false }]),
    ).rejects.toMatchObject({ status: 409, code: "profile_conflict", details: { field: "email" } });
  });

  it("handles network failures for phase 2 calls", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("boom")));
    await expect(getProfile()).rejects.toMatchObject({ code: "network_error" });
  });
});