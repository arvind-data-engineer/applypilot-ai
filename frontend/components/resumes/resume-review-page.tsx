"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ProfileNav } from "@/components/profile/profile-nav";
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
  ErrorMessage,
  Field,
  Input,
  Select,
  SuccessMessage,
} from "@/components/ui/field";
import {
  confirmExtraction,
  extractResume,
  getExtraction,
  getResume,
} from "@/lib/api-client";
import {
  EXTRACTION_ITEM_STATUS_LABELS,
  EXTRACTION_STATUS_LABELS,
  SKILL_CATEGORIES,
  extractionStatusVariant,
  formatDateTime,
  formatFileSize,
} from "@/lib/profile-labels";
import type {
  ConfirmItemPayload,
  Extraction,
  ExtractionItem,
  Resume,
} from "@/types/api";

const PROFILE_FIELD_LABELS: Record<string, string> = {
  full_name: "Full name",
  email: "Email",
  phone: "Phone",
  linkedin_url: "LinkedIn URL",
  github_url: "GitHub URL",
};

function stringValue(value: unknown): string {
  return typeof value === "string" ? value : value === null || value === undefined ? "" : String(value);
}

function itemDraftValue(item: ExtractionItem): Record<string, unknown> {
  return structuredClone(item.suggested_value ?? {});
}

function describeValue(item: ExtractionItem, value: Record<string, unknown>): string {
  if (item.item_type === "profile_field") {
    return stringValue(value.value) || "—";
  }
  if (item.item_type === "skill") {
    return stringValue(value.name) || "—";
  }
  if (item.item_type === "experience") {
    const parts = [
      stringValue(value.job_title),
      stringValue(value.company_name),
      [stringValue(value.start_date), value.is_current ? "Present" : stringValue(value.end_date)]
        .filter(Boolean)
        .join(" – "),
    ].filter(Boolean);
    return parts.join(" · ") || "—";
  }
  const parts = [
    stringValue(value.degree),
    stringValue(value.institution_name),
    [stringValue(value.start_date), value.is_current ? "Present" : stringValue(value.end_date)]
      .filter(Boolean)
      .join(" – "),
  ].filter(Boolean);
  return parts.join(" · ") || "—";
}

