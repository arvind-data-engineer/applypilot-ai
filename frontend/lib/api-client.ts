import { API_BASE_URL, API_REQUEST_TIMEOUT_MS, API_UPLOAD_TIMEOUT_MS } from "@/lib/app-config";
import type {
  ApiErrorBody,
  ConfirmExtractionResponse,
  ConfirmItemPayload,
  Education,
  EducationPayload,
  Experience,
  ExperiencePayload,
  Extraction,
  HealthResponse,
  ImportConfirmPayload,
  ImportConfirmResponse,
  ImportPreview,
  Job,
  JobImportListResponse,
  JobRequirementsResponse,
  MatchHistoryResponse,
  MatchListResponse,
  MatchRequestPayload,
  MatchResponse,
  MatchingDashboardResponse,
  MatchingSettingsResponse,
  MatchingSettingsUpdatePayload,
  RankedJobListResponse,
  JobImportRecord,
  JobListResponse,
  JobPayload,
  JobSearchParams,
  JobStatus,
  JobUpdatePayload,
  Profile,
  ProfileUpdatePayload,
  ReadinessResponse,
  Resume,
  SavedAnswer,
  SavedJob,
  SavedJobListResponse,
  Skill,
  SkillPayload,
} from "@/types/api";

/** Error raised for failed API requests. Never contains secret data. */
export class ApiError extends Error {
  readonly status: number | null;
  readonly code: string;
  readonly details?: unknown;

  constructor(message: string, status: number | null, code: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface RequestOptions extends RequestInit {
  timeoutMs?: number;
  acceptedStatuses?: number[];
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    timeoutMs = API_REQUEST_TIMEOUT_MS,
    acceptedStatuses = [],
    headers,
    ...init
  } = options;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      cache: "no-store",
      headers: { Accept: "application/json", ...headers },
      signal: controller.signal,
    });

    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    const isAccepted =
      response.ok || acceptedStatuses.includes(response.status);

    if (!isAccepted) {
      const errorBody = data as Partial<ApiErrorBody> | null;
      const message =
        errorBody?.error?.message ?? `Request failed with status ${response.status}.`;
      const code = errorBody?.error?.code ?? "http_error";
      throw new ApiError(message, response.status, code, errorBody?.error?.details);
    }

    return data as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("Request timed out.", null, "timeout");
    }
    throw new ApiError("Unable to reach the backend.", null, "network_error");
  } finally {
    clearTimeout(timeoutId);
  }
}

function jsonRequest<T>(
  path: string,
  method: "POST" | "PUT" | "PATCH",
  body: unknown,
  options: RequestOptions = {},
): Promise<T> {
  return request<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    ...options,
  });
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function getReadiness(): Promise<ReadinessResponse> {
  // 503 carries the same typed readiness body when a dependency is down.
  return request<ReadinessResponse>("/health/ready", {
    acceptedStatuses: [503],
  });
}

// --- Profile ---

export function getProfile(): Promise<Profile> {
  return request<Profile>("/profile");
}

export function updateProfile(payload: ProfileUpdatePayload): Promise<Profile> {
  return jsonRequest<Profile>("/profile", "PUT", payload);
}

// --- Employment ---

export function listExperiences(): Promise<Experience[]> {
  return request<Experience[]>("/profile/experiences");
}

export function createExperience(payload: ExperiencePayload): Promise<Experience> {
  return jsonRequest<Experience>("/profile/experiences", "POST", payload);
}

export function updateExperience(
  id: number,
  payload: Partial<ExperiencePayload>,
): Promise<Experience> {
  return jsonRequest<Experience>(`/profile/experiences/${id}`, "PATCH", payload);
}

export function deleteExperience(id: number): Promise<null> {
  return request<null>(`/profile/experiences/${id}`, { method: "DELETE" });
}

// --- Education ---

export function listEducation(): Promise<Education[]> {
  return request<Education[]>("/profile/education");
}

export function createEducation(payload: EducationPayload): Promise<Education> {
  return jsonRequest<Education>("/profile/education", "POST", payload);
}

export function updateEducation(
  id: number,
  payload: Partial<EducationPayload>,
): Promise<Education> {
  return jsonRequest<Education>(`/profile/education/${id}`, "PATCH", payload);
}

export function deleteEducation(id: number): Promise<null> {
  return request<null>(`/profile/education/${id}`, { method: "DELETE" });
}

