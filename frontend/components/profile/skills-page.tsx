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
  Select,
  SuccessMessage,
  Textarea,
} from "@/components/ui/field";
import { createSkill, deleteSkill, listSkills, updateSkill } from "@/lib/api-client";
import {
  PROFICIENCY_LEVELS,
  SKILL_CATEGORIES,
  proficiencyLabel,
  skillCategoryLabel,
} from "@/lib/profile-labels";
import type { ProficiencyLevel, Skill, SkillCategory, SkillPayload } from "@/types/api";

interface SkillFormState {
  name: string;
  category: SkillCategory;
  proficiency_level: string;
  years_of_experience: string;
  description: string;
}

const EMPTY_FORM: SkillFormState = {
  name: "",
  category: "other",
  proficiency_level: "",
  years_of_experience: "",
  description: "",
};

function itemToForm(item: Skill): SkillFormState {
  return {
    name: item.name,
    category: item.category,
    proficiency_level: item.proficiency_level ?? "",
    years_of_experience:
      item.years_of_experience === null ? "" : String(item.years_of_experience),
    description: item.description ?? "",
  };
}

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function sortSkills(items: Skill[]): Skill[] {
  return [...items].sort((a, b) => {
    if (a.category !== b.category) return a.category.localeCompare(b.category);
    return a.name.localeCompare(b.name);
  });
}

export function SkillsPage() {
  const [items, setItems] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [form, setForm] = useState<SkillFormState>({ ...EMPTY_FORM });
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const data = await listSkills();
        if (!active) return;
        setItems(sortSkills(data));
      } catch (loadError) {
        if (!active) return;
        setError(loadError instanceof Error ? loadError.message : "Unable to load skills.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  function updateField<K extends keyof SkillFormState>(field: K, value: SkillFormState[K]) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  function openCreate() {
    setForm({ ...EMPTY_FORM });
    setEditingId(null);
    setFormOpen(true);
    setError(null);
    setSuccess(null);
  }

  function openEdit(item: Skill) {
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
    if (!form.name.trim()) {
      setError("Skill name is required.");
      return;
    }
    let years: number | null = null;
    if (form.years_of_experience.trim()) {
      years = Number(form.years_of_experience);
      if (!Number.isFinite(years) || years < 0 || years > 80) {
        setError("Years of experience must be a number between 0 and 80.");
        return;
      }
    }
    const payload: SkillPayload = {
      name: form.name.trim(),
      category: form.category,
      proficiency_level: form.proficiency_level
        ? (form.proficiency_level as ProficiencyLevel)
        : null,
      years_of_experience: years,
      description: emptyToNull(form.description),
    };
    setSaving(true);
    try {
      if (editingId === null) {
        const created = await createSkill(payload);
        setItems((previous) => sortSkills([...previous, created]));
        setSuccess("Skill added.");
      } else {
        const updated = await updateSkill(editingId, payload);
        setItems((previous) =>
          sortSkills(previous.map((item) => (item.id === updated.id ? updated : item))),
        );
        setSuccess("Skill updated.");
      }
      closeForm();
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Unable to save skill.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id: number) {
    setError(null);
    setSuccess(null);
    setDeletingId(id);
    try {
      await deleteSkill(id);
      setItems((previous) => previous.filter((item) => item.id !== id));
      setConfirmDeleteId(null);
      setSuccess("Skill deleted.");
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : "Unable to delete skill.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Skills</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage your technical and professional skills. Proficiency stays empty unless you set it.
          </p>
        </div>
        <Button onClick={openCreate}>Add skill</Button>
      </div>

      <ProfileNav />

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      {formOpen ? (
        <Card data-testid="skill-form-card">
          <CardHeader>
            <CardTitle>{editingId === null ? "Add skill" : "Edit skill"}</CardTitle>
            <CardDescription>Skill name is required. Other fields are optional.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Skill name" htmlFor="skill-name">
                  <Input
                    id="skill-name"
                    value={form.name}
                    onChange={(event) => updateField("name", event.target.value)}
                  />
                </Field>
                <Field label="Category" htmlFor="skill-category">
                  <Select
                    id="skill-category"
                    value={form.category}
                    onChange={(event) =>
                      updateField("category", event.target.value as SkillCategory)
                    }
                  >
                    {SKILL_CATEGORIES.map((category) => (
                      <option key={category.value} value={category.value}>
                        {category.label}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Proficiency level" htmlFor="skill-proficiency">
                  <Select
                    id="skill-proficiency"
                    value={form.proficiency_level}
                    onChange={(event) => updateField("proficiency_level", event.target.value)}
                  >
                    <option value="">Not specified</option>
                    {PROFICIENCY_LEVELS.map((level) => (
                      <option key={level.value} value={level.value}>
                        {level.label}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Years of experience" htmlFor="skill-years">
                  <Input
                    id="skill-years"
                    type="number"
                    min={0}
                    max={80}
                    step="0.5"
                    value={form.years_of_experience}
                    onChange={(event) => updateField("years_of_experience", event.target.value)}
                  />
                </Field>
              </div>
              <Field label="Description" htmlFor="skill-description">
                <Textarea
                  id="skill-description"
                  value={form.description}
                  onChange={(event) => updateField("description", event.target.value)}
                />
              </Field>
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={closeForm}>
                  Cancel
                </Button>
                <Button type="submit" disabled={saving}>
                  {saving ? "Saving..." : editingId === null ? "Add skill" : "Save changes"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="skills-loading" className="text-sm text-slate-500">
              Loading skills...
            </p>
          </CardContent>
        </Card>
      ) : items.length === 0 ? (
        <Card>
          <CardContent>
            <p data-testid="skills-empty" className="text-sm text-slate-500">
              No skills yet. Add a skill to get started.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {items.map((item) => (
            <Card key={item.id} data-testid={`skill-item-${item.id}`}>
              <CardContent className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-semibold text-slate-900">{item.name}</h3>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <Badge variant="info">{skillCategoryLabel(item.category)}</Badge>
                      {item.proficiency_level ? (
                        <Badge variant="neutral">{proficiencyLabel(item.proficiency_level)}</Badge>
                      ) : null}
                      {item.years_of_experience !== null ? (
                        <Badge variant="neutral">{item.years_of_experience} yrs</Badge>
                      ) : null}
                    </div>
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
