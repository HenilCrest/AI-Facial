// Analysis status/teaser route (TASK-8.13): polls GET /api/v1/analysis/{id}
// (usePolling, TASK-4.4) until a terminal state, then shows the preview +
// unlock CTA on completion, or a retry action on failure.
"use client";

import { useParams, useRouter } from "next/navigation";
import { AnalysisPreview } from "@/components/analysis/AnalysisPreview";
import { AnalysisStatus } from "@/components/analysis/AnalysisStatus";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { usePolling } from "@/hooks/usePolling";
import { analysisService } from "@/services/analysisService";
import type { AnalysisStatusResponse } from "@/services/analysisService";

const POLL_INTERVAL_MS = 2000;

function isTerminal(result: AnalysisStatusResponse): boolean {
  return result.status === "completed" || result.status === "failed";
}

export default function AnalysisPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const analysisId = params.id;

  const polling = usePolling<AnalysisStatusResponse>(
    () => analysisService.getStatus(analysisId),
    { intervalMs: POLL_INTERVAL_MS, isTerminal },
  );

  function handleRetry(): void {
    // Open Item #7 (regeneration policy) is unresolved (API_SPEC.md §16) —
    // rather than silently resubmitting the same questionnaire/image pair
    // (which this page doesn't even have — GET /api/v1/analysis/{id}
    // never returns the original input ids, only status/preview/failure_reason),
    // "retry" restarts the upload step, a safe interpretation that doesn't
    // presume an unconfirmed UX decision.
    router.push("/upload");
  }

  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Step 3 of 3</span>
        <h1 className="section__heading">Your facial analysis</h1>

        {polling.error && (
          <ErrorMessage message={polling.error.message} onRetry={handleRetry} />
        )}

        {!polling.error && !polling.data && <AnalysisStatus status="pending" onRetry={handleRetry} />}

        {!polling.error && polling.data && polling.data.status === "completed" && (
          <AnalysisPreview
            preview={polling.data.preview ?? { overall_summary: "" }}
            isUnlocked={polling.data.is_unlocked ?? false}
          />
        )}

        {!polling.error &&
          polling.data &&
          (polling.data.status === "pending" || polling.data.status === "processing") && (
            <AnalysisStatus status={polling.data.status} onRetry={handleRetry} />
          )}

        {!polling.error && polling.data && polling.data.status === "failed" && (
          <AnalysisStatus
            status="failed"
            failureReason={polling.data.failure_reason}
            onRetry={handleRetry}
          />
        )}
      </div>
    </section>
  );
}