// --- Skills ---

export function listSkills(): Promise<Skill[]> {
  return request<Skill[]>("/profile/skills");
}

export function createSkill(payload: SkillPayload): Promise<Skill> {
  return jsonRequest<Skill>("/profile/skills", "POST", payload);
}

export function updateSkill(id: number, payload: Partial<SkillPayload>): Promise<Skill> {
  return jsonRequest<Skill>(`/profile/skills/${id}`, "PATCH", payload);
}

export function deleteSkill(id: number): Promise<null> {
  return request<null>(`/profile/skills/${id}`, { method: "DELETE" });
}

// --- Resumes ---

export function uploadResume(file: File): Promise<Resume> {
  const formData = new FormData();
  formData.append("file", file, file.name);
  return request<Resume>("/resumes", {
    method: "POST",
    body: formData,
    timeoutMs: API_UPLOAD_TIMEOUT_MS,
  });
}

export function listResumes(): Promise<Resume[]> {
  return request<Resume[]>("/resumes");
}

export function listSavedAnswers(): Promise<SavedAnswer[]> {
  return request<SavedAnswer[]>("/answers");
}

export function rememberSavedAnswer(payload: { question: string; answer: string; category?: string | null }): Promise<SavedAnswer> {
  return jsonRequest<SavedAnswer>("/answers", "POST", payload);
}

export function deleteSavedAnswer(id: number): Promise<null> {
  return request<null>(`/answers/${id}`, { method: "DELETE" });
}

export function getResume(id: number): Promise<Resume> {
  return request<Resume>(`/resumes/${id}`);
}

export function deleteResume(id: number): Promise<null> {
  return request<null>(`/resumes/${id}`, { method: "DELETE" });
}

export function activateResume(id: number): Promise<Resume> {
  return request<Resume>(`/resumes/${id}/activate`, { method: "POST" });
}

export function extractResume(id: number): Promise<Extraction> {
  return request<Extraction>(`/resumes/${id}/extract`, {
    method: "POST",
    timeoutMs: API_UPLOAD_TIMEOUT_MS,
  });
}

export function getExtraction(id: number): Promise<Extraction> {
  return request<Extraction>(`/resumes/${id}/extraction`);
}

export function confirmExtraction(
  id: number,
  items: ConfirmItemPayload[],
): Promise<ConfirmExtractionResponse> {
  return jsonRequest<ConfirmExtractionResponse>(
    `/resumes/${id}/extraction/confirm`,
    "POST",
    { items },
  );
}

// --- Jobs (Phase 3) ---

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function listJobs(params: JobSearchParams = {}): Promise<JobListResponse> {
  const query = buildQuery({
    q: params.q,
    title: params.title,
    company: params.company,
    location: params.location,
    country: params.country,
    workplace_type: params.workplace_type,
    employment_type: params.employment_type,
    experience_level: params.experience_level,
    min_salary: params.min_salary,
    max_salary: params.max_salary,
    salary_currency: params.salary_currency,
    posted_after: params.posted_after,
    posted_before: params.posted_before,
    source_id: params.source_id,
    source_type: params.source_type,
    saved: params.saved,
    status: params.status,
    sort: params.sort,
    page: params.page,
    page_size: params.page_size,
  });
  return request<JobListResponse>(`/jobs${query}`);
}

export function getJob(id: number): Promise<Job> {
  return request<Job>(`/jobs/${id}`);
}

export function createJob(payload: JobPayload, allowDuplicate = false): Promise<Job> {
  const query = allowDuplicate ? "?allow_duplicate=true" : "";
  return jsonRequest<Job>(`/jobs${query}`, "POST", payload);
}

export function updateJob(id: number, payload: JobUpdatePayload): Promise<Job> {
  return jsonRequest<Job>(`/jobs/${id}`, "PATCH", payload);
}

export function deleteJob(id: number): Promise<null> {
  return request<null>(`/jobs/${id}`, { method: "DELETE" });
}

export function previewJobImport(url: string): Promise<ImportPreview> {
  return jsonRequest<ImportPreview>("/jobs/import/preview", "POST", { url });
}

export function confirmJobImport(payload: ImportConfirmPayload): Promise<ImportConfirmResponse> {
  return jsonRequest<ImportConfirmResponse>("/jobs/import/confirm", "POST", payload);
}

