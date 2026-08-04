// Shared API request/response TypeScript types (mirrors API_SPEC.md §6).

/** A single machine-readable error entry (API_SPEC.md §6). */
export interface ApiErrorDetail {
  field?: string;
  code?: string;
  /** Optional human detail (e.g. per-guideline failure text on photo reject). */
  message?: string;
}

/** The standard success envelope every endpoint returns on success. */
export interface ApiSuccessEnvelope<T> {
  success: true;
  message: string;
  data: T;
}

/** The standard error envelope every endpoint returns on failure. */
export interface ApiErrorEnvelope {
  success: false;
  message: string;
  errors: ApiErrorDetail[];
}

export type ApiEnvelope<T> = ApiSuccessEnvelope<T> | ApiErrorEnvelope;
