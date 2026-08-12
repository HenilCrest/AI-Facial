// Component tests for BeforeAfterPanel (P2-BA-007/008): locked-free client
// posture (this codebase only ever fetches Before/After once unlocked, so
// the component only needs to render the unlocked lifecycle shapes),
// always-visible AI-generated label, and the failed-state retry action.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BeforeAfterPanel } from "../BeforeAfterPanel";
import { reportService } from "@/services/reportService";

jest.mock("@/services/reportService", () => ({
  reportService: {
    retryBeforeAfter: jest.fn(),
  },
}));

beforeEach(() => {
  jest.clearAllMocks();
});

it("renders nothing when there is no entry for this feature", () => {
  const { container } = render(<BeforeAfterPanel reportId="analysis-1" feature="hair" />);
  expect(container).toBeEmptyDOMElement();
});

it("shows an in-progress message while pending or generating", () => {
  render(
    <BeforeAfterPanel
      reportId="analysis-1"
      feature="hair"
      entry={{ status: "generating" }}
    />,
  );

  expect(screen.getByText(/being generated/i)).toBeInTheDocument();
});

it("renders before and after images as visibly separate elements, with the label always shown", () => {
  render(
    <BeforeAfterPanel
      reportId="analysis-1"
      feature="hair"
      entry={{
        status: "generated",
        before: { asset_id: "p1", url: "https://example.com/before.jpg", expires_at: "x" },
        after: {
          asset_id: "ba1",
          url: "https://example.com/after.jpg",
          expires_at: "x",
          label: "AI-generated / simulated",
        },
      }}
    />,
  );

  expect(screen.getByAltText("Original photo (Before)")).toHaveAttribute(
    "src",
    "https://example.com/before.jpg",
  );
  expect(screen.getByAltText("AI-generated visualization (After)")).toHaveAttribute(
    "src",
    "https://example.com/after.jpg",
  );
  expect(screen.getByText("AI-generated / simulated")).toBeInTheDocument();
});

it("shows a generic failure message and a retry action, never implying the analysis failed", () => {
  render(
    <BeforeAfterPanel
      reportId="analysis-1"
      feature="hair"
      entry={{ status: "failed", failure_message: "This visualization could not be generated." }}
    />,
  );

  expect(screen.getByText("This visualization could not be generated.")).toBeInTheDocument();
  expect(screen.queryByText(/analysis failed/i)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
});

it("retrying calls the retry endpoint and reflects the new in-progress state", async () => {
  (reportService.retryBeforeAfter as jest.Mock).mockResolvedValue({
    feature: "hair",
    status: "generating",
  });
  const user = userEvent.setup();

  render(
    <BeforeAfterPanel
      reportId="analysis-1"
      feature="hair"
      entry={{ status: "failed", failure_message: "This visualization could not be generated." }}
    />,
  );
  await user.click(screen.getByRole("button", { name: /try again/i }));

  expect(reportService.retryBeforeAfter).toHaveBeenCalledWith("analysis-1", "hair");
  await waitFor(() => expect(screen.getByText(/being generated/i)).toBeInTheDocument());
});

it("shows an inline error and stays on the failed state if the retry request itself fails", async () => {
  (reportService.retryBeforeAfter as jest.Mock).mockRejectedValue(new Error("network error"));
  const user = userEvent.setup();

  render(
    <BeforeAfterPanel
      reportId="analysis-1"
      feature="hair"
      entry={{ status: "failed", failure_message: "This visualization could not be generated." }}
    />,
  );
  await user.click(screen.getByRole("button", { name: /try again/i }));

  await waitFor(() =>
    expect(screen.getByText(/couldn't start a retry/i)).toBeInTheDocument(),
  );
  expect(screen.getByText("This visualization could not be generated.")).toBeInTheDocument();
});
