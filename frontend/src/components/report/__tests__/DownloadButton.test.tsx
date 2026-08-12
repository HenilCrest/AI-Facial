// Component tests for DownloadButton (TASK-10.10): the 202-generating state
// and the 200-ready state from GET /api/v1/reports/{id}/download (§8.13).
import { render, screen, waitFor } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { DownloadButton } from "../DownloadButton";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";

jest.mock("@/services/reportService", () => ({
  reportService: {
    getReport: jest.fn(),
    downloadReport: jest.fn(),
  },
  FEATURE_AREAS: [],
}));

const mockedService = reportService as jest.Mocked<typeof reportService>;

const createObjectURL = jest.fn(() => "blob:mock-url");
const revokeObjectURL = jest.fn();

beforeEach(() => {
  jest.clearAllMocks();
  URL.createObjectURL = createObjectURL;
  URL.revokeObjectURL = revokeObjectURL;
});

it("renders the initial call to action", () => {
  render(<DownloadButton facialAnalysisId="analysis-1" />);

  expect(screen.getByRole("button", { name: "Download PDF" })).toBeInTheDocument();
});

it("shows a downloading state immediately on click, before the request resolves", async () => {
  let resolveDownload: (value: { status: "ready"; blob: Blob }) => void;
  mockedService.downloadReport.mockReturnValue(
    new Promise((resolve) => {
      resolveDownload = resolve;
    }),
  );
  const user = userEvent.setup();

  render(<DownloadButton facialAnalysisId="analysis-1" />);
  await user.click(screen.getByRole("button", { name: "Download PDF" }));

  const button = screen.getByRole("button", { name: "Downloading..." });
  expect(button).toBeDisabled();

  resolveDownload!({ status: "ready", blob: new Blob(["%PDF"]) });
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Download PDF" })).not.toBeDisabled(),
  );
  expect(createObjectURL).toHaveBeenCalled();
});

it("shows a generating state while the PDF is still pending, then downloads once ready", async () => {
  mockedService.downloadReport
    .mockResolvedValueOnce({ status: "pending" })
    .mockResolvedValueOnce({ status: "ready", blob: new Blob(["%PDF"]) });
  const user = userEvent.setup();

  render(<DownloadButton facialAnalysisId="analysis-1" />);
  await user.click(screen.getByRole("button", { name: "Download PDF" }));

  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Generating your PDF..." })).toBeDisabled(),
  );

  // The component retries after a fixed real-time delay (RETRY_DELAY_MS) —
  // give this assertion enough room to observe the second poll actually fire.
  await waitFor(() => expect(mockedService.downloadReport).toHaveBeenCalledTimes(2), {
    timeout: 4000,
  });
  await waitFor(() => expect(createObjectURL).toHaveBeenCalled());
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Download PDF" })).not.toBeDisabled(),
  );
  expect(revokeObjectURL).toHaveBeenCalledWith("blob:mock-url");
}, 10000);

it("shows a retryable error message when the download request fails", async () => {
  mockedService.downloadReport.mockRejectedValue(
    new ApiError("This report has not been unlocked yet.", 403),
  );
  const user = userEvent.setup();

  render(<DownloadButton facialAnalysisId="analysis-1" />);
  await user.click(screen.getByRole("button", { name: "Download PDF" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "This report has not been unlocked yet.",
  );
});
