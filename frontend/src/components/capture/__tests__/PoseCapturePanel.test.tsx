// Component tests for PoseCapturePanel (P2-UI-003/004/005/006/007):
// guidance copy, file-upload submission, rejection guidance display, and
// replace/remove controls.
import { render, screen, waitFor, fireEvent } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { PoseCapturePanel } from "../PoseCapturePanel";
import { captureService } from "@/services/captureService";
import { ApiError } from "@/services/apiClient";
import type { PoseSlotProgress } from "@/services/captureService";

jest.mock("@/services/captureService", () => ({
  captureService: {
    submitPose: jest.fn(),
    getPoseDetail: jest.fn(),
    removePose: jest.fn(),
  },
}));

const mockedCaptureService = captureService as jest.Mocked<typeof captureService>;

function pendingSlot(overrides: Partial<PoseSlotProgress> = {}): PoseSlotProgress {
  return { status: "PENDING", capture_source: null, rejection_reason: null, validated_at: null, ...overrides };
}

beforeAll(() => {
  URL.createObjectURL = jest.fn(() => "blob:mock-preview-url");
  URL.revokeObjectURL = jest.fn();
});

beforeEach(() => {
  jest.clearAllMocks();
});

function makeFile(name = "front.jpg"): File {
  return new File(["fake-bytes"], name, { type: "image/jpeg" });
}

it("shows pose-specific guidance and an upload/camera choice for a pending slot", () => {
  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot()}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  expect(screen.getByText(/face the camera straight on/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Upload a photo" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Take a photo" })).toBeInTheDocument();
});

it("submits a picked file via the capture_source=upload contract and reports the change", async () => {
  const onChanged = jest.fn();
  mockedCaptureService.submitPose.mockResolvedValue({
    capture_set_id: "c1",
    pose_type: "FRONT_FACE",
    status: "VALIDATING",
    capture_source: "upload",
  });
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot()}
      frozen={false}
      onChanged={onChanged}
    />,
  );

  const file = makeFile();
  await user.upload(screen.getByLabelText("Select a photo for Front Face"), file);
  await user.click(await screen.findByRole("button", { name: "Submit" }));

  await waitFor(() =>
    expect(mockedCaptureService.submitPose).toHaveBeenCalledWith("c1", "FRONT_FACE", file, "upload"),
  );
  await waitFor(() => expect(onChanged).toHaveBeenCalled());
});

it("shows rejection reason and actionable guidance for a rejected slot", async () => {
  mockedCaptureService.getPoseDetail.mockResolvedValue({
    pose_type: "LEFT_PROFILE",
    status: "REJECTED",
    capture_source: "camera",
    rejection_reason: "Image does not match the Left Profile pose.",
    validation: null,
    user_guidance: ["Turn your head further to the side so your ear is fully visible."],
    validated_at: "2026-08-06T00:00:00Z",
  });

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="LEFT_PROFILE"
      slot={pendingSlot({ status: "REJECTED", rejection_reason: "Image does not match the Left Profile pose." })}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  expect(await screen.findByText("Image does not match the Left Profile pose.")).toBeInTheDocument();
  expect(
    await screen.findByText("Turn your head further to the side so your ear is fully visible."),
  ).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
});

it("removes a valid slot via the Remove control", async () => {
  const onChanged = jest.fn();
  mockedCaptureService.removePose.mockResolvedValue({
    capture_set_id: "c1",
    pose_type: "SMILE",
    status: "PENDING",
  });
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="SMILE"
      slot={pendingSlot({ status: "VALID", capture_source: "upload" })}
      frozen={false}
      onChanged={onChanged}
    />,
  );

  await user.click(await screen.findByRole("button", { name: "Remove" }));

  await waitFor(() => expect(mockedCaptureService.removePose).toHaveBeenCalledWith("c1", "SMILE"));
  await waitFor(() => expect(onChanged).toHaveBeenCalled());
});

