// Report API service (TASK-10.9/TASK-10.10), typed against API_SPEC.md §8.12-8.13.
import type { ApiEnvelope } from "@/types/api";
import { ApiError, apiClient } from "./apiClient";

// The 11 confirmed feature areas (`API_SPEC.md` §8.12's example response),
// in the same key order that response's `analysis_content` object uses.
export const FEATURE_AREAS: { key: string; name: string }[] = [
  { key: "hair", name: "Hair" },
  { key: "brows", name: "Brows" },
  { key: "eyes", name: "Eyes" },
  { key: "nose", name: "Nose" },
  { key: "cheeks", name: "Cheeks" },
  { key: "jaw", name: "Jaw" },
  { key: "lips", name: "Lips" },
  { key: "chin", name: "Chin" },
  { key: "skin", name: "Skin" },
  { key: "neck", name: "Neck" },
  { key: "ears", name: "Ears" },
];

// `summary` is the one field the AI stage guarantees today; the rest are
// read defensively wherever the pipeline happens to provide them, matching
// the backend PDF generator's same defensive-optional-field approach
// (`report/pdf_generator.py`'s module docstring).
export interface FeatureContent {
  summary?: string;
  score?: number | string;
  measurement?: string;
  observations?: string;
  strengths?: string | string[];
  weaknesses?: string | string[];
  recommendations?: string | string[];
  confidence?: string;
}

export interface ReportDetailResponse {
  id: string;
  is_unlocked: boolean;
  unlocked_at?: string | null;
  schema_version?: string;
  analysis_content: Record<string, FeatureContent> | null;
}

// One entry in `GET /api/v1/reports`'s `reports` array (§8.11) — matches
// the backend's `ReportListItemSchema` field-for-field (TASK-11.1: no new
// backend surface needed, this list endpoint already carries everything
// the dashboard displays).
export interface ReportListItem {
  id: string;
  status: string;
  is_unlocked: boolean;
  created_at: string;
}

export interface ReportListResponse {
  reports: ReportListItem[];
  page: number;
  page_size: number;
  total: number;
  /** Additive dashboard summary fields (optional for older responses). */
  unlocked_count?: number;
  locked_count?: number;
}

export type DownloadResult = { status: "ready"; blob: Blob } | { status: "pending" };

export const reportService = {
  /** `GET /api/v1/reports` (§8.11) — the authenticated user's reports, for the dashboard. */
  listReports(page: number, pageSize: number): Promise<ReportListResponse> {
    return apiClient.get<ReportListResponse>(
      `/api/v1/reports?page=${page}&page_size=${pageSize}`,
    );
  },

  /** `GET /api/v1/reports/{id}` (§8.12) — full content once unlocked, locked-state otherwise. */
  getReport(id: string): Promise<ReportDetailResponse> {
    return apiClient.get<ReportDetailResponse>(`/api/v1/reports/${id}`);
  },

  /**
   * `GET /api/v1/reports/{id}/photo` (§8.14) — the caller's own uploaded
   * photo, for display at the top of the on-screen report. Read as a raw
   * blob (not through `apiClient`'s JSON-envelope unwrap), same as
   * `downloadReport` below — the success response is the image binary
   * itself, not an envelope.
   */
  async getReportPhoto(id: string): Promise<Blob> {
    const response = await apiClient.getRaw(`/api/v1/reports/${id}/photo`);
    if (response.ok) {
      return response.blob();
    }
    let envelope: ApiEnvelope<unknown>;
    try {
      envelope = await response.json();
    } catch {
      throw new ApiError("The server returned an unreadable response.", response.status);
    }
    if (!envelope.success) {
      throw new ApiError(envelope.message, response.status, envelope.errors);
    }
    throw new ApiError(envelope.message, response.status);
  },

  /**
   * `GET /api/v1/reports/{id}/photo/{feature_key}` (§8.15) — a close-up
   * crop of one feature area (e.g. `eyes`) from the caller's own uploaded
   * photo, for that area's on-screen report section. Same raw-blob
   * handling as `getReportPhoto` above.
   */
  async getFeaturePhoto(id: string, featureKey: string): Promise<Blob> {
    const response = await apiClient.getRaw(`/api/v1/reports/${id}/photo/${featureKey}`);
    if (response.ok) {
      return response.blob();
    }
    let envelope: ApiEnvelope<unknown>;
    try {
      envelope = await response.json();
    } catch {
      throw new ApiError("The server returned an unreadable response.", response.status);
    }
    if (!envelope.success) {
      throw new ApiError(envelope.message, response.status, envelope.errors);
    }
    throw new ApiError(envelope.message, response.status);
  },

  /**
   * `GET /api/v1/reports/{id}/download` (§8.13) — the branded PDF.
   *
   * The backend returns either a `200` PDF binary or a `202` JSON envelope
   * (generation in progress) from the same URL, so this reads the raw
   * `Response` directly rather than going through `apiClient`'s
   * JSON-only envelope unwrapping.
   */
  async downloadReport(id: string): Promise<DownloadResult> {
    const response = await apiClient.getRaw(`/api/v1/reports/${id}/download`);
    const contentType = response.headers.get("content-type") ?? "";

    if (contentType.includes("application/pdf")) {
      return { status: "ready", blob: await response.blob() };
    }

    let envelope: ApiEnvelope<{ status?: string }>;
    try {
      envelope = await response.json();
    } catch {
      throw new ApiError("The server returned an unreadable response.", response.status);
    }
    if (!envelope.success) {
      throw new ApiError(envelope.message, response.status, envelope.errors);
    }
    return { status: "pending" };
  },
};
