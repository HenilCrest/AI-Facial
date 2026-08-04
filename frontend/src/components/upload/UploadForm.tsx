// Photo upload form (TASK-7.8): pick a mode — drag/drop or select a file,
// or take a photo with a live camera capture — preview it and let the user
// confirm or retake before it's actually uploaded, then poll
// GET /api/v1/images/{id} (usePolling, TASK-4.4) until validation resolves
// to a terminal status, surfacing a clear rejection reason or advancing
// the user toward the Analysis step on success. Both capture paths funnel
// into the same `handleFile`, so the upload/validation/polling logic is
// never duplicated.
"use client";

import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, DragEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useToast } from "@/components/ui/ToastProvider";
import { usePolling } from "@/hooks/usePolling";
import { ApiError } from "@/services/apiClient";
import { uploadService } from "@/services/uploadService";
import type { GuidelineCheck, UploadedImageStatus } from "@/services/uploadService";
import { ValidationChecklist } from "./ValidationChecklist";

const POLL_INTERVAL_MS = 1500;
const ACCEPTED_MIME_TYPES = "image/jpeg,image/png,image/webp";

type CaptureMode = "upload" | "camera";

function isTerminal(status: UploadedImageStatus): boolean {
  return status.validation_status !== "pending";
}

export function UploadForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const responseId = searchParams.get("responseId");
  const inputRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const previewUrlRef = useRef<string | null>(null);

  const [mode, setMode] = useState<CaptureMode>("upload");
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [imageId, setImageId] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [guidelineChecks, setGuidelineChecks] = useState<GuidelineCheck[] | null>(null);
  const [rejectionReason, setRejectionReason] = useState<string | null>(null);
  const [createValidationStatus, setCreateValidationStatus] = useState<
    "pending" | "valid" | "rejected" | null
  >(null);
  const { showSuccess, showError } = useToast();

  const polling = usePolling<UploadedImageStatus>(
    () => uploadService.getImageStatus(imageId as string),
    { intervalMs: POLL_INTERVAL_MS, isTerminal, enabled: imageId !== null },
  );

  function stopCamera(): void {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setIsCameraActive(false);
  }

  function revokePreview(): void {
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current);
    previewUrlRef.current = null;
  }

  useEffect(
    () => () => {
      stopCamera();
      revokePreview();
    },
    [],
  );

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
    setUploadError(null);
    if (next === "camera") {
      void startCamera();
    } else {
      stopCamera();
      setCameraError(null);
    }
  }

  /** Stage a picked/captured file for preview — nothing is uploaded yet. */
  function selectPendingFile(file: File): void {
    stopCamera();
    revokePreview();
    const url = URL.createObjectURL(file);
    previewUrlRef.current = url;
    setPreviewUrl(url);
    setPendingFile(file);
    setUploadError(null);
    setImageId(null);
    setGuidelineChecks(null);
    setRejectionReason(null);
    setCreateValidationStatus(null);
  }

  async function handleSubmit(): Promise<void> {
    if (!pendingFile) return;
    setUploadError(null);
    setImageId(null);
    setGuidelineChecks(null);
    setRejectionReason(null);
    setCreateValidationStatus(null);
    setIsUploading(true);
    try {
      const created = await uploadService.uploadImage(pendingFile);
      setImageId(created.id);
      setGuidelineChecks(created.guideline_checks ?? null);
      setRejectionReason(created.rejection_reason ?? null);
      setCreateValidationStatus(created.validation_status);
      const checksFailed = (created.guideline_checks ?? []).some((check) => !check.passed);
      // Success toast only when the photo is truly accepted — never when a
      // checklist item failed (avoids green "passed" above a red rejection).
      if (created.validation_status === "valid" && !checksFailed) {
        showSuccess("Photo looks good — guidelines passed.");
      } else if (created.validation_status === "rejected" || checksFailed) {
        showError(created.rejection_reason ?? "This photo could not be used.");
      } else {
        showSuccess("Photo uploaded — checking it now.");
      }
    } catch (cause) {
      if (
        cause instanceof ApiError &&
        cause.status === 422 &&
        cause.errors.some((error) => error.code?.startsWith("guideline_"))
      ) {
        // Client-directed: failed guidelines never create a DB/R2 object —
        // the 422 carries the checklist outcomes instead of an image id.
        const checks: GuidelineCheck[] = cause.errors
          .filter((error) => typeof error.field === "string")
          .map((error) => ({
            id: error.field as string,
            passed: error.code === "guideline_passed",
            message: error.message || null,
          }));
        setGuidelineChecks(checks);
        setRejectionReason(cause.message);
        setCreateValidationStatus("rejected");
        setImageId(null);
        showError(cause.message);
        return;
      }
      const message =
        cause instanceof ApiError
          ? cause.message
          : "An unexpected error occurred. Please try again.";
      setUploadError(message);
      showError(message);
    } finally {
      setIsUploading(false);
    }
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
    // Intentionally not mirrored, unlike the live preview below — the
    // stored/submitted photo should match true orientation (left/right as
    // the camera actually sees it), consistent with an uploaded file,
    // since a future asymmetry finding (e.g. "left brow higher") would
    // otherwise reference the wrong side.
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        selectPendingFile(new File([blob], "captured-photo.jpg", { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.92,
    );
  }

  function handleRetake(): void {
    revokePreview();
    setPreviewUrl(null);
    setPendingFile(null);
    setUploadError(null);
    setGuidelineChecks(null);
    setRejectionReason(null);
    setCreateValidationStatus(null);
    if (mode === "camera") {
      void startCamera();
    }
  }

  function handlePickAnother(): void {
    setImageId(null);
    setUploadError(null);
    setGuidelineChecks(null);
    setRejectionReason(null);
    setCreateValidationStatus(null);
    handleRetake();
  }

  function handleContinue(): void {
    if (!imageId) return;
    const params = new URLSearchParams({ imageId });
    if (responseId) params.set("responseId", responseId);
    router.push(`/analysis?${params.toString()}`);
  }

  // Prefer the create response's terminal status immediately so the checklist
  // doesn't flash "checking" / wrong toast state while polling catches up.
  const validationStatus =
    polling.data?.validation_status ??
    createValidationStatus ??
    (imageId ? "pending" : undefined);
  const isAwaitingConfirmation = pendingFile !== null && imageId === null && !isUploading;
  const showCaptureSurface = pendingFile === null && imageId === null && !isUploading;

  const checklistStatus = isUploading
    ? "checking"
    : createValidationStatus === "rejected"
      ? "rejected"
      : imageId && !uploadError && !polling.error
        ? validationStatus === "valid" || validationStatus === "rejected"
          ? validationStatus
          : "checking"
        : "guidance";

  const resolvedRejectionReason = rejectionReason ?? polling.data?.rejection_reason ?? null;
  const resolvedChecks = guidelineChecks ?? polling.data?.guideline_checks ?? null;

  return (
    <div className="flex flex-col gap-xl w-full p-lg lg:p-xl max-[480px]:p-sm rounded-lg border border-[color-mix(in_srgb,var(--color-mist)_80%,var(--color-slate))] shadow-sm bg-[linear-gradient(165deg,color-mix(in_srgb,var(--color-mist)_55%,white)_0%,var(--color-canvas)_42%),var(--color-canvas)] lg:grid lg:grid-cols-[minmax(0,1.05fr)_minmax(280px,0.95fr)] lg:items-start lg:gap-2xl">
      <div className="flex flex-col gap-md min-w-0">
        {showCaptureSurface && (
          <div
            className="inline-flex self-start gap-xs p-xs rounded-full bg-[color-mix(in_srgb,var(--color-mist)_70%,white)] border border-[color-mix(in_srgb,var(--color-mist)_90%,var(--color-slate))] max-[480px]:w-full"
            aria-label="Photo source"
          >
            <button
              type="button"
              className="border-0 bg-transparent px-md py-xs rounded-full text-sm font-medium text-slate cursor-pointer transition aria-pressed:bg-canvas aria-pressed:text-ink aria-pressed:shadow-sm max-[480px]:flex-1 max-[480px]:text-center"
              aria-pressed={mode === "upload"}
              onClick={() => handleModeChange("upload")}
            >
              Upload a photo
            </button>
            <button
              type="button"
              className="border-0 bg-transparent px-md py-xs rounded-full text-sm font-medium text-slate cursor-pointer transition aria-pressed:bg-canvas aria-pressed:text-ink aria-pressed:shadow-sm max-[480px]:flex-1 max-[480px]:text-center"
              aria-pressed={mode === "camera"}
              onClick={() => handleModeChange("camera")}
            >
              Take a photo
            </button>
          </div>
        )}

        {showCaptureSurface && mode === "upload" && (
          <div
            className="relative flex flex-col items-center justify-center text-center gap-lg min-h-[360px] max-[480px]:min-h-[260px] py-xl px-lg border border-dashed border-[color-mix(in_srgb,var(--color-slate)_45%,var(--color-mist))] rounded-md text-slate cursor-pointer overflow-hidden bg-[radial-gradient(ellipse_48%_58%_at_50%_38%,rgba(193,104,63,0.07),transparent_70%),linear-gradient(180deg,#f3f6f7_0%,var(--color-canvas)_100%)] transition hover:border-bloom hover:text-ink hover:shadow-[0_0_0_3px_color-mix(in_srgb,var(--color-bloom)_18%,transparent)] focus-visible:border-bloom focus-visible:text-ink focus-visible:outline-none focus-visible:shadow-[0_0_0_3px_color-mix(in_srgb,var(--color-bloom)_18%,transparent)]"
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
              aria-label="Select a photo to upload"
              hidden
            />
            <div
              className="relative shrink-0 grid place-items-center pointer-events-none"
              aria-hidden="true"
            >
              <span className="block w-[min(42vw,180px)] max-[480px]:w-[min(48vw,150px)] aspect-[3/4] border-[1.5px] border-[color-mix(in_srgb,var(--color-bloom)_70%,white)] rounded-[50%/42%] shadow-[inset_0_0_0_1px_rgba(255,255,255,0.35),0_0_0_1px_rgba(11,15,16,0.04)]" />
            </div>
            <div className="relative z-[1] flex flex-col gap-xs items-center max-w-[28rem]">
              <p className="m-0 text-md font-semibold text-ink">
                Drop your front-facing photo here
              </p>
              <p className="m-0 text-sm text-slate">
                Or click to browse · JPEG, PNG, or WebP · max 10&nbsp;MB
              </p>
            </div>
          </div>
        )}

        {showCaptureSurface && mode === "camera" && (
          <>
            <div className="relative min-h-[360px] max-[480px]:min-h-[260px] rounded-md overflow-hidden bg-void">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="block w-full h-full min-h-[360px] max-[480px]:min-h-[260px] object-cover scale-x-[-1]"
              />
              {isCameraActive && (
                <div
                  className="absolute inset-0 grid place-items-center pointer-events-none bg-[radial-gradient(ellipse_42%_52%_at_50%_46%,transparent_58%,rgba(11,15,16,0.42)_59%)]"
                  aria-hidden="true"
                >
                  <span className="block w-[min(46%,220px)] aspect-[3/4] border-[1.5px] border-[rgba(250,250,250,0.78)] rounded-[50%/42%] shadow-[0_0_0_1px_rgba(11,15,16,0.2)]" />
                  <span className="absolute bottom-[14%] left-1/2 -translate-x-1/2 font-mono text-[0.7rem] tracking-[0.12em] uppercase text-[rgba(250,250,250,0.82)]">
                    Align your face
                  </span>
                </div>
              )}
            </div>
            {cameraError && <ErrorMessage message={cameraError} onRetry={startCamera} />}
            {isCameraActive && (
              <div className="flex justify-center gap-md max-[480px]:[&>*]:w-full">
                <Button onClick={handleCapture}>Capture</Button>
              </div>
            )}
          </>
        )}

        <canvas ref={canvasRef} hidden />

        {previewUrl && (
          <div className="flex flex-col gap-sm">
            {/* eslint-disable-next-line @next/next/no-img-element -- object URL, not a static/remote asset */}
            <img
              src={previewUrl}
              alt="Your selected photo"
              className="block w-full min-h-[320px] max-h-[520px] max-[480px]:min-h-[260px] object-cover rounded-md bg-mist border border-[color-mix(in_srgb,var(--color-mist)_70%,var(--color-slate))]"
            />
            {isAwaitingConfirmation && (
              <p className="m-0 text-sm text-slate">
                Check the guidelines, then submit when you’re ready.
              </p>
            )}
          </div>
        )}

        {isAwaitingConfirmation && (
          <div className="flex gap-md max-lg:flex-wrap [&>*]:flex-1 max-lg:[&>*]:basis-[140px]">
            <Button variant="secondary" onClick={handleRetake}>
              Retake
            </Button>
            <Button onClick={() => void handleSubmit()}>Submit photo</Button>
          </div>
        )}

        {isUploading && <LoadingSpinner message="Uploading..." />}

        {validationStatus === "rejected" && (
          <Button variant="secondary" className="max-[480px]:w-full" onClick={handlePickAnother}>
            Try another photo
          </Button>
        )}

        {validationStatus === "valid" && (
          <Button className="max-[480px]:w-full" onClick={handleContinue}>
            Continue to analysis
          </Button>
        )}
      </div>

      <div className="flex flex-col gap-md min-w-0">
        {uploadError && <ErrorMessage message={uploadError} onRetry={handleRetake} />}

        {polling.error && (
          <ErrorMessage message={polling.error.message} onRetry={handlePickAnother} />
        )}

        {!uploadError && !polling.error && (
          <ValidationChecklist
            status={checklistStatus}
            rejectionReason={resolvedRejectionReason}
            checks={resolvedChecks}
          />
        )}
      </div>
    </div>
  );
}
