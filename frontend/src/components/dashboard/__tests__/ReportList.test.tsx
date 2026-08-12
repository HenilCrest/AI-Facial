// Component tests for ReportList (TASK-11.2/11.3): loading, error/retry,
// empty state, a populated mixed locked/unlocked list, and pagination
// triggering a re-fetch for the next page.
import { render, screen, waitFor } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { ReportList } from "../ReportList";
import { ApiError } from "@/services/apiClient";
import { reportService } from "@/services/reportService";

jest.mock("@/services/reportService", () => {
  const actual = jest.requireActual("@/services/reportService");
  return {
    ...actual,
    reportService: {
      listReports: jest.fn(),
    },
  };
});

const mockedReportService = reportService as jest.Mocked<typeof reportService>;

beforeEach(() => {
  jest.clearAllMocks();
});

it("shows a loading state before the fetch resolves", () => {
  mockedReportService.listReports.mockReturnValue(new Promise(() => {}));

  render(<ReportList />);

  expect(screen.getByText(/loading your reports/i)).toBeInTheDocument();
});

it("shows a retryable error message on fetch failure", async () => {
  mockedReportService.listReports.mockRejectedValue(new ApiError("Unable to load.", 500));
  const user = userEvent.setup();

  render(<ReportList />);

  expect(await screen.findByText("Unable to load.")).toBeInTheDocument();

  mockedReportService.listReports.mockResolvedValue({
    reports: [],
    page: 1,
    page_size: 20,
    total: 0,
  });
  await user.click(screen.getByRole("button", { name: "Try again" }));

  await waitFor(() => expect(mockedReportService.listReports).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(screen.getByText(/haven't started/i)).toBeInTheDocument());
});

it("shows the empty state with a call-to-action when there are no reports", async () => {
  mockedReportService.listReports.mockResolvedValue({
    reports: [],
    page: 1,
    page_size: 20,
    total: 0,
  });

  render(<ReportList />);

  await waitFor(() => expect(screen.getByText(/haven't started/i)).toBeInTheDocument());
  expect(screen.getByRole("link", { name: /Start analysis/i })).toHaveAttribute(
    "href",
    "/questionnaire",
  );
});

it("renders a mixed locked/unlocked list and pagination", async () => {
  mockedReportService.listReports.mockResolvedValue({
    reports: [
      { id: "analysis-1", status: "completed", is_unlocked: true, created_at: "2026-07-27T10:17:00Z" },
      { id: "analysis-2", status: "completed", is_unlocked: false, created_at: "2026-07-20T09:00:00Z" },
    ],
    page: 1,
    page_size: 1,
    total: 2,
    unlocked_count: 1,
    locked_count: 1,
  });

  render(<ReportList />);

  await waitFor(() => expect(screen.getByText("Unlocked")).toBeInTheDocument());
  expect(screen.getByText("Locked")).toBeInTheDocument();
  expect(screen.getByLabelText("Report summary")).toBeInTheDocument();
  expect(screen.getByText("Total reports")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /View report/i })).toHaveAttribute(
    "href",
    "/reports/analysis-1",
  );
  expect(screen.getByRole("link", { name: /Complete payment/i })).toHaveAttribute(
    "href",
    "/reports/analysis-2",
  );
  expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
});

it("renders both legacy and phase2 rows from the same list without error", async () => {
  // P2-DASH-002: mixed legacy/Phase 2 list, single GET /reports call.
  mockedReportService.listReports.mockResolvedValue({
    reports: [
      {
        id: "analysis-phase2",
        status: "completed",
        is_unlocked: true,
        created_at: "2026-08-05T10:20:00Z",
        capture_model: "phase2",
        overall_score: 74,
        before_after_available: true,
      },
      {
        id: "analysis-legacy",
        status: "completed",
        is_unlocked: true,
        created_at: "2026-06-01T09:00:00Z",
        capture_model: "legacy",
        overall_score: null,
        before_after_available: false,
      },
    ],
    page: 1,
    page_size: 20,
    total: 2,
    unlocked_count: 2,
    locked_count: 0,
  });

  render(<ReportList />);

  await waitFor(() => expect(screen.getByText("7-Pose")).toBeInTheDocument());
  expect(screen.getAllByText("Unlocked")).toHaveLength(2);
  expect(screen.getAllByRole("link", { name: /View report/i })).toHaveLength(2);
});

it("re-fetches the next page when pagination is used", async () => {
  const user = userEvent.setup();
  mockedReportService.listReports.mockResolvedValue({
    reports: [
      { id: "analysis-1", status: "completed", is_unlocked: true, created_at: "2026-07-27T10:17:00Z" },
    ],
    page: 1,
    page_size: 1,
    total: 2,
  });

  render(<ReportList />);

  await waitFor(() => expect(screen.getByText("Page 1 of 2")).toBeInTheDocument());

  mockedReportService.listReports.mockResolvedValue({
    reports: [
      { id: "analysis-2", status: "completed", is_unlocked: false, created_at: "2026-07-20T09:00:00Z" },
    ],
    page: 2,
    page_size: 1,
    total: 2,
  });

  await user.click(screen.getByRole("button", { name: "Next" }));

  await waitFor(() => expect(mockedReportService.listReports).toHaveBeenCalledWith(2, 20));
  await waitFor(() => expect(screen.getByText("Page 2 of 2")).toBeInTheDocument());
});
