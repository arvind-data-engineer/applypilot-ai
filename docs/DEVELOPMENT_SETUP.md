# Development Setup (Windows PowerShell)

All commands below use PowerShell from the repository root
(`ApplyPilot-AI`).

## 1. Prerequisites

Install Python 3.12+ and Node.js 20+ (Node 24 verified). Install Docker Desktop
for PostgreSQL and Redis. Verify:

```powershell
python --version
node --version
npm --version
docker --version
docker compose version
```

## 2. Python environment and backend dependencies

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Playwright is included in `requirements-dev.txt` for future phases. Do not run
`playwright install` in Phase 1; no browser automation is implemented.

## 3. Frontend dependencies

```powershell
cd frontend
npm install
cd ..
```

## 4. Environment files

```powershell
Copy-Item .env.example .env
Copy-Item .env.example frontend\.env.local
```

Edit `.env` and replace:

- `POSTGRES_PASSWORD`
- `REDIS_PASSWORD`
- the matching passwords in `DATABASE_URL` and `REDIS_URL`

Set `frontend\.env.local` to:

```text
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Neither file is committed to Git.

The helper script `scripts\setup.ps1` creates the virtual environment, installs
both dependency sets, and copies the environment files without overwriting
existing ones:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

## 5. Docker Compose startup

```powershell
docker compose config
docker compose up -d
docker compose ps
```

Both services must report `healthy`. Check logs if needed:

```powershell
docker compose logs -f postgres
docker compose logs -f redis
```

Redis uses `REDISCLI_AUTH` from the `.env` password for its health check.

## 6. Database migration

From `backend` with the virtual environment active:

```powershell
alembic upgrade head
alembic current
```

`alembic current` must show `0004_phase4_job_matching (head)`.

## 7. Backend startup

From `backend` with the virtual environment active:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify in another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready
```

## 8. Frontend startup

In a new PowerShell window:

```powershell
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open <http://localhost:3000>. Next.js 16.5 blocks dev resources for
`127.0.0.1` unless it is added to `allowedDevOrigins`, so use `localhost` for
development. The top bar and dashboard must show
`Backend connected`, the backend environment, and `Available` for PostgreSQL
and Redis.

## 9. Test execution

Backend (from `backend`, virtual environment active):

```powershell
pytest
```

Frontend (from `frontend`):

```powershell
npm test
npm run typecheck
npm run lint
```

## 10. Shutdown

Press `Ctrl+C` in the backend and frontend terminals, then:

```powershell
docker compose down
```

To also delete the local database volume (destructive):

```powershell
docker compose down -v
```

## Resume storage settings (Phase 2)

Uploaded resumes are stored in a private local folder:

- `RESUME_STORAGE_DIR` — default `<project root>/storage/resumes`. It must be
  outside `frontend/` or startup validation fails.
- `RESUME_MAX_UPLOAD_BYTES` — default `10485760` (10 MB).

The folder is created on the first upload. `storage/` is ignored by Git.

## Job URL import notes (Phase 3)

- `httpx` is used for outbound HTML fetching; `lxml` is used for HTML parsing.
  Both are listed in `backend/requirements.txt`.
- URL import fetches only public HTTP/HTTPS pages. Localhost, private IPs,
  link-local addresses, cloud metadata addresses and internal hostnames are
  blocked. Redirects are revalidated. Requests have a 10-second timeout and a
  2 MB response limit.
- Automated tests mock DNS and HTTP responses. They never call real job sites.
- No browser automation is used. Login-only, CAPTCHA, MFA and paywalled pages
  are not supported. The user can enter the job manually when a page cannot be
  imported.

## Running without Docker

If Docker is unavailable, use a local PostgreSQL and Redis instance and set
`DATABASE_URL` and `REDIS_URL` in `.env` to those services. Then run
`alembic upgrade head`, start the backend, and start the frontend as above.
Docker Compose remains the recommended setup.

## Verification status (2026-12-30 closure audit)

Checked on the current audit machine:

- Git: repository has no commits yet; all Phase 1 files are untracked and
  unchanged. No commit or push was made.
- Backend: `pytest` passed 39 tests.
- Frontend: `npm test` passed 14 tests (2 files); `npm run typecheck` and
  `npm run lint` passed.
- Environment files: `.env` does not exist; `frontend/.env.local` contains
  only `NEXT_PUBLIC_API_BASE_URL` and is ignored by Git; `.env.example`
  contains placeholders only. A secret pattern scan found no keys.
- Docker: not installed. There is no `docker` command, no Docker service,
  and no `C:\Program Files\Docker` folder. The Docker Desktop uninstall log
  is dated 2026-12-17. `docker compose config`, container startup, container
  health checks, and container-based readiness/migrations were not run.
- Port 5433: a listener existed on `127.0.0.1:5433` with PID 12008. Windows
  reports no running process for that PID, so it is a stale orphaned
  listener from the earlier local PostgreSQL check. It was left untouched
  and is not used by the project.

Outstanding step on a machine with Docker Desktop:

```powershell
docker compose config
docker compose up -d
docker compose ps
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
alembic current
```

Then start the backend and frontend and confirm both containers report
`healthy` and `/api/v1/health/ready` reports `postgres` and `redis` as `ok`.

## Phase 2 verification status (2026-12-31)

Checked on the current machine:

- Backend: `pytest` passed 89 tests (39 Phase 1 + 50 Phase 2). One Starlette
  HTTPX deprecation warning was reported.
- Frontend: `npm test` passed 58 tests; `npm run typecheck` and `npm run lint`
  passed with no warnings.
- OpenAPI: 15 paths under `/api/v1` (2 health + 13 Phase 2 paths).
- Migration: on a temporary local PostgreSQL 18 cluster on
  `127.0.0.1:5434`, `alembic upgrade head`, `alembic downgrade 0001_baseline`,
  and `alembic upgrade head` all succeeded. After downgrade only
  `alembic_version` remained. The temporary cluster and data folder were
  removed afterwards.
- Docker: still not installed. `docker compose config`, container startup,
  and migrations against PostgreSQL 16 in Compose were not run.
- Port 5433: stale listener PID 12008 was left untouched.

## Phase 3 verification status (2026-12-31)

Checked on the current machine:

Closure audit (same day):

- Backend: `pytest` passed 171 tests (39 Phase 1 + 50 Phase 2 + 82 Phase 3).
  One Starlette HTTPX deprecation warning was reported.
- Frontend: `npm test` passed 79 tests (58 existing + 21 Phase 3);
  `npm run typecheck` and `npm run lint` passed with no errors or warnings.
- OpenAPI: 25 paths and 38 operations under `/api/v1` (Phase 1: 2 paths and
  2 operations; Phase 2: 13 paths and 22 operations; Phase 3: 10 paths and
  14 operations).
- Migration: on a new temporary local PostgreSQL 18 cluster on
  `127.0.0.1:5434` with a new isolated database `applypilot_audit`,
  `alembic upgrade head` applied `0001_baseline`,
  `0002_phase2_profile_resumes` and `0003_phase3_jobs`, and
  `alembic current` showed `0003_phase3_jobs (head)`. The earlier Phase 3
  upgrade, downgrade to `0002_phase2_profile_resumes` and re-upgrade check
  also passed. The temporary cluster and files were removed afterwards.
- Automated URL import tests use mocked DNS and mocked HTTP responses. New
  audit tests cover IP pinning with Host/SNI preservation, a non-default HTTP
  port, a redirect to another public host (each host pinned to its own IP),
  DNS rebinding after validation, and a redirect hop blocked when its host
  resolves privately. No external job site was used in automated tests.
- URL fetching against a real public page was checked once in the browser
  flow: `https://example.com/` returned a safe preview over HTTPS with IP
  pinning and SNI certificate validation.
