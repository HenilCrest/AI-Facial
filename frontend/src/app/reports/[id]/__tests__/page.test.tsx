// Component tests for the report view route (TASK-10.9): loading, error/retry,
// and successful locked/unlocked renders of GET /api/v1/reports/{id} (§8.12).
import { render, screen, waitFor } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import ReportPage from "../page";
import { ApiError } from "@/services/apiClient";
import { paymentService } from "@/services/paymentService";
import { reportService } from "@/services/reportService";

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "analysis-1" }),
}));

jest.mock("@/services/reportService", () => {
  const actual = jest.requireActual("@/services/reportService");
  return {
    ...actual,
    reportService: {
      getReport: jest.fn(),
      downloadReport: jest.fn(),
      getReportPhoto: jest.fn(),
      getFeaturePhoto: jest.fn(),
    },
  };
});

jest.mock("@/services/paymentService", () => ({
  paymentService: {
    createCheckout: jest.fn(),
    getStatus: jest.fn(),
  },
}));

const mockedReportService = reportService as jest.Mocked<typeof reportService>;

beforeEach(() => {
  jest.clearAllMocks();
  mockedReportService.downloadReport.mockReturnValue(new Promise(() => {}));
  mockedReportService.getReportPhoto.mockReturnValue(new Promise(() => {}));
  mockedReportService.getFeaturePhoto.mockReturnValue(new Promise(() => {}));
});

it("shows a loading state before the fetch resolves", () => {
  mockedReportService.getReport.mockReturnValue(new Promise(() => {}));

  render(<ReportPage />);

  expect(screen.getByText(/loading your report/i)).toBeInTheDocument();
});

it("renders the locked-state prompt once fetched", async () => {
  mockedReportService.getReport.mockResolvedValue({
    id: "analysis-1",
    is_unlocked: false,
    analysis_content: null,
  });

  render(<ReportPage />);

  await waitFor(() => expect(screen.getByText(/ready to unlock/i)).toBeInTheDocument());
});

it("renders the full report once unlocked", async () => {
  mockedReportService.getReport.mockResolvedValue({
    id: "analysis-1",
    is_unlocked: true,
    schema_version: "1.0",
    analysis_content: { hair: { summary: "Hair summary." } },
  });

  render(<ReportPage />);

  await waitFor(() => expect(screen.getByText("Hair summary.")).toBeInTheDocument());
});

it("shows a retryable error message on fetch failure", async () => {
  mockedReportService.getReport.mockRejectedValue(new ApiError("No report was found.", 404));
  const user = userEvent.setup();

  render(<ReportPage />);

  expect(await screen.findByText("No report was found.")).toBeInTheDocument();

  mockedReportService.getReport.mockResolvedValue({
    id: "analysis-1",
    is_unlocked: false,
    analysis_content: null,
  });
  await user.click(screen.getByRole("button", { name: "Try again" }));

  await waitFor(() => expect(mockedReportService.getReport).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(screen.getByText(/ready to unlock/i)).toBeInTheDocument());
});
