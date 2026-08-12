// "Download PDF" action (TASK-10.10): handles the `202`-in-progress state
// gracefully by polling `GET /api/v1/reports/{id}/download` (§8.13) until
// the PDF is ready, then triggers a browser download of the returned blob.
"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { useToast } from "@/components/ui/ToastProvider";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";

const RETRY_DELAY_MS = 2500;
const DOWNLOAD_FILENAME = "facial-analysis-report.pdf";

export interface DownloadButtonProps {
  facialAnalysisId: string;
}

function triggerBrowserDownload(blob: Blob): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = DOWNLOAD_FILENAME;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

type DownloadState = "idle" | "downloading" | "generating" | "error";

export function DownloadButton({ facialAnalysisId }: DownloadButtonProps) {
  const [state, setState] = useState<DownloadState>("idle");
  const [error, setError] = useState<string | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const { showSuccess, showError } = useToast();

  useEffect(() => {
    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
  }, []);

  async function attemptDownload(): Promise<void> {
    setError(null);
    try {
      const result = await reportService.downloadReport(facialAnalysisId);
      if (result.status === "ready") {
        setState("idle");
        triggerBrowserDownload(result.blob);
        showSuccess("Your PDF is ready — download started.");
        return;
      }
      // §8.13: 202 while generation is in progress — poll until ready.
      setState("generating");
      timeoutRef.current = setTimeout(() => {
        void attemptDownload();
      }, RETRY_DELAY_MS);
    } catch (cause) {
      const message =
        cause instanceof ApiError
          ? cause.message
          : "Unable to download your report. Please try again.";
      setState("error");
      setError(message);
      showError(message);
    }
  }

  function handleClick(): void {
    if (timeoutRef.current) clearTimeout(timeoutRef.current);
    // Set synchronously, before the request resolves, so the button is
    // disabled and shows feedback immediately on click — not just once a
    // 202-in-progress response comes back (the only state that previously
    // disabled the button). `attemptDownload`'s own recursive polling
    // calls never touch this state, so it only ever applies to the very
    // first request a click kicks off.
    setState("downloading");
    void attemptDownload();
  }

  const isBusy = state === "downloading" || state === "generating";
  const label =
    state === "downloading"
      ? "Downloading..."
      : state === "generating"
        ? "Generating your PDF..."
        : "Download PDF";

  return (
    <div className="flex flex-col max-lg:w-full">
      <Button className="max-lg:w-full" onClick={handleClick} disabled={isBusy} variant="primary">
        {label}
      </Button>
      {state === "error" && error && <ErrorMessage message={error} onRetry={handleClick} />}
    </div>
  );
}
