// Component tests for FeatureSection (TASK-10.9): renders whatever optional
// fields are present in a feature's content, degrading gracefully when only
// `summary` exists (today's actual AI pipeline output). Also covers the
// per-feature-area photo crop (added 2026-07-30, client-directed, §8.15).
import { render, screen, waitFor } from "@testing-library/react";
import { FeatureSection } from "../FeatureSection";
import { reportService } from "@/services/reportService";

jest.mock("@/services/reportService", () => {
  const actual = jest.requireActual("@/services/reportService");
  return {
    ...actual,
    reportService: {
      getFeaturePhoto: jest.fn(),
    },
  };
});

beforeEach(() => {
  jest.clearAllMocks();
  (reportService.getFeaturePhoto as jest.Mock).mockReturnValue(new Promise(() => {}));
});

it("renders the feature name and summary when only summary is present", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="hair"
      name="Hair"
      content={{ summary: "Good density overall." }}
    />,
  );

  expect(screen.getByText("Hair")).toBeInTheDocument();
  expect(screen.getByText("Good density overall.")).toBeInTheDocument();
});

it("prefers observations over summary when both are present", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="skin"
      name="Skin"
      content={{ summary: "fallback text", observations: "Even tone with minor pores." }}
    />,
  );

  expect(screen.getByText("Even tone with minor pores.")).toBeInTheDocument();
  expect(screen.queryByText("fallback text")).not.toBeInTheDocument();
});

it("renders the score when present", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="jaw"
      name="Jaw"
      content={{ summary: "x", score: 8 }}
    />,
  );

  expect(screen.getByText("8")).toBeInTheDocument();
});

it("does not render a score element when absent", () => {
  const { container } = render(
    <FeatureSection reportId="analysis-1" featureKey="jaw" name="Jaw" content={{ summary: "x" }} />,
  );

  expect(container.querySelector(".feature-section__score")).not.toBeInTheDocument();
});

it("renders recommendations as a list whether given a string or an array", () => {
  const { rerender } = render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="skin"
      name="Skin"
      content={{ summary: "x", recommendations: "Use SPF daily." }}
    />,
  );
  expect(screen.getByText("Use SPF daily.")).toBeInTheDocument();

  rerender(
    <FeatureSection
      reportId="analysis-1"
      featureKey="skin"
      name="Skin"
      content={{ summary: "x", recommendations: ["Use SPF daily.", "Moisturize nightly."] }}
    />,
  );
  expect(screen.getByText("Use SPF daily.")).toBeInTheDocument();
  expect(screen.getByText("Moisturize nightly.")).toBeInTheDocument();
});

it("omits optional group headings that have no data", () => {
  render(
    <FeatureSection reportId="analysis-1" featureKey="ears" name="Ears" content={{ summary: "x" }} />,
  );

  expect(screen.queryByText("Strengths")).not.toBeInTheDocument();
  expect(screen.queryByText("Areas of Note")).not.toBeInTheDocument();
  expect(screen.queryByText("Recommendations")).not.toBeInTheDocument();
});

it("requests and shows the feature area's own photo crop", async () => {
  (reportService.getFeaturePhoto as jest.Mock).mockResolvedValue(new Blob(["fake-png"]));
  URL.createObjectURL = jest.fn(() => "blob:mock-crop-url");
  URL.revokeObjectURL = jest.fn();

  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="eyes"
      name="Eyes"
      content={{ summary: "x" }}
    />,
  );

  expect(reportService.getFeaturePhoto).toHaveBeenCalledWith("analysis-1", "eyes");
  await waitFor(() =>
    expect(
      screen.getByAltText("Close-up of your uploaded photo — eyes region"),
    ).toHaveAttribute("src", "blob:mock-crop-url"),
  );
});

it("still renders the section text if the crop fails to load", async () => {
  (reportService.getFeaturePhoto as jest.Mock).mockRejectedValue(new Error("not found"));

  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="eyes"
      name="Eyes"
      content={{ summary: "Eyes summary." }}
    />,
  );

  await waitFor(() =>
    expect(reportService.getFeaturePhoto).toHaveBeenCalledWith("analysis-1", "eyes"),
  );
  expect(screen.getByText("Eyes summary.")).toBeInTheDocument();
  expect(
    screen.queryByAltText("Close-up of your uploaded photo — eyes region"),
  ).not.toBeInTheDocument();
});