it("hides mutation controls and shows a locked message once frozen", () => {
  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot({ status: "VALID" })}
      frozen={true}
      onChanged={jest.fn()}
    />,
  );

  expect(screen.getByText(/locked for the analysis in progress/i)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Replace/i })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Remove" })).not.toBeInTheDocument();
});

// --- P2-QA-005 coverage sweep additions --------------------------------

it("re-opens the editor from a valid slot via Replace, and Cancel closes it again", async () => {
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="SMILE"
      slot={pendingSlot({ status: "VALID", capture_source: "upload" })}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  await user.click(screen.getByRole("button", { name: /Replace/i }));
  expect(screen.getByRole("button", { name: "Upload a photo" })).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.getByText(/this pose looks good/i)).toBeInTheDocument();
});

it("accepts a dropped file into the upload dropzone", async () => {
  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot()}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  const file = makeFile("dropped.jpg");
  const dropzone = screen.getByText(/drop a photo here/i).closest('[role="button"]')!;
  fireEvent.drop(dropzone, { dataTransfer: { files: [file] } });

  expect(await screen.findByAltText(/preview for front face/i)).toBeInTheDocument();
});

it("shows the API error message when submission fails, without closing the editor", async () => {
  mockedCaptureService.submitPose.mockRejectedValue(new ApiError("Face not detected in this photo.", 422));
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot()}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  await user.upload(screen.getByLabelText("Select a photo for Front Face"), makeFile());
  await user.click(await screen.findByRole("button", { name: "Submit" }));

  expect(await screen.findByText("Face not detected in this photo.")).toBeInTheDocument();
  // Editor stays open with the same preview so the user can retry or retake.
  expect(screen.getByRole("button", { name: "Retake" })).toBeInTheDocument();
});

it("shows a generic error when removal fails for a non-API reason", async () => {
  mockedCaptureService.removePose.mockRejectedValue(new Error("network down"));
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="SMILE"
      slot={pendingSlot({ status: "VALID", capture_source: "upload" })}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  await user.click(screen.getByRole("button", { name: "Remove" }));

  expect(
    await screen.findByText("Unable to remove this photo. Please try again."),
  ).toBeInTheDocument();
});

it("silently clears guidance when the rejection-detail fetch fails", async () => {
  mockedCaptureService.getPoseDetail.mockRejectedValue(new Error("network down"));

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="LEFT_PROFILE"
      slot={pendingSlot({ status: "REJECTED", rejection_reason: "Rejected." })}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  expect(await screen.findByText("Rejected.")).toBeInTheDocument();
  // No guidance list rendered — the fetch failure degraded gracefully.
  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});

it("switches to camera mode, starts the stream, and offers a Capture control", async () => {
  const getUserMedia = jest.fn().mockResolvedValue({
    getTracks: () => [{ stop: jest.fn() }],
  });
  Object.defineProperty(navigator, "mediaDevices", {
    value: { getUserMedia },
    configurable: true,
  });
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot()}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  await user.click(screen.getByRole("button", { name: "Take a photo" }));

  await waitFor(() =>
    expect(getUserMedia).toHaveBeenCalledWith({ video: { facingMode: "user" }, audio: false }),
  );
  expect(await screen.findByRole("button", { name: "Capture" })).toBeInTheDocument();

  // Switching back to upload mode stops the active stream.
  await user.click(screen.getByRole("button", { name: "Upload a photo" }));
  expect(screen.queryByRole("button", { name: "Capture" })).not.toBeInTheDocument();
});

it("shows a permission error when the camera cannot be accessed", async () => {
  Object.defineProperty(navigator, "mediaDevices", {
    value: { getUserMedia: jest.fn().mockRejectedValue(new Error("Permission denied")) },
    configurable: true,
  });
  const user = userEvent.setup();

  render(
    <PoseCapturePanel
      captureSetId="c1"
      poseType="FRONT_FACE"
      slot={pendingSlot()}
      frozen={false}
      onChanged={jest.fn()}
    />,
  );

  await user.click(screen.getByRole("button", { name: "Take a photo" }));

  expect(
    await screen.findByText(/couldn't access your camera/i),
  ).toBeInTheDocument();
});
