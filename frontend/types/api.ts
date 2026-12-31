/** Response types for the ApplyPilot AI backend API. */

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  api_version: string;
}

export interface DependencyStatus {
  status: "ok" | "unavailable";
}

export interface ReadinessResponse {
  status: "ready" | "not_ready";
  checks: {
    postgres: DependencyStatus;
    redis: DependencyStatus;
  };
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}

// --- Profile ---

export type WorkArrangement = "remote" | "hybrid" | "onsite" | "flexible";

export interface Profile {
  id: number;
  full_name: string | null;
  email: string | null;
  phone: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  linkedin_url: string | null;
  portfolio_url: string | null;
  github_url: string | null;
  headline: string | null;
  summary: string | null;
  current_job_title: string | null;
  current_company: string | null;
  total_years_experience: number | null;
  primary_industry: string | null;
  preferred_job_titles: string[] | null;
  preferred_employment_types: string[] | null;
  preferred_work_locations: string[] | null;
  work_arrangement: WorkArrangement | null;
  expected_salary: number | null;
  current_salary: number | null;
  salary_currency: string | null;
  notice_period_days: number | null;
  certifications: string[] | null;
  languages: string[] | null;
  work_authorization: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProfileUpdatePayload {
  full_name?: string | null;
  email?: string | null;
  phone?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  linkedin_url?: string | null;
  portfolio_url?: string | null;
  github_url?: string | null;
  headline?: string | null;
  summary?: string | null;
  current_job_title?: string | null;
  current_company?: string | null;
  total_years_experience?: number | null;
  primary_industry?: string | null;
  preferred_job_titles?: string[] | null;
  preferred_employment_types?: string[] | null;
  preferred_work_locations?: string[] | null;
  work_arrangement?: WorkArrangement | null;
  expected_salary?: number | null;
  current_salary?: number | null;
  salary_currency?: string | null;
  notice_period_days?: number | null;
  certifications?: string[] | null;
  languages?: string[] | null;
  work_authorization?: string | null;
}

// --- Employment / Education / Skills ---

export interface Experience {
  id: number;
  company_name: string;
  job_title: string;
  employment_type: string | null;
  location: string | null;
  start_date: string;
  end_date: string | null;
  is_current: boolean;
  responsibilities: string | null;
  achievements: string | null;
  technologies: string[];
  created_at: string;
  updated_at: string;
}

export interface ExperiencePayload {
  company_name: string;
  job_title: string;
  employment_type?: string | null;
  location?: string | null;
  start_date: string;
  end_date?: string | null;
  is_current?: boolean;
  responsibilities?: string | null;
  achievements?: string | null;
  technologies?: string[];
}

export interface Education {
  id: number;
  institution_name: string;
  degree: string | null;
  field_of_study: string | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  grade: string | null;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface EducationPayload {
  institution_name: string;
  degree?: string | null;
  field_of_study?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  is_current?: boolean;
  grade?: string | null;
  description?: string | null;
}

export type SkillCategory =
  | "programming_languages"
  | "databases"
  | "cloud_platforms"
  | "data_engineering"
  | "data_analytics"
  | "frameworks"
  | "tools"
  | "soft_skills"
  | "other";

export type ProficiencyLevel = "beginner" | "intermediate" | "advanced" | "expert";

export interface Skill {
  id: number;
  name: string;
  category: SkillCategory;
  proficiency_level: ProficiencyLevel | null;
  years_of_experience: number | null;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface SkillPayload {
  name: string;
  category?: SkillCategory;
  proficiency_level?: ProficiencyLevel | null;
  years_of_experience?: number | null;
  description?: string | null;
}

// --- Resumes and extraction ---

export type ExtractionStatus =
  | "PENDING"
  | "PROCESSING"
  | "COMPLETED"
  | "FAILED"
  | "NEEDS_REVIEW";

export interface Resume {
  id: number;
  original_filename: string;
  file_type: "pdf" | "docx";
  mime_type: string;
  file_size_bytes: number;
  sha256: string;
  version_number: number;
  is_active: boolean;
  extraction_status: ExtractionStatus;
  extraction_error: string | null;
  extracted_at: string | null;
  uploaded_at: string;
  updated_at: string;
}

export interface SavedAnswer {
  id: number;
  question: string;
  answer: string;
  category: string | null;
  use_count: number;
  last_used_at: string | null;
  created_at: string;
  updated_at: string;
}

export type ExtractionItemType = "profile_field" | "skill" | "experience" | "education";

export interface ExtractionItem {
  id: number;
  item_type: ExtractionItemType;
  field_name: string | null;
  label: string;
  suggested_value: Record<string, unknown>;
  reviewed_value: Record<string, unknown> | null;
  evidence: string | null;
  status: "suggested" | "confirmed" | "rejected";
  existing_value: string | null;
  has_conflict: boolean;
}

export interface Extraction {
  resume_id: number;
  status: ExtractionStatus;
  extractor: string;
  extracted_text: string | null;
  error_message: string | null;
  extracted_at: string | null;
  items: ExtractionItem[];
}

export interface ConfirmItemPayload {
  item_id: number;
  action: "confirm" | "reject";
  value?: Record<string, unknown>;
  overwrite_existing?: boolean;
}

export interface ConfirmExtractionResponse {
  processed: number;
  applied: number;
  skipped: string[];
  items: ExtractionItem[];
}

// --- Jobs (Phase 3) ---

export type JobStatus = "NEW" | "SAVED" | "DISMISSED" | "ARCHIVED" | "REVIEW_LATER";
export type WorkplaceType = "remote" | "hybrid" | "onsite" | "unknown";
export type EmploymentType =
  | "full_time"
  | "part_time"
  | "contract"
  | "internship"
  | "temporary"
  | "freelance"
  | "other";
export type SalaryPeriod = "year" | "month" | "week" | "day" | "hour";
export type JobSort = "newest" | "oldest" | "company" | "title";

export interface Job {
  id: number;
  title: string;
  company_name: string;
  company_website: string | null;
  company_location: string | null;
  job_location: string | null;
  country: string | null;
  employment_type: string | null;
  workplace_type: WorkplaceType;
  experience_level: string | null;
  minimum_experience_years: number | null;
  maximum_experience_years: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  description: string | null;
  requirements: string | null;
  responsibilities: string | null;
  qualifications: string | null;
  benefits: string | null;
  application_url: string | null;
  source_id: number | null;
  source_name: string | null;
  source_type: string | null;
  source_job_id: number | null;
  external_job_id: string | null;
  posted_at: string | null;
  expires_at: string | null;
  discovered_at: string;
  last_seen_at: string;
  status: JobStatus;
  content_hash: string;
  is_saved: boolean;
  saved_at: string | null;
  notes: string | null;
  user_status: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobPayload {
  title: string;
  company_name: string;
  company_website?: string | null;
  company_location?: string | null;
  job_location?: string | null;
  country?: string | null;
  employment_type?: EmploymentType | null;
  workplace_type?: WorkplaceType;
  experience_level?: string | null;
  minimum_experience_years?: number | null;
  maximum_experience_years?: number | null;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_period?: SalaryPeriod | null;
  description?: string | null;
  requirements?: string | null;
  responsibilities?: string | null;
  qualifications?: string | null;
  benefits?: string | null;
  application_url?: string | null;
  source_job_id?: string | null;
  external_job_id?: string | null;
  posted_at?: string | null;
  expires_at?: string | null;
}

export type JobUpdatePayload = Partial<JobPayload>;

export interface JobSearchParams {
  q?: string;
  title?: string;
  company?: string;
  location?: string;
  country?: string;
  workplace_type?: WorkplaceType | "";
  employment_type?: EmploymentType | "";
  experience_level?: string;
  min_salary?: number;
  max_salary?: number;
  salary_currency?: string;
  posted_after?: string;
  posted_before?: string;
  source_id?: number;
  source_type?: string;
  saved?: boolean;
  status?: JobStatus | "";
  sort?: JobSort;
  page?: number;
  page_size?: number;
}

export interface JobListResponse {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  sort: string;
}

export interface DuplicateCandidate {
  job_id: number;
  title: string;
  company_name: string;
  job_location: string | null;
  application_url: string | null;
  source_id: number | null;
  source_name: string | null;
  source_type: string | null;
  reasons: string[];
}

export interface JobPreview {
  title?: string | null;
  company_name?: string | null;
  company_website?: string | null;
  company_location?: string | null;
  job_location?: string | null;
  country?: string | null;
  employment_type?: string | null;
  workplace_type?: string;
  experience_level?: string | null;
  minimum_experience_years?: number | null;
  maximum_experience_years?: number | null;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_period?: string | null;
  description?: string | null;
  requirements?: string | null;
  responsibilities?: string | null;
  qualifications?: string | null;
  benefits?: string | null;
  application_url?: string | null;
  source_job_id?: string | null;
  external_job_id?: string | null;
  posted_at?: string | null;
  expires_at?: string | null;
}

export interface ImportPreview {
  import_id: number;
  input_url: string;
  source_id: number | null;
  source_name: string;
  source_type: string;
  extraction_method: string | null;
  status: string;
  job: JobPreview | null;
  missing_fields: string[];
  notes: string[];
  duplicates: DuplicateCandidate[];
  error_code: string | null;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface JobImportRecord {
  id: number;
  source_id: number | null;
  source_name: string | null;
  source_type: string | null;
  input_url: string;
  status: string;
  imported_job_id: number | null;
  error_code: string | null;
  error_message: string | null;
  extraction_method: string | null;
  extracted_job: JobPreview | null;
  missing_fields: string[];
  notes: string[];
  started_at: string;
  completed_at: string | null;
  created_at: string;
}

export interface JobImportListResponse {
  items: JobImportRecord[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ImportConfirmPayload {
  import_id: number;
  job: JobPayload;
  allow_duplicate?: boolean;
  merge_into_job_id?: number | null;
}

export interface ImportConfirmResponse {
  job: Job;
  import_record: JobImportRecord;
  merged: boolean;
}

export interface SavedJob {
  id: number;
  job_id: number;
  user_key: string;
  saved_at: string;
  notes: string | null;
  user_status: JobStatus;
  created_at: string;
  updated_at: string;
  job: Job;
}

export interface SavedJobListResponse {
  items: SavedJob[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

// --- Matching (Phase 4) ---

export interface MatchingWeights {
  skills: number;
  experience: number;
  responsibilities: number;
  education: number;
  preferences: number;
}

export interface MatchingSettingsResponse {
  weights: MatchingWeights;
  defaults: MatchingWeights;
  updated_at: string | null;
}

export interface MatchingSettingsUpdatePayload {
  weights: MatchingWeights;
}

export interface RequirementItem {
  text: string;
  category: string;
  requirement_type: string;
  source_quote: string | null;
  confidence: number;
}

export interface JobAttributes {
  seniority: string | null;
  employment_type: string | null;
  workplace_type: string;
  location: string | null;
  salary_range: string | null;
}

export interface JobRequirementsResponse {
  job_id: number;
  analysis_id: number;
  status: string;
  stale: boolean;
  stale_reasons: string[];
  job_fingerprint: string;
  provider: string | null;
  model: string | null;
  prompt_version: string;
  extracted_at: string | null;
  error_code: string | null;
  error_message: string | null;
  required_skills: string[];
  preferred_skills: string[];
  required_items: RequirementItem[];
  preferred_items: RequirementItem[];
  inferred_items: RequirementItem[];
  unknown_items: RequirementItem[];
  job_attributes: JobAttributes;
  missing_information: string[];
  prompt_injection_flags: string[];
  reused: boolean;
}

export interface MatchEvidence {
  id: number;
  category: string;
  requirement: string;
  user_evidence: string | null;
  job_evidence: string | null;
  match_type: string;
  confidence: number;
  explanation: string;
  source_reference: string | null;
}

export interface MatchSummary {
  id: number;
  job_id: number;
  job_title: string;
  company_name: string;
  user_key: string;
  requirement_analysis_id: number | null;
  match_score: number;
  match_confidence: number;
  data_completeness: number;
  match_category: "high" | "medium" | "low";
  category_scores: Record<string, number | null>;
  category_explanations: Record<string, string>;
  matching_strengths: string[];
  missing_skills: string[];
  potential_concerns: string[];
  explanation: Record<string, unknown>;
  provider: string;
  model: string;
  algorithm_version: string;
  prompt_version: string;
  scoring_weights: MatchingWeights;
  resume_id: number | null;
  resume_version: number | null;
  input_fingerprint: string;
  stale: boolean;
  stale_reasons: string[];
  reused: boolean;
  created_at: string;
}

export interface MatchResponse extends MatchSummary {
  evidence: MatchEvidence[];
}

export interface MatchListResponse {
  items: MatchSummary[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface MatchHistoryResponse {
  job_id: number;
  items: MatchSummary[];
  total: number;
}

export interface RankedJobItem {
  job: Job;
  match: MatchSummary;
}

export interface RankedJobListResponse {
  items: RankedJobItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  sort: string;
}

export interface MatchingDashboardResponse {
  total_jobs: number;
  analyzed_jobs: number;
  high_match_jobs: number;
  medium_match_jobs: number;
  low_match_jobs: number;
  stale_matches: number;
  requirement_analyses: number;
  recent_matches: MatchSummary[];
}

export interface MatchRequestPayload {
  force?: boolean;
  force_requirements?: boolean;
}
