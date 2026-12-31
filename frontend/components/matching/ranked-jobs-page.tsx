"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { ErrorMessage } from "@/components/ui/field";
import { listRankedJobs } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import type { RankedJobListResponse } from "@/types/api";

export function RankedJobsPage() {
  const [data, setData] = useState<RankedJobListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const result = await listRankedJobs({ sort: "score_desc", page: 1, page_size: 20 });
      setData(result);
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to load ranked jobs."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, []);

  const items = data?.items ?? [];

  return (
    <div className="space-y-5" data-testid="ranked-jobs">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Ranked jobs</h1>
        <p className="mt-1 text-sm text-slate-500">
          Jobs ranked by match score.
        </p>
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
      ) : items.length === 0 ? (
        <Card>
          <CardContent>
            <p data-testid="ranked-empty" className="text-sm text-slate-500">
              No ranked jobs yet. Run matches on your jobs first.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.match.id} data-testid={`ranked-item-${item.match.id}`}>
              <CardContent className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link
                      href={`/jobs/${item.job.id}`}
                      className="text-base font-semibold text-blue-700 hover:underline"
                    >
                      {item.job.title}
                    </Link>
                    <p className="text-sm text-slate-700">{item.job.company_name}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={item.match.match_category === "high" ? "success" : item.match.match_category === "medium" ? "warning" : "danger"}>
                      {item.match.match_score.toFixed(1)}%
                    </Badge>
                    {item.match.stale ? <Badge variant="warning">Stale</Badge> : null}
                  </div>
                </div>
                <Link
                  href={`/jobs/${item.job.id}/match`}
                  className="text-xs text-blue-700 hover:underline"
                >
                  View match details
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
