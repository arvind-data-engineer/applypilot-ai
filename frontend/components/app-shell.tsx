"use client";

import { Suspense, useState, type ReactNode } from "react";

import { BackendHealthProvider } from "@/components/backend-health-provider";
import { Sidebar } from "@/components/sidebar";
import { Topbar } from "@/components/topbar";

export function AppShell({ children }: { children: ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <BackendHealthProvider>
      <div className="min-h-screen bg-[#f7f8f4] text-slate-900">
        <Suspense fallback={<aside className="fixed inset-y-0 left-0 hidden w-[268px] bg-[#10221d] lg:block" aria-hidden="true" />}>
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

        <div className="flex min-h-screen flex-col lg:pl-[268px]">
          <Suspense fallback={<header className="h-[68px] border-b border-[#e8eae4] bg-[#f7f8f4]" aria-hidden="true" />}>
            <Topbar onMenuClick={() => setSidebarOpen(true)} />
          </Suspense>
          <main className="flex-1 px-4 py-7 sm:px-7 sm:py-9 lg:px-10">
            <div className="mx-auto w-full max-w-[1320px]">
              <Suspense fallback={<div className="h-48 animate-pulse rounded-[28px] bg-white" aria-label="Loading page" />}>
                {children}
              </Suspense>
            </div>
          </main>
        </div>
      </div>
    </BackendHealthProvider>
  );
}
