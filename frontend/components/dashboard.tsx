"use client";

import Link from "next/link";
import {
  Activity,
  Bookmark,
  Briefcase,
  Database,
  FileText,
  Plus,
  RefreshCw,
  Server,
  ShieldCheck,
  Target,
  UserRound,
} from "lucide-react";

import { useBackendHealthContext } from "@/components/backend-health-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { API_BASE_URL, APP_VERSION } from "@/lib/app-config";
import type { BackendConnectionState } from "@/hooks/use-backend-health";

const CONNECTION_BADGE: Record<
  BackendConnectionState,
  { label: string; variant: "info" | "success" | "warning" | "danger" }
> = {
  checking: { label: "Checking backend", variant: "info" },
  connected: { label: "Backend connected", variant: "success" },
  degraded: { label: "Backend degraded", variant: "warning" },
  unavailable: { label: "Backend unavailable", variant: "danger" },
};

function DependencyRow({
  name,
  description,
  status,
}: {
  name: string;
  description: string;
  status: "ok" | "unavailable" | "unknown";
}) {
  const label =
    status === "ok" ? "Available" : status === "unavailable" ? "Unavailable" : "Unknown";
  const variant =
    status === "ok" ? "success" : status === "unavailable" ? "danger" : "neutral";

  return (
    <div className="flex items-center justify-between gap-4 rounded-lg border border-slate-100 bg-slate-50/60 px-4 py-3">
      <div>
        <p className="text-sm font-medium text-slate-900">{name}</p>
        <p className="text-xs text-slate-500">{description}</p>
      </div>
      <Badge variant={variant} data-testid={`dependency-${name.toLowerCase()}`}>
        {label}
      </Badge>
    </div>
  );
}

export function Dashboard() {
  const { connection, health, readiness, error, lastChecked, refresh } =
    useBackendHealthContext();
  const connectionBadge = CONNECTION_BADGE[connection];
  const foundationRunning =
    connection === "connected" || connection === "degraded";

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Phase 1 foundation status for ApplyPilot AI.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={refresh}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh status
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-3">
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-blue-600" aria-hidden="true" />
                Foundation
              </CardTitle>
              <Badge variant={foundationRunning ? "success" : connection === "checking" ? "info" : "danger"}>
                {foundationRunning
                  ? "Running"
                  : connection === "checking"
                    ? "Checking"
                    : "Unavailable"}
              </Badge>
            </div>
            <CardDescription>Application shell and local services</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-slate-700" data-testid="foundation-message">
              {foundationRunning
                ? "The ApplyPilot AI foundation is running."
                : connection === "checking"
                  ? "Checking the backend connection..."
                  : "The backend is not reachable. Start the backend and refresh."}
            </p>
            <p className="mt-3 text-xs text-slate-500">
              Frontend version v{APP_VERSION}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-3">
              <CardTitle className="flex items-center gap-2">
                <Server className="h-4 w-4 text-blue-600" aria-hidden="true" />
                Backend connectivity
              </CardTitle>
              <Badge variant={connectionBadge.variant} data-testid="dashboard-connection">
                {connectionBadge.label}
              </Badge>
            </div>
            <CardDescription>Live health check from the FastAPI backend</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">API base URL</span>
              <code className="truncate rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700">
                {API_BASE_URL}
              </code>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Backend version</span>
              <span className="font-medium text-slate-800" data-testid="backend-version">
                {health ? health.version : "—"}
              </span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Environment</span>
              <span className="font-medium text-slate-800" data-testid="backend-environment">
                {health ? health.environment : "—"}
              </span>
            </div>
            {error ? (
              <p className="pt-1 text-xs text-red-600" data-testid="backend-error">
                {error}
              </p>
            ) : null}
            {lastChecked ? (
              <p className="pt-1 text-xs text-slate-400">
                Last checked {lastChecked.toLocaleTimeString()}
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card className="md:col-span-2 xl:col-span-1">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-blue-600" aria-hidden="true" />
              Dependency readiness
            </CardTitle>
            <CardDescription>PostgreSQL and Redis status from /health/ready</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <DependencyRow
              name="PostgreSQL"
              description="Primary relational database"
              status={readiness ? readiness.checks.postgres.status : "unknown"}
            />
            <DependencyRow
              name="Redis"
              description="Cache and background task broker"
              status={readiness ? readiness.checks.redis.status : "unknown"}
            />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Target className="h-4 w-4 text-blue-600" aria-hidden="true" />
            Phase 4 workspace
          </CardTitle>
          <CardDescription>AI job matching</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-slate-600">
            Analyze job requirements, run matches and rank jobs.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/matching"
              className="inline-flex h-8 items-center gap-2 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <Target className="h-4 w-4" aria-hidden="true" />
              Open matching
            </Link>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-blue-600" aria-hidden="true" />
            Phase 2 workspace
          </CardTitle>
          <CardDescription>Profile and resume intelligence</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-slate-600">
            Manage your professional profile, employment, education and skills.
            Upload resumes and confirm extracted suggestions before they reach
            your profile. Later-phase navigation entries remain shells.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/profile"
              className="inline-flex h-8 items-center gap-2 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <UserRound className="h-4 w-4" aria-hidden="true" />
              Open profile
            </Link>
            <Link
              href="/resume-manager"
              className="inline-flex h-8 items-center gap-2 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <FileText className="h-4 w-4" aria-hidden="true" />
              Manage resumes
            </Link>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Briefcase className="h-4 w-4 text-blue-600" aria-hidden="true" />
            Phase 3 workspace
          </CardTitle>
          <CardDescription>Job discovery engine</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-slate-600">
            Add jobs manually, import public job URLs for review, search and
            filter saved postings, and keep private notes. No AI matching is used
            in this phase.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/jobs"
              className="inline-flex h-8 items-center gap-2 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <Briefcase className="h-4 w-4" aria-hidden="true" />
              Browse jobs
            </Link>
            <Link
              href="/jobs/add"
              className="inline-flex h-8 items-center gap-2 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add a job
            </Link>
            <Link
              href="/saved-jobs"
              className="inline-flex h-8 items-center gap-2 rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <Bookmark className="h-4 w-4" aria-hidden="true" />
              Saved jobs
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
