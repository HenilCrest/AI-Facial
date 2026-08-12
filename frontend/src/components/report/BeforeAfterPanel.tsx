// P2-BA-007/008: post-payment Before/After rendering for one feature area.
// `before`/`after` are always rendered as visibly separate images with the
// After image's AI-generated label always shown alongside it, never relying
// on visual treatment alone (`PHASE2_API_SPEC.md` §20.2, §21). A `failed`
// status shows a generic, visualization-scoped message plus a retry
// action — never phrased as "Analysis failed," since a Before/After failure
// has zero effect on the report itself. Absent entirely for a feature this
// analysis has no Before/After entry for (P2-BA-001's "not forced for every
// feature" contract) — this component simply renders nothing in that case,
// mirroring `DerivedEvidence.tsx`'s same posture.
import { useState } from "react";
import type { BeforeAfterEntry } from "@/services/reportService";
import { reportService } from "@/services/reportService";
import { Button } from "@/components/ui/Button";
import { EvidenceBadge } from "./EvidenceBadge";

export interface BeforeAfterPanelProps {
  reportId: string;
  feature: string;
  entry?: BeforeAfterEntry;
}

export function BeforeAfterPanel({ reportId, feature, entry }: BeforeAfterPanelProps) {
  // `entry` (from `ReportView`'s fetch) is the source of truth; this only
  // tracks a client-side "retry just started" override so the UI reflects
  // the new `generating` state immediately, without waiting on a full
  // Before/After refetch. Never mirrors `entry` itself into state (which
  // would need re-syncing on every prop change) — rendering below reads
  // `entry` directly.
  const [optimisticStatus, setOptimisticStatus] = useState<BeforeAfterEntry["status"] | null>(
    null,
  );
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  if (!entry) return null;

  async function handleRetry() {
    setRetrying(true);
    setRetryError(null);
    try {
      const result = await reportService.retryBeforeAfter(reportId, feature);
      setOptimisticStatus(result.status as BeforeAfterEntry["status"]);
    } catch {
      setRetryError("Couldn't start a retry. Please try again shortly.");
    } finally {
      setRetrying(false);
    }
  }

  const status = optimisticStatus ?? entry.status;

  if (status === "pending" || status === "generating") {
    return (
      <div className="mt-sm">
        <h4 className="m-0 mb-xs text-sm text-slate">AI-generated visualization</h4>
        <p className="text-sm text-slate italic">Your visualization is being generated…</p>
      </div>
    );
  }

  if (status === "failed") {
    return (
      <div className="mt-sm">
        <h4 className="m-0 mb-xs text-sm text-slate">AI-generated visualization</h4>
        <p className="text-sm text-slate">
          {entry.failure_message ?? "This visualization could not be generated."}
        </p>
        <Button
          variant="secondary"
          size="sm"
          className="mt-xs"
          onClick={handleRetry}
          disabled={retrying}
        >
          {retrying ? "Retrying…" : "Try again"}
        </Button>
        {retryError && <p className="mt-xs text-sm text-danger">{retryError}</p>}
      </div>
    );
  }

  // "generated" — before/after always visibly separate images.
  if (!entry.before || !entry.after) return null;

  return (
    <div className="mt-sm">
      <h4 className="m-0 mb-xs text-sm text-slate">AI-generated visualization</h4>
      <div className="flex flex-wrap gap-sm">
        <figure className="m-0 flex flex-col gap-xs w-[160px]">
          {/* eslint-disable-next-line @next/next/no-img-element -- signed R2 URL, not a static/remote asset */}
          <img
            src={entry.before.url}
            alt="Original photo (Before)"
            className="block w-full aspect-square object-cover rounded-lg shadow-sm bg-mist"
          />
          <figcaption className="text-xs text-slate">Before</figcaption>
        </figure>
        <figure className="m-0 flex flex-col gap-xs w-[160px]">
          {/* eslint-disable-next-line @next/next/no-img-element -- signed R2 URL, not a static/remote asset */}
          <img
            src={entry.after.url}
            alt="AI-generated visualization (After)"
            className="block w-full aspect-square object-cover rounded-lg shadow-sm bg-mist"
          />
          <figcaption className="flex flex-col gap-[2px]">
            <EvidenceBadge category="generated" />
            <span className="text-xs text-slate">{entry.after.label}</span>
          </figcaption>
        </figure>
      </div>
    </div>
  );
}
