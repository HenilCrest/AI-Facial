// Active-slot editor (P2-UI-003 camera, P2-UI-004 upload, P2-UI-005
// guidance, P2-UI-006 rejection feedback, P2-UI-007 replace/remove): the
// panel for whichever pose slot the user currently has selected in
// `CapturePoseGrid`. Camera capture and file upload both submit through the
// identical `PUT .../poses/{poseType}` contract (PHASE2_API_SPEC.md §5),
// so both paths funnel into one `submit` call — the same shape UploadForm
// uses for the legacy single-photo flow, kept as a separate implementation
// here rather than a shared hook so Phase 1's UploadForm.tsx stays
// untouched (CLAUDE.md — refactor only when a concrete task requires it).
"use client";

import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, DragEvent } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { StatusBanner } from "@/components/ui/StatusBanner";
import { POSE_GUIDANCE, type PoseType } from "@/config/poses";
import { ApiError } from "@/services/apiClient";
import { captureService } from "@/services/captureService";
import type { PoseCaptureSource, PoseSlotProgress } from "@/services/captureService";
import { formatPoseRejectionReason } from "./formatPoseRejectionReason";

const ACCEPTED_MIME_TYPES = "image/jpeg,image/png,image/webp";

type CaptureMode = "upload" | "camera";

export interface PoseCapturePanelProps {
  captureSetId: string;
  poseType: PoseType;
  slot: PoseSlotProgress;
  frozen: boolean;
  /** Called right after a successful PUT/DELETE so the parent can refetch progress. */
  onChanged: () => void;
}

