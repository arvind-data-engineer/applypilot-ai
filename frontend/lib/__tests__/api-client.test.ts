import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, getHealth, getReadiness } from "@/lib/api-client";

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

afterEach(() => {
  vi.useRealTimers();
});

describe("api client", () => {
  it("returns typed health data from the backend URL", async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse(healthPayload));
    vi.stubGlobal("fetch", fetchMock);

    const result = await getHealth();

    expect(result).toEqual(healthPayload);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/health",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("handles non-2xx responses with a typed ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockResponse(
          {
            error: {
              code: "internal_server_error",
              message: "An unexpected error occurred.",
            },
          },
          500,
        ),
      ),
    );

    await expect(getHealth()).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
      code: "internal_server_error",
      message: "An unexpected error occurred.",
    });
  });

  it("handles network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("connection refused")));

    await expect(getHealth()).rejects.toMatchObject({
      status: null,
      code: "network_error",
      message: "Unable to reach the backend.",
    });
  });

  it("handles request timeouts", async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const promise = getHealth();
    const assertion = expect(promise).rejects.toMatchObject({
      status: null,
      code: "timeout",
      message: "Request timed out.",
    });

    await vi.advanceTimersByTimeAsync(8001);
    await assertion;
  });

  it("returns the readiness body for a 503 response", async () => {
    const body = {
      status: "not_ready",
      checks: {
        postgres: { status: "ok" },
        redis: { status: "unavailable" },
      },
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse(body, 503)));

    await expect(getReadiness()).resolves.toEqual(body);
  });

  it("parses a valid readiness response", async () => {
    const body = {
      status: "ready",
      checks: {
        postgres: { status: "ok" },
        redis: { status: "ok" },
      },
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockResponse(body)));

    await expect(getReadiness()).resolves.toEqual(body);
  });

  it("creates ApiError instances", () => {
    const error = new ApiError("failed", 400, "bad_request");
    expect(error).toBeInstanceOf(Error);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(400);
  });
});
