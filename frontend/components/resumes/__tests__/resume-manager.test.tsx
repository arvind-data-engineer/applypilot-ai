import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ResumeManagerPage } from "@/components/resumes/resume-manager-page";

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

const emptyResponse = {
  ok: true,
  status: 204,
  json: async () => {
    throw new Error("no content");
  },
} as unknown as Response;

describe("resume manager page", () => {
  it("shows loading then empty state", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([])));
    render(<ResumeManagerPage />);
    expect(screen.getByTestId("resumes-loading")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("resumes-empty")).toBeInTheDocument());
  });

  it("rejects invalid extension", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([])));
    render(<ResumeManagerPage />);
    await waitFor(() => expect(screen.getByTestId("resumes-empty")).toBeInTheDocument());
    const input = screen.getByLabelText("Choose resume file") as HTMLInputElement;
    const file = new File(["x"], "resume.txt", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [file] } });
    expect(await screen.findByText("Only PDF and DOCX files are supported.")).toBeInTheDocument();
  });

  it("rejects oversized file", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([])));
    const user = userEvent.setup();
    render(<ResumeManagerPage />);
    await waitFor(() => expect(screen.getByTestId("resumes-empty")).toBeInTheDocument());
    const input = screen.getByLabelText("Choose resume file");
    const big = new File([new ArrayBuffer(11 * 1024 * 1024)], "big.pdf", { type: "application/pdf" });
    await user.upload(input, big);
    expect(await screen.findByText("The resume exceeds the 10 MB maximum size.")).toBeInTheDocument();
  });

  it("uploads a valid file and lists it", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([]))
      .mockResolvedValueOnce(mockResponse({ id: 5, original_filename: "r.pdf", version_number: 1, extraction_status: "COMPLETED", file_size_bytes: 3, is_active: false, sha256: "abc", file_type: "pdf", mime_type: "application/pdf", uploaded_at: "2024-01-01T00:00:00Z", updated_at: "2024-01-01T00:00:00Z", extracted_at: null, extraction_error: null }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeManagerPage />);
    await waitFor(() => expect(screen.getByTestId("resumes-empty")).toBeInTheDocument());
    const input = screen.getByLabelText("Choose resume file");
    const file = new File(["pdf"], "r.pdf", { type: "application/pdf" });
    await user.upload(input, file);
    await user.click(screen.getByRole("button", { name: /upload resume/i }));
    await waitFor(() => expect(screen.getByText(/Uploaded r.pdf as version 1/)).toBeInTheDocument());
    expect(screen.getByTestId("resume-item-5")).toBeInTheDocument();
  });

  it("sets active resume", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([{ id: 1, original_filename: "r.pdf", version_number: 1, extraction_status: "COMPLETED", file_size_bytes: 3, is_active: false, sha256: "abc", file_type: "pdf", mime_type: "application/pdf", uploaded_at: "2024-01-01T00:00:00Z", updated_at: "2024-01-01T00:00:00Z", extracted_at: null, extraction_error: null }]))
      .mockResolvedValueOnce(mockResponse({ id: 1, original_filename: "r.pdf", version_number: 1, extraction_status: "COMPLETED", file_size_bytes: 3, is_active: true, sha256: "abc", file_type: "pdf", mime_type: "application/pdf", uploaded_at: "2024-01-01T00:00:00Z", updated_at: "2024-01-01T00:00:00Z", extracted_at: null, extraction_error: null }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeManagerPage />);
    await waitFor(() => expect(screen.getByTestId("resume-item-1")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /set active/i }));
    await waitFor(() => expect(screen.getByText(/is now the active resume/)).toBeInTheDocument());
  });

  it("deletes after confirm", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([{ id: 1, original_filename: "r.pdf", version_number: 1, extraction_status: "COMPLETED", file_size_bytes: 3, is_active: false, sha256: "abc", file_type: "pdf", mime_type: "application/pdf", uploaded_at: "2024-01-01T00:00:00Z", updated_at: "2024-01-01T00:00:00Z", extracted_at: null, extraction_error: null }]))
      .mockResolvedValueOnce(emptyResponse);
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeManagerPage />);
    await waitFor(() => expect(screen.getByTestId("resume-item-1")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /delete/i }));
    await user.click(screen.getByRole("button", { name: /confirm delete/i }));
    await waitFor(() => expect(screen.getByText("Resume deleted.")).toBeInTheDocument());
  });

  it("shows upload error from backend", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([]))
      .mockResolvedValueOnce(mockResponse({ error: { code: "invalid_file_content", message: "Bad content" } }, 400));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ResumeManagerPage />);
    await waitFor(() => expect(screen.getByTestId("resumes-empty")).toBeInTheDocument());
    const input = screen.getByLabelText("Choose resume file");
    const file = new File(["x"], "r.pdf", { type: "application/pdf" });
    await user.upload(input, file);
    await user.click(screen.getByRole("button", { name: /upload resume/i }));
    await waitFor(() => expect(screen.getByText("Bad content")).toBeInTheDocument());
  });
});