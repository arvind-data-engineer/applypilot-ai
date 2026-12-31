# API

## Base URL

```text
http://127.0.0.1:8000/api/v1
```

Interactive documentation is available at <http://127.0.0.1:8000/docs> and
the OpenAPI schema at <http://127.0.0.1:8000/openapi.json>.

All endpoints are synchronous HTTP JSON endpoints except resume upload, which
uses `multipart/form-data`. Version 1 lives under `/api/v1`. CORS allows only
origins from `CORS_ORIGINS`.

This local single-user API has no authentication. Profile, resume, and answer
memory endpoints operate on one local owner key, `local`.

## Health (liveness)

```text
GET /api/v1/health
```

Returns `200 OK` when the application process is running. It does not check
PostgreSQL or Redis, so it stays `200` while a dependency is temporarily down.

Example response:

```json
{
  "status": "ok",
  "service": "ApplyPilot AI",
  "version": "0.1.0",
  "environment": "development",
  "api_version": "v1"
}
```

Fields:

| Field | Meaning |
| --- | --- |
| `status` | Always `ok` when the process responds |
| `service` | Configured application name |
| `version` | Backend application version |
| `environment` | `development`, `test`, `staging`, or `production` |
| `api_version` | API version identifier (`v1`) |

## Readiness

```text
GET /api/v1/health/ready
```

Checks PostgreSQL (`SELECT 1`) and Redis (`PING`).

Ready response (`200 OK`):

```json
{
  "status": "ready",
  "checks": {
    "postgres": { "status": "ok" },
    "redis": { "status": "ok" }
  }
}
```

Not-ready response (`503 Service Unavailable`):

```json
{
  "status": "not_ready",
  "checks": {
    "postgres": { "status": "ok" },
    "redis": { "status": "unavailable" }
  }
}
```

Each dependency reports `ok` or `unavailable`. Error details and connection
strings are never returned.

## Profile

The profile has one record for owner key `local` and is created on demand.

- `GET /api/v1/profile` returns the profile. It returns `404` with code
  `profile_not_found` until the profile is created.
- `PUT /api/v1/profile` creates or updates the profile. All fields are
  optional. An unknown field value is stored as `null`, not invented.
- Validated fields include `email` (email format) and URL fields (for example
  `linkedin_url`, `github_url`, `portfolio_url`).
- `full_name`, `years_experience`, `current_salary`, `expected_salary`, and
  `notice_period_days` have range checks.

## Saved application answers

Answers are stored locally and keyed by a normalized version of the question.
Saving the same question again updates its remembered answer.

- `GET /api/v1/answers` — list remembered questions and answers. Optional
  `search` filters by question or answer.
- `POST /api/v1/answers` — save or update a user-provided answer, for example:

  ```json
  {
    "question": "Will you now or in the future require visa sponsorship?",
    "answer": "No"
  }
  ```

- `POST /api/v1/answers/{answer_id}/use` — record that a remembered answer was
  used.
- `DELETE /api/v1/answers/{answer_id}` — forget a saved answer.

The extension only stores an answer when the user selects **Remember this
answer next time**. Questions and answers are not sent to an AI provider.

## Employment history

- `GET /api/v1/profile/experiences` — list records.
- `POST /api/v1/profile/experiences` — create a record (`201`).
- `PATCH /api/v1/profile/experiences/{experience_id}` — update a record.
- `DELETE /api/v1/profile/experiences/{experience_id}` — delete a record (`204`).

Multiple records are allowed. Dates are validated: `end_date` must be after
`start_date`. When `is_current` is true, `end_date` must be empty. Invalid
dates return `400` with code `invalid_date_range`. Missing records return
`404` with code `experience_not_found`. Creating a child record creates an
empty profile if needed.

## Education history

- `GET /api/v1/profile/education` — list records.
- `POST /api/v1/profile/education` — create a record (`201`).
- `PATCH /api/v1/profile/education/{education_id}` — update a record.
- `DELETE /api/v1/profile/education/{education_id}` — delete a record (`204`).

Multiple and incomplete education records are allowed. Only the date rules are
enforced: `end_date` after `start_date`, and no `end_date` when `is_current` is
true. Invalid dates return `400` with code `invalid_date_range`. Missing
records return `404` with code `education_not_found`.

## Skills

- `GET /api/v1/profile/skills` — list skills.
- `POST /api/v1/profile/skills` — create a skill (`201`).
- `PATCH /api/v1/profile/skills/{skill_id}` — update a skill.
- `DELETE /api/v1/profile/skills/{skill_id}` — delete a skill (`204`).

Fixed skill categories: `programming_languages`, `databases`,
`cloud_platforms`, `data_engineering`, `data_analytics`, `frameworks`, `tools`,
`soft_skills`, `other`.

