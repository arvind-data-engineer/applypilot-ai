"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  BookOpenCheck,
  Bookmark,
  Briefcase,
  Check,
  CheckCircle2,
  Database,
  FileText,
  Plus,
  Puzzle,
  RefreshCw,
  Server,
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
import {
  getMatchingDashboard,
  listEducation,
  listExperiences,
  getProfile,
  listJobs,
  listResumes,
  listSavedAnswers,
  listSavedJobs,
  listSkills,
} from "@/lib/api-client";
import { API_BASE_URL, APP_VERSION } from "@/lib/app-config";
import type { Job, MatchingDashboardResponse, Profile } from "@/types/api";
import type { BackendConnectionState } from "@/hooks/use-backend-health";

interface DashboardOverview {
  profile: Profile | null;
  jobsTotal: number | null;
  recentJobs: Job[];
  savedTotal: number | null;
  resumeTotal: number | null;
  answerTotal: number | null;
  experienceTotal: number | null;
  educationTotal: number | null;
  skillTotal: number | null;
  matching: MatchingDashboardResponse | null;
}

const EMPTY_OVERVIEW: DashboardOverview = {
  profile: null,
  jobsTotal: null,
  recentJobs: [],
  savedTotal: null,
  resumeTotal: null,
  answerTotal: null,
  experienceTotal: null,
  educationTotal: null,
  skillTotal: null,
  matching: null,
};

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
  const [overview, setOverview] = useState(EMPTY_OVERVIEW);
  const [overviewLoading, setOverviewLoading] = useState(true);

  const loadOverview = useCallback(async () => {
    setOverviewLoading(true);
    const [profileResult, jobsResult, savedResult, resumesResult, answersResult, experiencesResult, educationResult, skillsResult, matchingResult] =
      await Promise.allSettled([
        getProfile(),
        listJobs({ page: 1, page_size: 4, sort: "newest" }),
        listSavedJobs({ page: 1, page_size: 1 }),
        listResumes(),
        listSavedAnswers(),
        listExperiences(),
        listEducation(),
        listSkills(),
        getMatchingDashboard(),
      ]);
    setOverview({
      profile: profileResult.status === "fulfilled" ? profileResult.value : null,
      jobsTotal: jobsResult.status === "fulfilled" ? jobsResult.value.total : null,
      recentJobs: jobsResult.status === "fulfilled" ? jobsResult.value.items : [],
      savedTotal: savedResult.status === "fulfilled" ? savedResult.value.total : null,
      resumeTotal: resumesResult.status === "fulfilled" ? resumesResult.value.length : null,
      answerTotal: answersResult.status === "fulfilled" ? answersResult.value.length : null,
      experienceTotal: experiencesResult.status === "fulfilled" ? experiencesResult.value.length : null,
      educationTotal: educationResult.status === "fulfilled" ? educationResult.value.length : null,
      skillTotal: skillsResult.status === "fulfilled" ? skillsResult.value.length : null,
      matching: matchingResult.status === "fulfilled" ? matchingResult.value : null,
    });
    setOverviewLoading(false);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadOverview();
  }, [loadOverview]);

  function refreshDashboard() {
    refresh();
    void loadOverview();
  }

  const profile = overview.profile;
  const readinessSteps = [
    { label: "Contact details", done: Boolean(profile?.full_name && profile.email), href: "/profile" },
    { label: "Work history", done: (overview.experienceTotal ?? 0) > 0, href: "/profile/experience" },
    { label: "Education and skills", done: (overview.educationTotal ?? 0) > 0 && (overview.skillTotal ?? 0) > 0, href: "/profile/education" },
    { label: "Resume uploaded", done: (overview.resumeTotal ?? 0) > 0, href: "/resume-manager" },
  ];
  const completedSteps = readinessSteps.filter((step) => step.done).length;
  const profileProgress = Math.round((completedSteps / readinessSteps.length) * 100);
  const nextStep = readinessSteps.find((step) => !step.done);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Your job search workspace, at a glance.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/jobs/add" className="inline-flex h-8 items-center gap-2 rounded-md bg-blue-600 px-3 text-xs font-medium text-white hover:bg-blue-700">
            <Plus className="h-4 w-4" aria-hidden="true" /> Add a job
          </Link>
          <Button variant="outline" size="sm" onClick={refreshDashboard}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh dashboard
          </Button>
        </div>
      </div>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5" aria-label="Job search summary">
        {[
          { label: "Jobs tracked", value: overview.jobsTotal, icon: Briefcase, href: "/jobs", color: "text-blue-700 bg-blue-50" },
          { label: "Saved jobs", value: overview.savedTotal, icon: Bookmark, href: "/saved-jobs", color: "text-violet-700 bg-violet-50" },
          { label: "Strong matches", value: overview.matching?.high_match_jobs ?? null, icon: Target, href: "/jobs/ranked", color: "text-emerald-700 bg-emerald-50" },
          { label: "Resumes", value: overview.resumeTotal, icon: FileText, href: "/resume-manager", color: "text-amber-700 bg-amber-50" },
          { label: "Answers remembered", value: overview.answerTotal, icon: BookOpenCheck, href: "/answers", color: "text-cyan-700 bg-cyan-50" },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link key={item.label} href={item.href} className="group rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-blue-200 hover:shadow-md">
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-medium text-slate-500">{item.label}</span>
                <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${item.color}`}><Icon className="h-4 w-4" aria-hidden="true" /></span>
              </div>
              <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-900">
                {overviewLoading ? "…" : item.value ?? "—"}
              </p>
              <span className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-blue-700">View <ArrowRight className="h-3 w-3 transition group-hover:translate-x-0.5" aria-hidden="true" /></span>
            </Link>
          );
        })}
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm" aria-labelledby="apply-workflow-title">
        <div className="grid gap-0 lg:grid-cols-[1.25fr_1fr]">
          <div className="bg-gradient-to-br from-slate-950 via-blue-950 to-blue-800 p-6 text-white sm:p-8">
            <Badge variant="info">YOUR APPLICATION WORKSPACE</Badge>
            <h2 id="apply-workflow-title" className="mt-4 max-w-xl text-2xl font-semibold tracking-tight sm:text-3xl">Get your next application ready in one place.</h2>
            <p className="mt-3 max-w-lg text-sm leading-6 text-blue-100">Build your reusable profile, find a role, then use the ApplyPilot Chrome extension to review and fill the employer’s form.</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href={nextStep?.href ?? "/jobs"} className="inline-flex h-10 items-center gap-2 rounded-lg bg-white px-4 text-sm font-semibold text-slate-950 hover:bg-blue-50">{nextStep ? `Continue: ${nextStep.label}` : "Find your next role"}<ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
              <Link href="/extension" className="inline-flex h-10 items-center gap-2 rounded-lg border border-white/30 px-4 text-sm font-semibold text-white hover:bg-white/10"><Puzzle className="h-4 w-4" aria-hidden="true" />Set up extension</Link>
            </div>
          </div>
          <div className="p-6 sm:p-8">
            <div className="flex items-center justify-between gap-3"><div><h3 className="text-sm font-semibold text-slate-900">Application readiness</h3><p className="mt-1 text-xs text-slate-500">Complete the essentials before filling a form.</p></div><span className="text-lg font-semibold text-blue-700">{overviewLoading ? "…" : `${profileProgress}%`}</span></div>
            <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-label="Application readiness" aria-valuenow={profileProgress} aria-valuemin={0} aria-valuemax={100}><div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${profileProgress}%` }} /></div>
            <div className="mt-4 space-y-2">
              {readinessSteps.map((step, index) => <Link key={step.label} href={step.href} className="flex items-center gap-3 rounded-lg px-2 py-2 hover:bg-slate-50"><span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${step.done ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>{step.done ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : <span className="text-[10px] font-semibold">{index + 1}</span>}</span><span className={`flex-1 text-sm ${step.done ? "text-slate-500" : "font-medium text-slate-800"}`}>{step.label}</span><ArrowRight className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" /></Link>)}
            </div>
          </div>
        </div>
      </section>

      <details className="group rounded-xl border border-slate-200 bg-white shadow-sm">
        <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-slate-600">Technical system status</summary>
        <div className="grid gap-4 border-t border-slate-100 p-4 md:grid-cols-2 xl:grid-cols-3">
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
      </details>

      <div className="grid gap-4 xl:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Recent jobs</CardTitle>
              <CardDescription>Your latest additions and imports</CardDescription>
            </div>
            <Link href="/jobs" className="text-xs font-medium text-blue-700 hover:underline">All jobs</Link>
          </CardHeader>
          <CardContent>
            {overviewLoading ? (
              <p className="text-sm text-slate-500">Loading your jobs…</p>
            ) : overview.jobsTotal === null ? (
              <p className="text-sm text-slate-500">Could not load jobs. Check your backend connection and refresh.</p>
            ) : overview.recentJobs.length ? (
              <div className="divide-y divide-slate-100">
                {overview.recentJobs.map((job) => (
                  <Link key={job.id} href={`/jobs/${job.id}`} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0 hover:bg-slate-50">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900">{job.title}</p>
                      <p className="truncate text-xs text-slate-500">{job.company_name}{job.job_location ? ` · ${job.job_location}` : ""}</p>
                    </div>
                    <Badge variant={job.is_saved ? "success" : "neutral"}>{job.is_saved ? "Saved" : job.status}</Badge>
                  </Link>
                ))}
              </div>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-5">
                <p className="text-sm font-medium text-slate-800">No jobs yet</p>
                <p className="mt-1 text-xs text-slate-500">Add a posting or import a public job URL to begin tracking opportunities.</p>
                <Link href="/jobs/add" className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:underline">Add your first job <ArrowRight className="h-3 w-3" aria-hidden="true" /></Link>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><UserRound className="h-4 w-4 text-blue-600" aria-hidden="true" />Profile readiness</CardTitle>
            <CardDescription>Keep your application details ready to reuse</CardDescription>
          </CardHeader>
          <CardContent>
            {profile ? (
              <>
                <div className="flex items-center justify-between gap-3">
                  <div><p className="text-sm font-semibold text-slate-900">{profile.full_name || "Your profile"}</p><p className="text-xs text-slate-500">{profile.email || "Add an email address"}</p></div>
                  <span className="text-sm font-semibold text-blue-700">{profileProgress}%</span>
                </div>
                <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-label="Profile details added" aria-valuenow={profileProgress} aria-valuemin={0} aria-valuemax={100}>
                  <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${profileProgress}%` }} />
                </div>
                <p className="mt-2 text-xs text-slate-500">Add contact and professional details to make form filling faster.</p>
              </>
            ) : (
              <p className="text-sm text-slate-500">Profile details are not available yet.</p>
            )}
            <div className="mt-4 grid gap-2 sm:grid-cols-2">
              <Link href="/profile" className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"><UserRound className="h-4 w-4" aria-hidden="true" />Edit profile</Link>
              <Link href="/resume-manager" className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"><FileText className="h-4 w-4" aria-hidden="true" />Manage resumes</Link>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <div><CardTitle>Matching activity</CardTitle><CardDescription>Recent match scores for your saved opportunities</CardDescription></div>
          <Link href="/matching" className="text-xs font-medium text-blue-700 hover:underline">Matching dashboard</Link>
        </CardHeader>
        <CardContent>
          {overview.matching?.recent_matches.length ? (
            <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
              {overview.matching.recent_matches.slice(0, 3).map((match) => (
                <Link key={match.id} href={`/jobs/${match.job_id}/match`} className="rounded-lg border border-slate-200 p-3 transition hover:border-blue-200 hover:bg-blue-50/30">
                  <div className="flex items-start justify-between gap-2"><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{match.job_title}</p><p className="truncate text-xs text-slate-500">{match.company_name}</p></div><Badge variant={match.match_category === "high" ? "success" : match.match_category === "medium" ? "warning" : "danger"}>{match.match_score.toFixed(0)}%</Badge></div>
                  {match.stale ? <p className="mt-2 text-[11px] text-amber-700">Profile or job changed · refresh match</p> : null}
                </Link>
              ))}
            </div>
          ) : (
            <div className="flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-center">
              <p className="text-sm text-slate-600">No match results yet. Add a job, then analyze it against your verified profile.</p>
              <Link href="/jobs" className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-blue-700 hover:underline">Browse jobs <ArrowRight className="h-3 w-3" aria-hidden="true" /></Link>
            </div>
          )}
        </CardContent>
      </Card>

      <p className="flex items-center gap-2 text-xs text-slate-400"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />Local workspace · version {APP_VERSION} · API {API_BASE_URL}</p>
    </div>
  );
}
