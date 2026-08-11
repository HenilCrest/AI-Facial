// Component tests for ContinueCaptureCard (P2-UI-009): hidden with no
// active capture, shown with current N/7 progress and a link to /capture
// when one exists.
import { render, screen, waitFor } from "@/test-utils";
import { ContinueCaptureCard } from "../ContinueCaptureCard";
import { captureService } from "@/services/captureService";

jest.mock("@/services/captureService", () => ({
  captureService: {
    getActiveCaptureSet: jest.fn(),
  },
}));

const mockedCaptureService = captureService as jest.Mocked<typeof captureService>;

beforeEach(() => {
  jest.clearAllMocks();
});

it("renders nothing when there is no active capture set", async () => {
  mockedCaptureService.getActiveCaptureSet.mockResolvedValue(null);

  render(<ContinueCaptureCard />);

  await waitFor(() => expect(mockedCaptureService.getActiveCaptureSet).toHaveBeenCalled());
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it("renders nothing when the lookup fails", async () => {
  mockedCaptureService.getActiveCaptureSet.mockRejectedValue(new Error("network error"));

  render(<ContinueCaptureCard />);

  await waitFor(() => expect(mockedCaptureService.getActiveCaptureSet).toHaveBeenCalled());
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it("shows a Continue Analysis card with current progress when a set is in progress", async () => {
  mockedCaptureService.getActiveCaptureSet.mockResolvedValue({
    id: "c1",
    status: "in_progress",
    poses_completed: 4,
    poses_total: 7,
    can_start_analysis: false,
    poses: {} as never,
  });

  render(<ContinueCaptureCard />);

  expect(await screen.findByText("Continue your photo capture")).toBeInTheDocument();
  expect(screen.getByText("4/7 poses completed")).toBeInTheDocument();
  expect(screen.getByRole("link")).toHaveAttribute("href", "/capture");
});
