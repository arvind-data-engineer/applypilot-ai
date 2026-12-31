"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  Bookmark,
  Briefcase,
  Check,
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
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  getMatchingDashboard,
  getProfile,
  listEducation,
  listExperiences,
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

const CONNECTION_BADGE: Record<BackendConnectionState, { label: string; variant: "info" | "success" | "warning" | "danger" }> = {
  checking: { label: "Checking", variant: "info" },
  connected: { label: "All systems ready", variant: "success" },
  degraded: { label: "Partially ready", variant: "warning" },
  unavailable: { label: "Offline", variant: "danger" },
};

function DependencyRow({ name, status }: { name: string; status: "ok" | "unavailable" | "unknown" }) {
  const label = status === "ok" ? "Available" : status === "unavailable" ? "Unavailable" : "Unknown";
  const variant = status === "ok" ? "success" : status === "unavailable" ? "danger" : "neutral";
  return (
    <div className="flex items-center justify-between gap-4 rounded-xl bg-slate-50 px-4 py-3">
      <span className="text-sm font-medium text-slate-700">{name}</span>
      <Badge variant={variant} data-testid={`dependency-${name.toLowerCase()}`}>{label}</Badge>
    </div>
  );
}

function ReadinessRing({ value }: { value: number }) {
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  return (
    <div className="relative grid h-24 w-24 shrink-0 place-items-center" role="img" aria-label={`${value}% application readiness`}>
      <svg className="absolute inset-0 -rotate-90" viewBox="0 0 88 88" aria-hidden="true">
        <circle cx="44" cy="44" r={radius} fill="none" stroke="rgba(255,255,255,.13)" strokeWidth="7" />
        <circle cx="44" cy="44" r={radius} fill="none" stroke="#c4f65b" strokeWidth="7" strokeLinecap="round" strokeDasharray={circumference} strokeDashoffset={circumference * (1 - value / 100)} />
      </svg>
      <span className="text-xl font-semibold tracking-tight text-white">{value}%</span>
    </div>
  );
}

