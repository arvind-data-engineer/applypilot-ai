import type { EmploymentType, JobStatus, SalaryPeriod, WorkplaceType } from "@/types/api";

export const JOB_STATUS_OPTIONS: { value: JobStatus; label: string }[] = [
  { value: "NEW", label: "New" },
  { value: "SAVED", label: "Saved" },
  { value: "REVIEW_LATER", label: "Review later" },
  { value: "DISMISSED", label: "Dismissed" },
  { value: "ARCHIVED", label: "Archived" },
];

export const JOB_STATUS_LABELS: Record<JobStatus, string> = {
  NEW: "New",
  SAVED: "Saved",
  REVIEW_LATER: "Review later",
  DISMISSED: "Dismissed",
  ARCHIVED: "Archived",
};

export function jobStatusVariant(
  status: string,
): "neutral" | "info" | "success" | "warning" | "danger" {
  switch (status) {
    case "SAVED":
      return "success";
    case "REVIEW_LATER":
      return "warning";
    case "DISMISSED":
      return "danger";
    case "ARCHIVED":
      return "neutral";
    case "NEW":
    default:
      return "info";
  }
}

export const WORKPLACE_TYPE_OPTIONS: { value: WorkplaceType; label: string }[] = [
  { value: "remote", label: "Remote" },
  { value: "hybrid", label: "Hybrid" },
  { value: "onsite", label: "On-site" },
  { value: "unknown", label: "Unknown" },
];

export const WORKPLACE_TYPE_LABELS: Record<string, string> = {
  remote: "Remote",
  hybrid: "Hybrid",
  onsite: "On-site",
  unknown: "Unknown",
};

export const EMPLOYMENT_TYPE_OPTIONS: { value: EmploymentType; label: string }[] = [
  { value: "full_time", label: "Full-time" },
  { value: "part_time", label: "Part-time" },
  { value: "contract", label: "Contract" },
  { value: "internship", label: "Internship" },
  { value: "temporary", label: "Temporary" },
  { value: "freelance", label: "Freelance" },
  { value: "other", label: "Other" },
];

export const EMPLOYMENT_TYPE_LABELS: Record<string, string> = {
  full_time: "Full-time",
  part_time: "Part-time",
  contract: "Contract",
  internship: "Internship",
  temporary: "Temporary",
  freelance: "Freelance",
  other: "Other",
};

export const SALARY_PERIOD_OPTIONS: { value: SalaryPeriod; label: string }[] = [
  { value: "year", label: "Per year" },
  { value: "month", label: "Per month" },
  { value: "week", label: "Per week" },
  { value: "day", label: "Per day" },
  { value: "hour", label: "Per hour" },
];

export const JOB_FIELD_LABELS: Record<string, string> = {
  title: "Job title",
  company_name: "Company",
  company_website: "Company website",
  company_location: "Company location",
  job_location: "Job location",
  country: "Country",
  employment_type: "Employment type",
  workplace_type: "Workplace type",
  experience_level: "Experience level",
  minimum_experience_years: "Minimum experience",
  maximum_experience_years: "Maximum experience",
  salary_min: "Minimum salary",
  salary_max: "Maximum salary",
  salary_currency: "Currency",
  salary_period: "Salary period",
  description: "Description",
  requirements: "Requirements",
  responsibilities: "Responsibilities",
  qualifications: "Qualifications",
  benefits: "Benefits",
  application_url: "Application URL",
  posted_at: "Posting date",
  expires_at: "Expiry date",
};

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatSalary(job: {
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
}): string {
  const { salary_min, salary_max, salary_currency, salary_period } = job;
  if (salary_min === null && salary_max === null) return "Salary not provided";
  const currency = salary_currency ? `${salary_currency} ` : "";
  const fmt = (value: number) => value.toLocaleString("en-US");
  let range: string;
  if (salary_min !== null && salary_max !== null) {
    range = salary_min === salary_max ? fmt(salary_min) : `${fmt(salary_min)} – ${fmt(salary_max)}`;
  } else {
    range = fmt((salary_min ?? salary_max) as number);
  }
  const period = salary_period ? ` per ${salary_period}` : "";
  return `${currency}${range}${period}`;
}

export function duplicateReasonLabel(reason: string): string {
  switch (reason) {
    case "same_application_url":
      return "Same application URL";
    case "same_source_job_id":
      return "Same source and job ID";
    case "same_content_hash":
      return "Same content";
    case "same_company_title_location":
      return "Same company, title and location";
    default:
      return reason;
  }
}
