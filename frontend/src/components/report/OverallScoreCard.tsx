// P2-RPTUI-002: overall score/confidence presentation, reused across the
// pre-payment preview (`GET /analysis/{id}.preview`) and the full report
// (`GET /reports/{id}.scoring`) contexts (`PHASE2_API_SPEC.md` §13.1/§22.1).
// Score and confidence are always two separate elements — never merged into
// one number, never a percentage suffix, never beauty/attractiveness framing
// (`PHASE2_REPORT_DESIGN_SPEC.md` §6.2).
import { Card } from "@/components/ui/Card";

export interface OverallScoreCardProps {
  score: number | null | undefined;
  confidence?: string | null;
  interpretation?: string;
  /** Blurred/locked teaser — no underlying data should be passed alongside this. */
  locked?: boolean;
}

export function OverallScoreCard({
  score,
  confidence,
  interpretation,
  locked = false,
}: OverallScoreCardProps) {
  if (locked) {
    return (
      <Card
        aria-label="Overall score — locked"
        className="flex flex-col items-start gap-xs select-none"
      >
        <span className="font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
          Overall score
        </span>
        <span className="text-4xl font-semibold text-mist blur-[6px]" aria-hidden="true">
          --
        </span>
        <p className="m-0 text-sm text-slate">Unlock your full report to see your overall score.</p>
      </Card>
    );
  }

  // §6.2: no blank score card for a legacy/edge-case analysis with no score
  // computed — the element is additive, not structural, to the page.
  if (score === null || score === undefined) {
    return null;
  }

  return (
    <Card className="flex flex-col items-start gap-xs">
      <span className="font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
        Overall score
      </span>
      <div className="flex items-baseline gap-md">
        <span className="text-4xl font-semibold text-ink tabular-nums">{score}</span>
        {confidence && (
          <span className="font-mono text-xs uppercase tracking-[0.04em] text-slate px-sm py-[2px] rounded-full bg-mist">
            Confidence: {confidence}
          </span>
        )}
      </div>
      {interpretation && <p className="m-0 text-sm text-ink">{interpretation}</p>}
    </Card>
  );
}