export function PoseCapturePanel({
  captureSetId,
  poseType,
  slot,
  frozen,
  onChanged,
}: PoseCapturePanelProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const previewUrlRef = useRef<string | null>(null);

  const [editing, setEditing] = useState(slot.status === "PENDING");
  const [mode, setMode] = useState<CaptureMode>("upload");
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const [userGuidance, setUserGuidance] = useState<string[] | null>(null);

  function stopCamera(): void {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setIsCameraActive(false);
  }

  function revokePreview(): void {
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current);
    previewUrlRef.current = null;
  }

  function resetEditor(): void {
    stopCamera();
    revokePreview();
    setPreviewUrl(null);
    setPendingFile(null);
    setMode("upload");
    setCameraError(null);
    setSubmitError(null);
  }

  useEffect(() => () => {
    stopCamera();
    revokePreview();
  }, []);

  // Fetch the full rejection guidance once a slot settles as REJECTED
  // (PHASE2_API_SPEC.md §6.4) — not polled continuously, just on transition.
  useEffect(() => {
    if (slot.status !== "REJECTED" || editing) {
      return;
    }
    let ignore = false;
    captureService
      .getPoseDetail(captureSetId, poseType)
      .then((detail) => {
        if (!ignore) setUserGuidance(detail.user_guidance);
      })
      .catch(() => {
        if (!ignore) setUserGuidance(null);
      });
    return () => {
      ignore = true;
    };
  }, [captureSetId, poseType, slot.status, editing]);

  async function startCamera(): Promise<void> {
    setCameraError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setIsCameraActive(true);
    } catch {
      setCameraError(
        "Couldn't access your camera. Check your browser's camera permission, or upload a photo instead.",
      );
    }
  }

  function handleModeChange(next: CaptureMode): void {
    if (next === mode) return;
    setMode(next);
    setSubmitError(null);
    if (next === "camera") {
      void startCamera();
    } else {
      stopCamera();
      setCameraError(null);
    }
  }

  function selectPendingFile(file: File): void {
    stopCamera();
    revokePreview();
    const url = URL.createObjectURL(file);
    previewUrlRef.current = url;
    setPreviewUrl(url);
    setPendingFile(file);
    setSubmitError(null);
  }

  function handleInputChange(event: ChangeEvent<HTMLInputElement>): void {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) selectPendingFile(file);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>): void {
    event.preventDefault();
    const file = event.dataTransfer.files?.[0];
    if (file) selectPendingFile(file);
  }

  function handleCapture(): void {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !video.videoWidth) return;

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) return;
    // Capture at true camera orientation (no horizontal flip). The live
    // `<video>` preview is also unmirrored so the preview, submitted file,
    // and pose-validation result all show the same left/right — mirroring
    // only the preview caused the "swapped after capture" mismatch.
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        selectPendingFile(new File([blob], `${poseType.toLowerCase()}.jpg`, { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.92,
    );
  }

  async function handleSubmit(source: PoseCaptureSource): Promise<void> {
    if (!pendingFile) return;
    setIsSubmitting(true);
    setSubmitError(null);
    try {
      await captureService.submitPose(captureSetId, poseType, pendingFile, source);
      resetEditor();
      setEditing(false);
      onChanged();
    } catch (cause) {
      setSubmitError(
        cause instanceof ApiError ? cause.message : "Unable to submit this photo. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  function handleRetake(): void {
    revokePreview();
    setPreviewUrl(null);
    setPendingFile(null);
    setSubmitError(null);
    if (mode === "camera") {
      void startCamera();
    }
  }

  async function handleRemove(): Promise<void> {
    setRemoveError(null);
    try {
      await captureService.removePose(captureSetId, poseType);
      resetEditor();
      setEditing(true);
      onChanged();
    } catch (cause) {
      setRemoveError(
        cause instanceof ApiError ? cause.message : "Unable to remove this photo. Please try again.",
      );
    }
  }

  const guidance = POSE_GUIDANCE[poseType];
  const isBusy = slot.status === "UPLOADED_CAPTURED" || slot.status === "VALIDATING";

  return (
    <div className="flex flex-col gap-lg h-full min-h-0">
      <div>
        <h3 className="m-0 mb-xs text-md font-[650] text-ink">{guidance.label}</h3>
        <p className="m-0 text-sm text-slate leading-[1.5]">{guidance.instructions}</p>
      </div>

      {frozen && (
        <StatusBanner tone="info" title="Capture locked">
          This capture set is locked for the analysis in progress — start a new analysis to submit
          different photos.
        </StatusBanner>
      )}

      {!frozen && isBusy && <LoadingSpinner message="Checking your photo..." />}

      {!frozen && slot.status === "VALID" && !editing && (
        <div className="flex flex-col gap-md flex-1 min-h-0">
          <StatusBanner tone="success" title="This pose looks good">
            Validation passed — you can keep this photo, replace it, or remove it and capture again.
          </StatusBanner>
          <div className="flex flex-wrap gap-sm max-[480px]:flex-col">
            <Button
              variant="secondary"
              size="sm"
              className="bg-canvas border-mist shadow-sm max-[480px]:w-full"
              onClick={() => setEditing(true)}
            >
              Replace photo
            </Button>
            <Button
              variant="danger"
              size="sm"
              className="max-[480px]:w-full"
              onClick={() => void handleRemove()}
            >
              Remove
            </Button>
          </div>
          {removeError && <ErrorMessage message={removeError} onRetry={() => void handleRemove()} />}
        </div>
      )}

      {!frozen && slot.status === "REJECTED" && !editing && (
        <div className="flex flex-col gap-md flex-1 min-h-0">
          <div
            className="flex flex-col items-start gap-sm w-full p-md border border-danger rounded-md bg-[color-mix(in_srgb,var(--color-danger)_6%,var(--color-canvas))] text-danger"
            role="alert"
          >
            <p className="m-0 font-semibold">
              {formatPoseRejectionReason(slot.rejection_reason)}
            </p>
            {userGuidance && userGuidance.length > 0 && (
              <ul className="m-0 pl-lg text-sm leading-[1.5] text-danger">
                {userGuidance.map((line, index) => (
                  <li key={index}>{line}</li>
                ))}
              </ul>
            )}
          </div>
          <div className="flex gap-md max-[480px]:flex-col">
            <Button size="sm" onClick={() => setEditing(true)}>
              Try again
            </Button>
            <Button variant="secondary" size="sm" onClick={() => void handleRemove()}>
              Remove
            </Button>
          </div>
          {removeError && <ErrorMessage message={removeError} onRetry={() => void handleRemove()} />}
        </div>
      )}

      {!frozen && !isBusy && editing && (
        <div className="flex flex-col gap-md flex-1 min-h-0">
          <div
            className="inline-flex self-start gap-xs p-xs rounded-full bg-[color-mix(in_srgb,var(--color-mist)_70%,white)] border border-[color-mix(in_srgb,var(--color-mist)_90%,var(--color-slate))] max-[480px]:w-full"
            aria-label="Photo source"
          >
            <button
              type="button"
              className="border-0 bg-transparent px-md py-xs rounded-full text-sm font-medium text-slate cursor-pointer transition aria-pressed:bg-canvas aria-pressed:text-ink aria-pressed:shadow-sm max-[480px]:flex-1"
              aria-pressed={mode === "upload"}
              onClick={() => handleModeChange("upload")}
            >
              Upload a photo
            </button>
            <button
              type="button"
              className="border-0 bg-transparent px-md py-xs rounded-full text-sm font-medium text-slate cursor-pointer transition aria-pressed:bg-canvas aria-pressed:text-ink aria-pressed:shadow-sm max-[480px]:flex-1"
              aria-pressed={mode === "camera"}
              onClick={() => handleModeChange("camera")}
            >
              Take a photo
            </button>
          </div>

          {!previewUrl && mode === "upload" && (
            <div
              className="relative flex flex-1 flex-col items-center justify-center text-center gap-sm min-h-[180px] max-h-[280px] py-lg px-md border border-dashed border-[color-mix(in_srgb,var(--color-slate)_45%,var(--color-mist))] rounded-md text-slate cursor-pointer bg-[color-mix(in_srgb,var(--color-canvas)_88%,var(--color-mist))]"
              onDragOver={(event) => event.preventDefault()}
              onDrop={handleDrop}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") inputRef.current?.click();
              }}
            >
              <input
                ref={inputRef}
                type="file"
                accept={ACCEPTED_MIME_TYPES}
                onChange={handleInputChange}
                aria-label={`Select a photo for ${guidance.label}`}
                hidden
              />
              <p className="m-0 text-sm font-semibold text-ink">Drop a photo here</p>
              <p className="m-0 text-xs text-slate">Or click to browse</p>
            </div>
          )}

          {!previewUrl && mode === "camera" && (
            <>
              <div className="relative flex-1 min-h-[180px] max-h-[280px] rounded-md overflow-hidden bg-void">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="absolute inset-0 block w-full h-full object-cover"
                />
              </div>
              {cameraError && <ErrorMessage message={cameraError} onRetry={startCamera} />}
              {isCameraActive && (
                <div className="flex justify-center">
                  <Button size="sm" onClick={handleCapture}>
                    Capture
                  </Button>
                </div>
              )}
            </>
          )}

          <canvas ref={canvasRef} hidden />

          {previewUrl && (
            <div className="flex flex-col gap-sm flex-1 min-h-0">
              <div className="relative flex-1 min-h-[180px] max-h-[280px] rounded-md overflow-hidden bg-mist border border-[color-mix(in_srgb,var(--color-mist)_70%,var(--color-slate))]">
                {/* eslint-disable-next-line @next/next/no-img-element -- object URL, not a static/remote asset */}
                <img
                  src={previewUrl}
                  alt={`Preview for ${guidance.label}`}
                  className="absolute inset-0 block w-full h-full object-contain"
                />
              </div>
              <div className="flex gap-md max-[480px]:flex-col">
                <Button variant="secondary" size="sm" onClick={handleRetake}>
                  Retake
                </Button>
                <Button
                  size="sm"
                  disabled={isSubmitting}
                  onClick={() => void handleSubmit(mode === "camera" ? "camera" : "upload")}
                >
                  {isSubmitting ? "Submitting..." : "Submit"}
                </Button>
              </div>
            </div>
          )}

          {submitError && <ErrorMessage message={submitError} />}

          {slot.status !== "PENDING" && (
            <Button variant="ghost" size="sm" onClick={() => setEditing(false)}>
              Cancel
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
