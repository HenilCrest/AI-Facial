// Component test for the dashboard route (TASK-11.2): renders the page
// heading and delegates the report list to ReportList.
import { render, screen, waitFor } from "@/test-utils";
import DashboardPage from "../page";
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

it("renders the dashboard heading, Start analysis action, and the report list", async () => {
  mockedReportService.listReports.mockResolvedValue({
    reports: [
      { id: "analysis-1", status: "completed", is_unlocked: true, created_at: "2026-07-27T10:17:00Z" },
    ],
    page: 1,
    page_size: 20,
    total: 1,
  });

  render(<DashboardPage />);

  expect(screen.getByRole("heading", { name: "Your reports" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Start analysis/i })).toHaveAttribute(
    "href",
    "/questionnaire",
  );
  await waitFor(() => expect(screen.getByText("Unlocked")).toBeInTheDocument());
});
