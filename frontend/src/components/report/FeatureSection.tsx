// Per-feature-area report section component (TASK-10.9).
// Renders one entry of `analysis_content` (§8.12) — reads each optional
// field defensively, mirroring the backend PDF generator's same
// defensive-optional-field approach (`report/pdf_generator.py`).
import { Card } from "@/components/ui/Card";
import type { FeatureContent } from "@/services/reportService";

export interface FeatureSectionProps {
  name: string;
  content: FeatureContent;
}

function asList(value: string | string[] | undefined): string[] {
  if (!value) return [];
  return Array.isArray(value) ? value : [value];
}

export function FeatureSection({ name, content }: FeatureSectionProps) {
  const observations = content.observations ?? content.summary;

  return (
    <Card className="feature-section">
      <div className="feature-section__header">
        <h3>{name}</h3>
        {content.score !== undefined && (
          <span className="feature-section__score">{content.score}</span>
        )}
      </div>

      {observations && <p className="feature-section__observations">{observations}</p>}

      {content.strengths && (
        <div className="feature-section__group">
          <h4>Strengths</h4>
          <ul>
            {asList(content.strengths).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {content.weaknesses && (
        <div className="feature-section__group">
          <h4>Areas of Note</h4>
          <ul>
            {asList(content.weaknesses).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {content.recommendations && (
        <div className="feature-section__group">
          <h4>Recommendations</h4>
          <ul>
            {asList(content.recommendations).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {content.confidence && (
        <p className="feature-section__confidence">{content.confidence}</p>
      )}
    </Card>
  );
}
