// Component tests for PaymentStatus (TASK-9.8): the post-checkout-redirect
// polling states, driven through mocked polling results.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PaymentStatus } from "../PaymentStatus";
import { paymentService } from "@/services/paymentService";

const push = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

jest.mock("@/services/paymentService", () => ({
  paymentService: {
    createCheckout: jest.fn(),
    getStatus: jest.fn(),
  },
}));

const mockedService = paymentService as jest.Mocked<typeof paymentService>;
const onRetry = jest.fn();

beforeEach(() => {
  jest.clearAllMocks();
});

it("shows a confirming state before the first poll resolves", () => {
  mockedService.getStatus.mockReturnValue(new Promise(() => {})); // never resolves

  render(<PaymentStatus paymentId="payment-1" onRetry={onRetry} />);

  expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument();
});

it("keeps showing the confirming state while status is still pending", async () => {
  mockedService.getStatus.mockResolvedValue({
    id: "payment-1",
    status: "pending",
    facial_analysis_id: "analysis-1",
  });

  render(<PaymentStatus paymentId="payment-1" onRetry={onRetry} />);

  await waitFor(() => expect(mockedService.getStatus).toHaveBeenCalledWith("payment-1"));
  expect(screen.getByText(/confirming your payment/i)).toBeInTheDocument();
  expect(push).not.toHaveBeenCalled();
});

it("routes to the unlocked report once the payment succeeds", async () => {
  mockedService.getStatus.mockResolvedValue({
    id: "payment-1",
    status: "succeeded",
    facial_analysis_id: "analysis-1",
  });

  render(<PaymentStatus paymentId="payment-1" onRetry={onRetry} />);

  await waitFor(() => expect(push).toHaveBeenCalledWith("/reports/analysis-1"));
});

it("shows a retryable failure message when the payment failed", async () => {
  mockedService.getStatus.mockResolvedValue({
    id: "payment-1",
    status: "failed",
    facial_analysis_id: "analysis-1",
  });
  const user = userEvent.setup();

  render(<PaymentStatus paymentId="payment-1" onRetry={onRetry} />);

  await waitFor(() =>
    expect(screen.getByText(/payment could not be confirmed/i)).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(onRetry).toHaveBeenCalled();
});

it("shows a retryable failure message when the payment was refunded", async () => {
  mockedService.getStatus.mockResolvedValue({
    id: "payment-1",
    status: "refunded",
    facial_analysis_id: "analysis-1",
  });

  render(<PaymentStatus paymentId="payment-1" onRetry={onRetry} />);

  await waitFor(() =>
    expect(screen.getByText(/payment could not be confirmed/i)).toBeInTheDocument(),
  );
});

it("shows the polling error with a retry action on an unexpected failure", async () => {
  mockedService.getStatus.mockRejectedValue(new Error("Network error."));
  const user = userEvent.setup();

  render(<PaymentStatus paymentId="payment-1" onRetry={onRetry} />);

  await waitFor(() => expect(screen.getByText("Network error.")).toBeInTheDocument());
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(onRetry).toHaveBeenCalled();
});
