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

it("renders the accessible text-equivalent table with every feature when all are scorable", () => {
  render(<RadarChart featureScores={fullScores()} />);
  const table = screen.getByRole("table", { hidden: true });
  for (const { name } of FEATURE_AREAS) {
    expect(within(table).getByText(name)).toBeInTheDocument();
  }
});

it("omits non-scorable features from the chart and its accessible table entirely, never plotting them as 0", () => {
  const scores = fullScores({
    hair: { scoring_status: "not_scorable", score: null, confidence: null },
    skin: { scoring_status: "insufficient_evidence", score: null, confidence: null },
  });
  render(<RadarChart featureScores={scores} />);
  const table = screen.getByRole("table", { hidden: true });

  expect(within(table).queryByText("Hair")).not.toBeInTheDocument();
  expect(within(table).queryByText("Skin")).not.toBeInTheDocument();

  const remaining = FEATURE_AREAS.filter(({ key }) => key !== "hair" && key !== "skin");
  for (const { name } of remaining) {
    expect(within(table).getByText(name)).toBeInTheDocument();
  }
});

it("renders a graceful empty state instead of a broken chart when no feature is scorable", () => {
  const scores: Record<string, FeatureScoreEntry> = {};
  for (const { key } of FEATURE_AREAS) {
    scores[key] = { scoring_status: "not_scorable", score: null, confidence: null };
  }
  render(<RadarChart featureScores={scores} />);
  expect(screen.getByText(/No feature scores are available yet/i)).toBeInTheDocument();
  expect(screen.queryByRole("img", { name: /facial harmony chart/i })).not.toBeInTheDocument();
});

it("renders a single scorable axis without dividing by zero", () => {
  const scores: Record<string, FeatureScoreEntry> = {};
  for (const { key } of FEATURE_AREAS) {
    scores[key] = { scoring_status: "not_scorable", score: null, confidence: null };
  }
  scores.jaw = { scoring_status: "scorable_with_score", score: 82, confidence: "High" };

  render(<RadarChart featureScores={scores} />);
  const table = screen.getByRole("table", { hidden: true });
  expect(within(table).getByText("Jaw")).toBeInTheDocument();
  expect(within(table).getAllByRole("row")).toHaveLength(2); // header + 1 data row
});
