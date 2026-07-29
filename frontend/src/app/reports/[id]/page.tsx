// Full report view route (TASK-10.9): fetches `GET /api/v1/reports/{id}`
// (§8.12) once on load and renders the unlocked report or a locked-state
// prompt via `ReportView`.
"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { ReportView } from "@/components/report/ReportView";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";
import type { ReportDetailResponse } from "@/services/reportService";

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

  function retry(): void {
    setRetryToken((token) => token + 1);
  }

  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Your Report</span>
        <h1 className="section__heading">Facial analysis report</h1>

        {isLoading && <LoadingSpinner message="Loading your report..." />}
        {!isLoading && error && <ErrorMessage message={error} onRetry={retry} />}
        {!isLoading && !error && report && <ReportView report={report} />}
      </div>
    </section>
  );
}
