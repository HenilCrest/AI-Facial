// Component tests for the analysis status route — pay-before-generation:
// pending unpaid analysis opens Stripe; after payment, poll until completed
// then go to the report.
import { render, screen, waitFor, within } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import AnalysisPage from "../page";
import { analysisService } from "@/services/analysisService";
import { ApiError } from "@/services/apiClient";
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
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { href: "http://localhost/analysis/analysis-1" },
  });
});

it("shows a pending state before the first poll resolves", () => {
  mockedAnalysisService.getStatus.mockReturnValue(new Promise(() => {}));

  render(<AnalysisPage />);

  expect(screen.getByRole("heading", { name: /preparing checkout/i })).toBeInTheDocument();
});

it("opens Stripe checkout for an unpaid pending analysis", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "pending",
    is_unlocked: false,
  });
  mockedPaymentService.createCheckout.mockResolvedValue({
    payment_id: "payment-1",
    checkout_url: "https://checkout.stripe.com/c/pay/cs_test_123",
    status: "pending",
  });

  render(<AnalysisPage />);

  await waitFor(() =>
    expect(window.location.href).toBe("https://checkout.stripe.com/c/pay/cs_test_123"),
  );
  expect(mockedPaymentService.createCheckout).toHaveBeenCalledWith("analysis-1");
});

it("shows generating state after payment while the report is still being built", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "processing",
    is_unlocked: true,
  });

  render(<AnalysisPage />);

  await waitFor(() =>
    expect(screen.getByRole("heading", { name: /generating your report/i })).toBeInTheDocument(),
  );
  expect(mockedPaymentService.createCheckout).not.toHaveBeenCalled();
});

it("redirects to the report once generation finishes after payment", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "completed",
    is_unlocked: true,
  });

  render(<AnalysisPage />);

  await waitFor(() => expect(replace).toHaveBeenCalledWith("/reports/analysis-1"));
  expect(mockedPaymentService.createCheckout).not.toHaveBeenCalled();
});

it("shows a retryable error if starting checkout fails", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "pending",
    is_unlocked: false,
  });
  mockedPaymentService.createCheckout.mockRejectedValue(
    new ApiError("Unable to start checkout with the payment provider.", 400),
  );

  render(<AnalysisPage />);

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Unable to start checkout with the payment provider.",
  );
  await waitFor(() => expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled());
});

describe("cancelled checkout (?checkout=cancelled)", () => {
  beforeEach(() => {
    searchParams = new URLSearchParams({ checkout: "cancelled", payment_id: "payment-1" });
  });

  it("shows a resume-checkout action instead of re-opening Stripe automatically", () => {
    render(<AnalysisPage />);

    expect(screen.getByText(/checkout was cancelled/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
    expect(mockedPaymentService.createCheckout).not.toHaveBeenCalled();
  });
});

it("shows the failure reason and a retry action on failure", async () => {
  mockedAnalysisService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "failed",
    is_unlocked: true,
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
  expect(push).toHaveBeenCalledWith("/capture");
});

describe("post-checkout payment status (TASK-9.8)", () => {
  beforeEach(() => {
    searchParams = new URLSearchParams({ checkout: "success", payment_id: "payment-1" });
  });

  it("shows a confirming state instead of polling analysis status while the webhook is in flight", () => {
    mockedPaymentService.getStatus.mockReturnValue(new Promise(() => {}));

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
      expect(
        within(screen.getByRole("alert")).getByText(/payment could not be confirmed/i),
      ).toBeInTheDocument(),
    );
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(replace).toHaveBeenCalledWith("/analysis/analysis-1");
  });

  it("returns to the analysis page to wait for report generation once payment is confirmed", async () => {
    mockedPaymentService.getStatus.mockResolvedValue({
      id: "payment-1",
      status: "succeeded",
      facial_analysis_id: "analysis-1",
    });

    render(<AnalysisPage />);

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/analysis/analysis-1"));
  });
});
