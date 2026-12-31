import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ProfilePage } from "@/components/profile/profile-page";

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

describe("profile page", () => {
  it("shows loading state", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<ProfilePage />);
    expect(screen.getByTestId("profile-loading")).toBeInTheDocument();
  });

  it("shows empty create state when profile is not found", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ error: { code: "profile_not_found", message: "Profile not found." } }, 404),
      ),
    );
    render(<ProfilePage />);
    await waitFor(() => expect(screen.getByTestId("profile-empty")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: /create profile/i })).toBeInTheDocument();
  });

  it("renders an existing profile", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ id: 1, full_name: "Ada Lovelace", email: "ada@example.com" }),
      ),
    );
    render(<ProfilePage />);
    await waitFor(() => expect(screen.getByDisplayValue("Ada Lovelace")).toBeInTheDocument());
    expect(screen.getByDisplayValue("ada@example.com")).toBeInTheDocument();
    expect(screen.getByText("Saved profile")).toBeInTheDocument();
  });

  it("shows an error when loading fails for another reason", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ error: { code: "server_error", message: "Boom" } }, 500),
      ),
    );
    render(<ProfilePage />);
    await waitFor(() => expect(screen.getByText("Boom")).toBeInTheDocument());
  });

  it("validates email before saving", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse({ error: { code: "profile_not_found", message: "Profile not found." } }, 404),
      ),
    );
    const user = userEvent.setup();
    render(<ProfilePage />);
    await waitFor(() => expect(screen.getByTestId("profile-empty")).toBeInTheDocument());
    await user.type(screen.getByLabelText("Email"), "not-an-email");
    await user.click(screen.getByRole("button", { name: /create profile/i }));
    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
  });

  it("saves a profile and shows success", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockResponse({ error: { code: "profile_not_found", message: "Profile not found." } }, 404),
      )
      .mockResolvedValueOnce(mockResponse({ id: 1, full_name: "Ada" }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ProfilePage />);
    await waitFor(() => expect(screen.getByTestId("profile-empty")).toBeInTheDocument());
    await user.type(screen.getByLabelText("Full name"), "Ada");
    await user.click(screen.getByRole("button", { name: /create profile/i }));
    await waitFor(() => expect(screen.getByText("Profile saved.")).toBeInTheDocument());
  });

  it("shows save error", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockResponse({ error: { code: "profile_not_found", message: "Profile not found." } }, 404),
      )
      .mockResolvedValueOnce(
        mockResponse({ error: { code: "validation_error", message: "Bad data" } }, 400),
      );
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<ProfilePage />);
    await waitFor(() => expect(screen.getByTestId("profile-empty")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /create profile/i }));
    await waitFor(() => expect(screen.getByText("Bad data")).toBeInTheDocument());
  });
});