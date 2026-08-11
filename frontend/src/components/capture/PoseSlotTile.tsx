// One pose slot tile (P2-UI-001, P2-UI-002): shows the fixed pose label and
// its current state (Pending, Uploaded/Captured, Validating, Valid,
// Rejected), and lets the user select it regardless of any other slot's
// state — order is never enforced (PHASE2_PRD.md §21.2).
import { POSE_GUIDANCE, type PoseType } from "@/config/poses";
import type { PoseSlotStatus } from "@/services/captureService";

export interface PoseSlotTileProps {
  poseType: PoseType;
  status: PoseSlotStatus;
  selected: boolean;
  disabled?: boolean;
  onSelect: (poseType: PoseType) => void;
}

const STATUS_LABEL: Record<PoseSlotStatus, string> = {
  PENDING: "Not started",
  UPLOADED_CAPTURED: "Submitted",
  VALIDATING: "Checking...",
  VALID: "Valid",
  REJECTED: "Rejected",
};

const STATUS_CLASSES: Record<PoseSlotStatus, string> = {
  PENDING: "text-slate border-[color-mix(in_srgb,var(--color-mist)_60%,var(--color-slate))]",
  UPLOADED_CAPTURED:
    "text-slate border-[color-mix(in_srgb,var(--color-bloom)_45%,var(--color-mist))]",
  VALIDATING:
    "text-slate border-[color-mix(in_srgb,var(--color-bloom)_45%,var(--color-mist))] animate-[photo-guidelines-pulse_1.2s_ease-in-out_infinite]",
  VALID:
    "text-success border-[color-mix(in_srgb,var(--color-success)_55%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-success)_10%,var(--color-canvas))]",
  REJECTED:
    "text-danger border-[color-mix(in_srgb,var(--color-danger)_55%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-danger)_8%,var(--color-canvas))]",
};

export function PoseSlotTile({ poseType, status, selected, disabled, onSelect }: PoseSlotTileProps) {
  const guidance = POSE_GUIDANCE[poseType];

  return (
    <button
      type="button"
      disabled={disabled}
      aria-pressed={selected}
      onClick={() => onSelect(poseType)}
      className={[
        "flex flex-col items-start gap-xs text-left p-md rounded-md border bg-canvas transition cursor-pointer",
        "disabled:cursor-not-allowed disabled:opacity-60",
        selected
          ? "border-bloom shadow-[0_0_0_3px_color-mix(in_srgb,var(--color-bloom)_18%,transparent)]"
          : "border-[color-mix(in_srgb,var(--color-mist)_75%,var(--color-slate))] hover:border-bloom",
      ].join(" ")}
    >
      <span className="text-sm font-semibold text-ink">{guidance.label}</span>
      <span
        className={`inline-block px-sm py-[0.15rem] rounded-full border text-[0.7rem] font-mono tracking-[0.04em] uppercase ${STATUS_CLASSES[status]}`}
      >
        {STATUS_LABEL[status]}
      </span>
    </button>
  );
}
