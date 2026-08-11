// P2-RPTUI-006: persistent, textual category badge distinguishing original
// vs. derived vs. AI-generated evidence — never relying on visual treatment
// alone (`PHASE2_REPORT_DESIGN_SPEC.md` §11.1/§11.2). Exact copy is a
// BLK-25 open item; the constants below are a copy slot, not approved text.
export type EvidenceCategory = "original" | "crop" | "annotation" | "generated";

export const EVIDENCE_CATEGORY_LABEL: Record<EvidenceCategory, string> = {
  original: "Original Photo",
  crop: "Analysis Crop",
  annotation: "Analysis Annotation",
  generated: "AI-Generated Simulation",
};

const CATEGORY_CLASSES: Record<EvidenceCategory, string> = {
  original: "bg-mist text-ink",
  crop: "bg-mist text-ink",
  annotation: "bg-mist text-ink",
  generated: "bg-bloom text-on-dark",
};

export interface EvidenceBadgeProps {
  category: EvidenceCategory;
}

export function EvidenceBadge({ category }: EvidenceBadgeProps) {
  return (
    <span
      className={`inline-block font-mono text-xs font-medium tracking-[0.04em] uppercase px-xs py-[2px] rounded-sm ${CATEGORY_CLASSES[category]}`}
    >
      {EVIDENCE_CATEGORY_LABEL[category]}
    </span>
  );
}
