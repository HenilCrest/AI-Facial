// Per-feature-area report section component (TASK-10.9).
// Renders one entry of `analysis_content` (§8.12) — reads each optional
// field defensively, mirroring the backend PDF generator's same
// defensive-optional-field approach (`report/pdf_generator.py`).
// The feature-area photo crop (added 2026-07-30, client-directed) mirrors
// the same crop `image_crops.py` has generated for the PDF since the
// post-Phase-10 change — now shown here too, via `GET
// /api/v1/reports/{id}/photo/{feature_key}` (§8.15).
import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import type { FeatureContent } from "@/services/reportService";
import { reportService } from "@/services/reportService";

export interface FeatureSectionProps {
  reportId: string;
  featureKey: string;
  name: string;
  content: FeatureContent;
}

function asList(value: string | string[] | undefined): string[] {
  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

export function FeatureSection({ reportId, featureKey, name, content }: FeatureSectionProps) {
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
        {content.score !== undefined && (
          <span className="font-semibold text-bloom">{content.score}</span>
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

      {content.recommendations && (
        <div className="mt-sm">
          <h4 className="m-0 mb-xs text-sm text-slate">Recommendations</h4>
          <ul className="m-0 pl-lg">
            {asList(content.recommendations).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {content.confidence && (
        <p className="mt-sm text-sm text-slate italic">{content.confidence}</p>
      )}
    </Card>
  );
}
