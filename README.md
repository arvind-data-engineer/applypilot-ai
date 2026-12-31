# ApplyPilot AI

ApplyPilot AI is a local, Windows-based job application and form-filling
assistant. This repository contains **Phase 1: Foundation and Infrastructure**,
**Phase 2: User Profile and Resume Intelligence**, **Phase 3: Job Discovery
Engine**, **Phase 4: AI Job Matching Engine**, and an in-progress local answer
memory and Chrome form-filling MVP.

## Project overview

Phase 1 delivers:

- A Next.js + React + TypeScript + Tailwind CSS application shell.
- A FastAPI backend with typed settings, centralized logging, error handling,
  CORS, API versioning, and AI provider configuration (no AI calls).
- PostgreSQL and Redis infrastructure through Docker Compose.
- SQLAlchemy 2.x, a database session dependency, and Alembic migrations.
- Health (`/api/v1/health`) and readiness (`/api/v1/health/ready`) endpoints.
- Real backend connectivity status shown in the frontend dashboard.
- Automated backend and frontend tests and project documentation.

Phase 2 delivers:

- One local professional profile with optional fields, email and URL
  validation, and null for unknown values.
- Employment history, education history, and skills CRUD with validation.
  Skills use fixed categories and prevent case-insensitive duplicates.
- Private resume storage for PDF and DOCX files up to 10 MB. Uploads are
  checked by extension, MIME type, and content. Files get UUID names, SHA-256
  hashes, duplicate detection, versions, and one active resume flag.
- Deterministic text extraction with PyMuPDF (PDF) and python-docx (DOCX), and
  conservative rule-based suggestions. No AI and no OCR are used.
- A review workflow. Suggestions stay separate from the verified profile until
  the user confirms them. Users can edit, reject, and see conflicts. The
  profile is never overwritten without explicit confirmation.
- New frontend pages for Profile, Experience, Education, Skills, Resume
  Manager, and Resume Review.

Phase 3 delivers:

- A central job database with jobs, job sources, URL import records and saved
  jobs. Migration `0002` is preserved and `0003` adds the job tables.
- A modular job source adapter layer with a manual adapter, a URL import
  adapter and a registry for future permitted API or feed sources.
- Manual job entry with validation for required fields, URLs, salary ranges,
  experience ranges and dates. Missing details stay `null`.
- User-provided URL import with SSRF protection, DNS and IP checks, redirect
  revalidation, timeouts, size limits, content-type checks and safe HTML
  parsing. JSON-LD `JobPosting` data is preferred, with Open Graph and basic
  HTML fallbacks. The user reviews and edits extracted fields before saving.
- Duplicate detection by normalized application URL, source plus external job
  ID, content hash, and company plus title plus location. Duplicate candidates
  are returned explicitly. A user can override likely duplicates or merge
  missing fields into an existing job.
- Job search, filters, sorting and pagination. Saved jobs support statuses
  `NEW`, `SAVED`, `DISMISSED`, `ARCHIVED`, `REVIEW_LATER` and private notes.
- Frontend pages at `/jobs`, `/jobs/add`, `/jobs/import`, `/jobs/[id]` and
  `/saved-jobs`.

Phase 4 delivers:

- AI requirement extraction with cached analysis per job fingerprint and
  prompt version. AI uses the configured provider (Groq/OpenAI) through one
  OpenAI-compatible HTTP client.
- Deterministic scoring (skills 35, experience 25, responsibilities 20,
  education 10, preferences 10) with renormalization over available data,
  separate score, confidence and completeness.
- Explainable results: strengths, missing skills, concerns and evidence rows.
- Alembic migration `0004_phase4_job_matching` (4 tables).
- Endpoints for requirements, match, list, ranked, settings, dashboard,
  history and refresh.
- Frontend pages at `/matching`, `/jobs/[id]/match` and `/jobs/ranked`,
  stale indicators and a scoring weights editor totaling 100.

The Phase 5 answer-memory MVP adds a local question-and-answer bank. The
Chrome extension can suggest a saved answer for the same question, let you
enter an answer for a new required question, and remember it when you opt in.
Manage those responses at `/answers`. Use the in-app [Chrome extension setup](/extension)
page for the local install steps, or read the [extension developer guide](extension/README.md).
AI-generated screening answers, resume attachment, and broad multi-page form
support remain to be implemented.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn-style UI components, lucide-react, ESLint |
| Frontend tests | Vitest, Testing Library, jsdom |
| Backend | Python 3.12+, FastAPI, Pydantic 2, pydantic-settings, SQLAlchemy 2.1, Alembic, psycopg 3, redis-py, python-multipart, email-validator, PyMuPDF, python-docx, httpx, lxml |
| Backend tests | Pytest, HTTPX / FastAPI TestClient |
| Infrastructure | PostgreSQL 16, Redis 7, Docker Compose |
| Future automation | Playwright package is installed; browsers are not installed in Phase 1 or Phase 2 |

