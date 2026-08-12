// Component tests for the seven-pose capture route (P2-UI tasks, Phase 3;
// P2-QA-005 coverage sweep). `CapturePoseGrid` itself is exercised in its
// own test file, so it is mocked here to isolate this page's own
// responsibilities: resolving/creating the capture set, carrying
// `responseId` forward via query string + localStorage, and the
// loading/error states around that resolution.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CapturePage from "../page";
import { captureService } from "@/services/captureService";
import { ApiError } from "@/services/apiClient";

let searchParams = new URLSearchParams();
jest.mock("next/navigation", () => ({
  useSearchParams: () => searchParams,
}));

jest.mock("@/services/captureService", () => ({
  captureService: {
    createOrResumeCaptureSet: jest.fn(),
  },
}));

jest.mock("@/components/capture/CapturePoseGrid", () => ({
  CapturePoseGrid: ({
    captureSetId,
    questionnaireResponseId,
  }: {
    captureSetId: string;
    questionnaireResponseId: string | null;
  }) => (
    <div data-testid="capture-pose-grid">
      {captureSetId} / {questionnaireResponseId ?? "no-response-id"}
    </div>
  ),
}));

const mockedService = captureService as jest.Mocked<typeof captureService>;

beforeEach(() => {
  jest.resetAllMocks();
  window.localStorage.clear();
  searchParams = new URLSearchParams();
});

it("shows a loading state, then the pose grid once the capture set resolves", async () => {
  mockedService.createOrResumeCaptureSet.mockResolvedValue({
    id: "set-1",
    status: "in_progress",
    poses_completed: 0,
    poses_total: 7,
    created_at: "2026-08-07T00:00:00Z",
  });

  render(<CapturePage />);

  expect(screen.getByText(/setting up your capture/i)).toBeInTheDocument();

  await waitFor(() => expect(screen.getByTestId("capture-pose-grid")).toBeInTheDocument());
  expect(screen.getByTestId("capture-pose-grid")).toHaveTextContent("set-1 / no-response-id");
});

it("carries a responseId from the query string forward and persists it for the capture set", async () => {
  searchParams = new URLSearchParams({ responseId: "resp-42" });
  mockedService.createOrResumeCaptureSet.mockResolvedValue({
    id: "set-2",
    status: "in_progress",
    poses_completed: 0,
    poses_total: 7,
    created_at: "2026-08-07T00:00:00Z",
  });

  render(<CapturePage />);

  await waitFor(() => expect(screen.getByTestId("capture-pose-grid")).toHaveTextContent("set-2 / resp-42"));
  expect(window.localStorage.getItem("phase2-capture-response-id:set-2")).toBe("resp-42");
});

it("falls back to a previously stored responseId when the query string carries none", async () => {
  mockedService.createOrResumeCaptureSet.mockResolvedValue({
    id: "set-3",
    status: "in_progress",
    poses_completed: 2,
    poses_total: 7,
    created_at: "2026-08-07T00:00:00Z",
  });
  window.localStorage.setItem("phase2-capture-response-id:set-3", "resp-stored");

  render(<CapturePage />);

  await waitFor(() =>
    expect(screen.getByTestId("capture-pose-grid")).toHaveTextContent("set-3 / resp-stored"),
  );
});

it("shows an API error message and retries the setup on demand", async () => {
  mockedService.createOrResumeCaptureSet
    .mockRejectedValueOnce(new ApiError("Unable to reach the capture service.", 500))
    .mockResolvedValueOnce({
      id: "set-4",
      status: "in_progress",
      poses_completed: 0,
      poses_total: 7,
      created_at: "2026-08-07T00:00:00Z",
    });

  render(<CapturePage />);

  await waitFor(() =>
    expect(screen.getByText("Unable to reach the capture service.")).toBeInTheDocument(),
  );

  await userEvent.click(screen.getByRole("button", { name: /try again/i }));

  await waitFor(() => expect(screen.getByTestId("capture-pose-grid")).toBeInTheDocument());
  expect(mockedService.createOrResumeCaptureSet).toHaveBeenCalledTimes(2);
});

it("falls back to a generic message for a non-API failure", async () => {
  mockedService.createOrResumeCaptureSet.mockRejectedValue(new Error("network down"));

  render(<CapturePage />);

  await waitFor(() =>
    expect(screen.getByText("Unable to start your photo capture.")).toBeInTheDocument(),
  );
});
