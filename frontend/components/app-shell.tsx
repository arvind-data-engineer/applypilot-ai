"use client";

import { Suspense, useState, type ReactNode } from "react";

import { BackendHealthProvider } from "@/components/backend-health-provider";
import { Sidebar } from "@/components/sidebar";
import { Topbar } from "@/components/topbar";

export function AppShell({ children }: { children: ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <BackendHealthProvider>
      <div className="min-h-screen bg-slate-50 text-slate-900">
        <Suspense fallback={<aside className="fixed inset-y-0 left-0 hidden w-64 bg-slate-950 lg:block" aria-hidden="true" />}>
          <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
        </Suspense>

        {sidebarOpen ? (
          <div
            data-testid="sidebar-backdrop"
            className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        ) : null}

        <div className="flex min-h-screen flex-col lg:pl-64">
          <Topbar onMenuClick={() => setSidebarOpen(true)} />
          <main className="flex-1 p-4 sm:p-6 lg:p-8">
            <div className="mx-auto w-full max-w-6xl">
              <Suspense fallback={<div className="h-32 animate-pulse rounded-xl bg-slate-100" aria-label="Loading page" />}>
                {children}
              </Suspense>
            </div>
          </main>
        </div>
      </div>
    </BackendHealthProvider>
  );
}
