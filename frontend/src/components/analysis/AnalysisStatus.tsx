// Analysis processing/loading/failed state component (TASK-8.13).
// Renders the three non-completed states from GET /api/v1/analysis/{id}
// (§8.7) — AnalysisPreview.tsx handles the `completed` state separately.
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";

export interface AnalysisStatusProps {
  status: "pending" | "processing" | "failed";
  failureReason?: string;
  onRetry: () => void;
}

const MESSAGE_BY_STATUS: Record<"pending" | "processing", string> = {
  pending: "Your analysis is queued and will begin shortly...",
  processing: "Analyzing your photo — this can take a minute...",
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
