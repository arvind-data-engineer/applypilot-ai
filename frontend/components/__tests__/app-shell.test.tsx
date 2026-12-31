import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/app-shell";
import { Dashboard } from "@/components/dashboard";
import { NAV_ITEMS } from "@/components/sidebar";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const healthPayload = {
  status: "ok",
  service: "ApplyPilot AI",
  version: "0.1.0",
  environment: "development",
  api_version: "v1",
};

const readyPayload = {
  status: "ready",
  checks: {
    postgres: { status: "ok" },
    redis: { status: "ok" },
  },
};

function mockHealthyBackend() {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) =>
      Promise.resolve(
        mockResponse(
          String(url).endsWith("/health/ready") ? readyPayload : healthPayload,
        ),
      ),
    ),
  );
}

describe("application shell", () => {
  it("renders the shell, logo, version and main content", async () => {
    mockHealthyBackend();
    render(
      <AppShell>
        <div>Page content</div>
      </AppShell>,
    );

    expect(screen.getByRole("link", { name: /ApplyPilot AI/i })).toBeInTheDocument();
    expect(screen.getByTestId("app-version")).toHaveTextContent("v0.1.0");
    expect(screen.getByText("Page content")).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByTestId("connection-indicator")).toHaveAttribute(
        "data-state",
        "connected",
      ),
    );
  });

  it("renders all sidebar navigation entries", async () => {
    mockHealthyBackend();
    render(
      <AppShell>
        <div>Page content</div>
      </AppShell>,
    );

    const expectedTitles = [
      "Dashboard",
      "Job Discovery",
      "Resume Manager",
      "Job Matching",
      "Applications",
      "Approval Center",
      "Analytics",
      "Settings",
    ];
    expect(NAV_ITEMS.map((item) => item.title)).toEqual(expectedTitles);

    for (const title of expectedTitles) {
      expect(screen.getByRole("link", { name: title })).toBeInTheDocument();
    }
  });

  it("opens and closes mobile navigation", async () => {
    mockHealthyBackend();
    const user = userEvent.setup();
    render(
      <AppShell>
        <div>Page content</div>
      </AppShell>,
    );

    const sidebar = screen.getByTestId("sidebar");
    expect(sidebar).toHaveAttribute("data-open", "closed");
    expect(sidebar.className).toContain("-translate-x-full");
    expect(sidebar.className).toContain("lg:translate-x-0");

    await user.click(screen.getByRole("button", { name: "Open navigation" }));
    expect(sidebar).toHaveAttribute("data-open", "open");
    expect(sidebar.className).toContain("translate-x-0");
    expect(screen.getByTestId("sidebar-backdrop")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Close navigation" }));
    expect(sidebar).toHaveAttribute("data-open", "closed");
    expect(screen.queryByTestId("sidebar-backdrop")).not.toBeInTheDocument();
  });

  it("keeps the responsive content layout offset on large screens", async () => {
    mockHealthyBackend();
    render(
      <AppShell>
        <div>Page content</div>
      </AppShell>,
    );

    const mainWrapper = screen.getByRole("main").parentElement;
    expect(mainWrapper?.className).toContain("lg:pl-64");
    await waitFor(() =>
      expect(screen.getByTestId("connection-indicator")).toHaveAttribute(
        "data-state",
        "connected",
      ),
    );
  });
});

describe("dashboard backend integration", () => {
  it("displays real health and readiness data from the backend", async () => {
    mockHealthyBackend();
    render(
      <AppShell>
        <Dashboard />
      </AppShell>,
    );

    expect(
      await screen.findByText("The ApplyPilot AI foundation is running."),
    ).toBeInTheDocument();
    expect(screen.getByTestId("connection-indicator")).toHaveAttribute(
      "data-state",
      "connected",
    );
    expect(screen.getByTestId("dashboard-connection")).toHaveTextContent(
      "Backend connected",
    );
    expect(screen.getByTestId("backend-version")).toHaveTextContent("0.1.0");
    expect(screen.getByTestId("backend-environment")).toHaveTextContent(
      "development",
    );
    expect(screen.getByTestId("dependency-postgresql")).toHaveTextContent(
      "Available",
    );
    expect(screen.getByTestId("dependency-redis")).toHaveTextContent("Available");
  });

  it("shows not-ready dependency state when readiness returns 503", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (String(url).endsWith("/health/ready")) {
          return Promise.resolve(
            mockResponse(
              {
                status: "not_ready",
                checks: {
                  postgres: { status: "unavailable" },
                  redis: { status: "ok" },
                },
              },
              503,
            ),
          );
        }
        return Promise.resolve(mockResponse(healthPayload));
      }),
    );

    render(
      <AppShell>
        <Dashboard />
      </AppShell>,
    );

    expect(await screen.findByTestId("dashboard-connection")).toHaveTextContent(
      "Backend degraded",
    );
    expect(screen.getByTestId("dependency-postgresql")).toHaveTextContent(
      "Unavailable",
    );
    expect(screen.getByTestId("dependency-redis")).toHaveTextContent("Available");
    expect(screen.getByTestId("backend-error")).toHaveTextContent(
      "One or more backend dependencies are unavailable.",
    );
  });

  it("shows the backend unavailable state when the backend cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("connection refused")));

    render(
      <AppShell>
        <Dashboard />
      </AppShell>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("connection-indicator")).toHaveAttribute(
        "data-state",
        "unavailable",
      ),
    );
    expect(screen.getByTestId("dashboard-connection")).toHaveTextContent(
      "Backend unavailable",
    );
    expect(
      screen.getByText(
        "The backend is not reachable. Start the backend and refresh.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByTestId("backend-version")).toHaveTextContent("—");
    expect(screen.getByTestId("dependency-postgresql")).toHaveTextContent(
      "Unknown",
    );
    expect(screen.getByTestId("backend-error")).toHaveTextContent(
      "Unable to reach the backend.",
    );
  });
});
