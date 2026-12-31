import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ExperiencePage } from "@/components/profile/experience-page";
import { EducationPage } from "@/components/profile/education-page";
import { SkillsPage } from "@/components/profile/skills-page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/profile",
}));

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe("experience page", () => {
  it("shows loading then empty state", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([])));
    render(<ExperiencePage />);
    expect(screen.getByTestId("experience-loading")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("experience-empty")).toBeInTheDocument());
  });

  it("creates an experience", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([]))
      .mockResolvedValueOnce(mockResponse({ id: 7, company_name: "Acme", job_title: "Eng", start_date: "2024-01-01", is_current: false, technologies: [] }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ExperiencePage />);
    await waitFor(() => expect(screen.getByTestId("experience-empty")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /add experience/i }));
    await user.type(screen.getByLabelText("Company name"), "Acme");
    await user.type(screen.getByLabelText("Job title"), "Eng");
    await user.type(screen.getByLabelText("Start date"), "2024-01-01");
    await user.click(screen.getByRole("button", { name: /add record/i }));
    await waitFor(() => expect(screen.getByText("Employment record added.")).toBeInTheDocument());
    expect(screen.getByTestId("experience-item-7")).toBeInTheDocument();
  });

  it("shows validation error when company missing", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse([])));
    const user = userEvent.setup();
    render(<ExperiencePage />);
    await waitFor(() => expect(screen.getByTestId("experience-empty")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /add experience/i }));
    await user.click(screen.getByRole("button", { name: /add record/i }));
    expect(await screen.findByText("Company name is required.")).toBeInTheDocument();
  });

  it("shows load error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ error: { code: "x", message: "Nope" } }, 500)));
    render(<ExperiencePage />);
    await waitFor(() => expect(screen.getByText("Nope")).toBeInTheDocument());
  });

  it("deletes after confirm", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([{ id: 1, company_name: "Acme", job_title: "Eng", start_date: "2024-01-01", is_current: false, technologies: [] }]))
      .mockResolvedValueOnce(mockResponse(null, 204));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ExperiencePage />);
    await waitFor(() => expect(screen.getByTestId("experience-item-1")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /delete/i }));
    await user.click(screen.getByRole("button", { name: /confirm delete/i }));
    await waitFor(() => expect(screen.getByText("Employment record deleted.")).toBeInTheDocument());
  });
});

describe("education page", () => {
  it("shows empty state and creates incomplete record", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([]))
      .mockResolvedValueOnce(mockResponse({ id: 3, institution_name: "Uni", degree: null, start_date: null, end_date: null, is_current: false }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<EducationPage />);
    await waitFor(() => expect(screen.getByTestId("education-empty")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /add education/i }));
    await user.type(screen.getByLabelText("Institution name"), "Uni");
    await user.click(screen.getByRole("button", { name: /add record/i }));
    await waitFor(() => expect(screen.getByText("Education record added.")).toBeInTheDocument());
  });

  it("shows load error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse({ error: { code: "x", message: "Bad" } }, 500)));
    render(<EducationPage />);
    await waitFor(() => expect(screen.getByText("Bad")).toBeInTheDocument());
  });
});

describe("skills page", () => {
  it("shows empty state and creates a skill", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([]))
      .mockResolvedValueOnce(mockResponse({ id: 4, name: "Python", category: "programming_languages", proficiency_level: null, years_of_experience: null }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<SkillsPage />);
    await waitFor(() => expect(screen.getByTestId("skills-empty")).toBeInTheDocument());
    const openButtons = screen.getAllByRole("button", { name: /add skill/i });
    await user.click(openButtons[0]);
    await user.type(screen.getByLabelText("Skill name"), "Python");
    const submitButtons = screen.getAllByRole("button", { name: /add skill/i });
    await user.click(submitButtons[submitButtons.length - 1]);
    await waitFor(() => expect(screen.getByText("Skill added.")).toBeInTheDocument());
  });

  it("shows duplicate error from backend", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockResponse([]))
      .mockResolvedValueOnce(mockResponse({ error: { code: "duplicate_skill", message: "Skill already exists." } }, 409));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<SkillsPage />);
    await waitFor(() => expect(screen.getByTestId("skills-empty")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /add skill/i }));
    await user.type(screen.getByLabelText("Skill name"), "Python");
    const buttons = screen.getAllByRole("button", { name: /add skill/i });
    await user.click(buttons[buttons.length - 1]);
    await waitFor(() => expect(screen.getByText("Skill already exists.")).toBeInTheDocument());
  });

  it("shows loading state", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<SkillsPage />);
    expect(screen.getByTestId("skills-loading")).toBeInTheDocument();
  });
});