"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { BookOpenCheck, Plus, RefreshCw, Search, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorMessage, Field, Input, SuccessMessage, Textarea } from "@/components/ui/field";
import { deleteSavedAnswer, listSavedAnswers, rememberSavedAnswer } from "@/lib/api-client";
import { apiErrorMessage } from "@/lib/job-errors";
import type { SavedAnswer } from "@/types/api";

export function AnswerLibraryPage() {
  const [answers, setAnswers] = useState<SavedAnswer[]>([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editAnswer, setEditAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setAnswers(await listSavedAnswers());
    } catch (loadError) {
      setError(apiErrorMessage(loadError, "Unable to load saved answers."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load, refreshToken]);

  const visibleAnswers = useMemo(() => {
    const normalized = search.trim().toLocaleLowerCase();
    if (!normalized) return answers;
    return answers.filter((item) => `${item.question} ${item.answer}`.toLocaleLowerCase().includes(normalized));
  }, [answers, search]);

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const saved = await rememberSavedAnswer({ question, answer });
      setAnswers((current) => [saved, ...current.filter((item) => item.id !== saved.id)]);
      setQuestion("");
      setAnswer("");
      setSuccess("Answer saved for future matching questions.");
    } catch (saveError) {
      setError(apiErrorMessage(saveError, "Unable to save this answer."));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(item: SavedAnswer) {
    setBusyId(item.id);
    setError(null);
    setSuccess(null);
    try {
      await deleteSavedAnswer(item.id);
      setAnswers((current) => current.filter((answerItem) => answerItem.id !== item.id));
      setSuccess("Saved answer forgotten.");
    } catch (deleteError) {
      setError(apiErrorMessage(deleteError, "Unable to forget this answer."));
    } finally {
      setBusyId(null);
    }
  }

  async function handleUpdate(item: SavedAnswer) {
    setBusyId(item.id);
    setError(null);
    setSuccess(null);
    try {
      const updated = await rememberSavedAnswer({ question: item.question, answer: editAnswer });
      setAnswers((current) => current.map((answerItem) => answerItem.id === item.id ? updated : answerItem));
      setEditingId(null);
      setEditAnswer("");
      setSuccess("Saved answer updated.");
    } catch (updateError) {
      setError(apiErrorMessage(updateError, "Unable to update this answer."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6" data-testid="answer-library">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Saved answers</h1>
          <p className="mt-1 text-sm text-slate-500">Keep answers to recurring application questions in your local answer bank.</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="info">{answers.length} remembered</Badge>
          <Button type="button" variant="outline" size="sm" onClick={() => setRefreshToken((current) => current + 1)} disabled={loading}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" /> Refresh
          </Button>
        </div>
      </div>

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Plus className="h-4 w-4 text-blue-600" aria-hidden="true" />Add an answer</CardTitle>
          <CardDescription>ApplyPilot can suggest it when the same question appears again. You can edit or remove it later.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-4">
            <Field label="Application question" htmlFor="answer-question">
              <Input id="answer-question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={2000} required placeholder="For example: What is your notice period?" />
            </Field>
            <Field label="Your answer" htmlFor="answer-text">
              <Textarea id="answer-text" value={answer} onChange={(event) => setAnswer(event.target.value)} maxLength={10000} required rows={4} />
            </Field>
            <Button type="submit" disabled={saving || !question.trim() || !answer.trim()}>{saving ? "Saving…" : "Save answer"}</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Answer history</CardTitle>
          <CardDescription>Saved question and answer pairs stay on this machine.</CardDescription>
          <div className="relative mt-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden="true" />
            <Input aria-label="Search saved answers" className="pl-9" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search questions and answers" />
          </div>
        </CardHeader>
        <CardContent>
          {loading ? <p className="text-sm text-slate-500">Loading saved answers…</p> : visibleAnswers.length ? (
            <div className="space-y-3">
              {visibleAnswers.map((item) => (
                <article key={item.id} className="rounded-xl border border-slate-200 p-4">
                  <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                    <div className="min-w-0 flex-1">
                      <h2 className="text-sm font-semibold text-slate-900">{item.question}</h2>
                      {editingId === item.id ? (
                        <div className="mt-2 space-y-2">
                          <Textarea aria-label={`Edit answer for ${item.question}`} value={editAnswer} onChange={(event) => setEditAnswer(event.target.value)} rows={4} />
                          <div className="flex gap-2">
                            <Button type="button" size="sm" onClick={() => void handleUpdate(item)} disabled={busyId === item.id || !editAnswer.trim()}>{busyId === item.id ? "Saving…" : "Save changes"}</Button>
                            <Button type="button" size="sm" variant="outline" onClick={() => setEditingId(null)}>Cancel</Button>
                          </div>
                        </div>
                      ) : <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{item.answer}</p>}
                      <p className="mt-3 text-xs text-slate-500">Used {item.use_count} {item.use_count === 1 ? "time" : "times"}{item.last_used_at ? ` · Last used ${new Date(item.last_used_at).toLocaleDateString()}` : ""}</p>
                    </div>
                    {editingId !== item.id ? <div className="flex shrink-0 gap-2">
                      <Button type="button" variant="outline" size="sm" onClick={() => { setEditingId(item.id); setEditAnswer(item.answer); }} disabled={busyId === item.id}>Edit</Button>
                      <Button type="button" variant="outline" size="sm" onClick={() => void handleDelete(item)} disabled={busyId === item.id}><Trash2 className="h-4 w-4" aria-hidden="true" /> {busyId === item.id ? "Forgetting…" : "Forget"}</Button>
                    </div> : null}
                  </div>
                </article>
              ))}
            </div>
          ) : answers.length ? (
            <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-5 text-sm text-slate-500">No saved answers match “{search}”.</p>
          ) : (
            <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-5">
              <p className="text-sm font-medium text-slate-800">No answers remembered yet</p>
              <p className="mt-1 text-xs text-slate-500">Save one here or answer a new question in the Chrome extension and leave Remember checked.</p>
              <p className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue-700"><BookOpenCheck className="h-3.5 w-3.5" aria-hidden="true" />Stored locally on this machine</p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
