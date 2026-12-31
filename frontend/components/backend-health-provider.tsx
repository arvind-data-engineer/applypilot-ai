"use client";

import { createContext, useContext, type ReactNode } from "react";

import {
  useBackendHealth,
  type BackendHealthState,
} from "@/hooks/use-backend-health";

const BackendHealthContext = createContext<BackendHealthState | null>(null);

export function BackendHealthProvider({ children }: { children: ReactNode }) {
  const state = useBackendHealth();
  return (
    <BackendHealthContext.Provider value={state}>
      {children}
    </BackendHealthContext.Provider>
  );
}

export function useBackendHealthContext(): BackendHealthState {
  const context = useContext(BackendHealthContext);
  if (!context) {
    throw new Error(
      "useBackendHealthContext must be used inside BackendHealthProvider.",
    );
  }
  return context;
}
