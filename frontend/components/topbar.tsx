"use client";

import { Menu } from "lucide-react";
import { usePathname } from "next/navigation";

import { useBackendHealthContext } from "@/components/backend-health-provider";
import { APP_VERSION } from "@/lib/app-config";
import { cn } from "@/lib/utils";
import type { BackendConnectionState } from "@/hooks/use-backend-health";

interface ConnectionStyle {
  label: string;
  dot: string;
}

const CONNECTION_STYLES: Record<BackendConnectionState, ConnectionStyle> = {
  checking: {
    label: "Checking backend",
    dot: "bg-blue-500",
  },
  connected: {
    label: "Backend connected",
    dot: "bg-emerald-500",
  },
  degraded: {
    label: "Backend degraded",
    dot: "bg-amber-500",
  },
  unavailable: {
    label: "Backend unavailable",
    dot: "bg-red-500",
  },
};

export function ConnectionIndicator() {
  const { connection } = useBackendHealthContext();
  const style = CONNECTION_STYLES[connection];

  return (
    <span
      data-testid="connection-indicator"
      data-state={connection}
      role="status"
      className="inline-flex items-center gap-2 rounded-full border border-[#e8eae4] bg-white px-3 py-1.5 text-[10px] font-semibold text-slate-600 shadow-sm"
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", style.dot)} aria-hidden="true" />
      <span className="hidden sm:inline">{style.label}</span>
    </span>
  );
}

export function Topbar({ onMenuClick }: { onMenuClick: () => void }) {
  const pathname = usePathname();
  const routeLabel = pathname === "/"
    ? "Overview"
    : pathname.startsWith("/jobs")
      ? "Job discovery"
      : pathname.startsWith("/profile")
        ? "Your profile"
        : pathname.startsWith("/resume-manager")
          ? "Resume manager"
          : pathname.startsWith("/matching")
            ? "Job matching"
            : pathname.startsWith("/answers")
              ? "Answer library"
              : pathname.startsWith("/extension")
                ? "Chrome extension"
                : pathname.startsWith("/analytics")
                  ? "Analytics"
                  : pathname.startsWith("/applications")
                    ? "Applications"
                    : pathname.startsWith("/approval-center")
                      ? "Approval center"
                      : pathname.startsWith("/settings")
                        ? "Settings"
                  : "Workspace";

  return (
    <header className="sticky top-0 z-30 flex h-[68px] items-center justify-between gap-4 border-b border-[#e8eae4] bg-[#f7f8f4]/90 px-4 backdrop-blur-xl sm:px-7">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open navigation"
          className="rounded-xl p-2 text-slate-600 hover:bg-white lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <div className="flex items-center gap-2 text-[11px]"><span className="font-medium text-slate-400">ApplyPilot</span><span className="text-slate-300">/</span><span className="font-semibold text-slate-700">{routeLabel}</span></div>
      </div>

      <div className="flex items-center gap-3">
        <ConnectionIndicator />
        <span className="hidden text-[10px] font-medium tabular-nums text-slate-400 md:inline" data-testid="app-version">v{APP_VERSION}</span>
      </div>
    </header>
  );
}
