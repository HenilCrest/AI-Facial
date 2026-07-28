// Upload validation checklist UI (TASK-7.8): lighting/angle guidance shown
// before a photo is picked, and the post-upload validation outcome once
// UploadForm resolves it — matches the "guided validation" journey step
// (PROJECT_OVERVIEW.md §7).
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";

export type ValidationChecklistStatus = "guidance" | "checking" | "valid" | "rejected";

export interface ValidationChecklistProps {
  status: ValidationChecklistStatus;
  rejectionReason?: string | null;
}

const GUIDANCE_ITEMS = [
  "Face the camera directly, in good, even lighting",
  "Keep your full face in frame, without sunglasses or hats",
  "Use a plain, uncluttered background if possible",
];

export function ValidationChecklist({ status, rejectionReason }: ValidationChecklistProps) {
  if (status === "checking") {
    return <LoadingSpinner message="Checking your photo..." />;
  }

  if (status === "valid") {
    return (
      <p className="validation-checklist validation-checklist--valid" role="status">
        Photo looks good.
      </p>
    );
  }

  if (status === "rejected") {
    return (
      <p className="validation-checklist validation-checklist--rejected" role="alert">
        {rejectionReason ?? "This photo could not be used. Please try another."}
      </p>
    );
  }

  return (
    <ul className="validation-checklist validation-checklist--guidance">
      {GUIDANCE_ITEMS.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}
