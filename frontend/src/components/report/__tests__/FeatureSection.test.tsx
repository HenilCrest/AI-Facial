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
      retryBeforeAfter: jest.fn(),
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
  render(
    <FeatureSection reportId="analysis-1" featureKey="jaw" name="Jaw" content={{ summary: "x" }} />,
  );

  expect(screen.getByRole("heading", { name: "Jaw" }).nextElementSibling).toBeNull();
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

it("renders the phase 2 score slot instead of the legacy score when scoreEntry is given", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="jaw"
      name="Jaw"
      content={{ summary: "x", score: 8 }}
      scoreEntry={{ scoring_status: "scorable_with_score", score: 80, confidence: "High" }}
    />,
  );

  expect(screen.getByText("80")).toBeInTheDocument();
  expect(screen.queryByText("8")).not.toBeInTheDocument();
});

it("shows a non-numeric state, never a 0, for a structurally non-scorable feature", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="ears"
      name="Ears"
      content={{ summary: "x" }}
      scoreEntry={{ scoring_status: "not_scorable", score: null, confidence: null }}
    />,
  );

  expect(screen.queryByText("0")).not.toBeInTheDocument();
  expect(screen.getByText(/not applicable/i)).toBeInTheDocument();
});

it("renders multi-angle observations only when present", () => {
  const { rerender } = render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="nose"
      name="Nose"
      content={{ summary: "x", multi_angle_observations: "Consistent across profile and front views." }}
    />,
  );
  expect(screen.getByText("Consistent across profile and front views.")).toBeInTheDocument();

  rerender(
    <FeatureSection reportId="analysis-1" featureKey="nose" name="Nose" content={{ summary: "x" }} />,
  );
  expect(screen.queryByText("Consistent across profile and front views.")).not.toBeInTheDocument();
});

it("renders tiered recommendations, never a fourth tier, and falls back to flat list when absent", () => {
  const { rerender } = render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="skin"
      name="Skin"
      content={{
        summary: "x",
        recommendations: "legacy flat item",
        recommendation_tiers: { priority: ["Use SPF daily."], consider: ["Try a gentle exfoliant."] },
      }}
    />,
  );
  expect(screen.getByText("Priority")).toBeInTheDocument();
  expect(screen.getByText("Use SPF daily.")).toBeInTheDocument();
  expect(screen.getByText("Consider")).toBeInTheDocument();
  expect(screen.queryByText("Recommended")).not.toBeInTheDocument();
  expect(screen.queryByText("legacy flat item")).not.toBeInTheDocument();

  rerender(
    <FeatureSection
      reportId="analysis-1"
      featureKey="skin"
      name="Skin"
      content={{ summary: "x", recommendations: "legacy flat item" }}
    />,
  );
  expect(screen.getByText("legacy flat item")).toBeInTheDocument();
});

it("renders derived evidence assets passed for this feature", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="jaw"
      name="Jaw"
      content={{ summary: "x" }}
      derivedAssets={[
        {
          asset_id: "d1",
          feature: "jaw",
          asset_type: "crop",
          source_pose: "LEFT_PROFILE",
          url: "https://example.com/d1.jpg",
          expires_at: "2026-08-06T00:00:00Z",
        },
      ]}
    />,
  );
  expect(screen.getByText("Analysis Crop")).toBeInTheDocument();
});

it("renders a Before/After entry passed for this feature", () => {
  render(
    <FeatureSection
      reportId="analysis-1"
      featureKey="hair"
      name="Hair"
      content={{ summary: "x" }}
      beforeAfterEntry={{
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

  expect(screen.getByAltText("Original photo (Before)")).toBeInTheDocument();
  expect(screen.getByAltText("AI-generated visualization (After)")).toBeInTheDocument();
});

it("renders nothing for Before/After when this feature has no entry", () => {
  render(
    <FeatureSection reportId="analysis-1" featureKey="hair" name="Hair" content={{ summary: "x" }} />,
  );

  expect(screen.queryByAltText(/Before\)/)).not.toBeInTheDocument();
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