export function listJobImports(
  params: { status?: string; page?: number; page_size?: number } = {},
): Promise<JobImportListResponse> {
  const query = buildQuery({
    status: params.status,
    page: params.page,
    page_size: params.page_size,
  });
  return request<JobImportListResponse>(`/jobs/imports${query}`);
}

export function getJobImport(id: number): Promise<JobImportRecord> {
  return request<JobImportRecord>(`/jobs/imports/${id}`);
}

export function saveJob(id: number): Promise<SavedJob> {
  return request<SavedJob>(`/jobs/${id}/save`, { method: "POST" });
}

export function removeSavedJob(id: number): Promise<null> {
  return request<null>(`/jobs/${id}/save`, { method: "DELETE" });
}

export function updateJobStatus(id: number, status: JobStatus): Promise<Job> {
  return jsonRequest<Job>(`/jobs/${id}/status`, "PATCH", { status });
}

export function updateJobNotes(id: number, notes: string | null): Promise<Job> {
  return jsonRequest<Job>(`/jobs/${id}/notes`, "PATCH", { notes });
}

export function listSavedJobs(
  params: { status?: JobStatus | ""; q?: string; page?: number; page_size?: number } = {},
): Promise<SavedJobListResponse> {
  const query = buildQuery({
    status: params.status,
    q: params.q,
    page: params.page,
    page_size: params.page_size,
  });
  return request<SavedJobListResponse>(`/saved-jobs${query}`);
}

// --- Matching (Phase 4) ---

export function getMatchingSettings(): Promise<MatchingSettingsResponse> {
  return request<MatchingSettingsResponse>("/matching/settings");
}

export function updateMatchingSettings(
  payload: MatchingSettingsUpdatePayload,
): Promise<MatchingSettingsResponse> {
  return jsonRequest<MatchingSettingsResponse>("/matching/settings", "PUT", payload);
}

export function getMatchingDashboard(): Promise<MatchingDashboardResponse> {
  return request<MatchingDashboardResponse>("/matching/dashboard");
}

export function analyzeJobRequirements(
  jobId: number,
  force = false,
): Promise<JobRequirementsResponse> {
  const query = force ? "?force=true" : "";
  return request<JobRequirementsResponse>(
    `/jobs/${jobId}/analyze-requirements${query}`,
    { method: "POST" },
  );
}

export function getJobRequirements(jobId: number): Promise<JobRequirementsResponse> {
  return request<JobRequirementsResponse>(`/jobs/${jobId}/requirements`);
}

export function runJobMatch(
  jobId: number,
  payload: MatchRequestPayload = {},
): Promise<MatchResponse> {
  return jsonRequest<MatchResponse>(`/jobs/${jobId}/match`, "POST", payload);
}

export function refreshJobMatch(jobId: number): Promise<MatchResponse> {
  return request<MatchResponse>(`/jobs/${jobId}/match/refresh`, { method: "POST" });
}

export function getJobMatch(jobId: number): Promise<MatchResponse> {
  return request<MatchResponse>(`/jobs/${jobId}/match`);
}

export function getMatchById(matchId: number): Promise<MatchResponse> {
  return request<MatchResponse>(`/jobs/matches/${matchId}`);
}

export function listMatches(params: {
  job_id?: number;
  match_category?: "high" | "medium" | "low";
  page?: number;
  page_size?: number;
} = {}): Promise<MatchListResponse> {
  const query = buildQuery({
    job_id: params.job_id,
    match_category: params.match_category,
    page: params.page,
    page_size: params.page_size,
  });
  return request<MatchListResponse>(`/jobs/matches${query}`);
}

export function getMatchHistory(jobId: number): Promise<MatchHistoryResponse> {
  return request<MatchHistoryResponse>(`/jobs/${jobId}/match-history`);
}

export function listRankedJobs(params: {
  match_category?: "high" | "medium" | "low";
  min_score?: number;
  include_stale?: boolean;
  sort?: "score_desc" | "score_asc";
  page?: number;
  page_size?: number;
} = {}): Promise<RankedJobListResponse> {
  const query = buildQuery({
    match_category: params.match_category,
    min_score: params.min_score,
    include_stale: params.include_stale,
    sort: params.sort,
    page: params.page,
    page_size: params.page_size,
  });
  return request<RankedJobListResponse>(`/jobs/ranked${query}`);
}
