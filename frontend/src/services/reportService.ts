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
//
// The `PHASE2_REPORT_TEMPLATE.md` §28 slots (multi-angle observations,
// evidence references, tiered recommendations, derived-evidence/Before-After
// explanations) are additive and optional here for the same reason: no
// upstream document fixes their exact JSON key names (§18.1's example is
// explicitly illustrative), so — matching the established Phase 1 pattern —
// every Phase 2 field is read defensively and a feature section renders
// correctly whether or not the narrative layer ever populates it.
export interface FeatureContent {
  summary?: string;
  score?: number | string;
  measurement?: string;
  observations?: string;
  strengths?: string | string[];
  weaknesses?: string | string[];
  recommendations?: string | string[];
  confidence?: string;
  /** P2-RPTUI-008: narrative content noting what different angles revealed. */
  multi_angle_observations?: string;
  /** P2-RPTUI-010: three-tier recommendations (`PHASE2_REPORT_TEMPLATE.md` §19) — reuses
   * Phase 1's existing tiers, no fourth tier. Falls back to `recommendations` above when absent. */
  recommendation_tiers?: {
    priority?: string[];
    recommended?: string[];
    consider?: string[];
  };
  /** P2-RPTUI-010 (Before/After explanation slot only — actual generated images are Phase 10/BLK-07). */
  before_after_note?: string;
}

// `PHASE2_API_SPEC.md` §15.2 — enum values as actually implemented server-side
// (`backend/app/modules/analysis/feature_scores.py::SCORING_STATUSES`), not
// the illustrative example strings shown in the doc's JSON sample.
export type ScoringStatus = "scorable_with_score" | "not_scorable" | "insufficient_evidence";

export interface FeatureScoreEntry {
  scoring_status: ScoringStatus;
  score: number | null;
  confidence: string | null;
}

export interface ScoringSummary {
  overall_score: number | null;
  overall_confidence: string | null;
  overall_score_contributing_features: string[];
  scoring_version?: string;
  feature_scores: Record<string, FeatureScoreEntry>;
}

/** One signed-URL asset descriptor (`PHASE2_API_SPEC.md` §19.1) — never a raw storage key. */
export interface EvidenceAssetRef {
  asset_id: string;
  url: string;
  expires_at: string;
}

export interface DerivedAssetRef extends EvidenceAssetRef {
  feature: string;
  asset_type: "crop" | "annotation";
  source_pose: string;
}

export interface VisualEvidence {
  poses: Record<string, EvidenceAssetRef>;
  derived: DerivedAssetRef[];
}

// P2-RPTUI-012: the four fixed Closing Summary categories, unchanged names
// from Phase 1 (`backend/app/modules/report/phase2_closing_narrative.py::CLOSING_SUMMARY_CATEGORIES`).
export interface ClosingSummaryContent {
  key_takeaways?: string | string[];
  strengths?: string | string[];
  areas_for_improvement?: string | string[];
  next_steps?: string | string[];
}

export interface ReportDetailResponse {
  id: string;
  is_unlocked: boolean;
  unlocked_at?: string | null;
  schema_version?: string;
  analysis_content: Record<string, FeatureContent> | null;
  /** `PHASE2_API_SPEC.md` §18.1 — absent for a Phase 1 response or before Phase 11 wires it. */
  capture_model?: "legacy" | "phase2";
  /** Post-payment only (§15.2/§22.1); absent entirely pre-payment, never a null placeholder. */
  scoring?: ScoringSummary;
  /** Post-payment only (§19.1/§22.1), and only once Phase 11 exposes it — absent otherwise. */
  visual_evidence?: VisualEvidence;
  /** Lightweight availability signal only (§18.1) — full detail via a separate Before/After fetch (Phase 10). */
  before_after_available_features?: string[];
  /** P2-RPT-008's assembled closing synthesis, once the narrative layer produces it. */
  closing_summary?: ClosingSummaryContent;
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
  /** P2-DASH-001, `PHASE2_API_SPEC.md` §24.1 — optional so an older cached
   * response (or a test fixture predating this field) still type-checks. */
  capture_model?: "legacy" | "phase2";
  /** Nullable for a legacy row or a Phase 2 row still processing (§24.1). */
  overall_score?: number | null;
  /** Lightweight boolean summary, not the per-feature detail (§24.1). */
  before_after_available?: boolean;
  /** From questionnaire `q_name` when present; null/absent for older reports. */
  subject_name?: string | null;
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

// Phase 10 (P2-BA-008): `GET /api/v1/reports/{id}/before-after` (`PHASE2_API_SPEC.md`
// §20.2). Pre-payment entries carry only `available`/`is_locked`; post-payment
// entries carry the full generation lifecycle. This codebase only fetches
// this endpoint once a report is unlocked (mirroring `visual_evidence`'s
// same unlocked-only fetch posture), so `ReportView`/`FeatureSection` only
// ever see the unlocked shape below.
export interface BeforeAfterImageRef {
  asset_id: string;
  url: string;
  expires_at: string;
}

export interface BeforeAfterAfterImageRef extends BeforeAfterImageRef {
  label: string;
}

export interface BeforeAfterEntry {
  status: "pending" | "generating" | "generated" | "failed";
  before?: BeforeAfterImageRef;
  after?: BeforeAfterAfterImageRef;
  provider_model_version?: string | null;
  failure_message?: string;
}

export interface BeforeAfterResponse {
  before_after: Record<string, BeforeAfterEntry>;
}

export interface BeforeAfterRetryResult {
  feature: string;
  status: string;
}

export type DownloadResult = { status: "ready"; blob: Blob } | { status: "pending" };

export const reportService = {
  /** `GET /api/v1/reports` (§8.11) — the authenticated user's reports, for the dashboard. */
  listReports(page: number, pageSize: number): Promise<ReportListResponse> {
    return apiClient.get<ReportListResponse>(`/api/v1/reports?page=${page}&page_size=${pageSize}`);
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

  /** `GET /api/v1/reports/{id}/before-after` (P2-BA-008) — per-feature
   * Before/After status. Called only once a report is unlocked (see the
   * module docstring above). */
  getBeforeAfter(id: string): Promise<BeforeAfterResponse> {
    return apiClient.get<BeforeAfterResponse>(`/api/v1/reports/${id}/before-after`);
  },

  /** `POST /api/v1/reports/{id}/before-after/{feature}/retry` (P2-BA-010) —
   * re-attempt a `failed` generation. */
  retryBeforeAfter(id: string, feature: string): Promise<BeforeAfterRetryResult> {
    return apiClient.post<BeforeAfterRetryResult>(
      `/api/v1/reports/${id}/before-after/${feature}/retry`,
    );
  },
};
