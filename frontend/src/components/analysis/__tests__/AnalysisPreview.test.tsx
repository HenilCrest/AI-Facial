// Component tests for AnalysisPreview (TASK-8.13; CTA wiring TASK-9.7).
import { render, screen } from "@testing-library/react";
import { AnalysisPreview } from "../AnalysisPreview";

describe("AnalysisPreview", () => {
  it("renders the preview summary", () => {
    render(
      <AnalysisPreview
        preview={{ overall_summary: "Your analysis is ready." }}
        isUnlocked={false}
        facialAnalysisId="analysis-1"
      />,
    );

    expect(screen.getByText("Your analysis is ready.")).toBeInTheDocument();
  });

  it("shows the unlock CTA when not unlocked", () => {
    render(
      <AnalysisPreview
        preview={{ overall_summary: "..." }}
        isUnlocked={false}
        facialAnalysisId="analysis-1"
      />,
    );

    expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
  });

  it("hides the unlock CTA once already unlocked", () => {
    render(
      <AnalysisPreview
        preview={{ overall_summary: "..." }}
        isUnlocked={true}
        facialAnalysisId="analysis-1"
      />,
    );

    expect(
      screen.queryByRole("button", { name: "Unlock your full report" }),
    ).not.toBeInTheDocument();
  });

  it("never renders full report content — only preview.overall_summary is available", () => {
    render(
      <AnalysisPreview
        preview={{ overall_summary: "Your analysis is ready." }}
        isUnlocked={false}
        facialAnalysisId="analysis-1"
      />,
    );

    // AnalysisPreviewContent has no field beyond overall_summary — this is a
    // guard against a future change accidentally passing full report data.
    expect(screen.queryByText(/hair|brows|jaw|skin/i)).not.toBeInTheDocument();
  });
});
