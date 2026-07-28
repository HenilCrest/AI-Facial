// Component tests for the analysis-creation landing route (TASK-8.13
// connective wiring): reads questionnaire/image ids from the query string,
// calls POST /api/v1/analysis, and redirects to the polling page.
import { render, screen, waitFor } from "@testing-library/react";
import AnalysisCreatePage from "../page";
import { analysisService } from "@/services/analysisService";
import { ApiError } from "@/services/apiClient";

const push = jest.fn();
const replace = jest.fn();
let searchParams = new URLSearchParams();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace }),
  useSearchParams: () => searchParams,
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
  searchParams = new URLSearchParams({ responseId: "resp-1", imageId: "image-1" });
});

it("creates the analysis from the query params and redirects to its status page", async () => {
  mockedService.createAnalysis.mockResolvedValue({
    id: "analysis-9",
    status: "pending",
    created_at: "2026-07-28T00:00:00Z",
  });

  render(<AnalysisCreatePage />);

  await waitFor(() =>
    expect(mockedService.createAnalysis).toHaveBeenCalledWith("resp-1", "image-1"),
  );
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/analysis/analysis-9"));
});

it("shows an error and offers to restart when a required id is missing", () => {
  searchParams = new URLSearchParams({ imageId: "image-1" }); // no responseId

  render(<AnalysisCreatePage />);

  expect(screen.getByText(/missing questionnaire or photo information/i)).toBeInTheDocument();
  expect(mockedService.createAnalysis).not.toHaveBeenCalled();
});

it("shows the API error message when creation fails", async () => {
  mockedService.createAnalysis.mockRejectedValue(new ApiError("The questionnaire has not been completed yet.", 409));

  render(<AnalysisCreatePage />);

  await waitFor(() =>
    expect(
      screen.getByText("The questionnaire has not been completed yet."),
    ).toBeInTheDocument(),
  );
});
