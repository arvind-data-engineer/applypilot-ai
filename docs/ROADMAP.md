# Roadmap

ApplyPilot AI is planned in ten phases. Phase 1, Phase 2, Phase 3 and Phase 4
are implemented in this repository.

| Phase | Name | Status |
| --- | --- | --- |
| 1 | Foundation and Infrastructure | Completed — see note below |
| 2 | User Profile and Resume Intelligence | Completed — see note below |
| 3 | Job Discovery Engine | Completed — see note below |
| 4 | Job Matching | Completed — see note below |
| 5 | Reusable Answers and Application Answers | In progress |
| 6 | Chrome Extension and Form Filling | MVP in progress |
| 7 | Fill Review and Approval | Pending |
| 8 | Application Tracking | Pending |
| 9 | Analytics, Notifications, and Hardening | Pending |
| 10 | Production Hardening | Pending |

## Phase 1 — Foundation and Infrastructure

Completed scope:

- Repository layout, environment configuration, Git ignores.
- FastAPI application with settings, logging, error handling, CORS, API
  versioning, health and readiness endpoints.
- SQLAlchemy 2.x session management and Alembic baseline migration.
- PostgreSQL and Redis Docker Compose configuration with health checks.
- AI provider configuration abstraction for `groq` and `openai` (no AI calls).
- Next.js application shell with sidebar navigation, responsive layout,
  backend connection indicator, and real health status.
- Backend and frontend automated tests and documentation.

Verification note (closure audit, 2026-12-30): backend tests (39 passed),
frontend tests (14 passed), frontend type check, and frontend lint passed.
Environment files contain placeholders only. No secrets are present in
files that Git would track.

The verification machine still does not have the Docker CLI. Docker Desktop
is not installed (the uninstall log is dated 2026-12-17 and there is no
`docker` command, Docker service, or `C:\Program Files\Docker` folder). So
these steps are still outstanding and were not run on this machine:

- `docker compose config` against the real Docker engine
- Starting the `postgres:16-alpine` and `redis:7-alpine` containers
- Container health check status
- Backend readiness against the exact container images
- `alembic upgrade head` against the Compose PostgreSQL instance

The Docker Compose file was validated statically only (YAML structure,
health checks, ports, volumes, and required variables). The earlier live
check used local PostgreSQL 18 and Redis 5 binaries on non-default ports,
not the Compose images. Run `docker compose config`, `docker compose up -d`,
`docker compose ps`, and `alembic upgrade head` on a machine with Docker
Desktop to close this gap.

## Phase 2 — User Profile and Resume Intelligence

Completed scope:

- Local user profile with optional fields and validation.
- Employment and education records with date rules and multiple records.
- Skills with fixed categories and case-insensitive duplicate prevention.
- PDF and DOCX resume upload with content validation, 10 MB limit, private
  UUID storage, SHA-256 hashing, duplicate detection, versions, and one active
  flag.
- Deterministic PyMuPDF and python-docx extraction with conservative
  rule-based suggestions. No AI and no OCR.
- Review and confirm workflow with editable suggestions, reject, conflict
  detection, and explicit confirmation before any profile change.
- Alembic migration `0002_phase2_profile_resumes`.
- Profile, Experience, Education, Skills, Resume Manager, and Resume Review
  frontend pages.
- Backend tests (89 total: 39 Phase 1 + 50 Phase 2) and frontend tests
  (58 total), type check, and lint passed.
- Migration upgrade, downgrade, and re-upgrade tested on a temporary local
  PostgreSQL 18 instance. Docker Compose PostgreSQL 16 was not tested because
  Docker is not available.

## Phase 3 — Job Discovery Engine

Completed scope:

- Job database: `job_sources`, `jobs`, `job_imports`, `saved_jobs` with
  foreign keys, indexes, unique constraints, check constraints and timestamps.
- Alembic migration `0003_phase3_jobs`.
- Modular job source adapters for manual entry and URL import, plus a registry
  for future permitted API or feed integrations.
- Manual job creation with validation and deterministic normalization.
- SSRF-safe URL import with preview and explicit user confirmation.
  JSON-LD JobPosting extraction, Open Graph and basic HTML fallback.
- Duplicate detection with explicit reasons, override for likely duplicates,
  and merge of missing fields into an existing job.
- Search, filters, sorting and pagination for jobs.
- Saved jobs, workflow statuses and private notes.
- Frontend pages `/jobs`, `/jobs/add`, `/jobs/import`, `/jobs/[id]` and
  `/saved-jobs`, plus `/job-discovery` showing the jobs listing.
- Backend tests (171 total: 39 Phase 1 + 50 Phase 2 + 82 Phase 3) and
  frontend tests (79 total: 58 existing + 21 Phase 3), type check and lint
  passed. IP pinning with Host/SNI preservation and DNS rebinding tests were
  added in the closure audit.
- Migration upgrade, downgrade to `0002_phase2_profile_resumes` and
  re-upgrade tested on a temporary local PostgreSQL 18 database. Docker
  Compose PostgreSQL 16 was not tested because Docker is not available.

Out of scope in Phase 3: AI matching, match scores, scraping or automation of
LinkedIn, Naukri, Indeed or Glassdoor, browser automation, application
submission, approval workflow, tracking, analytics and notifications.

## Phase 4 — Job Matching

Completed scope:

- AI requirement extraction with cached analysis per job fingerprint and
  prompt version.
- Deterministic scoring (skills 35, experience 25, responsibilities 20,
  education 10, preferences 10) with renormalization over available data,
  separate score, confidence and completeness.
- Explainable results: strengths, missing skills, concerns and evidence rows.
- Alembic migration `0004_phase4_job_matching` (4 tables).
- Endpoints for requirements, match, list, ranked, settings, dashboard,
  history and refresh.
- Frontend pages `/matching`, `/jobs/[id]/match`, `/jobs/ranked`, stale
  indicators and a weights editor totaling 100.
- Provider error handling with safe codes; mock AI in tests.
- Backend tests 231 total; frontend tests 79 total, type check and lint
  passed.

## Phase 5 - Reusable Answers and Application Answers

In progress. The local answer bank is implemented: users can save, search,
edit, and forget answers in the web app, reuse them when the same question
appears, and see when they were used. The extension lets users enter an answer
for a new required question and opt to remember it for next time. Remaining
work is editable AI drafts based on verified profile, resume, and job context.
Unknown facts must stay blank and suggested answers must remain reviewable.

## Phase 6 - Chrome Extension and Form Filling

MVP implementation is in `extension/`. It connects to the local ApplyPilot
backend, scans a page after explicit user action, and offers editable profile
matches for review before filling. Remaining work includes broader history
support, resume attachment, screening answers, employer-specific widgets, and
multi-page form workflows. Leave fields blank when the match is ambiguous or
the profile has no verified value. Never click the final application submit
button.

## Phase 7 - Fill Review and Approval

Pending. Let the user review, edit, skip, and approve field values before the
extension writes them into the page. Clearly identify generated answers and
require explicit user review for them.

## Phase 8 - Application Tracking

Pending. Record applications and user-selected statuses. The user submits the
application on the employer's site and confirms the result in ApplyPilot.

## Phase 9 — Analytics, Notifications, and Hardening

Pending. Application analytics and email notifications.

## Phase 10 — Production Hardening

Pending. Production deployment, security hardening, and monitoring.
