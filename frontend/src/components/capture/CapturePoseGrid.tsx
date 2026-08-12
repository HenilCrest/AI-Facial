// Seven-pose capture orchestrator (P2-UI-001/002/008/009/010/011): loads
// capture-set state + derived progress from `GET /capture-sets/{id}`
// (PHASE2_API_SPEC.md §4.4), renders the seven fixed slots in a responsive
// grid, polls while any slot is `VALIDATING` (§8), and gates/starts the
// extended `POST /analysis` (§12.2) once all seven are `VALID`.
//
// 2026-08-11 client direction: slots must be completed in `POSE_TYPES`
// order, starting from FRONT_FACE (overrides the previously-confirmed
// "any order" requirement) — `isPoseSelectable` below only ever allows the
// next-expected pose (`firstIncompletePose`) or an earlier, already-`VALID`
// slot (to redo it); later slots are shown but disabled. This mirrors, but
// does not replace, the backend's own independent enforcement in
// `capture/service.py` (`submit_pose` rejects an out-of-order submission
// with `409 POSE_OUT_OF_ORDER` regardless of what the UI allows).
"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { POSE_GUIDANCE, POSE_TYPES, type PoseType } from "@/config/poses";
import { analysisService } from "@/services/analysisService";
import { ApiError } from "@/services/apiClient";
import { captureService } from "@/services/captureService";
import type { CaptureSetProgress } from "@/services/captureService";
import { CaptureProgress } from "./CaptureProgress";
import { PoseCapturePanel } from "./PoseCapturePanel";
import { PoseSlotTile } from "./PoseSlotTile";

const POLL_INTERVAL_MS = 1500;

function hasValidatingSlot(captureSet: CaptureSetProgress): boolean {
  return POSE_TYPES.some(
    (poseType) =>
      captureSet.poses[poseType].status === "VALIDATING" ||
      captureSet.poses[poseType].status === "UPLOADED_CAPTURED",
  );
}

function firstIncompletePose(captureSet: CaptureSetProgress): PoseType {
  const incomplete = POSE_TYPES.find((poseType) => captureSet.poses[poseType].status !== "VALID");
  return incomplete ?? POSE_TYPES[0];
}

// A slot is selectable if it's the next pose to capture, or an earlier
// pose already `VALID` (redoing it is allowed — see the module docstring
// above). Everything after the next-expected pose is locked.
function isPoseSelectable(poseType: PoseType, captureSet: CaptureSetProgress): boolean {
  const nextExpected = firstIncompletePose(captureSet);
  return POSE_TYPES.indexOf(poseType) <= POSE_TYPES.indexOf(nextExpected);
}

export interface CapturePoseGridProps {
  captureSetId: string;
  questionnaireResponseId: string | null;
}

