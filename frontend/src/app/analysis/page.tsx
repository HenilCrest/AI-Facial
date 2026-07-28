// Analysis-creation landing route (TASK-8.13 connective wiring): receives
// the questionnaire response id and uploaded image id carried forward via
// query params (matching UploadForm.tsx's existing `?imageId=` convention),
// calls POST /api/v1/analysis (§8.6), then redirects to the polling page
// at /analysis/{id}. Neither API_SPEC.md nor TASKS.md specifies how these
// two ids reach this call across the questionnaire -> upload -> analysis
// page transitions — this is the minimal connective piece needed for the
// already-approved three-step flow to actually run end-to-end.
"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { ApiError } from "@/services/apiClient";
import { analysisService } from "@/services/analysisService";

export default function AnalysisCreatePage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [creationError, setCreationError] = useState<string | null>(null);
  const hasStarted = useRef(false);

  const responseId = searchParams.get("responseId");
  const imageId = searchParams.get("imageId");
  const missingIds = !responseId || !imageId;

  useEffect(() => {
    if (hasStarted.current || missingIds) return;
    hasStarted.current = true;

    analysisService
      .createAnalysis(responseId, imageId)
      .then((created) => router.replace(`/analysis/${created.id}`))
      .catch((cause) => {
        setCreationError(
          cause instanceof ApiError ? cause.message : "An unexpected error occurred.",
        );
      });
  }, [responseId, imageId, missingIds, router]);

  const error = missingIds
    ? "Missing questionnaire or photo information. Please start over."
    : creationError;

  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Step 3 of 3</span>
        <h1 className="section__heading">Starting your analysis...</h1>
        {error ? (
          <ErrorMessage message={error} onRetry={() => router.push("/upload")} />
        ) : (
          <LoadingSpinner message="Starting your analysis..." />
        )}
      </div>
    </section>
  );
}
