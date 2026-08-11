// P2-RPTUI-003: the three-state feature score slot (`PHASE2_SCORING_SPEC.md`
// §15-16, `PHASE2_API_SPEC.md` §15.2/§16, `PHASE2_REPORT_TEMPLATE.md` §9,
// `PHASE2_REPORT_DESIGN_SPEC.md` §10). `score: null` never renders as `0`
// or any numeric stand-in — the two non-numeric states get their own
// visually and textually distinct treatment instead. Exact copy for both
// non-numeric states is a BLK-17 open item; the constants below are a copy
// slot, not approved text.
import type { FeatureScoreEntry } from "@/services/reportService";

export const NOT_SCORABLE_LABEL = "Numeric scoring not applicable";
export const INSUFFICIENT_EVIDENCE_LABEL = "Score unavailable — insufficient evidence";

export interface FeatureScoreSlotProps {
  entry: FeatureScoreEntry;
}

export function FeatureScoreSlot({ entry }: FeatureScoreSlotProps) {
  if (entry.scoring_status === "scorable_with_score" && entry.score !== null) {
    return (
      <span className="flex items-baseline gap-sm" data-scoring-status={entry.scoring_status}>
        <span className="font-semibold text-bloom text-lg">{entry.score}</span>
        {entry.confidence && (
          <span className="font-mono text-xs uppercase tracking-[0.04em] text-slate">
            Confidence: {entry.confidence}
          </span>
        )}
      </span>
    );
  }

  const label =
    entry.scoring_status === "insufficient_evidence"
      ? INSUFFICIENT_EVIDENCE_LABEL
      : NOT_SCORABLE_LABEL;

  return (
    <span
      className="font-mono text-xs uppercase tracking-[0.04em] text-slate italic"
      data-scoring-status={entry.scoring_status}
    >
      {label}
    </span>
  );
}
