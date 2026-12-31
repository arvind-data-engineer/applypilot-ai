# Project Status

Status reviewed: 2026-12-31

ApplyPilot AI is a local, single-user job application assistant. The repository
contains working foundation, profile and resume, job discovery, and job
matching features. Application answer generation and the application workflow
are planned but have not been implemented.

## Current status

| Area | Status | What is present |
| --- | --- | --- |
| Phase 1: Foundation | Implemented | FastAPI, Next.js, database configuration, migrations, health checks, and local development setup |
| Phase 2: Profile and resumes | Implemented | Profile and history CRUD, skills, resume upload, deterministic extraction, and user-reviewed profile suggestions |
| Phase 3: Job discovery | Implemented | Manual jobs, public URL import, duplicate handling, search, saved jobs, statuses, and notes |
| Phase 4: Job matching | Implemented | AI-assisted requirement extraction, deterministic match scoring, evidence, ranking, and configurable weights |
| Phase 5: Reusable answers | In progress | Save question-answer pairs locally and suggest them again on matching forms |
| Phase 6: Chrome extension | MVP in progress | User-triggered form scan, reviewable profile filling, reusable answer memory, and in-app setup guidance |
| Phase 7: Fill review | Planned | Review, edit, skip, and approve values before filling fields |
| Phase 8: Application tracking | Planned | Record user-confirmed applications and statuses |
| Phase 9: Analytics and notifications | Planned | Application analytics, notifications, and additional hardening |
| Phase 10: Production hardening | Planned | Deployment, security controls, and operational monitoring |

Applications, Approval Center, and Settings remain navigation shells. The home
dashboard guides profile and resume readiness and points users to the extension
setup flow. Analytics shows a live snapshot of job and matching data;
application outcome trends still need the future application tracking workflow.

Recent maintenance: the jobs list now hides pagination when there are no
results, and future-feature navigation shells use phase-neutral planned copy.

## Verification status and gaps

The roadmap and setup notes record successful backend and frontend test runs,
frontend type checking, and linting through Phase 4. Treat those as the latest
documented results; they were not rerun as part of this status review.

The following infrastructure checks remain open:

- Docker Compose was not validated or started on the documented audit machine
  because Docker Desktop was unavailable.
- This local session uses an isolated PostgreSQL 18 cluster on port 5434;
  Alembic migrations through `0005_answer_memory` were applied successfully.
- Redis is not installed on this machine, so readiness reports Redis as
  unavailable even though profile and answer-memory API requests work.
- Live Groq and OpenAI calls were not performed; provider paths are covered by
  mocked responses in the documented tests.
- The unpacked Chrome extension MVP has not been exercised in Chrome yet.

Run the Compose and migration steps in [Development Setup](DEVELOPMENT_SETUP.md)
on a machine with Docker Desktop to close the database verification gap.

## Recommended next work

1. Run the documented checks on a Docker-enabled machine: Compose config,
   container startup and health, migration upgrade, and backend readiness.
2. Design the extension's local API pairing and permission model. The current
   local API has no authentication, so extension access must be restricted
   before exposing profile data to browser pages.
3. Add editable AI answer drafts with user review before filling an application.
4. Extend the Chrome extension to support resume attachment, more profile and
   history fields, and multi-page forms. Keep final submission user-controlled.
5. Add authentication and authorization before exposing the app beyond the
   local single-user setup.
6. Add continuous integration for backend tests, frontend tests, type checks,
   lint, and a production frontend build.
7. Keep roadmap and setup copy aligned as phases are completed.

## Scope and safety boundaries

- The current app is intended for local single-user use and has no account or
  authorization system.
- URL import fetches one user-provided public page. It does not automate or
  bypass logins, CAPTCHA, MFA, paywalls, or anti-bot controls.
- Resume extraction is deterministic and does not include OCR for scanned
  documents.
- Job matching uses an AI provider for requirement analysis and semantic
  assessment. Final scoring is deterministic and explainable.
- Application submission and browser automation are not implemented.

See the [Roadmap](ROADMAP.md) for phase details and [Security](SECURITY.md) for
the current security assumptions.
