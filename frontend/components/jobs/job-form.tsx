"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";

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
  Textarea,
} from "@/components/ui/field";
import {
  EMPLOYMENT_TYPE_OPTIONS,
  JOB_FIELD_LABELS,
  SALARY_PERIOD_OPTIONS,
  WORKPLACE_TYPE_OPTIONS,
} from "@/lib/job-labels";
import type {
  EmploymentType,
  Job,
  JobPayload,
  JobPreview,
  SalaryPeriod,
  WorkplaceType,
} from "@/types/api";

export interface JobFormValues {
  title: string;
  company_name: string;
  company_website: string;
  company_location: string;
  job_location: string;
  country: string;
  employment_type: string;
  workplace_type: string;
  experience_level: string;
  minimum_experience_years: string;
  maximum_experience_years: string;
  salary_min: string;
  salary_max: string;
  salary_currency: string;
  salary_period: string;
  posted_at: string;
  expires_at: string;
  application_url: string;
  description: string;
  responsibilities: string;
  requirements: string;
  qualifications: string;
  benefits: string;
}

export const EMPTY_JOB_FORM: JobFormValues = {
  title: "",
  company_name: "",
  company_website: "",
  company_location: "",
  job_location: "",
  country: "",
  employment_type: "",
  workplace_type: "unknown",
  experience_level: "",
  minimum_experience_years: "",
  maximum_experience_years: "",
  salary_min: "",
  salary_max: "",
  salary_currency: "",
  salary_period: "",
  posted_at: "",
  expires_at: "",
  application_url: "",
  description: "",
  responsibilities: "",
  requirements: "",
  qualifications: "",
  benefits: "",
};

function dateInputValue(value: string | null | undefined): string {
  if (!value) return "";
  return value.slice(0, 10);
}

