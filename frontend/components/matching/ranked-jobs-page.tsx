"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowRight, RefreshCw, Target } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorMessage } from "@/components/ui/field";
import { listRankedJobs } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import type { RankedJobListResponse } from "@/types/api";

export function RankedJobsPage() {
  const [data, setData] = useState<RankedJobListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [refreshToken, setRefreshToken] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await listRankedJobs({ sort: "score_desc", page, page_size: 20 });
      setData(result);
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to load ranked jobs."));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load, refreshToken]);

  const items = data?.items ?? [];

  return (
    <div className="space-y-5" data-testid="ranked-jobs">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Ranked jobs</h1>
          <p className="mt-1 text-sm text-slate-500">Your highest scoring jobs first, with confidence and freshness visible.</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => setRefreshToken((current) => current + 1)} disabled={loading}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" /> Refresh ranking
        </Button>
      </div>

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="ranked-loading" className="text-sm text-slate-500">
              Loading ranked jobs...
            </p>
          </CardContent>
        </Card>
      ) : error ? null : items.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-start gap-3 p-6 sm:flex-row sm:items-center sm:justify-between">
            <div><h2 className="text-sm font-semibold text-slate-900">Your ranking is empty</h2><p data-testid="ranked-empty" className="mt-1 text-sm text-slate-500">Add jobs and run a match to see them ranked here.</p></div>
            <div className="flex gap-2"><Link href="/jobs/add" className="inline-flex h-9 items-center gap-2 rounded-md bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700"><Target className="h-4 w-4" aria-hidden="true" /> Add a job</Link><Link href="/jobs" className="inline-flex h-9 items-center rounded-md border border-slate-200 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50">Browse jobs</Link></div>
          </CardContent>
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <div><CardTitle>Best fit for your profile</CardTitle><CardDescription>{data?.total ?? items.length} ranked jobs · sorted by match score</CardDescription></div>
              <Link href="/matching" className="text-xs font-medium text-blue-700 hover:underline">Matching settings</Link>
            </CardHeader>
            <CardContent className="space-y-3">
              {items.map((item, index) => {
                const rank = (page - 1) * (data?.page_size ?? 20) + index + 1;
                return (
                  <article key={item.match.id} data-testid={`ranked-item-${item.match.id}`} className="rounded-xl border border-slate-200 p-4 transition hover:border-blue-200">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex min-w-0 gap-3">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-600">#{rank}</span>
                        <div className="min-w-0">
                          <Link href={`/jobs/${item.job.id}`} className="block truncate text-sm font-semibold text-blue-700 hover:underline">{item.job.title}</Link>
                          <p className="mt-0.5 truncate text-xs text-slate-600">{item.job.company_name}{item.job.job_location ? ` · ${item.job.job_location}` : ""}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2"><Badge variant={item.match.match_category === "high" ? "success" : item.match.match_category === "medium" ? "warning" : "danger"}>{item.match.match_score.toFixed(0)}% match</Badge>{item.match.stale ? <Badge variant="warning">Refresh</Badge> : null}</div>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                      <span className="text-xs text-slate-500">Confidence {item.match.match_confidence.toFixed(0)}% · {item.match.data_completeness.toFixed(0)}% data coverage</span>
                      <Link href={`/jobs/${item.job.id}/match`} className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:underline">Review evidence <ArrowRight className="h-3 w-3" aria-hidden="true" /></Link>
                    </div>
                    {item.match.matching_strengths[0] ? <p className="mt-2 text-xs text-slate-600">Strongest signal: {item.match.matching_strengths[0]}</p> : null}
                  </article>
                );
              })}
            </CardContent>
          </Card>
          {data && data.total > 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-slate-500">Page {data.page} of {data.pages} ({data.total} ranked jobs)</p>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" disabled={loading || page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))}><ArrowLeft className="h-4 w-4" aria-hidden="true" /> Previous</Button>
                <Button variant="outline" size="sm" disabled={loading || page >= data.pages} onClick={() => setPage((current) => current + 1)}>Next <ArrowRight className="h-4 w-4" aria-hidden="true" /></Button>
              </div>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