export function ResumeReviewPage({ resumeId }: { resumeId: number }) {
  const [resume, setResume] = useState<Resume | null>(null);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [items, setItems] = useState<ExtractionItem[]>([]);
  const [drafts, setDrafts] = useState<Record<number, Record<string, unknown>>>({});
  const [selected, setSelected] = useState<Record<number, boolean>>({});
  const [overwrite, setOverwrite] = useState<Record<number, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [extracting, setExtracting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  function applyExtraction(data: Extraction) {
    setExtraction(data);
    setItems(data.items);
    const nextDrafts: Record<number, Record<string, unknown>> = {};
    for (const item of data.items) {
      nextDrafts[item.id] = itemDraftValue(item);
    }
    setDrafts(nextDrafts);
    setSelected({});
    setOverwrite({});
  }

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [resumeData, extractionData] = await Promise.all([
          getResume(resumeId),
          getExtraction(resumeId).catch(() => null),
        ]);
        if (!active) return;
        setResume(resumeData);
        if (extractionData) {
          applyExtraction(extractionData);
        } else {
          setExtraction(null);
          setItems([]);
        }
      } catch (loadError) {
        if (!active) return;
        setError(loadError instanceof Error ? loadError.message : "Unable to load resume.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [resumeId]);

  async function handleRunExtraction() {
    setError(null);
    setSuccess(null);
    setExtracting(true);
    try {
      const data = await extractResume(resumeId);
      applyExtraction(data);
      const refreshed = await getResume(resumeId);
      setResume(refreshed);
      setSuccess("Extraction completed. Review the suggestions below.");
    } catch (extractError) {
      setError(
        extractError instanceof Error ? extractError.message : "Unable to extract resume text.",
      );
    } finally {
      setExtracting(false);
    }
  }

  function updateDraft(itemId: number, key: string, value: unknown) {
    setDrafts((previous) => ({
      ...previous,
      [itemId]: { ...(previous[itemId] ?? {}), [key]: value },
    }));
  }

  function toggleSelected(itemId: number, checked: boolean) {
    setSelected((previous) => ({ ...previous, [itemId]: checked }));
  }

  async function handleConfirmSelected() {
    setError(null);
    setSuccess(null);
    const chosen = items.filter(
      (item) => item.status === "suggested" && selected[item.id],
    );
    if (chosen.length === 0) {
      setError("Select at least one extracted item to confirm.");
      return;
    }
    const payloadItems: ConfirmItemPayload[] = chosen.map((item) => ({
      item_id: item.id,
      action: "confirm",
      value: drafts[item.id] ?? item.suggested_value,
      overwrite_existing: Boolean(overwrite[item.id]),
    }));
    setSubmitting(true);
    try {
      const result = await confirmExtraction(resumeId, payloadItems);
      setItems(result.items);
      setSelected({});
      setOverwrite({});
      const notes = [`Applied ${result.applied} confirmed item(s) to your profile.`];
      if (result.skipped.length > 0) notes.push(...result.skipped);
      setSuccess(notes.join(" "));
      const refreshed = await getResume(resumeId);
      setResume(refreshed);
    } catch (confirmError) {
      setError(
        confirmError instanceof Error
          ? confirmError.message
          : "Unable to confirm selected items.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReject(itemId: number) {
    setError(null);
    setSuccess(null);
    setSubmitting(true);
    try {
      const result = await confirmExtraction(resumeId, [{ item_id: itemId, action: "reject" }]);
      setItems(result.items);
      setSelected((previous) => ({ ...previous, [itemId]: false }));
      setSuccess("Suggestion rejected. Your profile was not changed.");
    } catch (rejectError) {
      setError(
        rejectError instanceof Error ? rejectError.message : "Unable to reject suggestion.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-5">
        <ProfileNav />
        <Card>
          <CardContent>
            <p data-testid="review-loading" className="text-sm text-slate-500">
              Loading resume...
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!resume) {
    return (
      <div className="space-y-5">
        <ProfileNav />
        <ErrorMessage>{error ?? "Resume not found."}</ErrorMessage>
        <Link href="/resume-manager" className="text-sm font-medium text-blue-600 hover:underline">
          Back to Resume Manager
        </Link>
      </div>
    );
  }

  const status = extraction?.status ?? resume.extraction_status;
  const pendingCount = items.filter((item) => item.status === "suggested").length;
  const confirmedCount = items.filter((item) => item.status === "confirmed").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Resume review
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Review extracted information and confirm only what is correct.
          </p>
        </div>
        <Link
          href="/resume-manager"
          className="text-sm font-medium text-blue-600 hover:underline"
        >
          Back to Resume Manager
        </Link>
      </div>

      <ProfileNav />

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle>{resume.original_filename}</CardTitle>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="neutral">Version {resume.version_number}</Badge>
              {resume.is_active ? <Badge variant="success">Active</Badge> : null}
              <Badge variant={extractionStatusVariant(status)}>
                {EXTRACTION_STATUS_LABELS[status] ?? status}
              </Badge>
            </div>
          </div>
          <CardDescription>
            {resume.file_type.toUpperCase()} · {formatFileSize(resume.file_size_bytes)} · Uploaded{" "}
            {formatDateTime(resume.uploaded_at)}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid gap-2 text-sm text-slate-600 sm:grid-cols-2">
            <p>
              <span className="text-slate-500">Extracted at:</span>{" "}
              {formatDateTime(resume.extracted_at)}
            </p>
            <p>
              <span className="text-slate-500">SHA-256:</span>{" "}
              <span className="font-mono text-xs">{resume.sha256.slice(0, 24)}…</span>
            </p>
          </div>
          {resume.extraction_error || extraction?.error_message ? (
            <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {extraction?.error_message ?? resume.extraction_error}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={handleRunExtraction} disabled={extracting}>
              {extracting ? "Extracting..." : "Run extraction again"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Extracted text</CardTitle>
          <CardDescription>
            Raw text from the document. This is not verified profile data.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {extraction?.extracted_text ? (
            <details>
              <summary className="cursor-pointer text-sm font-medium text-blue-600">
                View extracted text
              </summary>
              <pre
                data-testid="extracted-text"
                className="mt-3 max-h-72 overflow-auto whitespace-pre-wrap rounded-md bg-slate-50 p-3 text-xs text-slate-700"
              >
                {extraction.extracted_text}
              </pre>
            </details>
          ) : (
            <p className="text-sm text-slate-500">
              {status === "FAILED"
                ? "Text extraction failed. You can try extraction again."
                : "No readable text was extracted from this document."}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Extracted information</CardTitle>
              <CardDescription>
                Unverified suggestions ({pendingCount} pending, {confirmedCount} confirmed). Nothing
                changes in your profile until you confirm it.
              </CardDescription>
            </div>
            <Button
              onClick={handleConfirmSelected}
              disabled={submitting || pendingCount === 0}
            >
              {submitting ? "Saving..." : "Apply selected to profile"}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {items.length === 0 ? (
            <p data-testid="review-empty" className="text-sm text-slate-500">
              No structured suggestions were identified. Review the extracted text manually.
            </p>
          ) : (
            items.map((item) => {
              const draft = drafts[item.id] ?? item.suggested_value;
              const isSuggested = item.status === "suggested";
              return (
                <div
                  key={item.id}
                  data-testid={`extraction-item-${item.id}`}
                  className="rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {isSuggested ? (
                        <input
                          type="checkbox"
                          aria-label={`Select ${item.label}`}
                          checked={Boolean(selected[item.id])}
                          onChange={(event) => toggleSelected(item.id, event.target.checked)}
                        />
                      ) : null}
                      <h3 className="text-sm font-semibold text-slate-900">{item.label}</h3>
                      <Badge
                        variant={
                          item.status === "confirmed"
                            ? "success"
                            : item.status === "rejected"
                              ? "danger"
                              : "warning"
                        }
                      >
                        {EXTRACTION_ITEM_STATUS_LABELS[item.status] ?? item.status}
                      </Badge>
                      {item.has_conflict ? (
                        <Badge variant="danger">Conflict with profile</Badge>
                      ) : null}
                    </div>
                    {isSuggested ? (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={submitting}
                        onClick={() => handleReject(item.id)}
                      >
                        Reject
                      </Button>
                    ) : null}
                  </div>

                  {isSuggested ? (
                    <div className="mt-3 space-y-3">
                      {item.has_conflict ? (
                        <div className="space-y-2 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                          <p>
                            Your profile currently has:{" "}
                            <span className="font-semibold">{item.existing_value}</span>
                          </p>
                          <label className="flex items-center gap-2 font-medium">
                            <input
                              type="checkbox"
                              aria-label={`Overwrite existing ${item.label}`}
                              checked={Boolean(overwrite[item.id])}
                              onChange={(event) =>
                                setOverwrite((previous) => ({
                                  ...previous,
                                  [item.id]: event.target.checked,
                                }))
                              }
                            />
                            Overwrite the existing profile value
                          </label>
                        </div>
                      ) : null}
                      {renderEditor(item, draft, updateDraft)}
                      {item.evidence ? (
                        <p className="text-xs text-slate-400">Source: {item.evidence}</p>
                      ) : null}
                    </div>
                  ) : (
                    <div className="mt-2 space-y-1">
                      <p className="text-sm text-slate-700">
                        {describeValue(item, (item.reviewed_value ?? item.suggested_value) as Record<string, unknown>)}
                      </p>
                      {item.evidence ? (
                        <p className="text-xs text-slate-400">Source: {item.evidence}</p>
                      ) : null}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function renderEditor(
  item: ExtractionItem,
  draft: Record<string, unknown>,
  updateDraft: (itemId: number, key: string, value: unknown) => void,
) {
  if (item.item_type === "profile_field") {
    const field = item.field_name ?? "full_name";
    return (
      <Field label={PROFILE_FIELD_LABELS[field] ?? item.label} htmlFor={`item-${item.id}-value`}>
        <Input
          id={`item-${item.id}-value`}
          value={stringValue(draft.value)}
          onChange={(event) => updateDraft(item.id, "value", event.target.value)}
        />
      </Field>
    );
  }
  if (item.item_type === "skill") {
    return (
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Skill name" htmlFor={`item-${item.id}-name`}>
          <Input
            id={`item-${item.id}-name`}
            value={stringValue(draft.name)}
            onChange={(event) => updateDraft(item.id, "name", event.target.value)}
          />
        </Field>
        <Field label="Category" htmlFor={`item-${item.id}-category`}>
          <Select
            id={`item-${item.id}-category`}
            value={stringValue(draft.category) || "other"}
            onChange={(event) => updateDraft(item.id, "category", event.target.value)}
          >
            {SKILL_CATEGORIES.map((category) => (
              <option key={category.value} value={category.value}>
                {category.label}
              </option>
            ))}
          </Select>
        </Field>
      </div>
    );
  }
  if (item.item_type === "experience") {
    const isCurrent = Boolean(draft.is_current);
    return (
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Job title" htmlFor={`item-${item.id}-job_title`}>
          <Input
            id={`item-${item.id}-job_title`}
            value={stringValue(draft.job_title)}
            onChange={(event) => updateDraft(item.id, "job_title", event.target.value)}
          />
        </Field>
        <Field label="Company" htmlFor={`item-${item.id}-company_name`}>
          <Input
            id={`item-${item.id}-company_name`}
            value={stringValue(draft.company_name)}
            onChange={(event) => updateDraft(item.id, "company_name", event.target.value)}
          />
        </Field>
        <Field label="Start date" htmlFor={`item-${item.id}-start_date`}>
          <Input
            id={`item-${item.id}-start_date`}
            type="date"
            value={stringValue(draft.start_date)}
            onChange={(event) => updateDraft(item.id, "start_date", event.target.value)}
          />
        </Field>
        <Field label="End date" htmlFor={`item-${item.id}-end_date`}>
          <Input
            id={`item-${item.id}-end_date`}
            type="date"
            disabled={isCurrent}
            value={isCurrent ? "" : stringValue(draft.end_date)}
            onChange={(event) => updateDraft(item.id, "end_date", event.target.value || null)}
          />
        </Field>
        <Field label="Location" htmlFor={`item-${item.id}-location`}>
          <Input
            id={`item-${item.id}-location`}
            value={stringValue(draft.location)}
            onChange={(event) =>
              updateDraft(item.id, "location", event.target.value || null)
            }
          />
        </Field>
        <label className="flex items-center gap-2 self-end text-sm text-slate-700">
          <input
            type="checkbox"
            checked={isCurrent}
            onChange={(event) => {
              updateDraft(item.id, "is_current", event.target.checked);
              if (event.target.checked) updateDraft(item.id, "end_date", null);
            }}
          />
          Currently working here
        </label>
      </div>
    );
  }
  const isCurrent = Boolean(draft.is_current);
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label="Institution" htmlFor={`item-${item.id}-institution_name`}>
        <Input
          id={`item-${item.id}-institution_name`}
          value={stringValue(draft.institution_name)}
          onChange={(event) => updateDraft(item.id, "institution_name", event.target.value)}
        />
      </Field>
      <Field label="Degree" htmlFor={`item-${item.id}-degree`}>
        <Input
          id={`item-${item.id}-degree`}
          value={stringValue(draft.degree)}
          onChange={(event) => updateDraft(item.id, "degree", event.target.value || null)}
        />
      </Field>
      <Field label="Start date" htmlFor={`item-${item.id}-edu-start_date`}>
        <Input
          id={`item-${item.id}-edu-start_date`}
          type="date"
          value={stringValue(draft.start_date)}
          onChange={(event) => updateDraft(item.id, "start_date", event.target.value || null)}
        />
      </Field>
      <Field label="End date" htmlFor={`item-${item.id}-edu-end_date`}>
        <Input
          id={`item-${item.id}-edu-end_date`}
          type="date"
          disabled={isCurrent}
          value={isCurrent ? "" : stringValue(draft.end_date)}
          onChange={(event) => updateDraft(item.id, "end_date", event.target.value || null)}
        />
      </Field>
      <label className="flex items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          checked={isCurrent}
          onChange={(event) => {
            updateDraft(item.id, "is_current", event.target.checked);
            if (event.target.checked) updateDraft(item.id, "end_date", null);
          }}
        />
        Currently studying
      </label>
    </div>
  );
}
