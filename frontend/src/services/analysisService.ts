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

  /** `GET /api/v1/analysis/{id}` (§8.7) — status poll; never full report content. */
  getStatus(id: string): Promise<AnalysisStatusResponse> {
    return apiClient.get<AnalysisStatusResponse>(`/api/v1/analysis/${id}`);
  },
};
