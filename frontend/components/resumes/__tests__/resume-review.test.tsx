import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ResumeReviewPage } from "@/components/resumes/resume-review-page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/resume-manager",
}));

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const baseResume = {
  id: 1,
  original_filename: "r.pdf",
  file_type: "pdf",
  mime_type: "application/pdf",
  file_size_bytes: 3,
  sha256: "abc",
  version_number: 1,
  is_active: false,
  extraction_status: "COMPLETED",
  extraction_error: null,
  extracted_at: "2024-01-01T00:00:00Z",
  uploaded_at: "2024-01-01T00:00:00Z",
  updated_at: "2024-01-01T00:00:00Z",
};

const baseExtraction = {
  resume_id: 1,
  status: "COMPLETED",
  extractor: "pymupdf",
  extracted_text: "Hello world",
  error_message: null,
  extracted_at: "2024-01-01T00:00:00Z",
  items: [
    {
      id: 10,
      item_type: "profile_field",
      field_name: "full_name",
      label: "Full name",
      suggested_value: { value: "Ada" },
      reviewed_value: null,
      evidence: "Ada",
      status: "suggested",
      existing_value: null,
      has_conflict: false,
    },
    {
      id: 11,
      item_type: "skill",
      field_name: null,
      label: "Skill: Python",
      suggested_value: { name: "Python", category: "programming_languages" },
      reviewed_value: null,
      evidence: "Python",
      status: "suggested",
      existing_value: "Python",
      has_conflict: true,
    },
  ],
};

describe("resume review page", () => {
  it("shows loading state", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<ResumeReviewPage resumeId={1} />);
    expect(screen.getByTestId("review-loading")).toBeInTheDocument();
  });

  it("shows load error when resume missing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(mockResponse({ error: { code: "not_found", message: "Missing resume" } }, 404)),
    );
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByText("Missing resume")).toBeInTheDocument());
  });

  it("renders extraction items and conflicts", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(baseResume))
      .mockResolvedValueOnce(mockResponse(baseExtraction));
    vi.stubGlobal("fetch", fetchMock);
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByTestId("extraction-item-10")).toBeInTheDocument());
    expect(screen.getByTestId("extraction-item-11")).toBeInTheDocument();
    expect(screen.getByText("Conflict with profile")).toBeInTheDocument();
    expect(screen.getByTestId("extracted-text")).toHaveTextContent("Hello world");
  });

  it("shows empty suggestions message when none", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(baseResume))
      .mockResolvedValueOnce(mockResponse({ ...baseExtraction, items: [] }));
    vi.stubGlobal("fetch", fetchMock);
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByTestId("review-empty")).toBeInTheDocument());
  });

  it("confirms selected item and shows applied count", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(baseResume))
      .mockResolvedValueOnce(mockResponse(baseExtraction))
      .mockResolvedValueOnce(mockResponse({ processed: 1, applied: 1, skipped: [], items: [{ ...baseExtraction.items[0], status: "confirmed" }] }))
      .mockResolvedValueOnce(mockResponse(baseResume));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByTestId("extraction-item-10")).toBeInTheDocument());
    await user.click(screen.getByLabelText("Select Full name"));
    await user.click(screen.getByRole("button", { name: /apply selected to profile/i }));
    await waitFor(() => expect(screen.getByText(/Applied 1 confirmed item/)).toBeInTheDocument());
  });

  it("rejects an item", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(baseResume))
      .mockResolvedValueOnce(mockResponse(baseExtraction))
      .mockResolvedValueOnce(mockResponse({ processed: 1, applied: 0, skipped: [], items: [{ ...baseExtraction.items[0], status: "rejected" }] }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByTestId("extraction-item-10")).toBeInTheDocument());
    await user.click(screen.getAllByRole("button", { name: /reject/i })[0]);
    await waitFor(() => expect(screen.getByText("Suggestion rejected. Your profile was not changed.")).toBeInTheDocument());
  });

  it("re-runs extraction", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(baseResume))
      .mockResolvedValueOnce(mockResponse(baseExtraction))
      .mockResolvedValueOnce(mockResponse({ ...baseExtraction, status: "COMPLETED" }))
      .mockResolvedValueOnce(mockResponse(baseResume));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByTestId("extraction-item-10")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /run extraction again/i }));
    await waitFor(() => expect(screen.getByText("Extraction completed. Review the suggestions below.")).toBeInTheDocument());
  });

  it("shows conflict retry message on 409", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse(baseResume))
      .mockResolvedValueOnce(mockResponse(baseExtraction))
      .mockResolvedValueOnce(mockResponse({ error: { code: "profile_conflict", message: "Conflict with profile." } }, 409));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeReviewPage resumeId={1} />);
    await waitFor(() => expect(screen.getByTestId("extraction-item-11")).toBeInTheDocument());
    await user.click(screen.getByLabelText("Select Skill: Python"));
    await user.click(screen.getByRole("button", { name: /apply selected to profile/i }));
    await waitFor(() => expect(screen.getByText("Conflict with profile.")).toBeInTheDocument());
  });
});