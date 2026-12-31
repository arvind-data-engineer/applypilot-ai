"use client";

import { Menu } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useBackendHealthContext } from "@/components/backend-health-provider";
import { APP_VERSION } from "@/lib/app-config";
import { cn } from "@/lib/utils";
import type { BackendConnectionState } from "@/hooks/use-backend-health";

interface ConnectionStyle {
  label: string;
  badge: "neutral" | "info" | "success" | "warning" | "danger";
  dot: string;
}

const CONNECTION_STYLES: Record<BackendConnectionState, ConnectionStyle> = {
  checking: {
    label: "Checking backend",
    badge: "info",
    dot: "bg-blue-500",
  },
  connected: {
    label: "Backend connected",
    badge: "success",
    dot: "bg-emerald-500",
  },
  degraded: {
    label: "Backend degraded",
    badge: "warning",
    dot: "bg-amber-500",
  },
  unavailable: {
    label: "Backend unavailable",
    badge: "danger",
    dot: "bg-red-500",
  },
};

export function ConnectionIndicator() {
  const { connection } = useBackendHealthContext();
  const style = CONNECTION_STYLES[connection];

  return (
    <Badge
      variant={style.badge}
      data-testid="connection-indicator"
      data-state={connection}
      role="status"
    >
      <span className={cn("h-2 w-2 rounded-full", style.dot)} aria-hidden="true" />
      {style.label}
    </Badge>
  );
}

export function Topbar({ onMenuClick }: { onMenuClick: () => void }) {
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open navigation"
          className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <span className="text-sm font-medium text-slate-500">
          Job application workspace
        </span>
      </div>

      <div className="flex items-center gap-3">
        <ConnectionIndicator />
        <Badge variant="neutral" data-testid="app-version">
          v{APP_VERSION}
        </Badge>
      </div>
    </header>
  );
}
