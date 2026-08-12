// P2-RPTUI-011: optional feature-specific crops/annotations
// (`visual_evidence.derived`, `PHASE2_API_SPEC.md` §19.1) — always traceable
// to their source pose, never a standalone unsourced image. Absent/empty for
// any feature is a fully valid state, never a broken/missing-image treatment
// (`PHASE2_REPORT_DESIGN_SPEC.md` §12.2) — this component simply renders
// nothing in that case.
import { POSE_GUIDANCE } from "@/config/poses";
import type { PoseType } from "@/config/poses";
import type { DerivedAssetRef } from "@/services/reportService";
import { EvidenceBadge } from "./EvidenceBadge";

export interface DerivedEvidenceProps {
  assets?: DerivedAssetRef[];
}

// 2026-08-11 client direction (design spec:
// docs/superpowers/specs/2026-08-11-report-radar-chart-restyle-design.md):
// the annotation overlay had no explanation anywhere in the report of what
// it meant. Same wording as the PDF's `_ANNOTATION_LEGEND_TEXT`, so the two
// never drift.
const ANNOTATION_LEGEND_TEXT =
  "The circle marks a measurement point; the line marks the measurement span between two points.";

function sourcePoseLabel(sourcePose: string): string {
  return POSE_GUIDANCE[sourcePose as PoseType]?.label ?? sourcePose;
}

export function DerivedEvidence({ assets }: DerivedEvidenceProps) {
  if (!assets || assets.length === 0) return null;

  return (
    <div className="mt-sm">
      <h4 className="m-0 mb-xs text-sm text-slate">Additional evidence</h4>
      <div className="flex flex-wrap gap-sm">
        {assets.map((asset) => (
          <figure key={asset.asset_id} className="m-0 flex flex-col gap-xs w-[140px]">
            {/* eslint-disable-next-line @next/next/no-img-element -- signed R2 URL, not a static/remote asset */}
            <img
              src={asset.url}
              alt={`${asset.asset_type === "crop" ? "Crop" : "Annotation"} from ${sourcePoseLabel(asset.source_pose)}`}
              className="block w-full aspect-square object-cover rounded-lg shadow-sm bg-mist"
            />
            <figcaption className="flex flex-col gap-[2px]">
              <EvidenceBadge category={asset.asset_type} />
              <span className="text-xs text-slate">From: {sourcePoseLabel(asset.source_pose)}</span>
              {asset.asset_type === "annotation" && (
                <span className="text-xs text-slate italic">{ANNOTATION_LEGEND_TEXT}</span>
              )}
            </figcaption>
          </figure>
        ))}
      </div>
    </div>
  );
}
