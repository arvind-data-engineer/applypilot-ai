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
  Label,
} from "@/components/ui/field";
import {
  createEducation,
  deleteEducation,
  listEducation,
  updateEducation,
} from "@/lib/api-client";
import { formatDate } from "@/lib/profile-labels";
import type { Education, EducationPayload } from "@/types/api";

interface EducationFormState {
  institution_name: string;
  degree: string;
  field_of_study: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  grade: string;
  description: string;
}

const EMPTY_FORM: EducationFormState = {
  institution_name: "",
  degree: "",
  field_of_study: "",
  start_date: "",
  end_date: "",
  is_current: false,
  grade: "",
  description: "",
};

function itemToForm(item: Education): EducationFormState {
  return {
    institution_name: item.institution_name,
    degree: item.degree ?? "",
    field_of_study: item.field_of_study ?? "",
    start_date: item.start_date ?? "",
    end_date: item.end_date ?? "",
    is_current: item.is_current,
    grade: item.grade ?? "",
    description: item.description ?? "",
  };
}

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function sortEducation(items: Education[]): Education[] {
  return [...items].sort((a, b) => {
    if (a.start_date === b.start_date) return b.id - a.id;
    if (a.start_date === null) return 1;
    if (b.start_date === null) return -1;
    return a.start_date < b.start_date ? 1 : -1;
  });
}

export function EducationPage() {
  const [items, setItems] = useState<Education[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [form, setForm] = useState<EducationFormState>({ ...EMPTY_FORM });
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const data = await listEducation();
        if (!active) return;
        setItems(sortEducation(data));
      } catch (loadError) {
        if (!active) return;
        setError(
          loadError instanceof Error ? loadError.message : "Unable to load education history.",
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

  function updateField<K extends keyof EducationFormState>(
    field: K,
    value: EducationFormState[K],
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

  function openEdit(item: Education) {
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
    if (!form.institution_name.trim()) {
      setError("Institution name is required.");
      return;
    }
    const startDate = emptyToNull(form.start_date);
    const endDate = form.is_current ? null : emptyToNull(form.end_date);
    if (startDate && endDate && endDate < startDate) {
      setError("End date cannot be earlier than start date.");
      return;
    }
    const payload: EducationPayload = {
      institution_name: form.institution_name.trim(),
      degree: emptyToNull(form.degree),
      field_of_study: emptyToNull(form.field_of_study),
      start_date: startDate,
      end_date: endDate,
      is_current: form.is_current,
      grade: emptyToNull(form.grade),
      description: emptyToNull(form.description),
    };
    setSaving(true);
    try {
      if (editingId === null) {
        const created = await createEducation(payload);
        setItems((previous) => sortEducation([...previous, created]));
        setSuccess("Education record added.");
      } else {
        const updated = await updateEducation(editingId, payload);
        setItems((previous) =>
          sortEducation(previous.map((item) => (item.id === updated.id ? updated : item))),
        );
        setSuccess("Education record updated.");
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
      await deleteEducation(id);
      setItems((previous) => previous.filter((item) => item.id !== id));
      setConfirmDeleteId(null);
      setSuccess("Education record deleted.");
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
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Education</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage your education history. Incomplete records are allowed.
          </p>
        </div>
        <Button onClick={openCreate}>Add education</Button>
      </div>

      <ProfileNav />

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      {formOpen ? (
        <Card data-testid="education-form-card">
          <CardHeader>
            <CardTitle>
              {editingId === null ? "Add education record" : "Edit education record"}
            </CardTitle>
            <CardDescription>Only the institution name is required.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Institution name" htmlFor="edu-institution">
                  <Input
                    id="edu-institution"
                    value={form.institution_name}
                    onChange={(event) => updateField("institution_name", event.target.value)}
                  />
                </Field>
                <Field label="Degree" htmlFor="edu-degree">
                  <Input
                    id="edu-degree"
                    value={form.degree}
                    onChange={(event) => updateField("degree", event.target.value)}
                  />
                </Field>
                <Field label="Field of study" htmlFor="edu-field">
                  <Input
                    id="edu-field"
                    value={form.field_of_study}
                    onChange={(event) => updateField("field_of_study", event.target.value)}
                  />
                </Field>
                <Field label="Grade or percentage" htmlFor="edu-grade">
                  <Input
                    id="edu-grade"
                    value={form.grade}
                    onChange={(event) => updateField("grade", event.target.value)}
                  />
                </Field>
                <Field label="Start date" htmlFor="edu-start">
                  <Input
                    id="edu-start"
                    type="date"
                    value={form.start_date}
                    onChange={(event) => updateField("start_date", event.target.value)}
                  />
                </Field>
                <Field label="End date" htmlFor="edu-end">
                  <Input
                    id="edu-end"
                    type="date"
                    value={form.is_current ? "" : form.end_date}
                    disabled={form.is_current}
                    onChange={(event) => updateField("end_date", event.target.value)}
                  />
                </Field>
              </div>
              <div className="flex items-center gap-2">
                <input
                  id="edu-current"
                  type="checkbox"
                  checked={form.is_current}
                  onChange={(event) => {
                    updateField("is_current", event.target.checked);
                    if (event.target.checked) updateField("end_date", "");
                  }}
                />
                <Label htmlFor="edu-current">Currently studying</Label>
              </div>
              <Field label="Description" htmlFor="edu-description">
                <Textarea
                  id="edu-description"
                  value={form.description}
                  onChange={(event) => updateField("description", event.target.value)}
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
            <p data-testid="education-loading" className="text-sm text-slate-500">
              Loading education history...
            </p>
          </CardContent>
        </Card>
      ) : items.length === 0 ? (
        <Card>
          <CardContent>
            <p data-testid="education-empty" className="text-sm text-slate-500">
              No education records yet. Add your first qualification.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id} data-testid={`education-item-${item.id}`}>
              <CardContent className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-slate-900">
                        {item.degree ?? "Degree not specified"}
                      </h3>
                      {item.is_current ? <Badge variant="success">Currently studying</Badge> : null}
                    </div>
                    <p className="text-sm text-slate-600">
                      {item.institution_name}
                      {item.field_of_study ? ` · ${item.field_of_study}` : ""}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatDate(item.start_date)} –{" "}
                      {item.is_current ? "Present" : formatDate(item.end_date)}
                      {item.grade ? ` · Grade: ${item.grade}` : ""}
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
                {item.description ? (
                  <p className="text-sm text-slate-600">{item.description}</p>
                ) : null}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
