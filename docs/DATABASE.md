# Database

## PostgreSQL configuration

PostgreSQL runs through Docker Compose (`docker-compose.yml`):

- Image: `postgres:16-alpine`
- Container: `applypilot-postgres`
- User, password, database: `POSTGRES_USER`, `POSTGRES_PASSWORD`,
  `POSTGRES_DB` from `.env`
- Host port: `127.0.0.1:${POSTGRES_PORT:-5432}` (localhost only)
- Volume: `applypilot_postgres_data`
- Health check: `pg_isready` against the configured user and database

The backend uses `DATABASE_URL`, for example:

```text
postgresql+psycopg://applypilot:password@127.0.0.1:5432/applypilot
```

`Settings` rejects any `DATABASE_URL` that does not start with `postgresql`.
Credentials live only in `.env`, never in source code.

## SQLAlchemy setup

- Driver: `psycopg` 3 (`postgresql+psycopg://...`)
- `app/db/base.py` defines `Base(DeclarativeBase)`.
- `app/db/session.py`:
  - `get_engine()` lazily creates the engine with `pool_pre_ping=True`.
  - `get_session_factory()` creates sessions with `expire_on_commit=False`.
  - `get_db()` is the FastAPI dependency. It yields a session, rolls back on
    errors, and closes the session in all cases.
  - `check_database_health()` runs `SELECT 1` and returns False on database
    errors. It does not expose connection details.
  - `reset_database_state()` disposes the engine for test isolation.
- `app/services/health.py` uses `check_database_health()` for readiness.

Queries should use SQLAlchemy expressions or bound parameters. Do not build SQL
by string concatenation.

## Alembic configuration

- `backend/alembic.ini` sets `script_location = migrations`. The URL is left
  empty on purpose.
- `backend/migrations/env.py` reads `DATABASE_URL` from application settings
  and sets `target_metadata = Base.metadata`.
- `backend/migrations/versions/20261230_0001_baseline.py` is the Phase 1
  baseline. It creates no business tables; Alembic creates only
  `alembic_version`.
- `backend/migrations/versions/20261230_0002_phase2_profile_resumes.py` adds
  the Phase 2 tables.
- `backend/migrations/versions/20261231_0003_phase3_jobs.py` adds the Phase 3
  job discovery tables.
- `backend/migrations/versions/20261231_0004_phase4_job_matching.py` adds the
  Phase 4 AI job matching tables.
- `backend/migrations/versions/20261231_0005_answer_memory.py` adds reusable
  locally stored application answers.

## `answer_memories`

Stores user-confirmed answers for reuse on future application forms. A
normalized question hash is unique per local owner, so saving an answer to the
same question updates the remembered answer. `use_count` and `last_used_at`
show when remembered answers have been filled. The question and answer text
stay in the local PostgreSQL database and are not sent to the AI provider.

## Phase 2 tables

All tables use integer primary keys and timezone-aware `created_at` and
`updated_at` timestamps (UTC). Child tables reference the profile with
`ON DELETE CASCADE`.

### `user_profiles`

One row per owner key. Phase 2 uses owner key `local`.

- Unique constraint `uq_user_profiles_owner_key` on `owner_key`.
- Optional profile fields: `full_name`, `email`, `phone`, `location`,
  `headline`, `summary`, `linkedin_url`, `github_url`, `portfolio_url`,
  `current_company`, `current_title`, `years_experience`, `current_salary`,
  `expected_salary`, `salary_currency`, `notice_period_days`,
  `preferred_work_arrangement`, `preferred_locations`, `languages`,
  `certifications`, `availability`.
- Check constraints: `years_experience` 0–60, `current_salary` and
  `expected_salary` not negative, `notice_period_days` 0–365.

### `profile_experiences`

Employment records. Multiple rows per profile. Foreign key
`profile_id -> user_profiles.id` (`ON DELETE CASCADE`) with index
`ix_profile_experiences_profile_id`.

- Fields: `company_name`, `job_title`, `employment_type`, `location`,
  `work_arrangement`, `start_date`, `end_date`, `is_current`, `description`,
  `technologies`, `achievements`.
- Check constraints: `end_date` after `start_date` when both exist; `end_date`
  is null when `is_current` is true.

### `profile_education`

Education records. Multiple and incomplete rows per profile are allowed.
Foreign key `profile_id -> user_profiles.id` (`ON DELETE CASCADE`) with index
`ix_profile_education_profile_id`.

- Fields: `institution`, `degree`, `field_of_study`, `location`,
  `start_date`, `end_date`, `is_current`, `grade`, `description`,
  `relevant_courses`.
- Check constraints: `end_date` after `start_date` when both exist; `end_date`
  is null when `is_current` is true.

### `profile_skills`

Skills with a fixed category. Foreign key
`profile_id -> user_profiles.id` (`ON DELETE CASCADE`) with index
`ix_profile_skills_profile_id`.

- Fields: `name`, `category`, `proficiency`, `years_experience`.
- Unique constraint `uq_profile_skills_profile_name` on
  (`profile_id`, `name`). The service also checks case-insensitive duplicates.
