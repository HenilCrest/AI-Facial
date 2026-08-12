// Component tests for the report view route (TASK-10.9): loading, error/retry,
// and successful locked/unlocked renders of GET /api/v1/reports/{id} (§8.12).
import { act, render, screen, waitFor } from "@/test-utils";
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
  expect(screen.queryByRole("heading", { name: /facial analysis report/i })).not.toBeInTheDocument();
});

it("renders a back link to the dashboard once the report is ready", async () => {
  mockedReportService.getReport.mockResolvedValue({
    id: "analysis-1",
    is_unlocked: true,
    schema_version: "1.0",
    analysis_content: {
      hair: { summary: "Hair summary.", observations: "Detailed hair notes." },
      brows: { summary: "Brows.", observations: "Detailed brows." },
      eyes: { summary: "Eyes.", observations: "Detailed eyes." },
      nose: { summary: "Nose.", observations: "Detailed nose." },
      cheeks: { summary: "Cheeks.", observations: "Detailed cheeks." },
      jaw: { summary: "Jaw.", observations: "Detailed jaw." },
    },
  });
  mockedReportService.downloadReport.mockResolvedValue({ status: "pending" });

  render(<ReportPage />);

  await waitFor(() =>
    expect(screen.getByRole("link", { name: /back to dashboard/i })).toHaveAttribute(
      "href",
      "/dashboard",
    ),
  );
});

it("shows a confirming-payment state (not the raw unlock CTA) on the first locked fetch", async () => {
  // See the "keeps polling while locked..." test below for why: a webhook
  // still in flight is far more likely than a genuinely unpaid report.
  mockedReportService.getReport.mockResolvedValue({
    id: "analysis-1",
    is_unlocked: false,
    analysis_content: null,
  });

  render(<ReportPage />);

  await waitFor(() => expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument());
  expect(screen.queryByText(/ready to unlock/i)).not.toBeInTheDocument();
});

it("renders the full report once unlocked", async () => {
  mockedReportService.getReport.mockResolvedValue({
    id: "analysis-1",
    is_unlocked: true,
    schema_version: "1.0",
    // Include enough enriched fields that the detail-poll effect does not
    // arm a long-lived interval (prefetch already finished).
    analysis_content: {
      hair: { summary: "Hair summary.", observations: "Detailed hair notes." },
      brows: { summary: "Brows.", observations: "Detailed brows." },
      eyes: { summary: "Eyes.", observations: "Detailed eyes." },
      nose: { summary: "Nose.", observations: "Detailed nose." },
      cheeks: { summary: "Cheeks.", observations: "Detailed cheeks." },
      jaw: { summary: "Jaw.", observations: "Detailed jaw." },
    },
  });
  mockedReportService.downloadReport.mockResolvedValue({ status: "pending" });

  render(<ReportPage />);

  await waitFor(() => expect(screen.getByText("Detailed hair notes.")).toBeInTheDocument());
  await waitFor(() => expect(mockedReportService.downloadReport).toHaveBeenCalled());
});

