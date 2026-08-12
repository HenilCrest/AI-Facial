// Per-feature-area report section component (TASK-10.9).
// Renders one entry of `analysis_content` (§8.12) — reads each optional
// field defensively, mirroring the backend PDF generator's same
// defensive-optional-field approach (`report/pdf_generator.py`).
// The feature-area photo crop (added 2026-07-30, client-directed) mirrors
// the same crop `image_crops.py` has generated for the PDF since the
// post-Phase-10 change — now shown here too, via `GET
// /api/v1/reports/{id}/photo/{feature_key}` (§8.15).
//
// P2-RPTUI-007/008/009/010/011: extends this template with Phase 2 slots —
// three-state score, multi-angle observations, tiered recommendations, and
// derived evidence — all optional and additive. When `scoreEntry` is absent
// (legacy Phase 1 content), every one of this file's original behaviors is
// unchanged.
import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import type {
  BeforeAfterEntry,
  DerivedAssetRef,
  FeatureContent,
  FeatureScoreEntry,
} from "@/services/reportService";
import { reportService } from "@/services/reportService";
import { BeforeAfterPanel } from "./BeforeAfterPanel";
import { DerivedEvidence } from "./DerivedEvidence";
import { FeatureScoreSlot } from "./FeatureScoreSlot";

export interface FeatureSectionProps {
  reportId: string;
  featureKey: string;
  name: string;
  content: FeatureContent;
  /** P2-RPTUI-003: present only for a Phase 2 analysis whose scoring has run. */
  scoreEntry?: FeatureScoreEntry;
  /** P2-RPTUI-011: this feature's derived crops/annotations, pre-filtered by caller. */
  derivedAssets?: DerivedAssetRef[];
  /** P2-BA-008: this feature's Before/After status, pre-filtered by caller — absent
   * when this analysis has no Before/After entry for this feature at all. */
  beforeAfterEntry?: BeforeAfterEntry;
}

function asList(value: string | string[] | undefined): string[] {
  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

export function FeatureSection({
  reportId,
  featureKey,
  name,
  content,
  scoreEntry,
  derivedAssets,
  beforeAfterEntry,
}: FeatureSectionProps) {
  const observations = content.observations ?? content.summary;
  const [cropUrl, setCropUrl] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    let objectUrl: string | null = null;

    reportService
      .getFeaturePhoto(reportId, featureKey)
      .then((blob) => {
        if (ignore) return;
        objectUrl = URL.createObjectURL(blob);
        setCropUrl(objectUrl);
      })
      .catch(() => {
        // Graceful degradation, matching the backend's own posture
        // (`image_crops.py`) — a missing/undetectable crop just means
        // this section renders without its photo, same as the PDF.
      });

    return () => {
      ignore = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [reportId, featureKey]);

  return (
    <Card>
      <div className="flex items-baseline justify-between gap-md mb-sm max-lg:flex-wrap max-lg:items-start">
        <h3 className="m-0">{name}</h3>
        {scoreEntry ? (
          <FeatureScoreSlot entry={scoreEntry} />
        ) : (
          content.score !== undefined && (
            <span className="font-semibold text-bloom">{content.score}</span>
          )
        )}
      </div>

      {cropUrl && (
        // eslint-disable-next-line @next/next/no-img-element -- object URL, not a static/remote asset
        <img
          src={cropUrl}
          alt={`Close-up of your uploaded photo — ${name.toLowerCase()} region`}
          className="block w-full max-w-[240px] max-sm:max-w-full h-auto rounded-lg shadow-sm mb-sm bg-mist"
        />
      )}

      {observations && <p className="text-ink">{observations}</p>}

      {/* P2-RPTUI-008: absent (not an empty placeholder) when this feature has no
          multi-angle observation, per `PHASE2_REPORT_TEMPLATE.md` §16. */}
      {content.multi_angle_observations && (
        <p className="text-ink text-sm italic">{content.multi_angle_observations}</p>
      )}

      {content.strengths && (
        <div className="mt-sm">
          <h4 className="m-0 mb-xs text-sm text-slate">Strengths</h4>
          <ul className="m-0 pl-lg">
            {asList(content.strengths).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {content.weaknesses && (
        <div className="mt-sm">
          <h4 className="m-0 mb-xs text-sm text-slate">Areas of Note</h4>
          <ul className="m-0 pl-lg">
            {asList(content.weaknesses).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {/* P2-RPTUI-010: reuses the existing three-tier system unchanged — no
          fourth tier. Falls back to the flat Phase 1 list when no tiered
          content is present. */}
      {content.recommendation_tiers ? (
        <RecommendationTiers tiers={content.recommendation_tiers} />
      ) : (
        content.recommendations && (
          <div className="mt-sm">
            <h4 className="m-0 mb-xs text-sm text-slate">Recommendations</h4>
            <ul className="m-0 pl-lg">
              {asList(content.recommendations).map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        )
      )}

      <DerivedEvidence assets={derivedAssets} />

      <BeforeAfterPanel reportId={reportId} feature={featureKey} entry={beforeAfterEntry} />

      {content.before_after_note && (
        <p className="mt-sm text-sm text-ink">{content.before_after_note}</p>
      )}

      {content.confidence && (
        <p className="mt-sm text-sm text-slate italic">{content.confidence}</p>
      )}
    </Card>
  );
}

const TIER_LABELS: { key: "priority" | "recommended" | "consider"; label: string }[] = [
  { key: "priority", label: "Priority" },
  { key: "recommended", label: "Recommended" },
  { key: "consider", label: "Consider" },
];

function RecommendationTiers({
  tiers,
}: {
  tiers: NonNullable<FeatureContent["recommendation_tiers"]>;
}) {
  const hasAny = TIER_LABELS.some(({ key }) => tiers[key] && tiers[key]!.length > 0);
  if (!hasAny) return null;

  return (
    <div className="mt-sm flex flex-col gap-sm">
      {TIER_LABELS.map(({ key, label }) => {
        const items = tiers[key];
        if (!items || items.length === 0) return null;
        return (
          <div key={key}>
            <h4 className="m-0 mb-xs text-sm text-slate">{label}</h4>
            <ul className="m-0 pl-lg">
              {items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}
