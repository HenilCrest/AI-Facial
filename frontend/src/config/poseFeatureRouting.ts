// Presentation-layer mirror of `backend/app/modules/analysis/pose_routing.py`'s
// `POSE_FEATURE_ROUTING` (P2-CV-004, `PHASE2_ARCHITECTURE.md` §8) — which of the
// seven poses are relevant evidence for each of the eleven report features.
// Used only to filter which original pose thumbnails a feature section shows
// (`PHASE2_REPORT_TEMPLATE.md` §9.2); never a CV/measurement routing decision.
import type { PoseType } from "./poses";

export const POSE_FEATURE_ROUTING: Record<string, PoseType[]> = {
  hair: ["FRONT_FACE", "TOP_OF_HEAD"],
  brows: ["FRONT_FACE", "LEFT_45", "RIGHT_45"],
  eyes: ["FRONT_FACE", "LEFT_45", "RIGHT_45", "SMILE"],
  nose: ["FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE", "LEFT_45", "RIGHT_45"],
  cheeks: ["FRONT_FACE", "LEFT_45", "RIGHT_45"],
  jaw: ["FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE", "LEFT_45", "RIGHT_45"],
  lips: ["FRONT_FACE", "SMILE", "LEFT_PROFILE", "RIGHT_PROFILE"],
  chin: ["FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE"],
  skin: [
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
  ],
  neck: ["FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE"],
  ears: ["LEFT_PROFILE", "RIGHT_PROFILE"],
};
