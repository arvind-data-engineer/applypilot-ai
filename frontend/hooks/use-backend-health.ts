"use client";

import { useCallback, useEffect, useState } from "react";

import { HEALTH_POLL_INTERVAL_MS } from "@/lib/app-config";
import { getHealth, getReadiness } from "@/lib/api-client";
import type { HealthResponse, ReadinessResponse } from "@/types/api";

export type BackendConnectionState =
  | "checking"
  | "connected"
  | "degraded"
  | "unavailable";

export interface BackendHealthState {
  connection: BackendConnectionState;
  health: HealthResponse | null;
  readiness: ReadinessResponse | null;
  error: string | null;
  lastChecked: Date | null;
  refresh: () => void;
}

export function useBackendHealth(): BackendHealthState {
  const [connection, setConnection] =
    useState<BackendConnectionState>("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  const refresh = useCallback(() => {
    setConnection("checking");
    setRefreshToken((value) => value + 1);
  }, []);

  useEffect(() => {
    let active = true;

    async function check() {
      try {
        const healthResponse = await getHealth();
        if (!active) return;
        setHealth(healthResponse);
        setError(null);

        try {
          const readinessResponse = await getReadiness();
          if (!active) return;
          setReadiness(readinessResponse);
          setConnection(
            readinessResponse.status === "ready" ? "connected" : "degraded",
          );
          if (readinessResponse.status !== "ready") {
            setError("One or more backend dependencies are unavailable.");
          }
        } catch {
          if (!active) return;
          setReadiness(null);
          setConnection("degraded");
          setError("Readiness check failed.");
        }
      } catch (requestError) {
        if (!active) return;
        setHealth(null);
        setReadiness(null);
        setConnection("unavailable");
        setError(
          requestError instanceof Error
            ? requestError.message
            : "Unable to reach the backend.",
        );
      } finally {
        if (active) {
          setLastChecked(new Date());
        }
      }
    }

    void check();
    const intervalId = setInterval(() => {
      void check();
    }, HEALTH_POLL_INTERVAL_MS);

    return () => {
      active = false;
      clearInterval(intervalId);
    };
  }, [refreshToken]);

  return { connection, health, readiness, error, lastChecked, refresh };
}