function numberValue(value: number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function textValue(value: string | null | undefined): string {
  return value ?? "";
}

export function jobSourceToFormValues(source: Partial<Job | JobPreview> | null): JobFormValues {
  if (!source) return { ...EMPTY_JOB_FORM };
  return {
    title: textValue(source.title),
    company_name: textValue(source.company_name),
    company_website: textValue(source.company_website),
    company_location: textValue(source.company_location),
    job_location: textValue(source.job_location),
    country: textValue(source.country),
    employment_type: textValue(source.employment_type),
    workplace_type: source.workplace_type || "unknown",
    experience_level: textValue(source.experience_level),
    minimum_experience_years: numberValue(source.minimum_experience_years),
    maximum_experience_years: numberValue(source.maximum_experience_years),
    salary_min: numberValue(source.salary_min),
    salary_max: numberValue(source.salary_max),
    salary_currency: textValue(source.salary_currency),
    salary_period: textValue(source.salary_period),
    posted_at: dateInputValue(source.posted_at),
    expires_at: dateInputValue(source.expires_at),
    application_url: textValue(source.application_url),
    description: textValue(source.description),
    responsibilities: textValue(source.responsibilities),
    requirements: textValue(source.requirements),
    qualifications: textValue(source.qualifications),
    benefits: textValue(source.benefits),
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
  if (parsed < 0) {
    throw new Error(`${label} cannot be negative.`);
  }
  return parsed;
}

function validateHttpUrl(value: string, label: string): void {
  if (!/^https?:\/\//i.test(value)) {
    throw new Error(`${label} must start with http:// or https://.`);
  }
  try {
    const parsed = new URL(value);
    if (!parsed.hostname || /\s/.test(value)) {
      throw new Error("bad url");
    }
  } catch {
    throw new Error(`${label} must be a valid URL.`);
  }
}

export function formValuesToJobPayload(values: JobFormValues): JobPayload {
  const title = values.title.trim();
  const companyName = values.company_name.trim();
  if (!title) throw new Error("Job title is required.");
  if (!companyName) throw new Error("Company name is required.");

  const companyWebsite = emptyToNull(values.company_website);
  if (companyWebsite) validateHttpUrl(companyWebsite, "Company website");
  const applicationUrl = emptyToNull(values.application_url);
  if (applicationUrl) validateHttpUrl(applicationUrl, "Application URL");

  const salaryMin = parseNumber(values.salary_min, "minimum salary");
  const salaryMax = parseNumber(values.salary_max, "maximum salary");
  if (salaryMin !== null && salaryMax !== null && salaryMax < salaryMin) {
    throw new Error("Maximum salary cannot be less than minimum salary.");
  }
  const expMin = parseNumber(values.minimum_experience_years, "minimum experience");
  const expMax = parseNumber(values.maximum_experience_years, "maximum experience");
  if (expMin !== null && expMax !== null && expMax < expMin) {
    throw new Error("Maximum experience cannot be less than minimum experience.");
  }
  if (expMin !== null && expMin > 80) {
    throw new Error("Experience cannot be more than 80 years.");
  }
  if (expMax !== null && expMax > 80) {
    throw new Error("Experience cannot be more than 80 years.");
  }

  const postedAt = emptyToNull(values.posted_at);
  const expiresAt = emptyToNull(values.expires_at);
  if (postedAt && expiresAt && expiresAt < postedAt) {
    throw new Error("Expiry date cannot be earlier than posting date.");
  }

  const currency = emptyToNull(values.salary_currency);
  if (currency && !/^[A-Za-z]{3}$/.test(currency)) {
    throw new Error("Use a three-letter currency code, such as USD.");
  }

  return {
    title,
    company_name: companyName,
    company_website: companyWebsite,
    company_location: emptyToNull(values.company_location),
    job_location: emptyToNull(values.job_location),
    country: emptyToNull(values.country),
    employment_type: values.employment_type
      ? (values.employment_type as EmploymentType)
      : null,
    workplace_type: (values.workplace_type || "unknown") as WorkplaceType,
    experience_level: emptyToNull(values.experience_level),
    minimum_experience_years: expMin,
    maximum_experience_years: expMax,
    salary_min: salaryMin,
    salary_max: salaryMax,
    salary_currency: currency ? currency.toUpperCase() : null,
    salary_period: values.salary_period ? (values.salary_period as SalaryPeriod) : null,
    posted_at: postedAt,
    expires_at: expiresAt,
    application_url: applicationUrl,
    description: emptyToNull(values.description),
    responsibilities: emptyToNull(values.responsibilities),
    requirements: emptyToNull(values.requirements),
    qualifications: emptyToNull(values.qualifications),
    benefits: emptyToNull(values.benefits),
  };
}

interface JobFormProps {
  initialValues?: JobFormValues;
  submitLabel: string;
  onSubmit: (payload: JobPayload) => Promise<void> | void;
  error?: string | null;
  missingFields?: string[];
  onPayloadChange?: (payload: JobPayload | null) => void;
  extraActions?: ReactNode;
  formTestId?: string;
}

export function JobForm({
  initialValues,
  submitLabel,
  onSubmit,
  error,
  missingFields = [],
  onPayloadChange,
  extraActions,
  formTestId = "job-form",
}: JobFormProps) {
  const [values, setValues] = useState<JobFormValues>(initialValues ?? { ...EMPTY_JOB_FORM });
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!onPayloadChange) return;
    try {
      onPayloadChange(formValuesToJobPayload(values));
    } catch {
      onPayloadChange(null);
    }
  }, [values, onPayloadChange]);

  function updateField(field: keyof JobFormValues, value: string) {
    setValues((previous) => ({ ...previous, [field]: value }));
  }

  function hintFor(fieldName: string): string | undefined {
    return missingFields.includes(fieldName)
      ? "Missing from the source. Add it if you know it."
      : undefined;
  }

  function isMissing(fieldName: string): boolean {
    return missingFields.includes(fieldName);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setValidationError(null);
    let payload: JobPayload;
    try {
      payload = formValuesToJobPayload(values);
    } catch (validationFailure) {
      setValidationError(
        validationFailure instanceof Error ? validationFailure.message : "Invalid input.",
      );
      return;
    }
    setSubmitting(true);
    try {
      await onSubmit(payload);
    } finally {
      setSubmitting(false);
    }
  }

  const combinedError = validationError ?? error;

  return (
    <form onSubmit={handleSubmit} className="space-y-5" noValidate data-testid={formTestId}>
      {combinedError ? <ErrorMessage>{combinedError}</ErrorMessage> : null}

      <Card>
        <CardHeader>
          <CardTitle>Job basics</CardTitle>
          <CardDescription>Job title and company name are required.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div data-missing={isMissing("title") || undefined}>
            <Field label="Job title *" htmlFor="job-title" hint={hintFor("title")}>
              <Input
                id="job-title"
                value={values.title}
                onChange={(event) => updateField("title", event.target.value)}
              />
            </Field>
          </div>
          <div data-missing={isMissing("company_name") || undefined}>
            <Field label="Company name *" htmlFor="job-company" hint={hintFor("company_name")}>
              <Input
                id="job-company"
                value={values.company_name}
                onChange={(event) => updateField("company_name", event.target.value)}
              />
            </Field>
          </div>
          <Field
            label="Company website"
            htmlFor="job-company-website"
            hint={hintFor("company_website")}
          >
            <Input
              id="job-company-website"
              type="url"
              placeholder="https://company.example.com"
              value={values.company_website}
              onChange={(event) => updateField("company_website", event.target.value)}
            />
          </Field>
          <Field label="Company location" htmlFor="job-company-location">
            <Input
              id="job-company-location"
              value={values.company_location}
              onChange={(event) => updateField("company_location", event.target.value)}
            />
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Location and work type</CardTitle>
          <CardDescription>Unknown workplace type stays “Unknown”.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div data-missing={isMissing("job_location") || undefined}>
            <Field label="Job location" htmlFor="job-location" hint={hintFor("job_location")}>
              <Input
                id="job-location"
                value={values.job_location}
                onChange={(event) => updateField("job_location", event.target.value)}
              />
            </Field>
          </div>
          <Field label="Country" htmlFor="job-country" hint={hintFor("country")}>
            <Input
              id="job-country"
              value={values.country}
              onChange={(event) => updateField("country", event.target.value)}
            />
          </Field>
          <Field
            label="Workplace type"
            htmlFor="job-workplace-type"
            hint={hintFor("workplace_type")}
          >
            <Select
              id="job-workplace-type"
              value={values.workplace_type}
              onChange={(event) => updateField("workplace_type", event.target.value)}
            >
              {WORKPLACE_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field
            label="Employment type"
            htmlFor="job-employment-type"
            hint={hintFor("employment_type")}
          >
            <Select
              id="job-employment-type"
              value={values.employment_type}
              onChange={(event) => updateField("employment_type", event.target.value)}
            >
              <option value="">Not specified</option>
              {EMPLOYMENT_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Experience level" htmlFor="job-experience-level">
            <Input
              id="job-experience-level"
              placeholder="Entry, Mid, Senior"
              value={values.experience_level}
              onChange={(event) => updateField("experience_level", event.target.value)}
            />
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Experience and salary</CardTitle>
          <CardDescription>
            Optional. Leave empty when the source does not state a value.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Minimum experience (years)" htmlFor="job-min-experience">
            <Input
              id="job-min-experience"
              type="number"
              min={0}
              max={80}
              step="0.5"
              value={values.minimum_experience_years}
              onChange={(event) =>
                updateField("minimum_experience_years", event.target.value)
              }
            />
          </Field>
          <Field label="Maximum experience (years)" htmlFor="job-max-experience">
            <Input
              id="job-max-experience"
              type="number"
              min={0}
              max={80}
              step="0.5"
              value={values.maximum_experience_years}
              onChange={(event) =>
                updateField("maximum_experience_years", event.target.value)
              }
            />
          </Field>
          <Field label="Minimum salary" htmlFor="job-salary-min" hint={hintFor("salary_min")}>
            <Input
              id="job-salary-min"
              type="number"
              min={0}
              step="any"
              value={values.salary_min}
              onChange={(event) => updateField("salary_min", event.target.value)}
            />
          </Field>
          <Field label="Maximum salary" htmlFor="job-salary-max" hint={hintFor("salary_max")}>
            <Input
              id="job-salary-max"
              type="number"
              min={0}
              step="any"
              value={values.salary_max}
              onChange={(event) => updateField("salary_max", event.target.value)}
            />
          </Field>
          <Field label="Salary currency" htmlFor="job-salary-currency" hint="3-letter code">
            <Input
              id="job-salary-currency"
              maxLength={3}
              value={values.salary_currency}
              onChange={(event) => updateField("salary_currency", event.target.value)}
            />
          </Field>
          <Field label="Salary period" htmlFor="job-salary-period">
            <Select
              id="job-salary-period"
              value={values.salary_period}
              onChange={(event) => updateField("salary_period", event.target.value)}
            >
              <option value="">Not specified</option>
              {SALARY_PERIOD_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Posting details</CardTitle>
          <CardDescription>Application URL, posting date and expiry date.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field label="Application URL" htmlFor="job-application-url" hint={hintFor("application_url")}>
            <Input
              id="job-application-url"
              type="url"
              placeholder="https://jobs.example.com/posting"
              value={values.application_url}
              onChange={(event) => updateField("application_url", event.target.value)}
            />
          </Field>
          <Field label="Posted date" htmlFor="job-posted-at" hint={hintFor("posted_at")}>
            <Input
              id="job-posted-at"
              type="date"
              value={values.posted_at}
              onChange={(event) => updateField("posted_at", event.target.value)}
            />
          </Field>
          <Field label="Expiry date" htmlFor="job-expires-at">
            <Input
              id="job-expires-at"
              type="date"
              value={values.expires_at}
              onChange={(event) => updateField("expires_at", event.target.value)}
            />
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Job description</CardTitle>
          <CardDescription>
            Original text is kept as entered. Unknown sections stay empty.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="Description" htmlFor="job-description" hint={hintFor("description")}>
            <Textarea
              id="job-description"
              className="min-h-40"
              value={values.description}
              onChange={(event) => updateField("description", event.target.value)}
            />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Responsibilities" htmlFor="job-responsibilities">
              <Textarea
                id="job-responsibilities"
                value={values.responsibilities}
                onChange={(event) => updateField("responsibilities", event.target.value)}
              />
            </Field>
            <Field label="Requirements" htmlFor="job-requirements">
              <Textarea
                id="job-requirements"
                value={values.requirements}
                onChange={(event) => updateField("requirements", event.target.value)}
              />
            </Field>
            <Field label="Qualifications" htmlFor="job-qualifications">
              <Textarea
                id="job-qualifications"
                value={values.qualifications}
                onChange={(event) => updateField("qualifications", event.target.value)}
              />
            </Field>
            <Field label="Benefits" htmlFor="job-benefits">
              <Textarea
                id="job-benefits"
                value={values.benefits}
                onChange={(event) => updateField("benefits", event.target.value)}
              />
            </Field>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-end gap-2">
        {extraActions}
        <Button type="submit" disabled={submitting}>
          {submitting ? "Saving..." : submitLabel}
        </Button>
      </div>
    </form>
  );
}

export function missingFieldLabels(missingFields: string[]): string[] {
  return missingFields.map((field) => JOB_FIELD_LABELS[field] ?? field);
}
