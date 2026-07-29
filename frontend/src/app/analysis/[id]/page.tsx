// Analysis status/teaser route (TASK-8.13): polls GET /api/v1/analysis/{id}
// (usePolling, TASK-4.4) until a terminal state, then shows the preview +
// unlock CTA on completion, or a retry action on failure.
//
// Also the page Stripe redirects the browser back to after checkout
// (TASK-9.8) — `success_url`/`cancel_url` (`payment/service.py`) point here
// with `?checkout=success|cancelled&payment_id=...`. `payment_id` travels as
// a query param rather than new browser-storage plumbing, matching the
// existing `?responseId=`/`?imageId=` convention this same three-step flow
// already uses (`analysis/page.tsx`) to carry ids across a redirect this
// backend doesn't otherwise expose a lookup for.
"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { AnalysisPreview } from "@/components/analysis/AnalysisPreview";
import { AnalysisStatus } from "@/components/analysis/AnalysisStatus";
import { PaymentStatus } from "@/components/payment/PaymentStatus";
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
  const searchParams = useSearchParams();
  const analysisId = params.id;
  const pendingPaymentId = searchParams.get("checkout") === "success"
    ? searchParams.get("payment_id")
    : null;

  const polling = usePolling<AnalysisStatusResponse>(
    () => analysisService.getStatus(analysisId),
    { intervalMs: POLL_INTERVAL_MS, isTerminal, enabled: pendingPaymentId === null },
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

  function handlePaymentRetry(): void {
    router.replace(`/analysis/${analysisId}`);
  }

  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Step 3 of 3</span>
        <h1 className="section__heading">Your facial analysis</h1>

        {pendingPaymentId !== null && (
          <PaymentStatus paymentId={pendingPaymentId} onRetry={handlePaymentRetry} />
        )}

        {pendingPaymentId === null && polling.error && (
          <ErrorMessage message={polling.error.message} onRetry={handleRetry} />
        )}

        {pendingPaymentId === null && !polling.error && !polling.data && (
          <AnalysisStatus status="pending" onRetry={handleRetry} />
        )}

        {pendingPaymentId === null &&
          !polling.error &&
          polling.data &&
          polling.data.status === "completed" && (
            <AnalysisPreview
              preview={polling.data.preview ?? { overall_summary: "" }}
              isUnlocked={polling.data.is_unlocked ?? false}
              facialAnalysisId={analysisId}
            />
          )}

        {pendingPaymentId === null &&
          !polling.error &&
          polling.data &&
          (polling.data.status === "pending" || polling.data.status === "processing") && (
            <AnalysisStatus status={polling.data.status} onRetry={handleRetry} />
          )}

        {pendingPaymentId === null &&
          !polling.error &&
          polling.data &&
          polling.data.status === "failed" && (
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
