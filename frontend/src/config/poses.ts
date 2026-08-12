// Seven confirmed Phase 2 pose slots (PHASE2_API_SPEC.md §5; PHASE2_DATABASE.md
// §2.3's exact enum values — reused verbatim so the frontend needs no
// translation layer against the API/schema) plus the per-slot guidance copy
// P2-UI-005 requires. This is also the required capture order (2026-08-11
// client direction, overriding the previously-confirmed "any order"
// requirement, P2-UI-001/PHASE2_PRD.md §21.2) — see
// `CapturePoseGrid.tsx`'s slot-gating logic, which must stay in this exact
// order to match the backend's own `POSE_TYPES` enforcement.

export const POSE_TYPES = [
  "FRONT_FACE",
  "LEFT_PROFILE",
  "RIGHT_PROFILE",
  "LEFT_45",
  "RIGHT_45",
  "SMILE",
  "TOP_OF_HEAD",
] as const;

export type PoseType = (typeof POSE_TYPES)[number];

export interface PoseGuidance {
  label: string;
  instructions: string;
}

export const POSE_GUIDANCE: Record<PoseType, PoseGuidance> = {
  FRONT_FACE: {
    label: "Front Face",
    instructions: "Face the camera straight on, eyes level, neutral expression.",
  },
  LEFT_PROFILE: {
    label: "Left Profile",
    instructions: "Turn your head a full 90° to your left so your left ear is fully visible.",
  },
  RIGHT_PROFILE: {
    label: "Right Profile",
    instructions: "Turn your head a full 90° to your right so your right ear is fully visible.",
  },
  LEFT_45: {
    label: "Left 45°",
    instructions: "Turn your head about halfway between front-facing and Left Profile.",
  },
  RIGHT_45: {
    label: "Right 45°",
    instructions: "Turn your head about halfway between front-facing and Right Profile.",
  },
  SMILE: {
    label: "Smile",
    instructions: "Face the camera straight on with a natural, relaxed smile.",
  },
  TOP_OF_HEAD: {
    label: "Top of Head",
    instructions: "Tilt your head forward so the camera captures the crown/top of your head.",
  },
};
