import { formatPoseRejectionReason } from "../formatPoseRejectionReason";

describe("formatPoseRejectionReason", () => {
  it("returns a fallback for empty reasons", () => {
    expect(formatPoseRejectionReason(null)).toMatch(/could not be used/i);
    expect(formatPoseRejectionReason("")).toMatch(/could not be used/i);
  });

  it("maps storage_error to a retry-friendly message", () => {
    expect(formatPoseRejectionReason("storage_error")).toMatch(/couldn't save/i);
  });

  it("maps comma-joined legacy check codes", () => {
    expect(formatPoseRejectionReason("obstruction, face_identity_consistent")).toMatch(
      /obstructing/i,
    );
  });

  it("passes through already-human messages", () => {
    const message = "This photo didn't pass our checks. Please follow the guidance below.";
    expect(formatPoseRejectionReason(message)).toBe(message);
  });
});
