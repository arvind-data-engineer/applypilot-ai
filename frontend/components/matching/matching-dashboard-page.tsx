"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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

  async function load() {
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
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, []);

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
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Job Matching</h1>
        <p className="mt-1 text-sm text-slate-500">
          AI-assisted matching between jobs and your verified profile.
        </p>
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
      ) : dashboard ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Analyzed jobs</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-semibold" data-testid="analyzed-jobs">
                  {dashboard.analyzed_jobs}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">High matches</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-semibold" data-testid="high-match-jobs">
                  {dashboard.high_match_jobs}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Medium matches</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-semibold" data-testid="medium-match-jobs">
                  {dashboard.medium_match_jobs}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Low matches</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-2xl font-semibold" data-testid="low-match-jobs">
                  {dashboard.low_match_jobs}
                </p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Stale matches: {dashboard.stale_matches}</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-slate-600">
                Total jobs: {dashboard.total_jobs}. Requirement analyses: {dashboard.requirement_analyses}.
              </p>
              <div className="mt-3 space-y-2">
                {dashboard.recent_matches.map((match) => (
                  <div key={match.id} className="flex items-center justify-between gap-2 rounded border border-slate-100 px-3 py-2">
                    <div>
                      <p className="text-sm font-medium text-slate-900">{match.job_title}</p>
                      <p className="text-xs text-slate-500">{match.company_name}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={match.match_category === "high" ? "success" : match.match_category === "medium" ? "warning" : "danger"}>
                        {match.match_score.toFixed(1)}%
                      </Badge>
                      {match.stale ? <Badge variant="warning">Stale</Badge> : null}
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {weights ? (
            <Card>
              <CardHeader>
                <CardTitle>Scoring weights (total: {total})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {(["skills", "experience", "responsibilities", "education", "preferences"] as const).map((key) => (
                  <div key={key} className="flex items-center gap-3">
                    <label className="w-32 text-sm text-slate-700">{key}</label>
                    <input
                      type="number"
                      value={weights[key]}
                      onChange={(e) =>
                        setWeights({ ...weights, [key]: Number(e.target.value) })
                      }
                      className="w-20 rounded border border-slate-200 px-2 py-1 text-sm"
                    />
                  </div>
                ))}
                <Button onClick={saveWeights} disabled={saving || total !== 100}>
                  {saving ? "Saving..." : "Save weights"}
                </Button>
                {total !== 100 ? (
                  <p className="text-xs text-red-600">Weights must total 100.</p>
                ) : null}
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
