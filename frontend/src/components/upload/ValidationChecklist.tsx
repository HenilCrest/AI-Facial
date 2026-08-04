// Upload validation checklist UI (TASK-7.8): lighting/angle/framing guidance
// shown before a photo is picked, then per-item pass/fail once the backend
// evaluates the same guidelines on upload (PRD.md FR-006 / FR-007).
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import type { GuidelineCheck } from "@/services/uploadService";

export type ValidationChecklistStatus = "guidance" | "checking" | "valid" | "rejected";

export interface ValidationChecklistProps {
  status: ValidationChecklistStatus;
  rejectionReason?: string | null;
  checks?: GuidelineCheck[] | null;
}

export interface GuidanceItem {
  id: string;
  title: string;
  detail: string;
}

/** Front-facing photo checklist — ids must match backend GUIDELINE_IDS. */
export const GUIDANCE_ITEMS: readonly GuidanceItem[] = [
  {
    id: "facing",
    title: "Face the camera straight on",
    detail: "Eye level, head upright — no tilt, turn, or looking down.",
  },
  {
    id: "lighting",
    title: "Even, soft lighting",
    detail: "Natural or diffused light. Avoid harsh shadows on one side.",
  },
  {
    id: "framing",
    title: "Full face fills the frame",
    detail: "Chin to hairline visible, including both ears when possible.",
  },
  {
    id: "clear",
    title: "Nothing covering your face",
    detail: "Remove sunglasses, hats, masks, or hair over the eyes.",
  },
  {
    id: "expression",
    title: "Neutral expression",
    detail: "Relaxed face, mouth closed — no smile, filters, or heavy makeup.",
  },
  {
    id: "distance",
    title: "Arm’s length from the camera",
    detail: "Stand back a little so the lens doesn’t distort your features.",
  },
] as const;

type ItemVisualState = "idle" | "checking" | "passed" | "failed";

/** Map a rejection summary back onto checklist ids when the API payload is
 *  incomplete or inconsistent (e.g. overall reject + all items marked passed). */
function failedIdsFromReason(reason: string | null | undefined): Set<string> {
  const text = (reason ?? "").toLowerCase();
  const ids = new Set<string>();
  if (!text) return ids;
  if (text.includes("light") || text.includes("dark") || text.includes("overexpos")) {
    ids.add("lighting");
  }
  if (text.includes("frame") || text.includes("crop")) {
    ids.add("framing");
  }
  if (text.includes("face the camera") || text.includes("tilted") || text.includes("turned")) {
    ids.add("facing");
  }
  if (text.includes("no face") || text.includes("more than one face") || text.includes("obscur")) {
    ids.add("facing");
    ids.add("clear");
    ids.add("framing");
  }
  if (text.includes("expression") || text.includes("smile") || text.includes("mouth")) {
    ids.add("expression");
  }
  if (text.includes("close") || text.includes("far") || text.includes("arm")) {
    ids.add("distance");
  }
  if (text.includes("too small")) {
    GUIDANCE_ITEMS.forEach((item) => ids.add(item.id));
  }
  return ids;
}

function reconcileChecks(
  status: ValidationChecklistStatus,
  checks: GuidelineCheck[] | null | undefined,
  rejectionReason: string | null | undefined,
): GuidelineCheck[] | null {
  if (!checks?.length) return checks ?? null;
  if (status !== "rejected") return checks;

  const implied = failedIdsFromReason(rejectionReason);
  const anyFailed = checks.some((check) => !check.passed);

  // Trust explicit per-item failures from the API.
  if (anyFailed) {
    if (implied.size === 0) return checks;
    return checks.map((check) =>
      !check.passed || !implied.has(check.id)
        ? check
        : { ...check, passed: false, message: rejectionReason ?? check.message },
    );
  }

  // Inconsistent: overall reject but every item marked passed — force the
  // items implied by the rejection summary when we can map them.
  if (implied.size === 0) return checks;
  return checks.map((check) =>
    implied.has(check.id)
      ? { ...check, passed: false, message: rejectionReason ?? check.message }
      : check,
  );
}

function itemState(
  status: ValidationChecklistStatus,
  itemId: string,
  checks: GuidelineCheck[] | null | undefined,
): ItemVisualState {
  if (status === "checking") return "checking";
  if (status === "guidance") return "idle";

  const match = checks?.find((check) => check.id === itemId);
  if (match) return match.passed ? "passed" : "failed";

  // Fallback when the API returned an overall status without per-item rows.
  if (status === "valid") return "passed";
  if (status === "rejected") return "failed";
  return "idle";
}

function StatusIcon({ status }: { status: ValidationChecklistStatus }) {
  if (status === "valid") {
    return (
      <span className="text-success" aria-hidden>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
          <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="1.5" />
          <path
            d="M7.5 12.5l3 3 6-6.5"
            stroke="currentColor"
            strokeWidth="1.75"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
    );
  }

  if (status === "rejected") {
    return (
      <span className="text-danger" aria-hidden>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
          <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="1.5" />
          <path d="M8 8l8 8M16 8l-8 8" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
        </svg>
      </span>
    );
  }

  return null;
}

const MARKER_BASE =
  "inline-grid place-items-center w-8 h-8 max-[480px]:w-7 max-[480px]:h-7 rounded-full border bg-canvas font-mono text-[0.7rem] max-[480px]:text-[0.65rem] tracking-[0.04em] text-slate shrink-0";

