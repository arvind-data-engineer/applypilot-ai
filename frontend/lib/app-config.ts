export const APP_NAME = "ApplyPilot AI";
export const APP_VERSION = "0.1.0";

/** Backend API base URL. Set NEXT_PUBLIC_API_BASE_URL to change it. */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

export const API_REQUEST_TIMEOUT_MS = 8000;
export const API_UPLOAD_TIMEOUT_MS = 60000;
export const HEALTH_POLL_INTERVAL_MS = 15000;

/** Mirrors the backend default maximum resume upload size (10 MB). */
export const RESUME_MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const RESUME_ACCEPTED_EXTENSIONS = [".pdf", ".docx"];
