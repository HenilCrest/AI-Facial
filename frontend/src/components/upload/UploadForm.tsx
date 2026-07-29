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
import { Card } from "@/components/ui/Card";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useToast } from "@/components/ui/ToastProvider";
import { usePolling } from "@/hooks/usePolling";
import { ApiError } from "@/services/apiClient";
import { uploadService } from "@/services/uploadService";
import type { UploadedImageStatus } from "@/services/uploadService";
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
  }

  async function handleSubmit(): Promise<void> {
    if (!pendingFile) return;
    setUploadError(null);
    setImageId(null);
    setIsUploading(true);
    try {
      const created = await uploadService.uploadImage(pendingFile);
      setImageId(created.id);
      showSuccess("Photo uploaded — checking it now.");
    } catch (cause) {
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
    if (mode === "camera") {
      void startCamera();
    }
  }

  function handlePickAnother(): void {
    setImageId(null);
    setUploadError(null);
    handleRetake();
  }

  function handleContinue(): void {
    if (!imageId) return;
    const params = new URLSearchParams({ imageId });
    if (responseId) params.set("responseId", responseId);
    router.push(`/analysis?${params.toString()}`);
  }

  const validationStatus = polling.data?.validation_status ?? (imageId ? "pending" : undefined);
  const isAwaitingConfirmation = pendingFile !== null && imageId === null && !isUploading;
  const showCaptureSurface = pendingFile === null && imageId === null && !isUploading;

  return (
    <Card className="upload-form">
      <div className="upload-form__media">
        {showCaptureSurface && (
          <div className="upload-form__mode-toggle" aria-label="Photo source">
            <button
              type="button"
              aria-pressed={mode === "upload"}
              onClick={() => handleModeChange("upload")}
            >
              Upload a photo
            </button>
            <button
              type="button"
              aria-pressed={mode === "camera"}
              onClick={() => handleModeChange("camera")}
            >
              Take a photo
            </button>
          </div>
        )}

        {showCaptureSurface && mode === "upload" && (
          <div
            className="upload-form__dropzone"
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
            <p>Drag and drop your photo here, or click to select a file.</p>
          </div>
        )}

        {showCaptureSurface && mode === "camera" && (
          <>
            <div className="upload-form__camera">
              <video ref={videoRef} autoPlay playsInline muted />
            </div>
            {cameraError && <ErrorMessage message={cameraError} onRetry={startCamera} />}
            {isCameraActive && (
              <div className="upload-form__camera-actions">
                <Button onClick={handleCapture}>Capture</Button>
              </div>
            )}
          </>
        )}

        <canvas ref={canvasRef} hidden />

        {previewUrl && (
          // eslint-disable-next-line @next/next/no-img-element -- object URL, not a static/remote asset
          <img src={previewUrl} alt="Your selected photo" className="upload-form__preview-image" />
        )}

        {isAwaitingConfirmation && (
          <div className="upload-form__preview-actions">
            <Button variant="secondary" onClick={handleRetake}>
              Retake
            </Button>
            <Button onClick={() => void handleSubmit()}>Submit</Button>
          </div>
        )}

        {isUploading && <LoadingSpinner message="Uploading..." />}
      </div>

      <div className="upload-form__panel">
        {uploadError && <ErrorMessage message={uploadError} onRetry={handleRetake} />}

        {polling.error && (
          <ErrorMessage message={polling.error.message} onRetry={handlePickAnother} />
        )}

        {showCaptureSurface && !uploadError && <ValidationChecklist status="guidance" />}

        {isAwaitingConfirmation && !uploadError && <ValidationChecklist status="guidance" />}

        {imageId && !uploadError && !polling.error && (
          <ValidationChecklist
            status={
              validationStatus === "valid" || validationStatus === "rejected"
                ? validationStatus
                : "checking"
            }
            rejectionReason={polling.data?.rejection_reason}
          />
        )}

        {validationStatus === "rejected" && (
          <Button variant="secondary" onClick={handlePickAnother}>
            Try another photo
          </Button>
        )}

        {validationStatus === "valid" && <Button onClick={handleContinue}>Continue</Button>}
      </div>
    </Card>
  );
}
