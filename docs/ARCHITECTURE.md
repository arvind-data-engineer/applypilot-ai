# Architecture

## Overview

ApplyPilot AI uses a separated frontend and backend that run locally on
Windows. PostgreSQL and Redis run in Docker Compose. The backend owns all data
access and external integrations. The frontend talks to the backend only
through a centralized API client.

```text
Chrome extension MVP (`extension/`)
  | explicit user action on the current application page
  | local connection to the ApplyPilot API
  v
Browser
  |
  v
Next.js frontend (http://127.0.0.1:3000)
  |  lib/api-client.ts -> NEXT_PUBLIC_API_BASE_URL
  v
FastAPI backend (http://127.0.0.1:8000/api/v1)
  |-- PostgreSQL (SQLAlchemy 2.x + Alembic)
  |-- Redis (redis-py)
  `-- Private resume storage (<project root>/storage/resumes)
```

The Chrome extension MVP inspects and fills a career form only after the user
invokes it. It uses the existing profile, employment, education, and skills
APIs. The side panel shows editable proposed values and leaves uncertain
fields untouched. It does not submit an application. Resume attachment,
screening answers, and employer-specific widgets are not implemented yet. The
extension fetches local profile data from its service worker and is limited to
the loopback API host. The current single-user API has no authentication, so
the backend must remain bound to loopback and must not be exposed to untrusted
origins.

## Frontend architecture

Location: `frontend/`

- `app/` — Next.js App Router pages. `page.tsx` is the dashboard.
- Phase 2 pages:
  - `app/profile/page.tsx` — profile form with tabs to the other profile
    sections.
  - `app/profile/experience/page.tsx` — employment CRUD.
  - `app/profile/education/page.tsx` — education CRUD.
  - `app/profile/skills/page.tsx` — skills CRUD.
  - `app/resume-manager/page.tsx` — upload, list, activate, delete resumes.
  - `app/resume-manager/[id]/page.tsx` — resume review: raw text,
    suggestions, edit, confirm, reject, and conflict display.
- Phase 3 pages:
  - `app/jobs/page.tsx` — job listing with search, filters, sorting and
    pagination.
  - `app/jobs/add/page.tsx` — manual job entry form.
  - `app/jobs/import/page.tsx` — URL import preview, editable fields, missing
    field indicators, duplicate candidates and confirmation.
  - `app/jobs/[id]/page.tsx` — full job details, save controls, status and
    private notes.
  - `app/saved-jobs/page.tsx` — saved job list with status filter, search,
    notes and remove action.
  - `app/job-discovery/page.tsx` renders the same jobs listing for the old
    navigation path. The sidebar **Job Discovery** item links to `/jobs`.
- Phase 4 pages:
  - `app/matching/page.tsx` — matching dashboard and scoring weights editor.
  - `app/jobs/[id]/match/page.tsx` — job match details, evidence and stale
    indicator.
  - `app/jobs/ranked/page.tsx` — jobs ranked by match score.
  - `app/job-matching/page.tsx` renders the matching dashboard for the old
    navigation path.
- Later-phase pages (`applications`, `approval-center`, `settings`) are
  navigation shells only. `app/analytics/page.tsx` shows a live snapshot of
  job, resume, saved-answer, and matching totals; application conversion
  trends remain unavailable until application tracking exists.
- `app/answers/page.tsx` and `components/answers/` provide a searchable local
  answer library with add, edit, and forget actions for recurring application
  questions.
- `app/extension/page.tsx` provides the local Chrome extension installation
  flow and clearly states current capabilities and limitations.
- `components/dashboard.tsx` centers application readiness and next steps;
  technical dependency details are available under a collapsed system-status
  section.
- `components/` — Reusable UI. `app-shell.tsx` provides the layout (sidebar,
  top bar, mobile navigation). `ui/` contains shadcn-style primitives and
  `field.tsx` for form fields. `profile/`, `resumes/` and `jobs/` hold Phase 2
  and Phase 3 components. `dashboard.tsx` displays real backend health and
  links to Phase 2 and Phase 3 pages.
- `components/sidebar.tsx` — keeps the main navigation items. Phase 2 pages
  link through `ProfileNav` tabs; Phase 3 pages link through `JobsNav` tabs;
  Phase 4 adds a **Matching** item and a **Ranked** tab.
- `hooks/use-backend-health.ts` — Polls `/health` and `/health/ready` and
  exposes `checking`, `connected`, `degraded`, or `unavailable` states.
- `lib/api-client.ts` — Centralized `fetch` wrapper. It applies the configured
  base URL, request timeout (`AbortController`), typed responses, and converts
  failures to `ApiError` with safe messages. Phase 2 adds profile, history,
  skills, resume, extraction, and confirmation functions. Phase 4 adds
  requirement, match, ranked, settings, dashboard, history and refresh
  functions.
- `lib/app-config.ts` — App name, version, API URL, timeout, poll interval,
  and resume upload limits.
- `lib/profile-labels.ts` — Display labels for skill categories, proficiency
  levels, work arrangements, resume statuses, and suggestion types.
- `types/api.ts` — Response and request types shared by the client and UI.
- `tests` — Vitest tests live in `__tests__` folders next to the code.

The frontend never hardcodes a successful connection or fake data. Every list
and form shows loading, empty, validation, and error states from real API
responses. The dashboard shows the real result of the backend health checks.

## Backend architecture

Location: `backend/`

- `app/main.py` — `create_app()` factory: settings, logging, CORS, exception
  handlers, API router, and versioned prefix `/api/v1`.
- `app/core/config.py` — `Settings` (pydantic-settings) with typed fields and
  validation. Phase 2 adds `resume_storage_dir` (must be outside `frontend/`)
  and `resume_max_upload_bytes`.
- `app/core/logging.py` — Root logger format and level configuration.
- `app/core/errors.py` — `AppError` and handlers returning one error shape:
  `{"error": {"code": "...", "message": "..."}}`.
- `app/core/ai.py` — Provider-independent AI configuration (`AIProvider`,
  `AIProviderConfig`). Phase 1 and Phase 2 make no AI calls.
- `app/api/v1/` — Version 1 router, health, profile, and resume endpoints.
- `app/services/health.py` — Liveness and readiness logic.
- `app/services/profile_service.py` — Local profile upsert, employment and
  education CRUD with date rules, and skill CRUD with case-insensitive
  duplicate prevention.
- `app/services/extraction.py` — Deterministic text extraction (`extract_text`)
  with PyMuPDF and python-docx, and conservative rule-based suggestion parsing
  (`parse_resume_text`, `ParsedSuggestion`, `ExtractionError`).
- `app/services/resume_service.py` — Upload validation, private storage, file
  hashing, duplicate detection, versions, active flag, extraction persistence,
  and the confirm/reject workflow.
- `app/services/job_normalization.py` — Deterministic normalization for
  whitespace, names, titles, URLs, locations, employment type, workplace type,
  currency, salary periods, numbers, dates and content hashes.
- `app/services/url_safety.py` — SSRF-safe URL validation and HTML fetching:
  scheme checks, credential rejection, DNS/IP validation against private,
  loopback, link-local, multicast, reserved and mapped IPv6 ranges, redirect
  revalidation, timeout, size limit and content-type checks.
- `app/services/job_service.py` — Job CRUD, duplicate detection with explicit
  reasons, search/filter/sort/pagination, URL import preview and confirmation,
  merge of missing fields, saved jobs, statuses and notes.
- `app/services/matching_service.py` — Requirement analysis orchestration,
  matching runs, reuse/stale detection, ranked jobs, settings, dashboard and
  history.
- `app/matching/` — Phase 4 matching engine: provider service, schemas,
  preprocessing, skill extraction, scoring, evidence, prompts.
- `app/integrations/job_sources/` — Source adapter layer:
  - `base.py` — `NormalizedJob`, `SourceExtractionResult`, `JobSourceAdapter`.
  - `manual.py` — Manual job entry adapter.
  - `url_import.py` — URL fetch adapter and HTML parser (JSON-LD JobPosting
    preferred, Open Graph and basic HTML fallback, section splitting).
  - `registry.py` — Adapter registry; register a new adapter without changing
    the job service or database layer.
- `app/schemas/` — Pydantic request and response schemas.
- `app/models/` — SQLAlchemy ORM models:
  - `profile.py` — `UserProfile`, `ProfileExperience`, `ProfileEducation`,
    `ProfileSkill`, and their constants.
  - `resume.py` — `Resume`, `ResumeExtraction`, `ResumeExtractionItem`.
  - `job.py` — `Job`, `JobSource`, `JobImport`, `SavedJob`.
  - `matching.py` — `JobRequirementAnalysis`, `JobMatch`, `JobMatchEvidence`,
    `MatchingSettings`.
- `app/db/` — SQLAlchemy base, engine/session, Redis client.

Dependency flow: `api -> services -> models/db/core`, and `api -> schemas`.
Health endpoints never touch AI providers or external AI APIs.

## Profile and resume data flow

1. The user edits the profile and history through `/api/v1/profile/...`.
   All fields are optional and unknown values stay `null`.
2. The user uploads a PDF or DOCX file to `/api/v1/resumes`.
3. The backend validates extension, MIME type, size, and content. It computes a
   SHA-256 hash, checks duplicates, stores the file with a UUID name, and
   records a version.
4. Extraction reads the text layer and creates suggestion items with status
   `PENDING`. Raw text, suggestions, and the verified profile are stored
   separately.
5. On the Resume Review page the user edits, confirms, or rejects each
   suggestion. Confirmation writes only the accepted values to the profile.
   Conflicts with existing profile values need `overwrite_existing: true`.
6. Rejected and unconfirmed suggestions remain in the extraction record.

## Database layer

- `app/db/base.py` — `Base(DeclarativeBase)`; all models inherit from it.
- `app/db/session.py` — Lazy engine creation, session factory, `get_db`
  dependency (rollback on error, always close), and `check_database_health()`.
- `migrations/` — Alembic environment using `Base.metadata` and the
  application settings for the database URL.
  - `0001_baseline` — Phase 1 baseline. Creates no business tables.
  - `0002_phase2_profile_resumes` — Phase 2 tables, foreign keys, indexes,
    unique constraints, check constraints, and timestamps.
  - `0003_phase3_jobs` — Phase 3 job tables, foreign keys, indexes, unique
    constraints, check constraints, and timestamps.
  - `0004_phase4_job_matching` — Phase 4 requirement analysis, match,
    evidence and settings tables.
  - `0005_answer_memory` — local question and answer memory with use counts.

See `docs/DATABASE.md` for table details.

## Job discovery data flow

1. Manual entry calls `ManualSourceAdapter` to normalize fields into a
   `NormalizedJob`. The service validates values through Pydantic, computes
   normalized search keys and a content hash, checks duplicates, and saves.
2. URL import calls `UrlImportAdapter`. It validates the URL and DNS answers,
   pins the connection to a validated public IP address while keeping the
   original hostname for the HTTP Host header and TLS SNI/certificate checks,
   fetches one HTML page with `httpx` behind SSRF controls, parses JSON-LD
   `JobPosting` data first, then Open Graph and basic HTML. It returns a
   normalized preview with missing fields and notes.
3. The preview is saved in `job_imports` and returned to the frontend. No job
   is saved yet. The user edits fields and confirms. Confirmation validates the
   edited job, checks duplicates, and saves the job and import link.
4. Duplicate candidates show explicit reasons: `same_application_url`,
   `same_source_job_id`, `same_content_hash`, or
   `same_company_title_location`. Same URL and same source/job ID are hard
   duplicates. Other matches can be overridden explicitly, or the user can
   merge missing fields into an existing job.
5. Search uses SQLAlchemy expressions with escaping for LIKE patterns. Sort
   and pagination happen in the database query, not in memory.

Phase 4 adds AI requirement extraction and deterministic scoring. AI calls use
the configured provider; other scoring is deterministic. See
`docs/API.md` for endpoints.

## Redis layer

- `app/db/redis.py` — Lazy Redis client from `REDIS_URL`, `check_redis_health`
  using `PING`, and a test reset helper.
- Redis is used for cache and future background task coordination. Phase 2
  uses it only for readiness checks. Extraction runs in the request.

## Infrastructure layer

Location: `infrastructure/` (reserved for future infrastructure assets),
`docker-compose.yml`, and `scripts/`.

Docker Compose defines two services:

- `postgres` — PostgreSQL 16 with a named volume, health check, restart policy,
  and localhost-only port binding.
- `redis` — Redis 7 with password authentication, named volume, health check,
  restart policy, and localhost-only port binding.

The backend and frontend run on the host for simpler Windows development.
See `docs/DEVELOPMENT_SETUP.md` for commands.

## AI provider abstraction

`app/core/ai.py` defines:

- Supported identifiers: `groq`, `openai`.
- `AIProvider` (string enum).
- `resolve_ai_provider(identifier)` with validation.
- `AIProviderConfig` with a secret API key, `is_configured`, and
  `from_settings()`.

`Settings.ai_provider` is validated by Pydantic, so an unsupported provider
stops startup with a clear validation error. API keys are optional in Phase 1
and Phase 2. Keys are `SecretStr` values and are never logged or returned by
API responses. Future AI services should depend on `AIProviderConfig` and a
service interface, not on provider SDKs.

## Future modular expansion

- New API domains get their own module under `app/api/v1/` and are included in
  `router.py`. The prefix stays `/api/v1`.
- New business logic goes in `app/services/`.
- New ORM models go in `app/models/` and inherit from `Base`.
- New frontend features get routes under `app/` and API functions in
  `lib/api-client.ts`.
- Background jobs can use Redis without changing the health or config layer.
- Playwright is already a backend development dependency for future browser
  automation; no browser code exists in Phase 1 or Phase 2.
