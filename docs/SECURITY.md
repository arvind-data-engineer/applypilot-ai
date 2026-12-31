# Security

## Secret management

- `.env` is ignored by Git (`.gitignore` includes `.env`, `.env.*`, and
  `!.env.example`).
- `.env.example` contains placeholders only. Real keys and passwords must
  never be committed.
- `GROQ_API_KEY` and `OPENAI_API_KEY` are optional in Phase 1 and Phase 2.
  They are stored as Pydantic `SecretStr` values so they do not appear in
  `repr()` or logs.
- `Settings` validation stops startup for invalid environments, log levels,
  URLs, ports, or unsupported AI providers.

## CORS

- `CORSMiddleware` allows only origins listed in `CORS_ORIGINS`
  (comma-separated).
- Default local origins: `http://localhost:3000` and
  `http://127.0.0.1:3000`.
- Do not use `*` in production. Add the exact frontend origin when the port
  changes.
- Tests verify that configured origins are allowed and other origins are not.

## Database credentials

- Database credentials exist only in `.env` (and in the container environment
  through Docker Compose).
- `DATABASE_URL` is read from settings by SQLAlchemy and Alembic. It is not
  hardcoded in application code.
- Docker Compose requires `POSTGRES_PASSWORD` and `REDIS_PASSWORD` to be set
  (the `:?` syntax fails fast if they are missing).
- Compose binds database and Redis ports to `127.0.0.1` only. The containers
  are not exposed on external network interfaces.
- Local development credentials must not be used in production.

## Resume upload security (Phase 2)

- Allowed types are PDF (`.pdf`) and DOCX (`.docx`) only.
- Uploads are checked by extension, MIME type, and file content. Fake or
  corrupted files are rejected with `400 invalid_file_content`.
- Maximum size is 10 MB by default (`RESUME_MAX_UPLOAD_BYTES`). Oversized
  files return `413 file_too_large`.
- Stored files get a UUID filename. The original filename is kept only as
  metadata for display.
- Storage is a private local folder (`RESUME_STORAGE_DIR`, default
  `<project root>/storage/resumes`). Settings reject any path inside
  `frontend/`, so files are never served as static web assets.
- `storage/` is ignored by Git, so uploaded personal files are not committed.
- Files are hashed with SHA-256. The same content for the same local owner is
  rejected with `409 duplicate_resume`.
- Deleting a resume removes its database row and its stored file. Removal of a
  missing file does not fail the request.
- Error messages for uploads and extraction are safe. They do not include
  file paths, stack traces, or internal exception text. Logs record safe
  identifiers, not resume text.

## Job URL import security (Phase 3)

User-provided job URLs create a server-side request forgery (SSRF) risk. The
backend applies these controls in `app/services/url_safety.py` and
`app/integrations/job_sources/url_import.py`:

- Only `http` and `https` schemes are allowed. Other schemes such as `file`,
  `ftp`, `gopher` and `javascript` are rejected.
- URLs with embedded credentials are rejected.
- Hostnames `localhost`, `*.localhost`, `*.local`, `*.internal`,
  `metadata.google.internal` and similar names are blocked.
- Every resolved IP address must be globally routable. The check rejects
  loopback (`127.0.0.0/8`, `::1`), private IPv4 ranges (`10/8`, `172.16/12`,
  `192.168/16`), private IPv6 ranges (`fc00::/7`), link-local ranges
  (`169.254.0.0/16`, `fe80::/10`), multicast, reserved, unspecified, carrier
  NAT, IPv4-mapped IPv6 and other non-global addresses. If any DNS answer is
  non-public, the request is refused.
- Cloud metadata addresses such as `169.254.169.254` are blocked.
- Every redirect target is rejoined and revalidated before it is requested.
  Redirect chains are limited to 5 hops.
- Requests use a 10-second timeout, `trust_env=False` (proxy environment
  variables are ignored), a 2 MB response size limit checked while streaming,
  and a `text/html` or `application/xhtml+xml` content-type check.
