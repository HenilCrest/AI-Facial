import { render, screen } from "@testing-library/react";
import { FeatureScoreSlot } from "../FeatureScoreSlot";

it("renders a numeric score with its confidence badge", () => {
  render(
    <FeatureScoreSlot entry={{ scoring_status: "scorable_with_score", score: 78, confidence: "Medium" }} />,
  );
  expect(screen.getByText("78")).toBeInTheDocument();
  expect(screen.getByText(/Confidence: Medium/)).toBeInTheDocument();
});

it("never renders a null score as 0 — shows the not-scorable state instead", () => {
  render(<FeatureScoreSlot entry={{ scoring_status: "not_scorable", score: null, confidence: null }} />);
  expect(screen.queryByText("0")).not.toBeInTheDocument();
  expect(screen.getByText(/not applicable/i)).toBeInTheDocument();
});

it("distinguishes insufficient evidence from structurally non-scorable", () => {
  render(
    <FeatureScoreSlot entry={{ scoring_status: "insufficient_evidence", score: null, confidence: null }} />,
  );
  expect(screen.getByText(/insufficient evidence/i)).toBeInTheDocument();
  expect(screen.queryByText(/not applicable/i)).not.toBeInTheDocument();
});

it("does not render a confidence badge for a non-scorable feature", () => {
  render(<FeatureScoreSlot entry={{ scoring_status: "not_scorable", score: null, confidence: null }} />);
  expect(screen.queryByText(/Confidence:/)).not.toBeInTheDocument();
});
