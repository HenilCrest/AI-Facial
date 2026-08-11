// P2-RPTUI-004: radar/harmony chart — a pure presentation of `scoring.feature_scores`
// (`PHASE2_API_SPEC.md` §17.1); this component never computes or normalizes a score
// itself. A `null` score is never plotted as a `0` vertex or any other numeric-looking
// position (`PHASE2_REPORT_DESIGN_SPEC.md` §7.4) — non-scorable/insufficient-evidence
// axes get a distinct hollow/dashed marker instead, and an accessible text-equivalent
// table is always rendered alongside the chart (§7.5).
import { FEATURE_AREAS } from "@/services/reportService";
import type { FeatureScoreEntry } from "@/services/reportService";
import { INSUFFICIENT_EVIDENCE_LABEL, NOT_SCORABLE_LABEL } from "./FeatureScoreSlot";

export interface RadarChartProps {
  featureScores?: Record<string, FeatureScoreEntry>;
  locked?: boolean;
}

const SIZE = 280;
const CENTER = SIZE / 2;
const MAX_RADIUS = CENTER - 56;
const UNAVAILABLE_RADIUS = MAX_RADIUS * 0.3;

function pointAt(index: number, total: number, radius: number): { x: number; y: number } {
  const angle = (Math.PI * 2 * index) / total - Math.PI / 2;
  return { x: CENTER + radius * Math.cos(angle), y: CENTER + radius * Math.sin(angle) };
}

function statusLabel(entry: FeatureScoreEntry | undefined): string {
  if (!entry) return "Not available";
  if (entry.scoring_status === "scorable_with_score" && entry.score !== null) {
    return entry.confidence ? `${entry.score} (Confidence: ${entry.confidence})` : `${entry.score}`;
  }
  return entry.scoring_status === "insufficient_evidence"
    ? INSUFFICIENT_EVIDENCE_LABEL
    : NOT_SCORABLE_LABEL;
}

export function RadarChart({ featureScores, locked = false }: RadarChartProps) {
  if (locked || !featureScores) {
    return (
      <div className="flex flex-col items-center gap-sm">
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
      </div>
    );
  }

  const total = FEATURE_AREAS.length;
  const scorablePoints = FEATURE_AREAS.map(({ key }, index) => {
    const entry = featureScores[key];
    if (entry?.scoring_status !== "scorable_with_score" || entry.score === null) return null;
    const { x, y } = pointAt(index, total, (entry.score / 100) * MAX_RADIUS);
    return `${x},${y}`;
  }).filter((point): point is string => point !== null);

  return (
    <div className="flex flex-col items-center gap-sm">
      <svg
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label="Facial harmony chart"
        className="max-w-[280px] w-full"
      >
        {FEATURE_AREAS.map(({ key }, index) => {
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

        {scorablePoints.length > 1 && (
          <polygon
            points={scorablePoints.join(" ")}
            fill="var(--color-bloom)"
            fillOpacity={0.16}
            stroke="var(--color-bloom)"
            strokeWidth={2}
          />
        )}

        {FEATURE_AREAS.map(({ key, name }, index) => {
          const entry = featureScores[key];
          const isScorable = entry?.scoring_status === "scorable_with_score" && entry.score !== null;
          const radius = isScorable ? (entry!.score! / 100) * MAX_RADIUS : UNAVAILABLE_RADIUS;
          const point = pointAt(index, total, radius);
          const labelPoint = pointAt(index, total, MAX_RADIUS + 24);
          return (
            <g key={key}>
              {isScorable ? (
                <circle cx={point.x} cy={point.y} r={4} fill="var(--color-bloom)" />
              ) : (
                <circle
                  cx={point.x}
                  cy={point.y}
                  r={4}
                  fill="none"
                  stroke="var(--color-slate)"
                  strokeWidth={1.5}
                  strokeDasharray="2 2"
                />
              )}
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

      {/* Accessible text-equivalent, always present alongside the visual (§7.5). */}
      <table className="sr-only">
        <caption>Facial harmony chart data</caption>
        <thead>
          <tr>
            <th>Feature</th>
            <th>Score / status</th>
          </tr>
        </thead>
        <tbody>
          {FEATURE_AREAS.map(({ key, name }) => (
            <tr key={key}>
              <td>{name}</td>
              <td>{statusLabel(featureScores[key])}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
