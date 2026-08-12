// Analysis API service (TASK-8.13), typed against API_SPEC.md §8.6-8.7.
import { apiClient } from "./apiClient";

export type AnalysisStatusValue = "pending" | "processing" | "completed" | "failed";

export interface AnalysisCreated {
  id: string;
  status: AnalysisStatusValue;
  created_at: string;
}

export interface AnalysisPreviewContent {
  overall_summary: string;
  /** `PHASE2_API_SPEC.md` §13.1 — Phase 2 only, pre-payment-visible; omitted for a legacy analysis. */
  overall_score?: number;
  overall_confidence?: string;
  scoring_version?: string;
}

// The three shapes `GET /api/v1/analysis/{id}` (§8.7) can return, keyed by
// `status` — never a single flat type, since `preview`/`failure_reason` are
// each only present for their one matching status.
export interface AnalysisStatusResponse {
  id: string;
  status: AnalysisStatusValue;
  is_unlocked?: boolean;
  preview?: AnalysisPreviewContent;
  failure_reason?: string;
}

export const analysisService = {
  /** `POST /api/v1/analysis` (§8.6) — starts the CV + AI pipeline, returns `202` immediately. */
  createAnalysis(
    questionnaireResponseId: string,
    uploadedImageId: string,
  ): Promise<AnalysisCreated> {
    return apiClient.post<AnalysisCreated>("/api/v1/analysis", {
      questionnaire_response_id: questionnaireResponseId,
      uploaded_image_id: uploadedImageId,
    });
  },

  /** `POST /api/v1/analysis` (PHASE2_API_SPEC.md §12.2) — Phase 2 seven-pose
   * variant: freezes the capture set and creates the analysis. A duplicate
   * call for an already-frozen capture set replays the existing analysis
   * (`200`, idempotent) instead of erroring — `apiClient.post` doesn't
   * distinguish `200`/`202` from the caller's side, so no special handling
   * is needed here for that case. */
  createAnalysisFromCaptureSet(
    questionnaireResponseId: string,
    poseCaptureSetId: string,
  ): Promise<AnalysisCreated> {
    return apiClient.post<AnalysisCreated>("/api/v1/analysis", {
      questionnaire_response_id: questionnaireResponseId,
      pose_capture_set_id: poseCaptureSetId,
    });
  },

  /** `GET /api/v1/analysis/{id}` (§8.7) — status poll; never full report content. */
  getStatus(id: string): Promise<AnalysisStatusResponse> {
    return apiClient.get<AnalysisStatusResponse>(`/api/v1/analysis/${id}`);
  },
};
