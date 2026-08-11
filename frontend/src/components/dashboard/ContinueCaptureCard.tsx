// Resume entry point for an incomplete seven-pose capture (P2-UI-009):
// calls `GET /api/v1/capture-sets/active` (PHASE2_API_SPEC.md §4.3) on
// dashboard load; renders nothing when the caller has no active capture
// (the common case — a brand-new user, or one with only completed/frozen
// sets), otherwise shows a "Continue Analysis" card with current N/7
// progress. Purely additive next to the existing "Start analysis" entry
// point in `dashboard/page.tsx` — it doesn't change that flow.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { captureService } from "@/services/captureService";
import type { CaptureSetProgress } from "@/services/captureService";

export function ContinueCaptureCard() {
  const [activeSet, setActiveSet] = useState<CaptureSetProgress | null>(null);

  useEffect(() => {
    let ignore = false;
    captureService
      .getActiveCaptureSet()
      .then((data) => {
        if (!ignore) setActiveSet(data);
      })
      .catch(() => {
        // No active capture is not distinguishable from a load failure here
        // by design — this card is a convenience shortcut, not the primary
        // flow, so it simply stays hidden rather than surfacing an error.
        if (!ignore) setActiveSet(null);
      });
    return () => {
      ignore = true;
    };
  }, []);

  if (!activeSet) return null;

  return (
    <Link
      href="/capture"
      className="flex flex-col gap-md p-lg rounded-lg border border-[color-mix(in_srgb,var(--color-bloom)_35%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-bloom)_5%,var(--color-canvas))] no-underline transition hover:border-bloom"
    >
      <div className="flex items-center justify-between gap-md flex-wrap">
        <div>
          <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate mb-xs">
            In progress
          </span>
          <h2 className="m-0 text-md font-[650] tracking-[-0.01em] text-ink">
            Continue your photo capture
          </h2>
        </div>
        <span className="text-bloom font-medium">Continue →</span>
      </div>
      <ProgressBar
        value={activeSet.poses_completed}
        max={activeSet.poses_total}
        label={`${activeSet.poses_completed}/${activeSet.poses_total} poses completed`}
      />
    </Link>
  );
}
