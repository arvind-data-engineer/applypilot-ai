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
import { ApiError, getProfile, updateProfile } from "@/lib/api-client";
import {
  splitListInput,
  WORK_ARRANGEMENTS,
} from "@/lib/profile-labels";
import type { Profile, ProfileUpdatePayload, WorkArrangement } from "@/types/api";

interface ProfileFormState {
  full_name: string;
  email: string;
  phone: string;
  city: string;
  state: string;
  country: string;
  linkedin_url: string;
  portfolio_url: string;
  github_url: string;
  headline: string;
  summary: string;
  current_job_title: string;
  current_company: string;
  total_years_experience: string;
  primary_industry: string;
  preferred_job_titles: string;
  preferred_employment_types: string;
  preferred_work_locations: string;
  work_arrangement: string;
  expected_salary: string;
  current_salary: string;
  salary_currency: string;
  notice_period_days: string;
  certifications: string;
  languages: string;
  work_authorization: string;
}

const EMPTY_FORM: ProfileFormState = {
  full_name: "",
  email: "",
  phone: "",
  city: "",
  state: "",
  country: "",
  linkedin_url: "",
  portfolio_url: "",
  github_url: "",
  headline: "",
  summary: "",
  current_job_title: "",
  current_company: "",
  total_years_experience: "",
  primary_industry: "",
  preferred_job_titles: "",
  preferred_employment_types: "",
  preferred_work_locations: "",
  work_arrangement: "",
  expected_salary: "",
  current_salary: "",
  salary_currency: "",
  notice_period_days: "",
  certifications: "",
  languages: "",
  work_authorization: "",
};

function profileToForm(profile: Profile | null): ProfileFormState {
  if (!profile) return { ...EMPTY_FORM };
  return {
    full_name: profile.full_name ?? "",
    email: profile.email ?? "",
    phone: profile.phone ?? "",
    city: profile.city ?? "",
    state: profile.state ?? "",
    country: profile.country ?? "",
    linkedin_url: profile.linkedin_url ?? "",
    portfolio_url: profile.portfolio_url ?? "",
    github_url: profile.github_url ?? "",
    headline: profile.headline ?? "",
    summary: profile.summary ?? "",
    current_job_title: profile.current_job_title ?? "",
    current_company: profile.current_company ?? "",
    total_years_experience:
      profile.total_years_experience === null ? "" : String(profile.total_years_experience),
    primary_industry: profile.primary_industry ?? "",
    preferred_job_titles: (profile.preferred_job_titles ?? []).join(", "),
    preferred_employment_types: (profile.preferred_employment_types ?? []).join(", "),
    preferred_work_locations: (profile.preferred_work_locations ?? []).join(", "),
    work_arrangement: profile.work_arrangement ?? "",
    expected_salary: profile.expected_salary === null ? "" : String(profile.expected_salary),
    current_salary: profile.current_salary === null ? "" : String(profile.current_salary),
    salary_currency: profile.salary_currency ?? "",
    notice_period_days:
      profile.notice_period_days === null ? "" : String(profile.notice_period_days),
    certifications: (profile.certifications ?? []).join(", "),
    languages: (profile.languages ?? []).join(", "),
    work_authorization: profile.work_authorization ?? "",
  };
}

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function parseNumber(value: string, label: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  if (!Number.isFinite(parsed)) {
    throw new Error(`Enter a valid number for ${label}.`);
  }
  return parsed;
}

function parseOptionalList(value: string): string[] | null {
  const items = splitListInput(value);
  return items.length > 0 ? items : null;
}

function formToPayload(form: ProfileFormState): ProfileUpdatePayload {
  const email = emptyToNull(form.email);
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    throw new Error("Enter a valid email address.");
  }
  for (const [label, value] of [
    ["LinkedIn URL", form.linkedin_url],
    ["Portfolio URL", form.portfolio_url],
    ["GitHub URL", form.github_url],
  ] as const) {
    const url = emptyToNull(value);
    if (url && !/^https?:\/\/\S+\.\S+/.test(url)) {
      throw new Error(`${label} must be a full URL starting with http:// or https://.`);
    }
  }
  const currency = emptyToNull(form.salary_currency);
  if (currency && currency.length !== 3) {
    throw new Error("Salary currency must be a 3-letter code, such as USD.");
  }
  const noticePeriod = parseNumber(form.notice_period_days, "notice period");
  if (noticePeriod !== null && (!Number.isInteger(noticePeriod) || noticePeriod < 0)) {
    throw new Error("Notice period must be a whole number of days.");
  }

  return {
    full_name: emptyToNull(form.full_name),
    email,
    phone: emptyToNull(form.phone),
    city: emptyToNull(form.city),
    state: emptyToNull(form.state),
    country: emptyToNull(form.country),
    linkedin_url: emptyToNull(form.linkedin_url),
    portfolio_url: emptyToNull(form.portfolio_url),
    github_url: emptyToNull(form.github_url),
    headline: emptyToNull(form.headline),
    summary: emptyToNull(form.summary),
    current_job_title: emptyToNull(form.current_job_title),
    current_company: emptyToNull(form.current_company),
    total_years_experience: parseNumber(form.total_years_experience, "total years of experience"),
    primary_industry: emptyToNull(form.primary_industry),
    preferred_job_titles: parseOptionalList(form.preferred_job_titles),
    preferred_employment_types: parseOptionalList(form.preferred_employment_types),
    preferred_work_locations: parseOptionalList(form.preferred_work_locations),
    work_arrangement: form.work_arrangement
      ? (form.work_arrangement as WorkArrangement)
      : null,
    expected_salary: parseNumber(form.expected_salary, "expected salary"),
    current_salary: parseNumber(form.current_salary, "current salary"),
    salary_currency: currency ? currency.toUpperCase() : null,
    notice_period_days: noticePeriod,
    certifications: parseOptionalList(form.certifications),
    languages: parseOptionalList(form.languages),
    work_authorization: emptyToNull(form.work_authorization),
  };
}