Proficiency is optional: `beginner`, `intermediate`, `advanced`, `expert`.
The API never sets a proficiency level automatically.

Skill names are unique per profile, case-insensitively. A duplicate returns
`409` with code `skill_exists`. Missing skills return `404` with code
`skill_not_found`. `years_experience` is limited to 0–60.

## Resumes

- `POST /api/v1/resumes` — upload a resume (`201`).
  - Request: `multipart/form-data` with field `file`.
  - Allowed types: PDF (`.pdf`) and DOCX (`.docx`) only.
  - Validation: extension, MIME type, and file content must agree.
  - Maximum size: 10 MB (`RESUME_MAX_UPLOAD_BYTES`).
  - Stored with a UUID filename in private storage (`RESUME_STORAGE_DIR`).
  - A SHA-256 hash is saved. A duplicate file returns `409` with code
    `duplicate_resume`. A new version is created for a different file with the
    same name.
  - Upload runs extraction automatically.
- `GET /api/v1/resumes` — list resumes.
- `GET /api/v1/resumes/{resume_id}` — get resume details.
- `DELETE /api/v1/resumes/{resume_id}` — delete a resume and its stored file
  (`204`).
- `POST /api/v1/resumes/{resume_id}/activate` — set this resume as active and
  clear the flag on other resumes.
- `POST /api/v1/resumes/{resume_id}/extract` — run text extraction and rule
  suggestions again.
- `GET /api/v1/resumes/{resume_id}/extraction` — get raw text, status, and
  suggestions.
- `POST /api/v1/resumes/{resume_id}/extraction/confirm` — confirm or reject
  suggestions.

Upload error codes:

| Status | Code | Meaning |
| --- | --- | --- |
| 400 | `invalid_file_type` | Extension or MIME type is not PDF/DOCX |
| 400 | `invalid_file_content` | Empty file or content does not match the type |
| 409 | `duplicate_resume` | The same file content already exists |
| 413 | `file_too_large` | File is larger than the configured limit |
| 404 | `resume_not_found` | Resume ID does not exist |

Extraction statuses: `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`,
`NEEDS_REVIEW`. Extraction is deterministic (PyMuPDF for PDF, python-docx for
DOCX). It does not use OCR or AI. A document with no readable text stays
`NEEDS_REVIEW` or `FAILED`. Suggestions are never applied to the profile
automatically.

### Confirm or reject suggestions

Request body:

```json
{
  "items": [
    {
      "item_id": 1,
      "action": "confirm",
      "value": null,
      "overwrite_existing": false
    },
    {
      "item_id": 2,
      "action": "reject"
    }
  ]
}
```

- `action` is `confirm` or `reject`.
- `value` is optional and lets the user edit a suggestion before confirming.
- `overwrite_existing` must be `true` to replace a non-empty, different
  profile field. Otherwise the API returns `409` with code
  `profile_conflict` and conflict details.
- Duplicate skills are skipped and listed in `skipped`.
- Invalid edited values return `400` with code `invalid_suggestion_value`.
- Already reviewed items return `409` with code `item_already_reviewed`.
- Unconfirmed suggestions stay in the extraction record. They are kept apart
  from the verified profile.

Response fields: `processed`, `applied`, `skipped`, `items`.

## Jobs (Phase 3)

All job endpoints use the local user key `local` for saved job records. No
authentication exists.

### Job management

- `POST /api/v1/jobs` — create a job manually (`201`). Optional query
  `allow_duplicate=true` overrides likely duplicates. A `409 duplicate_job`
  error includes `details.duplicates` with candidates and match reasons.
- `GET /api/v1/jobs` — search, filter, sort and paginate jobs.
- `GET /api/v1/jobs/{job_id}` — get job details.
- `PATCH /api/v1/jobs/{job_id}` — partially update a job.
- `DELETE /api/v1/jobs/{job_id}` — delete a job and its saved entry (`204`).

Create and update fields: `title` (required on create), `company_name`
(required on create), `company_website`, `company_location`, `job_location`,
`country`, `employment_type` (`full_time`, `part_time`, `contract`,
`internship`, `temporary`, `freelance`, `other`), `workplace_type` (`remote`,
`hybrid`, `onsite`, `unknown`), `experience_level`,
`minimum_experience_years`, `maximum_experience_years`, `salary_min`,
`salary_max`, `salary_currency`, `salary_period` (`year`, `month`, `week`,
`day`, `hour`), `description`, `requirements`, `responsibilities`,
`qualifications`, `benefits`, `application_url`, `source_job_id`,
`external_job_id`, `posted_at`, `expires_at`.

Rules:

