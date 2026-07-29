// Teaser/preview report component with payment CTA (TASK-8.13, wired to a
// real checkout call in TASK-9.7). Renders the `completed` state from
// GET /api/v1/analysis/{id} (§8.7) — full report content is never available
// here, only `preview`, enforcing the payment gate at the UI layer too, not
// just the API.
import { Card } from "@/components/ui/Card";
import { CheckoutButton } from "@/components/payment/CheckoutButton";
import type { AnalysisPreviewContent } from "@/services/analysisService";

export interface AnalysisPreviewProps {
  preview: AnalysisPreviewContent;
  isUnlocked: boolean;
  facialAnalysisId: string;
}

export function AnalysisPreview({ preview, isUnlocked, facialAnalysisId }: AnalysisPreviewProps) {
  return (
    <Card className="analysis-preview">
      <h2>Your analysis is ready</h2>
      <p>{preview.overall_summary}</p>
      {!isUnlocked && <CheckoutButton facialAnalysisId={facialAnalysisId} />}
    </Card>
  );
}
