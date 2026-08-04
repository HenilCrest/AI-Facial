// Post-checkout payment status component (TASK-9.8): polls GET
// /api/v1/payments/{id} (usePolling, TASK-4.4) until a terminal state, since
// the webhook that actually unlocks the report may not have landed yet at
// the moment Stripe redirects the browser back (API_SPEC.md §8.10).
"use client";

import { useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useToast } from "@/components/ui/ToastProvider";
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
  const { showSuccess, showError } = useToast();
  const polling = usePolling<PaymentStatusResponse>(() => paymentService.getStatus(paymentId), {
    intervalMs: POLL_INTERVAL_MS,
    isTerminal,
  });
  const status = polling.data?.status;
  // Each poll response is a new object even when `status` is unchanged, so
  // this guards the toast/redirect against firing again on every poll tick
  // once a terminal status is reached — only the first observation of a
  // given terminal status should notify.
  const notifiedStatusRef = useRef<typeof status>(undefined);

  useEffect(() => {
    if (!status || status === notifiedStatusRef.current) return;
    notifiedStatusRef.current = status;

    if (status === "succeeded" && polling.data) {
      showSuccess("Payment confirmed! Generating your report...");
      // Stay on the analysis page so it can poll CV/LLM completion, then
      // route to the report once generation finishes (pay-before-generation).
      router.replace(`/analysis/${polling.data.facial_analysis_id}`);
    } else if (status === "failed" || status === "refunded") {
      showError("Your payment could not be confirmed. Please try again.");
    }
  }, [status, polling.data, router, showSuccess, showError]);

  const panelBase =
    "flex flex-col items-center justify-center gap-md w-full text-center min-h-[240px] max-lg:min-h-[200px] max-sm:min-h-0 p-2xl px-xl max-lg:p-xl max-lg:px-md max-sm:p-lg max-sm:px-sm bg-canvas border border-mist rounded-lg";

  if (polling.error) {
    return (
      <div className={`${panelBase} items-stretch text-left`}>
        <ErrorMessage message={polling.error.message} onRetry={onRetry} />
      </div>
    );
  }

  if (status === "failed" || status === "refunded") {
    return (
      <div className={`${panelBase} items-stretch text-left`}>
        <ErrorMessage
          message="Your payment could not be confirmed. Please try again."
          onRetry={onRetry}
        />
      </div>
    );
  }

  return (
    <div className={panelBase}>
      <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
        Payment
      </span>
      <h2 className="m-0 text-[clamp(1.35rem,2.5vw,1.75rem)] font-[650] tracking-[-0.03em] leading-[1.2] text-ink">
        Confirming your payment
      </h2>
      <p className="m-0 max-w-[28rem] text-slate text-md leading-[1.55]">
        This usually takes a few seconds. Please keep this page open.
      </p>
      <LoadingSpinner stacked message="Waiting for payment confirmation..." />
    </div>
  );
}