export function ProfilePage() {
  const [form, setForm] = useState<ProfileFormState>({ ...EMPTY_FORM });
  const [exists, setExists] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const profile = await getProfile();
        if (!active) return;
        setForm(profileToForm(profile));
        setExists(true);
      } catch (loadError) {
        if (!active) return;
        if (loadError instanceof ApiError && loadError.code === "profile_not_found") {
          setForm({ ...EMPTY_FORM });
          setExists(false);
        } else {
          setError(
            loadError instanceof Error ? loadError.message : "Unable to load profile.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [reloadToken]);

  function updateField(field: keyof ProfileFormState, value: string) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    let payload: ProfileUpdatePayload;
    try {
      payload = formToPayload(form);
    } catch (validationError) {
      setError(validationError instanceof Error ? validationError.message : "Invalid input.");
      return;
    }
    setSaving(true);
    try {
      const saved = await updateProfile(payload);
      setForm(profileToForm(saved));
      setExists(true);
      setSuccess("Profile saved.");
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Unable to save profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Profile</h1>
          <p className="mt-1 text-sm text-slate-500">
            Your confirmed professional information. Only you edit these values.
          </p>
        </div>
        {exists === true ? <Badge variant="success">Saved profile</Badge> : null}
      </div>

      <ProfileNav />

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="profile-loading" className="text-sm text-slate-500">
              Loading profile...
            </p>
          </CardContent>
        </Card>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          {exists === false ? (
            <div
              data-testid="profile-empty"
              className="rounded-md border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800"
            >
              You have not created a profile yet. Fill in the fields below and save to
              create your profile. Unknown fields stay empty.
            </div>
          ) : null}
          {error ? <ErrorMessage>{error}</ErrorMessage> : null}
          {success ? <SuccessMessage>{success}</SuccessMessage> : null}
          {exists === null && !error ? (
            <Button variant="outline" size="sm" onClick={() => setReloadToken((v) => v + 1)}>
              Retry
            </Button>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Personal and contact information</CardTitle>
              <CardDescription>All fields are optional.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <Field label="Full name" htmlFor="full_name">
                <Input
                  id="full_name"
                  value={form.full_name}
                  onChange={(event) => updateField("full_name", event.target.value)}
                />
              </Field>
              <Field label="Email" htmlFor="email">
                <Input
                  id="email"
                  type="email"
                  value={form.email}
                  onChange={(event) => updateField("email", event.target.value)}
                />
              </Field>
              <Field label="Phone" htmlFor="phone">
                <Input
                  id="phone"
                  value={form.phone}
                  onChange={(event) => updateField("phone", event.target.value)}
                />
              </Field>
              <Field label="City" htmlFor="city">
                <Input
                  id="city"
                  value={form.city}
                  onChange={(event) => updateField("city", event.target.value)}
                />
              </Field>
              <Field label="State" htmlFor="state">
                <Input
                  id="state"
                  value={form.state}
                  onChange={(event) => updateField("state", event.target.value)}
                />
              </Field>
              <Field label="Country" htmlFor="country">
                <Input
                  id="country"
                  value={form.country}
                  onChange={(event) => updateField("country", event.target.value)}
                />
              </Field>
              <Field label="LinkedIn URL" htmlFor="linkedin_url">
                <Input
                  id="linkedin_url"
                  value={form.linkedin_url}
                  onChange={(event) => updateField("linkedin_url", event.target.value)}
                />
              </Field>
              <Field label="Portfolio URL" htmlFor="portfolio_url">
                <Input
                  id="portfolio_url"
                  value={form.portfolio_url}
                  onChange={(event) => updateField("portfolio_url", event.target.value)}
                />
              </Field>
              <Field label="GitHub URL" htmlFor="github_url">
                <Input
                  id="github_url"
                  value={form.github_url}
                  onChange={(event) => updateField("github_url", event.target.value)}
                />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Professional information</CardTitle>
              <CardDescription>Headline, summary and current role.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <Field label="Professional headline" htmlFor="headline">
                <Input
                  id="headline"
                  value={form.headline}
                  onChange={(event) => updateField("headline", event.target.value)}
                />
              </Field>
              <Field label="Primary industry" htmlFor="primary_industry">
                <Input
                  id="primary_industry"
                  value={form.primary_industry}
                  onChange={(event) => updateField("primary_industry", event.target.value)}
                />
              </Field>
              <div className="sm:col-span-2">
                <Field label="Professional summary" htmlFor="summary">
                  <Textarea
                    id="summary"
                    value={form.summary}
                    onChange={(event) => updateField("summary", event.target.value)}
                  />
                </Field>
              </div>
              <Field label="Current job title" htmlFor="current_job_title">
                <Input
                  id="current_job_title"
                  value={form.current_job_title}
                  onChange={(event) => updateField("current_job_title", event.target.value)}
                />
              </Field>
              <Field label="Current company" htmlFor="current_company">
                <Input
                  id="current_company"
                  value={form.current_company}
                  onChange={(event) => updateField("current_company", event.target.value)}
                />
              </Field>
              <Field label="Total years of experience" htmlFor="total_years_experience">
                <Input
                  id="total_years_experience"
                  type="number"
                  min={0}
                  max={80}
                  step="0.5"
                  value={form.total_years_experience}
                  onChange={(event) =>
                    updateField("total_years_experience", event.target.value)
                  }
                />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Job preferences</CardTitle>
              <CardDescription>Lists use commas to separate values.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <Field label="Preferred job titles" htmlFor="preferred_job_titles" hint="Comma-separated">
                <Input
                  id="preferred_job_titles"
                  value={form.preferred_job_titles}
                  onChange={(event) => updateField("preferred_job_titles", event.target.value)}
                />
              </Field>
              <Field
                label="Preferred employment types"
                htmlFor="preferred_employment_types"
                hint="Comma-separated, for example Full-time, Contract"
              >
                <Input
                  id="preferred_employment_types"
                  value={form.preferred_employment_types}
                  onChange={(event) =>
                    updateField("preferred_employment_types", event.target.value)
                  }
                />
              </Field>
              <Field label="Preferred work locations" htmlFor="preferred_work_locations" hint="Comma-separated">
                <Input
                  id="preferred_work_locations"
                  value={form.preferred_work_locations}
                  onChange={(event) =>
                    updateField("preferred_work_locations", event.target.value)
                  }
                />
              </Field>
              <Field label="Work arrangement" htmlFor="work_arrangement">
                <Select
                  id="work_arrangement"
                  value={form.work_arrangement}
                  onChange={(event) => updateField("work_arrangement", event.target.value)}
                >
                  <option value="">Not specified</option>
                  {WORK_ARRANGEMENTS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Expected salary" htmlFor="expected_salary">
                <Input
                  id="expected_salary"
                  type="number"
                  min={0}
                  step="any"
                  value={form.expected_salary}
                  onChange={(event) => updateField("expected_salary", event.target.value)}
                />
              </Field>
              <Field label="Current salary" htmlFor="current_salary">
                <Input
                  id="current_salary"
                  type="number"
                  min={0}
                  step="any"
                  value={form.current_salary}
                  onChange={(event) => updateField("current_salary", event.target.value)}
                />
              </Field>
              <Field label="Salary currency" htmlFor="salary_currency" hint="3-letter code, for example USD">
                <Input
                  id="salary_currency"
                  maxLength={3}
                  value={form.salary_currency}
                  onChange={(event) => updateField("salary_currency", event.target.value)}
                />
              </Field>
              <Field label="Notice period (days)" htmlFor="notice_period_days">
                <Input
                  id="notice_period_days"
                  type="number"
                  min={0}
                  max={365}
                  value={form.notice_period_days}
                  onChange={(event) => updateField("notice_period_days", event.target.value)}
                />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Additional information</CardTitle>
              <CardDescription>Certifications, languages and work authorization.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <Field label="Certifications" htmlFor="certifications" hint="Comma-separated">
                <Input
                  id="certifications"
                  value={form.certifications}
                  onChange={(event) => updateField("certifications", event.target.value)}
                />
              </Field>
              <Field label="Languages" htmlFor="languages" hint="Comma-separated">
                <Input
                  id="languages"
                  value={form.languages}
                  onChange={(event) => updateField("languages", event.target.value)}
                />
              </Field>
              <Field label="Work authorization" htmlFor="work_authorization">
                <Input
                  id="work_authorization"
                  value={form.work_authorization}
                  onChange={(event) => updateField("work_authorization", event.target.value)}
                />
              </Field>
            </CardContent>
          </Card>

          <div className="flex items-center justify-end gap-3">
            <Button type="submit" disabled={saving || exists === null}>
              {saving ? "Saving..." : exists ? "Save profile" : "Create profile"}
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
