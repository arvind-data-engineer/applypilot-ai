"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { RefreshCw, Target } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorMessage } from "@/components/ui/field";
import { getMatchingDashboard, getMatchingSettings, updateMatchingSettings } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import type {
  MatchingDashboardResponse,
  MatchingWeights,
} from "@/types/api";

export function MatchingDashboardPage() {
  const [dashboard, setDashboard] = useState<MatchingDashboardResponse | null>(null);
  const [weights, setWeights] = useState<MatchingWeights | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [d, s] = await Promise.all([getMatchingDashboard(), getMatchingSettings()]);
      setDashboard(d);
      setWeights(s.weights);
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to load matching dashboard."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load, refreshToken]);

  function refreshDashboard() {
    setRefreshToken((current) => current + 1);
  }

  async function saveWeights() {
    if (!weights) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await updateMatchingSettings({ weights });
      setWeights(updated.weights);
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to save weights."));
    } finally {
      setSaving(false);
    }
  }

  const total = weights
    ? weights.skills + weights.experience + weights.responsibilities + weights.education + weights.preferences
    : 0;

  return (
    <div className="space-y-5" data-testid="matching-dashboard">
      <div>
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Job Matching</h1>
            <p className="mt-1 text-sm text-slate-500">See how tracked jobs line up with your verified profile.</p>
          </div>
          <Button variant="outline" size="sm" onClick={refreshDashboard} disabled={loading}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" /> Refresh matches
          </Button>
        </div>
      </div>

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="matching-loading" className="text-sm text-slate-500">
              Loading matching dashboard...
            </p>
          </CardContent>
        </Card>
      ) : error ? null : dashboard ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Jobs analyzed", value: dashboard.analyzed_jobs, testId: "analyzed-jobs", tone: "text-blue-700" },
              { label: "Strong matches", value: dashboard.high_match_jobs, testId: "high-match-jobs", tone: "text-emerald-700" },
              { label: "Possible matches", value: dashboard.medium_match_jobs, testId: "medium-match-jobs", tone: "text-amber-700" },
              { label: "Low matches", value: dashboard.low_match_jobs, testId: "low-match-jobs", tone: "text-slate-700" },
            ].map((item) => (
              <Card key={item.testId}>
                <CardContent className="p-4">
                  <p className="text-xs font-medium text-slate-500">{item.label}</p>
                  <p className={`mt-2 text-2xl font-semibold ${item.tone}`} data-testid={item.testId}>{item.value}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          {dashboard.total_jobs === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-start gap-3 p-6 sm:flex-row sm:items-center sm:justify-between">
                <div><h2 className="text-sm font-semibold text-slate-900">Start with a job posting</h2><p className="mt-1 text-sm text-slate-500">Add a job and ApplyPilot can compare it with your profile.</p></div>
                <Link href="/jobs/add" className="inline-flex h-9 items-center gap-2 rounded-md bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700"><Target className="h-4 w-4" aria-hidden="true" /> Add a job</Link>
              </CardContent>
            </Card>
          ) : dashboard.analyzed_jobs === 0 ? (
            <Card><CardContent className="flex flex-col items-start gap-3 p-6 sm:flex-row sm:items-center sm:justify-between"><div><h2 className="text-sm font-semibold text-slate-900">Jobs are ready to compare</h2><p className="mt-1 text-sm text-slate-500">Run a match from a job detail page to get a score and evidence.</p></div><Link href="/jobs" className="text-xs font-semibold text-blue-700 hover:underline">Open jobs</Link></CardContent></Card>
          ) : null}

          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <div><CardTitle>Recent match results</CardTitle><CardDescription>{dashboard.total_jobs} jobs tracked · {dashboard.requirement_analyses} requirement analyses</CardDescription></div>
              {dashboard.stale_matches ? <Badge variant="warning">{dashboard.stale_matches} need refresh</Badge> : <Badge variant="success">Up to date</Badge>}
            </CardHeader>
            <CardContent>
              {dashboard.recent_matches.length ? (
                <div className="grid gap-2 md:grid-cols-2">
                  {dashboard.recent_matches.map((match) => (
                    <Link key={match.id} href={`/jobs/${match.job_id}/match`} className="rounded-lg border border-slate-200 p-3 transition hover:border-blue-200 hover:bg-blue-50/30">
                      <div className="flex items-start justify-between gap-3"><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{match.job_title}</p><p className="truncate text-xs text-slate-500">{match.company_name}</p></div><Badge variant={match.match_category === "high" ? "success" : match.match_category === "medium" ? "warning" : "danger"}>{match.match_score.toFixed(0)}%</Badge></div>
                      <div className="mt-3 flex items-center justify-between gap-2"><span className="text-[11px] text-slate-500">Confidence {match.match_confidence.toFixed(0)}%</span>{match.stale ? <Badge variant="warning">Refresh recommended</Badge> : <span className="text-[11px] text-emerald-700">Current</span>}</div>
                    </Link>
                  ))}
                </div>
              ) : <p data-testid="matching-empty" className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-5 text-sm text-slate-500">No match results yet. Add a job and run a match to see it here.</p>}
            </CardContent>
          </Card>

          {weights ? (
            <Card>
              <CardHeader>
                <CardTitle>What matters in a match</CardTitle>
                <CardDescription>Adjust the score balance. Weights must total 100.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {(["skills", "experience", "responsibilities", "education", "preferences"] as const).map((key) => (
                  <div key={key} className="grid grid-cols-[120px_1fr_52px] items-center gap-3">
                    <label htmlFor={`weight-${key}`} className="text-sm capitalize text-slate-700">{key}</label>
                    <input
                      id={`weight-${key}`}
                      type="range"
                      min={0}
                      max={100}
                      step={5}
                      value={weights[key]}
                      onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) })}
                      className="h-2 w-full cursor-pointer accent-blue-600"
                    />
                    <input
                      aria-label={`${key} weight percentage`}
                      type="number"
                      min={0}
                      max={100}
                      step={1}
                      value={weights[key]}
                      onChange={(e) =>
                        setWeights({ ...weights, [key]: Number(e.target.value) })
                      }
                      className="w-full rounded-md border border-slate-200 px-2 py-1.5 text-sm"
                    />
                  </div>
                ))}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <p className={`text-sm font-medium ${total === 100 ? "text-emerald-700" : "text-red-600"}`}>Total: {total}%</p>
                  <Button onClick={saveWeights} disabled={saving || total !== 100}>{saving ? "Saving…" : "Save scoring weights"}</Button>
                </div>
              </CardContent>
            </Card>
          ) : null}
        </>
      ) : (
        <Card>
          <CardContent>
            <p data-testid="matching-empty" className="text-sm text-slate-500">
              No matching data yet.
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
