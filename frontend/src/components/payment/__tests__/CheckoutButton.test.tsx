// Component tests for CheckoutButton (TASK-9.7): calls the checkout service
// and redirects the browser, or shows a retryable error on failure.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CheckoutButton } from "../CheckoutButton";
import { ApiError } from "@/services/apiClient";
import { paymentService } from "@/services/paymentService";

jest.mock("@/services/paymentService", () => ({
  paymentService: {
    createCheckout: jest.fn(),
    getStatus: jest.fn(),
  },
}));

const mockedService = paymentService as jest.Mocked<typeof paymentService>;

beforeEach(() => {
  jest.clearAllMocks();
  // jsdom throws on a real navigation attempt — replace `location` with a
  // plain, writable stand-in so `window.location.href = ...` is observable.
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { href: "http://localhost/analysis/analysis-1" },
  });
});

it("renders the unlock CTA", () => {
  render(<CheckoutButton facialAnalysisId="analysis-1" />);

  expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
});

it("creates a checkout session and redirects to Stripe's hosted URL", async () => {
  mockedService.createCheckout.mockResolvedValue({
    payment_id: "payment-1",
    checkout_url: "https://checkout.stripe.com/c/pay/cs_test_123",
    status: "pending",
  });
  const user = userEvent.setup();

  render(<CheckoutButton facialAnalysisId="analysis-1" />);
  await user.click(screen.getByRole("button", { name: "Unlock your full report" }));

  expect(mockedService.createCheckout).toHaveBeenCalledWith("analysis-1");
  await waitFor(() =>
    expect(window.location.href).toBe("https://checkout.stripe.com/c/pay/cs_test_123"),
  );
});

it("shows a retryable error when checkout creation fails", async () => {
  mockedService.createCheckout.mockRejectedValue(
    new ApiError("The analysis has not completed yet.", 409),
  );
  const user = userEvent.setup();

  render(<CheckoutButton facialAnalysisId="analysis-1" />);
  await user.click(screen.getByRole("button", { name: "Unlock your full report" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "The analysis has not completed yet.",
  );
  expect(screen.getByRole("button", { name: "Unlock your full report" })).not.toBeDisabled();
});
