// Seven-pose capture API service (P2-UI tasks, Phase 3), typed against
// PHASE2_API_SPEC.md §4 (capture-set lifecycle), §6 (pose upload/detail),
// §10 (remove pose). Mirrors uploadService.ts's structure — one service per
// resource, plain typed wrappers over `apiClient`, no business logic here.
import { apiClient } from "./apiClient";
import type { PoseType } from "@/config/poses";

export type PoseCaptureSource = "camera" | "upload";

export type PoseSlotStatus =
  | "PENDING"
  | "UPLOADED_CAPTURED"
  | "VALIDATING"
  | "VALID"
  | "REJECTED";

export type CaptureSetStatus = "in_progress" | "frozen";

/** `POST /api/v1/capture-sets` (§4.2) response — summary shape, no per-pose detail. */
export interface CaptureSetSummary {
  id: string;
  status: CaptureSetStatus;
  poses_completed: number;
  poses_total: number;
  created_at: string;
}

export interface PoseSlotProgress {
  status: PoseSlotStatus;
  capture_source: PoseCaptureSource | null;
  rejection_reason: string | null;
  validated_at: string | null;
}

/** `GET /api/v1/capture-sets/{id}` (§4.4) — state + derived progress, all seven keys always present. */
export interface CaptureSetProgress {
  id: string;
  status: CaptureSetStatus;
  poses_completed: number;
  poses_total: number;
  can_start_analysis: boolean;
  poses: Record<PoseType, PoseSlotProgress>;
}

export interface PoseSubmitResult {
  capture_set_id: string;
  pose_type: PoseType;
  status: PoseSlotStatus;
  capture_source: PoseCaptureSource;
}

export interface PoseRemoveResult {
  capture_set_id: string;
  pose_type: PoseType;
  status: PoseSlotStatus;
}

/** Sibling pass/fail checks (§7) — no numeric thresholds ever appear here. */
export interface PoseValidationBreakdown {
  pose_correctness: { passed: boolean; detected_pose?: string | null };
  face_detected: boolean;
  single_usable_face: boolean;
  sharpness: { passed: boolean };
  lighting: { passed: boolean };
  obstruction: { passed: boolean };
  framing: { passed: boolean };
  pose_specific_regions_visible: { passed: boolean };
  overall_usable: boolean;
}

/** `GET .../poses/{poseType}` (§6.4) — full single-slot detail. */
export interface PoseDetail {
  pose_type: PoseType;
  status: PoseSlotStatus;
  capture_source: PoseCaptureSource | null;
  rejection_reason: string | null;
  validation: PoseValidationBreakdown | null;
  user_guidance: string[];
  validated_at: string | null;
}

export const captureService = {
  /** `POST /api/v1/capture-sets` — get-or-create; safe to call unconditionally (§4.2). */
  createOrResumeCaptureSet(): Promise<CaptureSetSummary> {
    return apiClient.post<CaptureSetSummary>("/api/v1/capture-sets", {});
  },

  /** `GET /api/v1/capture-sets/active` — resume lookup; `null` when none exists (§4.3). */
  getActiveCaptureSet(): Promise<CaptureSetProgress | null> {
    return apiClient.get<CaptureSetProgress | null>("/api/v1/capture-sets/active");
  },

  /** `GET /api/v1/capture-sets/{id}` — state + derived N/7 progress (§4.4). */
  getCaptureSet(captureSetId: string): Promise<CaptureSetProgress> {
    return apiClient.get<CaptureSetProgress>(`/api/v1/capture-sets/${captureSetId}`);
  },

  /** `PUT .../poses/{poseType}` — upsert: initial upload, replace, recapture, re-upload (§6.2). */
  submitPose(
    captureSetId: string,
    poseType: PoseType,
    file: File,
    captureSource: PoseCaptureSource,
  ): Promise<PoseSubmitResult> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("capture_source", captureSource);
    return apiClient.put<PoseSubmitResult>(
      `/api/v1/capture-sets/${captureSetId}/poses/${poseType}`,
      formData,
    );
  },

  /** `GET .../poses/{poseType}` — full validation breakdown + user guidance (§6.4). */
  getPoseDetail(captureSetId: string, poseType: PoseType): Promise<PoseDetail> {
    return apiClient.get<PoseDetail>(`/api/v1/capture-sets/${captureSetId}/poses/${poseType}`);
  },

  /** `DELETE .../poses/{poseType}` — returns the slot to PENDING (§10.1). */
  removePose(captureSetId: string, poseType: PoseType): Promise<PoseRemoveResult> {
    return apiClient.delete<PoseRemoveResult>(
      `/api/v1/capture-sets/${captureSetId}/poses/${poseType}`,
    );
  },
};