export function Dashboard() {
  const { connection, health, readiness, error, lastChecked, refresh } = useBackendHealthContext();
  const connectionBadge = CONNECTION_BADGE[connection];
  const foundationRunning = connection === "connected" || connection === "degraded";
  const [overview, setOverview] = useState(EMPTY_OVERVIEW);
  const [overviewLoading, setOverviewLoading] = useState(true);

  const loadOverview = useCallback(async () => {
    setOverviewLoading(true);
    const [profileResult, jobsResult, savedResult, resumesResult, answersResult, experiencesResult, educationResult, skillsResult, matchingResult] = await Promise.allSettled([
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

  const profile = overview.profile;
  const readinessSteps = [
    { label: "Contact details", detail: "Name and email", done: Boolean(profile?.full_name && profile.email), href: "/profile" },
    { label: "Work history", detail: "At least one role", done: (overview.experienceTotal ?? 0) > 0, href: "/profile/experience" },
    { label: "Education and skills", detail: "Your background", done: (overview.educationTotal ?? 0) > 0 && (overview.skillTotal ?? 0) > 0, href: "/profile/education" },
    { label: "Resume", detail: "Upload a current copy", done: (overview.resumeTotal ?? 0) > 0, href: "/resume-manager" },
  ];
  const completedSteps = readinessSteps.filter((step) => step.done).length;
  const profileProgress = Math.round((completedSteps / readinessSteps.length) * 100);
  const nextStep = readinessSteps.find((step) => !step.done);
  const greeting = profile?.full_name?.trim().split(/\s+/)[0];

  const metrics = [
    { label: "Roles tracked", value: overview.jobsTotal, icon: Briefcase, href: "/jobs" },
    { label: "Saved for later", value: overview.savedTotal, icon: Bookmark, href: "/saved-jobs" },
    { label: "Strong matches", value: overview.matching?.high_match_jobs ?? null, icon: Target, href: "/jobs/ranked" },
    { label: "Answers remembered", value: overview.answerTotal, icon: BookOpenCheck, href: "/answers" },
  ];

  return (
    <div className="space-y-8 pb-8" data-testid="dashboard">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-emerald-700">Your workspace</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em] text-slate-950 sm:text-4xl">{greeting ? `Good to see you, ${greeting}.` : "Let’s get you application-ready."}</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">Find a role worth applying for. ApplyPilot helps keep your details and answers ready.</p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => { refresh(); void loadOverview(); }} disabled={overviewLoading} className="h-10 rounded-xl bg-white px-4 text-slate-600">
            <RefreshCw className={`h-4 w-4 ${overviewLoading ? "animate-spin" : ""}`} aria-hidden="true" /> Refresh
          </Button>
          <Link href="/jobs/add" className="inline-flex h-10 items-center gap-2 rounded-xl bg-emerald-950 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-800">
            <Plus className="h-4 w-4" aria-hidden="true" /> Add a role
          </Link>
        </div>
      </header>

      <section className="relative isolate overflow-hidden rounded-[28px] bg-[#10251f] shadow-[0_22px_60px_-35px_rgba(16,37,31,.65)]" aria-labelledby="readiness-title">
        <div className="pointer-events-none absolute -right-24 -top-36 -z-10 h-[26rem] w-[26rem] rounded-full border border-white/[0.07]" />
        <div className="pointer-events-none absolute -right-6 -top-20 -z-10 h-[21rem] w-[21rem] rounded-full border border-white/[0.06]" />
        <div className="grid gap-8 p-6 sm:p-9 lg:grid-cols-[minmax(0,1fr)_340px] lg:p-11">
          <div className="flex flex-col items-start">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-3 py-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-[#d4f889]"><span className="h-1.5 w-1.5 rounded-full bg-[#c4f65b]" /> APPLICATION PREP</span>
            <h2 id="readiness-title" className="mt-5 max-w-2xl text-3xl font-medium leading-[1.08] tracking-[-0.04em] text-white sm:text-4xl">Build your profile once.<br className="hidden sm:block" /> Spend your time choosing roles.</h2>
            <p className="mt-4 max-w-xl text-sm leading-6 text-slate-300">Your information stays in one place so it’s ready to review and reuse when you apply.</p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link href={nextStep?.href ?? "/jobs"} className="inline-flex h-11 items-center gap-2 rounded-xl bg-[#c4f65b] px-4 text-sm font-semibold text-[#14231a] shadow-sm transition hover:bg-[#d3ff73]">
                {overviewLoading ? "Loading your workspace" : nextStep ? `Continue with ${nextStep.label.toLowerCase()}` : "Explore matched roles"}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link href="/extension" className="inline-flex h-11 items-center gap-2 rounded-xl px-3 text-sm font-medium text-white/80 transition hover:bg-white/10 hover:text-white"><Puzzle className="h-4 w-4" aria-hidden="true" />Extension setup</Link>
            </div>
          </div>

          <div className="rounded-2xl border border-white/[0.09] bg-white/[0.055] p-5 backdrop-blur-sm sm:p-6">
            <div className="flex items-center justify-between gap-4">
              <div><p className="text-sm font-semibold text-white">Profile readiness</p><p className="mt-1 text-xs text-slate-400">A few basics make autofill better.</p></div>
              <ReadinessRing value={overviewLoading ? 0 : profileProgress} />
            </div>
            <div className="mt-5 space-y-1">
              {readinessSteps.map((step, index) => (
                <Link key={step.label} href={step.href} className="group flex items-center gap-3 rounded-xl px-2 py-2.5 transition hover:bg-white/[0.06]">
                  <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full ${step.done ? "bg-[#c4f65b] text-emerald-950" : "border border-white/15 text-slate-400"}`}>{step.done ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : <span className="text-[10px] font-semibold">0{index + 1}</span>}</span>
                  <span className="min-w-0 flex-1"><span className={`block text-xs font-medium ${step.done ? "text-white/55 line-through decoration-white/25" : "text-white"}`}>{step.label}</span><span className="mt-0.5 block text-[10px] text-slate-500">{step.detail}</span></span>
                  <ArrowUpRight className="h-3.5 w-3.5 text-slate-500 transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-[#c4f65b]" aria-hidden="true" />
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="overflow-hidden rounded-2xl border border-[#e8eae4] bg-white" aria-label="Job search activity">
        <div className="grid grid-cols-2 divide-x divide-y divide-[#edf0ea] sm:grid-cols-4 sm:divide-y-0">
          {metrics.map((metric) => {
            const Icon = metric.icon;
            return (
              <Link key={metric.label} href={metric.href} className="group flex items-center gap-3 px-4 py-4 transition hover:bg-[#fafbf8] sm:px-5">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[#f2f5ec] text-emerald-900"><Icon className="h-4 w-4" aria-hidden="true" /></span>
                <span className="min-w-0"><span className="block text-xl font-semibold tracking-tight text-slate-950">{overviewLoading ? "—" : metric.value ?? "—"}</span><span className="mt-0.5 block truncate text-[11px] font-medium text-slate-500">{metric.label}</span></span>
                <ArrowUpRight className="ml-auto hidden h-3.5 w-3.5 text-slate-300 transition group-hover:text-emerald-800 sm:block" aria-hidden="true" />
              </Link>
            );
          })}
        </div>
      </section>

      <section className="grid gap-5 xl:grid-cols-[1.35fr_.85fr]">
        <Card className="overflow-hidden rounded-[22px] border-[#e8eae4] shadow-[0_8px_28px_-24px_rgba(20,35,26,.4)]">
          <CardHeader className="flex-row items-center justify-between border-[#f0f1ed] px-5 py-5 sm:px-6">
            <div><p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-emerald-700">OPPORTUNITIES</p><CardTitle className="mt-1 text-lg tracking-tight">Recently added roles</CardTitle></div>
            <Link href="/jobs" className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-800 hover:text-emerald-600">All roles <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" /></Link>
          </CardHeader>
          <CardContent className="px-5 py-2 sm:px-6">
            {overviewLoading ? <div className="space-y-3 py-4">{[0, 1, 2].map((item) => <div key={item} className="h-14 animate-pulse rounded-xl bg-slate-100" />)}</div> : overview.jobsTotal === null ? (
              <p className="py-6 text-sm text-slate-500">Roles could not load. Check the backend connection, then refresh.</p>
            ) : overview.recentJobs.length ? (
              <div className="divide-y divide-[#f0f1ed]">
                {overview.recentJobs.map((job) => (
                  <Link key={job.id} href={`/jobs/${job.id}`} className="group flex items-center gap-3 py-4">
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#f2f5ec] text-sm font-semibold text-emerald-950">{job.company_name.trim().charAt(0).toUpperCase()}</span>
                    <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold text-slate-900 group-hover:text-emerald-800">{job.title}</span><span className="mt-1 block truncate text-xs text-slate-500">{job.company_name}{job.job_location ? ` · ${job.job_location}` : ""}</span></span>
                    <Badge variant={job.is_saved ? "success" : "neutral"}>{job.is_saved ? "Saved" : job.status}</Badge>
                    <ArrowUpRight className="h-4 w-4 text-slate-300 transition group-hover:text-emerald-800" aria-hidden="true" />
                  </Link>
                ))}
              </div>
            ) : (
              <div className="my-4 rounded-2xl bg-[#f7f8f3] p-5 sm:p-6">
                <div className="grid h-10 w-10 place-items-center rounded-xl bg-white text-emerald-900 shadow-sm"><Briefcase className="h-4 w-4" aria-hidden="true" /></div>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">Your job search starts here</h3>
                <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">Add a role you found or import a public job link. ApplyPilot can then organize it and compare it with your profile.</p>
                <div className="mt-4 flex flex-wrap gap-2"><Link href="/jobs/add" className="inline-flex h-9 items-center gap-2 rounded-lg bg-emerald-950 px-3 text-xs font-semibold text-white hover:bg-emerald-800"><Plus className="h-3.5 w-3.5" aria-hidden="true" />Add a role</Link><Link href="/jobs/import" className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50">Import a job link</Link></div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="rounded-[22px] border-[#e8eae4] shadow-[0_8px_28px_-24px_rgba(20,35,26,.4)]">
          <CardHeader className="border-[#f0f1ed] px-5 py-5 sm:px-6">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-emerald-700">MATCHING</p>
            <div className="flex items-end justify-between gap-3"><CardTitle className="mt-1 text-lg tracking-tight">Roles that fit</CardTitle><Link href="/matching" className="text-xs font-semibold text-emerald-800 hover:text-emerald-600">Open matching <ArrowUpRight className="inline h-3.5 w-3.5" aria-hidden="true" /></Link></div>
          </CardHeader>
          <CardContent className="px-5 sm:px-6">
            {overview.matching?.recent_matches.length ? (
              <div className="space-y-2">
                {overview.matching.recent_matches.slice(0, 3).map((match) => (
                  <Link key={match.id} href={`/jobs/${match.job_id}/match`} className="group flex items-center gap-3 rounded-xl border border-[#eef0eb] p-3 transition hover:border-[#d9e5c1] hover:bg-[#fbfcf8]">
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-[#eef4e3] text-xs font-bold text-emerald-950">{match.match_score.toFixed(0)}</span>
                    <span className="min-w-0 flex-1"><span className="block truncate text-xs font-semibold text-slate-900">{match.job_title}</span><span className="mt-1 block truncate text-[10px] text-slate-500">{match.company_name} · {match.match_confidence.toFixed(0)}% confidence</span></span>
                    <ArrowUpRight className="h-4 w-4 text-slate-300 group-hover:text-emerald-800" aria-hidden="true" />
                  </Link>
                ))}
              </div>
            ) : (
              <div className="rounded-2xl bg-[#f7f8f3] p-5">
                <div className="grid h-10 w-10 place-items-center rounded-xl bg-white text-emerald-900 shadow-sm"><Target className="h-4 w-4" aria-hidden="true" /></div>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">Match a role to your profile</h3>
                <p className="mt-1 text-xs leading-5 text-slate-500">Once you add a job and your experience, see the skills and requirements that line up.</p>
                <Link href={overview.jobsTotal ? "/jobs" : "/jobs/add"} className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-emerald-800 hover:text-emerald-600">{overview.jobsTotal ? "Choose a role" : "Add your first role"}<ArrowRight className="h-3.5 w-3.5" aria-hidden="true" /></Link>
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <Link href="/answers" className="group flex items-center gap-4 rounded-2xl border border-[#e8eae4] bg-white p-5 transition hover:border-[#cad9ab] hover:shadow-sm">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[#f2f5ec] text-emerald-900"><BookOpenCheck className="h-5 w-5" aria-hidden="true" /></span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-slate-900">Answer library</span><span className="mt-1 block text-xs leading-5 text-slate-500">Keep recurring application responses ready to reuse.</span></span><ArrowUpRight className="h-4 w-4 text-slate-300 group-hover:text-emerald-800" aria-hidden="true" />
        </Link>
        <Link href="/extension" className="group flex items-center gap-4 rounded-2xl border border-[#e8eae4] bg-white p-5 transition hover:border-[#cad9ab] hover:shadow-sm">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[#f2f5ec] text-emerald-900"><Puzzle className="h-5 w-5" aria-hidden="true" /></span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-slate-900">Browser extension</span><span className="mt-1 block text-xs leading-5 text-slate-500">Review suggestions and fill fields on the page you choose.</span></span><ArrowUpRight className="h-4 w-4 text-slate-300 group-hover:text-emerald-800" aria-hidden="true" />
        </Link>
      </section>

      <details className="group rounded-2xl border border-[#e8eae4] bg-white">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 text-xs font-semibold text-slate-500"><span className="flex items-center gap-2"><Activity className="h-4 w-4 text-emerald-800" aria-hidden="true" />Technical system status</span><Badge variant={connectionBadge.variant} data-testid="dashboard-connection">{connectionBadge.label}</Badge></summary>
        <div className="grid gap-3 border-t border-[#f0f1ed] p-4 md:grid-cols-3">
          <div className="rounded-xl bg-[#f8f9f6] p-4"><div className="flex items-center gap-2"><Server className="h-4 w-4 text-emerald-800" aria-hidden="true" /><p className="text-xs font-semibold text-slate-800">Backend</p></div><p className="mt-2 text-xs text-slate-600" data-testid="foundation-message">{foundationRunning ? "ApplyPilot backend is running." : connection === "checking" ? "Checking connection…" : "Backend unavailable. Start it and refresh."}</p><p className="mt-2 text-[10px] text-slate-400">v{APP_VERSION}{health ? ` · ${health.environment}` : ""}</p>{error ? <p className="mt-2 text-xs text-red-600" data-testid="backend-error">{error}</p> : null}{lastChecked ? <p className="mt-1 text-[10px] text-slate-400">Checked {lastChecked.toLocaleTimeString()}</p> : null}</div>
          <div className="rounded-xl bg-[#f8f9f6] p-4"><div className="flex items-center gap-2"><Activity className="h-4 w-4 text-emerald-800" aria-hidden="true" /><p className="text-xs font-semibold text-slate-800">API connection</p></div><code className="mt-2 block truncate text-[10px] text-slate-600">{API_BASE_URL}</code><p className="mt-2 text-[10px] text-slate-500">Backend version <span data-testid="backend-version">{health?.version ?? "—"}</span><span className="sr-only" data-testid="backend-environment">{health?.environment ?? "—"}</span></p></div>
          <div className="space-y-2 rounded-xl bg-[#f8f9f6] p-3"><div className="flex items-center gap-2 px-1"><Database className="h-4 w-4 text-emerald-800" aria-hidden="true" /><p className="text-xs font-semibold text-slate-800">Dependencies</p></div><DependencyRow name="PostgreSQL" status={readiness ? readiness.checks.postgres.status : "unknown"} /><DependencyRow name="Redis" status={readiness ? readiness.checks.redis.status : "unknown"} /></div>
        </div>
      </details>
    </div>
  );
}
