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
    <section className="flex-1 flex items-center w-full px-sm md:px-md py-xl md:py-2xl lg:py-3xl">
      <div className="flex justify-center w-full max-w-[520px] mx-auto max-lg:px-sm">
        {error ? (
          <ErrorMessage message={error} onRetry={() => router.push("/upload")} />
        ) : (
          <div className="flex flex-col items-center justify-center gap-md w-full text-center min-h-[240px] max-lg:min-h-[200px] max-sm:min-h-0 p-2xl px-xl max-lg:p-xl max-lg:px-md max-sm:p-lg max-sm:px-sm bg-canvas border border-mist rounded-lg">
            <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
              Facial analysis
            </span>
            <h1 className="m-0 text-[clamp(1.35rem,2.5vw,1.75rem)] font-[650] tracking-[-0.03em] leading-[1.2] text-ink">
              Starting your analysis
            </h1>
            <p className="m-0 max-w-[28rem] text-slate text-md leading-[1.55]">
              Setting things up before checkout.
            </p>
            <LoadingSpinner stacked message="Please keep this page open..." />
          </div>
        )}
      </div>
    </section>
  );
}