- Missing optional values stay `null`. Missing workplace type stays `unknown`.
- URLs must be valid HTTP or HTTPS URLs without credentials.
- Salary values must be non-negative and `salary_max >= salary_min`.
- Experience values must be 0–80 and `maximum >= minimum`.
- `expires_at` cannot be earlier than `posted_at`.
- Partial update range errors return `400` with codes `invalid_salary_range`,
  `invalid_experience_range` or `invalid_date_range`.
- Missing jobs return `404 job_not_found`.

`GET /api/v1/jobs` query parameters: `q` (job title keywords), `title`,
`company`, `location`, `country`, `workplace_type`, `employment_type`,
`experience_level`, `min_salary`, `max_salary`, `salary_currency`,
`posted_after`, `posted_before`, `source_id`, `source_type` (`manual`,
`url_import`, `api`, `feed`), `saved` (`true`/`false`), `status`, `sort`
(`newest`, `oldest`, `company`, `title`), `page` (1 or greater), `page_size`
(1–100, default 20).

Response: `items`, `total`, `page`, `page_size`, `pages`, `sort`. Each job
includes `is_saved`, `saved_at`, `notes`, `user_status`, `source_id`,
`source_name`, `source_type`, `status` and timestamps.

### URL imports

- `POST /api/v1/jobs/import/preview` — body `{ "url": "https://..." }`.
  Validates the URL and DNS answers (SSRF protection), fetches one HTML page,
  extracts job data and stores an import preview. Returns `import_id`,
  `input_url`, `source_name`, `source_type`, `extraction_method`, `status`,
  `job`, `missing_fields`, `notes`, `duplicates`, error fields and timestamps.
  No job is saved at this step.
- `POST /api/v1/jobs/import/confirm` — body:

  ```json
  {
    "import_id": 1,
    "job": { "title": "Data Engineer", "company_name": "Acme Corp" },
    "allow_duplicate": false,
    "merge_into_job_id": null
  }
  ```

  Validates the submitted job data and saves it (`201`). The import record
  becomes `IMPORTED` and links to the new job. With `merge_into_job_id`, only
  empty fields of the existing job are filled and the existing source is kept.
  Duplicates return `409 duplicate_job` with candidates. An already confirmed
  import returns `409 import_already_confirmed`; a failed import returns
  `400 import_not_confirmable`.
- `GET /api/v1/jobs/imports` — list import records. Query: `status`, `page`,
  `page_size`. Response: `items`, `total`, `page`, `page_size`, `pages`.
- `GET /api/v1/jobs/imports/{import_id}` — get one import record and its saved
  preview data. Missing records return `404 import_not_found`.

Import failure codes (safe messages, HTTP 400): `invalid_url`,
`unsupported_scheme`, `blocked_host`, `blocked_address`, `dns_failure`,
`timeout`, `response_too_large`, `invalid_content_type`, `fetch_failed`,
`too_many_redirects`, `invalid_html`. Failed attempts are stored with status
`FAILED` and their error code/message. Pages that need login, CAPTCHA, MFA or
payment are not supported; the user can enter the job manually.

### Saved jobs

- `POST /api/v1/jobs/{job_id}/save` — save a job (`201`). Returns the saved
  entry with its job.
- `DELETE /api/v1/jobs/{job_id}/save` — remove a saved job and reset job status
  to `NEW` (`204`).
- `PATCH /api/v1/jobs/{job_id}/status` — body `{ "status": "SAVED" }`.
  Statuses: `NEW`, `SAVED`, `DISMISSED`, `ARCHIVED`, `REVIEW_LATER`.
- `PATCH /api/v1/jobs/{job_id}/notes` — body `{ "notes": "text" }` or
  `{ "notes": null }`. Notes are private to the local user. Missing notes create
  a saved entry with status `SAVED` if the job was not saved.
- `GET /api/v1/saved-jobs` — list saved jobs. Query: `status`, `q` (title,
  company or notes), `page`, `page_size`. Response: `items`, `total`, `page`,
  `page_size`, `pages`. Each item includes `job` details.

## Job matching (Phase 4)

All matching endpoints use the local user key `local` for saved settings and
match history. No authentication exists. AI calls use the configured provider
(`AI_PROVIDER`, `GROQ_API_KEY`/`OPENAI_API_KEY`, `AI_MODEL`); when no provider
is configured, AI endpoints return `503 ai_not_configured`.

### Requirement analysis

- `POST /api/v1/jobs/{job_id}/analyze-requirements` — extract and store job
  requirements using the configured AI provider. Query `force=true` reruns.
- `GET /api/v1/jobs/{job_id}/requirements` — get the latest extracted
  requirements. Returns `404 requirement_analysis_not_found` when none exists.

### Matching

- `POST /api/v1/jobs/{job_id}/match` — run or reuse a match. Body:
  `{ "force": false, "force_requirements": false }`. Reuses a stored match when
  inputs are unchanged.