- HTML is parsed with lxml without executing scripts. Embedded links are
  never followed automatically. Only the single user-provided URL is fetched.
- The backend never bypasses login, CAPTCHA, MFA, paywalls, anti-bot controls
  or access controls. No browser automation is used.
- Import errors use safe messages and stable codes (`invalid_url`,
  `unsupported_scheme`, `blocked_host`, `blocked_address`, `dns_failure`,
  `timeout`, `response_too_large`, `invalid_content_type`, `fetch_failed`,
  `too_many_redirects`, `invalid_html`). Internal resolver text and exception
text are not returned or logged.
- Duplicate checks run before saving. Imported data is stored only after the
  user reviews and confirms it; the preview is kept in `job_imports`.

DNS answer pinning (DNS rebinding control):

- After validation, the fetcher connects directly to the first validated
  public IP address. The request URL uses that IP address, so the HTTP client
  does not resolve the hostname again for the connection.
- The original hostname stays in the HTTP `Host` header. For HTTPS, the
  original hostname is also passed as the TLS SNI and certificate hostname
  through the `sni_hostname` extension. Certificate verification still checks
  the original hostname, not the IP address.
- Each redirect hop is resolved and validated again before its request. If
  any DNS answer for that hop is non-public, the hop is blocked before a
  request is sent. Each hop then pins the IP address validated for that hop.
- Automated tests cover a resolver that returns a public address first and
  private addresses later, a redirect to a different public host (each host
  pinned to its own validated IP), a non-default HTTP port, and a redirect to
  a hostname that resolves privately. No real external site is used in the
  automated tests.

Residual risk: pinning prevents a DNS answer change from moving a request to
another IP after validation. If the validated public IP itself is hostile, the
request goes to that public server. That is normal outbound HTTP behavior.
Proxy environment variables are ignored (`trust_env=False`). This feature is
for local single-user use only.

## AI job matching security (Phase 4)

- AI provider keys stay in `.env` as `SecretStr` and are never logged or
  returned. Provider error messages returned to clients are safe codes only.
- AI requests use `trust_env=False`, fixed provider endpoints, timeouts,
  retries only on timeout/429/5xx, and no provider SDKs.
- Prompt inputs are validated and injection patterns are flagged; prompts
  are versioned centrally. Resume text excludes contact fields and only
  confirmed profile/resume items are used.
- Matching scores are deterministic outside of AI calls; AI is used only for
  requirement extraction and semantic assessment of responsibilities and
  experience.
- No demographic or protected-class attributes are sent to the AI provider.

## Logging restrictions

- Logs never include API keys, passwords, or full connection URLs.
- The backend logs only the HTTP method and path for unexpected errors.
- Error responses use generic messages. Stack traces and exception text stay
  on the server.
- API responses contain no secrets. Tests check that keys and passwords do not
  appear in health responses.
- Resume raw text, profile personal data and imported job page contents are
  not logged.
- Do not log request bodies that may contain credentials or personal data.

## Safe error responses

All errors use a consistent shape: `{"error": {"code", "message"}}`.
Unexpected exceptions produce `500` with `An unexpected error occurred.`
Validation errors return field locations and messages only.

## Keep secrets out of frontend code

Only `NEXT_PUBLIC_*` values are exposed to the browser. Phase 1 and Phase 2
expose only `NEXT_PUBLIC_API_BASE_URL`. Never put API keys or database URLs in
frontend environment variables.

## Local security assumptions

- The frontend, backend, PostgreSQL, Redis, and resume storage are intended
  for local development on one Windows machine.
- Services bind to `127.0.0.1`.
- No authentication or user management exists in Phase 1 or Phase 2. Phase 2
  uses one local owner key, `local`, for profile and resume records.
- Before any network deployment, add authentication, TLS, strong unique
  passwords, secret storage, and production CORS settings.

## Phase 1, Phase 2, Phase 3 and Phase 4 security non-goals

Authentication, authorization, rate limiting, malware scanning, encryption at
rest, and user management are out of scope for Phase 1 and Phase 2.
