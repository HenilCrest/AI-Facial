// P2-RPTUI-004: radar/harmony chart — a pure presentation of `scoring.feature_scores`
// (`PHASE2_API_SPEC.md` §17.1); this component never computes or normalizes a score
// itself. A `null`/non-scorable feature is never plotted as a `0` vertex or any other
// numeric-looking position — per an explicit client direction dated 2026-08-11
// (`docs/superpowers/specs/2026-08-11-report-radar-chart-restyle-design.md`,
// amending `PHASE2_REPORT_DESIGN_SPEC.md` §7.4/§10 for this chart only), a feature
// that isn't `scoring_status: "scorable_with_score"` for this analysis is omitted
// from the chart entirely rather than shown as a hollow/dashed marker. Feature
// *sections* elsewhere in the report are unaffected by this and keep showing every
// feature with its existing non-numeric state. An accessible text-equivalent table
// (mirroring the same scorable-only set) is always rendered alongside the chart.
import { Card } from "@/components/ui/Card";
import { FEATURE_AREAS } from "@/services/reportService";
import type { FeatureScoreEntry } from "@/services/reportService";

export interface RadarChartProps {
  featureScores?: Record<string, FeatureScoreEntry>;
  locked?: boolean;
}

const SIZE = 280;
const CENTER = SIZE / 2;
const MAX_RADIUS = CENTER - 56;

function isScorable(entry: FeatureScoreEntry | undefined): entry is FeatureScoreEntry & { score: number } {
  return entry?.scoring_status === "scorable_with_score" && entry.score !== null;
}

function pointAt(index: number, total: number, radius: number): { x: number; y: number } {
  const angle = (Math.PI * 2 * index) / total - Math.PI / 2;
  return { x: CENTER + radius * Math.cos(angle), y: CENTER + radius * Math.sin(angle) };
}

export function RadarChart({ featureScores, locked = false }: RadarChartProps) {
  if (locked || !featureScores) {
    return (
      <Card className="flex flex-col items-center gap-sm">
        <svg
          viewBox={`0 0 ${SIZE} ${SIZE}`}
          role="img"
          aria-label="Facial harmony chart — locked"
          className="max-w-[280px] w-full blur-[6px] select-none"
          aria-hidden="true"
        >
          <circle cx={CENTER} cy={CENTER} r={MAX_RADIUS} fill="var(--color-mist)" opacity="0.5" />
        </svg>
        <p className="m-0 text-sm text-slate">Unlock your full report to see your harmony chart.</p>
      </Card>
    );
  }

  const scorableAreas = FEATURE_AREAS.filter(({ key }) => isScorable(featureScores[key]));
  const total = scorableAreas.length;

  if (total === 0) {
    return (
      <Card className="flex flex-col items-center gap-sm">
        <p className="m-0 text-sm text-slate">
          No feature scores are available yet for this report.
        </p>
      </Card>
    );
  }

  const polygonPoints = scorableAreas.map(({ key }, index) => {
    const entry = featureScores[key] as FeatureScoreEntry & { score: number };
    const { x, y } = pointAt(index, total, (entry.score / 100) * MAX_RADIUS);
    return `${x},${y}`;
  });

  return (
    <Card className="flex flex-col items-center gap-sm">
      <svg
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label="Facial harmony chart"
        className="max-w-[280px] w-full"
      >
        {scorableAreas.map(({ key }, index) => {
          const outer = pointAt(index, total, MAX_RADIUS);
          return (
            <line
              key={key}
              x1={CENTER}
              y1={CENTER}
              x2={outer.x}
              y2={outer.y}
              stroke="var(--color-mist)"
              strokeWidth={1}
            />
          );
        })}

        {total > 1 && (
          <polygon
            points={polygonPoints.join(" ")}
            fill="var(--color-ink)"
            fillOpacity={0.16}
            stroke="var(--color-ink)"
            strokeWidth={2}
          />
        )}

        {scorableAreas.map(({ key, name }, index) => {
          const entry = featureScores[key] as FeatureScoreEntry & { score: number };
          const point = pointAt(index, total, (entry.score / 100) * MAX_RADIUS);
          const labelPoint = pointAt(index, total, MAX_RADIUS + 24);
          return (
            <g key={key}>
              <circle cx={point.x} cy={point.y} r={4} fill="var(--color-ink)" />
              <text
                x={labelPoint.x}
                y={labelPoint.y}
                textAnchor="middle"
                fontSize={9}
                fill="var(--color-slate)"
              >
                {name}
              </text>
            </g>
          );
        })}
      </svg>

      {/* Accessible text-equivalent, always present alongside the visual, mirroring
          the same scorable-only set shown in the chart above. */}
      <table className="sr-only">
        <caption>Facial harmony chart data</caption>
        <thead>
          <tr>
            <th>Feature</th>
            <th>Score</th>
          </tr>
        </thead>
        <tbody>
          {scorableAreas.map(({ key, name }) => {
            const entry = featureScores[key] as FeatureScoreEntry & { score: number };
            return (
              <tr key={key}>
                <td>{name}</td>
                <td>{entry.confidence ? `${entry.score} (Confidence: ${entry.confidence})` : `${entry.score}`}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Card>
  );
}
