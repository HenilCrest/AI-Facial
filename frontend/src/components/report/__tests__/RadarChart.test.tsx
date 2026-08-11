import { render, screen, within } from "@testing-library/react";
import { RadarChart } from "../RadarChart";
import { FEATURE_AREAS } from "@/services/reportService";
import type { FeatureScoreEntry } from "@/services/reportService";

function fullScores(overrides: Record<string, FeatureScoreEntry> = {}): Record<string, FeatureScoreEntry> {
  const scores: Record<string, FeatureScoreEntry> = {};
  for (const { key } of FEATURE_AREAS) {
    scores[key] = { scoring_status: "scorable_with_score", score: 70, confidence: "Medium" };
  }
  return { ...scores, ...overrides };
}

it("renders a locked placeholder with no accessible data table when locked", () => {
  render(<RadarChart locked />);
  expect(screen.getByText(/Unlock your full report/)).toBeInTheDocument();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});

it("renders a locked placeholder when featureScores is absent", () => {
  render(<RadarChart />);
  expect(screen.getByText(/Unlock your full report/)).toBeInTheDocument();
});

it("renders the accessible text-equivalent table with every feature", () => {
  render(<RadarChart featureScores={fullScores()} />);
  const table = screen.getByRole("table", { hidden: true });
  for (const { name } of FEATURE_AREAS) {
    expect(within(table).getByText(name)).toBeInTheDocument();
  }
});

it("never plots a null score as 0 — non-scorable features get a distinct status label", () => {
  const scores = fullScores({
    hair: { scoring_status: "not_scorable", score: null, confidence: null },
    skin: { scoring_status: "insufficient_evidence", score: null, confidence: null },
  });
  render(<RadarChart featureScores={scores} />);
  const table = screen.getByRole("table", { hidden: true });
  expect(within(table).getByText(/not applicable/i)).toBeInTheDocument();
  expect(within(table).getByText(/insufficient evidence/i)).toBeInTheDocument();
});
