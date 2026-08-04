// Full on-screen report view component (TASK-10.9): renders `analysis_content`
// across all 11 feature areas once unlocked, or a locked-state prompt
// routing back to checkout otherwise (§8.12's `is_unlocked` split).
// The hero header (photo + title + download action, TASK post-10.9 UI pass)
// fetches the caller's own uploaded photo via §8.14 — a separate request
// from the report content itself, so a slow/failed photo load never blocks
// the report text from rendering.
"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { CheckoutButton } from "@/components/payment/CheckoutButton";
import { DownloadButton } from "@/components/report/DownloadButton";
import { FeatureSection } from "@/components/report/FeatureSection";
import { FEATURE_AREAS, reportService } from "@/services/reportService";
import type { ReportDetailResponse } from "@/services/reportService";

export interface ReportViewProps {
  report: ReportDetailResponse;
}

export function ReportView({ report }: ReportViewProps) {
  if (!report.is_unlocked || !report.analysis_content) {
    return (
      <Card className="flex flex-col items-start gap-md">
        <h2>Your report is ready to unlock</h2>
        <p>Complete your payment to view your full facial analysis report.</p>
        <CheckoutButton facialAnalysisId={report.id} />
      </Card>
    );
  }

  const content = report.analysis_content;

  return (
    <div>
      <ReportHero reportId={report.id} unlockedAt={report.unlocked_at} />
      <div className="flex flex-col gap-lg">
        {FEATURE_AREAS.map(({ key, name }) => {
          const featureContent = content[key];
          if (!featureContent) return null;
          return (
            <FeatureSection
              key={key}
              reportId={report.id}
              featureKey={key}
              name={name}
              content={featureContent}
            />
          );
        })}
      </div>
    </div>
  );
}

function formatUnlockedDate(unlockedAt: string): string {
  return new Date(unlockedAt).toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function ReportHero({ reportId, unlockedAt }: { reportId: string; unlockedAt?: string | null }) {
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    let objectUrl: string | null = null;

    reportService
      .getReportPhoto(reportId)
      .then((blob) => {
        if (ignore) return;
        objectUrl = URL.createObjectURL(blob);
        setPhotoUrl(objectUrl);
      })
      .catch(() => {
        // Graceful degradation, matching the backend's own "photo not
        // readable" posture (image_crops.py) — the report itself is
        // fully usable without the header photo.
      });

    return () => {
      ignore = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [reportId]);

  return (
    <Card className="flex gap-lg items-center mb-lg max-sm:flex-col max-sm:items-start bg-[linear-gradient(135deg,color-mix(in_srgb,var(--color-bloom)_6%,var(--color-canvas)),var(--color-canvas))]">
      <div
        className="shrink-0 w-32 h-32 max-sm:w-24 max-sm:h-24 rounded-lg overflow-hidden shadow-sm bg-mist"
        aria-hidden={photoUrl === null}
      >
        {photoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- object URL, not a static/remote asset
          <img src={photoUrl} alt="Your uploaded photo" className="w-full h-full object-cover block" />
        ) : (
          <div className="w-full h-full bg-[linear-gradient(135deg,var(--color-mist),var(--color-canvas))]" />
        )}
      </div>
      <div className="flex flex-col items-start gap-xs min-w-0">
        <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
          Your facial analysis
        </span>
        <h2 className="m-0 text-xl font-normal tracking-[-0.01em]">Here&apos;s what we found</h2>
        {unlockedAt && (
          <p className="m-0 mb-xs text-sm text-slate">{`Unlocked ${formatUnlockedDate(unlockedAt)}`}</p>
        )}
        <DownloadButton facialAnalysisId={reportId} />
      </div>
    </Card>
  );
}