- Check constraints: category in the fixed list; proficiency in
  `beginner`, `intermediate`, `advanced`, `expert` or null;
  `years_experience` 0–60.

### `resumes`

Uploaded resume metadata. Keyed by `owner_key` with index
`ix_resumes_owner_key`.

- Fields: `owner_key`, `original_filename`, `stored_filename`, `file_type`,
  `mime_type`, `file_size`, `sha256`, `version`, `is_active`,
  `extraction_status`, `created_at`, `updated_at`.
- Unique constraints: `uq_resumes_stored_filename` on `stored_filename`;
  `uq_resumes_owner_sha256` on (`owner_key`, `sha256`) for duplicate detection.
- Check constraints: `file_size > 0`, `version > 0`.
- Files live in private storage (`RESUME_STORAGE_DIR`), not in the database.

### `resume_extractions`

One extraction record per resume. Foreign key
`resume_id -> resumes.id` (`ON DELETE CASCADE`). Unique constraint
`uq_resume_extractions_resume_id`.

- Fields: `status` (`PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`,
  `NEEDS_REVIEW`), `raw_text`, `error_message`, `extractor_version`,
  timestamps.

### `resume_extraction_items`

One suggestion per row. Foreign key
`extraction_id -> resume_extractions.id` (`ON DELETE CASCADE`) with index
`ix_resume_extraction_items_extraction_id`.

- Fields: `item_type`, `field_name`, `suggested_value`, `item_status`
  (`PENDING`, `CONFIRMED`, `REJECTED`), `confidence`, `source_snippet`,
  `reviewed_at`, timestamps.
- Check constraints on `item_type` and `item_status`.

## Phase 3 tables

All tables use integer primary keys and timezone-aware `created_at` and
`updated_at` timestamps where shown (UTC).

### `job_sources`

Discovery sources. Unique constraint `uq_job_sources_type_name` on
(`source_type`, `source_name`).

- Fields: `source_name`, `source_type` (`manual`, `url_import`, `api`,
  `feed`), `base_url`, `enabled`, `description`, timestamps.
- Phase 3 creates `Manual Entry` and `URL Import` on first use. Future API or
  feed adapters can register their own source rows.

### `jobs`

Central normalized job postings.

- Fields: `title`, `title_normalized`, `company_name`,
  `company_name_normalized`, `company_website`, `company_location`,
  `job_location`, `country`, `employment_type`, `workplace_type`, `experience_level`,
  `minimum_experience_years`, `maximum_experience_years`, `salary_min`,
  `salary_max`, `salary_currency`, `salary_period`, `description`,
  `requirements`, `responsibilities`, `qualifications`, `benefits`,
  `application_url`, `application_url_normalized`, `source_id`, `source_job_id`,
  `external_job_id`, `posted_at`, `expires_at`, `discovered_at`,
  `last_seen_at`, `status`, `content_hash`, `created_at`, `updated_at`.
- `source_id` references `job_sources.id` with `ON DELETE SET NULL`.
- Unique constraint `uq_jobs_source_external` on (`source_id`,
  `external_job_id`). Multiple nulls are allowed.
- Check constraints: non-negative salaries, `salary_max >= salary_min`,
  experience `0–80`, `maximum_experience_years >= minimum_experience_years`,
  workplace type in `remote`, `hybrid`, `onsite`, `unknown`, status in
  `NEW`, `SAVED`, `DISMISSED`, `ARCHIVED`, `REVIEW_LATER`.
- Indexes: `title_normalized`, `company_name_normalized`, `job_location`,
  `country`, `workplace_type`, `employment_type`, `experience_level`,
  `source_id`, `posted_at`, `discovered_at`, `status`, `content_hash` and
  `application_url_normalized`.
- Missing information stays null. Workplace type defaults to `unknown`; it
  is never assumed remote.

### `job_imports`

One URL import attempt and its preview data.

- Fields: `source_id` (`job_sources.id`, `ON DELETE SET NULL`), `input_url`,
  `status` (`EXTRACTED`, `IMPORTED`, `FAILED`), `imported_job_id`
  (`jobs.id`, `ON DELETE SET NULL`), `error_code`, `error_message`,
  `preview_data` (JSON), `started_at`, `completed_at`, `created_at`.
- Indexes on `source_id` and `status`. Check constraint on `status`.
- `preview_data` stores the normalized extracted job, missing fields, notes,
  extraction method and original metadata for later inspection.

### `saved_jobs`

Local user saved jobs, workflow status and private notes.

- Fields: `job_id` (`jobs.id`, `ON DELETE CASCADE`), `user_key` (default
  `local`), `saved_at`, `notes`, `user_status`, timestamps.
- Unique constraint `uq_saved_jobs_job_user` on (`job_id`, `user_key`).
- Check constraint on `user_status`. Indexes on `job_id`, `user_key` and
  `user_status`.

## Phase 4 tables

All tables use integer primary keys and timezone-aware `created_at` and
`updated_at` timestamps where shown (UTC).

### `job_requirement_analyses`

Cached AI requirement extraction per job and job fingerprint.

