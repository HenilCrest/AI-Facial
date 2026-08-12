// "Unlock your report" CTA (TASK-9.7): calls POST /api/v1/payments/checkout
// and redirects the browser to Stripe's hosted checkout URL — Stripe is only
// ever reached via this redirect, never a client-side SDK call (ARCHITECTURE.md
// §4.1: "no secret keys are ever present client-side").
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { useToast } from "@/components/ui/ToastProvider";
import { ApiError } from "@/services/apiClient";
import { paymentService } from "@/services/paymentService";

export interface CheckoutButtonProps {
  facialAnalysisId: string;
}

export function CheckoutButton({ facialAnalysisId }: CheckoutButtonProps) {
  const [isRedirecting, setIsRedirecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { showError } = useToast();

  async function handleClick(): Promise<void> {
    setError(null);
    setIsRedirecting(true);
    try {
      const { checkout_url: checkoutUrl } =
        await paymentService.createCheckout(facialAnalysisId);
      window.location.href = checkoutUrl;
    } catch (cause) {
      setIsRedirecting(false);
      const message =
        cause instanceof ApiError ? cause.message : "Unable to start checkout. Please try again.";
      setError(message);
      showError(message);
    }
  }

  return (
    <div className="flex flex-col max-lg:w-full">
      <Button className="max-lg:w-full" onClick={handleClick} disabled={isRedirecting}>
        {isRedirecting ? "Redirecting to checkout..." : "Unlock your full report"}
      </Button>
      {error && <ErrorMessage message={error} onRetry={handleClick} />}
    </div>
  );
}