it("keeps polling while locked and shows the report once unlock catches up", async () => {
  // Regression test: the payment webhook can flip `is_unlocked` a moment
  // after this page's first fetch (e.g. a direct/stale link, or landing
  // here right as the webhook is processing) — previously the page fetched
  // exactly once and stayed on the locked prompt forever even after
  // payment succeeded, requiring a manual full reload.
  //
  // 2026-08-11 client-reported bug: the locked prompt (the "unlock/pay"
  // CTA) used to show unchanged during this background retry window, so a
  // user who had *just* paid would see a "make payment" prompt, sometimes
  // click it, and get an already-paid error from the backend — confusing,
  // since the payment really had succeeded and the page was just waiting
  // on the webhook. The first poll while still locked now shows a
  // "confirming payment" loading state instead of the raw unlock CTA.
  jest.useFakeTimers();
  try {
    mockedReportService.getReport
      .mockResolvedValueOnce({ id: "analysis-1", is_unlocked: false, analysis_content: null })
      .mockResolvedValueOnce({
        id: "analysis-1",
        is_unlocked: true,
        schema_version: "1.0",
        analysis_content: {
          hair: { summary: "Hair summary.", observations: "Detailed hair notes." },
          brows: { summary: "Brows.", observations: "Detailed brows." },
          eyes: { summary: "Eyes.", observations: "Detailed eyes." },
          nose: { summary: "Nose.", observations: "Detailed nose." },
          cheeks: { summary: "Cheeks.", observations: "Detailed cheeks." },
          jaw: { summary: "Jaw.", observations: "Detailed jaw." },
        },
      });
    mockedReportService.downloadReport.mockResolvedValue({ status: "pending" });

    render(<ReportPage />);

    // First locked read: within the grace window, so "confirming payment"
    // shows instead of the raw unlock CTA.
    await waitFor(() => expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument());
    expect(screen.queryByText(/ready to unlock/i)).not.toBeInTheDocument();
    expect(mockedReportService.getReport).toHaveBeenCalledTimes(1);

    await act(async () => {
      jest.advanceTimersByTime(3000);
    });

    await waitFor(() => expect(screen.getByText("Detailed hair notes.")).toBeInTheDocument());
    expect(mockedReportService.getReport).toHaveBeenCalledTimes(2);
  } finally {
    jest.useRealTimers();
  }
});

it("falls back to the unlock CTA once the confirming-payment grace window elapses", async () => {
  // A genuinely unpaid report (e.g. reached via the dashboard's "Complete
  // payment" link) must not spin forever — after a few quick background
  // checks with no change, show the actionable unlock CTA. Polling
  // continues regardless, so it still self-heals if payment lands later.
  jest.useFakeTimers();
  try {
    mockedReportService.getReport.mockResolvedValue({
      id: "analysis-1",
      is_unlocked: false,
      analysis_content: null,
    });

    render(<ReportPage />);

    await waitFor(() => expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument());

    // Advance past the grace window (3 attempts) with the report still
    // locked on every poll.
    await act(async () => {
      jest.advanceTimersByTime(3000);
    });
    await act(async () => {
      jest.advanceTimersByTime(3000);
    });
    await act(async () => {
      jest.advanceTimersByTime(3000);
    });

    await waitFor(() => expect(screen.getByText(/ready to unlock/i)).toBeInTheDocument());
    expect(screen.queryByText(/confirming your payment/i)).not.toBeInTheDocument();
  } finally {
    jest.useRealTimers();
  }
});

it("keeps the loading screen while unlocked but content is still generating", async () => {
  jest.useFakeTimers();
  try {
    mockedReportService.getReport
      .mockResolvedValueOnce({ id: "analysis-1", is_unlocked: true, analysis_content: null })
      .mockResolvedValueOnce({
        id: "analysis-1",
        is_unlocked: true,
        schema_version: "1.0",
        analysis_content: {
          hair: { summary: "Hair summary.", observations: "Detailed hair notes." },
          brows: { summary: "Brows.", observations: "Detailed brows." },
          eyes: { summary: "Eyes.", observations: "Detailed eyes." },
          nose: { summary: "Nose.", observations: "Detailed nose." },
          cheeks: { summary: "Cheeks.", observations: "Detailed cheeks." },
          jaw: { summary: "Jaw.", observations: "Detailed jaw." },
        },
      });
    mockedReportService.downloadReport.mockResolvedValue({ status: "pending" });

    render(<ReportPage />);

    await waitFor(() => expect(screen.getByText(/preparing your report/i)).toBeInTheDocument());
    expect(screen.queryByText(/ready to unlock/i)).not.toBeInTheDocument();

    await act(async () => {
      jest.advanceTimersByTime(3000);
    });

    await waitFor(() => expect(screen.getByText("Detailed hair notes.")).toBeInTheDocument());
    expect(screen.queryByText(/ready to unlock/i)).not.toBeInTheDocument();
  } finally {
    jest.useRealTimers();
  }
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
  await waitFor(() => expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument());
  expect(screen.queryByText("No report was found.")).not.toBeInTheDocument();
});
