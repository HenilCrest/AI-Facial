// P2-RPTUI-001: on-screen cover, disclaimer, and introduction sections
// (`PHASE2_REPORT_TEMPLATE.md` §5-§7, `PHASE2_REPORT_DESIGN_SPEC.md` §4.1
// items 1-3), extending the on-screen report to the same front-matter the
// PDF already renders (`report/pdf_generator.py::_build_cover/_build_disclaimer/
// _build_introduction`). The disclaimer reuses that exact Phase 1 copy
// unchanged (BLK-23: exact wording pending legal sign-off) — never
// AI-generated, never shortened per-report.
import { Card } from "@/components/ui/Card";

const DISCLAIMER_TEXT =
  "This report is generated entirely by an automated, AI-based analysis of your " +
  "submitted photo and questionnaire responses. It is not a medical diagnosis and " +
  "has not been reviewed by a licensed professional. Findings are descriptive " +
  "observations, not clinical conclusions. Where a finding suggests it may be worth " +
  "discussing with a qualified professional, that is noted explicitly in context — " +
  "this report never replaces professional consultation.";

const CONFIDENTIALITY_NOTE = "Personal and confidential — generated for your individual use.";

const LEGACY_INTRO =
  "This report is built from your uploaded photo and your answers to our onboarding " +
  "questionnaire. Each of the following sections covers one facial feature area, " +
  "always in the same structure: a short written analysis, what's already working " +
  "well, and, where relevant, a suggestion worth considering.";

// §7.2's primary Phase 2 addition — the exact substring "multiple validated
// facial views" mirrors `phase2_overview_narrative.py::MULTI_POSE_EVIDENCE_STATEMENT`.
const PHASE2_INTRO =
  "This report is built from multiple validated facial views captured during your " +
  "seven-pose photo session, together with your answers to our onboarding " +
  "questionnaire. It covers all eleven feature areas — Hair, Brows, Eyes, Nose, " +
  "Cheeks, Jaw, Lips, Chin, Skin, Neck, and Ears — each with a written analysis and, " +
  "where available, a score and confidence level. Score and confidence are separate " +
  "concepts: score reflects the finding, confidence reflects how certain the analysis " +
  "is in that finding. Recommendations are appearance/cosmetic guidance, not medical advice.";

export interface ReportCoverProps {
  captureModel?: "legacy" | "phase2";
  generatedAt?: string | null;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

export function ReportCover({ captureModel, generatedAt }: ReportCoverProps) {
  return (
    <Card className="flex flex-col gap-md mb-lg">
      <div>
        <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
          MyFace
        </span>
        <h2 className="m-0 text-xl font-normal tracking-[-0.01em]">Facial Analysis Report</h2>
        {generatedAt && <p className="m-0 text-sm text-slate">{`Generated ${formatDate(generatedAt)}`}</p>}
      </div>

      <div>
        <h3 className="m-0 mb-xs text-sm text-slate">About this report</h3>
        <p className="m-0 text-sm text-ink">{DISCLAIMER_TEXT}</p>
        <p className="m-0 mt-xs text-xs text-slate italic">{CONFIDENTIALITY_NOTE}</p>
      </div>

      <div>
        <h3 className="m-0 mb-xs text-sm text-slate">Understanding your report</h3>
        <p className="m-0 text-sm text-ink">{captureModel === "phase2" ? PHASE2_INTRO : LEGACY_INTRO}</p>
      </div>
    </Card>
  );
}
