// Analysis processing/loading/failed state component (TASK-8.13).
// Covers: waiting for Stripe, generating the report after payment, and
// failure. Payment redirect UX lives in `analysis/[id]/page.tsx`.
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";

export interface AnalysisStatusProps {
  status: "pending" | "processing" | "redirecting" | "generating" | "failed";
  failureReason?: string;
  onRetry: () => void;
}

const MESSAGE_BY_STATUS: Record<
  "pending" | "processing" | "redirecting" | "generating",
  string
> = {
  pending: "Hang tight while we set up secure checkout.",
  processing: "This can take about a minute. Please keep this page open.",
  redirecting: "Taking you to Stripe to complete payment.",
  generating: "Payment confirmed. Building your full report now.",
};

const HEADING_BY_STATUS: Record<
  "pending" | "processing" | "redirecting" | "generating",
  string
> = {
  pending: "Preparing checkout",
  processing: "Generating your report",
  redirecting: "Heading to checkout",
  generating: "Generating your report",
};

const PANEL_BASE =
  "flex flex-col items-center justify-center gap-md w-full text-center min-h-[240px] max-lg:min-h-[200px] max-sm:min-h-0 p-2xl px-xl max-lg:p-xl max-lg:px-md max-sm:p-lg max-sm:px-sm bg-canvas border border-mist rounded-lg";

export function AnalysisStatus({ status, failureReason, onRetry }: AnalysisStatusProps) {
  if (status === "failed") {
    return (
      <div className={`${PANEL_BASE} items-stretch text-left`}>
        <ErrorMessage
          message={failureReason ?? "Analysis could not be completed. Please try again."}
        />
        <Button onClick={onRetry}>Try again</Button>
      </div>
    );
  }

  return (
    <div className={PANEL_BASE}>
      <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
        Facial analysis
      </span>
      <h2 className="m-0 text-[clamp(1.35rem,2.5vw,1.75rem)] font-[650] tracking-[-0.03em] leading-[1.2] text-ink">
        {HEADING_BY_STATUS[status]}
      </h2>
      <p className="m-0 max-w-[28rem] text-slate text-md leading-[1.55]">
        {MESSAGE_BY_STATUS[status]}
      </p>
      <LoadingSpinner stacked message="Please keep this page open..." />
    </div>
  );
}
