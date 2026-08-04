// Upload API service (TASK-7.8), typed against API_SPEC.md §8.4-8.5 plus
// additive `guideline_checks` so the checklist UI can show per-item results.
import { apiClient } from "./apiClient";

export type ValidationStatus = "pending" | "valid" | "rejected";

export interface GuidelineCheck {
  id: string;
  passed: boolean;
  message?: string | null;
}

export interface UploadedImageCreated {
  id: string;
  validation_status: ValidationStatus;
  mime_type: string;
  file_size_bytes: number;
  created_at: string;
  rejection_reason?: string | null;
  guideline_checks?: GuidelineCheck[];
}

export interface UploadedImageStatus {
  id: string;
  validation_status: ValidationStatus;
  rejection_reason?: string | null;
  guideline_checks?: GuidelineCheck[];
}

export const uploadService = {
  /** `POST /api/v1/images/upload` (§8.4) — a single multipart `file` field. */
  uploadImage(file: File): Promise<UploadedImageCreated> {
    const formData = new FormData();
    formData.append("file", file);
    return apiClient.post<UploadedImageCreated>("/api/v1/images/upload", formData);
  },

  /** `GET /api/v1/images/{id}` (§8.5) — ownership-scoped validation status check. */
  getImageStatus(id: string): Promise<UploadedImageStatus> {
    return apiClient.get<UploadedImageStatus>(`/api/v1/images/${id}`);
  },
};
