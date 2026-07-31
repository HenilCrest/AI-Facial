// Dashboard report list component (TASK-11.2/TASK-11.3): fetches
// `GET /api/v1/reports` (§8.11) for the current page and renders the
// populated/empty/error states plus pagination controls.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { Pagination } from "@/components/dashboard/Pagination";
import { ReportListItem } from "@/components/dashboard/ReportListItem";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";
import type { ReportListResponse } from "@/services/reportService";

// §8.11: 🔵 exact default not specified by source docs; matches the
// backend's own `DEFAULT_PAGE_SIZE` (`report/router.py`).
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
    return <LoadingSpinner message="Loading your reports..." />;
  }

  if (error) {
    return <ErrorMessage message={error} onRetry={retry} />;
  }

  if (!result || result.reports.length === 0) {
    return (
      <EmptyState
        message="You haven't started an analysis yet."
        action={
          <Link href="/questionnaire" className="ui-button ui-button--primary ui-button--sm">
            Start your analysis
          </Link>
        }
      />
    );
  }

  return (
    <div className="dashboard-list">
      <ul className="dashboard-list__items">
        {result.reports.map((report) => (
          <ReportListItem key={report.id} report={report} />
        ))}
      </ul>
      <Pagination
        page={result.page}
        pageSize={result.page_size}
        total={result.total}
        onPageChange={setPage}
      />
    </div>
  );
}
