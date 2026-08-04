// Full report view route (TASK-10.9): fetches `GET /api/v1/reports/{id}`
// (§8.12) once on load and renders the unlocked report or a locked-state
// prompt via `ReportView`. Auth-gated via `(protected)/layout.tsx.
//
// After unlock, also warms PDF download and polls for enriched detail so
// the on-screen report catches up when background prefetch finishes.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ReportView } from "@/components/report/ReportView";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";
import type { FeatureContent, ReportDetailResponse } from "@/services/reportService";

const DETAIL_POLL_MS = 4000;
const DETAIL_POLL_MAX_ATTEMPTS = 45; // ~3 minutes — covers CPU enrichment

function contentLooksDetailed(
  content: Record<string, FeatureContent> | null | undefined,
): boolean {
  if (!content) return false;
  let enriched = 0;
  for (const area of Object.values(content)) {
    if (area?.observations || area?.strengths || area?.recommendations) {
      enriched += 1;
    }
  }
  return enriched >= 6;
}

export default function ReportPage() {
  const params = useParams<{ id: string }>();
  const reportId = params.id;
  const [report, setReport] = useState<ReportDetailResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    let ignore = false;

    async function load(): Promise<void> {
      setIsLoading(true);
      setError(null);
      try {
        const result = await reportService.getReport(reportId);
        if (!ignore) setReport(result);
      } catch (cause) {
        if (!ignore) {
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Unable to load your report. Please try again.",
          );
        }
      } finally {
        if (!ignore) setIsLoading(false);
      }
    }

    void load();
    return () => {
      ignore = true;
    };
  }, [reportId, retryToken]);

  // Warm the PDF + refresh on-screen detail while background prefetch runs.
  useEffect(() => {
    if (!report?.is_unlocked) return;

    let cancelled = false;
    // Kick download generation if prefetch hasn't finished yet (no blob save).
    void reportService.downloadReport(report.id).catch(() => undefined);

    if (contentLooksDetailed(report.analysis_content)) {
      return;
    }

    const analysisId = report.id;
    let attempts = 0;
    const timer = window.setInterval(() => {
      void (async () => {
        attempts += 1;
        if (cancelled || attempts > DETAIL_POLL_MAX_ATTEMPTS) {
          window.clearInterval(timer);
          return;
        }
        try {
          const next = await reportService.getReport(analysisId);
          if (cancelled) return;
          setReport(next);
          if (contentLooksDetailed(next.analysis_content)) {
            window.clearInterval(timer);
          }
        } catch {
          // Keep polling — enrichment may still be in flight.
        }
      })();
    }, DETAIL_POLL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
    // Only re-arm when the unlocked report id changes — not on every detail refresh.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- intentional
  }, [report?.id, report?.is_unlocked]);

  function retry(): void {
    setRetryToken((token) => token + 1);
  }

  if (isLoading) {
    return (
      <div className="flex-1 grid place-items-center content-center justify-items-center w-full min-h-full px-md py-2xl box-border">
        <LoadingSpinner stacked message="Loading your report..." />
      </div>
    );
  }

  return (
    <section className="px-sm md:px-md py-xl md:py-2xl lg:py-3xl">
      <div className="max-w-[1120px] mx-auto">
        <Link
          href="/dashboard"
          className="inline-flex items-center gap-xs mb-lg max-sm:mb-md text-sm text-slate no-underline hover:text-ink"
        >
          ← Back to dashboard
        </Link>
        <br />
        <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate mb-sm">
          Your Report
        </span>
        <h1 className="text-[clamp(1.75rem,3vw,2.5rem)] font-normal tracking-[-0.02em] leading-[1.15] m-0 mb-xl lg:mb-2xl">
          Facial analysis report
        </h1>

        {error && <ErrorMessage message={error} onRetry={retry} />}
        {!error && report && <ReportView report={report} />}
      </div>
    </section>
  );
}