export function CapturePoseGrid({ captureSetId, questionnaireResponseId }: CapturePoseGridProps) {
  const router = useRouter();
  const [captureSet, setCaptureSet] = useState<CaptureSetProgress | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedPose, setSelectedPose] = useState<PoseType | null>(null);
  const [isStarting, setIsStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);
  const hasChosenInitialSlot = useRef(false);

  function refresh(): void {
    setRefreshToken((token) => token + 1);
  }

  useEffect(() => {
    let ignore = false;

    async function load(): Promise<void> {
      try {
        const data = await captureService.getCaptureSet(captureSetId);
        if (ignore) return;
        setCaptureSet(data);
        setLoadError(null);
        if (!hasChosenInitialSlot.current) {
          hasChosenInitialSlot.current = true;
          setSelectedPose(firstIncompletePose(data));
        }
      } catch (cause) {
        if (!ignore) {
          setLoadError(
            cause instanceof ApiError ? cause.message : "Unable to load your capture progress.",
          );
        }
      }
    }

    void load();
    return () => {
      ignore = true;
    };
  }, [captureSetId, refreshToken]);

  // P2-UI-008: poll while any slot is mid-pipeline; stop once every slot
  // has settled to VALID/REJECTED/PENDING.
  useEffect(() => {
    if (!captureSet || !hasValidatingSlot(captureSet)) return;
    const intervalId = setInterval(refresh, POLL_INTERVAL_MS);
    return () => clearInterval(intervalId);
  }, [captureSet]);

  async function handleStartAnalysis(): Promise<void> {
    if (!captureSet || !questionnaireResponseId) return;
    setIsStarting(true);
    setStartError(null);
    try {
      const created = await analysisService.createAnalysisFromCaptureSet(
        questionnaireResponseId,
        captureSetId,
      );
      router.push(`/analysis/${created.id}`);
    } catch (cause) {
      setStartError(
        cause instanceof ApiError ? cause.message : "Unable to start your analysis. Please try again.",
      );
      setIsStarting(false);
    }
  }

  if (loadError) {
    return <ErrorMessage message={loadError} onRetry={refresh} />;
  }

  if (!captureSet) {
    return <LoadingSpinner stacked message="Loading your capture progress..." />;
  }

  const frozen = captureSet.status === "frozen";

  return (
    <div className="flex flex-col gap-xl">
      <header className="flex items-end justify-between gap-lg flex-wrap max-sm:items-stretch">
        <div className="flex flex-col gap-sm max-w-[42rem] min-w-0">
          <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
            Step 2 of 3 · Seven-pose capture
          </span>
          <h1 className="text-[clamp(1.75rem,3vw,2.5rem)] font-normal tracking-[-0.02em] leading-[1.15] m-0">
            Capture seven angles for your analysis
          </h1>
          <p className="m-0 max-w-[36rem] text-slate text-md leading-[1.55]">
            Capture each pose in order, starting with Front Face, using your camera or a photo
            upload. All seven must pass validation before your analysis can begin.
          </p>
          {!questionnaireResponseId && (
            <p className="m-0 text-sm text-slate">
              We couldn&apos;t find your questionnaire for this analysis — start again from your
              dashboard.
            </p>
          )}
          {startError && (
            <ErrorMessage message={startError} onRetry={() => void handleStartAnalysis()} />
          )}
        </div>
        <Button
          className="shrink-0 max-sm:w-full max-sm:justify-center"
          disabled={!captureSet.can_start_analysis || !questionnaireResponseId || isStarting}
          onClick={() => void handleStartAnalysis()}
        >
          {isStarting ? "Starting..." : frozen ? "Continue to analysis" : "Start analysis"}
        </Button>
      </header>

      <CaptureProgress completed={captureSet.poses_completed} total={captureSet.poses_total} />

      {frozen && (
        <p className="m-0 text-sm text-slate p-md rounded-md border border-[color-mix(in_srgb,var(--color-mist)_75%,var(--color-slate))] bg-[color-mix(in_srgb,var(--color-canvas)_92%,var(--color-mist))]">
          These seven photos are locked in for the analysis you started. To submit different
          photos, begin a new analysis from your dashboard.
        </p>
      )}

      {/* Same side-by-side shell as UploadForm: pose checklist left, capture surface right.
          `items-stretch` so the right panel grows to the left checklist height. */}
      <div className="flex flex-col gap-xl w-full p-lg lg:p-xl max-[480px]:p-sm rounded-lg border border-[color-mix(in_srgb,var(--color-mist)_80%,var(--color-slate))] shadow-sm bg-[linear-gradient(165deg,color-mix(in_srgb,var(--color-mist)_55%,white)_0%,var(--color-canvas)_42%),var(--color-canvas)] lg:grid lg:grid-cols-[minmax(280px,0.95fr)_minmax(0,1.05fr)] lg:items-stretch lg:gap-2xl">
        <div className="flex flex-col gap-md min-w-0">
          <p className="m-0 text-sm font-semibold text-ink">Pose checklist</p>
          {/* 7 slots in 2 columns; center the odd last card so the row
              doesn't look unfinished. */}
          <div className="grid grid-cols-2 gap-md [&>:nth-child(7)]:col-span-2 [&>:nth-child(7)]:justify-self-center [&>:nth-child(7)]:w-[calc(50%-0.375rem)]">
            {POSE_TYPES.map((poseType) => {
              const selectable = isPoseSelectable(poseType, captureSet);
              return (
                <PoseSlotTile
                  key={poseType}
                  poseType={poseType}
                  status={captureSet.poses[poseType].status}
                  selected={selectedPose === poseType}
                  disabled={!selectable}
                  lockedReason={
                    selectable
                      ? undefined
                      : `Complete ${POSE_GUIDANCE[firstIncompletePose(captureSet)].label} first.`
                  }
                  onSelect={setSelectedPose}
                />
              );
            })}
          </div>
        </div>

        <div className="flex flex-col gap-md min-w-0 h-full min-h-0">
          {selectedPose && (
            <PoseCapturePanel
              key={selectedPose}
              captureSetId={captureSetId}
              poseType={selectedPose}
              slot={captureSet.poses[selectedPose]}
              frozen={frozen}
              onChanged={refresh}
            />
          )}
        </div>
      </div>
    </div>
  );
}