- Manual browser verification: performed on a temporary local environment
  (PostgreSQL 18 on `127.0.0.1:5434`, backend on `127.0.0.1:8000`, Next dev
  at `http://localhost:3000`, Chromium browser panel). All five Phase 3 pages
  were opened: `/jobs`, `/jobs/add`, `/jobs/import`, `/jobs/[id]`,
  `/saved-jobs`. Manual job creation, duplicate candidates for the same
  application URL, URL import preview and confirmation, saved job toggle,
  status change, private notes and the saved jobs list worked. Desktop
  (1440x900) and mobile (390x844) layouts were checked on `/jobs`; no
  horizontal overflow was found.
- Browser findings: (1) at `http://127.0.0.1:3000`, Next.js 16.5 blocked dev
  resources, pages did not hydrate, and forms did a native submit; opening
  `http://localhost:3000` resolved this. Use `localhost` for development or
  add `127.0.0.1` to `allowedDevOrigins`. (2) The empty jobs list shows
  `Page 0 of 0 (0 jobs)` with pagination controls. (3) The top bar showed
  `Backend degraded` because Redis was not running; job APIs worked because
  readiness also checks Redis. These were recorded, not all were code-fixed.
- Docker: still not installed. `docker compose config`, container startup and
  migrations against PostgreSQL 16 in Compose were not run.

## Phase 4 verification status (2026-12-31)

Checked on the current machine:

- Backend: `pytest` passed 231 tests (Phase 1–4). Provider error paths are
  covered with mocked AI responses; no live Groq/OpenAI calls were made.
- Frontend: `npm test` passed 79 tests; `npm run typecheck` and `npm run lint`
  passed with no errors (warnings only).
- OpenAPI: 36 paths and 51 operations under `/api/v1` (Phase 4 adds 11 paths
  and 13 operations).
- Migration: Phase 4 migration SQL was generated and reviewed with Alembic
  offline mode against PostgreSQL dialect (upgrade, downgrade and re-upgrade).
  Live execution on this machine was not possible because the installed
  PostgreSQL 18 backend crashes on client connections (exception 0xC0000142).
  Docker Compose PostgreSQL 16 was not tested because Docker is not available.
- AI provider: Groq/OpenAI use one OpenAI-compatible HTTP client with
  `trust_env=False`, fixed endpoints, timeouts, retries on timeout/429/5xx and
  safe error codes. No provider SDKs are used.
