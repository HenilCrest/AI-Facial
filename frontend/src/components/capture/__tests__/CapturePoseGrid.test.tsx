// Component tests for CapturePoseGrid (P2-UI-001/002/009/010): all seven
// slots render, progress reflects the server-derived count, slot selection
// is unordered, Start Analysis is gated on `can_start_analysis`, and the
// post-freeze state shows immutable messaging.
import { render, screen, waitFor } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { CapturePoseGrid } from "../CapturePoseGrid";
import { POSE_TYPES } from "@/config/poses";
import { analysisService } from "@/services/analysisService";
import { captureService } from "@/services/captureService";
import type { CaptureSetProgress } from "@/services/captureService";

const push = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

jest.mock("@/services/captureService", () => ({
  captureService: {
    getCaptureSet: jest.fn(),
    getPoseDetail: jest.fn(),
    submitPose: jest.fn(),
    removePose: jest.fn(),
  },
}));

jest.mock("@/services/analysisService", () => ({
  analysisService: {
    createAnalysisFromCaptureSet: jest.fn(),
  },
}));

const mockedCaptureService = captureService as jest.Mocked<typeof captureService>;
const mockedAnalysisService = analysisService as jest.Mocked<typeof analysisService>;

function buildCaptureSet(overrides: Partial<CaptureSetProgress> = {}): CaptureSetProgress {
  const poses = Object.fromEntries(
    POSE_TYPES.map((poseType) => [
      poseType,
      { status: "PENDING", capture_source: null, rejection_reason: null, validated_at: null },
    ]),
  ) as CaptureSetProgress["poses"];

  return {
    id: "c1",
    status: "in_progress",
    poses_completed: 0,
    poses_total: 7,
    can_start_analysis: false,
    poses,
    ...overrides,
  };
}

beforeEach(() => {
  jest.clearAllMocks();
});

it("renders exactly seven pose slots with the confirmed labels", async () => {
  mockedCaptureService.getCaptureSet.mockResolvedValue(buildCaptureSet());

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId="q1" />);

  for (const label of [
    "Front Face",
    "Left Profile",
    "Right Profile",
    "Left 45°",
    "Right 45°",
    "Smile",
    "Top of Head",
  ]) {
    expect(
      await screen.findByRole("button", { name: new RegExp(`^${label}`) }),
    ).toBeInTheDocument();
  }
});

it("shows server-derived N/7 progress", async () => {
  mockedCaptureService.getCaptureSet.mockResolvedValue(buildCaptureSet({ poses_completed: 3 }));

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId="q1" />);

  expect(await screen.findByText("3/7 poses completed")).toBeInTheDocument();
});

it("allows selecting any incomplete slot regardless of order", async () => {
  const user = userEvent.setup();
  mockedCaptureService.getCaptureSet.mockResolvedValue(buildCaptureSet());

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId="q1" />);

  const smileTile = await screen.findByRole("button", { name: /^Smile/ });
  await user.click(smileTile);

  expect(screen.getByRole("heading", { name: "Smile" })).toBeInTheDocument();
});

it("disables Start Analysis until all seven poses are valid", async () => {
  mockedCaptureService.getCaptureSet.mockResolvedValue(
    buildCaptureSet({ can_start_analysis: false }),
  );

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId="q1" />);

  expect(await screen.findByRole("button", { name: "Start analysis" })).toBeDisabled();
});

it("starts the analysis and navigates to the polling page once eligible", async () => {
  const user = userEvent.setup();
  mockedCaptureService.getCaptureSet.mockResolvedValue(
    buildCaptureSet({ can_start_analysis: true, poses_completed: 7 }),
  );
  mockedAnalysisService.createAnalysisFromCaptureSet.mockResolvedValue({
    id: "a1",
    status: "pending",
    created_at: "2026-08-06T00:00:00Z",
  });

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId="q1" />);

  const startButton = await screen.findByRole("button", { name: "Start analysis" });
  expect(startButton).toBeEnabled();
  await user.click(startButton);

  await waitFor(() =>
    expect(mockedAnalysisService.createAnalysisFromCaptureSet).toHaveBeenCalledWith("q1", "c1"),
  );
  await waitFor(() => expect(push).toHaveBeenCalledWith("/analysis/a1"));
});

it("shows immutable messaging and relabels the button once the capture set is frozen", async () => {
  mockedCaptureService.getCaptureSet.mockResolvedValue(
    buildCaptureSet({ status: "frozen", can_start_analysis: true, poses_completed: 7 }),
  );

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId="q1" />);

  expect(await screen.findByText(/locked in for the analysis you started/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Continue to analysis" })).toBeInTheDocument();
});

it("prompts to restart from the dashboard when no questionnaire response id is known", async () => {
  mockedCaptureService.getCaptureSet.mockResolvedValue(
    buildCaptureSet({ can_start_analysis: true, poses_completed: 7 }),
  );

  render(<CapturePoseGrid captureSetId="c1" questionnaireResponseId={null} />);

  expect(await screen.findByText(/start again from your dashboard/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Start analysis" })).toBeDisabled();
});
