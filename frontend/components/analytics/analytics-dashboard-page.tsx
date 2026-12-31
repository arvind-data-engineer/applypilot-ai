"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Activity, ArrowRight, BookOpenCheck, Briefcase, FileText, RefreshCw, Target } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorMessage } from "@/components/ui/field";
import { PageIntro } from "@/components/ui/page-intro";
import { getMatchingDashboard, listJobs, listResumes, listSavedAnswers, listSavedJobs } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import type { MatchingDashboardResponse } from "@/types/api";

interface AnalyticsSnapshot {
  totalJobs: number | null;
  savedJobs: number | null;
  resumes: number | null;
  answers: number | null;
  matching: MatchingDashboardResponse | null;
}

const EMPTY_SNAPSHOT: AnalyticsSnapshot = {
  totalJobs: null,
  savedJobs: null,
  resumes: null,
  answers: null,
  matching: null,
};

export function AnalyticsDashboardPage() {
  const [snapshot, setSnapshot] = useState(EMPTY_SNAPSHOT);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const results = await Promise.allSettled([
      listJobs({ page: 1, page_size: 1 }),
      listSavedJobs({ page: 1, page_size: 1 }),
      listResumes(),
      listSavedAnswers(),
      getMatchingDashboard(),
    ]);
    const failures = results.filter((result) => result.status === "rejected");
    setSnapshot({
      totalJobs: results[0].status === "fulfilled" ? results[0].value.total : null,
      savedJobs: results[1].status === "fulfilled" ? results[1].value.total : null,
      resumes: results[2].status === "fulfilled" ? results[2].value.length : null,
      answers: results[3].status === "fulfilled" ? results[3].value.length : null,
      matching: results[4].status === "fulfilled" ? results[4].value : null,
    });
    if (failures.length === results.length) {
      const firstFailure = failures[0];
      setError(apiErrorMessage(firstFailure.reason, "Unable to load analytics."));
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load, refreshToken]);

  const matching = snapshot.matching;
  const analyzed = matching?.analyzed_jobs ?? 0;
  const distribution = [
    { label: "Strong", value: matching?.high_match_jobs ?? 0, tone: "bg-emerald-500", text: "text-emerald-700" },
    { label: "Possible", value: matching?.medium_match_jobs ?? 0, tone: "bg-amber-400", text: "text-amber-700" },
    { label: "Low", value: matching?.low_match_jobs ?? 0, tone: "bg-slate-400", text: "text-slate-600" },
  ];

  return (
    <div className="space-y-6" data-testid="analytics-dashboard">
      <PageIntro eyebrow="YOUR SEARCH, AT A GLANCE" title="Analytics" description="See what’s in your workspace and how your current role matches are distributed.">
        <Button variant="outline" onClick={() => setRefreshToken((current) => current + 1)} disabled={loading}>
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} aria-hidden="true" /> Refresh
        </Button>
      </PageIntro>

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}

      <section className="overflow-hidden rounded-2xl border border-[#e8eae4] bg-white" aria-label="Job search metrics">
        <div className="grid grid-cols-2 divide-x divide-y divide-[#edf0ea] sm:grid-cols-3 sm:divide-y-0 xl:grid-cols-5">
        {[
          { label: "Jobs tracked", value: snapshot.totalJobs, icon: Briefcase, href: "/jobs", tone: "text-blue-700 bg-blue-50" },
          { label: "Saved jobs", value: snapshot.savedJobs, icon: Activity, href: "/saved-jobs", tone: "text-violet-700 bg-violet-50" },
          { label: "Jobs analyzed", value: matching?.analyzed_jobs ?? null, icon: Target, href: "/matching", tone: "text-emerald-700 bg-emerald-50" },
          { label: "Resumes", value: snapshot.resumes, icon: FileText, href: "/resume-manager", tone: "text-amber-700 bg-amber-50" },
          { label: "Answers remembered", value: snapshot.answers, icon: BookOpenCheck, href: "/answers", tone: "text-cyan-700 bg-cyan-50" },
        ].map((metric) => {
          const Icon = metric.icon;
          return (
            <Link key={metric.label} href={metric.href} className="group flex items-center gap-3 px-4 py-4 transition hover:bg-[#fafbf8]">
              <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${metric.tone}`}><Icon className="h-4 w-4" aria-hidden="true" /></span>
              <span className="min-w-0"><span className="block text-xl font-semibold tracking-tight text-slate-950">{loading ? "—" : metric.value ?? "—"}</span><span className="mt-0.5 block truncate text-[10px] font-medium text-slate-500">{metric.label}</span></span>
              <ArrowRight className="ml-auto h-3.5 w-3.5 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-emerald-800" aria-hidden="true" />
            </Link>
          );
        })}
        </div>
      </section>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Match distribution</CardTitle>
            <CardDescription>{analyzed} analyzed jobs · {matching?.stale_matches ?? 0} stale results</CardDescription>
          </CardHeader>
          <CardContent>
            {!matching || analyzed === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-5">
                <p className="text-sm font-medium text-slate-800">No match data yet</p>
                <p className="mt-1 text-xs text-slate-500">Run matches on tracked jobs to build this view.</p>
                <Link href="/jobs" className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:underline">Go to jobs <ArrowRight className="h-3 w-3" aria-hidden="true" /></Link>
              </div>
            ) : (
              <div className="space-y-4">
                {distribution.map((item) => {
                  const percentage = analyzed ? Math.round((item.value / analyzed) * 100) : 0;
                  return (
                    <div key={item.label}>
                      <div className="mb-1.5 flex items-center justify-between gap-3 text-xs"><span className={`font-medium ${item.text}`}>{item.label}</span><span className="text-slate-600">{item.value} · {percentage}%</span></div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-label={`${item.label} matches`} aria-valuenow={percentage} aria-valuemin={0} aria-valuemax={100}><div className={`h-full rounded-full ${item.tone}`} style={{ width: `${percentage}%` }} /></div>
                    </div>
                  );
                })}
                {matching.stale_matches ? <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{matching.stale_matches} results are stale because job or profile details changed.</p> : null}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div><CardTitle>Recent match results</CardTitle><CardDescription>Use the evidence view to understand each score.</CardDescription></div>
            <Link href="/jobs/ranked" className="text-xs font-medium text-blue-700 hover:underline">Ranked jobs</Link>
          </CardHeader>
          <CardContent>
            {matching?.recent_matches.length ? (
              <div className="divide-y divide-slate-100">
                {matching.recent_matches.slice(0, 5).map((match) => (
                  <Link key={match.id} href={`/jobs/${match.job_id}/match`} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                    <div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{match.job_title}</p><p className="truncate text-xs text-slate-500">{match.company_name} · confidence {match.match_confidence.toFixed(0)}%</p></div>
                    <Badge variant={match.match_category === "high" ? "success" : match.match_category === "medium" ? "warning" : "danger"}>{match.match_score.toFixed(0)}%</Badge>
                  </Link>
                ))}
              </div>
            ) : (
              <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-5 text-sm text-slate-500">Recent match results will appear here after you analyze a job.</p>
            )}
          </CardContent>
        </Card>
      </div>

      <p className="text-xs text-slate-400">This view shows current totals. Application conversion and time-based trends will appear after application tracking is implemented.</p>
    </div>
  );
}
