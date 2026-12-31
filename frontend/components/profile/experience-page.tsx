"use client";

import { useEffect, useState, type FormEvent } from "react";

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
  SuccessMessage,
  Textarea,
} from "@/components/ui/field";
import {
  createExperience,
  deleteExperience,
  listExperiences,
  updateExperience,
} from "@/lib/api-client";
import { formatDate, splitListInput } from "@/lib/profile-labels";
import type { Experience, ExperiencePayload } from "@/types/api";

interface ExperienceFormState {
  company_name: string;
  job_title: string;
  employment_type: string;
  location: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  responsibilities: string;
  achievements: string;
  technologies: string;
}

const EMPTY_FORM: ExperienceFormState = {
  company_name: "",
  job_title: "",
  employment_type: "",
  location: "",
  start_date: "",
  end_date: "",
  is_current: false,
  responsibilities: "",
  achievements: "",
  technologies: "",
};

function itemToForm(item: Experience): ExperienceFormState {
  return {
    company_name: item.company_name,
    job_title: item.job_title,
    employment_type: item.employment_type ?? "",
    location: item.location ?? "",
    start_date: item.start_date,
    end_date: item.end_date ?? "",
    is_current: item.is_current,
    responsibilities: item.responsibilities ?? "",
    achievements: item.achievements ?? "",
    technologies: item.technologies.join(", "),
  };
}

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function sortExperiences(items: Experience[]): Experience[] {
  return [...items].sort((a, b) => {
    if (a.start_date === b.start_date) return b.id - a.id;
    return a.start_date < b.start_date ? 1 : -1;
  });
}

