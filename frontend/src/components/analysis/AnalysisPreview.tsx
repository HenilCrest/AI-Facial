// Teaser/preview report component with payment CTA (TASK-8.13).
// Renders the `completed` state from GET /api/v1/analysis/{id} (§8.7) —
// full report content is never available here, only `preview`, enforcing
// the payment gate at the UI layer too, not just the API.
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import type { AnalysisPreviewContent } from "@/services/analysisService";

export interface AnalysisPreviewProps {
  preview: AnalysisPreviewContent;
  isUnlocked: boolean;
}

export function AnalysisPreview({ preview, isUnlocked }: AnalysisPreviewProps) {
  return (
    <Card className="analysis-preview">
      <h2>Your analysis is ready</h2>
      <p>{preview.overall_summary}</p>
      {!isUnlocked && (
        // Wired to a real checkout call in TASK-9.7 (Payment Module) —
        // Phase 8 only renders the CTA the acceptance criteria calls for.
        <Button disabled>Unlock your full report</Button>
      )}
    </Card>
  );
}
