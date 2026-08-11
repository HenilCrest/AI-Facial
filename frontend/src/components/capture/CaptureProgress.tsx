// Overall "N/7 completed" progress (P2-UI-002) — bound directly to the
// server-derived `poses_completed`/`poses_total`, never recomputed
// client-side (PHASE2_PRD.md §21.3).
import { ProgressBar } from "@/components/ui/ProgressBar";

export interface CaptureProgressProps {
  completed: number;
  total: number;
}

export function CaptureProgress({ completed, total }: CaptureProgressProps) {
  return (
    <ProgressBar
      value={completed}
      max={total}
      label={`${completed}/${total} poses completed`}
    />
  );
}