export function ExperiencePage() {
  const [items, setItems] = useState<Experience[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [form, setForm] = useState<ExperienceFormState>({ ...EMPTY_FORM });
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const data = await listExperiences();
        if (!active) return;
        setItems(sortExperiences(data));
      } catch (loadError) {
        if (!active) return;
        setError(
          loadError instanceof Error ? loadError.message : "Unable to load employment history.",
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  function updateField<K extends keyof ExperienceFormState>(
    field: K,
    value: ExperienceFormState[K],
  ) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  function openCreate() {
    setForm({ ...EMPTY_FORM });
    setEditingId(null);
    setFormOpen(true);
    setError(null);
    setSuccess(null);
  }

  function openEdit(item: Experience) {
    setForm(itemToForm(item));
    setEditingId(item.id);
    setFormOpen(true);
    setError(null);
    setSuccess(null);
  }

  function closeForm() {
    setFormOpen(false);
    setEditingId(null);
    setForm({ ...EMPTY_FORM });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    if (!form.company_name.trim()) {
      setError("Company name is required.");
      return;
    }
    if (!form.job_title.trim()) {
      setError("Job title is required.");
      return;
    }
    if (!form.start_date) {
      setError("Start date is required.");
      return;
    }
    const endDate = form.is_current ? null : emptyToNull(form.end_date);
    if (endDate && endDate < form.start_date) {
      setError("End date cannot be earlier than start date.");
      return;
    }
    const payload: ExperiencePayload = {
      company_name: form.company_name.trim(),
      job_title: form.job_title.trim(),
      employment_type: emptyToNull(form.employment_type),
      location: emptyToNull(form.location),
      start_date: form.start_date,
      end_date: endDate,
      is_current: form.is_current,
      responsibilities: emptyToNull(form.responsibilities),
      achievements: emptyToNull(form.achievements),
      technologies: splitListInput(form.technologies),
    };
    setSaving(true);
    try {
      if (editingId === null) {
        const created = await createExperience(payload);
        setItems((previous) => sortExperiences([...previous, created]));
        setSuccess("Employment record added.");
      } else {
        const updated = await updateExperience(editingId, payload);
        setItems((previous) =>
          sortExperiences(previous.map((item) => (item.id === updated.id ? updated : item))),
        );
        setSuccess("Employment record updated.");
      }
      closeForm();
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Unable to save record.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id: number) {
    setError(null);
    setSuccess(null);
    setDeletingId(id);
    try {
      await deleteExperience(id);
      setItems((previous) => previous.filter((item) => item.id !== id));
      setConfirmDeleteId(null);
      setSuccess("Employment record deleted.");
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : "Unable to delete record.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Experience</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage your employment history. Each record keeps its own dates and current status.
          </p>
        </div>
        <Button onClick={openCreate}>Add experience</Button>
      </div>

      <ProfileNav />

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      {formOpen ? (
        <Card data-testid="experience-form-card">
          <CardHeader>
            <CardTitle>{editingId === null ? "Add employment record" : "Edit employment record"}</CardTitle>
            <CardDescription>Only company name, job title and start date are required.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Company name" htmlFor="exp-company">
                  <Input
                    id="exp-company"
                    value={form.company_name}
                    onChange={(event) => updateField("company_name", event.target.value)}
                  />
                </Field>
                <Field label="Job title" htmlFor="exp-title">
                  <Input
                    id="exp-title"
                    value={form.job_title}
                    onChange={(event) => updateField("job_title", event.target.value)}
                  />
                </Field>
                <Field label="Employment type" htmlFor="exp-type">
                  <Input
                    id="exp-type"
                    placeholder="Full-time"
                    value={form.employment_type}
                    onChange={(event) => updateField("employment_type", event.target.value)}
                  />
                </Field>
                <Field label="Location" htmlFor="exp-location">
                  <Input
                    id="exp-location"
                    value={form.location}
                    onChange={(event) => updateField("location", event.target.value)}
                  />
                </Field>
                <Field label="Start date" htmlFor="exp-start">
                  <Input
                    id="exp-start"
                    type="date"
                    value={form.start_date}
                    onChange={(event) => updateField("start_date", event.target.value)}
                  />
                </Field>
                <Field label="End date" htmlFor="exp-end">
                  <Input
                    id="exp-end"
                    type="date"
                    value={form.is_current ? "" : form.end_date}
                    disabled={form.is_current}
                    onChange={(event) => updateField("end_date", event.target.value)}
                  />
                </Field>
              </div>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  id="exp-current"
                  type="checkbox"
                  checked={form.is_current}
                  onChange={(event) => {
                    updateField("is_current", event.target.checked);
                    if (event.target.checked) updateField("end_date", "");
                  }}
                />
                Currently working here
              </label>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Responsibilities" htmlFor="exp-responsibilities">
                  <Textarea
                    id="exp-responsibilities"
                    value={form.responsibilities}
                    onChange={(event) => updateField("responsibilities", event.target.value)}
                  />
                </Field>
                <Field label="Achievements" htmlFor="exp-achievements">
                  <Textarea
                    id="exp-achievements"
                    value={form.achievements}
                    onChange={(event) => updateField("achievements", event.target.value)}
                  />
                </Field>
              </div>
              <Field label="Technologies and skills used" htmlFor="exp-technologies" hint="Comma-separated">
                <Input
                  id="exp-technologies"
                  value={form.technologies}
                  onChange={(event) => updateField("technologies", event.target.value)}
                />
              </Field>
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={closeForm}>
                  Cancel
                </Button>
                <Button type="submit" disabled={saving}>
                  {saving ? "Saving..." : editingId === null ? "Add record" : "Save changes"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="experience-loading" className="text-sm text-slate-500">
              Loading employment history...
            </p>
          </CardContent>
        </Card>
      ) : items.length === 0 ? (
        <Card>
          <CardContent>
            <p data-testid="experience-empty" className="text-sm text-slate-500">
              No employment records yet. Add your first role.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id} data-testid={`experience-item-${item.id}`}>
              <CardContent className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-slate-900">
                        {item.job_title}
                      </h3>
                      {item.is_current ? <Badge variant="success">Current</Badge> : null}
                    </div>
                    <p className="text-sm text-slate-600">
                      {item.company_name}
                      {item.location ? ` · ${item.location}` : ""}
                      {item.employment_type ? ` · ${item.employment_type}` : ""}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatDate(item.start_date)} –{" "}
                      {item.is_current ? "Present" : formatDate(item.end_date)}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="sm" onClick={() => openEdit(item)}>
                      Edit
                    </Button>
                    {confirmDeleteId === item.id ? (
                      <>
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-red-200 text-red-700 hover:bg-red-50"
                          disabled={deletingId === item.id}
                          onClick={() => handleDelete(item.id)}
                        >
                          {deletingId === item.id ? "Deleting..." : "Confirm delete"}
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setConfirmDeleteId(null)}>
                          Cancel
                        </Button>
                      </>
                    ) : (
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-red-200 text-red-700 hover:bg-red-50"
                        onClick={() => setConfirmDeleteId(item.id)}
                      >
                        Delete
                      </Button>
                    )}
                  </div>
                </div>
                {item.technologies.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {item.technologies.map((technology) => (
                      <Badge key={technology} variant="info">
                        {technology}
                      </Badge>
                    ))}
                  </div>
                ) : null}
                {item.responsibilities ? (
                  <p className="text-sm text-slate-600">{item.responsibilities}</p>
                ) : null}
                {item.achievements ? (
                  <p className="text-sm text-slate-600">{item.achievements}</p>
                ) : null}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
