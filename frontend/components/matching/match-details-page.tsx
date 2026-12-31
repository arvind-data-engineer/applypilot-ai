"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorMessage } from "@/components/ui/field";
import { PageIntro } from "@/components/ui/page-intro";
import {
  analyzeJobRequirements,
  getJob,
  getJobMatch,
  runJobMatch,
  refreshJobMatch,
} from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import type { Job, MatchResponse } from "@/types/api";

export function MatchDetailsPage() {
  const params = useParams<{ id: string }>();
  const jobId = Number(params.id);
  const [job, setJob] = useState<Job | null>(null);
  const [match, setMatch] = useState<MatchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [j, m] = await Promise.all([getJob(jobId), getJobMatch(jobId).catch(() => null)]);
      setJob(j);
      setMatch(m);
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to load match details."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  async function analyze() {
    setRunning(true);
    setError(null);
    try {
      await analyzeJobRequirements(jobId, true);
      await load();
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to analyze requirements."));
    } finally {
      setRunning(false);
    }
  }

  async function runMatch(force = false) {
    setRunning(true);
    setError(null);
    try {
      const result = force
        ? await refreshJobMatch(jobId)
        : await runJobMatch(jobId, { force: false });
      setMatch(result);
    } catch (err) {
      setError(apiErrorMessage(err, "Unable to run match."));
    } finally {
      setRunning(false);
    }
  }

  if (loading) {
    return (
      <Card>
        <CardContent>
          <p data-testid="match-loading" className="text-sm text-slate-500">
            Loading match details...
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-5" data-testid="match-details">
      <PageIntro eyebrow="ROLE MATCH REPORT" title={job ? job.title : "Job match"} description={job ? `${job.company_name}${job.job_location ? ` · ${job.job_location}` : ""}` : "Compare a role with your verified profile and review the evidence."} />

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}

      <div className="flex flex-wrap gap-2">
        <Button onClick={analyze} disabled={running}>
          Analyze requirements
        </Button>
        <Button onClick={() => runMatch(false)} disabled={running}>
          Run match
        </Button>
        <Button variant="outline" onClick={() => runMatch(true)} disabled={running}>
          Refresh match
        </Button>
      </div>

      {match ? (
        <>
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                Match score
                <Badge variant={match.match_category === "high" ? "success" : match.match_category === "medium" ? "warning" : "danger"}>
                  {match.match_score.toFixed(1)}%
                </Badge>
                {match.stale ? <Badge variant="warning">Stale</Badge> : null}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p>Confidence: {match.match_confidence.toFixed(1)}%</p>
              <p>Data completeness: {match.data_completeness.toFixed(1)}%</p>
              <p>Category: {match.match_category}</p>
              <div className="mt-2 space-y-1">
                {Object.entries(match.category_scores).map(([key, value]) => (
                  <div key={key} className="flex justify-between">
                    <span className="text-slate-600">{key}</span>
                    <span className="font-medium">
                      {value === null ? "Not scored" : `${value.toFixed(2)}%`}
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {match.missing_skills.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Missing skills</CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="list-disc pl-5 text-sm text-slate-700">
                  {match.missing_skills.map((skill, idx) => (
                    <li key={idx}>{skill}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ) : null}

          {match.matching_strengths.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Strengths</CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="list-disc pl-5 text-sm text-slate-700">
                  {match.matching_strengths.map((s, idx) => (
                    <li key={idx}>{s}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ) : null}

          {match.potential_concerns.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Concerns</CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="list-disc pl-5 text-sm text-slate-700">
                  {match.potential_concerns.map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Evidence</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {match.evidence.map((row) => (
                <div key={row.id} className="rounded border border-slate-100 p-3 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-medium text-slate-900">{row.requirement}</p>
                    <Badge variant={row.match_type === "EXACT" || row.match_type === "ALIAS" ? "success" : row.match_type === "RELATED" ? "warning" : "danger"}>
                      {row.match_type}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{row.explanation}</p>
                  {row.user_evidence ? (
                    <p className="mt-1 text-xs text-slate-500">You: {row.user_evidence}</p>
                  ) : null}
                  {row.job_evidence ? (
                    <p className="mt-1 text-xs text-slate-500">Job: {row.job_evidence}</p>
                  ) : null}
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      ) : (
        <Card>
          <CardContent>
            <p data-testid="match-empty" className="text-sm text-slate-500">
              No match yet. Analyze requirements and run a match.
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