- Fields: `job_id` (`jobs.id`, `ON DELETE CASCADE`), `status`
  (`COMPLETED`, `FAILED`), `job_fingerprint`, `prompt_version`, `provider`,
  `model`, `extracted_requirements` (JSON), `error_code`, `error_message`,
  `extracted_at`, timestamps.
- Indexes on `job_id` and `job_fingerprint`.

### `job_matches`

Stored match result for a job, user, profile and resume inputs.

- Fields: `job_id` (`jobs.id`, `ON DELETE CASCADE`), `user_key`,
  `requirement_analysis_id` (`job_requirement_analyses.id`,
  `ON DELETE SET NULL`), `profile_fingerprint`, `resume_id`,
  `resume_version`, `resume_fingerprint`, `input_fingerprint`,
  `input_components` (JSON), `match_score`, `match_confidence`,
  `data_completeness`, `match_category` (`high`, `medium`, `low`),
  `category_scores` (JSON), `matching_explanation` (JSON), `missing_skills`
  (JSON), `matching_strengths` (JSON), `potential_concerns` (JSON),
  `provider`, `model`, `algorithm_version`, `prompt_version`,
  `scoring_weights` (JSON), `created_at`.
- Indexes on `job_id`, `user_key`, `match_score`, `created_at`.
- Check constraints: score, confidence and completeness `0–100`; category in
  `high`, `medium`, `low`.

### `job_match_evidence`

Evidence rows for a match.

- Fields: `match_id` (`job_matches.id`, `ON DELETE CASCADE`), `category`
  (`skills`, `experience`, `responsibilities`, `education`, `preferences`),
  `requirement`, `user_evidence`, `job_evidence`, `match_type` (`EXACT`,
  `ALIAS`, `RELATED`, `MISSING`, `UNKNOWN`), `confidence` (0–100),
  `explanation`, `source_reference`, `created_at`.
- Index on `match_id`.

### `matching_settings`

Per-user scoring weights.

- Fields: `user_key` (unique), `weights` (JSON), timestamps.

## Migration workflow

Run commands from `backend` with the virtual environment active.

```powershell
# Apply all migrations
alembic upgrade head

# Show the current revision
alembic current

# Create a new revision (after adding models)
alembic revision --autogenerate -m "describe change"

# Review the generated file before applying it
alembic upgrade head

# Revert one revision
alembic downgrade -1
```

For autogenerate, import new model modules in `app/models/__init__.py` so
`Base.metadata` contains them. Always review autogenerated migrations before
applying them to a shared database.

## Verified migration behavior

On 2026-12-31 a temporary local PostgreSQL 18 cluster on `127.0.0.1:5434`
was used to test the migration with real PostgreSQL:

- `alembic upgrade head` from an empty database applied `0001_baseline` and
  `0002_phase2_profile_resumes`.
- `alembic downgrade 0001_baseline` removed all Phase 2 tables. Only
  `alembic_version` stayed.
- `alembic upgrade head` applied `0002_phase2_profile_resumes` again.

The temporary cluster and data folder were then removed. Docker Compose
PostgreSQL 16 was not tested because Docker is not available on this machine.

### Phase 3 migration check (2026-12-31)

On a new temporary local PostgreSQL 18 cluster on `127.0.0.1:5434` with an
empty isolated database `applypilot_p3`:

- `alembic upgrade head` applied `0001_baseline`,
  `0002_phase2_profile_resumes`, and `0003_phase3_jobs`. `alembic current`
  showed `0003_phase3_jobs (head)`.
- The 4 Phase 3 tables, 13 job indexes, 3 import/saved indexes, 3 unique
  constraints, 10 check constraints and 4 foreign keys were present.
- `alembic downgrade 0002_phase2_profile_resumes` removed all Phase 3 tables
  and kept all Phase 2 tables. `alembic current` showed
  `0002_phase2_profile_resumes`.
- `alembic upgrade head` applied `0003_phase3_jobs` again.
- The temporary cluster, database files, logs and script were removed
afterwards. Docker Compose PostgreSQL 16 was not tested because Docker is
not available on this machine.

On 2026-12-31 the closure audit repeated `alembic upgrade head` on another
new temporary PostgreSQL 18 database `applypilot_audit` on `127.0.0.1:5434`.
It applied `0001_baseline`, `0002_phase2_profile_resumes` and
`0003_phase3_jobs`; `alembic current` showed `0003_phase3_jobs (head)`. The
temporary cluster and files were removed afterwards.

### Phase 4 migration check (2026-12-31)

The Phase 4 migration SQL was generated and reviewed with Alembic offline mode
against PostgreSQL dialect (`alembic upgrade/downgrade --sql`). It creates the 4
Phase 4 tables, indexes, foreign keys and check constraints, and the downgrade
drops them in reverse order. Live PostgreSQL execution could not be run on this
machine because the installed PostgreSQL 18 backend crashes on client connections
(exception 0xC0000142); the SQL was validated by generation instead. Docker
Compose PostgreSQL 16 was not tested because Docker is not available on this
machine.
