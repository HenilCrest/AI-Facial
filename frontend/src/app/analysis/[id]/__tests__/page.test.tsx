// Component tests for the analysis status/teaser route (TASK-8.13): all
// three terminal outcomes from GET /api/v1/analysis/{id} (§8.7), driven
// through mocked polling states rather than a real interval/backend. Also
// covers the post-checkout payment-status branch (TASK-9.8), reached via
// `?checkout=success&payment_id=...`.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AnalysisPage from "../page";
import { analysisService } from "@/services/analysisService";
import { paymentService } from "@/services/paymentService";

const push = jest.fn();
const replace = jest.fn();
let searchParams = new URLSearchParams();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace }),
  useParams: () => ({ id: "analysis-1" }),
  useSearchParams: () => searchParams,
}));

jest.mock("@/services/analysisService", () => ({
  analysisService: {
    createAnalysis: jest.fn(),
    getStatus: jest.fn(),
  },
}));

jest.mock("@/services/paymentService", () => ({
  paymentService: {
    createCheckout: jest.fn(),
    getStatus: jest.fn(),
  },
}));

const mockedAnalysisService = analysisService as jest.Mocked<typeof analysisService>;
const mockedPaymentService = paymentService as jest.Mocked<typeof paymentService>;

beforeEach(() => {
  jest.clearAllMocks();
  searchParams = new URLSearchParams();
});

it("shows a pending state before the first poll resolves", () => {
  mockedAnalysisService.getStatus.mockReturnValue(new Promise(() => {})); // never resolves

  render(<AnalysisPage />);

  expect(screen.getByText(/queued/i)).toBeInTheDocument();
});

it("shows a processing state", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({ id: "analysis-1", status: "processing" });

  render(<AnalysisPage />);

  await waitFor(() => expect(screen.getByText(/analyzing your photo/i)).toBeInTheDocument());
});

it("shows the preview and unlock CTA on completion, never full report content", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "completed",
    is_unlocked: false,
    preview: { overall_summary: "Your analysis is ready." },
  });

  render(<AnalysisPage />);

  await waitFor(() => expect(screen.getByText("Your analysis is ready.")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
});

it("hides the unlock CTA once the analysis is already unlocked", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "completed",
    is_unlocked: true,
    preview: { overall_summary: "Your analysis is ready." },
  });

  render(<AnalysisPage />);

  await waitFor(() => expect(screen.getByText("Your analysis is ready.")).toBeInTheDocument());
  expect(
    screen.queryByRole("button", { name: "Unlock your full report" }),
  ).not.toBeInTheDocument();
});

it("shows the failure reason and a retry action on failure", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "failed",
    failure_reason: "Analysis could not be completed. Please try again.",
  });
  const user = userEvent.setup();

  render(<AnalysisPage />);

  await waitFor(() =>
    expect(
      screen.getByText("Analysis could not be completed. Please try again."),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(push).toHaveBeenCalledWith("/upload");
});

describe("post-checkout payment status (TASK-9.8)", () => {
  beforeEach(() => {
    searchParams = new URLSearchParams({ checkout: "success", payment_id: "payment-1" });
  });

  it("shows a confirming state instead of polling analysis status while the webhook is in flight", () => {
    mockedPaymentService.getStatus.mockReturnValue(new Promise(() => {})); // never resolves

    render(<AnalysisPage />);

    expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument();
    expect(mockedAnalysisService.getStatus).not.toHaveBeenCalled();
  });

  it("shows a failure message with a retry action when the payment did not succeed", async () => {
    mockedPaymentService.getStatus.mockResolvedValue({
      id: "payment-1",
      status: "failed",
      facial_analysis_id: "analysis-1",
    });
    const user = userEvent.setup();

    render(<AnalysisPage />);

    await waitFor(() =>
      expect(screen.getByText(/payment could not be confirmed/i)).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(replace).toHaveBeenCalledWith("/analysis/analysis-1");
  });

  it("routes to the unlocked report once the payment is confirmed", async () => {
    mockedPaymentService.getStatus.mockResolvedValue({
      id: "payment-1",
      status: "succeeded",
      facial_analysis_id: "analysis-1",
    });

    render(<AnalysisPage />);

    await waitFor(() => expect(push).toHaveBeenCalledWith("/reports/analysis-1"));
  });
});
