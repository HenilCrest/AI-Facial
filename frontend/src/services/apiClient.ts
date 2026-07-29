// Shared typed API client (API_SPEC.md §5/§6) — every module service builds on this
// rather than calling `fetch` directly (TASKS.md TASK-4.2).
import type { ApiEnvelope, ApiErrorDetail } from "@/types/api";

/** Thrown for both envelope-shaped API errors and outright network failures. */
export class ApiError extends Error {
  readonly status: number;
  readonly errors: ApiErrorDetail[];

  constructor(message: string, status: number, errors: ApiErrorDetail[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
}

const BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

interface RequestOptions {
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

// TASK-5.1 resolved Open Item #1 as a fully anonymous, cookie-based session.
// `credentials: "include"` sends the backend-issued httpOnly session cookie on
// every request; `setAuthToken` exists for the `Authorization: Bearer` path
// API_SPEC.md §4 documents as an equivalent, without touching every call site.
let authToken: string | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}

function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...extra };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  return headers;
}

async function unwrap<T>(response: Response): Promise<T> {
  let envelope: ApiEnvelope<T>;
  try {
    envelope = await response.json();
  } catch {
    throw new ApiError("The server returned an unreadable response.", response.status);
  }

  if (!envelope.success) {
    throw new ApiError(envelope.message, response.status, envelope.errors);
  }
  return envelope.data;
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  options?: RequestOptions,
): Promise<T> {
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      credentials: "include",
      headers: buildHeaders({
        ...(!isFormData && body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...options?.headers,
      }),
      body: isFormData ? (body as FormData) : body !== undefined ? JSON.stringify(body) : undefined,
      signal: options?.signal,
    });
  } catch {
    throw new ApiError("Unable to reach the server. Check your connection and try again.", 0);
  }

  return unwrap<T>(response);
}

async function rawRequest(method: string, path: string, options?: RequestOptions): Promise<Response> {
  try {
    return await fetch(`${BASE_URL}${path}`, {
      method,
      credentials: "include",
      headers: buildHeaders(options?.headers),
      signal: options?.signal,
    });
  } catch {
    throw new ApiError("Unable to reach the server. Check your connection and try again.", 0);
  }
}

export const apiClient = {
  get: <T>(path: string, options?: RequestOptions) => request<T>("GET", path, undefined, options),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>("POST", path, body, options),
  put: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>("PUT", path, body, options),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>("PATCH", path, body, options),
  delete: <T>(path: string, options?: RequestOptions) =>
    request<T>("DELETE", path, undefined, options),
  /** Returns the raw `Response` without JSON-envelope unwrapping — for
   * endpoints that can return a non-JSON body (e.g. a binary file). */
  getRaw: (path: string, options?: RequestOptions) => rawRequest("GET", path, options),
};
