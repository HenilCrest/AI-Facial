// Maps API rejection_reason values (including legacy snake_case codes and
// comma-joined check names) into short, user-facing copy for the capture UI.
const KNOWN_REJECTION_MESSAGES: Record<string, string> = {
  storage_error:
    "We couldn't save this photo after it passed validation. Please try submitting the same photo again — you don't need to retake it.",
  pose_correctness: "This image doesn't clearly match the requested pose.",
  face_detected: "No face could be detected in this image.",
  single_usable_face: "More than one face was detected in this image.",
  sharpness: "This image is too blurry to analyze.",
  lighting: "This image's lighting isn't sufficient.",
  obstruction: "Something is obstructing your face in this image.",
  framing: "Your face isn't correctly framed in this image.",
  pose_specific_regions_visible: "A region required for this pose isn't clearly visible.",
  duplicate_photo: "This photo looks like it's already been used for another pose.",
  face_identity_consistent: "The face in this photo doesn't appear to match your other poses.",
};

const CODE_LIKE = /^[a-z][a-z0-9_]*(?:,\s*[a-z][a-z0-9_]*)*$/;

export function formatPoseRejectionReason(reason: string | null | undefined): string {
  const trimmed = reason?.trim();
  if (!trimmed) {
    return "This photo could not be used for this pose.";
  }

  const known = KNOWN_REJECTION_MESSAGES[trimmed];
  if (known) return known;

  // Legacy rows stored comma-joined internal check codes.
  if (CODE_LIKE.test(trimmed)) {
    const parts = trimmed.split(",").map((part) => part.trim());
    const mapped = parts
      .map((code) => KNOWN_REJECTION_MESSAGES[code])
      .filter((message): message is string => Boolean(message));
    if (mapped.length > 0) {
      return mapped.join(" ");
    }
    return "This photo didn't pass our checks. Please follow the guidance below and retake it.";
  }

  return trimmed;
}