- `GET /api/v1/jobs/{job_id}/match` — get the latest match for a job.
- `POST /api/v1/jobs/{job_id}/match/refresh` — force a new requirement
  analysis and match.
- `GET /api/v1/jobs/{job_id}/match-history` — list previous match results.

### Listing and ranking

- `GET /api/v1/jobs/matches` — list stored match results. Query: `job_id`,
  `match_category`, `page`, `page_size`.
- `GET /api/v1/jobs/matches/{match_id}` — get one match with evidence.
- `GET /api/v1/jobs/ranked` — list jobs ranked by match score. Query:
  `match_category`, `min_score`, `include_stale`, `sort`, `page`, `page_size`.

### Settings and dashboard

- `GET /api/v1/matching/settings` — get scoring weights.
- `PUT /api/v1/matching/settings` — update scoring weights (must total 100).
- `GET /api/v1/matching/dashboard` — basic matching metrics.

AI provider error codes: `ai_not_configured` (503), `ai_timeout` (504),
`ai_rate_limited` (429), `ai_provider_unavailable` (503),
`ai_invalid_response` (502), `ai_request_failed` (502).

## Error behavior

Errors use one JSON shape:

```json
{
  "error": {
    "code": "not_found",
    "message": "Not Found"
  }
}
```

Validation errors add safe field details:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": [
      {
        "location": ["body", "field"],
        "message": "Input should be a valid integer",
        "type": "int_parsing"
      }
    ]
  }
}
```

| Status | Code examples |
| --- | --- |
| 400–499 | `not_found`, `method_not_allowed`, `validation_error`, `app_error` codes |
| 500 | `internal_server_error` with a generic message |
| 503 | Readiness body with `status: "not_ready"` |

Unexpected errors return `500` with a generic message. Internal exception text
is never sent to clients; the server logs only the error type and request path.

## Endpoint summary

Phase 1:

- `GET /api/v1/health`
- `GET /api/v1/health/ready`

Phase 2 (13 paths; 15 paths and 24 operations in total with Phase 1):

- `/api/v1/profile` (`GET`, `PUT`)
- `/api/v1/profile/experiences` (`GET`, `POST`)
- `/api/v1/profile/experiences/{experience_id}` (`PATCH`, `DELETE`)
- `/api/v1/profile/education` (`GET`, `POST`)
- `/api/v1/profile/education/{education_id}` (`PATCH`, `DELETE`)
- `/api/v1/profile/skills` (`GET`, `POST`)
- `/api/v1/profile/skills/{skill_id}` (`PATCH`, `DELETE`)
- `/api/v1/resumes` (`GET`, `POST`)
- `/api/v1/resumes/{resume_id}` (`GET`, `DELETE`)
- `/api/v1/resumes/{resume_id}/activate` (`POST`)
- `/api/v1/resumes/{resume_id}/extract` (`POST`)
- `/api/v1/resumes/{resume_id}/extraction` (`GET`)
- `/api/v1/resumes/{resume_id}/extraction/confirm` (`POST`)

Phase 3 adds 10 paths with 14 operations (25 paths and 38 operations in total):

- `/api/v1/jobs` (`GET`, `POST`)
- `/api/v1/jobs/{job_id}` (`GET`, `PATCH`, `DELETE`)
- `/api/v1/jobs/import/preview` (`POST`)
- `/api/v1/jobs/import/confirm` (`POST`)
- `/api/v1/jobs/imports` (`GET`)
- `/api/v1/jobs/imports/{import_id}` (`GET`)
- `/api/v1/jobs/{job_id}/save` (`POST`, `DELETE`)
- `/api/v1/jobs/{job_id}/status` (`PATCH`)
- `/api/v1/jobs/{job_id}/notes` (`PATCH`)
- `/api/v1/saved-jobs` (`GET`)

Phase 4 adds 11 paths with 13 operations (36 paths and 51 operations in total):

- `/api/v1/jobs/{job_id}/analyze-requirements` (`POST`)
- `/api/v1/jobs/{job_id}/requirements` (`GET`)
- `/api/v1/jobs/{job_id}/match` (`POST`, `GET`)
- `/api/v1/jobs/{job_id}/match/refresh` (`POST`)
- `/api/v1/jobs/{job_id}/match-history` (`GET`)
- `/api/v1/jobs/matches` (`GET`)
- `/api/v1/jobs/matches/{match_id}` (`GET`)
- `/api/v1/jobs/ranked` (`GET`)
- `/api/v1/matching/settings` (`GET`, `PUT`)
- `/api/v1/matching/dashboard` (`GET`)

Phase 5 adds 3 paths and 4 operations (39 paths and 55 operations total):

- `/api/v1/answers` (`GET`, `POST`)
- `/api/v1/answers/{answer_id}/use` (`POST`)
- `/api/v1/answers/{answer_id}` (`DELETE`)
