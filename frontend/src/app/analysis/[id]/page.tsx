// Analysis status route (TASK-8.13): pay-before-generation flow.
//
// Path: upload -> create pending analysis -> Stripe checkout -> (webhook
// unlocks + starts CV/LLM) -> poll until completed -> full report.
//
// Also the page Stripe redirects back to after checkout (TASK-9.8) with
// `?checkout=success|cancelled&payment_id=...`.
"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { AnalysisStatus } from "@/components/analysis/AnalysisStatus";
import { CheckoutButton } from "@/components/payment/CheckoutButton";
import { PaymentStatus } from "@/components/payment/PaymentStatus";
import { Card } from "@/components/ui/Card";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { useToast } from "@/components/ui/ToastProvider";
import { usePolling } from "@/hooks/usePolling";
import { analysisService } from "@/services/analysisService";
import type { AnalysisStatusResponse } from "@/services/analysisService";
import { ApiError } from "@/services/apiClient";
import { paymentService } from "@/services/paymentService";

const POLL_INTERVAL_MS = 2000;

function isTerminal(result: AnalysisStatusResponse): boolean {
  return result.status === "completed" || result.status === "failed";
}

export default function AnalysisPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const analysisId = params.id;
  const checkoutParam = searchParams.get("checkout");
  const pendingPaymentId = checkoutParam === "success" ? searchParams.get("payment_id") : null;
  const checkoutCancelled = checkoutParam === "cancelled";
  const { showError } = useToast();

  const [checkoutError, setCheckoutError] = useState<string | null>(null);
  const hasStartedCheckoutRef = useRef(false);

  // Always poll analysis status except while PaymentStatus is confirming
  // the webhook (that component owns the waiting UX until payment succeeds).
  const polling = usePolling<AnalysisStatusResponse>(
    () => analysisService.getStatus(analysisId),
    {
      intervalMs: POLL_INTERVAL_MS,
      isTerminal,
      enabled: pendingPaymentId === null,
    },
  );

  const status = polling.data?.status;
  const isUnlocked = polling.data?.is_unlocked ?? false;

  // After payment, unlock happens first and generation follows — once the
  // report content is ready, go to the report page.
  useEffect(() => {
    if (pendingPaymentId !== null || checkoutCancelled) return;
    if (status === "completed" && isUnlocked) {
      router.replace(`/reports/${analysisId}`);
    }
  }, [status, isUnlocked, pendingPaymentId, checkoutCancelled, analysisId, router]);

  // Unpaid pending analysis → open Stripe immediately (no generation yet).
  useEffect(() => {
    if (pendingPaymentId !== null || checkoutCancelled) return;
    if (status !== "pending" || isUnlocked || hasStartedCheckoutRef.current) return;
    hasStartedCheckoutRef.current = true;

    paymentService
      .createCheckout(analysisId)
      .then(({ checkout_url }) => {
        window.location.href = checkout_url;
      })
      .catch((cause) => {
        const message =
          cause instanceof ApiError
            ? cause.message
            : "Unable to start checkout. Please try again.";
        hasStartedCheckoutRef.current = false;
        setCheckoutError(message);
        showError(message);
      });
  }, [status, isUnlocked, pendingPaymentId, checkoutCancelled, analysisId, showError]);

  function handleRetry(): void {
    router.push("/upload");
  }

  function handlePaymentRetry(): void {
    router.replace(`/analysis/${analysisId}`);
  }

  function handleRetryCheckout(): void {
    setCheckoutError(null);
    hasStartedCheckoutRef.current = false;
  }

  const awaitingGeneration =
    isUnlocked && (status === "pending" || status === "processing");

  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Step 3 of 3</span>
        <h1 className="section__heading">Your facial analysis</h1>

        {pendingPaymentId !== null && (
          <PaymentStatus paymentId={pendingPaymentId} onRetry={handlePaymentRetry} />
        )}

        {pendingPaymentId === null && checkoutCancelled && (
          <Card className="analysis-status">
            <p>Checkout was cancelled. You can try again when you&apos;re ready.</p>
            <CheckoutButton facialAnalysisId={analysisId} />
          </Card>
        )}

        {pendingPaymentId === null && !checkoutCancelled && polling.error && (
          <ErrorMessage message={polling.error.message} onRetry={handleRetry} />
        )}

        {pendingPaymentId === null && !checkoutCancelled && !polling.error && checkoutError && (
          <ErrorMessage message={checkoutError} onRetry={handleRetryCheckout} />
        )}

        {pendingPaymentId === null &&
          !checkoutCancelled &&
          !polling.error &&
          !checkoutError &&
          !polling.data && <AnalysisStatus status="pending" onRetry={handleRetry} />}

        {pendingPaymentId === null &&
          !checkoutCancelled &&
          !polling.error &&
          !checkoutError &&
          polling.data &&
          !isUnlocked &&
          status === "pending" && (
            <AnalysisStatus status="redirecting" onRetry={handleRetry} />
          )}

        {pendingPaymentId === null &&
          !checkoutCancelled &&
          !polling.error &&
          awaitingGeneration && (
            <AnalysisStatus
              status={status === "processing" ? "processing" : "generating"}
              onRetry={handleRetry}
            />
          )}

        {pendingPaymentId === null &&
          !checkoutCancelled &&
          !polling.error &&
          polling.data &&
          status === "failed" && (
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