function ItemMarker({ index, state }: { index: number; state: ItemVisualState }) {
  if (state === "passed") {
    return (
      <span
        className={`${MARKER_BASE} border-[color-mix(in_srgb,var(--color-success)_55%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-success)_12%,var(--color-canvas))] text-success`}
        aria-hidden
      >
        <svg viewBox="0 0 20 20" width="14" height="14" fill="none">
          <path
            d="M4.5 10.5l3.2 3.2 7.8-8"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
    );
  }

  if (state === "failed") {
    return (
      <span
        className={`${MARKER_BASE} border-[color-mix(in_srgb,var(--color-danger)_55%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-danger)_10%,var(--color-canvas))] text-danger`}
        aria-hidden
      >
        <svg viewBox="0 0 20 20" width="14" height="14" fill="none">
          <path d="M6 6l8 8M14 6l-8 8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      </span>
    );
  }

  if (state === "checking") {
    return (
      <span
        className={`${MARKER_BASE} border-[color-mix(in_srgb,var(--color-bloom)_45%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-bloom)_8%,var(--color-canvas))] animate-[photo-guidelines-pulse_1.2s_ease-in-out_infinite]`}
        aria-hidden
      />
    );
  }

  return (
    <span className={`${MARKER_BASE} border-[color-mix(in_srgb,var(--color-mist)_60%,var(--color-slate))]`} aria-hidden>
      {String(index + 1).padStart(2, "0")}
    </span>
  );
}

export function ValidationChecklist({
  status,
  rejectionReason,
  checks,
}: ValidationChecklistProps) {
  const showOutcome = status === "checking" || status === "valid" || status === "rejected";
  const resolvedChecks = reconcileChecks(status, checks, rejectionReason);
  const checkById = new Map((resolvedChecks ?? []).map((check) => [check.id, check]));

  return (
    <aside
      className="flex flex-col gap-lg p-lg max-[480px]:p-md rounded-md border border-[color-mix(in_srgb,var(--color-mist)_75%,var(--color-slate))] bg-[color-mix(in_srgb,var(--color-canvas)_92%,var(--color-mist))]"
      aria-label="Photo guidelines"
    >
      <header className="flex flex-col gap-sm pb-md border-b border-[color-mix(in_srgb,var(--color-mist)_85%,var(--color-slate))]">
        <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
          Photo guidelines
        </span>
        <h2 className="m-0 text-[1.125rem] font-[650] tracking-[-0.01em] text-ink leading-[1.3]">
          Match these for an accurate analysis
        </h2>
        <p className="m-0 text-sm text-slate leading-[1.5]">
          We check each item when you submit — use this list the same way a studio facial
          analysis would brief you before the shot.
        </p>
      </header>

      {showOutcome && (
        <div
          className={[
            "flex items-start gap-md p-md rounded-sm",
            status === "checking" ? "bg-[color-mix(in_srgb,var(--color-mist)_65%,white)]" : "",
            status === "valid"
              ? "bg-[color-mix(in_srgb,var(--color-success)_10%,var(--color-canvas))] border border-[color-mix(in_srgb,var(--color-success)_35%,var(--color-mist))] text-success"
              : "",
            status === "rejected"
              ? "bg-[color-mix(in_srgb,var(--color-danger)_8%,var(--color-canvas))] border border-[color-mix(in_srgb,var(--color-danger)_40%,var(--color-mist))] text-danger"
              : "",
          ]
            .filter(Boolean)
            .join(" ")}
          role={status === "rejected" ? "alert" : status === "valid" ? "status" : undefined}
        >
          {status === "checking" && <LoadingSpinner message="Checking your photo against the guidelines..." />}
          {status === "valid" && (
            <>
              <StatusIcon status="valid" />
              <div>
                <p className="m-0 mb-xs text-sm font-[650] text-ink">Photo looks good</p>
                <p className="m-0 text-sm leading-[1.45] text-ink">
                  Every guideline passed. You can continue to analysis.
                </p>
              </div>
            </>
          )}
          {status === "rejected" && (
            <>
              <StatusIcon status="rejected" />
              <div>
                <p className="m-0 mb-xs text-sm font-[650] text-ink">This photo could not be used</p>
                <p className="m-0 text-sm leading-[1.45] text-ink">
                  {rejectionReason ?? "Please try another photo that matches the guidelines."}
                </p>
              </div>
            </>
          )}
        </div>
      )}

      <ol className="list-none flex flex-col gap-sm m-0 p-0">
        {GUIDANCE_ITEMS.map((item, index) => {
          const state = itemState(status, item.id, resolvedChecks);
          const failureMessage = checkById.get(item.id)?.message;
          return (
            <li
              key={item.id}
              className={[
                "grid grid-cols-[2rem_minmax(0,1fr)] max-[480px]:grid-cols-[1.75rem_minmax(0,1fr)] gap-md max-[480px]:gap-sm items-start pt-sm pr-sm pb-sm rounded-sm transition-colors",
                state === "checking" ? "animate-[photo-guidelines-pulse_1.6s_ease-in-out_infinite]" : "",
              ]
                .filter(Boolean)
                .join(" ")}
            >
              <ItemMarker index={index} state={state} />
              <div className="flex flex-col gap-0.5 min-w-0 pt-[0.2rem]">
                <span className="text-sm font-semibold text-ink leading-[1.35]">{item.title}</span>
                <span
                  className={[
                    "text-[0.8125rem] leading-[1.45]",
                    state === "failed" && failureMessage ? "text-danger" : "text-slate",
                  ].join(" ")}
                >
                  {state === "failed" && failureMessage ? failureMessage : item.detail}
                </span>
              </div>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}
