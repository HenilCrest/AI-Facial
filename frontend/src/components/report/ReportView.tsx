// Full on-screen report view component (TASK-10.9): renders `analysis_content`
// across all 11 feature areas once unlocked, or a locked-state prompt
// routing back to checkout otherwise (§8.12's `is_unlocked` split).
// The hero header (photo + title + download action, TASK post-10.9 UI pass)
// fetches the caller's own uploaded photo via §8.14 — a separate request
// from the report content itself, so a slow/failed photo load never blocks
// the report text from rendering.
//
// Phase 8 (Enriched Report UI): a Phase 2 analysis is detected from the
// presence of `scoring`/`visual_evidence` (today) or `capture_model`
// (once Phase 11 exposes it on this endpoint) — never assumed. Absent any
// of these signals, every render path below is byte-for-byte the original
// Phase 1 behavior this file already had (`capture_model` is the seam,
// `CLAUDE.md` §3.4.2 — never a redesign of the legacy path).
"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { CheckoutButton } from "@/components/payment/CheckoutButton";
import { ClosingSummary } from "@/components/report/ClosingSummary";
import { DownloadButton } from "@/components/report/DownloadButton";
import { FeatureSection } from "@/components/report/FeatureSection";
import { OverallScoreCard } from "@/components/report/OverallScoreCard";
import { PoseGallery } from "@/components/report/PoseGallery";
import { RadarChart } from "@/components/report/RadarChart";
import { ReportCover } from "@/components/report/ReportCover";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { FEATURE_AREAS, reportService } from "@/services/reportService";
import type {
  BeforeAfterEntry,
  DerivedAssetRef,
  ReportDetailResponse,
} from "@/services/reportService";

export interface ReportViewProps {
  report: ReportDetailResponse;
}

export function ReportView({ report }: ReportViewProps) {
  const isPhase2 = Boolean(
    report.capture_model === "phase2" || report.scoring || report.visual_evidence,
  );
  // Called unconditionally (rules of hooks) — the `enabled` flag below, not
  // an early return, controls whether the fetch actually runs. Before/After
  // is only ever fetched once unlocked, mirroring `visual_evidence`'s same
  // unlocked-only fetch posture (`report/router.py::get_report`).
  const beforeAfterByFeature = useBeforeAfter(report.id, report.is_unlocked && isPhase2);

  // Locked vs generating must stay separate: payment can flip `is_unlocked`
  // before `analysis_content` is persisted (pay-before-generation / Phase 2
  // CV-complete-without-narrative). Collapsing both into the unlock CTA made
  // a successful payment look like "pay again".
  if (!report.is_unlocked) {
    return (
      <Card className="flex flex-col items-start gap-md">
        <h2>Your report is ready to unlock</h2>
        <p>Complete your payment to view your full facial analysis report.</p>
        <CheckoutButton facialAnalysisId={report.id} />
      </Card>
    );
  }

  if (!report.analysis_content) {
    return (
      <div className="flex-1 grid place-items-center content-center justify-items-center w-full min-h-[240px] py-xl box-border">
        <LoadingSpinner stacked message="Preparing your report..." />
      </div>
    );
  }

  const content = report.analysis_content;
  const featureScores = report.scoring?.feature_scores;
  const derivedByFeature = (report.visual_evidence?.derived ?? []).reduce<
    Record<string, DerivedAssetRef[]>
  >((acc, asset) => {
    (acc[asset.feature] ??= []).push(asset);
    return acc;
  }, {});

  return (
    <div>
      {isPhase2 && (
        <ReportCover captureModel={report.capture_model} generatedAt={report.unlocked_at} />
      )}
      <ReportHero reportId={report.id} unlockedAt={report.unlocked_at} />

      {isPhase2 && (
        <div className="grid grid-cols-2 max-lg:grid-cols-1 gap-lg mb-lg items-start">
          <OverallScoreCard
            score={report.scoring?.overall_score}
            confidence={report.scoring?.overall_confidence}
          />
          <RadarChart featureScores={featureScores} />
        </div>
      )}

      {isPhase2 && (
        <div className="mb-lg">
          <PoseGallery poses={report.visual_evidence?.poses} />
        </div>
      )}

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
              scoreEntry={featureScores?.[key]}
              derivedAssets={derivedByFeature[key]}
              beforeAfterEntry={beforeAfterByFeature[key]}
            />
          );
        })}
      </div>

      {isPhase2 && <ClosingSummary content={report.closing_summary} />}
    </div>
  );
}

// P2-BA-008: fetches `GET /reports/{id}/before-after` once `enabled`
// (unlocked + Phase 2), keyed by feature for `FeatureSection` to consume.
// A fetch failure degrades to an empty map — Before/After is an optional
// report enhancement, never something that should block the rest of the
// report from rendering (mirroring `ReportHero`'s same graceful-degradation
// posture for the header photo).
function useBeforeAfter(reportId: string, enabled: boolean): Record<string, BeforeAfterEntry> {
  const [byFeature, setByFeature] = useState<Record<string, BeforeAfterEntry>>({});

  useEffect(() => {
    if (!enabled) return;
    let ignore = false;

    reportService
      .getBeforeAfter(reportId)
      .then((response) => {
        if (!ignore) setByFeature(response.before_after);
      })
      .catch(() => {
        // Graceful degradation — see function docstring above.
      });

    return () => {
      ignore = true;
    };
  }, [reportId, enabled]);

  return byFeature;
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
          <img
            src={photoUrl}
            alt="Your uploaded photo"
            className="w-full h-full object-cover block"
          />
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
