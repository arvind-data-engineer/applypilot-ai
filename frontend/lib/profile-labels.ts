import type {
  ExtractionStatus,
  ProficiencyLevel,
  SkillCategory,
  WorkArrangement,
} from "@/types/api";

export const SKILL_CATEGORIES: { value: SkillCategory; label: string }[] = [
  { value: "programming_languages", label: "Programming languages" },
  { value: "databases", label: "Databases" },
  { value: "cloud_platforms", label: "Cloud platforms" },
  { value: "data_engineering", label: "Data engineering" },
  { value: "data_analytics", label: "Data analytics" },
  { value: "frameworks", label: "Frameworks" },
  { value: "tools", label: "Tools" },
  { value: "soft_skills", label: "Soft skills" },
  { value: "other", label: "Other" },
];

export function skillCategoryLabel(category: string): string {
  return SKILL_CATEGORIES.find((item) => item.value === category)?.label ?? "Other";
}

export const PROFICIENCY_LEVELS: { value: ProficiencyLevel; label: string }[] = [
  { value: "beginner", label: "Beginner" },
  { value: "intermediate", label: "Intermediate" },
  { value: "advanced", label: "Advanced" },
  { value: "expert", label: "Expert" },
];

export function proficiencyLabel(level: string | null): string | null {
  if (!level) return null;
  return PROFICIENCY_LEVELS.find((item) => item.value === level)?.label ?? level;
}

export const WORK_ARRANGEMENTS: { value: WorkArrangement; label: string }[] = [
  { value: "remote", label: "Remote" },
  { value: "hybrid", label: "Hybrid" },
  { value: "onsite", label: "On-site" },
  { value: "flexible", label: "Flexible" },
];

export function workArrangementLabel(value: string | null): string | null {
  if (!value) return null;
  return WORK_ARRANGEMENTS.find((item) => item.value === value)?.label ?? value;
}

export const EXTRACTION_STATUS_LABELS: Record<ExtractionStatus, string> = {
  PENDING: "Pending",
  PROCESSING: "Processing",
  COMPLETED: "Extracted",
  FAILED: "Failed",
  NEEDS_REVIEW: "Needs review",
};

export function extractionStatusVariant(
  status: ExtractionStatus,
): "neutral" | "info" | "success" | "warning" | "danger" {
  switch (status) {
    case "COMPLETED":
      return "success";
    case "FAILED":
      return "danger";
    case "NEEDS_REVIEW":
      return "warning";
    case "PENDING":
    case "PROCESSING":
      return "info";
    default:
      return "neutral";
  }
}

export const EXTRACTION_ITEM_STATUS_LABELS: Record<string, string> = {
  suggested: "Extracted (unverified)",
  confirmed: "Confirmed by you",
  rejected: "Rejected",
};

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString();
}

export function formatDateTime(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

export function splitListInput(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}
