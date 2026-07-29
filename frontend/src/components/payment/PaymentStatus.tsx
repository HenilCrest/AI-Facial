// Post-checkout payment status component (TASK-9.8): polls GET
// /api/v1/payments/{id} (usePolling, TASK-4.4) until a terminal state, since
// the webhook that actually unlocks the report may not have landed yet at
// the moment Stripe redirects the browser back (API_SPEC.md §8.10).
"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Card } from "@/components/ui/Card";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { usePolling } from "@/hooks/usePolling";
import { paymentService } from "@/services/paymentService";
import type { PaymentStatusResponse } from "@/services/paymentService";

const POLL_INTERVAL_MS = 2000;

export interface PaymentStatusProps {
  paymentId: string;
  onRetry: () => void;
}

function isTerminal(result: PaymentStatusResponse): boolean {
  return result.status !== "pending";
}

export function PaymentStatus({ paymentId, onRetry }: PaymentStatusProps) {
  const router = useRouter();
  const polling = usePolling<PaymentStatusResponse>(() => paymentService.getStatus(paymentId), {
    intervalMs: POLL_INTERVAL_MS,
    isTerminal,
  });
  const status = polling.data?.status;

  useEffect(() => {
    if (status === "succeeded" && polling.data) {
      // §8.12: GET /api/v1/reports/{id} is keyed by facial_analyses.id, the
      // same id this payment's analysis already carries.
      router.push(`/reports/${polling.data.facial_analysis_id}`);
    }
  }, [status, polling.data, router]);

  if (polling.error) {
    return (
      <Card className="payment-status">
        <ErrorMessage message={polling.error.message} onRetry={onRetry} />
      </Card>
    );
  }

  if (status === "failed" || status === "refunded") {
    return (
      <Card className="payment-status">
        <ErrorMessage
          message="Your payment could not be confirmed. Please try again."
          onRetry={onRetry}
        />
      </Card>
    );
  }

  return (
    <Card className="payment-status">
      <LoadingSpinner message="Confirming your payment..." />
    </Card>
  );
}
