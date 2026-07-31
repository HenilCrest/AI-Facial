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
      <Card className="report-view report-view--locked">
        <h2>Your report is ready to unlock</h2>
        <p>Complete your payment to view your full facial analysis report.</p>
        <CheckoutButton facialAnalysisId={report.id} />
      </Card>
    );
  }

  const content = report.analysis_content;

  return (
    <div className="report-view">
      <ReportHero reportId={report.id} unlockedAt={report.unlocked_at} />
      <div className="report-view__features">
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
  return new Date(unlockedAt).toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function ReportHero({
  reportId,
  unlockedAt,
}: {
  reportId: string;
  unlockedAt?: string | null;
}) {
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
    <Card className="report-view__hero">
      <div className="report-view__hero-photo" aria-hidden={photoUrl === null}>
        {photoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- object URL, not a static/remote asset
          <img src={photoUrl} alt="Your uploaded photo" />
        ) : (
          <div className="report-view__hero-photo-placeholder" />
        )}
      </div>
      <div className="report-view__hero-body">
        <span className="eyebrow">Your facial analysis</span>
        <h2>Here&apos;s what we found</h2>
        {unlockedAt && (
          <p className="report-view__hero-meta">{`Unlocked ${formatUnlockedDate(unlockedAt)}`}</p>
        )}
        <DownloadButton facialAnalysisId={reportId} />
      </div>
    </Card>
  );
}
