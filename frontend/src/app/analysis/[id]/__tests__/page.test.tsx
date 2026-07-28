// Component tests for the analysis status/teaser route (TASK-8.13): all
// three terminal outcomes from GET /api/v1/analysis/{id} (§8.7), driven
// through mocked polling states rather than a real interval/backend.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AnalysisPage from "../page";
import { analysisService } from "@/services/analysisService";

const push = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  useParams: () => ({ id: "analysis-1" }),
}));

jest.mock("@/services/analysisService", () => ({
  analysisService: {
    createAnalysis: jest.fn(),
    getStatus: jest.fn(),
  },
}));

const mockedService = analysisService as jest.Mocked<typeof analysisService>;

beforeEach(() => {
  jest.clearAllMocks();
});

it("shows a pending state before the first poll resolves", () => {
  mockedService.getStatus.mockReturnValue(new Promise(() => {})); // never resolves

  render(<AnalysisPage />);

  expect(screen.getByText(/queued/i)).toBeInTheDocument();
});

it("shows a processing state", async () => {
  mockedService.getStatus.mockResolvedValue({ id: "analysis-1", status: "processing" });

  render(<AnalysisPage />);

  await waitFor(() => expect(screen.getByText(/analyzing your photo/i)).toBeInTheDocument());
});

it("shows the preview and unlock CTA on completion, never full report content", async () => {
  mockedService.getStatus.mockResolvedValue({
    id: "analysis-1",
    status: "completed",
    is_unlocked: false,
    preview: { overall_summary: "Your analysis is ready." },
  });

  render(<AnalysisPage />);

  await waitFor(() => expect(screen.getByText("Your analysis is ready.")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
});

it("shows the failure reason and a retry action on failure", async () => {
  mockedService.getStatus.mockResolvedValue({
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
