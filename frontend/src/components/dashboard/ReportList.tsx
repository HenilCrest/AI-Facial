// Dashboard report list (TASK-11.2/TASK-11.3): fetches `GET /api/v1/reports`
// and renders summary stats, list rows, empty/error states, and pagination.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { DashboardStats } from "@/components/dashboard/DashboardStats";
import { Pagination } from "@/components/dashboard/Pagination";
import { ReportListItem } from "@/components/dashboard/ReportListItem";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";
import type { ReportListResponse } from "@/services/reportService";

const PAGE_SIZE = 20;

export function ReportList() {
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<ReportListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    let ignore = false;

    async function load(): Promise<void> {
      setIsLoading(true);
      setError(null);
      try {
        const data = await reportService.listReports(page, PAGE_SIZE);
        if (!ignore) setResult(data);
      } catch (cause) {
        if (!ignore) {
          setError(
            cause instanceof ApiError
              ? cause.message
              : "Unable to load your reports. Please try again.",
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
  }, [page, retryToken]);

  function retry(): void {
    setRetryToken((token) => token + 1);
  }

  if (isLoading) {
    return (
      <div className="flex-none grid place-items-center content-center justify-items-center w-full min-h-[240px] px-md py-2xl box-border">
        <LoadingSpinner stacked message="Loading your reports..." />
      </div>
    );
  }

  if (error) {
    return <ErrorMessage message={error} onRetry={retry} />;
  }

  if (!result || result.reports.length === 0) {
    return (
      <EmptyState
        message="You haven't started an analysis yet."
        action={
          <Link
            href="/questionnaire"
            className="group inline-flex items-center justify-center gap-sm rounded-full border border-transparent font-medium cursor-pointer transition duration-150 ease-in-out bg-bloom text-white hover:bg-bloom-hover px-lg py-sm text-md"
          >
            Start analysis{" "}
            <span className="inline-block transition-transform duration-150 group-hover:translate-x-0.5" aria-hidden="true">
              →
            </span>
          </Link>
        }
      />
    );
  }

  const unlockedCount =
    result.unlocked_count ?? result.reports.filter((report) => report.is_unlocked).length;
  const lockedCount =
    result.locked_count ?? Math.max(result.total - unlockedCount, 0);

  return (
    <div className="flex flex-col gap-xl">
      <DashboardStats
        total={result.total}
        unlockedCount={unlockedCount}
        lockedCount={lockedCount}
      />
      <div className="flex flex-col gap-md">
        <div className="flex items-baseline justify-between gap-md">
          <h2 className="m-0 text-md font-[650] tracking-[-0.01em] text-ink">Recent analyses</h2>
          <span className="font-mono text-xs tracking-[0.06em] uppercase text-slate">
            {result.total} total
          </span>
        </div>
        <ul className="list-none m-0 p-0 flex flex-col gap-md">
          {result.reports.map((report) => (
            <ReportListItem key={report.id} report={report} />
          ))}
        </ul>
      </div>
      <Pagination
        page={result.page}
        pageSize={result.page_size}
        total={result.total}
        onPageChange={setPage}
      />
    </div>
  );
}
