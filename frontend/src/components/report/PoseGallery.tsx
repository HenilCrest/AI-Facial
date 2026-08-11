// P2-RPTUI-005: multi-pose evidence overview — the seven validated originals
// shown once, before feature-specific subsets (`PHASE2_REPORT_DESIGN_SPEC.md`
// §8). Original-only: no crops, no annotations, no AI-generated content here
// (§8.4) — each tile carries the "Original Photo" category badge (P2-RPTUI-006).
import { POSE_GUIDANCE, POSE_TYPES } from "@/config/poses";
import type { EvidenceAssetRef } from "@/services/reportService";
import { EvidenceBadge } from "./EvidenceBadge";

export interface PoseGalleryProps {
  poses?: Record<string, EvidenceAssetRef>;
}

export function PoseGallery({ poses }: PoseGalleryProps) {
  if (!poses || Object.keys(poses).length === 0) return null;

  return (
    <section aria-label="Your photo evidence">
      <h3 className="m-0 mb-sm">Your photo evidence</h3>
      <div className="grid grid-cols-3 max-sm:grid-cols-2 gap-sm">
        {POSE_TYPES.map((poseType) => {
          const asset = poses[poseType];
          if (!asset) return null;
          const guidance = POSE_GUIDANCE[poseType];
          return (
            <figure key={poseType} className="m-0 flex flex-col gap-xs">
              {/* eslint-disable-next-line @next/next/no-img-element -- signed R2 URL, not a static/remote asset */}
              <img
                src={asset.url}
                alt={`${guidance.label} — original photo`}
                className="block w-full aspect-square object-cover rounded-lg shadow-sm bg-mist"
              />
              <figcaption className="flex items-center justify-between gap-xs">
                <span className="text-sm text-ink">{guidance.label}</span>
                <EvidenceBadge category="original" />
              </figcaption>
            </figure>
          );
        })}
      </div>
    </section>
  );
}
