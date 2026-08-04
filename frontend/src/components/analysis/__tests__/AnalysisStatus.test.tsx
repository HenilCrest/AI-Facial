// Component tests for AnalysisStatus (TASK-8.13).
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AnalysisStatus } from "../AnalysisStatus";

describe("AnalysisStatus", () => {
  it("shows a pending/checkout message", () => {
    render(<AnalysisStatus status="pending" onRetry={jest.fn()} />);

    expect(screen.getByRole("heading", { name: /preparing checkout/i })).toBeInTheDocument();
  });

  it("shows a processing/generation message", () => {
    render(<AnalysisStatus status="processing" onRetry={jest.fn()} />);

    expect(screen.getByRole("heading", { name: /generating your report/i })).toBeInTheDocument();
  });

  it("shows the failure reason and a retry action on failure", async () => {
    const onRetry = jest.fn();
    const user = userEvent.setup();
    render(
      <AnalysisStatus status="failed" failureReason="Something went wrong." onRetry={onRetry} />,
    );

    expect(screen.getByText("Something went wrong.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("falls back to a generic message when no failure reason is given", () => {
    render(<AnalysisStatus status="failed" onRetry={jest.fn()} />);

    expect(screen.getByText(/analysis could not be completed/i)).toBeInTheDocument();
  });
});
