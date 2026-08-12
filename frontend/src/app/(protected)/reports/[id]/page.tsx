// Full report view route (TASK-10.9): fetches `GET /api/v1/reports/{id}`
// (§8.12) and renders the unlocked report or a locked-state prompt via
// `ReportView`. Auth-gated via `(protected)/layout.tsx`.
//
// While locked, polls for unlock in the background (webhook lag on a
// direct/bookmarked visit) — for the first few attempts this shows a
// "confirming payment" loading screen rather than the unlock CTA, since a
// webhook still in flight is far more likely than a genuinely unpaid
// report (`LOCK_CONFIRM_GRACE_ATTEMPTS`); after that grace window it falls
// back to the CTA, still polling in the background. Once unlocked,
// generation may still be catching up (`analysis_content` null) — keep the
// full-page loading screen rather than the unlock CTA until content arrives.
//
// After content is present, also warms PDF download and polls for enriched
// detail so the on-screen report catches up when background prefetch finishes.
"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { ReportView } from "@/components/report/ReportView";
import { BackButton } from "@/components/ui/BackButton";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";
import type { FeatureContent, ReportDetailResponse } from "@/services/reportService";

const DETAIL_POLL_MS = 4000;
const DETAIL_POLL_MAX_ATTEMPTS = 45; // ~3 minutes — covers CPU enrichment
const READY_POLL_MS = 3000;
const READY_POLL_MAX_ATTEMPTS = 60; // ~3 minutes — unlock + generation latency
// A payment webhook typically lands within a couple of seconds; this bounds
// how long a *locked* report shows a "confirming payment" state instead of
// the unlock CTA, so a webhook that's still in flight doesn't get mistaken
// for "never paid" — without leaving a genuinely never-paid report stuck on
// a spinner indefinitely.
const LOCK_CONFIRM_GRACE_ATTEMPTS = 3; // ~9s at READY_POLL_MS

function contentLooksDetailed(content: Record<string, FeatureContent> | null | undefined): boolean {
  if (!content) return false;
  let enriched = 0;
  for (const area of Object.values(content)) {
    if (area?.observations || area?.strengths || area?.recommendations) {
      enriched += 1;
    }
  }
  return enriched >= 6;
}

function reportHasContent(report: ReportDetailResponse | null): boolean {
  return Boolean(report?.is_unlocked && report.analysis_content);
}

export default function ReportPage() {
  const params = useParams<{ id: string }>();
  const reportId = params.id;
  const [report, setReport] = useState<ReportDetailResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [retryToken, setRetryToken] = useState(0);
  // True only while unlocked-but-empty (post-payment generation).
  const [awaitingContent, setAwaitingContent] = useState(false);
  // True for the first few poll attempts a *locked* report is seen — see
  // `LOCK_CONFIRM_GRACE_ATTEMPTS`. Distinct from `awaitingContent`, which
  // only applies once `is_unlocked` is already true.
  const [confirmingPayment, setConfirmingPayment] = useState(false);

  useEffect(() => {
    let ignore = false;
    let timeoutId: ReturnType<typeof setTimeout> | undefined;
    let attempts = 0;

    async function load(): Promise<void> {
      const isInitialLoad = attempts === 0;
      if (isInitialLoad) setIsLoading(true);
      setError(null);
      try {
        const result = await reportService.getReport(reportId);
        if (ignore) return;
        setReport(result);

        if (reportHasContent(result)) {
          setAwaitingContent(false);
          setConfirmingPayment(false);
          return;
        }

        if (result.is_unlocked && !result.analysis_content) {
          // Payment succeeded; narrative/generation still in flight.
          setConfirmingPayment(false);
          setAwaitingContent(true);
          attempts += 1;
          if (attempts < READY_POLL_MAX_ATTEMPTS) {
            timeoutId = setTimeout(() => void load(), READY_POLL_MS);
          } else {
            setAwaitingContent(false);
          }
          return;
        }

        // Still locked — keep checking so a just-paid webhook can flip the
        // page without a manual reload. For the first few attempts, treat
        // this as "confirming payment" rather than immediately showing the
        // unlock CTA — a webhook that hasn't landed yet is far more likely
        // here than a report that was never paid for. Once the grace window
        // elapses, fall back to the unlock CTA (still polling in the
        // background) so a genuinely unpaid report stays actionable.
        setAwaitingContent(false);
        attempts += 1;
        setConfirmingPayment(attempts <= LOCK_CONFIRM_GRACE_ATTEMPTS);
        if (attempts < READY_POLL_MAX_ATTEMPTS) {
          timeoutId = setTimeout(() => void load(), READY_POLL_MS);
        }
      } catch (cause) {
        if (!ignore) {
          setAwaitingContent(false);
          setConfirmingPayment(false);
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Unable to load your report. Please try again.",
          );
        }
      } finally {
        if (!ignore && isInitialLoad) setIsLoading(false);
      }
    }

    void load();
    return () => {
      ignore = true;
      if (timeoutId !== undefined) clearTimeout(timeoutId);
    };
  }, [reportId, retryToken]);

  // Warm the PDF + refresh on-screen detail while background prefetch runs.
  useEffect(() => {
    if (!reportHasContent(report) || !report) return;

    let cancelled = false;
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
    // eslint-disable-next-line react-hooks/exhaustive-deps -- intentional
  }, [report?.id, report?.is_unlocked, Boolean(report?.analysis_content)]);

  function retry(): void {
    setRetryToken((token) => token + 1);
  }

  if (
    isLoading ||
    ((awaitingContent || confirmingPayment) && !reportHasContent(report) && !error)
  ) {
    return (
      <div className="flex-1 grid place-items-center content-center justify-items-center w-full min-h-full px-md py-xl box-border">
        <LoadingSpinner
          stacked
          message={
            confirmingPayment
              ? "Confirming your payment..."
              : awaitingContent
                ? "Preparing your report..."
                : "Loading your report..."
          }
        />
      </div>
    );
  }

  return (
    <section className="px-sm md:px-md py-lg md:py-xl lg:py-2xl">
      <div className="max-w-[1120px] mx-auto flex flex-col">
        <BackButton href="/dashboard" className="mb-lg max-sm:mb-md">
          Back to dashboard
        </BackButton>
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
