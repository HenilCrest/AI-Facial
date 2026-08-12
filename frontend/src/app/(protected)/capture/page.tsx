// Seven-pose capture route (P2-UI tasks, Phase 3). Auth-gated via
// `(protected)/layout.tsx`. On load, gets-or-resumes the caller's active
// capture set (`POST /api/v1/capture-sets` is safe to call unconditionally
// per PHASE2_API_SPEC.md §4.2 — it returns the existing `in_progress` set
// instead of creating a second one).
//
// `pose_capture_sets` carries no `questionnaire_response_id` (PHASE2_DATABASE.md
// §2.2) — that pairing only happens at Start Analysis time (§12.2), so this
// page carries the id forward the same way UploadForm.tsx does (`?responseId=`)
// and additionally persists it in localStorage keyed by capture-set id, so a
// user who leaves and resumes later (P2-UI-009) doesn't lose it. This is a
// client-side convenience only — no backend contract depends on it — and
// degrades to the "start again from your dashboard" message in
// CapturePoseGrid if it's unavailable (e.g. a different browser/device).
"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CapturePoseGrid } from "@/components/capture/CapturePoseGrid";
import { BackButton } from "@/components/ui/BackButton";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { ApiError } from "@/services/apiClient";
import { captureService } from "@/services/captureService";

function storageKey(captureSetId: string): string {
  return `phase2-capture-response-id:${captureSetId}`;
}

export default function CapturePage() {
  const searchParams = useSearchParams();
  const responseIdParam = searchParams.get("responseId");

  const [captureSetId, setCaptureSetId] = useState<string | null>(null);
  const [questionnaireResponseId, setQuestionnaireResponseId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    let ignore = false;

    async function load(): Promise<void> {
      setError(null);
      try {
        const summary = await captureService.createOrResumeCaptureSet();
        if (ignore) return;
        setCaptureSetId(summary.id);

        const resolvedResponseId =
          responseIdParam ?? window.localStorage.getItem(storageKey(summary.id));
        if (responseIdParam) {
          window.localStorage.setItem(storageKey(summary.id), responseIdParam);
        }
        setQuestionnaireResponseId(resolvedResponseId);
      } catch (cause) {
        if (!ignore) {
          setError(
            cause instanceof ApiError ? cause.message : "Unable to start your photo capture.",
          );
        }
      }
    }

    void load();
    return () => {
      ignore = true;
    };
  }, [responseIdParam, retryToken]);

  return (
    <section className="px-sm md:px-md py-lg md:py-xl lg:py-2xl">
      <div className="max-w-[1080px] mx-auto flex flex-col gap-xl">
        <BackButton href="/questionnaire">Back to questionnaire</BackButton>

        {error && <ErrorMessage message={error} onRetry={() => setRetryToken((t) => t + 1)} />}

        {!error && !captureSetId && <LoadingSpinner stacked message="Setting up your capture..." />}

        {!error && captureSetId && (
          <CapturePoseGrid
            captureSetId={captureSetId}
            questionnaireResponseId={questionnaireResponseId}
          />
        )}
      </div>
    </section>
  );
}