## Prerequisites

- Windows 10/11 with PowerShell
- Python 3.12 or newer
- Node.js 20 or newer (verified with Node 24) and npm
- Docker Desktop (for the PostgreSQL and Redis containers)
- Git

## Installation

From the repository root in PowerShell:

```powershell
# Create and activate the backend virtual environment
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
cd ..

# Install frontend dependencies
cd frontend
npm install
cd ..
```

Backend packages are listed in `backend/requirements.txt`. Phase 2 added
`python-multipart`, `email-validator`, `PyMuPDF`, and `python-docx`. Phase 3
uses `httpx` for safe URL fetching and `lxml` for HTML parsing.

Create the local environment files:

```powershell
Copy-Item .env.example .env
Copy-Item .env.example frontend\.env.local -ErrorAction SilentlyContinue
```

Edit `.env` and replace the placeholder PostgreSQL and Redis passwords.
Create `frontend/.env.local` with:

```text
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Optional Phase 2 settings in `.env`:

| Variable | Default | Meaning |
| --- | --- | --- |
| `RESUME_STORAGE_DIR` | `<project root>/storage/resumes` | Private resume folder. Must be outside `frontend/`. |
| `RESUME_MAX_UPLOAD_BYTES` | `10485760` (10 MB) | Maximum upload size. |

Alternatively, run the helper script:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

## Startup instructions

### 1. Start PostgreSQL and Redis

```powershell
docker compose up -d
docker compose ps
```

Wait until both `applypilot-postgres` and `applypilot-redis` show `healthy`.

### 2. Run database migrations

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
cd ..
```

`alembic current` must show `0005_answer_memory (head)`.

### 3. Start the backend

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health: <http://127.0.0.1:8000/api/v1/health>
- Readiness: <http://127.0.0.1:8000/api/v1/health/ready>
- API docs: <http://127.0.0.1:8000/docs>

### 4. Start the frontend

In a new PowerShell window:

```powershell
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open <http://localhost:3000>. Next.js 16.5 blocks dev resources for
`127.0.0.1` unless it is added to `allowedDevOrigins`, so use `localhost` for
development. Phase 2 pages are available from the sidebar
**Resume Manager** entry, the Profile tabs, and the dashboard links. Phase 3
pages are available from the sidebar **Job Discovery** entry (`/jobs`), the
Jobs tabs, and the dashboard links.

## Testing instructions

Backend tests (from `backend` with the virtual environment active):

```powershell
pytest
```

Phase 2 backend tests use SQLite in memory and a temporary resume storage
folder. They do not need PostgreSQL or Docker.

Frontend checks (from `frontend`):

```powershell
npm test
npm run typecheck
npm run lint
```

Or all frontend checks in one command:

```powershell
npm test; npm run typecheck; npm run lint
```

## Shutdown instructions

Stop the backend and frontend with `Ctrl+C` in their terminals.

Stop containers (keeps the database volume):

```powershell
docker compose down
```

Stop containers and delete local data volumes (destructive):

```powershell
docker compose down -v
```

## Documentation

- [Project status and next steps](docs/PROJECT_STATUS.md)
- [Chrome extension MVP](extension/README.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Development setup](docs/DEVELOPMENT_SETUP.md)
- [Database](docs/DATABASE.md)
- [API](docs/API.md)
- [Security](docs/SECURITY.md)
- [Roadmap](docs/ROADMAP.md)

## Phase 2, Phase 3 and Phase 4 boundaries

Not implemented in Phase 2 and Phase 3:

- Authentication and user accounts. Both phases use one local owner key `local`.
- OCR for scanned PDFs or images. Scanned documents without a text layer
  cannot be parsed; extraction reports `NEEDS_REVIEW` or `FAILED`.
- AI reply generation or any Groq/OpenAI calls beyond Phase 4 requirement
  extraction and semantic assessment.
- Scraping or automation for LinkedIn, Naukri, Indeed, Glassdoor or other
  sites. URL import fetches only a single user-provided public page and does
  not bypass login, CAPTCHA, MFA, paywalls or anti-bot controls.
- Full browser automation, application submission, approval workflow,
  application tracking, analytics, and email notifications are not implemented
  yet. An unpacked Chrome extension MVP can scan a page and fill reviewed
  profile matches; it does not handle every ATS, upload a resume, or submit an
  application. The remaining sidebar entries are navigation shells only.
