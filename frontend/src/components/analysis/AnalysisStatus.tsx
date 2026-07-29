// Analysis processing/loading/failed state component (TASK-8.13).
// Covers: waiting for Stripe, generating the report after payment, and
// failure. Payment redirect UX lives in `analysis/[id]/page.tsx`.
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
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
  pending: "Preparing checkout...",
  processing: "Generating your report — this can take a minute...",
  redirecting: "Redirecting you to secure checkout...",
  generating: "Payment confirmed — generating your report...",
};

export function AnalysisStatus({ status, failureReason, onRetry }: AnalysisStatusProps) {
  if (status === "failed") {
    return (
      <Card className="analysis-status">
        <ErrorMessage
          message={failureReason ?? "Analysis could not be completed. Please try again."}
        />
        <Button onClick={onRetry}>Try again</Button>
      </Card>
    );
  }

  return (
    <Card className="analysis-status">
      <LoadingSpinner message={MESSAGE_BY_STATUS[status]} />
    </Card>
  );
}
